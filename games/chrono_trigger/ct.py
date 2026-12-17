# SPDX-License-Identifier: GPL-3.0-only
"""Chrono Trigger (USA) game state from work RAM.

Addresses are 0-based WRAM offsets ($7E0000 = 0, $7F0000 = 0x10000).
VERIFIED = read live on 2026-12-15 and matched to the screen, including
the battle fields (two Blue Imp fights in Truce Canyon: party HP 70 to 57
matched the battle window frame by frame, the command menu byte matched
the open Att/Tech/Item menu, enemy ids read 0x0C and turned 0xFF as each
imp fell). Enemy HP was only seen at full (13) and 0, since Crono killed
each imp in one hit. The choice box byte is still unverified.
"""
from __future__ import annotations

import csv
from functools import cache
from pathlib import Path

from retro_agent.retroarch import RetroArch

DATA = Path(__file__).resolve().parent / "data"
CHARACTERS = ["Crono", "Marle", "Lucca", "Robo", "Frog", "Ayla", "Magus"]

# VERIFIED
PARTY = 0x2980          # 3 x u8 character id, 0x80 = empty
CHAR_BLOCK = 0x2600     # + id * 0x50: +3 HP, +5 max HP, +7 MP, +9 max MP (u16), +0x12 level
CHAR_STRIDE = 0x50
LOCATION = 0x0100       # u16, low 9 bits
LEADER_SLOT = 0x0197    # object slot of the party leader
OBJ_X, OBJ_Y, OBJ_FACING = 0x1800, 0x1880, 0x1600  # + slot; x/y are 8.8, tile = high byte
CONTROL = 0x011F        # nonzero when the player can move (stays 1 in the menu)
TEXTBOX = 0x0129        # 0 none, 1-5 opening, 6 typing, 7 waiting for A, 8+ page turn / closing
MENU = 0x0A00           # 01 06 while the field menu is open
GOLD = 0x2C53           # u24
NAMES = 0x2C23          # 6 bytes per character id, game font: A-Z 0xA0.., a-z 0xBA.., 0 ends
STORY = 0x10000         # u8 story counter; reads 40 41 42 43 during time travel
INV_IDS, INV_COUNTS = 0x2400, 0x2500
BATTLE_MENU = 0x95D5    # 0x80 outside battle; 0-2 = seat whose command menu is open; 0xFF none.
                        # Also not 0x80 (62) on naming screens and in the field menu (seen 2026-12-15),
                        # so not a battle flag alone.

IN_BATTLE = 0x0117      # bit 0 set for the whole fight
BATTLE_STATS = 0x5E00   # + slot * 0x80: +0x30 HP, +0x32 max HP, +0x34 MP; slots 0-2 party, 3-10 enemies
ENEMY_IDS = 0xAF02      # + n, 0xFF = gone (the field HP at $2603 only updates when the fight ends)

# a dialogue choice box. LIVE (2026-12-16, Magus at the North Cape, a read-only watch during session 91):
# $0162 1 while the question is drawn, 2 with the cursor live, 3 just after the pick, then 0;
# $0163 the highlighted option while it is 2, counted from 1 (1 -> 2 when the player moved to "No")
CHOICE, CHOICE_ROW = 0x0162, 0x0163
# from sources, not yet matched live
FACING = {0: "up", 1: "down", 2: "left", 3: "right"}


@cache
def _names(name: str) -> dict[int, str]:
    with open(DATA / f"{name}.csv") as f:
        return {int(r["id"], 16): r["name"] for r in csv.DictReader(f)}


def decode_name(b: bytes) -> str:
    out = []
    for x in b:
        if x == 0:
            break
        out.append(chr(65 + x - 0xA0) if 0xA0 <= x < 0xBA else chr(97 + x - 0xBA) if 0xBA <= x < 0xD4 else "?")
    return "".join(out)


def _u16(b: bytes, i: int = 0) -> int:
    return b[i] | b[i + 1] << 8


def read_state(ra: RetroArch) -> dict:
    lo = ra.read(LOCATION, 2)
    flags = ra.read(0x0117, 0x13)              # 0x0117 .. 0x0129
    slot = ra.read(LEADER_SLOT, 1)[0]
    pos = ra.read(OBJ_X + slot, 2), ra.read(OBJ_Y + slot, 2), ra.read(OBJ_FACING + slot, 1)
    party_ids = ra.read(PARTY, 3)
    chars = ra.read(CHAR_BLOCK, CHAR_STRIDE * 7)
    names = ra.read(NAMES, 6 * 7)
    menu = ra.read(MENU, 2)
    gold = ra.read(GOLD, 3)
    story = ra.read(STORY, 4)
    battle_menu = ra.read(BATTLE_MENU, 1)[0]
    choice, choice_row = ra.read(CHOICE, 2)

    loc = _u16(lo) & 0x1FF
    in_battle = battle_menu != 0x80 and bool(flags[IN_BATTLE - 0x0117] & 1)
    # $95D5 also reads 62 in the field menu and for ~20 frames after it closes (seen 2026-12-15)
    special = battle_menu != 0x80 and not in_battle and menu != b"\x01\x06"
    party = []
    for seat, cid in enumerate(party_ids):
        if cid >= len(CHARACTERS):
            continue
        c = chars[cid * CHAR_STRIDE:(cid + 1) * CHAR_STRIDE]
        given = decode_name(names[cid * 6:cid * 6 + 6])
        name = CHARACTERS[cid] if given == CHARACTERS[cid] else f"{CHARACTERS[cid]} (named {given!r})"
        party.append({"seat": seat, "name": name, "level": c[0x12],
                      "hp": _u16(c, 3), "max_hp": _u16(c, 5), "mp": _u16(c, 7), "max_mp": _u16(c, 9)})

    state = {
        "location_id": loc,
        "location": _names("locations").get(loc, "?"),
        "tile": (_u16(pos[0]) >> 8, _u16(pos[1]) >> 8),
        "facing": FACING.get(pos[2][0], pos[2][0]),
        "control": bool(flags[CONTROL - 0x0117]),
        "textbox": flags[TEXTBOX - 0x0117],
        "menu_open": menu == b"\x01\x06",
        "choice_box": choice,
        "choice_row": choice_row if choice == 2 else None,
        "in_battle": in_battle,
        "special_screen": special,
        # logged every read, so the battle fields can be checked even if in_battle is wrong
        "raw": {"0117": flags[0], "95d5": battle_menu, "af02": ra.read(ENEMY_IDS, 8).hex(),
                "5e30": _u16(ra.read(BATTLE_STATS + 0x30, 2)), "5fb0": _u16(ra.read(BATTLE_STATS + 3 * 0x80 + 0x30, 2))},
        "party": party,
        "gold": gold[0] | gold[1] << 8 | gold[2] << 16,
        "story": None if story == b"\x40\x41\x42\x43" else story[0],
    }
    if in_battle:
        stats = ra.read(BATTLE_STATS, 0x80 * 11)
        enemy_ids = ra.read(ENEMY_IDS, 8)
        for p in party:
            s = stats[p["seat"] * 0x80:]
            p["battle_hp"], p["battle_max_hp"], p["battle_mp"] = _u16(s, 0x30), _u16(s, 0x32), _u16(s, 0x34)
        state["command_menu_seat"] = None if battle_menu == 0xFF else battle_menu
        state["enemies"] = [
            {"name": _names("enemies").get(eid, f"#{eid:02x}"), "hp": _u16(stats[(3 + n) * 0x80:], 0x30)}
            for n, eid in enumerate(enemy_ids) if eid != 0xFF
        ]
    return state


TEXTBOX_WORDS = {0: "none", 6: "typing", 7: "waiting for A"}


def summary(s: dict, battle_detail: bool = True) -> str:
    """Compact text for the model."""
    tb = s["textbox"]
    world = 0x1F0 <= s["location_id"] <= 0x1F7
    mode = ("battle" if s["in_battle"] else
            "world map (no room grid; use world_map and go_to_place)" if world and s["control"] else
            "special screen (a naming screen, shop or menu closing? on a naming screen accept the name with start, not a)" if s["special_screen"] else
            "menu" if s["menu_open"] else
            "dialogue" if tb else "field" if s["control"] else "cutscene")
    lines = [
        f"mode: {mode}",
        f"location: {s['location']} (id {s['location_id']:#05x})"
        + ("" if world else f", tile {s['tile'][0]},{s['tile'][1]}, facing {s['facing']}"),
        f"textbox: {TEXTBOX_WORDS.get(tb, 'opening' if tb < 6 else 'closing/turning page')} ({tb})"
        + (f"; CHOICE BOX OPEN, cursor on option {s['choice_row']} (up/down to move, press a with confirm_choice=True to pick)"
           if s["choice_box"] == 2 else ""),
        ("party: " + ", ".join(f"{p['name']} Lv{p['level']}" for p in s["party"])
         + " (live HP and MP are in the battle lines; the field copy only updates after the battle)"
         if s["in_battle"] else
         "party: " + "; ".join(f"{p['name']} Lv{p['level']} HP {p['hp']}/{p['max_hp']} MP {p['mp']}/{p['max_mp']}" for p in s["party"])),
        f"gold: {s['gold']}  story: {'time travel' if s['story'] is None else hex(s['story'])}",
    ]
    if s["in_battle"] and battle_detail:
        lines.append("battle:")
        lines.append("  party: " + "; ".join(f"{p['name']} HP {p['battle_hp']}/{p['battle_max_hp']} MP {p['battle_mp']}" for p in s["party"]))
        lines.append("  enemies: " + ("; ".join(f"{e['name']} HP {e['hp']}" for e in s["enemies"]) or "none listed"))
        seat = s.get("command_menu_seat")
        lines.append(f"  command menu open for: {s['party'][seat]['name'] if seat is not None and seat < len(s['party']) else 'nobody'}")
    return "\n".join(lines)


def inventory(ra: RetroArch) -> list[tuple[str, int]]:
    ids, counts = ra.read(INV_IDS, 256), ra.read(INV_COUNTS, 256)
    items = _names("items")
    return [(items.get(i, f"#{i:02x}"), n) for i, n in zip(ids, counts) if i and n]
