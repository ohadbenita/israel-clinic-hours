# custom_components/israel_clinic_hours/sensor.py
"""Human-readable schedules and timestamps for automations."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.util import dt as dt_util

from .entity import HoursEntity, add_services
from .schedule import DAYS, ISRAEL, weekday

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    add_services(entry, async_add_entities, (Today, NextChange))


class Today(HoursEntity, SensorEntity):
    metric = "today"

    @property
    def native_value(self) -> str | None:
        if not (week := self.week):
            return None
        times = week.formatted(weekday(dt_util.utcnow().astimezone(ISRAEL).date()))
        return ", ".join(times) if times else "closed"

    @property
    def extra_state_attributes(self) -> dict:
        if not (week := self.week):
            return {}
        return {
            "weekly_hours": {name: week.formatted(i) for i, name in enumerate(DAYS)},
            "time_zone": ISRAEL.key,
            "source_url": self.coordinator.url,
        }


class NextChange(HoursEntity, SensorEntity):
    metric = "next_change"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        return self.week.status(dt_util.utcnow())[1] if self.week else None
