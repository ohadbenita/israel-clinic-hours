# custom_components/israel_clinic_hours/maccabi.py
"""Public Maccabi service-guide links and regular weekly timetables."""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

from lxml import etree, html

from .schedule import CLOCK, DAY_NAMES, HoursError, Week, clean, minutes

ORIGIN = "https://serguide.maccabi4u.co.il"
HOSTS = {"serguide.maccabi4u.co.il", "go.serguide.maccabi4u.co.il"}
SERVICES = {"medicalcentres": "branch", "officeservices": "office", "pharmacy": "pharmacy"}
SITEMAPS = tuple(f"{ORIGIN}/heb/sitemap/{section}sitemap/" for section in SERVICES)
LEHAVIM = (
    ORIGIN + "/heb/medicalcentres/medicalcentressearchresults/medicalcentresinfopage/"
    "?ItemKeyIndex=2430F701897056C9DD6AEE2E04F41276&RequestId=00000000-0000-0000-0005-000000000040"
)
LEHAVIM_OFFICE = (
    ORIGIN + "/heb/officeservices/officeservicessearchresults/officeservicesinfopage/"
    "?ItemKeyIndex=C0DB745479D319331452FA81A38DD871&RequestId=00000000-0004-0000-0000-000000002050"
)
PUBLIC_HOURS = {"שעות פעילות", "שעות קבלה", "קבלת קהל", "שעות פתיחה", "שעות קבלת קהל"}
STATE_ASSIGNMENT = re.compile(r"(?:window\.)?__INITIAL_STATE__\s*=\s*")


def detail_url(value: str) -> str:
    parts = urlsplit(value.strip())
    section = parts.path.lower().strip("/").split("/")
    if parts.scheme != "https" or parts.netloc.lower() not in HOSTS or len(section) != 4:
        raise HoursError("Expected a Maccabi service-guide detail page")
    kind = section[1]
    if kind not in SERVICES or section != ["heb", kind, kind + "searchresults", kind + "infopage"]:
        raise HoursError("Unrecognized Maccabi service type")
    query = {key.lower(): values for key, values in parse_qs(parts.query).items()}
    keys = query.get("itemkeyindex", [])
    if len(keys) != 1 or not re.fullmatch(r"[0-9a-fA-F]{32}", keys[0]):
        raise HoursError("Missing Maccabi item key")
    params = {"ItemKeyIndex": keys[0].upper()}
    if ids := query.get("requestid"):
        if len(ids) != 1 or not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", ids[0]):
            raise HoursError("Invalid Maccabi request ID")
        params["RequestId"] = ids[0].lower()
    return f"{ORIGIN}/{'/'.join(section)}/?{urlencode(params)}"


def sitemap_matches(root: html.HtmlElement, city: str) -> dict[str, str]:
    city_pattern = re.compile(rf"(?<!\w){re.escape(clean(city))}(?!\w)")
    results = {}
    for link in root.xpath("//a[@href]"):
        name = clean(" ".join(link.itertext()))
        if not city_pattern.search(name):
            continue
        try:
            url = detail_url(urljoin(ORIGIN, link.get("href")))
        except HoursError:
            continue
        results[url] = name
    return results


def initial_state(root: html.HtmlElement) -> dict:
    for text in root.xpath("//script/text()"):
        if match := STATE_ASSIGNMENT.search(text):
            try:
                state, _ = json.JSONDecoder().raw_decode(text[match.end() :])
            except ValueError as err:
                raise HoursError("Unrecognized Maccabi directory data") from err
            if isinstance(state, dict):
                return state
    raise HoursError("Maccabi directory state missing")


def published_week(markup: str) -> tuple[str, Week]:
    try:
        root = html.fromstring(markup)
    except (ValueError, etree.ParserError) as err:
        raise HoursError("Empty Maccabi page") from err
    state = initial_state(root)
    section = state.get("info")
    info = section.get("infoResults") if isinstance(section, dict) else None
    if not isinstance(info, dict) or not isinstance(info.get("Schedules"), list):
        raise HoursError("Maccabi branch timetable missing")
    headings = root.xpath("//h1[contains(concat(' ', normalize-space(@class), ' '), ' docPropTitle ')]")
    name = clean(headings[0].text_content() if headings else info.get("Service_Name") or "")
    if not name:
        raise HoursError("Maccabi branch name missing")
    rows = {}
    for schedule in info["Schedules"]:
        if not isinstance(schedule, dict) or schedule.get("Schedule_Desc") not in PUBLIC_HOURS:
            continue
        for row in schedule.get("Schedule_Details") or []:
            if not isinstance(row, dict) or row.get("Week_Day_L") not in DAY_NAMES:
                raise HoursError("Unrecognized Maccabi day")
            day = DAY_NAMES.index(row["Week_Day_L"])
            start, end = row.get("Shift_Start_H"), row.get("Shift_End_H")
            intervals = rows.setdefault(day, [])
            if start == end == "----" and not row.get("Remark_Desc"):
                continue
            if row.get("Frequency_Desc") != "שבועית" or row.get("Remark_Desc"):
                raise HoursError("Conditional Maccabi schedule")
            if not isinstance(start, str) or not re.fullmatch(CLOCK, start):
                raise HoursError("Invalid Maccabi opening time")
            if not isinstance(end, str) or not re.fullmatch(CLOCK + "|24:00", end) or minutes(start) == minutes(end):
                raise HoursError("Invalid Maccabi closing time")
            intervals.append((minutes(start), minutes(end)))
    if len(rows) != 7:
        raise HoursError("Incomplete Maccabi weekly hours")
    return name, Week.from_rows(rows)
