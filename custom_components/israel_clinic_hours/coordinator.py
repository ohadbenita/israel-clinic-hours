# custom_components/israel_clinic_hours/coordinator.py
"""Refresh one source daily and notify Home Assistant at local schedule boundaries."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .client import DirectoryUnavailable, read_listing
from .const import DOMAIN
from .directory import Listing
from .schedule import ISRAEL, HoursError, local_midnight
from .snapshot import Snapshot

_LOGGER = logging.getLogger(__name__)


def snapshot_store(hass: HomeAssistant, entry_id: str, role: str) -> Store:
    return Store(hass, 1, f"{DOMAIN}.{entry_id}.{role}", atomic_writes=True)


class HoursCoordinator(DataUpdateCoordinator[Listing]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, url: str, kinds: tuple[str, ...]) -> None:
        super().__init__(hass, _LOGGER, name=entry.title, config_entry=entry, update_interval=timedelta(days=1))
        self.url = url
        self.fund = entry.data["fund"]
        self.kinds = kinds
        role = "branch" if url == entry.data["url"] else "pharmacy"
        self.store = snapshot_store(hass, entry.entry_id, role)
        self.snapshot = Snapshot.decode(entry.data.get("snapshots", {}).get(url), url)
        self.source_status = "unavailable"
        self._cancel_clock: Callable[[], None] | None = None

    async def async_load_snapshot(self) -> None:
        try:
            stored = Snapshot.decode(await self.store.async_load(), self.url)
        except HomeAssistantError as err:
            _LOGGER.warning("Could not read saved clinic hours: %s", err)
            return
        if stored and (not self.snapshot or stored.checked > self.snapshot.checked):
            self.snapshot = stored

    async def _async_update_data(self) -> Listing:
        try:
            listing = await read_listing(async_get_clientsession(self.hass), self.url, self.fund)
        except (HoursError, DirectoryUnavailable) as err:
            if self.snapshot is None:
                raise UpdateFailed(str(err)) from err
            if self.source_status == "live":
                _LOGGER.warning("Using saved hours for %s after a failed refresh: %s", self.snapshot.listing.name, err)
            self.source_status = {"file": "saved_page", "bundled": "bundled"}.get(self.snapshot.origin, "cached")
            return self.snapshot.listing
        checked = listing.read_at or dt_util.utcnow()
        if listing.source_status != "live":
            if (
                self.snapshot
                and self.snapshot.checked >= checked
                and self.snapshot.listing.source_url == listing.source_url
            ):
                self.source_status = {"file": "saved_page", "bundled": "bundled"}.get(self.snapshot.origin, "cached")
                return self.snapshot.listing
            self.snapshot = Snapshot(listing, checked, listing.source_status)
            self.source_status = listing.source_status
            return listing
        self.snapshot = Snapshot(listing, checked, "live")
        self.source_status = "live"
        try:
            await self.store.async_save(self.snapshot.encode(self.url))
        except HomeAssistantError as err:
            _LOGGER.warning("Could not save clinic hours: %s", err)
        return listing

    @callback
    def schedule_clock(self) -> None:
        self.stop_clock()
        if not self.last_update_success or not self.data:
            return
        now = dt_util.utcnow()
        deadlines = [local_midnight(now.astimezone(ISRAEL).date() + timedelta(days=1))]
        for kind in self.kinds:
            if week := self.data.schedules.get(kind):
                _, change = week.status(now)
                if change:
                    deadlines.append(change)
        self._cancel_clock = async_track_point_in_utc_time(self.hass, self._tick, min(deadlines))

    @callback
    def _tick(self, _now) -> None:
        self._cancel_clock = None
        self.async_update_listeners()

    @callback
    def stop_clock(self) -> None:
        if self._cancel_clock:
            self._cancel_clock()
            self._cancel_clock = None
