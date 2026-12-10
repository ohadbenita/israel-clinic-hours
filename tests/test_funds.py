# tests/test_funds.py
"""Exercise both first-party formats and the complete dated Clalit fallback."""

import csv
import json
from pathlib import Path
from unittest import TestCase

from custom_components.israel_clinic_hours import clalit, maccabi
from custom_components.israel_clinic_hours.directory import listing_identity, listing_url, parse_listing
from custom_components.israel_clinic_hours.schedule import HoursError

FIXTURES = Path(__file__).parent / "fixtures"


class FundDirectoryTests(TestCase):
    def test_full_id_export_and_real_split_shifts(self):
        records = clalit.bundled_catalogue()
        with (FIXTURES.parents[1] / "data" / "clalit-ids.csv").open(encoding="utf-8") as stream:
            exported = [row["code"] for row in csv.DictReader(stream)]
        self.assertEqual(len(exported), len(records))
        self.assertEqual(set(exported), records.keys())
        self.assertEqual(len(records), 6915)
        clinic = records["94510"].week()
        self.assertEqual(clinic.formatted(0), ["07:00–12:00", "16:00–19:00"])
        self.assertEqual(clinic.formatted(4), ["07:00–12:00"])
        self.assertEqual(records["94511"].category, 401)
        self.assertEqual(records["94511"].week().formatted(3), [])
        self.assertEqual(listing_url(clalit.ORIGIN + "/רופאים-עצמאיים-להבים-94510?lat=0"), clalit.NAV + "94510")

    def test_column_order_and_missing_or_ambiguous_hours(self):
        columns = ["title", "address", "code", "time", "status", "categories"]
        values = ["בדיקה", ["להבים"], 100, [[2, 480, 600, 660, 720, 780, 900, 1000, 1100]], 0, 102]

        def record():
            return clalit.parse_catalogue(json.dumps({"m": columns, "u": [values]}))["100"]

        self.assertEqual(len(record().week().formatted(2)), 4)
        for shifts in ([], [[0, 480, 480]], [[3, 480, 600, 720]], [[8, 480, 600]]):
            values[3] = shifts
            with self.assertRaises(HoursError):
                record().week()

    def test_maccabi_uses_in_person_schedule_and_stable_item_identity(self):
        markup = (FIXTURES / "maccabi_lehavim.html").read_text()
        item = parse_listing(markup, maccabi.LEHAVIM, "maccabi")
        self.assertEqual(item.name, "מרכז רפואי להבים")
        self.assertEqual(item.schedules["branch"].formatted(0), ["08:00–12:00", "16:00–19:00"])
        self.assertEqual(item.schedules["branch"].formatted(6), [])
        self.assertEqual(listing_identity(maccabi.LEHAVIM), maccabi.LEHAVIM.partition("&")[0])
        for bad in (markup.replace("שעות פעילות", "מענה טלפוני"), markup.replace("שבועית", "פעם בחודש")):
            with self.assertRaises(HoursError):
                parse_listing(bad, maccabi.LEHAVIM, "maccabi")
