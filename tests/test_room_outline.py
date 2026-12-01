"""Tracing room outlines from the map grid."""

from __future__ import annotations

from types import SimpleNamespace

from custom_components.xiaomi_vacuum.room_outline import room_outlines


def _map(rows, *, origin_x=0.0, origin_y=0.0, resolution=10.0):
    """
    A map whose grid is ``rows`` drawn top-down, one character per cell.

    ``.`` is outside, ``#`` a wall, a digit ``n`` room value ``n + 3``.
    """
    height = len(rows)
    width = len(rows[0])
    pixels = bytearray(width * height)
    for drawn_row, line in enumerate(rows):
        grid_row = height - 1 - drawn_row
        for column, char in enumerate(line):
            if char == "#":
                pixels[grid_row * width + column] = 255
            elif char.isdigit():
                pixels[grid_row * width + column] = int(char) + 3
    return SimpleNamespace(
        width=width,
        height=height,
        origin_x=origin_x,
        origin_y=origin_y,
        resolution=resolution,
        pixels=bytes(pixels),
    )


def _lattice(outline, resolution=10):
    """Back from millimetres to lattice corners, undoing the SDK's row shift."""
    return [(x // resolution, y // resolution + 1) for x, y in outline]


def test_a_rectangle_is_four_counter_clockwise_corners():
    grid = _map(
        [
            "....",
            ".11.",
            ".11.",
            "....",
        ]
    )
    [room] = room_outlines(grid, 3)
    assert room["id"] == "1"
    assert [_lattice(outline) for outline in room["outlines"]] == [
        [(1, 1), (3, 1), (3, 3), (1, 3)]
    ]


def test_an_l_shape_keeps_only_its_six_corners():
    grid = _map(
        [
            "11..",
            "11..",
            "1111",
        ]
    )
    [room] = room_outlines(grid, 3)
    assert _lattice(room["outlines"][0]) == [
        (0, 0),
        (4, 0),
        (4, 1),
        (2, 1),
        (2, 3),
        (0, 3),
    ]


def test_every_room_gets_its_own_outline_sorted_by_id():
    grid = _map(
        [
            "2211",
            "2211",
        ]
    )
    assert [room["id"] for room in room_outlines(grid, 3)] == ["1", "2"]


def test_separate_pieces_are_listed_largest_first():
    grid = _map(
        [
            "11.111",
            "11.111",
            "...111",
        ]
    )
    [room] = room_outlines(grid, 3)
    assert [_lattice(outline) for outline in room["outlines"]] == [
        [(3, 0), (6, 0), (6, 3), (3, 3)],
        [(0, 1), (2, 1), (2, 3), (0, 3)],
    ]


def test_holes_are_left_out():
    grid = _map(
        [
            "1111",
            "1#11",
            "1111",
        ]
    )
    [room] = room_outlines(grid, 3)
    assert [_lattice(outline) for outline in room["outlines"]] == [
        [(0, 0), (4, 0), (4, 3), (0, 3)]
    ]


def test_pieces_touching_at_a_corner_stay_apart():
    grid = _map(
        [
            "11..",
            "11..",
            "..11",
            "..11",
        ]
    )
    [room] = room_outlines(grid, 3)
    assert sorted(_lattice(outline) for outline in room["outlines"]) == [
        [(0, 2), (2, 2), (2, 4), (0, 4)],
        [(2, 0), (4, 0), (4, 2), (2, 2)],
    ]


def test_a_ring_pinched_at_one_corner_closes_without_crossing_itself():
    grid = _map(
        [
            "111..",
            "1.1..",
            "11111",
            "..1.1",
            "..111",
        ]
    )
    [room] = room_outlines(grid, 3)
    for outline in room["outlines"]:
        corners = _lattice(outline)
        assert len(corners) == len(set(corners))


def test_specks_smaller_than_four_cells_are_dropped():
    grid = _map(
        [
            "11.1",
            "11..",
        ]
    )
    [room] = room_outlines(grid, 3)
    assert len(room["outlines"]) == 1


def test_a_room_made_only_of_specks_is_omitted():
    grid = _map(["1..2", "...2", "..22", "..22"])
    assert [room["id"] for room in room_outlines(grid, 3)] == ["2"]


def test_floor_and_walls_are_not_rooms():
    grid = _map(["####", "#..#"])
    assert room_outlines(grid, 3) == []


def test_the_offset_turns_grid_values_into_room_ids():
    grid = _map(["11", "11"])
    assert room_outlines(grid, 0)[0]["id"] == "4"
    assert room_outlines(grid, 2)[0]["id"] == "2"


def test_corners_land_on_the_sdk_projection():
    """The top-left corner of the top-left cell maps where calibration does."""
    grid = _map(["11", "11"], origin_x=-5249, origin_y=-1149, resolution=50)
    [room] = room_outlines(grid, 3)
    # CoordinateSystem.to_device(border, border) for a 2-row grid.
    assert [-5249, -1149 + (2 - 1) * 50] in room["outlines"][0]
    assert room["outlines"][0][0] == [-5249, -1149 - 50]
