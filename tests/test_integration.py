# tests/test_integration.py
"""Exercise the config flow, coordinator, entity registry, boundaries and unloading."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.israel_clinic_hours import clalit
from custom_components.israel_clinic_hours.client import DirectoryUnavailable, search_city
from custom_components.israel_clinic_hours.const import DOMAIN
from custom_components.israel_clinic_hours.directory import Listing
from custom_components.israel_clinic_hours.schedule import HoursError, Week

URL = "https://baseek.me/service/clalit-test/"
PHARMACY = "https://baseek.me/service/clalit-test-pharmacy/"
WEEK = Week.from_rows({2: [(480, 720), (960, 1140)]})
CLINIC = Listing("כללית - מרפאת בדיקה", {"reception": WEEK})
READ = f"custom_components.{DOMAIN}.coordinator.read_listing"
FLOW = f"custom_components.{DOMAIN}.config_flow"


@pytest.mark.parametrize("error", [DirectoryUnavailable(), HoursError("Listing not found")])
async def test_city_index_failure_only_falls_back_for_a_known_city_and_fund(hass, error):
    session = async_get_clientsession(hass)
    with patch(f"custom_components.{DOMAIN}.client.fetch_page", side_effect=error):
        options = await search_city(session, " להבים ", "clalit")
        assert clalit.NAV + "94510" in options and clalit.NAV + "94511" in options
        with pytest.raises(type(error)):
            await search_city(session, "עיר לדוגמה", "leumit")


async def test_lehavim_independent_doctors_setup(hass):
    fetch = AsyncMock(side_effect=DirectoryUnavailable)
    with patch(f"custom_components.{DOMAIN}.client.fetch_page", fetch):
        flow = hass.config_entries.flow
        fid = (await flow.async_init(DOMAIN, context={"source": "user"}))["flow_id"]
        await flow.async_configure(fid, {"fund": "clalit"})
        step = await flow.async_configure(fid, {"city": "להבים"})
        options = next(iter(step["data_schema"].schema.values())).config["options"]
        assert any(choice["value"] == clalit.NAV + "94780" for choice in options)
        result = await flow.async_configure(fid, {"branch": clalit.NAV + "94510"})
        await hass.async_block_till_done()
        assert result["title"] == "רופאים עצמאיים - להבים"
        entry = result["result"]
        clinic, pharmacy = entry.runtime_data
        assert clinic.source_status == pharmacy.source_status == "bundled"
        assert clinic.data.schedules["branch"].formatted(0) == ["07:00–12:00", "16:00–19:00"]
        assert pharmacy.data.schedules["pharmacy"].formatted(1) == ["08:00–12:00", "16:00–19:00"]
        fetch.assert_awaited_once_with(async_get_clientsession(hass), clalit.FEED_URL)
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_city_setup_and_duplicate(hass):
    with (
        patch(f"{FLOW}.search_city", return_value={URL: CLINIC.name}),
        patch(f"{FLOW}.read_listing", return_value=CLINIC),
        patch(READ, return_value=CLINIC),
    ):
        flow = hass.config_entries.flow
        start = await flow.async_init(DOMAIN, context={"source": "user"})
        fid = start["flow_id"]
        assert (await flow.async_configure(fid, {"fund": "clalit"}))["step_id"] == "location"
        assert (await flow.async_configure(fid, {"city": "להבים"}))["step_id"] == "branch"
        result = await flow.async_configure(fid, {"branch": URL})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        assert result["data"] == {"fund": "clalit", "url": URL}
        await hass.async_block_till_done()
        other = await flow.async_init(DOMAIN, context={"source": "user"})
        fid = other["flow_id"]
        await flow.async_configure(fid, {"fund": "clalit"})
        assert (await flow.async_configure(fid, {"url": URL + "?source=share"}))["reason"] == "already_configured"


async def test_missing_schedule_and_retry(hass):
    flow = hass.config_entries.flow
    fid = (await flow.async_init(DOMAIN, context={"source": "user"}))["flow_id"]
    await flow.async_configure(fid, {"fund": "clalit"})
    with patch(f"{FLOW}.read_listing", side_effect=DirectoryUnavailable):
        result = await flow.async_configure(fid, {"url": URL})
        assert result["errors"] == {"base": "cannot_connect"}
    with patch(f"{FLOW}.read_listing", return_value=CLINIC):
        result = await flow.async_configure(fid, {"url": URL, "pharmacy_url": PHARMACY})
        assert result["errors"] == {"pharmacy_url": "invalid_pharmacy"}


async def test_boundary_without_refetch_and_independent_pharmacy(hass, freezer):
    entry = MockConfigEntry(
        domain=DOMAIN, title=CLINIC.name, data={"url": URL, "fund": "clalit", "pharmacy_url": PHARMACY}
    )
    entry.add_to_hass(hass)
    start = datetime(2026, 12, 8, 9, 59, tzinfo=UTC)
    freezer.move_to(start)
    read = AsyncMock(side_effect=[CLINIC, DirectoryUnavailable(), Listing("בית מרקחת", {"pharmacy": WEEK})])
    with patch(READ, read):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)

        def state(platform, key):
            entity_id = registry.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")
            return hass.states.get(entity_id) if entity_id else None

        assert state("binary_sensor", "reception_open").state == STATE_ON
        today = state("sensor", "reception_today")
        assert today.attributes["weekly_hours"]["tuesday"] == ["08:00–12:00", "16:00–19:00"]
        assert state("sensor", "reception_next_change").state == "2026-12-08T10:00:00+00:00"
        freezer.move_to(start + timedelta(minutes=1))
        async_fire_time_changed(hass, start + timedelta(minutes=1))
        await hass.async_block_till_done()
        assert state("binary_sensor", "reception_open").state == STATE_OFF
        assert read.await_count == 2
        await entry.runtime_data[1].async_refresh()
        await hass.async_block_till_done()
        assert state("binary_sensor", "pharmacy_open").state == STATE_OFF
        with patch(READ, side_effect=DirectoryUnavailable):
            await entry.runtime_data[1].async_refresh()
        assert state("binary_sensor", "pharmacy_open").state == STATE_OFF
        assert state("binary_sensor", "pharmacy_open").attributes["source_status"] == "cached"
        assert state("binary_sensor", "reception_open").state == STATE_OFF
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_saved_page_import_survives_outage_and_can_be_reconfigured(hass):
    url = "https://baseek.me/service/clalit-marafat-sharonit-lehavim/"
    file_id = "4d78d577-245b-4a7a-b16c-419a27c0b348"
    fixture = Path(__file__).parent / "fixtures" / "clalit_sharonit.html"

    @contextmanager
    def uploaded(_hass, _file_id):
        yield fixture

    with (
        patch("homeassistant.components.file_upload.process_uploaded_file", uploaded),
        patch(READ, side_effect=DirectoryUnavailable),
    ):
        flow = hass.config_entries.flow
        fid = (await flow.async_init(DOMAIN, context={"source": "user"}))["flow_id"]
        form = await flow.async_configure(fid, {"fund": "clalit", "saved_pages": True})
        assert form["step_id"] == "saved"
        result = await flow.async_configure(fid, {"url": url, "page": file_id})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.runtime_data[0].source_status == "saved_page"
        assert entry.runtime_data[0].data.schedules["reception"].formatted(2) == ["07:30–12:30", "16:00–19:00"]
        existing = await flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
        result = await flow.async_configure(existing["flow_id"], {"url": url, "page": file_id})
        assert result["reason"] == "reconfigure_successful"
        await hass.async_block_till_done()
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_live_cache_survives_restart(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"url": URL, "fund": "clalit"})
    entry.add_to_hass(hass)
    with patch(READ, return_value=CLINIC):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.runtime_data[0].source_status == "live"
    assert await hass.config_entries.async_unload(entry.entry_id)
    with patch(READ, side_effect=DirectoryUnavailable):
        assert await hass.config_entries.async_setup(entry.entry_id)
        assert entry.runtime_data[0].source_status == "cached"
        assert entry.runtime_data[0].data == CLINIC
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_concurrent_official_lookups_prefer_one_live_feed(hass):
    import asyncio
    import json

    from custom_components.israel_clinic_hours.client import read_listing

    session = async_get_clientsession(hass)
    columns = ["code", "title", "categories", "status", "address", "time"]
    values = [94510, "עדכון כללית", 112, 0, ["להבים", "מרכז"], [[0, 600, 660]]]
    fetch = AsyncMock(return_value=json.dumps({"m": columns, "u": [values]}))
    with patch(f"custom_components.{DOMAIN}.client.fetch_page", fetch):
        first, second = await asyncio.gather(*(read_listing(session, clalit.NAV + "94510", "clalit") for _ in range(2)))
        assert first == second
        assert first.source_status == "live"
        assert first.schedules["branch"].formatted(0) == ["10:00–11:00"]
        fetch.assert_awaited_once_with(session, clalit.FEED_URL)
