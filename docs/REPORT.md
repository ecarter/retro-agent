# Report: Claude plays Chrono Trigger

Claude Sonnet 5.5 played Chrono Trigger (SNES) from a new game to the ending in RetroArch. It saw and acted
through this project's own MCP server: memory reads for game state, room maps and routes built from the game's
own data, a battle tool, and an optional story guide. It ran as 184 headless sessions of about 90 actions each,
from 2026-12-15 10:38 to 2026-12-17 12:55, when session 184 destroyed the Lavos Core. Three more sessions
(185-187) played out the ending to the credits and the "The End" screen, at about 13:45.

The run is not a clean one. At the final dungeon, a Lv32-38 party (about ten levels under the guide's advice)
was stuck inside Lavos with no exit and no shop. Five memory edits got it through; they are listed below, with
everything before them earned in play.

## Totals (`bin/stats`)

| | |
|---|---|
| Sessions | 187 (184 to the win, 3 for the ending) |
| Turns | 16,939 (about 91 a session) |
| Wall time | 38.7 h (model time 8.1 h) |
| Cost if billed at API rates | $238.48 (about $1.28 a session); all sessions ran on a subscription |
| Tool calls | 16,787, of which 36 errored (0.2%) |
| Most used tools | `fight` 5,044, `play` 3,070, `press` 1,905, `wait` 1,412, `walk_to` 1,018, `go_to_exit` 708 |
| Memory edits | 5, all by the developer (listed below): an assisted run |

Where the time went: the first 26 chapters took about 110 sessions. The Black Omen and Lavos took the other
74, most of them replaying the Lavos shell's nine rounds of old bosses with too little MP.

Half of the errors (18) were the model calling a tool by its bare name: `state` instead of
`mcp__retroarch__state`. Seven more were `play` or `press` scripts asking for more frames than one request
runs. Only one error came from inside `fight`.

## Highlights

- **Reading the game instead of the screen.** From session 1 the player knew its location, HP, MP and battle
  state from memory, not from screenshots. Several bosses fell to that: Magus's changing barrier was read
  from memory before each spell (session 64), and Bekkler's clone game was won by reading which clone was real
  (sessions 92-97).
- **Routes from the game's data.** `go_to_exit` and `walk_to` plan over the room's own collision map. The
  Forest Maze was solved by a route read from the map after a session got lost in it (sessions 46-50).
- **Recovering from its own mistakes.** It rolled back and retried Slash (three tries), Flea, the Golem Twins
  and the Mud Imp. It carried lessons forward in `runtime/notes.md`, and those notes became the main way
  sessions passed knowledge to each other.
- **The Lavos Core, solved in pieces.** Sessions 177-184 worked out the final fight from scratch:
  - the right part is the real target;
  - its defence only drops while another part is dead;
  - spells that hit everything heal the left part.

  A research pass over the game's AI data confirmed all three. The winning session (184) finished the core
  with no deaths.

## Gotchas

- **Queued presses do damage.** Two queued `a` presses named Frog "A og" and Magus "AAgus", and answered a
  story choice. `play` now stops when a naming screen, shop, menu, choice or battle opens, and `press a` on a
  live choice needs a confirm flag.
- **Wrong beliefs stick.** A session's mistaken note ("tabs are unusable", "the game-over scene is a new area")
  was trusted by the sessions after it. Session 168 saved the game-over scene over a good slot. Developer notes
  at the top of `runtime/notes.md` were the fix.
- **Budget limits shape strategy.** With 90 actions a session, the Lavos shell (nine boss rounds, then Lavos)
  could not be replayed and finished in one session. Saving after every round let the replay span sessions.
- **Sessions that give up.** At hard walls many sessions probed once and quit in under ten actions. A note
  saying "no help is coming, use the whole session" changed that at once.
- **"The game is finished" (session 185).** The ending gives control back twice, at the night fair and after
  the farewell at the Gate. Session 185 took the first for the end and stopped after 8 actions. Developer
  notes from an endings guide got sessions 186 and 187 to the King's bell in Leene Square and the credits.
- **Display lag.** Battle readouts trail the game by about one action. Sessions learned to call
  `battle_status` before deciding.
- **The emulator's own limits.** Frames only advance on request, so RetroArch's rewind never fills and
  `RESET` does nothing. Savestates and in-memory checkpoints did all the recovery.

## What the tools needed

The tools grew session by session, each fix logged in `docs/DEVELOPING.md` and tested live from a scratch slot:

- **Walker:**
  - doorways on tile lines;
  - diagonals past corners;
  - climbing walls;
  - stairs that the collision map draws as walls.
- **`fight`:**
  - items below blank bag rows;
  - techs and items the game refused;
  - fallen members;
  - spells that hit every enemy;
  - an element check before casting into a barrier;
  - a turn lock;
  - a retry when the target confirm press is dropped (fixed during the final fight).
- **State readout:**
  - choice boxes;
  - naming screens;
  - "not readable yet" while a battle loads;
  - live HP/MP only in battle lines.
- **New tools:**
  - `use_item` for field items (tabs, Elixirs);
  - `heal`;
  - the guide lookup.

## The memory edits

All were made with the owner's agreement after honest play stalled. All are recorded in `docs/PLAYTHROUGH.md`.
After the fifth, the owner ruled out further edits; the run was finished without any.

1. **03:59:** party MP filled at the save in front of Lavos.
2. **~10:00:** 30 MegaElixirs and 10 Lapis added to the bag.
3. **~10:26:** max HP 999, Speed 16, and higher defences. Inner Lavos's opening attack had wiped the party
   before anyone got a turn.
4. **~11:37:** 9 Revives and MegaElixirs topped up in the battle's item list, mid-fight.
5. **~12:08:** Power and Magic 99, at the save before the Core, with Revives and MegaElixirs restocked.

Without the edits the run ends at the Lavos shell's last round, where five budgeted replays all reached Lavos
itself short of MP. A party leveled to the guide's advice before entering the bucket is the honest fix.
