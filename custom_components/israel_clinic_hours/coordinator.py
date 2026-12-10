# custom_components/israel_clinic_hours/coordinator.py
"""Refresh one source daily and notify Home Assistant at local schedule boundaries."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .client import DirectoryUnavailable, read_listing
from .directory import Listing
from .schedule import ISRAEL, HoursError, local_midnight

_LOGGER = logging.getLogger(__name__)


class HoursCoordinator(DataUpdateCoordinator[Listing]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, url: str, kinds: tuple[str, ...]) -> None:
        super().__init__(hass, _LOGGER, name=entry.title, config_entry=entry, update_interval=timedelta(days=1))
        self.url = url
        self.fund = entry.data["fund"]
        self.kinds = kinds
        self._cancel_clock: Callable[[], None] | None = None

    async def _async_update_data(self) -> Listing:
        try:
            return await read_listing(self.hass, async_get_clientsession(self.hass), self.url, self.fund)
        except (HoursError, DirectoryUnavailable) as err:
            raise UpdateFailed(str(err)) from err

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
