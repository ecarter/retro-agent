# SPDX-License-Identifier: GPL-3.0-only
"""Chrono Trigger field navigation: exits, collision grid, routes, and a walker.

The facts used here (addresses, the exit table, the height gate, half walls,
stairs and the actor check) come from open-game-access's Chrono Trigger
adapter (github.com/devinprater/open-game-access, GPL-3.0), which read them
from the game's own code. This file was written after reading both that
adapter's documentation and its source (Core/ct_adapter.cpp: the exit and
tile-index code, the sub-tile probe and route code, the height gate), and is
checked against the live game. It is GPL-3.0 for that reason (see NOTICE). Field maps only; the world map is a
separate engine (see world_entrances).
"""
from __future__ import annotations

import heapq
import zipfile
from dataclasses import dataclass
from functools import cache

from . import ct
from retro_agent.retroarch import RetroArch


# work RAM offsets
ROOM_W_MASK, ROOM_H_MASK = 0x1D1E, 0x1D1F
SHAPE, HEIGHT, TREASURE = 0x30C0, 0x7040, 0x70C0   # (y << 8) | x, 64 tiles a row
PLAYER_PLANE = 0x0155
ACTOR_COUNT = 0x12000                                # $7F2000
ACTOR_ON_SCREEN, ACTOR_FLAGS, ACTOR_SOLID = 0x0F00, 0x1100, 0x1B01
PARTY_SLOTS = (0x0197, 0x0199, 0x019B)
WORLD_FIRST, WORLD_LAST = 0x1F0, 0x1F7
EXIT_TABLE = 0x250000                                # ROM $E5:0000 (HiROM), file offset
SLOPE_SHIFT, SLOPE_ADD, SLOPE_XOR = 0x9BF5, 0x9C0B, 0x9C21  # ROM $C0:9BF5.. (22 entries each)

DIRS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0),
        "up+left": (-1, -1), "up+right": (1, -1), "down+left": (-1, 1), "down+right": (1, 1)}


@cache
def rom() -> bytes:
    from . import game   # the adapter's ROM path (RETRO_AGENT_ROM overrides it); imported here to avoid a cycle
    with zipfile.ZipFile(game.rom_path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith((".sfc", ".smc")))
        data = z.read(name)
    return data[512:] if len(data) % 0x8000 == 512 else data  # drop a copier header


@cache
def slope_tables() -> tuple[bytes, bytes, bytes]:
    r = rom()
    return r[SLOPE_SHIFT:SLOPE_SHIFT + 22], r[SLOPE_ADD:SLOPE_ADD + 22], r[SLOPE_XOR:SLOPE_XOR + 22]


def region_walk(shape: int, sx: int, sy: int) -> bool:
    """Is sub-tile point (sx, sy) (0-255 each) of a tile with this shape in its walk part?
    0 walk, 1 solid, 2-0x17 slopes by the ROM's tables, 0x18 solid in the left half, 0x19 the
    top half, 0x1A-0x1D one quarter, 0x1E (ladders and chains) and beyond walk."""
    if shape == 0:
        return True
    if shape == 1:
        return False
    v = shape - 2
    if v < 0x16:
        shift, add, xor = slope_tables()
        a = (sx >> (shift[v] & 0x7F)) & 0xFF
        if shift[v] & 0x80:
            a ^= 0xFF
        a = (a + add[v] - (sy >> 2)) & 0xFF
        return not ((a ^ xor[v]) & 0x80)
    left, top = sx < 0x80, sy < 0x80
    return {0x16: not left, 0x17: not top, 0x18: not (left and not top), 0x19: not (not left and not top),
            0x1A: not (not left and top), 0x1B: not (left and top)}.get(v, True)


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
    """A snapshot of the current field room's collision planes and people.

    Every read is a UDP round trip that waits for RetroArch's paused loop (15-50 ms, more during a
    walk), and the three planes are 48 reads in a 64-row room. Pass `planes` from an earlier Room
    to reuse them while the player stays in the same room: walk() does this between legs."""

    def __init__(self, ra: RetroArch, planes: dict | None = None):
        self.ra = ra
        self.loc = int.from_bytes(ra.read(ct.LOCATION, 2), "little") & 0x1FF
        masks = ra.read(ROOM_W_MASK, 2)
        self.w, self.h = masks[0] + 1, masks[1] + 1
        if planes and planes["key"] == (self.loc, self.w, self.h):
            self.shape, self.height, self.treasure = planes["shape"], planes["height"], planes["treasure"]
            self.chest_rows = planes["chest_rows"]
        else:
            n = 0x100 * min(self.h, 64)
            self.shape, self.height, self.treasure = ra.read(SHAPE, n), ra.read(HEIGHT, n), ra.read(TREASURE, n)
            # The chest plane is only filled where the map uses it: in Guardia Forest (600 AD) whole
            # rows held unrelated data (00s, repeating patterns) and Crono walked straight through
            # them. A row counts only if most of its bytes in the room are the "no chest" value 0x80.
            w = min(self.w, 64)
            self.chest_rows = {y for y in range(min(self.h, 64))
                               if sum(1 for b in self.treasure[y << 8:(y << 8) + w] if b == 0x80) * 2 >= w}
        self.plane = ra.read(PLAYER_PLANE, 1)[0] & 3
        slots = ra.read(ct.LEADER_SLOT, 5)          # $0197, $0199, $019B: the party's object slots
        self.slot = slots[0]
        self.party_slots = {slots[0], slots[2], slots[4]}
        self.xy = ra.read(ct.OBJ_X, 0x100)          # x table $1800, then y table $1880
        # the slot byte reads garbage (0x80 and up) during a room change: read the position directly
        self.pos = ((self._xy(self.slot), self._xy(0x80 + self.slot)) if self.slot < 0x7F
                    else leader_pos(ra))
        self.tile = (self.pos[0] >> 8, self.pos[1] >> 8)
        self.people = self._people()
        self._steps: dict = {}

    @property
    def planes(self) -> dict:
        return {"key": (self.loc, self.w, self.h), "shape": self.shape, "height": self.height,
                "treasure": self.treasure, "chest_rows": self.chest_rows}

    def _xy(self, i: int) -> int:
        return self.xy[i] | self.xy[i + 1] << 8

    def _people(self) -> set[tuple[int, int]]:
        count = self.ra.read(ACTOR_COUNT, 1)[0]
        party = self.party_slots
        on = self.ra.read(ACTOR_ON_SCREEN, 0x80)
        flags = self.ra.read(ACTOR_FLAGS, 0x80)
        solid = self.ra.read(ACTOR_SOLID, 0x80)
        xs, ys = self.xy[:0x80], self.xy[0x80:]
        self.people_pos = []
        for s in range(min(count * 2, 0x7E), 0, -2):
            if s in party or not on[s] or flags[s] & 0x80 or not solid[s] & 1:
                continue
            x, y = xs[s] | xs[s + 1] << 8, ys[s] | ys[s + 1] << 8
            if x < 0x100 and y < 0x100:
                continue  # an unused object parked at the origin (seen in Truce Canyon Portal), not a person
            self.people_pos.append((x, y))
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
        if y in self.chest_rows and not self.treasure[i] & 0x80:
            return -1  # a chest
        s, h = self.shape[i] >> 2, self.height[i]
        walk = height_gate(h & 3, bool(h & 4), plane)
        solid = height_gate((h & 0x18) >> 3, bool(h & 0x20), plane)
        if s == 0 or s >= 0x1E:  # 0x1E: ladders and chains carry the walker
            return walk
        if s == 1:
            return solid
        return walk if walk >= 0 and solid >= 0 else -1

    def point_open(self, x: int, y: int, sx: int, sy: int, plane: int) -> int:
        """Plane after touching sub-tile point (sx, sy) of tile (x, y), or -1 where it is solid."""
        if not self.in_room(x, y):
            return -1
        i = (y << 8) | x
        if y in self.chest_rows and not self.treasure[i] & 0x80:
            return -1
        h = self.height[i]
        if region_walk(self.shape[i] >> 2, sx, sy):
            return height_gate(h & 3, bool(h & 4), plane)
        return height_gate((h & 0x18) >> 3, bool(h & 0x20), plane)

    def is_ledge(self, x: int, y: int) -> bool:
        """A ledge on a climbing wall (Prison Exterior): a 0x19 tile whose lower half is solid from
        every plane and whose upper half is open (plane 3). LIVE, Crono stands on one with his feet
        at Y fraction 0x7F, walks along it, steps onto it from the wall above, and cannot go down
        through it; the usual probes, which sit low in the tile, saw it as solid."""
        if self.shape_at(x, y) != 0x19 or not self.in_room(x, y):
            return False
        h = self.height[(y << 8) | x]
        return (h & 7) == 0 and ((h & 0x18) == 0x18 or bool(h & 0x20))

    def _vertical(self, x: int, y: int, dy: int, plane: int, ox: int) -> int:
        """A step up or down with the walker at X fraction ox of tile x (0x80 centred, 0 or 0x100 on
        an edge): two probes 0x70 either side of X, swept across the tile, 0x70 ahead of the feet
        going up; the plane follows the feet as it goes. Ledges: feet in the upper half."""
        ax = min(max(ox, 0x10), 0xF0)
        here_ledge, there_ledge = self.is_ledge(x, y), self.is_ledge(x, y + dy)
        if dy > 0 and here_ledge:
            return -1   # a ledge's lower half is solid: no way down through it
        for st in range(0, 0x100, 0x20):
            yy = 0xFF - 0x70 - st if dy < 0 else 0xFF + st
            ty, sy = y + (yy >> 8 if yy >= 0 else -1), yy & 0xFF
            if here_ledge and ty == y and sy >= 0x80:
                continue    # below the feet of a walker standing on a ledge
            if there_ledge and dy > 0 and ty == y + 1 and sy > 0x7F:
                break       # stepping down onto a ledge stops in its upper half
            for px in (ox - 0x70, ox + 0x70):
                if self.point_open(x + (px >> 8 if px >= 0 else -1), ty, px & 0xFF, sy, plane) < 0:
                    return -1
            fy = yy + (0x70 if dy < 0 else 0)
            np_ = self.point_open(x, y + (fy >> 8 if fy >= 0 else -1), ax, fy & 0xFF, plane)
            if np_ >= 0:
                plane = np_
        return self.point_open(x, y + dy, ax, 0x7F if there_ledge else 0xBF, plane)

    def cardinal_step(self, x: int, y: int, dx: int, dy: int, plane: int) -> tuple[int, int]:
        """(plane after the step or -1, side): side -1/1 means the step only passes with the walker
        on the tile's left/right edge (a doorway between two tiles)."""
        key = (x, y, dx, dy, plane)
        if key in self._steps:
            return self._steps[key]
        result = (-1, 0)
        if dy:
            for ox, side in ((0x80, 0), (0x00, -1), (0x100, 1)):
                np_ = self._vertical(x, y, dy, plane, ox)
                if np_ >= 0:
                    result = (np_, side)
                    break
        else:
            ok, p = True, plane
            fy = 0x7F if self.is_ledge(x, y) or self.is_ledge(x + dx, y) else 0xBF   # along a ledge's top
            for st in range(0, 0x100, 0x20):
                xx = 0x80 + 0x70 + st if dx > 0 else 0x80 - 0x70 - st
                if self.point_open(x + (xx >> 8 if xx >= 0 else -1), y, xx & 0xFF, fy, p) < 0:
                    ok = False
                    break
                fx = 0x80 + st if dx > 0 else 0x80 - st
                np_ = self.point_open(x + (fx >> 8 if fx >= 0 else -1), y, fx & 0xFF, fy, p)
                if np_ >= 0:
                    p = np_
            if ok:
                result = (self.point_open(x + dx, y, 0x80, fy, p), 0)
        self._steps[key] = result
        return result

    def is_stair(self, x: int, y: int) -> bool:
        return 2 <= self.shape_at(x, y) <= 0x17

    def diagonal_ok(self, x: int, y: int, nx: int, ny: int, wide: bool = True) -> bool:
        """May the route step diagonally from (x, y) to (nx, ny)? Plain floor never needs it (two
        straight steps do the same), so only where straight steps struggle:
        - onto a stair, or off a 0x16/0x17 stair (seen live: Prison Stairwells foot);
        - `wide`: past a corner, when at least one of the two tiles beside the diagonal is a partial
          tile (shape 2-0x1D). Forest Maze 0x11A, (25,7) up-right: (25,6) is a 0x18 wedge and (26,7)
          a 0x02 stair, the straight steps are blocked, and the diagonal moves (checked live, and
          session 50 walked the room's 17 diagonal legs by hand).
        Never onto or off a half-wall wedge (0x18/0x19), and never off a corner slope (0x0C) onto
        the floor: open-game-access saw that one not move. walk() bans a diagonal that does not move."""
        a, b = self.shape_at(x, y), self.shape_at(nx, ny)
        if {a, b} & {0x18, 0x19}:
            return False
        if self.is_stair(nx, ny) or a in (0x16, 0x17):
            return True
        if not wide or a == 0x0C:
            return False
        return any(2 <= self.shape_at(*t) < 0x1E for t in ((nx, y), (x, ny)))

    def route(self, goal: set[tuple[int, int]], avoid_people: bool = True, banned: frozenset = frozenset(),
              wide: bool = True) -> list[tuple[int, int, int]] | None:
        """Fewest steps, then fewest turns, from the player's tile to any goal tile. Returns
        (x, y, side) for each tile after the start; side is -1/1 when a vertical step must keep
        to the left/right edge of the tile. `banned`: (x, y, nx, ny) diagonals to leave out (walk()
        adds one that did not move); `wide`: the corner rule in diagonal_ok."""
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
                out, n = [], node
                while n in prev:
                    out.append((n[0], n[1], prev[n][1]))
                    n = prev[n][0]
                return out[::-1]
            for name, (dx, dy) in DIRS.items():
                nx, ny = x + dx, y + dy
                side = 0
                if dx and dy:
                    if (x, y, nx, ny) in banned or not self.diagonal_ok(x, y, nx, ny, wide):
                        continue
                    np_ = self.step_onto(nx, ny, plane)
                else:
                    np_, side = self.cardinal_step(x, y, dx, dy, plane)
                if np_ < 0 and (nx, ny) in goal and self.in_room(nx, ny):
                    np_ = plane  # the exit tile itself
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
                    prev[nnode] = (node, side)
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


def leader_pos(ra: RetroArch) -> tuple[int, int]:
    """The leader's 8.8 position in two reads (a full Room takes about sixty in a big room)."""
    slot = ra.read(ct.LEADER_SLOT, 1)[0]
    b = ra.read(ct.OBJ_X + slot, 0x82)
    return b[0] | b[1] << 8, b[0x80] | b[0x81] << 8


FEET = 0xF0  # vertical legs stop with the walker's feet near the bottom of the tile, as the probes assume


def _walk_leg(ra: RetroArch, room: Room, direction: str, target: tuple[int, int], side: int = 0) -> str:
    """Hold `direction` (with left/right added for a sided vertical leg) until the leader passes the target tile's centre on the leg's axis
    (diagonals: the y axis), the room changes, or a text box starts. Returns the STEPS reply."""
    dx, dy = DIRS[direction]
    slot = room.slot
    edge_right = None
    if dy and not dx and side:
        # a doorway on the line between two tiles: slide to that line first, then walk straight
        # through. Holding the diagonal instead carried the walker past the line into the next
        # tile, where the step is blocked (seen at every Manoria doorway, sessions 12 and 13)
        xaddr = f"{ct.OBJ_X + slot + 1:x}:{ct.OBJ_X + slot:x}"
        edge = room.tile[0] * 256 + (0 if side < 0 else 0x100)
        if side > 0:
            edge_right = edge
        if room.pos[0] != edge:
            way, op = ("right", ">=") if room.pos[0] < edge else ("left", "<=")
            ra.steps(f"press 1 {way} 30; stop {xaddr} {op} {edge}")
        side = 0
    elif dy and not dx and abs((room.pos[0] & 0xFF) - 0x80) > 0x30:
        # the up/down probes sit 0x70 either side of the walker: centre it in its tile first
        xaddr = f"{ct.OBJ_X + slot + 1:x}:{ct.OBJ_X + slot:x}"
        centre = room.tile[0] * 256 + 0x80
        way, op = ("right", ">=") if (room.pos[0] & 0xFF) < 0x80 else ("left", "<=")
        ra.steps(f"press 1 {way} 20; stop {xaddr} {op} {centre}")
    if not dy and (room.pos[1] & 0xFF) < FEET - 0x40 and not room.is_ledge(*room.tile):
        # the route's sideways probes sit near the bottom of the tile, where the walker's feet are;
        # standing high in a tile, a half wall's solid top half can block a step the route allows
        # (seen live in Guardia Forest at (8,25)): step down to the feet line first
        yaddr = f"{ct.OBJ_Y + slot + 1:x}:{ct.OBJ_Y + slot:x}"
        ra.steps(f"press 1 down 20; stop {yaddr} >= {room.tile[1] * 256 + FEET}")
    if dy:
        addr = f"{ct.OBJ_Y + slot + 1:x}:{ct.OBJ_Y + slot:x}"
        feet = 0x70 if dy > 0 and room.is_ledge(*target) else FEET   # on a ledge the feet stop at 0x7F
        value, op = target[1] * 256 + feet, ">=" if dy > 0 else "<="
    else:
        addr = f"{ct.OBJ_X + slot + 1:x}:{ct.OBJ_X + slot:x}"
        value, op = target[0] * 256 + 0x80, ">=" if dx > 0 else "<="
    tiles = max(abs(target[0] - room.tile[0]), abs(target[1] - room.tile[1]))
    frames = min(540, tiles * 24 + 30)
    held = direction + ("+left" if side < 0 else "+right" if side > 0 else "")
    script = (f"press 1 {held} {frames}; stop {addr} {op} {value}; "
              f"stop {ct.LOCATION:x} != {room.loc & 0xFF}; stop becomes {ct.TEXTBOX:x} != 0")
    reply = ra.steps(script)
    if edge_right is not None:
        # a doorway on a tile's right edge leaves the walker on the line, x = (tile + 1) * 256, which
        # reads as the next tile over; the route then plans from the wrong tile and can loop (session 84,
        # Ocean Palace Side Rooms: a diagonal and this leg, back and forth). Step just inside the tile.
        xaddr = f"{ct.OBJ_X + slot + 1:x}:{ct.OBJ_X + slot:x}"
        x = leader_pos(ra)[0]
        if x >= edge_right and ra.read(ct.LOCATION, 1)[0] == room.loc & 0xFF:
            ra.steps(f"press 1 left 6; stop {xaddr} <= {edge_right - 1}")
    return reply


def walk(ra: RetroArch, goal: set[tuple[int, int]], push: str | None = None, tries: int = 4) -> tuple[bool, list[str]]:
    """Walk to any tile in `goal`, replanning when blocked. `push`: keep walking that way at the
    end (through a door) until the room changes. Returns (arrived, log lines)."""
    log: list[str] = []
    if not settle(ra):
        return False, ["the player does not have control (cutscene, menu or room change); try again after it"]
    planes = None
    start_loc = Room(ra).loc
    stalls = 0
    banned: set = set()   # diagonals that did not move: leave them out of later routes
    best = 1 << 30   # shortest remaining route seen; a leg that does not beat it is a stall
    last_dir = None
    for _ in range(40):  # legs, including replans
        room = Room(ra, planes)
        planes = room.planes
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
            if min(abs(after.tile[0] - gx) + abs(after.tile[1] - gy) for gx, gy in goal) > 4:
                # some exits lead to another part of the same room (Prison Stairwells): the room id
                # stays, the player reappears far away
                log.append(f"walked {push} through the exit: came out at {after.tile} in the same room")
                return True, log
            log.append(f"pushed {push} at {room.tile} but the room did not change ({reply.splitlines()[0]})")
            return False, log
        bn = frozenset(banned)
        clear = room.route(goal, banned=bn)
        path = clear or room.route(goal, avoid_people=False, banned=bn)
        if not path and planes:
            # the kept planes may be stale (an event can open a door): read them once more
            room, planes = Room(ra), None
            clear = room.route(goal, banned=bn)
            path = clear or room.route(goal, avoid_people=False, banned=bn)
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
                    near = sorted({t[:2] for t in path if t[:2] in room.people})
                    log.append(f"people stand in the only way through, around {near}; they did not move."
                               " Talking to them may say why (the story can close a path).")
                return False, log
        first = legs(room.tile, path)[0]
        dx, dy = DIRS[first[0]]
        target = (room.tile[0] + dx * first[1], room.tile[1] + dy * first[1])
        before = room.tile
        reply = _walk_leg(ra, room, first[0], target, first[2])
        last_dir = first[0]
        x, y = leader_pos(ra)
        now = (x >> 8, y >> 8)
        log.append(f"{describe([first])}: {before} -> {now} ({' '.join(reply.split())})")
        if now == before:
            if dx and dy:
                banned.add((before[0], before[1], before[0] + dx, before[1] + dy))
                log.append(f"the diagonal {first[0]} from {before} did not move: routing without it")
            else:
                log.append(unstick(ra, Room(ra, planes)))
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
        if leader_pos(ra) != room.pos:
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


def legs(start: tuple[int, int], path: list[tuple[int, int, int]]) -> list[tuple[str, int, int]]:
    """[(direction, tiles, side), ...] from a route; side -1/1 = keep to the tile's left/right edge."""
    names = {v: k for k, v in DIRS.items()}
    out: list[list] = []
    cur = start
    for x, y, side in path:
        d = names[(x - cur[0], y - cur[1])]
        if out and out[-1][0] == d and out[-1][2] == side:
            out[-1][1] += 1
        else:
            out.append([d, 1, side])
        cur = (x, y)
    return [(d, n, side) for d, n, side in out]


def describe(legs_: list[tuple[str, int, int]]) -> str:
    return ", ".join(f"{n} {d}" + (" keeping left" if side < 0 else " keeping right" if side > 0 else "")
                     for d, n, side in legs_) or "here"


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
            elif y in room.chest_rows and not room.treasure[(y << 8) | x] & 0x80:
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
