"""Config flow for HiOrg Calendar integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
import aiohttp

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv

from .const import (
    DOMAIN,
    CONF_URL,
    CONF_SCAN_INTERVAL,
    CONF_MATERIAL_URL,
    CONF_ROOMS,
    CONF_PREHEAT_MINUTES,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_NAME,
    DEFAULT_ROOMS,
    DEFAULT_PREHEAT_MINUTES,
    MIN_SCAN_INTERVAL,
    MAX_SCAN_INTERVAL,
    MAX_PREHEAT_MINUTES,
)
from .material import parse_rooms

_LOGGER = logging.getLogger(__name__)

PREHEAT_SCHEMA = vol.All(vol.Coerce(int), vol.Range(min=0, max=MAX_PREHEAT_MINUTES))


async def _async_validate_url(hass: HomeAssistant, url: str) -> str | None:
    """Fetch the URL once; return an error key or None."""
    session = async_get_clientsession(hass)
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
            if response.status != 200:
                return "cannot_connect"
            data = await response.json(content_type=None)
            if not data.get("success"):
                return "api_error"
    except aiohttp.ClientError:
        return "cannot_connect"
    except Exception:  # pylint: disable=broad-except
        _LOGGER.exception("Unexpected exception")
        return "unknown"
    return None


async def _async_validate_input(
    hass: HomeAssistant, user_input: dict[str, Any], old: dict[str, Any]
) -> dict[str, str]:
    """Validate URLs (only if changed) and scan interval."""
    errors: dict[str, str] = {}

    if user_input[CONF_URL] != old.get(CONF_URL):
        if err := await _async_validate_url(hass, user_input[CONF_URL]):
            errors["base"] = err

    material_url = (user_input.get(CONF_MATERIAL_URL) or "").strip()
    if material_url and material_url != old.get(CONF_MATERIAL_URL):
        if err := await _async_validate_url(hass, material_url):
            errors[CONF_MATERIAL_URL] = err

    scan_interval = user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    if scan_interval < MIN_SCAN_INTERVAL:
        errors[CONF_SCAN_INTERVAL] = "scan_interval_too_low"
    elif scan_interval > MAX_SCAN_INTERVAL:
        errors[CONF_SCAN_INTERVAL] = "scan_interval_too_high"

    if material_url and not parse_rooms(user_input.get(CONF_ROOMS)):
        errors[CONF_ROOMS] = "no_rooms"

    return errors


def _options_from_input(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_SCAN_INTERVAL: user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        CONF_MATERIAL_URL: (user_input.get(CONF_MATERIAL_URL) or "").strip(),
        CONF_ROOMS: ", ".join(parse_rooms(user_input.get(CONF_ROOMS, DEFAULT_ROOMS))),
        CONF_PREHEAT_MINUTES: user_input.get(
            CONF_PREHEAT_MINUTES, DEFAULT_PREHEAT_MINUTES
        ),
    }


def _material_schema(defaults: dict[str, Any]) -> dict:
    return {
        vol.Optional(
            CONF_MATERIAL_URL,
            description={"suggested_value": defaults.get(CONF_MATERIAL_URL, "")},
        ): str,
        vol.Optional(
            CONF_ROOMS, default=defaults.get(CONF_ROOMS, DEFAULT_ROOMS)
        ): str,
        vol.Optional(
            CONF_PREHEAT_MINUTES,
            default=defaults.get(CONF_PREHEAT_MINUTES, DEFAULT_PREHEAT_MINUTES),
        ): PREHEAT_SCHEMA,
    }


class HiOrgCalendarConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for HiOrg Calendar."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = await _async_validate_input(self.hass, user_input, {})

            if not errors:
                # Create a unique ID based on the URL
                await self.async_set_unique_id(user_input[CONF_URL])
                self._abort_if_unique_id_configured()

                # Store URL in data, everything else in options
                return self.async_create_entry(
                    title=user_input.get("name", DEFAULT_NAME),
                    data={CONF_URL: user_input[CONF_URL]},
                    options=_options_from_input(user_input),
                )

        data_schema = vol.Schema(
            {
                vol.Optional("name", default=DEFAULT_NAME): str,
                vol.Required(CONF_URL): str,
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                ): cv.positive_int,
                **_material_schema(user_input or {}),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Get the options flow for this handler."""
        return HiOrgCalendarOptionsFlow()


class HiOrgCalendarOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for HiOrg Calendar."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            errors = await _async_validate_input(self.hass, user_input, current)

            if not errors:
                # Update config entry data if URL changed
                if user_input[CONF_URL] != self.config_entry.data.get(CONF_URL):
                    self.hass.config_entries.async_update_entry(
                        self.config_entry,
                        data={CONF_URL: user_input[CONF_URL]},
                    )

                return self.async_create_entry(
                    title="", data=_options_from_input(user_input)
                )

        defaults = user_input or current
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_URL,
                        default=self.config_entry.data.get(CONF_URL, ""),
                    ): str,
                    vol.Optional(
                        CONF_SCAN_INTERVAL,
                        default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                    ): cv.positive_int,
                    **_material_schema(defaults),
                }
            ),
            errors=errors,
        )
