"""Config flow for HiOrg Calendar integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
import aiohttp

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
import homeassistant.helpers.config_validation as cv

from .const import (
    DOMAIN,
    CONF_URL,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_NAME,
    MIN_SCAN_INTERVAL,
    MAX_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class HiOrgCalendarConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for HiOrg Calendar."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors = {}

        if user_input is not None:
            # Validate the URL by trying to fetch data
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        user_input[CONF_URL],
                        timeout=aiohttp.ClientTimeout(total=10),
                    ) as response:
                        if response.status == 200:
                            data = await response.json()
                            if not data.get("success"):
                                errors["base"] = "api_error"
                        else:
                            errors["base"] = "cannot_connect"
            except aiohttp.ClientError:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"

            if not errors:
                # Create a unique ID based on the URL
                await self.async_set_unique_id(user_input[CONF_URL])
                self._abort_if_unique_id_configured()

                # Validate scan interval
                scan_interval = user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                if scan_interval < MIN_SCAN_INTERVAL:
                    errors["scan_interval"] = "scan_interval_too_low"
                elif scan_interval > MAX_SCAN_INTERVAL:
                    errors["scan_interval"] = "scan_interval_too_high"

            if not errors:
                # Store URL in data, scan_interval in options
                return self.async_create_entry(
                    title=user_input.get("name", DEFAULT_NAME),
                    data={CONF_URL: user_input[CONF_URL]},
                    options={
                        CONF_SCAN_INTERVAL: user_input.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        )
                    },
                )

        data_schema = vol.Schema(
            {
                vol.Optional("name", default=DEFAULT_NAME): str,
                vol.Required(CONF_URL): str,
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                ): cv.positive_int,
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
        errors = {}

        if user_input is not None:
            # Validate URL if changed
            if user_input[CONF_URL] != self.config_entry.data.get(CONF_URL):
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(
                            user_input[CONF_URL],
                            timeout=aiohttp.ClientTimeout(total=10),
                        ) as response:
                            if response.status == 200:
                                data = await response.json()
                                if not data.get("success"):
                                    errors["base"] = "api_error"
                            else:
                                errors["base"] = "cannot_connect"
                except aiohttp.ClientError:
                    errors["base"] = "cannot_connect"
                except Exception:  # pylint: disable=broad-except
                    _LOGGER.exception("Unexpected exception")
                    errors["base"] = "unknown"

            # Validate scan interval
            if not errors:
                scan_interval = user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                if scan_interval < MIN_SCAN_INTERVAL:
                    errors["scan_interval"] = "scan_interval_too_low"
                elif scan_interval > MAX_SCAN_INTERVAL:
                    errors["scan_interval"] = "scan_interval_too_high"

            if not errors:
                # Update config entry data if URL changed
                if user_input[CONF_URL] != self.config_entry.data.get(CONF_URL):
                    self.hass.config_entries.async_update_entry(
                        self.config_entry,
                        data={CONF_URL: user_input[CONF_URL]},
                    )

                # Return options (scan_interval)
                return self.async_create_entry(
                    title="",
                    data={CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL]},
                )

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
                        default=self.config_entry.options.get(
                            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                        ),
                    ): cv.positive_int,
                }
            ),
            errors=errors,
        )
