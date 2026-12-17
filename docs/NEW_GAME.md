# Adding a game

The project is split in two. `retro_agent/` is the generic core: the RetroArch client, the MCP
server's core tools, the savestate history, the cheat policy and the script splitter. `games/<slug>/`
holds one game adapter. Chrono Trigger (`games/chrono_trigger/`) is the complete example.

## The smallest adapter

```
games/my_game/
  __init__.py    # defines `game`
  PLAYER.md      # the player's brief (appended to the system prompt)
```

```python
from retro_agent.game import Game


class MyGame(Game):
    slug = "my_game"
    title = "My Game (SNES)"
    rom = "~/Games/Roms/My Game.zip"
    core = "snes9x"
    protected_slots = {1}    # keep the new-game save


game = MyGame()
```

Then run `RETRO_AGENT_GAME=my_game bin/play` and `RETRO_AGENT_GAME=my_game bin/agent 1 30`. With only
this, the player has `look`, `press`, `wait`, `play`, `state` (with version history), `read_memory`,
`ask_local` and `command`. It plays from screenshots, which is slow and costly. Each hook below makes
it faster and more reliable.

## Hooks, in the order they pay off

| Hook | What it gives the player | Chrono Trigger's version |
|---|---|---|
| `read_state(ra)` and `state_text(ra, state)` | Every reply carries the game state as text (location, HP, mode), so the player stops guessing from pixels. Also logged to `runtime/state_log.jsonl`. Put a `location_id` in the dict and `bin/stats` can place the run in the guide's chapters. | `ct.py` |
| `press_guard` and `play_guard` | Stops queued presses from running into a screen they weren't meant for: naming screens, shops, choice boxes. | `__init__.py` |
| `memory_offset` and `memory_help` | Lets `read_memory` take the addresses people use for this system (`$7E2980` on the SNES). | `wram_offset` |
| `register_tools(mcp, ctx)` | Game tools: navigation, battles, menus. `ctx.ra` is the client; `ctx.reply(text, look)` adds the state and a frame the way the core tools do. | `tools.py`, using `nav.py`, `world.py`, `battle.py`, `menu.py` |
| `GUIDE.md` | The `guide` tool (`bin/agent --guide`). Use `## Chapter N: title` headings, and name rooms by id (`0x1C1`) so `bin/stats` can tell when the run reaches each chapter. | `GUIDE.md` |
| `cheats()` | Named cheats for `bin/agent --cheats`, e.g. `fill_mp`. Write through `ra.write(..., reason=reason)`. | `cheats.py` |
| `dev_map(ra, state)` | The room or world map on the dev page, in the shapes `devpage/index.html` draws. | `devmap.py` |

## Cheats are off unless asked for

`RetroArch.write` refuses every memory write unless `RETRO_AGENT_CHEATS=on` is set, and logs each one
that goes through in `runtime/cheats.jsonl`, with who made it and why. `bin/stats` shows the result as
"a clean run" or "an assisted run".

- For the player: `bin/agent --cheats` adds `write_memory` and the adapter's named cheats.
- For a developer script: `RETRO_AGENT_CHEATS=on uv run python my_edit.py`. The log marks it as the
  developer's.
- The player's `command` tool refuses `WRITE_CORE_MEMORY` and `WRITE_CORE_RAM` either way.

The log covers writes made through this project's code. A raw UDP `WRITE_CORE_MEMORY` sent from
outside it would not show up, so treat "clean" as "no edit through the tools".

## Avoiding the need to cheat

The Chrono Trigger run needed its edits because it lost every save from before the final dungeon,
which has no exit. Two things in the core now keep that from happening:

- **Every savestate version is kept.** Saving over a slot first copies the old file to
  `runtime/state-history/slot<N>/`. The player can list versions with `state("versions", N)` and put
  one back with `state("restore", N, version=...)`.
- **Protected slots.** `protected_slots` can never be saved over.

The brief should also tell the player to save before any point of no return. The guide should say
what level and items the end needs, so the player can check it is ready before going in.

## Licensing an adapter

The core is MIT, so an adapter can carry any license compatible with it. Say which one in the adapter's
folder (a `LICENSE` file, and SPDX lines in its files). If you write an adapter from someone else's code,
check their license: Chrono Trigger's adapter is GPL-3.0-only because part of it was written from
open-game-access's GPL-3.0 source (see `games/chrono_trigger/NOTICE`).

## Runtime

`runtime/` (gitignored) holds one run: `notes.md`, the session logs, the state log, frames, the cheat
log and the state history. Move it aside before starting a different game, so `bin/stats` and the
notes describe one run.
