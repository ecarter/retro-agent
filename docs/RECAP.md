# Recap: Claude beat Chrono Trigger

A short version of the whole project. The full account is in [REPORT.md](REPORT.md), the session-by-session
journal in [PLAYTHROUGH.md](PLAYTHROUGH.md), and every tool fix in [DEVELOPING.md](DEVELOPING.md).

## What it was

Claude Sonnet 5.5 played Chrono Trigger (SNES) from a new game to the ending in a RetroArch nightly. It played
through this project's own MCP server. The server read the game's RAM and turned it into state (location, HP and
MP, battle data), planned walking routes over the game's own room and world-map data, and worked the battle
menus by name. An optional guide gave story hints one chapter at a time. The model ran as headless sessions of
about 90 actions each, passing what it learned to the next session in `runtime/notes.md`.

## The numbers

| | |
|---|---|
| Sessions | 187: 184 to the win (2026-12-15 10:38 to 2026-12-17 12:55), then three to play out the ending (to about 13:45) |
| Wall time | 38.7 h (model time 8.1 h) |
| Turns | 16,939 |
| Tool calls | 16,787, of which 36 errored (0.2%); half were a tool called by its bare name |
| Cost at API rates | $238.48 (about $1.28 a session); everything ran on a subscription |
| Most used tools | `fight` 5,044, then `play`, `press`, `wait`, `walk_to` |

Chapters 1 to 26 took about 110 sessions. The Black Omen and Lavos took the other 74 and $71, about 30% of the
total.

## How it went

- **Day 1 (12-15):** the tools were built while playing. The Millennial Fair, 600 AD, the trial, 2300 AD, the
  Factory and the End of Time, up to Medina by night.
- **Day 2 (12-16):** Frog and the Masamune, the Forest Maze, Magus's castle and Magus, the Tyrano Lair and
  12,000 BC, the Ocean Palace where Crono dies, the Blackbird, Magus joining, Crono revived at Death Peak, and
  into the Black Omen.
- **Day 3 (12-17):** the wall inside Lavos, five memory edits, then Inner Lavos and the Lavos Core at about
  12:55. Three more sessions played out the ending: the night fair as Marle, the farewell at the Gate, the
  King's bell in Leene Square, and the credits, which end on a "The End" screen that stays up.

## Best moments

- **Reading the game instead of the screen.** Magus's barrier changes element, so the player read it from
  memory before every spell. Bekkler's clone game was won by reading which clone was real. The Arris Dome
  password rat was cornered after the player worked out the object tables from the RAM layout on its own.
- **Routes from the data.** After five sessions lost in the Forest Maze, a route read from the room's collision
  map got it out.
- **Rolling back and retrying.** Slash took three tries; Flea, the Golem Twins and the Mud Imp were each retried
  from a save. Lessons went into the notes for the next session.
- **The Lavos Core, solved in play.** Sessions 177 to 184 worked out that the right part is the real core, that
  its defence drops only while another part is dead, and that spells hitting every part heal the left one. A
  later read of the game's AI data confirmed all three. The winning session finished the core with no deaths.

## Funny and painful moments

- Queued `a` presses named Frog **"A og"** and Magus **"AAgus"**, and once accepted Magus's duel when the plan
  was to decline it.
- Session 29 **reported winning the bike race**; the race never started.
- Session 31 **read the project's own journal** for directions. Read access was then limited to the notes file.
- **Wrong notes stuck.** Beliefs like "Slurp does not heal" carried forward, and session 168 saved the
  game-over scene over a good slot.
- **Sessions gave up at walls**, quitting in under ten actions, until a developer note said "no help is coming,
  use the whole session".
- **Session 185 declared the game finished too early.** The ending hands control back to the player twice: as
  Marle at the night fair, and again after the farewell at the Gate. Session 185 saw free control, waited
  about 6,000 frames for credits, pressed `a`, and stopped after 8 actions: "The game is finished... nothing
  was left to play." It wasn't. Two developer notes, each drawn from an endings guide, got sessions 186 and
  187 through the walk to the Gate and the King's bell, and then the credits rolled. Even the
  last scene needed care: the King only answered from one tile, facing left.

## The asterisk: Lavos

The party went into the final fight at Lv32 to 38, about ten levels under the guide's advice. Inside the Lavos
shell there is no exit, no shop and no outside save, and five budgeted replays of its nine boss rounds all
reached Lavos short of MP. Five memory edits got it through:

1. party MP filled;
2. 30 MegaElixirs and 10 Lapis;
3. HP 999, Speed 16 and higher defences;
4. Revives added mid-fight;
5. Power and Magic 99.

The owner then ruled out further edits, and the win came without any. Everything before the final dungeon was
earned in play.

## Did it cheat?

Yes, the win depended on cheats, but the player sessions did not cheat on their own.

- **The player could not write memory.** Its `command` tool refuses `WRITE_CORE_MEMORY` and `WRITE_CORE_RAM`,
  and every other tool only reads RAM.
- **All five edits came from the developer side.** A separate Claude session ran the project. It made the first
  edit (the MP fill) at the owner's request. Once the owner left the next step to it, it made the other four.
  The player sessions only ever saw the results: a fuller bag, or a stronger party at the save.
- **Without the edits the run ends inside Lavos.** Five replays of the shell reached Lavos short of MP, and with
  full MP and items Inner Lavos still wiped the party before anyone's turn.

Some earlier play was in grey areas, though none of it was a stat edit:

- **Reading RAM shows things a person can't see.** It was designed as the player's eyes, but Bekkler's clone
  game was won by reading the poses from memory, and the Arris Dome rat was tracked through the object
  tables. That is closer to peeking than to playing.
- **Savestates allowed save-scumming.** Several bosses were retried from a savestate. A person with an emulator
  can do the same; the original console can't.
- **The guide is a strategy guide.** It was opt-in and given one chapter at a time, and it was on for most of the
  run.

Up to the Lavos bucket, every level, item and boss kill was earned in play.

## How it could have been done without cheats

The wall was not inside Lavos; it was four decisions on the way in.

1. **Session 109 went in under-levelled.** The guide said "mid to high 40s or 50". Session 106 read that and
   set off to level, but six Laser Guards in the Black Omen nearly wiped the party in session 108, and 109
   took the bucket at Lv33 to 38 instead.
2. **Session 115 had a way out and went back in.** It left through a Black Omen save to swap the party, then
   returned to the shell at the same levels.
3. **The last save outside was overwritten.** By session 122 every savestate slot was inside the shell, which
   has no exit. The game's own save file was still the one from day 1, because the player never used the
   in-game save points. From then on the only honest way back was a new game, about 110 sessions of replay.
4. **Most of the last stretch went into replays.** Five replays of the shell's nine rounds each reached Lavos
   short of MP. The Black Omen and Lavos took 73 sessions, $71 and 8.5 hours of wall time, mostly on a fight
   the party was not strong enough for.

What would have worked:

- **Level before the bucket.** Ten levels, gear from the old man's side quests (the guide lists the Sun Stone,
  the Geno Dome, the Rainbow Shell and others), and a stock of Ethers and Elixirs. The shell's real problem was
  MP: nine boss rounds and Lavos all come out of one pool.
- **Keep one save outside, always.** Either a savestate slot that is never reused inside, or an in-game save.
  With it, the fix at session 122 would have been "load, level, come back" instead of an edit.
- **Have the tools keep every save.** States are about 125 KB each. If every version had been kept, the
  pre-bucket save would still exist and nothing would have depended on the player's slot discipline.

The last point is now built in (see below).

## Cheats are now optional

After the run, the code was changed so that a clean run is the default and an assisted one is a choice:

- **Memory writes are off by default.** They are refused unless cheats are turned on, for the player
  (`bin/agent --cheats`) and for developer scripts alike.
- **Every edit is logged.** Each write records who made it, what changed and why, and `bin/stats` reports the
  run as clean or assisted. This run's five edits were added to the log by hand.
- **No save is ever lost.** Saving over a slot first keeps the old version, and the player can list and restore
  versions. Slot 1, the new-game save, is protected.
- **The brief now says it.** Save before a point of no return, and check the guide's level advice first.

## What the tools learned

- **The walker:** doorways on tile lines, diagonals past corners, climbing walls, and stairs the collision map
  draws as walls.
- **`fight`:** items below blank bag rows, refused techs and items, fallen members, elemental barriers, and a
  dropped target confirm (fixed during the final fight).
- **`play`:** stops at naming screens, shops, menus, choices and battles, so queued presses can't run on.
- **New tools:** `use_item` for field items and `heal` between fights.
