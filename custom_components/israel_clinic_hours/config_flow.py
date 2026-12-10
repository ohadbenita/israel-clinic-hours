# custom_components/israel_clinic_hours/config_flow.py
"""Choose a health fund and a branch by city or listing URL."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode

from .client import DirectoryUnavailable, read_listing, search_city
from .const import DOMAIN
from .directory import BASEEK, FUNDS, OPENING, listing_url
from .schedule import HoursError


def choices(options):
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))


class ClinicHoursFlow(ConfigFlow, domain=DOMAIN):
    """Keep a separate config entry for each chosen branch."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            self.fund = user_input["fund"]
            return await self.async_step_location()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required("fund", default="clalit"): choices([{"value": k, "label": v} for k, v in FUNDS.items()])}
            ),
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
            url = listing_url(url)
            await self.async_set_unique_id(url)
            self._abort_if_unique_id_configured()
            clinic = await read_listing(session, url, self.fund)
            data = {"url": url, "fund": self.fund}
            if self.pharmacy_url:
                field = "pharmacy_url"
                pharmacy_url = listing_url(self.pharmacy_url)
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
