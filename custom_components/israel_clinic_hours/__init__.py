# custom_components/israel_clinic_hours/__init__.py
"""Israel Clinic Hours."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from . import clalit
from .coordinator import HoursCoordinator, snapshot_store
from .directory import KINDS, preferred_url

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]
type ClinicEntry = ConfigEntry[list[HoursCoordinator]]


async def async_setup_entry(hass: HomeAssistant, entry: ClinicEntry) -> bool:
    separate_pharmacy = entry.data.get("pharmacy_url")
    if not separate_pharmacy and preferred_url(entry.data["url"]) == clalit.NAV + "94510":
        separate_pharmacy = clalit.NAV + "94511"
    kinds = tuple(kind for kind in KINDS if kind != "pharmacy") if separate_pharmacy else KINDS
    main = HoursCoordinator(hass, entry, entry.data["url"], kinds)
    await main.async_load_snapshot()
    await main.async_config_entry_first_refresh()
    sources = [main]
    if separate_pharmacy:
        pharmacy = HoursCoordinator(hass, entry, separate_pharmacy, ("pharmacy",))
        # The branch can remain available during a separate pharmacy directory outage.
        await pharmacy.async_load_snapshot()
        await pharmacy.async_refresh()
        sources.append(pharmacy)
    entry.runtime_data = sources
    for source in sources:
        entry.async_on_unload(source.async_add_listener(source.schedule_clock))
        entry.async_on_unload(source.stop_clock)
        source.schedule_clock()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ClinicEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ClinicEntry) -> None:
    for role in ("branch", "pharmacy"):
        await snapshot_store(hass, entry.entry_id, role).async_remove()
