# SPDX-License-Identifier: GPL-3.0-only
"""Named cheats for Chrono Trigger, used only when cheats are on (RETRO_AGENT_CHEATS=on).

Each one writes through RetroArch.write, so it is refused when cheats are off and logged when they are
on. They edit the field copy of the party and the bag, so use them outside battle: a fight keeps its own
copies (battle stats at $5E00, its own item list) and writes them back when it ends.
"""
from __future__ import annotations

from . import ct


def _party(ra):
    return [cid for cid in ra.read(ct.PARTY, 3) if cid < len(ct.CHARACTERS)]


def _fill(ra, reason: str, cur: int, mx: int, label: str) -> str:
    out = []
    for cid in _party(ra):
        base = ct.CHAR_BLOCK + cid * ct.CHAR_STRIDE
        top = ra.read(base + mx, 2)
        ra.write(base + cur, top, reason=reason)
        out.append(f"{ct.CHARACTERS[cid]} {label} {int.from_bytes(top, 'little')}")
    return "; ".join(out) + " (logged)"


def fill_hp(ra, arg: str, reason: str) -> str:
    """Every party member's HP to their max. arg: unused."""
    return _fill(ra, reason, 3, 5, "HP")


def fill_mp(ra, arg: str, reason: str) -> str:
    """Every party member's MP to their max. arg: unused."""
    return _fill(ra, reason, 7, 9, "MP")


def add_item(ra, arg: str, reason: str) -> str:
    """Put items in the bag. arg: "<item name> <count>", e.g. "MegaElixir 10" (at most 99)."""
    *words, count = arg.split()
    name = " ".join(words)
    n = max(1, min(int(count), 99))
    ids = {v.lower(): k for k, v in ct._names("items").items()}
    if name.lower() not in ids:
        return f"no item {name!r}"
    item = ids[name.lower()]
    bag = ra.read(ct.INV_IDS, 256)
    slot = bag.find(bytes([item]))
    if slot < 0:
        slot = bag.find(b"\x00")
        if slot < 0:
            return "the bag has no free row"
        ra.write(ct.INV_IDS + slot, bytes([item]), reason=reason)
    have = ra.read(ct.INV_COUNTS + slot, 1)[0]
    ra.write(ct.INV_COUNTS + slot, bytes([min(99, have + n)]), reason=reason)
    return f"{name} x{min(99, have + n)} in the bag (logged)"


NAMED = {"fill_hp": fill_hp, "fill_mp": fill_mp, "add_item": add_item}
