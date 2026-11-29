"""Room reservation sensors for HiOrg Calendar.

Rooms are HiOrg "material", not appointments, so they are exposed as binary
sensors (one device per room) instead of calendar entries:

* ``<room> Reserved`` - on while the room is booked.
* ``<room> Heating``  - on from ``preheat_minutes`` before a booking until
  its end. Use this one to drive thermostats.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util, slugify

from .const import (
    DOMAIN,
    CONF_ROOMS,
    CONF_PREHEAT_MINUTES,
    DEFAULT_ROOMS,
    DEFAULT_PREHEAT_MINUTES,
)
from .material import Reservation, parse_reservations, parse_rooms

MAX_UPCOMING = 5


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up room sensors if a material feed is configured."""
    material = hass.data[DOMAIN][entry.entry_id].material
    if material is None:
        return

    rooms = parse_rooms(entry.options.get(CONF_ROOMS, DEFAULT_ROOMS))
    preheat = timedelta(
        minutes=entry.options.get(CONF_PREHEAT_MINUTES, DEFAULT_PREHEAT_MINUTES)
    )

    entities: list[HiOrgRoomSensor] = []
    for room in rooms:
        entities.append(HiOrgRoomSensor(material, entry, room, "reserved", timedelta(0)))
        entities.append(HiOrgRoomSensor(material, entry, room, "heating", preheat))
    async_add_entities(entities)


class HiOrgRoomSensor(CoordinatorEntity, BinarySensorEntity):
    """On while a room is reserved (optionally starting ``lead`` earlier)."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator, entry: ConfigEntry, room: str, kind: str, lead: timedelta
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._room = room
        self._lead = lead
        self._kind = kind
        self._unsub_timer: CALLBACK_TYPE | None = None

        room_id = f"{entry.entry_id}_{slugify(room)}"
        self._attr_unique_id = f"{room_id}_{kind}"
        self._attr_name = "Reserved" if kind == "reserved" else "Heating"
        self._attr_device_class = (
            BinarySensorDeviceClass.OCCUPANCY
            if kind == "reserved"
            else BinarySensorDeviceClass.HEAT
        )
        self._attr_icon = "mdi:door-closed-lock" if kind == "reserved" else "mdi:radiator"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, room_id)},
            name=room,
            manufacturer="HiOrg-Server",
            model="Room reservation",
        )
        self._attr_is_on = False
        self._attr_extra_state_attributes = {}

    def _reservations(self) -> list[Reservation]:
        return parse_reservations(self.coordinator.data, [self._room])

    @staticmethod
    def _describe(res: Reservation) -> dict:
        return {
            "event": res.event,
            "start": dt_util.as_local(res.start).isoformat(),
            "end": dt_util.as_local(res.end).isoformat(),
        }

    @callback
    def _refresh_state(self) -> None:
        """Recalculate state and schedule the next on/off transition."""
        if self._unsub_timer:
            self._unsub_timer()
            self._unsub_timer = None

        now = dt_util.utcnow()
        windows = [
            (res.start - self._lead, res.end, res)
            for res in self._reservations()
            if res.end > now
        ]
        active = [res for on, off, res in windows if on <= now < off]
        upcoming = [res for on, off, res in windows if on > now]

        self._attr_is_on = bool(active)

        attrs: dict = {
            "room": self._room,
            "upcoming": [self._describe(r) for r in upcoming[:MAX_UPCOMING]],
        }
        if self._lead:
            attrs["lead_time_minutes"] = int(self._lead.total_seconds() // 60)
        if active:
            current = active[0]
            attrs["current_event"] = current.event
            attrs["current_start"] = dt_util.as_local(current.start).isoformat()
            # End of the contiguous block of overlapping/adjacent bookings
            block_end = max(off for on, off, _ in windows if on <= now)
            attrs["current_end"] = dt_util.as_local(block_end).isoformat()
        if upcoming:
            nxt = upcoming[0]
            attrs["next_event"] = nxt.event
            attrs["next_start"] = dt_util.as_local(nxt.start).isoformat()
            attrs["next_end"] = dt_util.as_local(nxt.end).isoformat()
            if self._lead:
                attrs["next_heating_start"] = dt_util.as_local(
                    nxt.start - self._lead
                ).isoformat()
        self._attr_extra_state_attributes = attrs

        boundaries = [t for on, off, _ in windows for t in (on, off) if t > now]
        if boundaries:
            self._unsub_timer = async_track_point_in_utc_time(
                self.hass, self._handle_timer, min(boundaries)
            )

    @callback
    def _handle_timer(self, _now: datetime) -> None:
        self._unsub_timer = None
        self._refresh_state()
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._refresh_state()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Compute initial state once added."""
        await super().async_added_to_hass()
        self._refresh_state()
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        """Cancel pending timer."""
        if self._unsub_timer:
            self._unsub_timer()
            self._unsub_timer = None
        await super().async_will_remove_from_hass()
