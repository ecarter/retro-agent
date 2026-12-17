# retro-agent

Claude plays games in RetroArch. It acts through an MCP server that reads the game's memory, presses
buttons and takes screenshots over RetroArch's network command interface. Headless sessions carry
what they learn to the next one in a notes file. Each game plugs in as an adapter that turns its
memory into state, routes and menus. The core works for any RetroArch game.

![The dev page during the first run: party HP and MP bars, the story counter for every agent action
with fights marked below it, and the cost of each of 187 sessions](docs/screenshot.jpg)

## Games

| Game | Adapter | Result |
|---|---|---|
| Chrono Trigger (SNES, USA) | [`games/chrono_trigger/`](games/chrono_trigger/) | Beaten 2026-12-17 by Claude Sonnet 5.5, from a new game to the ending in 184 sessions (about 38 hours, $236 at API rates, all on a subscription). An assisted run: the final dungeon needed five memory edits, and everything before it was earned in play. The short version is in [docs/RECAP.md](docs/RECAP.md), the full account in [docs/REPORT.md](docs/REPORT.md), and the session journal in [docs/PLAYTHROUGH.md](docs/PLAYTHROUGH.md). |

To add a game, see [docs/NEW_GAME.md](docs/NEW_GAME.md). The smallest adapter is a title, a ROM path and
a core name. Each part you add on top (a state reader, input guards, navigation, battle tools, a
guide) makes the player faster and cheaper.

## How it works

- **RetroArch does the emulation.** A nightly build answers UDP commands: press buttons for a set
  number of frames, run scripted steps, read memory, save and load states, take screenshots. The
  game stays paused between calls, so the model can think for as long as it needs.
- **The core gives the player its hands and eyes.** Tools that work for any game: `look`, `press`,
  `wait`, `play` (scripted steps), `game_state`, `read_memory`, `state` (savestates), `ask_local` (a
  local vision model), `command`. With `--guide`, the `guide` tool gives story hints a chapter at a time.
- **The adapter gives it understanding.** The game's state as text in every reply, guards that stop
  queued presses from running into a menu or a choice, and game tools. For Chrono Trigger those are
  routes planned from the game's own map data, a battle tool that works the menus by name, field
  menus, and the world map.
- **The runner plays in sessions.** `bin/agent` runs headless Claude sessions of a set number of actions.
  Each one reads `runtime/notes.md`, plays, and writes the notes for the next.
- **No save is ever lost.** Saving over a savestate slot keeps the old file, and the player can list
  and restore older versions. Protected slots, such as the new-game save, can't be saved over.
- **Cheats are optional, and off by default.** Memory writes are refused unless `RETRO_AGENT_CHEATS=on`
  is set (`bin/agent --cheats` for the player). Every write that goes through is logged with who made it
  and why, and `bin/stats` reports the run as clean or assisted.

## Setup

1. Install a RetroArch nightly from buildbot.libretro.com as `~/Applications/RetroArch Nightly.app`.
   You need a nightly because the input and stepping commands (`PRESS`, `STEPS`, `RUN_UNTIL`,
   `STATE`) are not in 1.22.2. The macOS build has no built-in MCP server, which is why this
   project brings its own.
2. Create `runtime/retroarch.cfg` (gitignored) with at least the following. The core directory can
   point at an existing RetroArch install.
   ```
   network_cmd_enable = "true"
   network_cmd_port = "55355"
   network_cmd_bind_address = "127.0.0.1"
   pause_nonactive = "false"
   libretro_directory = "~/Library/Application Support/RetroArch/cores"
   screenshot_directory = "<repo>/runtime/screenshots"
   savestate_directory = "<repo>/runtime/states"
   ```
   Keep the bind address. Without it the port listens on every interface, and anything on the
   network could drive the emulator and write its memory.
3. Run `uv sync`. `mcp` is pinned below 2, because 2.x renamed FastMCP.
4. Pick the game with `RETRO_AGENT_GAME` (default `chrono_trigger`), then run `bin/play`. It loads the
   adapter's core and ROM path; `RETRO_AGENT_ROM` overrides the path. Bring your own dump: no ROMs are
   included.

## Playing

- **Interactive:** open Claude Code in this folder. `.mcp.json` registers the `retroarch` server;
  ask it to play.
- **Headless:** `bin/agent [--guide] [--cheats] [sessions] [actions] [model]`, for example
  `bin/agent --guide 4 90`. Session logs go to `runtime/sessions/`, every frame the agent saw to
  `runtime/frames/`, and every state read to `runtime/state_log.jsonl`.
- **Totals:** `bin/stats` prints sessions, time, tokens, cost, tool use and errors, memory edits, and
  progress through the guide's chapters.

`runtime/` holds one run. Move it aside before starting another game.

## Pieces

| File | What it does |
|---|---|
| `retro_agent/retroarch.py` | UDP client for the command interface: `PRESS`, `STEPS`, `RUN_FRAMES`, `RUN_UNTIL`, memory reads, savestates and screenshots. Memory writes go through the cheat gate. |
| `retro_agent/server.py` | The MCP server: the core tools, plus whatever the game adapter adds. |
| `retro_agent/game.py` | The adapter contract: what a game can provide, each part optional. |
| `retro_agent/cheats.py` | The cheat gate and its log, `runtime/cheats.jsonl`. |
| `retro_agent/states.py` | Savestate history, in `runtime/state-history/`. |
| `retro_agent/scripts.py` | Splits long `play` scripts into requests RetroArch accepts. |
| `games/<slug>/` | One game adapter: `__init__.py`, the player's brief `PLAYER.md`, and an optional `GUIDE.md`. |
| `bin/play`, `bin/agent`, `bin/stats` | Start RetroArch with the game, run headless sessions, print totals. |
| `devpage/`, `bin/dev` | The local dev page (below). |
| `tests/` | Offline tests for the core: `uv run python -m unittest discover tests`. |
| `docs/` | Adding a game, notes for developers, and the Chrono Trigger run's recap, report and journal. |

### The Chrono Trigger adapter

| File | What it does |
|---|---|
| `ct.py` | Turns the game's RAM into state: mode, location, tile, party names, HP/MP/level, gold, story counter and battle data. |
| `nav.py` | Room navigation. Exits come from the ROM's exit table; walls, stairs, chests and blocking people from the room's collision data in RAM. It finds routes and walks them. |
| `world.py` | World map navigation: places with their destinations, walkable cells, routes in 8-pixel steps, and walking to a place and entering it. |
| `battle.py` | Fights: reads the party, techs with MP costs, enemies and battle items, and takes a turn by name through the game's own menus, checking each cursor move in RAM. |
| `menu.py` | The field menu: healing techs between fights, and field items on a party member. |
| `tools.py` | The game's tools: `inventory`, `room_map`, `walk_to`, `go_to_exit`, `world_map`, `go_to_place`, `battle_status`, `fight`, `heal`, `use_item`. |
| `cheats.py` | Named cheats for `--cheats`: `fill_hp`, `fill_mp`, `add_item`. |
| `devmap.py` | The room and world maps on the dev page. |
| `PLAYER.md`, `GUIDE.md` | The player's brief, and story hints from the start to the ending by chapter (spoilers, with `--guide`). |
| `data/` | Location, item and enemy names (sources and licences in `data/SOURCES.md`). |

The navigation and battle facts (exit table, collision planes, height gate, the person check, the world
map's places and walkable cells, the battle menu bytes) come from
[open-game-access](https://github.com/devinprater/open-game-access)'s Chrono Trigger adapter. `nav.py`,
`world.py` and `battle.py` were written after reading both its documentation and its source, and are
checked against the live game. That is why this adapter is GPL-3.0 (see License).

## Dev page

`bin/dev` serves a read-only dashboard at http://127.0.0.1:3241/: the live frame (or the agent's
latest while it plays), the game's room or world map from the adapter, party HP, the story counter
per agent action with fights marked, cost and tool use per session, each session's timeline, the
agent's notes, and the report. It reads memory and files and never runs frames.

Working on the tools: see [docs/DEVELOPING.md](docs/DEVELOPING.md) for testing rules, how facts were
checked, and open issues.

## License

- **The project is MIT** ([LICENSE](LICENSE)): the core in `retro_agent/`, the scripts, the dev page,
  the tests and the docs.
- **The Chrono Trigger adapter is GPL-3.0-only**
  ([games/chrono_trigger/LICENSE](games/chrono_trigger/LICENSE)). Part of it was written from
  open-game-access's GPL-3.0 source, so the whole folder carries that license; its
  [NOTICE](games/chrono_trigger/NOTICE) explains. Its name tables in `data/` keep their own MIT notices.
- **What that means in practice:** you can use the core, and write adapters for other games, under MIT.
  If you share the Chrono Trigger adapter, or a program that includes it, the GPL applies to it.

Chrono Trigger is a trademark of Square Enix. This project is not affiliated with or endorsed by Square
Enix, and includes no ROM, graphics or audio from the game.

## Command interface notes (nightly, December 2026)

- UDP replies fit in a 4096-character buffer. Memory reads come back as hex, so read at most about
  1 KB per request.
- `SCREENSHOT` doesn't reply. It writes a PNG named by the second, so the client moves each one to
  a numbered file straight away.
- `GET_FRAME` only works over the built-in MCP server, which the macOS build leaves out.
- `PRESS`, `RUN_FRAMES` and `STEPS` run at most nine seconds of frames per request and finish
  paused.
