"""The game adapter contract: what the generic core needs from a game.

A game lives in games/<slug>/ with an __init__.py that defines `game`, an instance of a Game subclass.
Everything has a default, so a new game can start with only a title, a ROM and a core, and play
through look/press/play/state alone; each hook it fills in gives the player more (see docs/NEW_GAME.md).

RETRO_AGENT_GAME picks the game (default chrono_trigger); RETRO_AGENT_ROM overrides its ROM path.
"""
from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from retro_agent.retroarch import RetroArch

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GAME = "chrono_trigger"


class Context:
    """What the server hands a game's tools: the RetroArch client, and a reply helper that appends
    the game state (and a frame when look=True) the way every core tool does."""

    def __init__(self, ra: "RetroArch", reply: Callable[[str, bool], object]):
        self.ra = ra
        self.reply = reply


class Game:
    slug = ""
    title = ""            # shown to the player and in the runner's output
    rom = ""              # default ROM path (RETRO_AGENT_ROM overrides it)
    core = ""             # libretro core name, e.g. "snes9x"
    protected_slots: set[int] = set()   # savestate slots the player may never save over
    press_hint = "60 frames is one second."

    @property
    def dir(self) -> Path:
        return ROOT / "games" / self.slug

    @property
    def brief(self) -> Path:
        return self.dir / "PLAYER.md"

    @property
    def guide(self) -> Path | None:
        p = self.dir / "GUIDE.md"
        return p if p.exists() else None

    @property
    def rom_path(self) -> Path:
        return Path(os.path.expanduser(os.environ.get("RETRO_AGENT_ROM", self.rom)))

    # ---- state ------------------------------------------------------------------------------
    def read_state(self, ra: "RetroArch") -> dict:
        """Game state from memory, as a JSON-able dict. Logged to runtime/state_log.jsonl on every
        reply; a "location_id" key lets bin/stats place the run in the guide's chapters."""
        return {}

    def state_text(self, ra: "RetroArch", state: dict) -> str:
        """The few lines of state appended to every reply."""
        return ""

    # ---- memory -----------------------------------------------------------------------------
    memory_help = "address: hex offset into the core's memory map."

    def memory_offset(self, address: str) -> int:
        return int(address.strip().lower().lstrip("$").removeprefix("0x"), 16)

    # ---- input guards -----------------------------------------------------------------------
    def press_guard(self, ra: "RetroArch", buttons: list[str], confirm_choice: bool) -> str | None:
        """Return a reason to refuse a press (e.g. `a` on a live choice box), or None to allow it."""
        return None

    def play_guard(self, ra: "RetroArch", script: str, free_stops: int) -> tuple[str | None, list[tuple[str, str]]]:
        """Before a play script: (a reason to refuse it or None, extra stop conditions). Each extra
        stop is (condition, message): the condition is a RetroArch "stop" step, the message is added
        to the reply when it is the one that ended the script. At most free_stops of them."""
        return None, []

    # ---- extras -----------------------------------------------------------------------------
    def register_tools(self, mcp, ctx: Context) -> None:
        """Add game-specific tools (navigation, battle, menus) to the MCP server."""

    def cheats(self) -> dict[str, Callable]:
        """Named cheats the player may use when cheats are on: name -> fn(ra, arg: str, reason: str) -> str.
        Each fn writes through ra.write(..., reason=reason), so the edit is checked and logged."""
        return {}

    def dev_map(self, ra: "RetroArch", state: dict) -> dict:
        """For the dev page: {"room": {...}} or {"world": {...}} in the shapes devpage/index.html draws,
        or {} when the game has no maps."""
        return {}


def load(slug: str | None = None) -> Game:
    slug = slug or os.environ.get("RETRO_AGENT_GAME") or DEFAULT_GAME
    module = importlib.import_module(f"games.{slug}")
    game = module.game
    game.slug = game.slug or slug
    return game
