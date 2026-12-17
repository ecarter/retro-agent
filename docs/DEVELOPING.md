# Developing retro-agent

Notes for whoever changes the tools. The player's own brief is `games/chrono_trigger/PLAYER.md`, and its
memory between sessions is `runtime/notes.md`. Since 2026-12-17 the code is split into a generic core
(`retro_agent/`) and game adapters (`games/<slug>/`); the notes below name the Chrono Trigger modules by
their file names, which now live in `games/chrono_trigger/`. Adding a game: `docs/NEW_GAME.md`.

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

- `uv run python -m unittest discover tests` runs the offline tests (no RetroArch needed): script
  splitting, the cheat gate and its log, savestate history, the adapter, and the tool lists with and
  without `--guide` and `--cheats`.

## Memory edits

Memory writes are cheats and are off by default: `RetroArch.write` raises unless `RETRO_AGENT_CHEATS=on`,
and every write that goes through lands in `runtime/cheats.jsonl` (who, what, why). A developer edit
therefore needs the variable set on purpose, and shows up in `bin/stats` as an assisted run. The five
edits of the first run were made before the gate existed; they were backfilled into the log from
`docs/PLAYTHROUGH.md`.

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

- Open 2026-12-17 (cosmetic): when a fight's named part dies and a new session starts mid-battle, the other parts
  read "(unnamed enemy)", because `battle._last_named` only lives inside one server process (session 184, Lavos
  Core after the centre died). Target numbers stay right. A fix would name parts from the enemy id table.
- Fixed 2026-12-17: `fight` with a tech could report "done" when the tech never went off (session 177, Inner
  Lavos: Magus's Fire 2, MP unchanged, his menu open again). Reproduced live by dropping the target-confirm press:
  the hand stayed up on the same member's turn. Now, 8 frames after the confirm, a hand still up on the same turn
  gets one more A; and after a tech whose caster's MP did not drop, the reply says it has not gone off. Tested live
  in the Lavos Core fight from slot 99 (saved first, restored after each run): a normal Fire 2 (MP 77 to 61, no
  warning, no retry) and one with the confirm dropped (retried, MP 77 to 61, hand closed).
- Fixed 2026-12-17: in battle the `party:` line of every reply showed the field copy of HP and MP, which
  the game only syncs after the battle. Session 152 (round 8) read "Marle HP 502/502 MP 37" on that line
  while the battle lines said 395/502 and MP 27, and in session 154 it showed Marle at 502 HP while she
  was down. In battle the line now lists names and levels and points to the battle lines; the fallback
  battle block shows MP as well as HP. Tested live from slot 5 (slot 99 saved first, restored after):
  walked into Lavos, one Crono attack; field copy still 646/502/678 HP, live 317/0/283, and the reply
  showed only the live numbers.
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
- Fixed 2026-12-16: two `play` errors in session 97. (1) "until 1692 != 1a" was refused: RetroArch
  reads a value as decimal or 0x hex, so a bare value with hex letters is now sent as 0x1a. (2) "press 1 r
  10; until 1692 == 0; checkpoint; until 1692 != 0" was refused ("a step at least: run, press or until"):
  the splitter left `checkpoint` alone in a request; an `until` now takes any checkpoint waiting before it
  into its own request. Tested live: "run 5; until 162 != 1a" and "press 1 up 4; until 162 == 0;
  checkpoint; until 162 != 1f" both ran to DONE.
- Fixed 2026-12-16: `play` refused a world-map script while flying the Epoch (session 98), because
  `$95D5` isn't 0x80 on the world map either. The guard now skips locations 0x1F0-0x1F7. Tested live
  from the player's slot 4 (airborne over 2300 AD, loaded only): "press 1 up 20; press 1 a 4; run 30" ran.
- Session 97 spent about 25 calls failing to land the Epoch south of Keeper's Dome; session 98 landed
  at once with `a` over open ground (the shadow must be on flat land, not trees or mountains).
  Sources disagree on the button (Caves of Narshe: X; another: B). Planned: put the working control
  and the island layout (Keeper's Dome and Death Peak share an island due south of Arris Dome, Death
  Peak to the north) in the guide.
- Fixed 2026-12-16: a split at exactly 540 frames was refused (session 99). Measured live: RetroArch
  counts one extra frame for every press after a request's first ("press 1 up 100" three times leaves
  room for run 238, not 239; one press leaves room for run 440). The splitter now counts that frame.
  Tested live: session 99's 708-frame script ran as two requests, 710 frames in all.
- Fixed 2026-12-16: guide gap at Death Peak's wind (session 99 made no progress; session 98 lost
  turns too). No WRAM byte below 0x2000 flags the gust ($011F only drops when the gust catches you in
  the open). Measured from the player's slot 7 by sweeping departure times: gusts ~250 frames, calm
  ~350. Tree 2 only shelters while Up is held into its trunk; any release there blows the party back.
  Step 159 now says so, with a `play` script that reached Death Peak South Face from slot 7 (run
  through the new splitter: 2 requests, 995 frames).
- Fixed 2026-12-16: a nameless enemy part (the Lavos Spawn's head, session 100, listed as "6  HP
  4000/4000") is now called "(part of Lavos Spawn)", after the first named enemy in the fight. Tested
  live from the player's slot 4 (loaded only) by walking into the second Lavos Spawn.
- Session 101, Death Peak Southeast Face (0x0F6): out of Death Peak Cave's exit 2 the party walked to a
  ledge at (56,3-5) where `room_map` finds no route to any exit, and went back round through the cave.
  Session 102 found that a fall from the slippery ledge above lands on this face, so the ledge is likely
  a one-way landing spot and the "no route" true. Left open, low priority: not checked against the
  game's own collision.
- Fixed 2026-12-16: guide gap at Death Peak's slippery ledge (step 163; sessions 102-103 made almost
  no progress). Not a wind timing: released you always slide, held Up you stay, and stepping west from
  a low spot drops you. A greedy search from the player's slot 8 (checkpoint, try ~30 short climb/run
  moves, keep the one furthest west that stays put under held Up) found a 400-frame `play` script to the
  Northwest Face; it ran twice from slot 8 through `play`. Step 163 has it.
- Fixed 2026-12-16: guide gap after Death Peak (sessions 106-107, about a session and a half): nothing said
  the Epoch waits at the End of Time's dock, so the player went back to 2300 AD on foot through Lab 32 and
  the sewers. Step 166 now says where; tested from the player's slot 4: walk down the southeast stairs, the
  "Board the Epoch?" choice at (38,25), Yes, and the Epoch scene starts (0x1D9).
- Session 107, Sewer Access B1 (0x0EC): from the ladder at (26,22), just south of the bridge on row 17,
  `go_to_exit` and `walk_to` find no route on toward Keeper's Dome, and down, down+right and A do nothing.
  Not looked at (no longer on the way, see step 166). The ladder column may need a rule like the doorway legs.
- Fixed 2026-12-16: `fight` reported a tech the game refused as done (session 108, Ayla's Tail Spin in the
  Black Omen's Laser Guard fight). Reproduced from the player's slot 2 (loaded only): on the same turn Cat
  Attack and Rock Throw were taken and Tail Spin was not (why is not known). `fight` now sees the list still
  open, tries once more, backs out to the command row and says the game did not accept it.
- Fixed 2026-12-16: an all-enemies tech aimed at one enemy failed with "could not put the hand on that
  target" (session 111, Magus's Lightning2 on a Lavos part): the hand does not move for such techs. If it
  never moves, `fight` now checks the element against the enemy asked for and casts. Tested live: Frog's
  Water 2 aimed at Laser Guard 5 replied "hits all enemies" and ended the fight.
- Fixed 2026-12-16: a fallen party member vanished from battle lists, so Revive could not name him
  (session 111: "no party member 'Robo'"). In battle a fallen member's seat byte ($AEFF + seat) reads FF; the
  field party order ($2980) keeps the id. He is now listed as DOWN. Tested live: Robo set to 1 HP in the Laser
  Guard fight, KO'd, listed as DOWN, `fight item Revive target Robo` brought him back at 50 HP.
- Fixed 2026-12-16: once the named body dies, its nameless parts keep "(part of Lavos)" for the rest of the
  fight (session 110 showed "(unnamed enemy)"). Confirmed in play: session 116's round 4 listed "4 (part of Lavos)".
- Not a tool bug: "No such tool available: press/play/state" (sessions 110, 112, 114, 119). The raw calls were
  bare names with empty input (`state {}`), followed at once by the correct `mcp__retroarch__state` call: the
  model sometimes emits a malformed call. The first guess (tools not loaded) was wrong; agent/PLAYER.md's full
  select list stays (session 116 used it) but does not prevent this. One call each; nothing to fix server-side.
- Fixed 2026-12-16: as a battle opens, the enemy tables can read as garbage for a few frames (session 118:
  "0 Nu HP 57343/55551" and five "Nu HP 0/0"). Enemies with max HP 0 or HP above max are skipped; if none is
  readable the list says the battle is still loading. Tested live from the player's slot 6 (loaded only),
  reading every 3 frames while walking into Lavos: all FF (empty list), then all 00 ("not readable yet",
  where the old code listed eight "Nu"), then "0 Lavos HP 10000/10000".
- Fixed 2026-12-16: `fight item` reported "done" while the count stayed the same (session 120, a Revive on
  Marle). After an item it now compares the count and says so if it did not drop. Tested live (Lavos round 7
  from slot 2): a Heal on Crono replied done with no warning and left the bag. The warning path itself has
  not been seen live.
- Fixed 2026-12-16: several `fight` calls in one message (session 120 queued three) can land on the wrong
  member. Every tool now takes one lock, so calls never interleave (tested: two threads calling the server
  at once finished 0.6 s apart, in order), and `fight` takes an optional `who` (tested live: who=Nobody on
  Crono's turn did nothing and left his menu open). PLAYER.md says to send one per message or give `who`.
- Fixed 2026-12-16: an unknown tech or item is refused before the menu is touched (session 120: the cursor
  was left on "Tech" and the player spent a call backing out). Tested live: the command row stayed at 0.
- Fixed 2026-12-16: a battle still loading can read as "2 Nu HP 13877/18003" next to "Beret x198" (session
  122); item counts above 99 now also mean "not readable yet", for enemies and items. Tested live walking
  into round 7 from slot 2: both lines read "not readable yet" until the menu opened.
- Sessions 109-131: inside the Lavos shell. 128-131 stopped early, each asking the developer for a restock, an
  exit or an outside save. Checked: none exists (no exit, RESET does nothing, the title has no Load after a game
  over: no in-game save was ever made; tabs cannot be used from the field menu, the menu only offers to move
  them). Players also wrongly believed a replay from slot 8 must fit one 90-action session. The developer note
  at the top of runtime/notes.md now lays out a budgeted replay spread over sessions.
- Fixed 2026-12-17: `use_item` pressed A once too often (session 133: "Elixir cannot be used here" with the Power
  Tab in slot 0 and the Elixir in slot 1). In the field item list, A picks an item up for moving and A again in
  place uses it; the tool pressed A to enter the list and again before moving, so it picked up slot 0 and the
  moves carried it (it was not a cursor lag: waiting 40 frames changed nothing). Now one A into the list, move,
  A, A. Tested live from slot 7 (loaded only) with a test-only Power Tab in slot 0 and Elixir in slot 1: the
  Elixir went to Marle (MP 15 -> 74) with the bag order unchanged, Heal was refused without reordering, and a
  Power Tab was used on Crono, so tabs ARE usable from the field (session 131's note came from this bug).
- The walker treats some guards as blocking when the game lets Crono pass. The case seen was the
  Guardia throne room's middle stairs.
- `fight` has not been tested with double and triple techs (items were tested in the Mud Imp boss
  fight, 2026-12-16).
- Fixed 2026-12-16: field items (sessions 119 and 124-125 spent 20-30 calls per Elixir by hand). New tool
  `use_item(item, who)` in menu.py: icon $0411 to 1 (Item), A twice (Use/Move, into the list), hand $0054 to
  the item's bag slot (the list is the bag in order, blanks included), A, then the party panel where $0054
  reads 12 + seat, A. An item that cannot be used there (Heal with nobody ailing) is lifted for moving
  instead; the hand then stays below 12, and the tool backs out. Tested live from slot 6 (loaded only), with
  a test-only Elixir written into an empty bag slot: Marle MP 15 -> 74, count 1 -> 0; Heal refused cleanly;
  a missing item refused. The display lags a step behind $0054, which is why reading the screen misled.
- `heal` uses single-target healing techs only; group heals (Heal, Heal Beam) not tried.
- The local model (`ask_local`) is barely used. Nobody has measured how accurate it is.
