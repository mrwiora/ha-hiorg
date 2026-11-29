"""The HiOrg Calendar integration."""
from __future__ import annotations

from dataclasses import dataclass
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
import aiohttp

from .const import (
    DOMAIN,
    CONF_URL,
    CONF_SCAN_INTERVAL,
    CONF_MATERIAL_URL,
    DEFAULT_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.CALENDAR, Platform.BINARY_SENSOR]


class HiOrgCalendarCoordinator(DataUpdateCoordinator):
    """Class to manage fetching a HiOrg JSON feed."""

    def __init__(
        self, hass: HomeAssistant, url: str, scan_interval: int, name: str = DOMAIN
    ) -> None:
        """Initialize the coordinator."""
        self.url = url
        super().__init__(
            hass,
            _LOGGER,
            name=name,
            update_interval=timedelta(seconds=scan_interval),
        )

    async def _async_update_data(self):
        """Fetch data from HiOrg API."""
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(self.url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                if response.status != 200:
                    raise UpdateFailed(f"Error fetching data: HTTP {response.status}")
                data = await response.json(content_type=None)
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Error communicating with API: {err}") from err
        except UpdateFailed:
            raise
        except Exception as err:
            raise UpdateFailed(f"Unexpected error: {err}") from err

        if not data.get("success"):
            raise UpdateFailed("API returned success=false")

        return data.get("data", []) or []


@dataclass
class HiOrgData:
    """Coordinators belonging to one config entry."""

    calendar: HiOrgCalendarCoordinator
    material: HiOrgCalendarCoordinator | None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up HiOrg Calendar from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

    calendar = HiOrgCalendarCoordinator(hass, entry.data[CONF_URL], scan_interval)
    await calendar.async_config_entry_first_refresh()

    material = None
    if material_url := entry.options.get(CONF_MATERIAL_URL):
        material = HiOrgCalendarCoordinator(
            hass, material_url, scan_interval, name=f"{DOMAIN}_material"
        )
        # A failing room feed must not take the calendar down; the room
        # sensors simply stay unavailable until the next successful poll.
        await material.async_refresh()

    hass.data[DOMAIN][entry.entry_id] = HiOrgData(calendar=calendar, material=material)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(update_listener))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update."""
    await hass.config_entries.async_reload(entry.entry_id)
