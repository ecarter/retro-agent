# SPDX-License-Identifier: GPL-3.0-only
"""Chrono Trigger battles: read the fight, and take one turn by name through the game's own menus.

Every menu move is checked against the game's cursor bytes, never counted blind. Addresses from
open-game-access's Chrono Trigger adapter (GPL-3.0; its documentation and its source,
Core/ct_adapter.cpp, were both read) and the ct_disassembly RAM labels (CC0), checked live in the
Cathedral fight (600 AD):
  $95D5 seat whose command menu is open (FF none, 80 out of battle)
  $95DC + seat: that seat's cursor row: 0 Attack, 1 Tech, 2 Item (seat 2 at $95DE, checked live
    with Frog in the Manoria Antechamber)          $95DB list open: 1 techs, 2 items
  $9EE3 the highlighted tech's id (FF empty)            $9609 1 while choosing a target
  $A62D the target under the hand: 0-2 a party seat, 3-10 an enemy slot + 3
  $AEFF seats (character ids)    $5E2D + seat*0x80: +3 HP, +5 max HP, +7 MP, +9 max MP
  $AF02 + slot enemy ids (FF gone)    $5FAD + slot*0x80: +3 HP, +5 max HP
  $1580 battle item list, 5-byte records (+0 id, +3 count); cursor row $95E5 + scroll $95E6.
    One column, a 3-row window; the highlighted record is $95E6 + $95E5. Battle entry stages the
    bag into it slot by slot, and an EMPTY bag slot leaves a blank record (id 0) mid-list, a blank
    row on screen; a record with count 0 can't be picked (BelthasarProject's
    disasm/notes/battle_item_slice.md, sections 2.0-2.4; the reader used to stop at the first blank)
  $5F80 + slot*0x80 + 0x6C: an enemy's four element bytes, Lightning, Shadow, Water, Fire. LIVE
    (Magus, session 64): 0x03 the barrier's open element, 0x84 the blocked ones (they heal him),
    0x04 each in his second phase. Bit 7 set = the element heals it. Byte 0 Lightning and byte 3
    Fire were matched by casting; Shadow and Water are the remaining two in the game's usual order
  $2837 + character id: single techs learned, one bit each, bit 7 = the first
ROM tables: techs $CC:15C4, items $CC:0B5E, enemies $CC:6500 (11-byte names), tech MP $CC:253B.
"""
from __future__ import annotations

from functools import cache

from . import ct
from . import nav
from retro_agent.retroarch import RetroArch

TURN, ROW, LIST, TECH_PICK, TARGETING, TARGET = 0x95D5, 0x95DC, 0x95DB, 0x9EE3, 0x9609, 0xA62D
SEATS, MEMBER, ENEMY_IDS, ENEMY = 0xAEFF, 0x5E2D, 0xAF02, 0x5FAD
ITEMS, ITEM_ROW, ITEM_SCROLL = 0x1580, 0x95E5, 0x95E6
TECHS_LEARNED = 0x2837
ROM_TECHS, ROM_ITEMS, ROM_ENEMIES, ROM_TECH_MP = 0x0C15C4, 0x0C0B5E, 0x0C6500, 0x0C253B
ROWS = {"attack": 0, "tech": 1, "item": 2}
ENEMY_ELEMENTS = 0x5F80 + 0x6C   # + slot * 0x80, four bytes
ELEMENTS = ("Lightning", "Shadow", "Water", "Fire")
_last_named: str | None = None   # the named enemy of the fight in progress
# single techs by element, as the tech list names them (spaces dropped, lower case); techs not
# listed here (physical, healing, status, combos) are not checked
TECH_ELEMENT = {
    "lightning": 0, "lightning2": 0, "luminaire": 0,
    "laserspin": 1, "areabomb": 1, "shock": 1, "darkbomb": 1, "darkmist": 1, "darkmatter": 1,
    "ice": 2, "ice2": 2, "water": 2, "water2": 2,
    "fire": 3, "fire2": 3, "flare": 3, "napalm": 3, "flametoss": 3,
}


def _decode(b: bytes) -> str:
    out = []
    for x in b:
        if 0xA0 <= x < 0xBA:
            out.append(chr(65 + x - 0xA0))
        elif 0xBA <= x < 0xD4:
            out.append(chr(97 + x - 0xBA))
        elif 0xD4 <= x < 0xDE:
            out.append(chr(48 + x - 0xD4))
        elif x in (0xEF, 0xFF):
            out.append(" ")
        elif x == 0xE8:
            out.append(".")
        elif x == 0xE3:
            out.append("-")
        # 0x20-0x2F are icons (sword, magic): skipped
    return " ".join("".join(out).split())


@cache
def tech_name(i: int) -> str:
    return _decode(nav.rom()[ROM_TECHS + i * 11:ROM_TECHS + i * 11 + 11])


@cache
def item_name(i: int) -> str:
    return _decode(nav.rom()[ROM_ITEMS + i * 11:ROM_ITEMS + i * 11 + 11])


@cache
def enemy_name(i: int) -> str:
    return _decode(nav.rom()[ROM_ENEMIES + i * 11:ROM_ENEMIES + i * 11 + 11])


def tech_mp(i: int) -> int:
    return nav.rom()[ROM_TECH_MP + i]


def _u16(b: bytes, i: int) -> int:
    return b[i] | b[i + 1] << 8


def read(ra: RetroArch) -> dict:
    turn = ra.read(TURN, 1)[0]
    if turn == 0x80:  # out of battle: the battle tables hold leftovers
        return {"in_battle": False, "turn_seat": None, "party": [], "enemies": [], "items": []}
    seats = ra.read(SEATS, 3)
    members = ra.read(MEMBER, 0x80 * 3)
    ids = ra.read(ENEMY_IDS, 8)
    enemies = ra.read(ENEMY, 0x80 * 8)
    learned = ra.read(TECHS_LEARNED, 7)
    order = ra.read(ct.PARTY, 3)
    party = []
    for seat, cid in enumerate(seats):
        down = False
        if cid == 0xFF and order[seat] < 7:
            # a fallen member's seat reads FF while the field party order keeps the id (seen live, Black
            # Omen guards): without this a dead Robo vanished from the list and Revive could not name him
            cid, down = order[seat], True
        if cid >= 7:
            continue
        m = members[seat * 0x80:]
        techs = [cid * 8 + k + 1 for k in range(8) if learned[cid] & (0x80 >> k)]
        party.append({"seat": seat, "name": ct.CHARACTERS[cid], "hp": 0 if down else _u16(m, 3), "max_hp": _u16(m, 5),
                      "mp": _u16(m, 7), "max_mp": _u16(m, 9), "down": down,
                      "techs": [{"id": t, "name": tech_name(t), "mp": tech_mp(t)} for t in techs]})
    foes = []
    loading = False
    for slot, eid in enumerate(ids):
        if eid == 0xFF:
            continue
        e = enemies[slot * 0x80:]
        if _u16(e, 5) == 0 or _u16(e, 3) > _u16(e, 5):
            # the tables are not filled yet: a list read as a Lavos round opened showed "Nu HP 57343/55551"
            # and five "Nu HP 0/0" (session 118)
            loading = True
            continue
        el = e[ENEMY_ELEMENTS - ENEMY:ENEMY_ELEMENTS - ENEMY + 4]
        foes.append({"slot": slot, "name": enemy_name(eid), "hp": _u16(e, 3), "max_hp": _u16(e, 5),
                     "absorbs": [ELEMENTS[k] for k in range(4) if el[k] & 0x80]})
    # some boss parts have a blank name in the ROM (the Lavos Spawn's head read as "6  HP 4000/4000",
    # session 100): call them part of the named enemy beside them
    global _last_named
    named = next((f["name"] for f in foes if f["name"].strip()), None)
    if turn == 0x80:
        _last_named = None
    elif named:
        _last_named = named
    named = named or _last_named   # the named body can die first (Lavos's phase-1 rounds, session 110)
    for f in foes:
        if not f["name"].strip():
            f["name"] = f"(part of {named})" if named else "(unnamed enemy)"
    raw = ra.read(ITEMS, 5 * 256)
    items = []
    for k in range(256):
        iid, count = raw[k * 5], raw[k * 5 + 3]
        if iid == 0 or count == 0:
            continue  # a blank row (an empty bag slot), or used up this fight: neither can be picked
        items.append({"index": k, "id": iid, "name": item_name(iid), "count": count})
    return {"in_battle": turn != 0x80, "turn_seat": turn if turn < 3 else None, "party": party,
            "enemies": foes, "items": items,
            # item counts stop at 99, so any count above that means the tables are not filled yet: a list read
            # as a Lavos round opened showed "2 Nu HP 13877/18003" next to "Beret x198" (session 122)
            "loading": (loading and not foes) or any(i["count"] > 99 for i in items)}


def describe(b: dict) -> str:
    if not b["in_battle"]:
        return "Not in battle."
    who = next((p["name"] for p in b["party"] if p["seat"] == b["turn_seat"]), None)
    lines = [f"Battle. {'Turn: ' + who if who else 'No command menu open (the fight is running).'}"]
    for p in b["party"]:
        techs = ", ".join(f"{t['name']} ({t['mp']} MP)" for t in p["techs"]) or "none"
        if p.get("down"):
            lines.append(f"- {p['name']}: DOWN (0 HP): revive with an item (Revive) or a tech that revives")
            continue
        lines.append(f"- {p['name']}: HP {p['hp']}/{p['max_hp']}, MP {p['mp']}/{p['max_mp']}; techs: {techs}")
    if b.get("loading"):
        lines.append("Enemies: not readable yet (the battle is still loading); wait a moment and look again")
    else:
        lines.append("Enemies (target by number): " + "; ".join(
            f"{e['slot']} {e['name']} HP {e['hp']}/{e['max_hp']}"
            + (f" (healed by {', '.join(e['absorbs'])} right now)" if e.get("absorbs") else "") for e in b["enemies"]))
    if b.get("loading"):
        lines.append("Items: not readable yet")   # the item tables are junk too ("Wallet x60", session 120)
    else:
        lines.append("Items: " + (", ".join(f"{i['name']} x{i['count']}" for i in b["items"]) or "none"))
    return "\n".join(lines)


def _byte(ra: RetroArch, a: int) -> int:
    return ra.read(a, 1)[0]


def _tap(ra: RetroArch, button: str, after: int = 8) -> None:
    ra.steps(f"press 1 {button} 2; run {after}")


def wait_for_turn(ra: RetroArch, max_seconds: int = 30) -> int | None:
    """Run until a command menu opens (returns the seat) or the battle ends (None)."""
    for _ in range(max(1, max_seconds * 60 // 540)):
        t = _byte(ra, TURN)
        if t < 3:
            return t
        if t == 0x80:
            return None
        ra.steps(f"run 540; stop {TURN:x} < 3; stop {TURN:x} == 0x80")
    t = _byte(ra, TURN)
    return t if t < 3 else None


def _cycle_to(ra: RetroArch, read_value, want, moves=("down", "right", "up", "left"), limit: int = 12) -> bool:
    """Press moves until read_value() == want; a direction is dropped once its values repeat. The
    game misses a tap now and then, so a tap that changes nothing is tried twice more before the
    direction counts as finished."""
    if read_value() == want:
        return True
    for d in moves:
        last = read_value()
        seen = {last}
        misses = 0
        for _ in range(limit):
            _tap(ra, d)
            v = read_value()
            if v == want:
                return True
            if v == last and misses < 2:
                misses += 1
                ra.run(6)
                continue
            if v in seen:
                break
            misses = 0
            seen.add(v)
            last = v
    return read_value() == want


def _list_to(ra: RetroArch, want: int) -> bool:
    """Move the item list's highlight ($95E6 + $95E5) to record `want`: down while below it, up
    while above. It is one column, so the index moves by one per press; a press that changes
    nothing is retried, and four in a row (the list's end, or a stuck menu) give up."""
    value = lambda: _byte(ra, ITEM_ROW) + _byte(ra, ITEM_SCROLL)
    cur, stuck = value(), 0
    for _ in range(abs(want - cur) * 3 + 12):
        if cur == want:
            return True
        _tap(ra, "down" if cur < want else "up")
        v = value()
        if v == cur:
            stuck += 1
            if stuck >= 4:
                return False
            ra.run(6)
        else:
            stuck = 0
        cur = v
    return cur == want


def take_turn(ra: RetroArch, action: str, choice: str | None = None, target: str | int | None = None,
              who: str | None = None) -> tuple[bool, list[str]]:
    """One turn: action attack|tech|item; choice a tech or item name; target an enemy number (its slot,
    as describe() lists them), a party member's name, or None for the game's default."""
    log: list[str] = []
    action = action.lower().strip()
    if action not in ROWS:
        return False, ["action is attack, tech or item"]
    seat = wait_for_turn(ra)
    if seat is None:
        return False, ["the battle is over" if _byte(ra, TURN) == 0x80 else "no command menu opened within 30 seconds"]
    b = read(ra)
    me = next((p for p in b["party"] if p["seat"] == seat), None)
    for _ in range(6):
        # seen once (prison guard ambush, session 21): a turn for a seat the seat table did not
        # list yet, which crashed the tool. Give the table up to a second to fill in.
        if me:
            break
        ra.run(10)
        seat = wait_for_turn(ra)
        if seat is None:
            return False, ["the battle is over" if _byte(ra, TURN) == 0x80 else "no command menu opened within 30 seconds"]
        b = read(ra)
        me = next((p for p in b["party"] if p["seat"] == seat), None)
    if not me:
        return False, [f"the command menu is open for seat {seat}, but the battle lists no party member"
                       f" there (seats: {', '.join(p['name'] + ' ' + str(p['seat']) for p in b['party'])}); try again"]
    log.append(f"{me['name']}'s turn")
    if who and me["name"].lower() != who.strip().lower():
        return False, log + [f"this {action} was for {who}; nothing done, the menu is still open for {me['name']}"]

    # 0. check the request before touching the menu: a refusal used to leave the cursor on "Tech", which
    # the player took for a stuck menu and spent a call backing out of (session 120)
    if action == "tech":
        known = next((t for t in me["techs"] if choice and t["name"].lower() == choice.lower()), None)
        if not known:
            return False, log + [f"{me['name']} knows no tech {choice!r} (the menu is untouched); known: "
                                 + (", ".join(t["name"] for t in me["techs"]) or "none")]
        if me["mp"] < known["mp"]:
            return False, log + [f"{known['name']} needs {known['mp']} MP; {me['name']} has {me['mp']} (the menu is untouched)"]
    elif action == "item" and not any(choice and i["name"].lower() == choice.lower() for i in b["items"]):
        return False, log + [f"no item {choice!r} (the menu is untouched); items: "
                             + (", ".join(i["name"] for i in b["items"]) or "none")]

    # 1. the command row
    if not _cycle_to(ra, lambda: _byte(ra, ROW + seat), ROWS[action], moves=("down", "up"), limit=4):
        return False, log + [f"could not move the command cursor to {action}"]

    # 2. the tech or item
    if action == "tech":
        want = next((t for t in me["techs"] if choice and t["name"].lower() == choice.lower()), None)
        if not want:
            return False, log + [f"{me['name']} knows no tech {choice!r}; known: " + (", ".join(t["name"] for t in me["techs"]) or "none")]
        if me["mp"] < want["mp"]:
            return False, log + [f"{want['name']} needs {want['mp']} MP; {me['name']} has {me['mp']}"]
        _tap(ra, "a", 12)
        if _byte(ra, LIST) != 1:
            return False, log + ["the tech list did not open"]
        if not _cycle_to(ra, lambda: (ra.run(4), _byte(ra, TECH_PICK))[1], want["id"]):
            _tap(ra, "b")
            return False, log + [f"could not find {want['name']} in the tech list"]
        log.append(f"tech {want['name']}")
    elif action == "item":
        want = next((i for i in b["items"] if choice and i["name"].lower() == choice.lower()), None)
        if not want:
            return False, log + [f"no item {choice!r}; items: " + (", ".join(i["name"] for i in b["items"]) or "none")]
        _tap(ra, "a", 12)
        if _byte(ra, LIST) != 2:
            return False, log + ["the item list did not open"]
        if not _list_to(ra, want["index"]) or ra.read(ITEMS + want["index"] * 5, 1)[0] != want["id"]:
            at = _byte(ra, ITEM_ROW) + _byte(ra, ITEM_SCROLL)
            _tap(ra, "b")
            return False, log + [f"could not move the item cursor to {want['name']} (row {want['index']}; it stopped at row {at})"]
        log.append(f"item {want['name']}")

    # 3. into targeting (some techs hit everyone or the user, and skip it)
    _tap(ra, "a", 12)
    if action != "attack" and _byte(ra, TARGETING) != 1 and _byte(ra, LIST) == ROWS[action] and _byte(ra, TURN) == seat:
        # the list is still open: the game did not take the pick. In session 108 Ayla's Tail Spin stayed
        # highlighted and A did nothing, yet this reported "done" (reproduced in the Black Omen's Laser
        # Guard fight: Cat Attack and Rock Throw were taken on the same turn, Tail Spin was not)
        _tap(ra, "a", 12)   # one more try, in case the tap was dropped
        if _byte(ra, TARGETING) != 1 and _byte(ra, LIST) == ROWS[action] and _byte(ra, TURN) == seat:
            _tap(ra, "b")
            return False, log + [f"the game did not accept {choice} (pressing A on it did nothing: greyed out or not"
                                 f" usable right now); the menu is back at the command row: try another tech, attack or an item"]
    if _byte(ra, TARGETING) == 1 and target is not None:
        if isinstance(target, str) and not target.strip().isdigit():
            ally = next((p for p in b["party"] if p["name"].lower() == target.strip().lower()), None)
            if not ally:
                _tap(ra, "b")
                return False, log + [f"no party member {target!r}"]
            want_t = ally["seat"]
        else:
            slot = int(target)
            if not any(e["slot"] == slot for e in b["enemies"]):
                _tap(ra, "b")
                return False, log + [f"no enemy {slot}; enemies: " + ", ".join(f"{e['slot']} {e['name']}" for e in b["enemies"])]
            want_t = slot + 3
        spots = set()
        if not _cycle_to(ra, lambda: (spots.add(_byte(ra, TARGET)), _byte(ra, TARGET))[1], want_t):
            if len(spots) > 1 or want_t < 3:
                _tap(ra, "b")
                return False, log + ["could not put the hand on that target"]
            # the hand never moved: the tech hits every enemy (Magus's Lightning2 on a Lavos part, session
            # 111, failed here). Check the element against the one asked for, then cast on all.
            log.append("hits all enemies (the hand does not move)")
            tv = want_t
        else:
            tv = _byte(ra, TARGET)
        element = TECH_ELEMENT.get(want["name"].lower().replace(" ", "")) if action == "tech" else None
        if element is not None and tv >= 3:
            # read the target's element bytes now, as late as possible: Magus's barrier changes
            # every few seconds, and a spell on the wrong one heals him (sessions 63-64)
            el = ra.read(ENEMY_ELEMENTS + (tv - 3) * 0x80, 4)
            if el[element] & 0x80:
                _tap(ra, "b")
                _tap(ra, "b")
                open_ = [ELEMENTS[k] for k in range(4) if not el[k] & 0x80]
                return False, log + [f"not cast: {ELEMENTS[element]} would heal that target right now"
                                     f" (open to: {', '.join(open_) or 'nothing'}); the menu is back at the command row"]
        log.append("target " + (next((p["name"] for p in b["party"] if p["seat"] == tv), f"seat {tv}") if tv < 3
                                else next((f"{e['slot']} {e['name']}" for e in b["enemies"] if e["slot"] == tv - 3), f"slot {tv - 3}")))
    if _byte(ra, TARGETING) == 1:
        _tap(ra, "a", 4)   # confirm the target
        ra.run(8)
        if _byte(ra, TARGETING) == 1 and _byte(ra, TURN) == seat:
            # the hand is still up on the same member's turn: the confirm was dropped and nothing was cast
            # (session 177's "done" Fire 2 that never went off; reproduced live by dropping this tap)
            _tap(ra, "a", 4)

    # 4. let the action play out, then run to the next command menu or the end. Another member's menu
    # can open while this action is still on screen (seen live: Lucca's hit landed after Crono's menu
    # opened), so the action gets a minimum time before its result is read.
    ra.steps(f"run 120; stop {TURN:x} == 0xff; stop {TURN:x} == 0x80")
    ra.steps(f"run {180 if action == 'tech' else 120}; stop {TURN:x} == 0x80")
    nxt = wait_for_turn(ra)
    after = read(ra)
    if nxt is None and not after["in_battle"]:
        log.append("the battle is over")
    elif action == "item":
        # session 120: a Revive reported done while the bag still held as many and Marle stayed down
        left = next((i["count"] for i in after["items"] if i["id"] == want["id"]), 0)
        if left >= want["count"]:
            log.append(f"but {want['name']} is still x{left}: the item has not gone off (yet); check before acting again")
    elif action == "tech":
        # session 177: Magus's Fire 2 reported done while his menu was open again and his MP unchanged;
        # resending it cost the 8 MP once. Every tech costs MP, so an unchanged MP means it never went off.
        mine = next((p for p in after["party"] if p["seat"] == me["seat"]), None)
        if mine and not mine["down"] and mine["mp"] >= me["mp"]:
            log.append(f"but {me['name']}'s MP is still {mine['mp']}: {want['name']} has not gone off (yet);"
                       f" check before acting again")
    return True, log
