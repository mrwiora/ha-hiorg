"""Calendar platform for HiOrg Calendar integration."""
from __future__ import annotations

from datetime import datetime, timedelta
import logging

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_TYPE_DIENST
from .material import Reservation, parse_reservations, rooms_for_event

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up HiOrg Calendar from a config entry."""
    data = hass.data[DOMAIN][entry.entry_id]

    async_add_entities([HiOrgCalendarEntity(data.calendar, entry, data.material)])


class HiOrgCalendarEntity(CoordinatorEntity, CalendarEntity):
    """Representation of a HiOrg Calendar."""

    def __init__(self, coordinator, entry: ConfigEntry, material=None) -> None:
        """Initialize the calendar entity."""
        super().__init__(coordinator)
        self._entry = entry
        self._material = material
        self._attr_name = entry.title
        self._attr_unique_id = f"{entry.entry_id}_calendar"

    def _all_reservations(self) -> list[Reservation]:
        """All material reservations (used only to annotate appointments)."""
        if self._material is None:
            return []
        return parse_reservations(self._material.data)

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next upcoming event."""
        if not self.coordinator.data:
            return None
        now = dt_util.utcnow()
        reservations = self._all_reservations()
        candidates = [
            event
            for item in self.coordinator.data
            if (event := self._create_calendar_event(item, reservations))
            and event.end > now
        ]
        return min(candidates, key=lambda x: x.start, default=None)

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return calendar events within a datetime range."""
        events = []

        if not self.coordinator.data:
            return events

        reservations = self._all_reservations()
        for item in self.coordinator.data:
            event = self._create_calendar_event(item, reservations)
            if event and event.start < end_date and event.end > start_date:
                events.append(event)

        return sorted(events, key=lambda x: x.start)

    def _create_calendar_event(
        self, item: dict, reservations: list[Reservation] | None = None
    ) -> CalendarEvent | None:
        """Create a CalendarEvent from HiOrg data."""
        try:
            # Parse start date (sortdate is Unix timestamp)
            start_timestamp = item.get("sortdate")
            if not start_timestamp:
                return None

            start = dt_util.utc_from_timestamp(start_timestamp)

            # Parse end date (enddate is Unix timestamp or empty string)
            end_timestamp = item.get("enddate")
            if end_timestamp and end_timestamp != "":
                end = dt_util.utc_from_timestamp(end_timestamp)
            else:
                # If no end date, assume 1 hour duration
                end = start + timedelta(hours=1)

            # Build event summary
            summary = item.get("verbez", "HiOrg Event")

            # Build description
            description_parts = []

            event_type = item.get("typ", "")
            if event_type:
                description_parts.append(f"Type: {event_type}")

            location = item.get("verort", "")
            meeting_point = item.get("treff", "")
            contact = item.get("ansprech", "")
            notes = item.get("bemerkung", "")

            if location:
                description_parts.append(f"Location: {location}")
            if meeting_point:
                description_parts.append(f"Meeting Point: {meeting_point}")
            if contact:
                description_parts.append(f"Contact: {contact}")
            if notes:
                description_parts.append(f"Notes: {notes}")

            # Add personnel info if it's a dienst event
            if event_type == EVENT_TYPE_DIENST:
                personal_ist = item.get("personal_ist", 0)
                personal_soll = item.get("personal_soll", 0)
                if personal_soll:
                    description_parts.append(f"Personnel: {personal_ist}/{personal_soll}")

            # Add max_meldungen if present
            max_meldungen = item.get("max_meldungen")
            if max_meldungen:
                description_parts.append(f"Max Registrations: {max_meldungen}")

            # Rooms reserved for this appointment (from the material feed)
            rooms = rooms_for_event(reservations or [], summary, start, end)
            if rooms:
                description_parts.append(f"Rooms: {', '.join(rooms)}")

            # Add URL
            url = item.get("url", "")
            if url:
                description_parts.append(f"URL: {url}")

            description = "\n".join(description_parts)

            return CalendarEvent(
                start=start,
                end=end,
                summary=summary,
                description=description,
                location=location if location else None,
                uid=str(item.get("id", "")),
            )

        except (ValueError, TypeError) as err:
            _LOGGER.warning("Error parsing event: %s", err)
            return None
