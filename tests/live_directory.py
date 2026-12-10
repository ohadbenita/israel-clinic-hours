# tests/live_directory.py
"""Opt-in smoke tests for directory layout changes, independent of fixture-based CI."""

import pytest
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.israel_clinic_hours.client import read_listing, search_city


@pytest.mark.parametrize(
    ("fund", "url", "services"),
    [
        ("clalit", "https://baseek.me/service/clalit-marafat-sharonit-lehavim/", {"reception"}),
        ("maccabi", "https://baseek.me/service/maccabi-merkaz-refui-lehavim/", {"branch"}),
        ("leumit", "https://baseek.me/service/leumit-snif-majar/", {"reception", "pharmacy"}),
        ("meuhedet", "https://openinghours.co.il/מאוחדת-עמוס-ירקוני-8-באר-שבע", {"branch"}),
    ],
)
async def test_live_listing(hass, fund, url, services):
    listing = await read_listing(hass, async_get_clientsession(hass), url, fund)
    assert services <= listing.schedules.keys()
    assert any(listing.schedules[key].formatted(day) for key in services for day in range(7))


async def test_live_city_lookup(hass):
    branches = await search_city(hass, async_get_clientsession(hass), "באר שבע", "clalit")
    assert branches
