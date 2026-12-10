# custom_components/israel_clinic_hours/entity.py
"""Expose the services the selected branch actually publishes."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ClinicEntry
from .const import DOMAIN
from .coordinator import HoursCoordinator
from .directory import FUNDS
from .schedule import Week


@callback
def add_services(entry: ClinicEntry, async_add_entities, entity_classes) -> None:
    """Discover newly published schedules on the next directory refresh."""
    seen = set()

    @callback
    def discover() -> None:
        entities = []
        for source in entry.runtime_data:
            for kind in source.kinds:
                if kind in seen or not (source.data and kind in source.data.schedules):
                    continue
                seen.add(kind)
                entities.extend(cls(source, entry, kind) for cls in entity_classes)
        if entities:
            async_add_entities(entities)

    for source in entry.runtime_data:
        entry.async_on_unload(source.async_add_listener(discover))
    discover()


class HoursEntity(CoordinatorEntity[HoursCoordinator]):
    _attr_has_entity_name = True
    metric: str

    def __init__(self, source: HoursCoordinator, entry: ClinicEntry, kind: str) -> None:
        super().__init__(source)
        self.kind = kind
        self._attr_translation_key = f"{kind}_{self.metric}"
        self._attr_unique_id = f"{entry.entry_id}_{kind}_{self.metric}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=FUNDS[source.fund],
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=entry.data["url"],
        )

    @property
    def attribution(self) -> str:
        return f"Data from {self.source_url.split('/')[2]}"

    @property
    def source_url(self) -> str:
        listing = self.coordinator.data
        return listing.source_url if listing and listing.source_url else self.coordinator.url

    @property
    def week(self) -> Week | None:
        data = self.coordinator.data
        return data.schedules.get(self.kind) if data else None

    @property
    def available(self) -> bool:
        return super().available and self.week is not None

    @property
    def extra_state_attributes(self) -> dict:
        snapshot = self.coordinator.snapshot
        return {
            "source_url": self.source_url,
            "source_status": self.coordinator.source_status,
            "schedule_read_at": snapshot.checked.isoformat() if snapshot else None,
            "schedule_type": "regular_weekly",
        }
