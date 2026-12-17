# SPDX-License-Identifier: GPL-3.0-only
"""Chrono Trigger field menu: heal the party with techs, out of battle.

Checked live on 2026-12-15 in Manoria Main Hall (600 AD) with Frog's Slurp: Crono 53 -> 96 HP for
1 MP, the menu driven only by these bytes:
  $0A00 reads 01 06 while the field menu is open (from ct.MENU); x opens it, a 2-frame press
        did not register, 4 frames did
  $0411 the icon row's cursor: 0 status, 1 item, 2 tech, 3 config
  $0419 the Tech screen's character hand: the party seat (0-2)
  $0054 the hand's position on whichever screen is up: 0-3 on the icon row, 11 + seat on the Tech
        screen's characters, the tech's place in the list, 8 + seat when picking a target
  $0DBE the target hand: the party seat
After a cast the target picker stays open, so several casts need no more menu moves; b backs out
one screen at a time.
Only single-target healing techs are used: the target picker was checked with Slurp; group heals
(Heal, Heal Beam) skip it and have not been tried.
"""
from __future__ import annotations

from . import battle
from . import ct
from retro_agent.retroarch import RetroArch

ICON, CHAR_HAND, HAND, TARGET_HAND = 0x0411, 0x0419, 0x0054, 0x0DBE
TECH_ICON = 2
ITEM_ICON = 1
# single-target techs that restore HP: Aura, Cure, Cure 2 (Marle), Cure Beam (Robo), Slurp, Cure 2 (Frog), Kiss (Ayla)
HEAL_TECHS = (33, 9, 26, 41, 12, 39, 15)


def _b(ra: RetroArch, a: int) -> int:
    return ra.read(a, 1)[0]


def _tap(ra: RetroArch, button: str, after: int = 16) -> None:
    ra.steps(f"press 1 {button} 4; run {after}")


def _move(ra: RetroArch, addr: int, want: int, moves: tuple[str, str], limit: int = 8) -> bool:
    for d in moves:
        seen = {_b(ra, addr)}
        for _ in range(limit):
            if _b(ra, addr) == want:
                return True
            _tap(ra, d)
            v = _b(ra, addr)
            if v in seen and v != want:
                break
            seen.add(v)
    return _b(ra, addr) == want


def _party(ra: RetroArch) -> list[dict]:
    ids = ra.read(ct.PARTY, 3)
    learned = ra.read(battle.TECHS_LEARNED, 7)
    out = []
    for p in ct.read_state(ra)["party"]:
        cid = ids[p["seat"]]
        techs = [cid * 8 + k + 1 for k in range(8) if learned[cid] & (0x80 >> k)]
        out.append({**p, "short": ct.CHARACTERS[cid], "techs": techs})
    return out


def close(ra: RetroArch) -> None:
    for _ in range(6):
        if ra.read(ct.MENU, 2) != b"\x01\x06":
            break
        _tap(ra, "b", 20)
    # $95D5 stays at 62 for about 20 frames after the menu closes, and an x press right after the
    # close was ignored one time in three: let both settle
    ra.steps(f"run 60; stop {ct.BATTLE_MENU:x} == 128")
    ra.run(30)


def heal(ra: RetroArch, who: str | None = None, threshold: float = 0.9) -> tuple[bool, list[str]]:
    """Cast a single-target healing tech from the field menu on whoever is below `threshold` of
    their max HP (or only on `who`), most hurt first, until all are above it or the MP runs out."""
    st = ct.read_state(ra)
    if not st["control"] or st["textbox"] or st["in_battle"] or st["special_screen"]:
        return False, ["heal works in the field with nothing else open; in a fight use fight('tech', ...)"]
    if st["menu_open"]:
        close(ra)
    party = _party(ra)
    casters = [(p, t) for t in HEAL_TECHS for p in party if t in p["techs"]]
    if not casters:
        return False, ["nobody in the party knows a single-target healing tech yet"]

    def hurt(members):
        return [p for p in members if p["hp"] < p["max_hp"] * threshold
                and (not who or p["short"].lower() == who.lower().strip())]

    if who and not any(p["short"].lower() == who.lower().strip() for p in party):
        return False, [f"no party member {who!r}"]
    if not hurt(party):
        return True, ["nobody needs healing (everyone is above {:.0%} of their HP)".format(threshold)]
    usable = [(p, t) for p, t in casters if p["mp"] >= battle.tech_mp(t)]
    if not usable:
        return False, ["no MP left for a healing tech: " + ", ".join(
            f"{p['short']} {battle.tech_name(t)} needs {battle.tech_mp(t)}, has {p['mp']}" for p, t in casters)]
    caster, tech = usable[0]
    cost, name = battle.tech_mp(tech), battle.tech_name(tech)
    log = [f"{caster['short']} casts {name} ({cost} MP)"]

    _tap(ra, "x", 40)
    if ra.read(ct.MENU, 2) != b"\x01\x06":
        _tap(ra, "x", 40)
    if ra.read(ct.MENU, 2) != b"\x01\x06":
        return False, log + ["the field menu did not open"]
    try:
        if not _move(ra, ICON, TECH_ICON, ("right", "left")):
            return False, log + ["could not put the menu cursor on Tech"]
        _tap(ra, "a", 40)
        if not 11 <= _b(ra, HAND) <= 13:
            return False, log + ["the Tech screen did not open"]
        if not _move(ra, CHAR_HAND, caster["seat"], ("down", "up")):
            return False, log + [f"could not put the hand on {caster['short']}"]
        _tap(ra, "a", 20)
        place = caster["techs"].index(tech)
        if not _move(ra, HAND, place, ("down", "up", "right", "left")):
            return False, log + [f"could not find {name} in {caster['short']}'s list"]
        _tap(ra, "a", 20)
        if not 8 <= _b(ra, HAND) <= 10:
            return False, log + [f"{name} did not ask for a target (not usable here?)"]
        for _ in range(12):
            party = _party(ra)
            me = next(p for p in party if p["seat"] == caster["seat"])
            need = hurt(party)
            if not need:
                break
            if me["mp"] < cost:
                log.append(f"{caster['short']} is out of MP ({me['mp']})")
                break
            t = min(need, key=lambda p: p["hp"] / p["max_hp"])
            if not _move(ra, TARGET_HAND, t["seat"], ("down", "up")):
                log.append(f"could not put the target hand on {t['short']}")
                break
            _tap(ra, "a", 60)
            after = _party(ra)
            t2 = next(p for p in after if p["seat"] == t["seat"])
            me2 = next(p for p in after if p["seat"] == caster["seat"])
            if me2["mp"] >= me["mp"]:
                log.append(f"the cast on {t['short']} did not happen (MP unchanged)")
                break
            log.append(f"{t['short']} {t['hp']} -> {t2['hp']}/{t2['max_hp']} HP")
    finally:
        close(ra)
    party = _party(ra)
    log.append("party now: " + ", ".join(f"{p['short']} {p['hp']}/{p['max_hp']}" for p in party)
               + f"; {caster['short']} MP {next(p['mp'] for p in party if p['seat'] == caster['seat'])}")
    return not hurt(party), log


def use_item(ra: RetroArch, item: str, who: str) -> tuple[bool, list[str]]:
    """Use an item from the bag on a party member, from the field menu: Item, Use/Move, the item's bag slot,
    then the member. Checked by the item's count, which must drop by one."""
    st = ct.read_state(ra)
    if not st["control"] or st["textbox"] or st["in_battle"] or st["special_screen"]:
        return False, ["use_item works in the field with nothing else open; in a fight use fight('item', ...)"]
    if st["menu_open"]:
        close(ra)
    names = ct._names("items")
    ids, counts = ra.read(ct.INV_IDS, 256), ra.read(ct.INV_COUNTS, 256)
    slot = next((k for k, (i, n) in enumerate(zip(ids, counts))
                 if i and n and names.get(i, "").lower() == item.strip().lower()), None)
    if slot is None:
        bag = ct.inventory(ra)
        return False, [f"no {item!r} in the bag; first in the bag: " + ", ".join(f"{n} x{c}" for n, c in bag[:12])
                       + (f" (+{len(bag) - 12} more, see inventory)" if len(bag) > 12 else "")]
    party = _party(ra)
    target = next((p for p in party if p["short"].lower() == who.strip().lower()), None)
    if not target:
        return False, [f"no party member {who!r}; party: " + ", ".join(p["short"] for p in party)]
    before = counts[slot]
    name = names.get(ids[slot])
    log = [f"{name} (x{before}, bag slot {slot}) on {target['short']}"]

    _tap(ra, "x", 40)
    if ra.read(ct.MENU, 2) != b"\x01\x06":
        _tap(ra, "x", 40)
    if ra.read(ct.MENU, 2) != b"\x01\x06":
        return False, log + ["the field menu did not open"]
    try:
        if not _move(ra, ICON, ITEM_ICON, ("right", "left")):
            return False, log + ["could not put the menu cursor on Item"]
        _tap(ra, "a", 40)          # into the list (Use/Move), the hand on bag slot 0
        if not _move(ra, HAND, slot, ("down", "up"), limit=slot + 6):
            return False, log + [f"could not put the hand on {name} (bag slot {slot}; it stopped at {_b(ra, HAND)})"]
        # A on an item picks it up (for moving); A again in the same place uses it and opens the party panel,
        # where the hand reads 12 + seat. Pressing A to enter the list AND again before moving used to pick up
        # bag slot 0 and carry it along (session 133: the Power Tab was dropped onto the Elixir's slot)
        _tap(ra, "a", 40)
        _tap(ra, "a", 40)
        if not 12 <= _b(ra, HAND) <= 14:
            _tap(ra, "b", 30)
            return False, log + [f"{name} cannot be used here (no party panel opened)"]
        if not _move(ra, HAND, 12 + target["seat"], ("down", "up"), limit=4):
            return False, log + [f"could not put the hand on {target['short']} (it stopped at {_b(ra, HAND)})"]
        ra.run(40)   # the same settling as above, so the item goes to the member asked for
        hp, mp = target["hp"], target["mp"]
        _tap(ra, "a", 60)
        t2 = next(p for p in _party(ra) if p["seat"] == target["seat"])
        for _ in range(4):   # the bag count is written a little after the effect
            after = ra.read(ct.INV_COUNTS, 256)[slot] if ra.read(ct.INV_IDS, 256)[slot] == ids[slot] else 0
            if after < before:
                break
            ra.run(30)
        if after >= before and (t2["hp"], t2["mp"]) == (hp, mp):
            return False, log + [f"{name} was not used (still x{after}, {target['short']} unchanged)"]
        log.append(f"used: {name} x{before} -> x{after}; {target['short']} HP {hp} -> {t2['hp']}/{t2['max_hp']}, "
                   f"MP {mp} -> {t2['mp']}")
    finally:
        close(ra)
    return True, log
