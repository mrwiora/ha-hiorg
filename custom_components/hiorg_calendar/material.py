"""Parsing of the HiOrg material (room) reservation feed."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.util import dt as dt_util


@dataclass(frozen=True)
class Reservation:
    """A single material / room reservation."""

    room: str
    start: datetime
    end: datetime
    event: str
    location: str


def parse_rooms(value: str | list[str] | None) -> list[str]:
    """Turn the configured room list (comma separated) into clean names."""
    if not value:
        return []
    if isinstance(value, str):
        value = value.split(",")
    return [room.strip() for room in value if room and room.strip()]


def _key(name: str) -> str:
    return name.strip().casefold()


def parse_reservations(
    items: list[dict] | None, rooms: list[str] | None = None
) -> list[Reservation]:
    """Parse feed entries, keeping only the given rooms (all if None).

    Feed entries look like:
    {"sortdate": 1795971600, "enddate": 1795975200,
     "material": "Jugendraum OG", "veranstaltung": "Test", "standort": ""}
    """
    if not items:
        return []

    wanted = {_key(room): room for room in rooms} if rooms is not None else None
    reservations: list[Reservation] = []

    for item in items:
        material = str(item.get("material") or "").strip()
        if not material:
            continue
        if wanted is not None:
            if _key(material) not in wanted:
                continue
            # Use the configured spelling so entities match the room list
            material = wanted[_key(material)]

        try:
            start_ts = item.get("sortdate")
            if not start_ts:
                continue
            start = dt_util.utc_from_timestamp(int(start_ts))
            end_ts = item.get("enddate")
            end = (
                dt_util.utc_from_timestamp(int(end_ts))
                if end_ts not in (None, "")
                else start + timedelta(hours=1)
            )
        except (ValueError, TypeError, OverflowError):
            continue

        if end <= start:
            end = start + timedelta(hours=1)

        reservations.append(
            Reservation(
                room=material,
                start=start,
                end=end,
                event=str(item.get("veranstaltung") or "").strip(),
                location=str(item.get("standort") or "").strip(),
            )
        )

    return sorted(reservations, key=lambda r: r.start)


def rooms_for_event(
    reservations: list[Reservation], summary: str, start: datetime, end: datetime
) -> list[str]:
    """Rooms reserved for an appointment (same name, overlapping time)."""
    name = _key(summary)
    rooms: list[str] = []
    for res in reservations:
        if res.event and _key(res.event) == name and res.start < end and start < res.end:
            if res.room not in rooms:
                rooms.append(res.room)
    return rooms
