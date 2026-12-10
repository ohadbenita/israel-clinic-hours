# custom_components/israel_clinic_hours/snapshot.py
"""Keep only the parsed public hours from a saved listing."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from . import maccabi
from .directory import KINDS, Listing, listing_identity, listing_url, parse_listing
from .schedule import Week


@dataclass(frozen=True)
class Snapshot:
    listing: Listing
    checked: datetime
    origin: str

    def encode(self, url: str) -> dict:
        return {
            "url": url,
            "checked": self.checked.isoformat(),
            "origin": self.origin,
            "name": self.listing.name,
            "source_url": self.listing.source_url,
            "schedules": {key: week.days for key, week in self.listing.schedules.items()},
        }

    @classmethod
    def decode(cls, data: dict | None, url: str) -> Snapshot | None:
        if not isinstance(data, dict) or data.get("url") != url:
            return None
        try:
            name, origin = data["name"], data["origin"]
            checked = datetime.fromisoformat(data["checked"])
            weeks = {}
            if not isinstance(name, str) or not name.strip():
                return None
            if checked.tzinfo is None or origin not in {"live", "file"}:
                return None
            for key, days in data["schedules"].items():
                if key not in KINDS or len(days) != 7:
                    return None
                for spans in days:
                    if any(not (type(a) is int and type(b) is int and 0 <= a < b <= 1440) for a, b in spans):
                        return None
                weeks[key] = Week.from_rows(dict(enumerate(days)))
            source = data.get("source_url")
            if source is not None:
                source = listing_url(source)
            return cls(Listing(name, weeks, source), checked, origin) if weeks else None
        except AttributeError, IndexError, KeyError, TypeError, ValueError:
            return None


def read_upload(hass, file_id: str, address: str, fund: str) -> Snapshot:
    """Consume HA's temporary upload on an executor and discard the original HTML."""
    from homeassistant.components.file_upload import process_uploaded_file

    from .directory import document
    from .schedule import HoursError

    with process_uploaded_file(hass, file_id) as path:
        with path.open("rb") as stream:
            raw = stream.read(3_000_001)
    if len(raw) > 3_000_000:
        raise HoursError("Listing is too large")
    page = raw.decode("utf-8-sig")
    urls = document(page).xpath("//link[@rel='canonical']/@href | //meta[@property='og:url']/@content")
    if urls:
        canonical = urls[0]
        if address.startswith(maccabi.ORIGIN + "/") and canonical.startswith("http://"):
            canonical = "https://" + canonical.removeprefix("http://")
        if listing_identity(listing_url(canonical)) != listing_identity(address):
            raise HoursError("Saved page does not match the branch URL")
    return Snapshot(parse_listing(page, address, fund), datetime.now(UTC), "file")
