# SPDX-License-Identifier: GPL-3.0-only
"""Room and world-map payloads for the dev page (devpage/index.html draws these shapes)."""
from __future__ import annotations

from retro_agent.retroarch import RetroArch

from . import nav, world


def _room_payload(ra: RetroArch) -> dict:
    room = nav.Room(ra)
    grid = []
    for y in range(min(room.h, 64)):
        row = []
        for x in range(min(room.w, 64)):
            if y in room.chest_rows and not room.treasure[(y << 8) | x] & 0x80:
                c = "$"
            elif room.is_stair(x, y):
                c = "/"
            elif room.shape_at(x, y) in (0x18, 0x19):
                c = "="
            elif room.shape_at(x, y) >= 0x1E:
                c = "H"  # ladders and chains
            else:
                c = "." if any(room.step_onto(x, y, p) >= 0 for p in (1, 2, room.plane)) else "#"
            row.append(c)
        grid.append("".join(row))
    exits = []
    for i, e in enumerate(nav.exits(room.loc)):
        clear = room.route(set(e.tiles))
        path = clear or room.route(set(e.tiles), avoid_people=False)
        exits.append({
            "i": i, "dest": e.dest_name, "tiles": e.tiles,
            "route": nav.describe(nav.legs(room.tile, path)) if path else None,
            "path": [list(room.tile)] + [[x, y] for x, y, _ in path] if path else [],
            "through_people": bool(path and not clear),
        })
    return {"loc": room.loc, "w": min(room.w, 64), "h": min(room.h, 64), "tile": list(room.tile),
            "plane": room.plane, "grid": grid, "people": sorted(list(t) for t in room.people),
            "exits": exits}


def _world_payload(ra: RetroArch) -> dict:
    w = world.World(ra)
    rows = ["".join("." if w.free(x, y) else "#" for x in range(world.COLS)) for y in range(world.ROWS)]
    places = []
    for i, p in enumerate(w.places[:24]):
        path = w.route(p) if i < 8 else None
        places.append({"i": i, "name": p.name, "cells16": p.cells16, "dist": p.dist,
                       "route": world.describe(world.legs(w.cell, path)) if path is not None else None,
                       "path": [list(w.cell)] + [list(c) for c in path] if path else []})
    return {"cols": world.COLS, "rows": world.ROWS, "grid": rows, "cell": list(w.cell), "places": places}


def dev_map(ra, st: dict) -> dict:
    if world.is_world(st["location_id"]):
        return {"world": _world_payload(ra)}
    if st["control"] and not st["in_battle"]:
        return {"room": _room_payload(ra)}
    return {}
