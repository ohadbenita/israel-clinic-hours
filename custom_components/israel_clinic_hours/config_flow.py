# custom_components/israel_clinic_hours/config_flow.py
"""Choose a health fund and a branch by city or listing URL."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    FileSelector,
    FileSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from . import clalit
from .client import DirectoryUnavailable, read_listing, search_city
from .const import DOMAIN
from .directory import BASEEK, FUNDS, OPENING, listing_identity, listing_url, preferred_url
from .schedule import HoursError
from .snapshot import read_upload


def choices(options):
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))


class ClinicHoursFlow(ConfigFlow, domain=DOMAIN):
    """Keep a separate config entry for each chosen branch."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            self.fund = user_input["fund"]
            if user_input.get("saved_pages"):
                return await self.async_step_saved()
            return await self.async_step_location()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("fund", default="clalit"): choices(
                        [{"value": k, "label": v} for k, v in FUNDS.items()]
                    ),
                    vol.Optional("saved_pages", default=False): bool,
                }
            ),
        )

    async def async_step_reconfigure(self, user_input=None):
        self.fund = self._get_reconfigure_entry().data["fund"]
        return await self.async_step_saved(user_input)

    async def async_step_saved(self, user_input=None):
        existing = self._get_reconfigure_entry() if self.source == "reconfigure" else None
        defaults = dict(existing.data) if existing else {}
        errors = {}
        if user_input is not None:
            defaults.update(user_input)
            field = "url"
            try:
                url = listing_url(user_input["url"])
                await self.async_set_unique_id(existing.unique_id if existing else listing_identity(url))
                if existing:
                    if listing_identity(url) != listing_identity(existing.data["url"]):
                        return self.async_abort(reason="unique_id_mismatch")
                else:
                    self._abort_if_unique_id_configured()
                sources = [(url, "page")]
                data = {"fund": self.fund, "url": url}
                if user_input.get("pharmacy_url") or user_input.get("pharmacy_page"):
                    field = "pharmacy_page"
                    pharmacy = listing_url(user_input.get("pharmacy_url", ""))
                    if pharmacy == url or not user_input.get(field):
                        raise HoursError("Expected a separate pharmacy page and URL")
                    data["pharmacy_url"] = pharmacy
                    sources.append((pharmacy, field))
                snapshots = {}
                for address, field in sources:
                    item = await self.hass.async_add_executor_job(
                        read_upload, self.hass, user_input[field], address, self.fund
                    )
                    if field == "pharmacy_page" and "pharmacy" not in item.listing.schedules:
                        raise HoursError("Pharmacy timetable missing")
                    snapshots[address] = item.encode(address)
                data["snapshots"] = snapshots
                title = snapshots[url]["name"]
                if existing:
                    return self.async_update_reload_and_abort(existing, title=title, data=data)
                return self.async_create_entry(title=title, data=data)
            except ValueError, OSError:
                errors[field] = "invalid_saved_page"
        upload = FileSelector(FileSelectorConfig(accept=".html,.htm,text/html"))
        schema = vol.Schema(
            {
                vol.Required("url"): str,
                vol.Required("page"): upload,
                vol.Optional("pharmacy_url"): str,
                vol.Optional("pharmacy_page"): upload,
            }
        )
        # Upload IDs are single-use and cannot be suggested on a failed submission.
        values = {k: defaults[k] for k in ("url", "pharmacy_url") if defaults.get(k)}
        return self.async_show_form(
            step_id="saved", data_schema=self.add_suggested_values_to_schema(schema, values), errors=errors
        )

    async def async_step_location(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = user_input.get("url", "").strip()
            city = user_input.get("city", "").strip()
            self.pharmacy_url = user_input.get("pharmacy_url", "").strip()
            if url:
                return await self._validate(url, "location", user_input)
            if city:
                try:
                    self.results = await search_city(async_get_clientsession(self.hass), city, self.fund)
                except DirectoryUnavailable:
                    errors["base"] = "cannot_connect"
                except HoursError:
                    errors["city"] = "no_results"
                else:
                    if self.results:
                        return await self.async_step_branch()
                    errors["city"] = "no_results"
            else:
                errors["base"] = "location_required"
        return self._location_form(errors, user_input)

    def _location_form(self, errors, values):
        schema = vol.Schema({vol.Optional(key): str for key in ("city", "url", "pharmacy_url")})
        return self.async_show_form(
            step_id="location",
            data_schema=self.add_suggested_values_to_schema(schema, values),
            description_placeholders={"baseek": BASEEK, "openinghours": OPENING},
            errors=errors,
        )

    async def async_step_branch(self, user_input=None):
        if user_input is not None and user_input.get("branch") in self.results:
            return await self._validate(user_input["branch"], "branch", user_input)
        return self._branch_form({})

    def _branch_form(self, errors):
        options = [{"value": key, "label": value} for key, value in self.results.items()]
        return self.async_show_form(
            step_id="branch", data_schema=vol.Schema({vol.Required("branch"): choices(options)}), errors=errors
        )

    async def _validate(self, url, step, values):
        field = "url" if step == "location" else "branch"
        session = async_get_clientsession(self.hass)
        try:
            url = self._branch_url(url)
            await self.async_set_unique_id(listing_identity(url))
            self._abort_if_unique_id_configured()
            existing_ids = {listing_identity(entry.data["url"]) for entry in self._async_current_entries()}
            if listing_identity(url) in existing_ids:
                return self.async_abort(reason="already_configured")
            clinic = await read_listing(session, url, self.fund)
            if not clinic.schedules:
                raise HoursError("The fund has no published weekly hours for this record")
            data = {"url": url, "fund": self.fund}
            if self.pharmacy_url:
                field = "pharmacy_url"
                pharmacy_url = self._branch_url(self.pharmacy_url)
                if pharmacy_url == url:
                    raise HoursError("Use a separate pharmacy listing")
                pharmacy = await read_listing(session, pharmacy_url, self.fund)
                if "pharmacy" not in pharmacy.schedules:
                    raise HoursError("Pharmacy timetable missing")
                data["pharmacy_url"] = pharmacy_url
            return self.async_create_entry(title=clinic.name, data=data)
        except DirectoryUnavailable:
            errors = {"base": "cannot_connect"}
        except ValueError:
            errors = {field: "invalid_pharmacy" if field == "pharmacy_url" else "invalid_listing"}
        if field == "pharmacy_url" and step == "branch":
            return self._location_form(errors, {"url": url, "pharmacy_url": self.pharmacy_url})
        if step == "location":
            return self._location_form(errors, values)
        return self._branch_form(errors)

    def _branch_url(self, value: str) -> str:
        if self.fund == "clalit" and clalit.CODE.fullmatch(value.strip()):
            return clalit.NAV + value.strip()
        return preferred_url(listing_url(value))
