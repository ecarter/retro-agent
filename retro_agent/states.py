"""Savestate history: no save is ever lost.

Before a slot is saved over, its file is copied to runtime/state-history/slot<N>/<time>.state. The
Chrono Trigger run lost its last save outside the final dungeon this way: the slots were reused
inside it, and from then on the only honest way back was a new game. States are ~125 KB, so
keeping every version costs little.
"""
from __future__ import annotations

import os
import re
import shutil
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "runtime" / "state-history"
CFG = ROOT / "runtime" / "retroarch.cfg"


def states_dir() -> Path:
    m = re.search(r'^savestate_directory\s*=\s*"([^"]*)"', CFG.read_text(), re.M) if CFG.exists() else None
    return Path(os.path.expanduser(m.group(1))) if m and m.group(1) else ROOT / "runtime" / "states"


def slot_file(content: str, slot: int) -> Path | None:
    """The state file RetroArch keeps for this slot, if any. content: the ROM's file name without its
    extension, which is how RetroArch names states (in a per-core subfolder or not)."""
    name = f"{content}.state" + (str(slot) if slot else "")
    found = [p for p in states_dir().rglob(name) if p.is_file()]
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def keep(content: str, slot: int) -> Path | None:
    """Copy the slot's current file into the history, named by its own modification time."""
    src = slot_file(content, slot)
    if not src:
        return None
    dest = HISTORY / f"slot{slot}" / (time.strftime("%Y%m%d-%H%M%S", time.localtime(src.stat().st_mtime)) + ".state")
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    return dest


def versions(slot: int) -> list[Path]:
    """Older versions of a slot, newest first."""
    d = HISTORY / f"slot{slot}"
    return sorted(d.glob("*.state"), reverse=True) if d.exists() else []


def restore(content: str, slot: int, version: str) -> str:
    """Put an older version back into the slot (the current one is kept first), ready to load."""
    pick = next((p for p in versions(slot) if p.stem == version), None)
    if not pick:
        return f"slot {slot} has no version {version!r}; state('versions', {slot}) lists them"
    cur = slot_file(content, slot)
    if not cur:
        return f"slot {slot} has no file to restore into; save to it once first"
    keep(content, slot)
    shutil.copy2(pick, cur)
    os.utime(cur)   # now the newest file for this slot
    return f"slot {slot} now holds the version from {version}; load it with state('load', {slot})"
