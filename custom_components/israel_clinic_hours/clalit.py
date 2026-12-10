# custom_components/israel_clinic_hours/clalit.py
"""Index the full public Clalit NearMe directory by its published clinic codes."""

from __future__ import annotations

import gzip
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .schedule import HoursError, Week, clean

ORIGIN = "https://nearme.clalit.co.il"
FEED_URL = ORIGIN + "/c.json"
NAV = ORIGIN + "/nav/"
BUNDLE = Path(__file__).with_name("clalit_catalogue.json.gz")
BUNDLE_DATE = datetime(2026, 12, 10, tzinfo=UTC)
CODE = re.compile(r"[0-9]{1,12}")


def branch_url(value: str) -> str:
    parts = urlsplit(value.strip())
    path = unquote(parts.path).strip("/")
    match = re.fullmatch(r"(?:nav/|[^/]+-)([0-9]{1,12})", path)
    if parts.scheme != "https" or parts.netloc.lower() != "nearme.clalit.co.il" or not match:
        raise HoursError("Expected a Clalit NearMe branch link")
    return NAV + match[1]


def city_key(name: str) -> str:
    return " ".join(clean(name).replace("-", " ").split())


@dataclass
class Clinic:
    code: str
    title: str
    city: str
    street: str
    category: int
    status: int
    shifts: object

    def week(self) -> Week:
        if self.status != 0:
            raise HoursError("Clalit flagged this record as inactive or changed")
        if not isinstance(self.shifts, list) or not self.shifts:
            raise HoursError("Clalit does not publish weekly hours for this ID")
        rows = {}
        for shift in self.shifts:
            if not isinstance(shift, list) or len(shift) < 3 or len(shift) % 2 != 1:
                raise HoursError("Unrecognized Clalit shift")
            if any(type(value) is not int for value in shift) or not 0 <= shift[0] <= 6:
                raise HoursError("Invalid Clalit day or time")
            for start, end in zip(shift[1::2], shift[2::2], strict=True):
                if not (0 <= start < 1440 and 0 <= end <= 1440 and start != end):
                    raise HoursError("Ambiguous Clalit opening interval")
                rows.setdefault(shift[0], []).append((start, end))
        return Week.from_rows(rows)


def parse_catalogue(body: str) -> dict[str, Clinic]:
    payload = json.loads(body)
    if not isinstance(payload, dict):
        raise HoursError("Unexpected Clalit feed")
    columns, records = payload.get("m"), payload.get("u")
    required = {"code", "title", "categories", "status", "address", "time"}
    if not isinstance(columns, list) or not all(isinstance(key, str) for key in columns):
        raise HoursError("Clalit column names missing")
    if not required.issubset(columns) or not isinstance(records, list):
        raise HoursError("Clalit directory schema changed")
    clinics = {}
    for values in records:
        if not isinstance(values, list):
            raise HoursError("Unexpected Clalit record")
        row = dict(zip(columns, values, strict=False))
        code = str(row.get("code", ""))
        if not CODE.fullmatch(code):
            continue
        address = row.get("address")
        city, street = (list(address) + ["", ""])[:2] if isinstance(address, list) else ("", "")
        if not all(isinstance(value, str) for value in (row.get("title"), city, street)):
            raise HoursError("Invalid Clalit branch details")
        clinic = Clinic(code, row["title"], city, street, row.get("categories"), row.get("status"), row.get("time"))
        if code in clinics and clinics[code] != clinic:
            raise HoursError(f"Conflicting Clalit records for ID {code}")
        clinics[code] = clinic
    if not clinics:
        raise HoursError("Clalit directory is empty")
    return clinics


def bundled_catalogue() -> dict[str, Clinic]:
    with gzip.open(BUNDLE, "rt", encoding="utf-8") as stream:
        return parse_catalogue(stream.read())
