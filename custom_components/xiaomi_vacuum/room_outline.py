"""Room outlines traced from the map's pixel grid."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from xiaomi_vacuum_sdk import MapData

    from .data import MapRoomOutline, Outline

# MapData's room cell values (see its docstring); the rest are floor or wall.
_ROOM_PIXEL_MINIMUM = 3
_ROOM_PIXEL_MAXIMUM = 63
# A loop enclosing fewer cells is a stray speck of a room's colour, not a
# place anyone can tap.
_MINIMUM_LOOP_CELLS = 4

type _Vertex = tuple[int, int]
type _Loop = list[_Vertex]


def room_outlines(map_data: MapData, room_pixel_offset: int) -> list[MapRoomOutline]:
    """
    Trace every room's outer boundary as right-angled polygons in millimetres.

    A room cell holds ``room id + room_pixel_offset``; the offset is the map
    format's. Each separate piece of a room is one polygon, largest first,
    counter-clockwise, without the closing point repeated. Holes (furniture
    or walls inside a room) are left out: the outer boundary is what a tap
    is tested against.
    """
    cells = _cells_by_value(map_data)
    outlines: list[MapRoomOutline] = []
    for value in sorted(cells):
        loops = [
            loop
            for loop in _trace_loops(cells[value])
            if _doubled_area(loop) >= 2 * _MINIMUM_LOOP_CELLS
        ]
        if not loops:
            continue
        loops.sort(key=_doubled_area, reverse=True)
        outlines.append(
            {
                "id": str(value - room_pixel_offset),
                "outlines": [_to_device(loop, map_data) for loop in loops],
            }
        )
    return outlines


def _cells_by_value(map_data: MapData) -> dict[int, set[_Vertex]]:
    """Room cells grouped by value, as ``(column, row)`` with row 0 at the bottom."""
    width = map_data.width
    cells: dict[int, set[_Vertex]] = defaultdict(set)
    for index, value in enumerate(map_data.pixels[: width * map_data.height]):
        if _ROOM_PIXEL_MINIMUM <= value <= _ROOM_PIXEL_MAXIMUM:
            cells[value].add((index % width, index // width))
    return cells


def _trace_loops(cells: set[_Vertex]) -> list[_Loop]:
    """
    Every closed boundary of ``cells``, keeping only counter-clockwise ones.

    Each cell side facing a non-member becomes a directed edge with the
    member on its left, so outer boundaries run counter-clockwise and holes
    clockwise. Where two pieces touch only at a corner the walk turns left,
    hugging the cell it came along, so diagonal neighbours stay apart.
    """
    edges: dict[_Vertex, list[_Vertex]] = defaultdict(list)
    for x, y in cells:
        if (x, y - 1) not in cells:
            edges[x, y].append((x + 1, y))
        if (x + 1, y) not in cells:
            edges[x + 1, y].append((x + 1, y + 1))
        if (x, y + 1) not in cells:
            edges[x + 1, y + 1].append((x, y + 1))
        if (x - 1, y) not in cells:
            edges[x, y + 1].append((x, y))
    loops: list[_Loop] = []
    for start in sorted(edges):
        while edges[start]:
            loop = _walk(edges, start)
            if _doubled_area(loop) > 0:
                loops.append(loop)
    return loops


def _walk(edges: dict[_Vertex, list[_Vertex]], start: _Vertex) -> _Loop:
    """Follow unused edges from ``start`` back to it, keeping only the corners."""
    path = [start]
    current = edges[start].pop()
    previous = start
    while current != start:
        path.append(current)
        candidates = edges[current]
        following = (
            candidates.pop()
            if len(candidates) == 1
            else _pop_left_turn(candidates, previous, current)
        )
        previous, current = current, following
    return _corners(path)


def _pop_left_turn(
    candidates: list[_Vertex], previous: _Vertex, current: _Vertex
) -> _Vertex:
    """
    Take the edge turning left from the incoming direction at a pinch point.

    A pinch has one room cell in each of two opposite quadrants, so its two
    outgoing edges point opposite ways and one is always the left turn.
    """
    heading = (current[0] - previous[0], current[1] - previous[1])
    left = (current[0] - heading[1], current[1] + heading[0])
    candidates.remove(left)
    return left


def _corners(path: _Loop) -> _Loop:
    """Drop the vertices lying on a straight run, leaving only the turns."""
    count = len(path)
    corners: _Loop = []
    for index, (x, y) in enumerate(path):
        before = path[index - 1]
        after = path[(index + 1) % count]
        if (x - before[0]) * (after[1] - y) != (y - before[1]) * (after[0] - x):
            corners.append((x, y))
    return corners


def _doubled_area(loop: _Loop) -> int:
    """Twice the signed area, in cells; positive for counter-clockwise loops."""
    return sum(
        x * loop[(index + 1) % len(loop)][1] - loop[(index + 1) % len(loop)][0] * y
        for index, (x, y) in enumerate(loop)
    )


def _to_device(loop: _Loop, map_data: MapData) -> Outline:
    """
    Lattice corners to device millimetres, matching the SDK's projection.

    ``CoordinateSystem`` puts a cell's top edge at ``origin + row * resolution``
    and its bottom edge one row lower, so a corner at lattice height ``y`` sits
    at ``origin_y + (y - 1) * resolution``.
    """
    resolution = map_data.resolution
    return [
        [
            round(map_data.origin_x + x * resolution),
            round(map_data.origin_y + (y - 1) * resolution),
        ]
        for x, y in loop
    ]
