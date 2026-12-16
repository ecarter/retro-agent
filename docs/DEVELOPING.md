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

- The game is shared with the player's history. Save to slot 99 (scratch; slots above 9 work and
  the player never uses them) before a test that moves Crono, and restore it afterwards. If you leave Crono somewhere new, add a dated "tooling update"
  status at the top of `runtime/notes.md` saying where he is and why.
- Slot 1 is the new-game start: never overwrite it. Slots 2-9 belong to the player, as its notes
  say (the brief asks for 2-8, but it saved in 9 before that rule).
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
- `$7E95D5` reads 62 on naming screens, in the field menu and for about 20 frames after the menu
  closes, so it can't tell a naming screen from the menu. `play`'s guard stops on it changing, and
  stays off when the script presses `x` itself.
- The battle command cursor is per seat (`$95DC` + seat). Every early test had Crono in seat 0, so
  Frog's Tech command failed until session 13's party showed it.
- Doorways on the line between two tiles: slide to the line, then walk straight. Holding the
  diagonal carried the walker into the next tile and the walk stalled.
- Each memory read is a UDP round trip that waits for RetroArch's paused loop: 15-50 ms, about
  80-125 ms during a walk. A Room in a 64-row room was ~60 reads, two per leg, so a 54-step walk took
  68 s. walk() now keeps the collision planes for the whole call and checks the position in two
  reads: 30 s, of which 19 s is the game's own walking (fast-forward doesn't speed up STEPS frames).
- Climbing walls (Prison Exterior): the wall is 0x1E tiles in lanes of different heights (a lane
  change is blocked, as the height gate says), and ledges are 0x19 tiles with height 0x18: solid
  below, open above at plane 3. Crono stands on a ledge with his feet at Y fraction 0x7F, so the
  probes check ledges in their upper half (`Room.is_ledge`). Before that the walker found no route
  on the wall and the player climbed it by hand in 26 presses; now `go_to_exit` climbs it either
  way in about 19 s.
- A diagonal may leave a 0x16/0x17 stair onto the floor (the Prison Stairwells' foot needs it), but
  open-game-access saw a diagonal off a corner slope (0x0C) onto the floor not move, so only
  those two shapes.
- Some exits lead to another part of the same room (Prison Stairwells). The room id stays the same,
  so `walk` counts a jump of more than 4 tiles from the exit as going through.
- Collision changes while you walk: a prison cell gate read as half walls until Crono stood in
  front of it, then as floor. A route that says "no route" may still be walkable a step later.
- A 2-frame `x` press doesn't open the field menu; 4 frames does. An `x` right after the menu closes
  is ignored about one time in three, so `menu.close` waits half a second.
- Spekkio's laps (room 0x1D1), found by the player in session 36 and not rechecked by hand:
  door (5,14), corners (1,11), (5,3), (13,7), then south to the door. Each corner keeps its own
  lap count and a lap counter sits at work RAM offset 0x10212; at 3 the room switches to its
  success state. Talking to Spekkio mid-way resets them. `walk_to` cuts inside the room and
  misses the west corner; holding the direction into the wall hits every corner.
- Magus's barrier (Inner Sanctum, session 64, found by the player): the four bytes at work RAM
  `$5FEC` (his enemy stat block starts at `$5F80`, slot 3) hold one byte per element; the open one
  reads 0x03, the blocked ones 0x84. Read it right before casting. Not mapped to element names here
  yet; the player matched them by casting. A `fight` check on this would stop stale-barrier heals.

## Open issues (2026-12-15)

- Diagonals across a stair corner: Forest Maze 0x11A, from (25,7) up-right to (27,6) works live, but
  `route` only steps diagonally onto a stair or off 0x16/0x17, and (25,6) is a 0x18 wedge, (26,7) a
  0x02 stair. Players got stuck for two sessions behind it. Widening the rule needs a regression run
  (a corner slope 0x0C diagonal does not move).
  Candidate rule, from the Forest Maze: a diagonal is allowed when the target tile is walkable and at
  least one of the two orthogonal neighbours is a partial tile (shape not 0 or 1). With it the room's
  exit becomes reachable (110 steps, 17 diagonal legs); session 50 walked that route by hand and the
  legs it reported held (e.g. down+right x4 from (43,32)).
  Session 72: the Proto Dome's diagonal stairs (2300 AD) stopped the route again; the player retried
  from where it stopped.
- `fight` with `item` misses some items (session 38: Mid Tonic and Ether not found, Tonic and
  Mid Ether found). `_cycle_to` matches `$95E5 + $95E6` (row + scroll) to the item's index in
  `$1580`; the battle list may have two columns or skip used-up rows. Needs a live check.
  Session 58 (vs Flea): the list read as empty ("items: none") while the bag had Heals, so `$1580`
  may not be filled until the item menu is first opened in a fight, or moves in some battles.
  Session 61 (Hall of Apprehension): "Mid Ether" not found again. Three sessions so far; players fall
  back to the menu by hand each time, which costs several calls per item.
  Session 68 (Nizbel II): Mid Tonic found four times and missed once in the same fight, then Revive and
  Ether missed. The same name both hits and misses, so the match likely depends on where the cursor or
  scroll sits when the menu opens, not on the item.
  Session 69 (Black Tyrano): Mid Ether missed once, then found twice in the same fight.
- The walker treats some guards as blocking when the game lets Crono pass. The case seen was the
  Guardia throne room's middle stairs.
- Battles have not been tested on a boss, or with double and triple techs.
- `heal` uses single-target healing techs only. Group heals (Heal, Heal Beam) skip the target
  picker and have not been tried; items from the field menu aren't supported yet.
- The local model (`ask_local`) is barely used. Nobody has measured how accurate it is.
