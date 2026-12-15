# Developing retro-agent

Notes for whoever changes the tools. The player's own brief is `agent/PLAYER.md`, and its memory
between sessions is `runtime/notes.md`.

There is deliberately no `CLAUDE.md` in this repo. `bin/agent` runs its headless player sessions in
this folder, so a `CLAUDE.md` here would load into the player's context.

## Running things

- `bin/play` starts the nightly RetroArch with `runtime/retroarch.cfg` and the game. It refuses to
  start if a nightly is already running.
- `bin/agent --guide 2 60` runs two player sessions of about 60 actions each. Each one prints
  `login: subscription`. Any other login line means the session was billed to an API key: stop and
  find out why.
- `bin/dev` serves the dev page at http://127.0.0.1:3241/. It is read-only and safe to leave open
  while the agent plays.

## Rules when testing against the live game

- The game is shared with the player's history. Save to slot 9 (scratch) before a test that moves
  Crono, and restore it afterwards. If you leave Crono somewhere new, add a dated "tooling update"
  status at the top of `runtime/notes.md` saying where he is and why.
- Slot 1 is the new-game start: never overwrite it. Slots 2-8 belong to the player, as its notes
  say.
- Don't take screenshots while a player session runs. Both sides use RetroArch's single screenshot
  folder, so the files can swap. The dev page only captures when no session is running.
- Running frames (`run`, `steps`, `nav.settle`) changes the game. Reading memory doesn't.

## How the facts were checked

Each address or rule in `ct.py`, `nav.py`, `world.py` and `battle.py` was read live and matched to
the screen before the agent relied on it. Each module's docstring says what was checked and where.
Keep it that way: when you add an address, write down how it was confirmed. If a source can't be
confirmed live, label it as unverified in what the agent sees, as `ct.py` once did for the battle
fields.

Findings that cost time:
- Blocking by people is inclusive at a distance of 0xE0.
- The walker's feet sit near the bottom of the tile, so vertical legs stop at fraction 0xF0.
- The chest plane is only filled where the map uses it. A row counts only if it is mostly 0x80.
- In battle, another member's menu can open while an action is still landing, so each action gets a
  minimum time before its result is read.
- `$7E95D5` also leaves 0x80 on naming screens. A battle needs `$7E0117` bit 0 as well.

## Open issues (2026-12-15)

- The walker treats some guards as blocking when the game lets Crono pass. The case seen was the
  Guardia throne room's middle stairs.
- Battles have not been tested on a boss, or with double and triple techs.
- The local model (`ask_local`) is barely used. Nobody has measured how accurate it is.
