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

from .const import DOMAIN, EVENT_TYPE_TERMIN, EVENT_TYPE_DIENST

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up HiOrg Calendar from a config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]

    async_add_entities([HiOrgCalendarEntity(coordinator, entry)], True)


class HiOrgCalendarEntity(CoordinatorEntity, CalendarEntity):
    """Representation of a HiOrg Calendar."""

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        """Initialize the calendar entity."""
        super().__init__(coordinator)
        self._entry = entry
        self._attr_name = entry.title
        self._attr_unique_id = f"{entry.entry_id}_calendar"
        self._event = None

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming event."""
        return self._event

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

        for item in self.coordinator.data:
            event = self._create_calendar_event(item)
            if event and start_date <= event.start < end_date:
                events.append(event)

        return sorted(events, key=lambda x: x.start)

    def _create_calendar_event(self, item: dict) -> CalendarEvent | None:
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

    async def async_update(self) -> None:
        """Update the entity."""
        await super().async_update()

        # Find the next upcoming event
        if not self.coordinator.data:
            self._event = None
            return

        now = dt_util.utcnow()
        upcoming_events = []

        for item in self.coordinator.data:
            event = self._create_calendar_event(item)
            if event and event.start >= now:
                upcoming_events.append(event)

        if upcoming_events:
            self._event = min(upcoming_events, key=lambda x: x.start)
        else:
            self._event = None
