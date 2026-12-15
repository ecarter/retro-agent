"""Chrono Trigger field navigation: exits, collision grid, routes, and a walker.

The facts used here (addresses, the exit table, the height gate, half walls,
stairs and the actor check) are documented by open-game-access's Chrono
Trigger adapter (github.com/devinprater/open-game-access, GPL-3.0), which
read them from the game's own code; this file reimplements them from that
documentation and checks them live. Field maps only; the world map is a
separate engine (see world_entrances).
"""
from __future__ import annotations

import heapq
import os
import zipfile
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import ct
from retroarch import RetroArch

ROM_ZIP = Path(os.environ.get(
    "RETRO_AGENT_ROM",
    Path.home() / "Games/Roms/Super Nintendo Entertainment System (SFC)/Chrono Trigger (USA).zip"))

# work RAM offsets
ROOM_W_MASK, ROOM_H_MASK = 0x1D1E, 0x1D1F
SHAPE, HEIGHT, TREASURE = 0x30C0, 0x7040, 0x70C0   # (y << 8) | x, 64 tiles a row
PLAYER_PLANE = 0x0155
ACTOR_COUNT = 0x12000                                # $7F2000
ACTOR_ON_SCREEN, ACTOR_FLAGS, ACTOR_SOLID = 0x0F00, 0x1100, 0x1B01
PARTY_SLOTS = (0x0197, 0x0199, 0x019B)
WORLD_FIRST, WORLD_LAST = 0x1F0, 0x1F7
EXIT_TABLE = 0x250000                                # ROM $E5:0000 (HiROM), file offset

DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0),
        "up+left": (-1, -1), "up+right": (1, -1), "down+left": (-1, 1), "down+right": (1, 1)}


@cache
def rom() -> bytes:
    with zipfile.ZipFile(ROM_ZIP) as z:
        name = next(n for n in z.namelist() if n.lower().endswith((".sfc", ".smc")))
        data = z.read(name)
    return data[512:] if len(data) % 0x8000 == 512 else data  # drop a copier header


@dataclass
class Exit:
    x: int
    y: int
    length: int
    vertical: bool
    dest: int

    @property
    def tiles(self) -> list[tuple[int, int]]:
        return [(self.x, self.y + i) if self.vertical else (self.x + i, self.y) for i in range(self.length)]

    @property
    def dest_name(self) -> str:
        return world_name(self.dest) or ct._names("locations").get(self.dest, f"#{self.dest:03x}")


def world_name(loc: int) -> str | None:
    return ct._names("locations").get(loc) if WORLD_FIRST <= loc <= WORLD_LAST else None


def exits(loc: int) -> list[Exit]:
    r = rom()
    u16 = lambda o: r[o] | r[o + 1] << 8
    beg, end = u16(EXIT_TABLE + loc * 2), u16(EXIT_TABLE + loc * 2 + 2)
    if end < beg or (end - beg) % 7 or (end - beg) // 7 > 64:
        return []
    out = []
    for o in range(EXIT_TABLE + beg, EXIT_TABLE + end, 7):
        b = r[o:o + 7]
        out.append(Exit(b[0], b[1], (b[2] & 0x7F) + 1, bool(b[2] & 0x80), b[3] | (b[4] & 1) << 8))
    return out


def height_gate(z: int, ignore_z: bool, plane: int) -> int:
    """The plane after stepping onto a part of height z, or -1 if it is solid from `plane`."""
    if ignore_z:
        return -1 if plane == 3 else plane
    if z == 0:
        return -1
    if z == 3 or z == plane or plane == 3:
        return z
    return -1


class Room:
    """A snapshot of the current field room's collision planes and people."""

    def __init__(self, ra: RetroArch):
        self.ra = ra
        self.loc = int.from_bytes(ra.read(ct.LOCATION, 2), "little") & 0x1FF
        self.w = ra.read(ROOM_W_MASK, 1)[0] + 1
        self.h = ra.read(ROOM_H_MASK, 1)[0] + 1
        n = 0x100 * min(self.h, 64)
        self.shape, self.height, self.treasure = ra.read(SHAPE, n), ra.read(HEIGHT, n), ra.read(TREASURE, n)
        self.plane = ra.read(PLAYER_PLANE, 1)[0] & 3
        self.slot = ra.read(ct.LEADER_SLOT, 1)[0]
        self.pos = (self._u16(ct.OBJ_X + self.slot), self._u16(ct.OBJ_Y + self.slot))
        self.tile = (self.pos[0] >> 8, self.pos[1] >> 8)
        self.people = self._people()

    def _u16(self, a: int) -> int:
        return int.from_bytes(self.ra.read(a, 2), "little")

    def _people(self) -> set[tuple[int, int]]:
        count = self.ra.read(ACTOR_COUNT, 1)[0]
        party = {self.ra.read(a, 1)[0] for a in PARTY_SLOTS}
        on = self.ra.read(ACTOR_ON_SCREEN, 0x80)
        flags = self.ra.read(ACTOR_FLAGS, 0x80)
        solid = self.ra.read(ACTOR_SOLID, 0x80)
        xs, ys = self.ra.read(ct.OBJ_X, 0x80), self.ra.read(ct.OBJ_Y, 0x80)
        self.people_pos = []
        for s in range(min(count * 2, 0x7E), 0, -2):
            if s in party or not on[s] or flags[s] & 0x80 or not solid[s] & 1:
                continue
            self.people_pos.append((xs[s] | xs[s + 1] << 8, ys[s] | ys[s + 1] << 8))
        # a solid person blocks the player within 0xE0 (inclusive, seen live) of the point stepped to, on both axes
        out = set()
        for px, py in self.people_pos:
            for tx in range((px - 0xE0) >> 8, ((px + 0xE0) >> 8) + 1):
                for ty in range((py - 0xE0) >> 8, ((py + 0xE0) >> 8) + 1):
                    if abs(tx * 256 + 0x80 - px) <= 0xE0 and abs(ty * 256 + 0x80 - py) <= 0xE0:
                        out.add((tx, ty))
        return out

    def in_room(self, x: int, y: int) -> bool:
        return 0 <= x < min(self.w, 64) and 0 <= y < min(self.h, 64)

    def shape_at(self, x: int, y: int) -> int:
        return self.shape[(y << 8) | x] >> 2 if self.in_room(x, y) else 1

    def step_onto(self, x: int, y: int, plane: int) -> int:
        """Plane after stepping onto (x, y), or -1 when it is not walkable (both parts of a part tile must pass)."""
        if not self.in_room(x, y):
            return -1
        i = (y << 8) | x
        if not self.treasure[i] & 0x80:
            return -1  # a chest
        s, h = self.shape[i] >> 2, self.height[i]
        walk = height_gate(h & 3, bool(h & 4), plane)
        solid = height_gate((h & 0x18) >> 3, bool(h & 0x20), plane)
        if s == 0 or s >= 0x1F:
            return walk
        if s == 1:
            return solid
        return walk if walk >= 0 and solid >= 0 else -1

    def is_stair(self, x: int, y: int) -> bool:
        return 2 <= self.shape_at(x, y) <= 0x17

    def crosses_half_wall(self, x: int, y: int, nx: int, ny: int) -> bool:
        wall = 0x19 if nx == x else 0x18  # 0x19 blocks up/down, 0x18 left/right
        return self.shape_at(x, y) == wall or self.shape_at(nx, ny) == wall

    def route(self, goal: set[tuple[int, int]], avoid_people: bool = True) -> list[tuple[int, int]] | None:
        """Fewest steps, then fewest turns, from the player's tile to any goal tile. Returns tiles after the start."""
        start = (self.tile[0], self.tile[1], self.plane, None)
        best = {start: 0}
        prev: dict = {}
        heap = [(0, 0, start)]
        tie = 0
        while heap:
            cost, _, node = heapq.heappop(heap)
            x, y, plane, head = node
            if best.get(node, 1 << 60) < cost:
                continue
            if (x, y) in goal and (x, y) != self.tile:
                path = []
                while node in prev:
                    path.append(node[:2])
                    node = prev[node]
                return path[::-1]
            for name, (dx, dy) in DIRS.items():
                nx, ny = x + dx, y + dy
                if dx and dy:
                    if not self.is_stair(nx, ny):  # diagonals only onto stairs
                        continue
                elif self.crosses_half_wall(x, y, nx, ny):
                    continue
                np_ = self.step_onto(nx, ny, plane)
                if np_ < 0:
                    continue
                step = 256
                if (nx, ny) in self.people and (nx, ny) not in goal:
                    if avoid_people:
                        continue
                    step += 256 * 8
                nnode = (nx, ny, np_, name)
                ncost = cost + step + (1 if head is not None and head != name else 0)
                if ncost < best.get(nnode, 1 << 60):
                    best[nnode] = ncost
                    prev[nnode] = node
                    tie += 1
                    heapq.heappush(heap, (ncost, tie, nnode))
        return None


def settle(ra: RetroArch, max_frames: int = 180) -> bool:
    """Run until the leader is a real position in the room and the player has control
    (after a room change the position reads garbage, e.g. (255, 0), for a while)."""
    for _ in range(max_frames // 10):
        slot = ra.read(ct.LEADER_SLOT, 1)[0]
        masks = ra.read(ROOM_W_MASK, 2)
        x = int.from_bytes(ra.read(ct.OBJ_X + slot, 2), "little") >> 8
        y = int.from_bytes(ra.read(ct.OBJ_Y + slot, 2), "little") >> 8
        if slot < 0x80 and not slot & 1 and x <= masks[0] and y <= masks[1] and ra.read(ct.CONTROL, 1)[0]:
            return True
        ra.run(10)
    return False


def _walk_leg(ra: RetroArch, room: Room, direction: str, target: tuple[int, int]) -> str:
    """Hold `direction` until the leader passes the target tile's centre on the leg's axis
    (diagonals: the y axis), the room changes, or a text box starts. Returns the STEPS reply."""
    dx, dy = DIRS[direction]
    slot = room.slot
    if dy:
        addr = f"{ct.OBJ_Y + slot + 1:x}:{ct.OBJ_Y + slot:x}"
        value, op = target[1] * 256 + 0x80, ">=" if dy > 0 else "<="
    else:
        addr = f"{ct.OBJ_X + slot + 1:x}:{ct.OBJ_X + slot:x}"
        value, op = target[0] * 256 + 0x80, ">=" if dx > 0 else "<="
    tiles = max(abs(target[0] - room.tile[0]), abs(target[1] - room.tile[1]))
    frames = min(540, tiles * 24 + 30)
    script = (f"press 1 {direction} {frames}; stop {addr} {op} {value}; "
              f"stop {ct.LOCATION:x} != {room.loc & 0xFF}; stop becomes {ct.TEXTBOX:x} != 0")
    return ra.steps(script)


def walk(ra: RetroArch, goal: set[tuple[int, int]], push: str | None = None, tries: int = 4) -> tuple[bool, list[str]]:
    """Walk to any tile in `goal`, replanning when blocked. `push`: keep walking that way at the
    end (through a door) until the room changes. Returns (arrived, log lines)."""
    log: list[str] = []
    if not settle(ra):
        return False, ["the player does not have control (cutscene, menu or room change); try again after it"]
    start_loc = Room(ra).loc
    stalls = 0
    best = 1 << 30   # shortest remaining route seen; a leg that does not beat it is a stall
    last_dir = None
    for _ in range(40):  # legs, including replans
        room = Room(ra)
        if room.loc != start_loc:
            log.append(f"entered {ct._names('locations').get(room.loc, hex(room.loc))}")
            return True, log
        if ra.read(ct.TEXTBOX, 1)[0]:
            log.append(f"stopped at {room.tile}: a text box opened")
            return False, log
        if room.tile in goal:
            if not push:
                return True, log
            if push == "auto":
                push = exit_push(room, goal, last_dir)
            reply = ra.steps(f"press 1 {push} 90; stop {ct.LOCATION:x} != {room.loc & 0xFF}; run 60")
            settle(ra)
            after = Room(ra)
            if after.loc != start_loc:
                log.append(f"walked {push} through the exit: entered {ct._names('locations').get(after.loc, hex(after.loc))}")
                return True, log
            log.append(f"pushed {push} at {room.tile} but the room did not change ({reply.splitlines()[0]})")
            return False, log
        clear = room.route(goal)
        path = clear or room.route(goal, avoid_people=False)
        if not path:
            log.append(f"no walkable route from {room.tile}")
            return False, log
        if len(path) < best:
            best, stalls = len(path), 0
        else:
            stalls += 1
            if stalls >= tries:
                log.append("blocked: no progress after several tries")
                if not clear:
                    near = sorted({t for t in path if t in room.people})
                    log.append(f"people stand in the only way through, around {near}; they did not move."
                               " Talking to them may say why (the story can close a path).")
                return False, log
        first = legs(room.tile, path)[0]
        dx, dy = DIRS[first[0]]
        target = (room.tile[0] + dx * first[1], room.tile[1] + dy * first[1])
        before = room.tile
        reply = _walk_leg(ra, room, first[0], target)
        last_dir = first[0]
        now = Room(ra).tile
        log.append(f"{first[1]} {first[0]}: {before} -> {now} ({' '.join(reply.split())})")
        if now == before:
            log.append(unstick(ra, Room(ra)))
    log.append("gave up after 40 legs")
    return False, log


def unstick(ra: RetroArch, room: Room) -> str:
    """A person standing against the leader blocks every step that stays within 0xE0 of them
    (seen live in the Prehistoric Exhibit). Step a few pixels straight away from the nearest
    person, else try each direction, until the position changes."""
    order = ["left", "right", "up", "down"]
    if room.people_pos:
        px, py = min(room.people_pos, key=lambda p: abs(p[0] - room.pos[0]) + abs(p[1] - room.pos[1]))
        dx, dy = room.pos[0] - px, room.pos[1] - py
        away = ("right" if dx > 0 else "left") if abs(dx) >= abs(dy) else ("down" if dy > 0 else "up")
        order.remove(away)
        order.insert(0, away)
    for d in order:
        ra.steps(f"press 1 {d} 8; run 2")
        if Room(ra).pos != room.pos:
            return f"nudged {d} to get clear"
    ra.run(30)
    return "could not nudge free; waited half a second"


def exit_push(room: Room, tiles: set[tuple[int, int]], last_dir: str | None) -> str:
    """Which way to keep walking to pass through an exit: off the room's nearest edge, else onward."""
    xs, ys = [t[0] for t in tiles], [t[1] for t in tiles]
    w, h = min(room.w, 64), min(room.h, 64)
    edges = {"up": min(ys), "down": h - 1 - max(ys), "left": min(xs), "right": w - 1 - max(xs)}
    d, dist = min(edges.items(), key=lambda kv: kv[1])
    if dist <= 2:
        return d
    return (last_dir or "down").split("+")[0]


def legs(start: tuple[int, int], path: list[tuple[int, int]]) -> list[tuple[str, int]]:
    """[(direction, tiles), ...] from a tile path."""
    names = {v: k for k, v in DIRS.items()}
    out: list[list] = []
    cur = start
    for t in path:
        d = names[(t[0] - cur[0], t[1] - cur[1])]
        if out and out[-1][0] == d:
            out[-1][1] += 1
        else:
            out.append([d, 1])
        cur = t
    return [(d, n) for d, n in out]


def describe(legs_: list[tuple[str, int]]) -> str:
    return ", ".join(f"{n} {d}" for d, n in legs_) or "here"


def ascii_map(room: Room, marks: dict[tuple[int, int], str] | None = None,
              window: tuple[int, int] | None = None) -> str:
    """'.' floor, '#' wall, '/' stairs, '=' half wall, '$' chest, 'P' person, '@' you, digits = exits.
    window=(half_width, half_height) crops to the player's surroundings."""
    marks = marks or {}
    w, h = min(room.w, 64), min(room.h, 64)
    x0, x1, y0, y1 = 0, w, 0, h
    if window:
        x0, x1 = max(0, room.tile[0] - window[0]), min(w, room.tile[0] + window[0] + 1)
        y0, y1 = max(0, room.tile[1] - window[1]), min(h, room.tile[1] + window[1] + 1)
    rows = []
    for y in range(y0, y1):
        row = []
        for x in range(x0, x1):
            if (x, y) == room.tile:
                c = "@"
            elif (x, y) in marks:
                c = marks[(x, y)]
            elif (x, y) in room.people:
                c = "P"
            elif not room.treasure[(y << 8) | x] & 0x80:
                c = "$"
            elif room.is_stair(x, y):
                c = "/"
            elif room.shape_at(x, y) in (0x18, 0x19):
                c = "="
            else:
                c = "." if room.step_onto(x, y, room.plane) >= 0 or any(room.step_onto(x, y, p) >= 0 for p in (1, 2)) else "#"
            row.append(c)
        rows.append(f"{y:2} " + "".join(row))
    header = "   " + "".join(str(x // 10 % 10) if x % 10 == 0 or x == x0 else " " for x in range(x0, x1))
    header2 = "   " + "".join(str(x % 10) for x in range(x0, x1))
    return "\n".join([header, header2, *rows])
