# SPDX-License-Identifier: GPL-3.0-only
"""Chrono Trigger (SNES, USA): the game adapter used for the first full run (2026-12-15 to 12-17)."""
from __future__ import annotations

import re

from retro_agent.game import Game

from . import battle, ct


def wram_offset(address: str) -> int:
    """'$7E2980', '7E2980', '0x2980' or '2980' -> 0x2980; '$7F0010' -> 0x10010."""
    v = int(address.strip().lower().lstrip("$").removeprefix("0x"), 16)
    if 0x7E0000 <= v <= 0x7FFFFF:
        v -= 0x7E0000
    if not 0 <= v < 0x20000:
        raise ValueError(f"{address} is outside the 128 KB of work RAM")
    return v


class ChronoTrigger(Game):
    slug = "chrono_trigger"
    title = "Chrono Trigger (SNES)"
    rom = "~/Games/Roms/Super Nintendo Entertainment System (SFC)/Chrono Trigger (USA).zip"
    core = "snes9x"
    protected_slots = {1}    # the new-game start
    press_hint = ("60 frames is one second. Walking one tile takes about 16 frames held.\n"
                  "While a dialogue choice box is open, `a` picks the highlighted option and can't be undone, so it\n"
                  "is only pressed with confirm_choice=True (two quick `a` presses once answered Magus's question,\n"
                  "session 91).")
    memory_help = "SNES work RAM. address: hex offset into WRAM ($7E0000 = 0, $7F0000 = 10000)."

    def read_state(self, ra):
        return ct.read_state(ra)

    def state_text(self, ra, st):
        if not st:
            return ""
        if st["in_battle"]:
            try:
                return ct.summary(st, battle_detail=False) + "\n" + battle.describe(battle.read(ra))
            except Exception:
                pass
        return ct.summary(st)

    def memory_offset(self, address):
        return wram_offset(address)

    def press_guard(self, ra, buttons, confirm_choice):
        if "a" in buttons and not confirm_choice and ra.read(ct.CHOICE, 1)[0] == 2:
            row = ra.read(ct.CHOICE_ROW, 1)[0]
            return (f"a choice box is open with the cursor on option {row}. Move with up/down, then press a with"
                    " confirm_choice=True to pick it.")
        return None

    def play_guard(self, ra, script, free_stops):
        steps = [s.strip() for s in script.split(";")]
        opens_menu = any(re.match(r"press\s+\d+\s+(\S*\+)?x(\+|\s)", s) for s in steps)
        presses_a = any(re.match(r"press\s+\d+\s+(\S*\+)?a(\+|\s)", s) for s in steps)
        if presses_a:
            # a script started while a naming screen, shop or choice box is already up sends its `a` presses
            # straight into it: two scripts sent together typed "AAgus" on Magus's naming screen (session 91)
            bm, inb, menu_ = ra.read(ct.BATTLE_MENU, 1)[0], ra.read(ct.IN_BATTLE, 1)[0] & 1, ra.read(ct.MENU, 2)
            loc = int.from_bytes(ra.read(ct.LOCATION, 2), "little") & 0x1FF
            # the world map also reads $95D5 != 0x80 (a flying-Epoch script was refused, session 98)
            special = bm != 0x80 and not inb and menu_ != b"\x01\x06" and not 0x1F0 <= loc <= 0x1F7
            if special or ra.read(ct.CHOICE, 1)[0] == 2:
                what = "a choice box" if not special else "a naming screen, shop or menu"
                return (f"{what} is open, and this script's `a` presses would go straight into it. Use press for"
                        " single, deliberate presses there (confirm_choice=True on a choice box; start accepts a name)."), []
        stops = []
        if free_stops > len(stops) and not opens_menu and ra.read(ct.BATTLE_MENU, 1)[0] == 0x80:
            stops.append((f"stop becomes {ct.BATTLE_MENU:x} != 128",
                          "Stopped early: a naming screen, shop, menu or battle opened, and the rest of the script was"
                          " skipped. On a naming screen press start to accept the name; in a battle use fight."))
        # a choice box opening mid-script would take the next queued `a` as its answer (session 91)
        if free_stops > len(stops) and ra.read(ct.CHOICE, 1)[0] != 2:
            stops.append((f"stop becomes {ct.CHOICE:x} == 2",
                          "Stopped early: a choice box opened and the rest of the script was skipped, so no queued"
                          " press answered it. Move with up/down, then press a with confirm_choice=True."))
        return None, stops

    def register_tools(self, mcp, ctx):
        from . import tools
        tools.register(mcp, ctx)

    def dev_map(self, ra, st):
        from .devmap import dev_map
        return dev_map(ra, st)

    def cheats(self):
        from . import cheats
        return cheats.NAMED


game = ChronoTrigger()
