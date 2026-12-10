# custom_components/israel_clinic_hours/schedule.py
"""Regular weekly opening hours in the branch's local time."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

ISRAEL = ZoneInfo("Asia/Jerusalem")
DAYS = ("sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday")
DAY_NAMES = ("ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת")
CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d"
PERIOD = re.compile(rf"({CLOCK})\s*-\s*({CLOCK}|24:00)")
CLOSED = {"סגור", "סגורה"}
type Span = tuple[int, int]


class HoursError(ValueError):
    """The directory did not supply an unambiguous weekly schedule."""


def clean(text: str) -> str:
    """Normalize punctuation and bidirectional marks used in Hebrew schedules."""
    return " ".join(text.translate(str.maketrans("–—־׳", "---'", "\u200e\u200f\u202a\u202b\u202c")).split())


def minutes(value: str) -> int:
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def parse_periods(value: str) -> list[Span]:
    """Read the entire cell to avoid accepting a partial or conditional schedule."""
    value = clean(value)
    if value in CLOSED:
        return []
    if value in {"24/7", "24 שעות", "פתוח 24 שעות", "פתוח 24 שעות ביממה"}:
        return [(0, 1440)]
    matches = list(PERIOD.finditer(value))
    if not matches or PERIOD.sub("", value).strip(" ,;/"):
        raise HoursError(f"Unrecognized hours: {value[:80]}")
    spans = [(minutes(m[1]), minutes(m[2])) for m in matches]
    if any(start == end for start, end in spans):
        raise HoursError("Ambiguous interval with identical endpoints")
    return spans


def clock(minute: int) -> str:
    return f"{minute // 60:02}:{minute % 60:02}"


def weekday(day: date) -> int:
    return (day.weekday() + 1) % 7


def local_midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, ISRAEL)


@dataclass(frozen=True)
class Week:
    """Seven days starting on Sunday, with overnight intervals split at midnight."""

    days: tuple[tuple[Span, ...], ...]

    @classmethod
    def from_rows(cls, rows: dict[int, list[Span]]) -> Week:
        parts: list[list[Span]] = [[] for _ in DAYS]
        for day, intervals in rows.items():
            for start, end in intervals:
                if end > start:
                    parts[day].append((start, end))
                else:
                    parts[day].append((start, 1440))
                    if end:
                        parts[(day + 1) % 7].append((0, end))

        days = []
        for intervals in parts:
            merged: list[Span] = []
            for start, end in sorted(intervals):
                if merged and start <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
                else:
                    merged.append((start, end))
            days.append(tuple(merged))
        return cls(tuple(days))

    def formatted(self, day: int) -> list[str]:
        return [f"{clock(start)}–{clock(end)}" for start, end in self.days[day]]

    def status(self, instant: datetime) -> tuple[bool, datetime | None]:
        """Return current state and the next actual change, including across midnight."""
        now = instant.astimezone(UTC)
        today = now.astimezone(ISRAEL).date()
        periods: list[tuple[datetime, datetime]] = []
        for offset in range(-1, 10):
            day = today + timedelta(days=offset)
            midnight = local_midnight(day)
            for start, end in self.days[weekday(day)]:
                begin = (midnight + timedelta(minutes=start)).astimezone(UTC)
                finish = (midnight + timedelta(minutes=end)).astimezone(UTC)
                if begin >= finish:
                    continue
                if periods and begin <= periods[-1][1]:
                    periods[-1] = (periods[-1][0], max(periods[-1][1], finish))
                else:
                    periods.append((begin, finish))
        horizon = local_midnight(today + timedelta(days=9)).astimezone(UTC)
        for start, end in periods:
            if start <= now < end:
                return True, end if end < horizon else None
            if start > now:
                return False, start
        return False, None
