# custom_components/israel_clinic_hours/client.py
"""Asynchronous reads of public directory pages."""

from __future__ import annotations

from aiohttp import ClientError, ClientSession, ClientTimeout

from .directory import Listing, city_url, find_branches, listing_url, parse_listing
from .schedule import HoursError


class DirectoryUnavailable(Exception):
    """The directory could not be reached."""


async def fetch_page(session: ClientSession, url: str) -> str:
    try:
        async with session.get(
            url,
            allow_redirects=False,
            timeout=ClientTimeout(total=20),
            headers={"User-Agent": "IsraelClinicHours/0.1 (+https://github.com/ohadbenita/israel-clinic-hours)"},
        ) as response:
            if response.status in {404, 410}:
                raise HoursError("Listing not found")
            if response.status != 200:
                raise DirectoryUnavailable(f"Directory returned HTTP {response.status}")
            body = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                body.extend(chunk)
                if len(body) > 3_000_000:
                    raise HoursError("Directory page exceeds size limit")
            return body.decode("utf-8-sig")
    except (ClientError, TimeoutError) as err:
        raise DirectoryUnavailable("Directory request failed") from err
    except UnicodeDecodeError as err:
        raise HoursError("Unexpected page encoding") from err


async def read_listing(hass, session: ClientSession, url: str, fund: str) -> Listing:
    address = listing_url(url)
    page = await fetch_page(session, address)
    return await hass.async_add_executor_job(parse_listing, page, address, fund)


async def search_city(hass, session: ClientSession, city: str, fund: str) -> dict[str, str]:
    page = await fetch_page(session, city_url(city))
    return await hass.async_add_executor_job(find_branches, page, fund)
