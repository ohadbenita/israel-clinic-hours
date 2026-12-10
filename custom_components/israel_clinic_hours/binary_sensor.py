# custom_components/israel_clinic_hours/binary_sensor.py
"""Whether a service is within its published regular hours."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.util import dt as dt_util

from .entity import HoursEntity, add_services

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    add_services(entry, async_add_entities, (OpenNow,))


class OpenNow(HoursEntity, BinarySensorEntity):
    metric = "open"

    @property
    def is_on(self) -> bool | None:
        return self.week.status(dt_util.utcnow())[0] if self.week else None
