# tests/test_schedule.py
"""Schedules change at local boundaries, even when Home Assistant runs abroad."""

from datetime import UTC, datetime
from unittest import TestCase

from custom_components.israel_clinic_hours.schedule import ISRAEL, HoursError, Week, parse_periods


class ScheduleTests(TestCase):
    def test_split_shift_and_exact_boundaries(self):
        week = Week.from_rows({2: parse_periods("07:30–12:30, 16:00–19:00")})
        for hour, minute, open_now, next_hour, next_min in [
            (7, 29, False, 7, 30),
            (7, 30, True, 12, 30),
            (12, 30, False, 16, 0),
            (16, 0, True, 19, 0),
        ]:
            now = datetime(2026, 12, 8, hour, minute, tzinfo=ISRAEL).astimezone(UTC)
            expected = datetime(2026, 12, 8, next_hour, next_min, tzinfo=ISRAEL)
            self.assertEqual(week.status(now), (open_now, expected))

    def test_overnight_and_overlaps_across_saturday(self):
        week = Week.from_rows({6: [(1320, 120)], 0: [(60, 180), (180, 240)]})
        self.assertEqual(week.formatted(0), ["00:00–04:00"])
        self.assertEqual(
            week.status(datetime(2026, 12, 12, 23, tzinfo=ISRAEL)),
            (True, datetime(2026, 12, 13, 4, tzinfo=ISRAEL)),
        )

    def test_always_open_or_closed_has_no_next_change(self):
        now = datetime(2026, 12, 10, tzinfo=UTC)
        self.assertEqual(Week.from_rows({d: [(0, 1440)] for d in range(7)}).status(now), (True, None))
        self.assertEqual(Week.from_rows({}).status(now), (False, None))

    def test_israel_dst_weekend(self):
        week = Week.from_rows({0: [(480, 900)]})
        for date, expected in [
            (datetime(2026, 3, 26, tzinfo=UTC), datetime(2026, 3, 29, 5, tzinfo=UTC)),
            (datetime(2026, 10, 22, tzinfo=UTC), datetime(2026, 10, 25, 6, tzinfo=UTC)),
        ]:
            self.assertEqual(week.status(date), (False, expected))

    def test_invalid_times_are_not_treated_as_closed(self):
        for value in ["by appointment", "08:00-88:00", "08:00-12:00, בתיאום מראש", "08:00-08:00", ""]:
            with self.subTest(value=value), self.assertRaises(HoursError):
                parse_periods(value)
