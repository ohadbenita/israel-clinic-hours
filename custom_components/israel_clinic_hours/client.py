# custom_components/israel_clinic_hours/client.py
"""Asynchronous reads of public directory pages."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from weakref import WeakKeyDictionary

from aiohttp import ClientError, ClientSession, ClientTimeout

from . import clalit, maccabi
from .directory import (
    BRANCH_LINKS,
    Listing,
    city_url,
    document,
    find_branches,
    listing_url,
    parse_listing,
    preferred_url,
)
from .schedule import HoursError


class DirectoryUnavailable(Exception):
    """The directory could not be reached."""


class ClalitFeed:
    """Share one feed download between all setup flows and coordinators on a session."""

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.expires = 0.0
        self.clinics: dict[str, clalit.Clinic] = {}
        self.origin = "bundled"
        self.checked = clalit.BUNDLE_DATE

    async def refresh(self, session: ClientSession) -> None:
        async with self.lock:
            if time.monotonic() < self.expires:
                return
            try:
                body = await fetch_page(session, clalit.FEED_URL)
                self.clinics = await asyncio.to_thread(clalit.parse_catalogue, body)
            except DirectoryUnavailable, ValueError:
                if not self.clinics:
                    self.clinics = await asyncio.to_thread(clalit.bundled_catalogue)
                if self.origin == "live":
                    self.origin = "cached"
                self.expires = time.monotonic() + 900
                return
            self.checked = datetime.now(UTC)
            self.origin = "live"
            self.expires = time.monotonic() + 24 * 3600


_feeds: WeakKeyDictionary[ClientSession, ClalitFeed] = WeakKeyDictionary()


async def clalit_feed(session: ClientSession) -> ClalitFeed:
    if session not in _feeds:
        _feeds[session] = ClalitFeed()
    feed = _feeds[session]
    await feed.refresh(session)
    return feed


async def fetch_page(session: ClientSession, url: str) -> str:
    try:
        async with session.get(
            url,
            allow_redirects=False,
            timeout=ClientTimeout(total=20),
            headers={"User-Agent": "IsraelClinicHours/2026.12.0 (+https://github.com/ohadbenita/israel-clinic-hours)"},
        ) as response:
            if response.status in {404, 410}:
                raise HoursError("Listing not found")
            if response.status != 200:
                raise DirectoryUnavailable(f"Directory returned HTTP {response.status}")
            body = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                body.extend(chunk)
                if len(body) > (16_000_000 if url == clalit.FEED_URL else 3_000_000):
                    raise HoursError("Directory page exceeds size limit")
            return body.decode("utf-8-sig")
    except (ClientError, TimeoutError) as err:
        raise DirectoryUnavailable("Directory request failed") from err
    except UnicodeDecodeError as err:
        raise HoursError("Unexpected page encoding") from err


async def read_listing(session: ClientSession, url: str, fund: str) -> Listing:
    address = preferred_url(listing_url(url))
    if address.startswith(clalit.NAV):
        if fund != "clalit":
            raise HoursError("This branch belongs to Clalit")
        feed = await clalit_feed(session)
        record = feed.clinics.get(address.rsplit("/", 1)[1])
        if record is None:
            if feed.origin == "live":
                return Listing(address.rsplit("/", 1)[1], {}, address, feed.origin, feed.checked)
            raise HoursError("Unknown Clalit clinic code")
        kind = "pharmacy" if record.category == 401 else "branch"
        schedules = {} if record.status or not record.shifts else {kind: record.week()}
        return Listing(record.title.strip(), schedules, address, feed.origin, feed.checked)
    page = await fetch_page(session, address)
    return await asyncio.to_thread(parse_listing, page, address, fund)


async def maccabi_matches(session: ClientSession, url: str, city: str) -> dict[str, str]:
    try:
        page = await fetch_page(session, url)
        root = await asyncio.to_thread(document, page)
        return await asyncio.to_thread(maccabi.sitemap_matches, root, city)
    except DirectoryUnavailable, HoursError:
        return {}


async def search_city(session: ClientSession, city: str, fund: str) -> dict[str, str]:
    city = city.strip()
    if fund == "clalit":
        feed = await clalit_feed(session)
        matches = {}
        key = clalit.city_key(city)
        for clinic in feed.clinics.values():
            if clalit.city_key(clinic.city) != key:
                continue
            try:
                clinic.week()
            except HoursError:
                continue
            matches[clalit.NAV + clinic.code] = f"{clinic.title.strip()} · {clinic.street} ({clinic.code})"
        if matches:
            return matches
    if fund == "maccabi":
        indexes = await asyncio.gather(*(maccabi_matches(session, url, city) for url in maccabi.SITEMAPS))
        if matches := {url: name for index in indexes for url, name in index.items()}:
            return matches
    address = city_url(city)
    known = {url: branch.name for url, branch in BRANCH_LINKS.items() if branch.city == city and branch.fund == fund}
    try:
        page = await fetch_page(session, address)
        results = await asyncio.to_thread(find_branches, page, fund)
    except DirectoryUnavailable, HoursError:
        if known:
            return known
        raise
    return results | known
