"""Rooms the vacuum publishes in its room-information property."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from homeassistant.components.vacuum import Segment

from .const import LOGGER

if TYPE_CHECKING:
    from .data import JsonValue

# Column/key aliases for room id and name across the payload shapes
# (object-array on the X20 Max, table/matrix on the S20+). Keys are matched
# verbatim against object-array dicts; for the table format the header row is
# case-folded first, so lowercase spellings cover both original and folded forms.
_ID_HEADERS = ("id", "room_id", "roomId", "roomid")
_NAME_HEADERS = ("room_name", "roomName", "name", "roomname")


def parse_room_information(raw: str | None) -> list[Segment]:
    """
    Parse `room-information` (string) into Segment objects.

    Three payload shapes are supported:

    * object array (X20 Max) — ``{"rooms": [{"id": 10, "name": "..."}]}`` or a
      bare list of such dicts;
    * table/matrix (S20+) — ``{"version": 2, "room_attrs": [[header...],
      [row...], ...]}`` where the first row names the columns (``id``,
      ``room_name``, …) and the rest are positional values;
    * object list under ``room_attrs`` (6 Max) — ``{"room_attrs": [{"id": 4,
      "room_name": "...", ...}, ...]}``.
    """
    if not raw:
        return []
    try:
        data: JsonValue = json.loads(raw)
    except ValueError, TypeError:
        LOGGER.warning("Could not JSON-parse room_information: %r", raw)
        return []

    rooms: list[dict[str, JsonValue]] = []
    if isinstance(data, list):
        rooms = [r for r in data if isinstance(r, dict)]
    elif isinstance(data, dict):
        room_attrs = data.get("room_attrs")
        if isinstance(room_attrs, list) and any(
            isinstance(row, dict) for row in room_attrs
        ):
            # 6 Max-style object list: one dict per room under room_attrs.
            rooms = [r for r in room_attrs if isinstance(r, dict)]
        elif isinstance(room_attrs, list):
            # S20+-style matrix payload: first row is the header, rest are rows.
            rooms = _rows_to_attrs(room_attrs)
        else:
            for key in ("rooms", "list", "data"):
                value = data.get(key)
                if isinstance(value, list):
                    rooms = [r for r in value if isinstance(r, dict)]
                    break

    segments: list[Segment] = []
    for room in rooms:
        segment = _extract_segment(room)
        if segment is not None:
            segments.append(segment)

    if not segments:
        LOGGER.warning("No segments parsed from room_information; raw payload: %r", raw)
    return segments


def _rows_to_attrs(matrix: JsonValue) -> list[dict[str, JsonValue]]:
    """Turn an S20+ ``room_attrs`` matrix into per-room dicts keyed by header."""
    rows = (
        [r for r in matrix if isinstance(r, list)] if isinstance(matrix, list) else []
    )
    if not rows:
        return []
    # Header row: normalise to lower-case strings so lookups are forgiving.
    header = [str(col).casefold() if col is not None else "" for col in rows[0]]
    return [dict(zip(header, row, strict=False)) for row in rows[1:]]


def _extract_segment(room: dict[str, JsonValue]) -> Segment | None:
    """Pull a stable id + name out of one room dict, skipping unnamed rooms."""
    room_id = next((room[k] for k in _ID_HEADERS if room.get(k) is not None), None)
    name = next((room[k] for k in _NAME_HEADERS if room.get(k) is not None), None)
    # Skip rooms without an id or with a blank name — HA segments need a label
    # and unnamed rooms (common on the S20+ until the user names them in Mi Home)
    # only clutter the mapping dialog.
    if room_id is None or name is None or not str(name).strip():
        return None
    return Segment(id=str(room_id), name=str(name).strip())
