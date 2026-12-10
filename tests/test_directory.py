# tests/test_directory.py
"""Small HTML fixtures preserve the published Hebrew rows of representative listings."""

from pathlib import Path
from unittest import TestCase

from custom_components.israel_clinic_hours.directory import city_url, find_branches, listing_url, parse_listing
from custom_components.israel_clinic_hours.schedule import HoursError

FIXTURES = Path(__file__).parent / "fixtures"
CLALIT = "https://baseek.me/service/clalit-marafat-sharonit-lehavim/"
LEUMIT = "https://baseek.me/service/leumit-snif-majar/"
MEUHEDET = "https://openinghours.co.il/מאוחדת-עמוס-ירקוני-8-באר-שבע"


class DirectoryTests(TestCase):
    def test_clalit_distinguishes_reception_from_lab(self):
        result = parse_listing((FIXTURES / "clalit_sharonit.html").read_text(), CLALIT, "clalit")
        self.assertEqual(set(result.schedules), {"reception"})
        self.assertEqual(result.schedules["reception"].formatted(2), ["07:30–12:30", "16:00–19:00"])
        self.assertEqual(result.schedules["reception"].formatted(3), [])

    def test_leumit_pharmacy_is_independent(self):
        markup = (FIXTURES / "leumit_maghar.html").read_text()
        original = parse_listing(markup, LEUMIT, "leumit")
        self.assertEqual(set(original.schedules), {"reception", "pharmacy"})
        morning = markup.rsplit("16:00–19:00", 1)
        changed = parse_listing("15:00–17:00".join(morning), LEUMIT, "leumit")
        self.assertEqual(changed.schedules["pharmacy"].formatted(4)[1], "15:00–17:00")
        self.assertEqual(changed.schedules["reception"].formatted(4)[1], "16:00–19:00")

    def test_maccabi_grouped_days_and_telephone_hours(self):
        page = (
            "<h1>מכבי - מרכז רפואי להבים</h1><h2>שעות פעילות</h2><div>שעות פעילות</div>"
            "<div>ג׳–ד׳08:00–12:00, 16:00–19:00</div><div>מענה טלפוני</div><div>א׳–ה׳08:00–11:00</div>"
        )
        result = parse_listing(page, "https://baseek.me/service/maccabi-merkaz-refui-lehavim/", "maccabi")
        self.assertEqual(set(result.schedules), {"branch"})
        self.assertEqual(result.schedules["branch"].formatted(3), ["08:00–12:00", "16:00–19:00"])
        self.assertEqual(result.schedules["branch"].formatted(0), [])

    def test_meuhedet_week_and_missing_rows(self):
        page = (FIXTURES / "meuhedet_beersheba.html").read_text()
        week = parse_listing(page, MEUHEDET, "meuhedet").schedules["branch"]
        self.assertEqual(week.formatted(0), ["08:00–12:30", "16:00–19:00"])
        self.assertEqual(week.formatted(6), [])
        for invalid in (page.replace("יום שבת", ""), page.replace("8:00-16:00", "בתיאום"), "<h1>מאוחדת</h1>"):
            with self.subTest(invalid=invalid), self.assertRaises(HoursError):
                parse_listing(invalid, MEUHEDET, "meuhedet")

    def test_separate_pharmacy_page(self):
        page = (FIXTURES / "meuhedet_beersheba.html").read_text().replace("מאוחדת עמוס", "בית מרקחת מאוחדת עמוס")
        self.assertEqual(set(parse_listing(page, MEUHEDET, "meuhedet").schedules), {"pharmacy"})

    def test_city_lookup_and_url_canonicalization(self):
        page = '<a href="/כללית-להבים">כללית <span>להבים, מרכז</span></a><a href="/מכבי-להבים">מכבי להבים</a>'
        self.assertEqual(list(find_branches(page, "clalit").values()), ["כללית להבים, מרכז"])
        self.assertEqual(listing_url(CLALIT.rstrip("/") + "?utm_source=test"), CLALIT)
        self.assertEqual(listing_url(listing_url(MEUHEDET)), listing_url(MEUHEDET))
        self.assertIn("/category/", city_url("באר שבע"))

    def test_reject_untrusted_pages_and_wrong_fund(self):
        for url in (
            "http://baseek.me/service/clalit/",
            "https://baseek.me@localhost/service/clalit/",
            "https://baseek.me:443/service/clalit/",
            "https://elsewhere.co.il/x",
            "https://baseek.me/service/%2e%2e",
            "https://openinghours.co.il/%2Fetc%2Fpasswd",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                listing_url(url)
        with self.assertRaises(HoursError):
            parse_listing((FIXTURES / "clalit_sharonit.html").read_text(), CLALIT, "maccabi")
