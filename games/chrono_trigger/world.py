# SPDX-License-Identifier: GPL-3.0-only
"""Chrono Trigger world map: places, walkable cells, routes and a walker.

The facts (the cell grid at $7E5800, block props at $7E7000, the walker test on the two cells
above a position, the place records at $7E7E00 with their count at $1B38, the walker position at
$0283/$0285, control at $027C) come from open-game-access's Chrono Trigger adapter (GPL-3.0).
This file was written after reading both that adapter's documentation and its source
(Core/ct_adapter.cpp, the world map section), and is checked against the live game. It is
GPL-3.0 for that reason (see NOTICE).

Units: positions are pixels; the walker moves in 8-pixel steps ("cells"), cardinal only, on a
1536 x 1024 map that wraps (192 x 128 cells). Places sit in 16-pixel cells.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass

from . import ct
from retro_agent.retroarch import RetroArch

GRID, PROPS = 0x5800, 0x7000
PLACES, PLACE_COUNT, PLACE_LATCH = 0x7E00, 0x1B38, 0x1B32
POS_X, POS_Y = 0x0283, 0x0285
WORLD_CONTROL = 0x027C          # 1 = the player has the walker
COLS, ROWS = 192, 128
DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


@dataclass
class Place:
    dest: int
    name: str
    cells16: list[tuple[int, int]]   # a place can span several 16-pixel cells
    dist: int                        # pixels, along the larger wrap-aware axes, to the nearest cell


def is_world(loc: int) -> bool:
    return 0x1F0 <= loc <= 0x1F7


def _wrap_delta(d: int, size: int) -> int:
    d %= size
    return d - size if d > size // 2 else d


class World:
    """A snapshot of the world map around the player."""

    def __init__(self, ra: RetroArch):
        self.ra = ra
        self.loc = int.from_bytes(ra.read(ct.LOCATION, 2), "little") & 0x1FF
        self.grid = ra.read(GRID, 96 * 64)
        self.props = ra.read(PROPS, 0x200)
        self.px = int.from_bytes(ra.read(POS_X, 2), "little")
        self.py = int.from_bytes(ra.read(POS_Y, 2), "little")
        self.cell = ((self.px // 8) % COLS, (self.py // 8) % ROWS)
        self.control = ra.read(WORLD_CONTROL, 1)[0] == 1
        n = min(ra.read(PLACE_COUNT, 1)[0], 128)
        recs = ra.read(PLACES, n * 7) if n else b""
        names = ct._names("locations")
        by_dest: dict[int, Place] = {}
        for i in range(n):
            b = recs[i * 7:i * 7 + 7]
            if not b[0] & 0x80:
                continue
            col, row, dest = b[0] & 0x7F, b[1] & 0x3F, (b[3] | b[4] << 8) & 0x1FF
            d = abs(_wrap_delta(col * 16 + 8 - self.px, COLS * 8)) + abs(_wrap_delta(row * 16 + 8 - self.py, ROWS * 8))
            p = by_dest.setdefault(dest, Place(dest, names.get(dest, f"#{dest:03x}"), [], 1 << 30))
            p.cells16.append((col, row))
            p.dist = min(p.dist, d)
        self.places = sorted(by_dest.values(), key=lambda p: p.dist)

    def prop(self, c: int, r: int) -> int:
        c, r = c % COLS, r % ROWS
        b = self.props[(self.grid[(r >> 1) * 96 + (c >> 1)] * 2 + (r & 1)) & 0x1FF]
        return b >> 4 if c % 2 == 0 else b & 15

    def free(self, cx: int, cy: int) -> bool:
        """May the walker stand at pixel (cx*8, cy*8)? Both cells above it must have bits 0-1 clear."""
        return ((self.prop(cx - 1, cy - 1) | self.prop(cx, cy - 1)) & 3) == 0

    def entry_bit(self, cx: int, cy: int) -> bool:
        return bool(self.prop(cx - 1, cy - 1) & 4 and self.prop(cx, cy - 1) & 4)

    def goal_cells(self, place: Place) -> set[tuple[int, int]]:
        """Walker positions inside the place's 16-pixel cells, preferring those where the game takes A."""
        cells = {((c * 2 + dx) % COLS, (r * 2 + dy) % ROWS) for c, r in place.cells16 for dx in (0, 1) for dy in (0, 1)}
        marked = {c for c in cells if self.entry_bit(*c)}
        return marked or cells

    def route(self, place: Place, limit: int = 60000) -> list[tuple[int, int]] | None:
        """Fewest steps, then fewest turns, from the player's cell to the place. Returns cells after the start."""
        goal = self.goal_cells(place)
        start = (self.cell[0], self.cell[1], None)
        if self.cell in goal:
            return []
        best, prev, heap, tie = {start: 0}, {}, [(0, 0, start)], 0
        while heap and tie < limit:
            cost, _, node = heapq.heappop(heap)
            x, y, head = node
            if best.get(node, 1 << 60) < cost:
                continue
            if (x, y) in goal:
                out, n = [], node
                while n in prev:
                    out.append(n[:2])
                    n = prev[n]
                return out[::-1]
            for name, (dx, dy) in DIRS.items():
                nx, ny = (x + dx) % COLS, (y + dy) % ROWS
                if not self.free(nx, ny) and (nx, ny) not in goal:
                    continue
                nn = (nx, ny, name)
                nc = cost + 256 + (1 if head is not None and head != name else 0)
                if nc < best.get(nn, 1 << 60):
                    best[nn], prev[nn] = nc, node
                    tie += 1
                    heapq.heappush(heap, (nc, tie, nn))
        return None

    def find(self, name: str) -> Place | None:
        want = name.lower().strip()
        exact = [p for p in self.places if p.name.lower() == want]
        return (exact or [p for p in self.places if want in p.name.lower()] or [None])[0]


def legs(start: tuple[int, int], path: list[tuple[int, int]]) -> list[tuple[str, int]]:
    names = {v: k for k, v in DIRS.items()}
    out: list[list] = []
    cur = start
    for c in path:
        d = names[(_wrap_delta(c[0] - cur[0], COLS), _wrap_delta(c[1] - cur[1], ROWS))]
        if out and out[-1][0] == d:
            out[-1][1] += 1
        else:
            out.append([d, 1])
        cur = c
    return [(d, n) for d, n in out]


def describe(legs_: list[tuple[str, int]]) -> str:
    return ", ".join(f"{n} {d}" for d, n in legs_) + (" (steps of 8 pixels)" if legs_ else "here")


def _walk_leg(ra: RetroArch, w: World, direction: str, steps: int) -> str:
    dx, dy = DIRS[direction]
    if dx:
        addr, now, size = f"{POS_X + 1:x}:{POS_X:x}", w.px, COLS * 8
    else:
        addr, now, size = f"{POS_Y + 1:x}:{POS_Y:x}", w.py, ROWS * 8
    target = now + (dx or dy) * steps * 8
    if not 0 <= target < size:  # the leg crosses the map's wrap: walk to the edge, the next replan does the rest
        target = 0 if target < 0 else size - 8
    op = ">=" if (dx or dy) > 0 else "<="
    frames = min(540, steps * 10 + 30)
    return ra.steps(f"press 1 {direction} {frames}; stop {addr} {op} {target}; "
                    f"stop {ct.LOCATION:x} != {w.loc & 0xFF}; stop becomes {ct.TEXTBOX:x} != 0")


def settle_world(ra: RetroArch, max_frames: int = 180) -> bool:
    for _ in range(max_frames // 10):
        if ra.read(WORLD_CONTROL, 1)[0] == 1:
            return True
        ra.run(10)
    return False


def go_to_place(ra: RetroArch, name: str, enter: bool = True) -> tuple[bool, list[str]]:
    """Walk the world map to a place and (by default) press A to enter it."""
    log: list[str] = []
    if not settle_world(ra):
        return False, ["the walker is not under the player's control (a scene, a menu or a map change)"]
    w = World(ra)
    place = w.find(name)
    if not place:
        return False, [f"no place called {name!r} on this map. Nearest: " + ", ".join(p.name for p in w.places[:8])]
    best, stalls = 1 << 30, 0
    for _ in range(40):
        w = World(ra)
        if not is_world(w.loc):
            log.append(f"entered {ct._names('locations').get(w.loc, hex(w.loc))}")
            return True, log
        path = w.route(place)
        if path is None:
            log.append(f"no walkable route from cell {w.cell} to {place.name}")
            return False, log
        if not path:
            if not enter:
                return True, log
            ra.steps("press 1 a 4; run 30")
            from .nav import settle  # a room after the transition
            for _ in range(12):
                loc = int.from_bytes(ra.read(ct.LOCATION, 2), "little") & 0x1FF
                if not is_world(loc):
                    settle(ra)
                    log.append(f"pressed a at {place.name}: entered {ct._names('locations').get(loc, hex(loc))}")
                    return True, log
                ra.run(15)
            log.append(f"pressed a at cell {w.cell} but nothing happened")
            return False, log
        if len(path) < best:
            best, stalls = len(path), 0
        else:
            stalls += 1
            if stalls >= 4:
                log.append("blocked: no progress after several tries")
                return False, log
        d, n = legs(w.cell, path)[0]
        before = w.cell
        reply = _walk_leg(ra, w, d, n)
        after = World(ra).cell
        log.append(f"{n} {d}: cell {before} -> {after} ({' '.join(reply.split())})")
        if ra.read(ct.TEXTBOX, 1)[0]:
            log.append("stopped: a text box opened")
            return False, log
    log.append("gave up after 40 legs")
    return False, log


def summary(w: World, n: int = 12) -> str:
    lines = [f"World map {w.loc:#05x} ({ct._names('locations').get(w.loc, '?')}), you at pixel ({w.px},{w.py}), "
             f"{'you have control' if w.control else 'not under your control right now'}. Nearest places:"]
    for p in w.places[:n]:
        path = w.route(p)
        how = describe(legs(w.cell, path)) if path is not None else "no walkable route"
        lines.append(f"- {p.name} (id {p.dest:#05x}): {how}")
    return "\n".join(lines)
