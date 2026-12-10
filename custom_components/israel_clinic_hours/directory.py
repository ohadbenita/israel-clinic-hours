# custom_components/israel_clinic_hours/directory.py
"""Read branch listings and keep each published service timetable separate."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote, unquote, urljoin, urlsplit

from lxml import etree, html

from . import clalit, maccabi
from .schedule import DAY_NAMES, HoursError, Week, clean, parse_periods

FUNDS = {"clalit": "כללית", "maccabi": "מכבי", "leumit": "לאומית", "meuhedet": "מאוחדת"}
BASEEK = "https://baseek.me"
OPENING = "https://openinghours.co.il"
KINDS = ("branch", "reception", "office", "pharmacy")
LABELS = {
    "שעות פעילות": "branch",
    "שעות פתיחה": "branch",
    "שעות קבלה": "reception",
    "קבלת קהל": "reception",
    "שירותי משרד": "office",
    "שעות קבלת קהל": "reception",
    "מזכירות": "office",
    "בית מרקחת": "pharmacy",
    "בית המרקחת": "pharmacy",
    "שעות פעילות בית המרקחת": "pharmacy",
    "שעות פתיחת בית המרקחת": "pharmacy",
}
LETTERS = "אבגדהוש"
DAY_RANGE = re.compile(r"([אבגדהוש])'\s*(?:-\s*([אבגדהוש])')?")
PHARMACY = re.compile(r"בית (?:ה)?מרקחת|מכבי פארם|לאומית פארם|מאוחדת פארם")
type Element = html.HtmlElement


@dataclass
class Listing:
    name: str
    schedules: dict[str, Week]
    source_url: str | None = None
    source_status: str = "live"
    read_at: datetime | None = None


@dataclass(frozen=True)
class BranchLink:
    fund: str
    city: str
    name: str


# Fill gaps in city indexes with named links. The detail page still supplies every shift.
BRANCH_LINKS = {
    OPENING + "/" + quote("כללית-להבים-מרכז"): BranchLink("clalit", "להבים", "כללית - רופאים עצמאיים להבים"),
    BASEEK + "/service/clalit-marafat-sharonit-lehavim/": BranchLink("clalit", "להבים", "כללית - מרפאת שרונית להבים"),
    maccabi.LEHAVIM: BranchLink("maccabi", "להבים", "מרכז רפואי להבים"),
    maccabi.LEHAVIM_OFFICE: BranchLink("maccabi", "להבים", "להבים - שירותי משרד"),
}


def preferred_url(url: str) -> str:
    """Upgrade the verified general-hours listing without changing its existing entity IDs."""
    if url == OPENING + "/" + quote("כללית-להבים-מרכז"):
        return clalit.NAV + "94510"
    return url


def listing_identity(url: str) -> str:
    address = preferred_url(url)
    if address.startswith(maccabi.ORIGIN + "/"):
        return address.partition("&RequestId=")[0]
    return address


def listing_url(value: str) -> str:
    """Rebuild only supported public detail URLs, dropping tracking parameters."""
    url = urlsplit(value.strip())
    if url.netloc.lower() == "nearme.clalit.co.il":
        return clalit.branch_url(value)
    if url.netloc.lower() in maccabi.HOSTS:
        return maccabi.detail_url(value)
    hosts = {"baseek.me": BASEEK, "openinghours.co.il": OPENING, "www.openinghours.co.il": OPENING}
    if url.scheme != "https" or url.netloc.lower() not in hosts:
        raise HoursError("Use a supported HTTPS branch link")
    origin = hosts[url.netloc.lower()]
    path = unquote(url.path).strip("/")
    pattern = r"service/[\w-]+" if origin == BASEEK else r"[\w'’׳״.,()\-]+"
    if not re.fullmatch(pattern, path) or path in {".", ".."}:
        raise HoursError("Expected a branch detail link")
    return origin + "/" + quote(path, safe="/-") + ("/" if origin == BASEEK else "")


def city_url(city: str) -> str:
    city = "-".join(city.strip().split())
    if not re.fullmatch(r"[א-תA-Za-z0-9'׳״-]{1,80}", city):
        raise HoursError("Invalid city")
    return OPENING + "/category/" + quote("מרפאות/" + city)


def document(markup: str) -> Element:
    try:
        root = html.fromstring(markup)
    except (ValueError, etree.ParserError) as err:
        raise HoursError("Empty listing") from err
    for node in root.xpath("//script|//style|//noscript|//template|//*[@hidden]"):
        node.drop_tree()
    return root


def label(node: Element) -> str:
    return clean(" ".join(node.itertext()))


def find_branches(markup: str, fund: str) -> dict[str, str]:
    """Find direct listing links for the chosen fund on a single city's clinic page."""
    root = document(markup)
    results = {}
    for link in root.xpath("//a[@href]"):
        name = label(link)
        if FUNDS[fund] not in name:
            continue
        try:
            url = listing_url(urljoin(OPENING, link.get("href")))
        except ValueError:
            continue
        if url.startswith(OPENING + "/"):
            results.setdefault(url, name)
    return results


def section_text(root: Element, title: str) -> list[str]:
    """Collect visible text after a section heading until the next peer heading."""
    active = False
    words = []
    for event, node in etree.iterwalk(root, events=("start", "end")):
        if not isinstance(node.tag, str):
            continue
        if event == "start":
            if node.tag in {"h1", "h2"}:
                if active:
                    break
            if active and node.text and (word := clean(node.text)):
                words.append(word)
        else:
            if node.tag == "h2" and label(node) == title:
                active = True
            if active and node.tail and (word := clean(node.tail)):
                words.append(word)
    return words


def grouped_week(parts: list[str]) -> Week:
    text = " ".join(parts)
    days = list(DAY_RANGE.finditer(text))
    if not days or text[: days[0].start()].strip():
        raise HoursError("Expected Hebrew weekday rows")
    rows = {}
    for index, match in enumerate(days):
        stop = days[index + 1].start() if index + 1 < len(days) else len(text)
        spans = parse_periods(text[match.end() : stop])
        first = LETTERS.index(match[1])
        last = LETTERS.index(match[2] or match[1])
        if last < first:
            raise HoursError("Unexpected day range")
        for day in range(first, last + 1):
            rows.setdefault(day, []).extend(spans)
    return Week.from_rows(rows)


def service_schedules(root: Element) -> dict[str, Week]:
    groups: dict[str, list[str]] = {}
    active = "branch"
    for part in section_text(root, "שעות פעילות"):
        if part in LABELS:
            active = LABELS[part]
            groups.setdefault(active, [])
        elif re.fullmatch(r"[אבגדהוש'\d\s:,/;\-]+|סגור(?:ה)?|פתוח 24 שעות(?: ביממה)?|24 שעות", part):
            if active is not None:
                groups.setdefault(active, []).append(part)
        else:
            # A new service heading ends the preceding timetable.
            active = None
    return {key: grouped_week(parts) for key, parts in groups.items() if parts}


def directory_week(root: Element) -> Week:
    """Only accept a complete, explicit seven-day table."""
    for table in root.xpath("//table"):
        rows = {}
        for row in table.xpath(".//tr"):
            cells = row.xpath("./td|./th")
            if len(cells) != 2:
                continue
            day = label(cells[0]).removeprefix("יום ")
            if day in DAY_NAMES:
                index = DAY_NAMES.index(day)
                if index in rows:
                    raise HoursError("Duplicate weekday")
                rows[index] = parse_periods(label(cells[1]))
        if len(rows) == 7:
            return Week.from_rows(rows)
    raise HoursError("Weekly timetable missing or incomplete")


def parse_listing(markup: str, url: str, fund: str) -> Listing:
    if url.startswith(clalit.ORIGIN + "/"):
        raise HoursError("NearMe schedules are supplied by the Clalit JSON feed")
    if urlsplit(url).hostname in maccabi.HOSTS:
        if fund != "maccabi":
            raise HoursError("This listing belongs to Maccabi")
        address = maccabi.detail_url(url)
        service = maccabi.SERVICES[urlsplit(address).path.split("/")[2]]
        name, week = maccabi.published_week(markup)
        return Listing(name, {service: week}, address)
    root = document(markup)
    headings = root.xpath("//h1")
    if not headings or not (name := label(headings[0]).removeprefix("שעות פתיחה ")):
        raise HoursError("Branch name missing")
    is_baseek = url.startswith(BASEEK + "/")
    path = unquote(urlsplit(url).path)
    fund_in_path = FUNDS[fund] in path or (is_baseek and path.startswith(f"/service/{fund}-"))
    if FUNDS[fund] not in name and not fund_in_path:
        raise HoursError("Branch does not match the selected health fund")
    if is_baseek:
        schedules = service_schedules(root)
    else:
        schedules = {"branch": directory_week(root)}
    if PHARMACY.search(name) and len(schedules) == 1:
        schedules = {"pharmacy": next(iter(schedules.values()))}
    if not schedules:
        raise HoursError("No supported service timetable")
    branch = BRANCH_LINKS.get(listing_url(url))
    return Listing(branch.name if branch else name, schedules)
