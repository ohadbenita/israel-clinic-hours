# tests/live_directory.py
"""Opt-in network checks on a real event loop, outside the HA fixture sandbox."""

from unittest import IsolatedAsyncioTestCase

from aiohttp import ClientSession

from custom_components.israel_clinic_hours import maccabi
from custom_components.israel_clinic_hours.client import fetch_page, read_listing
from custom_components.israel_clinic_hours.directory import city_url, find_branches


class LiveDirectoryTests(IsolatedAsyncioTestCase):
    async def check_listing(self, fund, url, services):
        async with ClientSession() as session:
            listing = await read_listing(session, url, fund)
        self.assertLessEqual(services, listing.schedules.keys())
        for service in services:
            self.assertTrue(any(listing.schedules[service].days), listing.name)

    async def test_clalit_reception(self):
        await self.check_listing("clalit", "https://baseek.me/service/clalit-marafat-sharonit-lehavim/", {"reception"})

    async def test_maccabi_branch(self):
        await self.check_listing("maccabi", "https://baseek.me/service/maccabi-merkaz-refui-lehavim/", {"branch"})

    async def test_official_maccabi_branch(self):
        await self.check_listing("maccabi", maccabi.LEHAVIM, {"branch"})

    async def test_leumit_pharmacy_and_reception(self):
        await self.check_listing("leumit", "https://baseek.me/service/leumit-snif-majar/", {"reception", "pharmacy"})

    async def test_meuhedet_branch(self):
        await self.check_listing("meuhedet", "https://openinghours.co.il/מאוחדת-עמוס-ירקוני-8-באר-שבע", {"branch"})

    async def test_clalit_city_lookup(self):
        async with ClientSession() as session:
            page = await fetch_page(session, city_url("באר שבע"))
            self.assertTrue(find_branches(page, "clalit"))
