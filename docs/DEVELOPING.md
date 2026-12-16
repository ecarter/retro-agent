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
  `$5FEC` hold one byte per element. Each enemy has them at `$5F80 + slot*0x80 + 0x6C`, in the order
  Lightning, Shadow, Water, Fire (Lightning and Fire matched by the player's casts; ordinary enemies
  read 04 04 04 04, checked live 2026-12-16). Bit 7 means the element heals it: Magus's blocked
  elements read 0x84, the open one 0x03. `fight` now reads the target's byte just before a spell is
  confirmed and backs out if it would heal (tested live 2026-12-16 by writing 0x84 into the Blue
  Beast's Water byte: Frog's Water was refused, the menu went back to the command row).
- The battle item list `$1580` keeps a blank record (id 0) for every empty bag slot, so blanks sit
  between items; one column, a 3-row window, highlighted record `$95E6 + $95E5`
  (BelthasarProject's disasm/notes/battle_item_slice.md). Checked live 2026-12-16 with bag slot 0
  emptied before the Mud Imp fight: record 0 blank, another blank at record 7 before the Mid Tonics.
  The reader used to stop at the first blank, which explains session 58's "items: none".
- STEPS limits (checked live 2026-12-16): at most 540 run/press frames and 32 steps a request; a
  request over 540 is refused before any frame runs ("run 300; run 300" -> STEPS ERROR step 2). An
  `until` step waits through the rest of the request's frames: met, the script goes on ("DONE");
  never met, the request ends with "WAITING 540" and its later steps don't run. `play` now cuts a
  longer script into requests at step boundaries (each part repeats the stop steps, an `until` gets
  a request of its own) and stops at the first part that doesn't end "DONE". Tested live: session
  81's 570-frame script (540 + 30), "run 1200" (3 parts), a stop firing in part 1, an `until` that
  never came true (part 2 of 3, the rest skipped), and a 40-step script (2 parts).
- `bin/route-check [--walk] [slots]` loads each save, compares the walker's routes under the old
  and new diagonal rules, and walks the ones that changed. Run it between batches after any route
  change. 2026-12-16: 2 routes changed (Algetty Inn, The Beast's Nest), both walked through.

## Open issues (2026-12-16)

- Fixed 2026-12-16: diagonals past a corner. `route` now also steps diagonally when one of the two
  tiles beside the diagonal is a partial tile (Forest Maze 0x11A, (25,7) up-right; the Proto Dome stairs
  of session 72 are not rechecked, no save sits there), still never onto or off a 0x18/0x19 wedge or off a 0x0C corner slope. A diagonal
  that does not move is banned for the rest of that walk and the route is planned again.
- Fixed 2026-12-16: `fight` with `item` missed items (sessions 38, 58, 61, 68, 69). Two causes: the
  reader stopped at the first blank record (see above), and the cursor search dropped a direction
  after one tap that didn't register. It now moves straight down or up to the record, retries taps that
  change nothing, and checks the highlighted record's id before confirming. Tested live: Mid Tonic
  below a blank row, then Ether, Mid Tonic, Mid Ether and Heal in a row with the cursor left at
  row 12 first; all landed, counts went down by one each.
- Fixed 2026-12-16: a doorway leg on a tile's right edge ("up/down keeping right") ended with the
  walker on the line, x = (tile + 1) * 256, which reads as the next tile over; the route then
  planned from the wrong tile, and in session 84 (Ocean Palace Side Rooms) it looped between a
  diagonal and the same edge leg. The leg now steps a few pixels back into its own column when it
  ends on the line. Tested live from slot 5 (Ocean Palace Security Esplanade, "12 down keeping
  right" to (15,22)): the old code ended reading (16,22) and needed an extra leg; the fix lands on
  (15,22). `bin/route-check --walk` on slots 2-9 afterwards: 1 route changed, 0 walks failed.
- Fixed 2026-12-16: dialogue choices and naming screens answered by queued presses (session 91: two
  `press a` calls answered Magus's question "Yes"; two `play` scripts typed "AAgus"). `$0162` is the
  choice state (1 drawing, 2 cursor live, 3 picked) and `$0163` the highlighted option from 1, both
  read live during that scene. Now the state line says "CHOICE BOX OPEN, cursor on option N";
  `play` stops when a choice opens mid-script; `press a` needs confirm_choice=True on a live choice;
  and a `play` script that would press `a` into an already open naming screen, shop or choice is not
  run. The guard notes ("Stopped early: ...") had never shown, because the reply's "STOP n" sits on its
  own line; fixed. Tested live from the player's slot 3 (North Cape before the scene), slot 99
  restored: the script stopped at the choice, a bare `a` and an `a` script were refused, down then a
  confirmed "No", the next script stopped at the naming screen and the one after was refused; the
  name stayed "Magus".
- Rewind doesn't work here: with rewind on, "STATE rewind 3" is accepted and nothing moves back,
  presumably because frames stepped while paused never fill the buffer. `state("rewind")` now says so
  and points to checkpoint/rollback.
- Fixed 2026-12-16: a screenshot was read before RetroArch finished writing it ("cannot identify
  image file", session 95, once in 95 sessions): the wait trusted a size that held still for 50 ms.
  It now waits until the PNG ends with its IEND chunk (all 50 recent frames do). Tested: 40
  screenshots in a row, each opened and verified by Pillow, 0.18 s each.
- Fixed 2026-12-16: guide step 155 (Bekkler's clone game) said the buttons were unconfirmed, and
  sessions 94-95 spent most of two sessions working them out by experiment. It now has the mapping
  from four walkthroughs (A surprised, Y laugh, L/R arms, mirrored), the 22-move win and the loss cost.
- Session 97, two `play` errors: (1) "until 1692 != 1a" was refused ("nothing after a condition but ;"):
  RetroArch reads values as decimal or 0x hex, and a bare hex value with letters doesn't parse.
  (2) "press 1 r 10; until 1692 == 0; checkpoint; until 1692 != 0" was refused ("a step at least: run,
  press or until"): the 2026-12-16 splitter gives each `until` its own request, which left `checkpoint`
  alone in one. Planned fix: write bare hex values with letters as 0x...; never send a part without a
  run, press or until step (fold a lone checkpoint into the next part).
- Session 98: `play` refused a world-map script while flying the Epoch ("NOT RUN: a naming screen, shop or
  menu is open"). The 2026-12-16 guard calls a screen special when `$95D5` isn't 0x80 outside battle,
  which also holds on the world map. A false refusal; the player used `press` instead. Planned fix:
  never count the world map (locations 0x1F0-0x1F7) as a special screen.
- Session 97 spent about 25 calls failing to land the Epoch south of Keeper's Dome; session 98 landed
  at once with `a` over open ground (the shadow must be on flat land, not trees or mountains).
  Sources disagree on the button (Caves of Narshe: X; another: B). Planned: put the working control
  and the island layout (Keeper's Dome and Death Peak share an island due south of Arris Dome, Death
  Peak to the north) in the guide.
- Session 99: "run 230; press 1 b+up 250; press 1 b+up+right 12; press 1 b+up 16; run 200" (708 frames)
  failed with "STEPS ERROR step 5 ... within the 540 frames": the splitter filled the first part to
  exactly 540 by its count, and RetroArch counted more (perhaps a frame per press). Not yet measured;
  the session 12:31 test only had two presses. Planned: measure live, then leave headroom in the split.
- The walker treats some guards as blocking when the game lets Crono pass. The case seen was the
  Guardia throne room's middle stairs.
- `fight` has not been tested with double and triple techs (items were tested in the Mud Imp boss
  fight, 2026-12-16).
- `heal` uses single-target healing techs only. Group heals (Heal, Heal Beam) skip the target
  picker and have not been tried; items from the field menu aren't supported yet.
- The local model (`ask_local`) is barely used. Nobody has measured how accurate it is.
