# retro-agent

Claude plays Chrono Trigger (SNES) in RetroArch, with a local vision model on the side.

**Finished.** Claude Sonnet 5.5 played from a new game to the ending in 184 headless sessions
(2026-12-15 to 2026-12-17): 16,745 turns, 38 hours of wall time, 0.2% of tool calls errored. The
final dungeon needed five memory edits (MP, healing items and Revives, then stats) after honest play stalled
inside Lavos about ten levels under the guide's advice; everything before that was earned in play.
The full account is in [docs/REPORT.md](docs/REPORT.md), the session-by-session journal in
[docs/PLAYTHROUGH.md](docs/PLAYTHROUGH.md).

![Crono in Leene Square, below the stairway to the Telepod Exhibit](docs/screenshot.jpg)

The game runs in a nightly RetroArch build. Claude acts through an MCP server that talks to
RetroArch's network command interface. That interface lets it press buttons for a set number of
frames, read the game's RAM and take screenshots. The game stays paused between calls, so the
model can think for as long as it needs.

## Pieces

The generic core lives in `retro_agent/`; each game is an adapter in `games/<slug>/`. Chrono Trigger is
the only adapter so far. To add a game, see [docs/NEW_GAME.md](docs/NEW_GAME.md).

| File | What it does |
|---|---|
| `bin/play` | Starts the nightly RetroArch with this project's config and the game (the adapter's ROM and core), in the background. |
| `retro_agent/retroarch.py` | UDP client for the command interface: `PRESS`, `STEPS`, `RUN_FRAMES`, `RUN_UNTIL`, memory reads, savestates and screenshots. Memory writes go through the cheat gate. |
| `retro_agent/server.py` | The MCP server. Core tools for any game: `look`, `press`, `wait`, `play`, `game_state`, `read_memory`, `state`, `ask_local`, `command`; `guide` with `--guide`; `write_memory` and `cheat` with `--cheats`. The game adapter adds its own. |
| `retro_agent/game.py` | The adapter contract: what a game can provide (state reader, input guards, tools, cheats, dev-page maps), each part optional. |
| `retro_agent/cheats.py` | Cheats are off unless `RETRO_AGENT_CHEATS=on`. Every memory write that goes through is logged in `runtime/cheats.jsonl`. |
| `retro_agent/states.py` | Savestate history: saving over a slot keeps the old file, so no save is ever lost. |
| `games/chrono_trigger/` | The Chrono Trigger adapter, listed below. |
| `.../ct.py` | Turns Chrono Trigger's RAM into game state: mode, location, tile, party names, HP/MP/level, gold, story counter and battle data. |
| `.../nav.py` | Room navigation. Exits come from the ROM's exit table; walls, stairs, chests and blocking people from the room's collision data in RAM. It finds routes and walks them. |
| `.../battle.py` | Fights: reads the party (HP, MP, techs with MP cost), the enemies and the battle items, and takes a turn by name (attack, a tech, an item, with a target) through the game's own menus, checking each cursor move in RAM. |
| `.../menu.py` | The field menu: heals the party with a healing tech (Frog's Slurp to start with) between fights, and uses field items (tabs, Elixirs) on a party member, checking each cursor move in RAM. |
| `.../world.py` | World map navigation: the places on the map with their destinations, walkable cells, routes in 8-pixel steps, and walking to a place and entering it. |
| `.../tools.py` | The game's MCP tools: `inventory`, `room_map`, `walk_to`, `go_to_exit`, `world_map`, `go_to_place`, `battle_status`, `fight`, `heal`, `use_item`. |
| `.../cheats.py`, `.../devmap.py` | Named cheats (`fill_hp`, `fill_mp`, `add_item`) and the dev page's room and world maps. |
| `.../PLAYER.md` | The player's brief. |
| `.../GUIDE.md` | Story hints from the start to the ending, by chapter. Spoilers; the player only gets them with `--guide`, a chapter at a time. |
| `.../data/` | Location, item and enemy names (sources and licences in `data/SOURCES.md`). |
| `devpage/`, `bin/dev` | The local dev page (below). |
| `bin/stats` | Totals as Markdown: sessions, time, tokens, tool use and errors, memory edits (clean or assisted), story milestones. The dev page shows `docs/REPORT.md` and `docs/PLAYTHROUGH.md` under "Report preview". |
| `bin/agent` | Runs Claude in headless sessions. Each session reads `runtime/notes.md`, plays, writes the notes and stops. |
| `tests/` | Offline tests for the core: `uv run python -m unittest discover tests`. |
| `docs/RECAP.md` | The short version of the whole Chrono Trigger run. |
| `docs/REPORT.md` | The final report: totals, highlights, gotchas, what the tools needed, and the memory edits. |
| `docs/PLAYTHROUGH.md` | Highlights and gotchas from the playthrough, kept as it went. |

The navigation facts (exit table, collision planes, height gate, the person check, the world map's
places and walkable cells) are documented by
[open-game-access](https://github.com/devinprater/open-game-access)'s Chrono Trigger adapter.
`games/chrono_trigger/nav.py` and `world.py` reimplement them from that documentation and check them against the live game.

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
4. Run `bin/play`, which loads `snes9x` and your own Chrono Trigger dump. No ROM is included.

## Playing

- **Interactive:** open Claude Code in this folder. `.mcp.json` registers the `retroarch` server;
  ask it to play.
- **Headless:** `bin/agent [--guide] [--cheats] [sessions] [actions] [model]`, for example `bin/agent 3 60`.
  `--guide` adds the story-hint tool. `--cheats` lets the player edit memory; it is off by default, and
  every edit is logged and reported (see [docs/NEW_GAME.md](docs/NEW_GAME.md)). `RETRO_AGENT_GAME` picks
  the game (default `chrono_trigger`). Session
  logs go to `runtime/sessions/`, and every frame the agent saw goes to `runtime/frames/`.

Working on the tools: see `docs/DEVELOPING.md` (testing rules, how facts were checked, open issues).

## Dev page

`bin/dev` serves a read-only dashboard at http://127.0.0.1:3241/: the live frame (or the agent's
latest while it plays), the room map with each exit's route, party HP, the story counter per agent
action with fights marked, cost and tool use per session, each session's timeline, and the
agent's notes. It reads RAM and files and never runs frames.

## Command interface notes (nightly, December 2026)

- UDP replies fit in a 4096-character buffer. Memory reads come back as hex, so read at most about
  1 KB per request.
- `SCREENSHOT` doesn't reply. It writes a PNG named by the second, so the client moves each one to
  a numbered file straight away.
- `GET_FRAME` only works over the built-in MCP server, which the macOS build leaves out.
- `PRESS`, `RUN_FRAMES` and `STEPS` run at most nine seconds of frames per request and finish
  paused.
