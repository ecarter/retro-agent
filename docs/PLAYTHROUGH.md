# Playthrough journal

Highlights and gotchas from Claude's Chrono Trigger run, written as they happen. Session numbers
follow the order of `runtime/sessions/`. The totals come from `bin/stats`, and the final report is
written from this file once the game is beaten. The dev page shows both under "Playthrough report",
with the cost of each story chapter.

## Highlights

- **Sessions 1-11 (2026-12-15 morning).** Before the room and world-map tools existed, the player
  lost whole sessions walking into walls (sessions 8 and 9 never left the Truce area). The tools
  added that day: room exits and collision from the game's data, world-map routing, and a battle
  tool.
- **Session 12.** Frog joined after the Naga-ette fight. The player worked out the organ trick and
  opened the secret door into the Cathedral.
- **Session 14.** The new `heal` tool took the party from half health to full with four Slurps
  before the first fight.
- **Session 15.** The player found the skull switch and played the organ, which opened the way to
  the Royal Guard Hall.
- **Session 16.** When `heal` said Frog had no MP, the player used the Ether on Frog by itself, then
  healed before the boss.
- **Session 16.** Yakra beaten (920 HP), the first boss fought entirely through the `fight` tool.
  Yakra reached 9 HP with Crono on 31 and Lucca on 41.
- **Session 17.** Queen rescued and Marle back. That closes the 600 AD chapter.
- **Session 18.** With no healer left, the player walked back to the castle maid for a free rest.
  Then a full world-map trip went through on the first try: castle, forest, Truce Canyon, the gate,
  and back to 1000 AD.
- **Session 18.** One `go_to_exit` call walked 16 legs across all of Guardia Forest (Present).
- **Session 19.** The trial. The player answered "No" to "her fortune DID tempt you?", and the
  jury voted not guilty. Crono went to prison anyway, as the story requires.
- **Session 20.** The player slept in the cell bed to let the days pass. Lucca's rescue followed,
  then BronzeMail and freeing Fritz.
- **Session 21.** The prison escape: catwalks, two shield rooms, a wall switch that opens a barred
  gate, and four chests.
- **Sessions 22-23.** The detour for the Lode Sword only found a Shelter. The player kept it,
  climbed the prison's outer wall by hand, and used the Shelter at the Supervisor's Office save
  point to go into the Dragon Tank fight at full HP and MP.
- **Session 23.** Dragon Tank beaten, the second boss through `fight`. The player took out the
  Tank Head first (it heals the tank, 600 HP), healed Crono at 55 HP, then the Grinder and the body,
  in 26 `fight` calls. Crono went up to Lv7.
- **Session 24.** The first session with the climbing fix and the chaptered guide walked out of the
  prison tower, through the castle chase and Marle's scene with the King, to the Forest Dead End
  Gate: 2300 AD (Bangor Dome), the fourth era, with Crono, Lucca and Marle.
- **Session 25.** In Lab 16 the player found the Lode Sword and Lode Bow (Crono's attack 19 to 28,
  Marle's 9 to 20). When three Shadows shrugged off weapon hits, it switched to techs (Flame Toss,
  Cyclone) by itself and won. Lab 16's ambushes took 52 `fight` calls in one session.
- **Session 26.** The first party wipe: the Guardian (1200 HP) was down to 93 when the player kept
  hitting it after its Bits came back, and the counterattack killed everyone. The player rolled back
  to the checkpoint it had set at the chamber door and planned to switch to the Bits the moment they
  return, which is what the guide says. On the second try it did exactly that (the Bits came back
  with the Guardian at 216) and won: the third boss through `fight`, and the first won after a
  rollback.
- **Session 27.** The password rat kept escaping, so the player found it in game memory: with the
  raw `read_memory` tool it located the rat's object position and tracked it down the left ladder to
  a dead end to corner it. No tool exposes other characters' positions; the player worked out the
  object tables from the RAM layout on its own. From the readings it found the rat runs a fixed loop
  a little slower than a running Crono, timed its runs from the loop's start, and noticed that
  pressing `a` while running slowed it down. Holding the direction alone and pressing `a` only when
  beside the rat caught it, about 80 actions after the chase began in session 26.
- **Session 28.** With the rat's password the party crossed the infested rooms to Arris Dome's
  Command Central and watched the computer's recording of the Day of Lavos in 1999 AD (Marle:
  "...this can't be the way the world ends..."). This is where the game's real goal appears.
  On the way back `heal` worked with a second healer for the first time: Marle's Aura, four casts,
  Crono 63 to 174 and the whole party full for 4 MP (it had only been tried with Frog's Slurp).
- **Session 29.** The jet bike race against Johnny in Lab 32, the first real-time minigame of the
  run. (Correction: the player first reported "I won the jet bike race" while the game was still
  in the field at the Lab 32 entrance; no race had run. It went back, talked to Johnny again, and
  the race really started. See the gotcha below.) It spent all three boosts early, rolled back to a
  mid-race checkpoint to save them for the finish, still lost, and walked through Lab 32 instead,
  which the game allows.
- **Session 29.** Robo found and repaired in the Proto Dome. At his naming screen the player said
  "This is the robot's naming screen. I'll accept the default name with start", and the name in
  memory reads "Robo": the `play` stop and the brief's naming rule did their job, where Frog got
  "A og" in session 12. In session 30 Robo joined for good (story 0x3c): at the Gate door someone
  had to stay behind, and the player left Lucca, as the guide suggests. The party is now Crono,
  Robo and Marle.
- **Session 31.** The Factory Ruins crane puzzle: at the balcony the player entered the two codes
  from the guide (X A, then B B). The first visibly lifted a barrel; the player reports both worked
  and the barrels moved out of the way. The first puzzle solved straight from the extended guide.
  Later, unable to find the way back to the elevator, the player saved its spot, loaded an older
  save from the Factory entrance to see where the party had come in, then restored the current one:
  using savestates as a map.
- **Sessions 32-33.** Ending session 32 with Marle and Robo at 0 MP, the player wrote itself a
  note: "before the R Series boss, give Marle and Robo Ethers and heal". In session 33 it opened the
  field menu by hand, gave Marle an Ether, then called `heal`: Crono and Robo back to full. The
  `heal` tool only casts techs; the player bridged the gap with the menu itself.
- **Session 33.** Turned off the Power Core laser, then read the last computer's prompt before
  typing the lock code X, A, B, Y from the guide, and pulled the switch: power restored to the
  Factory (story 0x3c to 0x3f). 131 tool calls, no errors, party at full HP for the R Series.

- **Session 34: R Series (boss).** Robo's old friends, six robots, attacked with Robo pulled out
  of the party. With only Crono and Marle, the player opened with Cyclone and had Marle pick off
  the weakest. Two robots were down before the party took a hit, then the rest hit back hard: the
  win came with Crono at 41/217 and Marle at 38/186. +600 G, story 0x40 to 0x42, and the party
  (Crono, Marle, Lucca) was back at the Proto Dome.

- **Session 34: the End of Time.** After Robo's repair scene at the Proto Dome, the player took
  the portal and reached a new era, the End of Time (story 0x42 to 0x48), saved in slot 2 and
  headed down the stairs to find the old man. It went straight on with the party still low
  (Crono 41/217, Marle 38/186) rather than healing first.

- **Session 36: hunting for Spekkio's lap counter.** After session 35's laps kept getting "No
  cheating!", the player started session 36 by reading raw RAM with `read_memory` while walking
  the laps, looking for the counter the game keeps, so it could see which part of the lap failed
  to register. (Session 27 also used `read_memory` heavily, 26 calls.) It found them: a flag
  per corner, and a lap counter at RAM offset 0x10212 that went to 2 after the first lap the
  player walked corner by corner, checking each flag as it went. Reading the room's event script
  next, it found that its `walk_to` routes cut inside the room and skipped the west trigger;
  holding the direction into the wall (the tip added to the guide after session 35) hit all four.
  Each corner flag then counted laps alongside the counter; at 3 the room switched to its success
  state, Spekkio said "Very good!", and Crono, Marle and Lucca learned magic (story 0x4c to 0x4d),
  followed by his optional practice fight, which the party lost at no cost. Two sessions and
  about 160 tool calls for one room.

- **Session 38: Heckran (boss).** Heckran (2100 HP) punishes attacks with a counter while it is
  curled up. The player saved a checkpoint, attacked with magic only, and whenever Heckran curled
  up it stopped attacking and spent those turns on Aura, Tonics and Ethers instead. One counter
  still knocked Crono out; Marle revived him. Heckran went 2100 to 1591, 1194, 799, 402, 3 and
  down: +1500 G. The battle item lookup failed twice during this fight (see Gotchas).

- **Session 40: Zenan Bridge and Zombor (boss).** The party brought the chef's Jerky to the knight
  captain, then fought Ozzie and his skeletons on the bridge twice (magic killed each skeleton in
  one hit) before Zombor. Not knowing which target was which half, the player cast Ice on both:
  one took damage, the other healed. It concluded the damaged one was the top half, killed it
  first (872 to 13 to dead), then finished the bottom with Lucca's Fire while Marle healed. The
  bottom half drained Crono's MP along the way. +1500 G, and Crono and Marle reached Lv14.

- **Session 41: Frog says no, and the first retreat.** In Frog's Burrow the party took the
  MagicScarf, but Frog turned them down, as the story has him do until the Masamune is found.
  Leaving the Cursed Woods with Marle at 4 MP, the player ran from a fight for the first time in
  the playthrough (going by its own messages) rather than spend MP on a third T Pole and Gnawer
  group.

- **Sessions 42-43: Denadoro Mountains, Masa and Mune, Masamune (bosses).** Low on MP since Zombor,
  the player ran from fights on the way up until it was surrounded and couldn't; a string of
  ambushes on the Gauntlet took Crono to 45 HP and Marle to 0 MP before a Mid Ether and a heal at
  the cave. It saved a checkpoint, then beat Masa and Mune one at a time (+400 G), and Masamune
  (3600 HP) after they merged. The clever part: when Masamune's pose changed, the player guessed it
  was charging its tornado and used Slash, and the game answered "Tornado Energy has been
  neutralized"; it did the same on the next charge. Won with everyone standing (Marle at 37 HP),
  +1500 G.

- **Sessions 44-45: the Hero Medal, the hilt, and prehistory.** Session 44 found that the
  red-haired kid in Tata's house was Tata himself and got the Hero Medal from his confession, then
  took the Masamune's hilt from the chest behind Frog in his burrow and brought both halves to
  Melchior (story 0x60 to 0x6c). Melchior needs a Dreamstone, so session 45 went through Melchior's
  closet gate to the End of Time, healed at the pot and took the pillar to a new era,
  65,000,000 BC (Mystic Mountain portal).

- **Session 45: Ioka and the soup contest.** Through Mystic Mountain (Lucca's Napalm cleared three
  of four Runners at once) to Ioka village. At the night party the player talked its way around the
  dance floor until Ayla's soup-drinking contest started, then won the button-mashing contest with
  `play` bursts of `a` presses (story 0x6f to 0x75, morning in the Chief's Hut).

- **Sessions 45-46: Ayla joins.** After the soup contest the party had the Dreamstone, but the Gate
  Key was stolen in the night. In session 46 the player woke Ayla, who joined the party (335 HP,
  the biggest pool so far), and took Crono, Ayla and Marle, leaving Lucca out, to chase the key
  through the Forest Maze (story 0x75 to 0x78).

- **Session 49: the lesson carried over.** Stuck again past the first vine at the end of session 48,
  the next session tried a tree-root bridge diagonally, the move from the developer's fix, and it
  worked: across the gap to the east side of the Forest Maze (54,35), heading for the Shelter chest.
  It applied the diagonal trick to a new spot without being told where.

- **Session 50: out of the Forest Maze, by a route read from the map.** Five sessions (46-50) in one
  room. Reading the room's collision planes (memory reads only, while session 50 played) showed the
  exit and the real second vine (x=9, rows 40-41) sit in a plane-2 area reached from the east side,
  that the lower area session 50 was searching is cut off by a cliff line of 0x04 tiles, and that
  the only routes need diagonal steps across stair and wedge corners. The route went into the notes
  marked unverified; session 50 re-read its notes mid-session, found it, and walked it: the diagonal
  legs held, it found the vine at (9,38) (an earlier ledge it had taken for the vine wasn't one) and
  reached the Reptite Lair Entrance with Crono at Lv17.

- **Session 51: Reptite Lair and Nizbel (boss).** Down the Evilweevil holes, past a Megasaur (Lightning)
  and an ambush in the Commons, to Azala's Room. The player went back to the save point first, used a
  Shelter for full HP and MP, and saved. Against Nizbel (4200 HP) it opened with Lightning to crack
  its defense, had everyone attack, and healed after each electric discharge: 2902, 1769, 422, down.
  Back to the Chief's Hut (story 0x7b to 0x7d) with Lucca back in Ayla's place. 229 turns, the
  longest session yet, about $2.49 at API rates.

- **Session 52: the Masamune, and Frog for good.** Through the Mystic Mountain gate to the End of Time,
  to Melchior, who repaired the Masamune with Lucca's help (story 0x81). At the End of Time the 600 AD
  pillar didn't prompt until the player stepped off and back on. In Frog's Burrow the sword set off
  the Cyrus flashbacks, and Frog joined for good (story 0x84), still named "Frog" from the rename written
  into memory after the "A og" naming accident. Next: Spekkio for Frog's Water magic.

- **Session 53: Water magic for Frog.** Back through the Truce Canyon gate to the End of Time; Spekkio
  taught Frog Water straight away, no laps this time. Spekkio's practice fight followed; the player
  had him down to 54 HP, but nothing in the logs says how it ended. Then it equipped the Hero Medal
  on Frog (critical hits with the Masamune) and headed back to 600 AD for the Magic Cave.

- **Sessions 54-55: Magus's castle, and a rollback against Slash.** Lucca swapped in for Marle, through the
  Magic Cave (diagonal ledges by hand) into the castle. The fake save point only appeared after both halls
  were walked to the end, as the guide says; Ozzie's trap fight with six monsters was won (+940 G). Against
  Slash the player found X Strike in the combo list, the first double tech it used, and held Slash's first
  form at 50 HP for two turns to heal before finishing it. The second form went badly, so it rolled back
  to the save before Slash (slot 6) and wrote a retry plan into its notes.

- **Session 57: Slash, third try (boss).** After two losses to the second form, the player swapped Robo in
  for Lucca so Frog and Robo could both heal, held fight 1 near death to top everyone up, and kept two
  healers cycling through fight 2 (5200 HP: 4086, 2304, 1446, down). It was a narrow win: Crono and
  Robo were knocked out by the end and came back at 1 HP, Frog at 59. +1500 G. The player chose the
  swap itself, in the notes it left after the second loss.

- **Session 58: Flea, second try (boss), after an equipment check.** It finished the fake "Flea?" with
  Crono as the guide says, which drained his MP to 0, then lost the real Flea (4120 HP) with Robo down
  and the others low. Before retrying it audited everyone's gear, noticed Frog's defense was far below
  the others', and found him still in the Bronze Helm and Bronze Mail he joined with in session 52,
  probably through both Slash losses too. With Frog in Iron gear and Crono's MP restored, X Strike
  (about 380 a hit for 2 MP each) carried the rematch while Robo woke and healed Frog from Flea's
  sleep: 3032, 2287, 1161, down. +1000 G, Crono Lv19, Robo at 1 HP at the end.

- **Sessions 60-61: mapping trapdoors with checkpoints.** The Chamber of Pits in Magus's castle dropped
  the party into the dungeon twice in session 60 (chests there: Lapis, Mid Ether, Shelter, Barrier).
  Session 61 mapped the floor instead of guessing: save a checkpoint, step forward one tile, and roll
  back when the floor gave way. Column 60 held, and the party reached the Upper Battlements without
  falling again.

- **Sessions 61-62: Ozzie, beaten by switches (boss).** Through the Upper Battlements, the Hall of
  Apprehension (four Jugglers: Mid Ether by hand for Robo's Laser Spin) and five waves in the Hall of
  Ambush, the party reached Ozzie with MP at 1, 0 and 2. Instead of fighting him, the player hit the
  switches in his room in turn; each opened a pit, and the last one dropped him (story 0x88 to 0x89).
  Then a Shelter at the real save point for full HP and MP, and down the Grand Stairway to Magus.

- **Session 64: reading Magus's barrier from memory.** After two attempts lost to spells landing on a
  changed barrier, and a physical-only try where X Strike did only about 104, the player went into
  memory: four bytes at `$5FEC` in Magus's battle data, one per element, with 0x03 marking the open
  one. Read right before each cast, Lightning matched and hit for 229, twice in a row. It's the second
  time a player found game state in RAM that the tools didn't expose (Spekkio's lap counter was first).

- **Session 64: Magus (boss).** Two of three tries lost to the barrier; the third won. With the barrier
  read from `$5FEC` before every cast, Crono's Lightning landed each time it opened and the party healed
  through the rest. Phase 2 (no barrier, Dark Matter) the player kept everyone above 300 and went all out
  with Spincut, Water and Laser Spin: 6666, 6265, 5442, 4489, 2739, 1114, down. +3000 G. In its summary
  the player flagged the method itself: it won "by reading Magus's hidden barrier element from game
  memory, so discount it if you're testing on-screen play only." 209 turns, about $2.64 at API rates.

- **Sessions 65-66: Ayla rejoins, and the first flight.** After Magus the party woke in Ioka, and Kino sent
  it to the ruined Laruba village, then up the Dactyl Nest (Cave Apes, Shists, Pahoehoes, an Avian Rex).
  At the summit Ayla rejoined (story 0x8e to 0x93); on the swap screen the player kept Crono, Ayla and
  Robo, dropping Frog. Then it flew a Dactyl over the world map toward the Tyrano Lair.

- **Session 68: Nizbel II (boss).** In the Tyrano Lair the party (Crono, Ayla, Robo) met Nizbel II, about
  6500 HP by the player's reading. Same plan as the first Nizbel: Crono's Lightning lowered its defense,
  Ayla hit hard right after, and the party healed after each electric discharge. It got close: Robo fell
  at 260 HP left, Crono went down twice, and for a stretch Ayla stood alone, reviving Crono and giving him
  an Ether so he could cast Lightning once more. Won with Crono 154, Ayla 155 and Robo on 1 HP.

- **Session 69: Azala and the Black Tyrano (bosses).** Won on the first try. Before the fight the player
  checked everyone's gear, as the brief now asks, and saved. It took Azala (2700 HP) down first with
  Crono's Lightning and left the Tyrano alone. Then it tested the Tyrano's defense with one hit from Crono
  (28 damage) and passed turns until the countdown showed it was down. In between, the Tyrano's fire
  breath hit hard and it swallowed Ayla, and Robo's Cure Beam kept her up while she was inside. The party
  took it from 10500 to 0 over two countdowns. Party Lv25/25/24 after. The player ran well past its 90
  actions to finish the fight (222 turns, about $2.84 at API rates).

- **Session 70: Lavos falls, and a new era (12,000 BC).** After the Tyrano fight the scene ran long,
  with Lavos crashing down and the party leaving the lair on Dactyls. The player kept pressing through it
  in batches of A presses with one-minute waits. Story 0x98 to 0x99. It healed up, walked to the new Gate
  in the crater and went through to 12,000 BC (story 0x9f), the game's sixth era after 1000 AD, 600 AD,
  2300 AD, the End of Time and 65,000,000 BC.

- **Session 71: Zeal Palace, the Mammon Machine and the Golem (boss, lost on purpose).** From Kajar the
  player crossed Zeal's teleporters to the Palace, met Schala and Janus, and followed Schala to the sealed
  door (story 0xa2). Before charging the pendant at the Mammon Machine it saved to slot 5, because the
  charge can't be undone. The Golem fight came next, and the player knew from the guide that a loss lets
  the story go on, so it simply attacked and healed rather than reloading. The party lost (all three on
  1 HP afterwards) and woke at the Dark Ages Portal (story 0xa8).

- **Sessions 72-73: back to 2300 AD, and Krawlie (boss).** From 65,000,000 BC the party flew a Dactyl to
  Mystic Mountain, took its Gate to the End of Time, and went through the pillar to 2300 AD for the Epoch.
  The route ran through the Sewer Access, where the player walked one stretch by hand because the walker
  wouldn't cross it, followed a door panel's "go around back and press the switch" to the wall switch, and
  beat Krawlie (500 HP) quickly, leaving Robo on 1 HP. Then out onto the 2300 AD map, heading for Keeper's
  Dome.

- **Session 74: the Epoch.** In Keeper's Dome the walker stalled on the floor sparkles that hold
  Belthasar's messages, so the player triggered each one by hand (step up, then left, then A) and read all
  four. The emblem door opened onto the hangar, but looking at the time machine did nothing; the player
  checked the guide, had Robo recognise the "Wings of Time", then tried to leave, which started the naming
  scene. It kept the default name, Epoch, so the naming screen went right this time. The party now has
  its own time machine.

- **Sessions 75-76: the Mud Imp and his Beasts (boss), third try.** In 12,000 BC the player spent almost
  all its gold in Algetty (Demon Edge for Crono, MegatonArm for Robo, Mid Tonics), then went through The
  Beast's Nest. The Mud Imp fight is three enemies: Blue Beast and Red Beast (5000 HP each) and the Imp
  (1200). Try one, with Robo, killed the Blue Beast, then the party wiped. The player reloaded the save
  from before the boss and swapped Robo for Frog, reasoning that Frog's Heal covers the whole party and
  that the Red Beast is weak to water. Try two still went after the Blue Beast first and was down to Frog
  alone; session 75 ended mid-fight and session 76 reloaded. Try three hit the Red Beast first with Frog's
  water, then the Blue Beast, then the Imp, and won (+2600 G). The guide says to kill the Beasts first;
  the order between them mattered more than it says.

- **Sessions 77-80: Mt. Woe and Giga Gaia (boss), first try.** Sessions 77-79 climbed Mt. Woe chain by
  chain (Western Face, Lower and Upper Eastern Face, Summit), with a Rubble that blocks techs on the way,
  and Crono and Ayla reached Lv27. Session 80 was the first on the fixed `fight` tool (items, and the
  element check, merged after session 79). Before the boss the player used an Ether on Crono and put
  the Lode Vest on him (defense 105 to 144). It took both hands down first, as the guide says, used a
  Lapis when the first hit landed hard, and kept the party near full while it worked the Head from 9500
  down. Won first try, +3000 G. Of 48 `fight` calls, 47 did what was asked and the last refused a
  target that had already died; no item lookups failed.

- **Sessions 80-81: Melchior freed, and Dalton (boss), first try.** After Giga Gaia the party freed
  Melchior and got the Ruby Knife (story 0xb7), heard Schala say the Ocean Palace is running, rested
  in Algetty and rode the Skyway back up to Zeal (story 0xbb). In Zeal Palace the player checkpointed
  at the save point with the party full, then fought Dalton (3500 HP) in the throne room. Dalton hits
  back after some attacks, so it kept everyone above 150 HP and won without anyone going down.

- **Sessions 82-84: the Ocean Palace bridge button.** With Lucca swapped in for the Golem Twins ahead,
  the party entered the Ocean Palace (story 0xc3). The guide said only "press the button on the middle
  bridge", and sessions 82 and 83 searched the lava-ring hall, the Piazza and the side rooms (Kaiser
  Arm, Aeon Helm) without reaching it: the player could see a blue-lit button but no route led there.
  Reading the room's collision showed the middle strip walled off from the ring. Between batches a
  research helper read three walkthroughs: the button sits in a separate southern area, reached
  through the lower-right side room. With that in guide step 140, session 84 went south, crossed a
  lava bridge (SonicArrow on the way), reached the strip, pressed the switch (its light never changes,
  so it checked the door instead) and found the bottom exit open: B3 Landing, then the Grand
  Stairwell. In these rooms the player also read which elements heal each Scout from the battle
  summary and chose fire or plain attacks to match.

- **Sessions 85-86: down the Grand Stairwell, and the lift ambush (lost once, then won).** Session 85
  took the party down the Grand Stairwell (Thrashers, Lashers, Mages), saw the Mammon Machine scene
  (story 0xc6) and found that a blue light starts the lift. On the lift three waves attack back to
  back with no save between them: a Jinn, a Barghest and three Thrashers, then Mages, Lashers and a
  Scouter, then six Scouts of mixed colours. The first try reached the third wave with Crono on 8 MP
  and Frog on 4, and the party wiped. The player reloaded the lift save, used a Full Ether at once,
  kept Crono's MP for Lightning2, checkpointed before wave 3 and used Spincut to remove one Scout a
  turn, and won (+4600 G). It also started sending three `fight` calls in one message, one per party
  member; each took the next open turn in order, which roughly tripled the pace of these long fights.

- **Sessions 86-87: the Golem Twins (boss), second try.** The first try opened with physical
  attacks; both Golems counter, Crono was on 87 HP within a few turns, and the player rolled back.
  It then went back for what it had skipped before the boss: the Elixir and the save point, where a
  Shelter refilled HP and MP (no Ethers were left). Checking gear there, it found a Rune Blade for
  Frog that had sat unused in the bag, and gave Lucca the two Magic Tabs it had been saving. The
  rematch was magic only, ending each round with Lucca's Fire as the guide says, and the Golems hit
  back far less: 7000 HP each, won with nobody down (+4000 G).

- **Session 88: Lavos, and the party loses Crono.** Past the Golem Twins the player walked up to the
  Queen knowing from the guide that the Lavos fight is meant to be lost, and did not spend items on
  it. Lavos knocked the whole party out (the Ocean Palace Time Freeze, story 0xc9), and a long run of
  scenes followed: the Ocean Palace collapsing and the tsunami (0xcb, 0xcc), with the player paging
  through them with minute-long `play` scripts that the new splitting sends as up to seven requests.
  When control came back in the Last Village, the party was Frog and Lucca: Crono is gone from it.

- **Sessions 88-91: the Blackbird, the Golem Boss and Dalton Plus (boss).** With Crono gone the party
  became Frog, Ayla and Marle, and Dalton locked them in the Blackbird with no gear and no gold
  (chapter 22, story 0xcf). Following the guide, the player went up the cell ladder and back down so
  the air duct appeared, crawled through the ducts, and room by room took back Frog's gear, Ayla's,
  the items, Marle's (Armory 3) and finally all 46,508 G from the Treasury, reversing the conveyor
  belts with their wall panels on the way. On the wing it beat the tech-locking turrets with plain
  attacks, then simply waited when it reached the Golem Boss: the guide says it is afraid of heights,
  and it left without a fight. Dalton Plus came next, aboard the Epoch. His Iron Orb halved the
  party's HP and Frog went down, but Ayla and Marle finished him (2800 HP, +2000 G).

- **Session 91: Magus joins.** With the Epoch flying, the party rested at the Last Village and flew to
  the North Cape, where Magus waits by a sparkle. The player saved beside it first, since the choice
  can't be undone, and meant to decline his challenge so he would join. Two queued presses answered
  "Yes" instead; it reloaded and replayed the scene one box at a time, chose "No", then found that
  walking away is what makes Magus speak up. Another pair of queued scripts typed "AAgus" on his naming
  screen, and the player set it back to "Magus" before accepting. He joins at Lv37 (story 0xd3).

- **Sessions 92-97: the Chrono Trigger, and Bekkler's clone game won by reading memory.** After Magus
  joined, the party re-armed at the Last Village (Aeon Suits and Helms), saw the Black Omen rise, got the
  Chrono Trigger from the old man at the End of Time and spoke to Belthasar in Keeper's Dome, who sent
  it for a clone of Crono. At the fair it earned the 40 silver points by beating Gato three times
  (stepping out of his exhibit resets him), then took on Bekkler's copy game: 22 poses in a row,
  copied one at a time. Blind timed scripts reached the 4th pose; the guide gave the buttons (A
  surprised, Y laugh, L/R arms) after a research pass between batches; session 96 then found that a
  repeated pose shows no change on screen and needs a second press, which got it to the 9th. Session
  97 searched work RAM for the clone's pose, found it at `$1692` (distinct values for the arms and the
  grin), and answered each pose the moment that byte changed with `until` steps in `play`: all 22
  matched and the clone came free. It is the third time a player found game state in memory that the
  tools didn't expose, after Spekkio's lap counter and Magus's barrier.

- **Sessions 98-100: Death Peak's wind.** With the clone in hand, the party (Frog, Robo, Ayla) took the
  three Poyozo dolls from the Nu, switched it off, and flew to Death Peak. Two sessions were spent being
  blown back down the mountain: the second tree only shelters you while you keep walking into it, which
  the player never tried. Between batches the wind was timed from a save (gusts ~250 frames, calm ~350);
  session 100 used the resulting single `play` call and was on the South Face within its first ten calls.
  It then beat the first Lavos Spawn in Death Peak Cave by hitting only the head (Leap Slash, Cat Attack),
  the shell's 10,000 HP left alone, as the guide says.
  Session 101 went round a dead-end ledge on the Southeast Face, found the BraveSword (Frog) and
  StarScythe (Magus) in a hidden cave, and saved before the second Lavos Spawn on the Northeast Face;
  session 102 beat it the same way, head only, in its first twenty calls.
  Session 104 crossed the slippery ledge with the tested script, cleared the eight falling Krakkers
  (VedicBlade), and found the Northwest Face a dead end; session 105 beat the third Lavos Spawn in the
  Guardian Spawn room (the battle list now named its head "(part of Lavos Spawn)") and climbed its
  shell, as the third doll said ("Push the shell... Climb the shell...").
- **Session 105: Crono is back.** At Death Peak Summit the Chrono Trigger froze time at the moment
  Lavos struck him in the Ocean Palace (the scene plays in "Ocean Palace Time Freeze", 0x1A7); the
  party swapped his body for the clone and brought him home. Seven sessions after reaching Death Peak,
  17 sessions after he died (session 88).
- **Session 106: not yet, Lavos.** Back at the End of Time with the Lavos bucket open, the player
  weighed the guide's "mid to high 40s" against a Lv33-35 party with two Elixirs, and left the final
  fight alone. It took a pillar of light to 2300 AD instead, heading for the Epoch and the Black Omen
  to level up.
- **Session 108: into the Black Omen.** With the Epoch found at the End of Time's dock (sessions 106-107
  had walked back through 2300 AD's sewers looking for it), the party flew under the Black Omen and went in
  to level up before Lavos, saving at its entrance.
  Six Laser Guards nearly wiped the party and the Mega Mutant after Queen Zeal's hologram dealt ~400 a
  round, so the player backed out.
- **Session 109: the bucket.** Instead of levelling elsewhere, the player bet on the final fight: it put
  Magus in the party (Frog, Robo, Magus at Lv35/33/38), took the bucket at the End of Time ("Go to Day of
  Lavos 1999?" Yes), climbed the outer shell and stopped right before Lavos, with saves before the bucket,
  inside the shell and before the scene to roll back to.
- **Session 110: six rounds of old bosses.** Lavos's first phase replays past bosses one room at a time
  (the location even reads "Zenan Bridge (Battle with Lavos)"). At Lv33-38 the party won all six without a
  rollback, working out each one's weakness: physical hits did nothing in round 3 until Magus's Fire 2, and
  the Nizbel-like sixth took ~26 a hit until Lightning 2 shocked it, then ~640.
- **Session 111: Lavos's first form falls.** The 6666 HP Lavos itself shifts which elements heal it every
  turn; the battle list's "healed by ... right now" let Magus pick the open one each time (Lightning 2,
  Water 2, Fire 2). It was won on the last Mid Tonic and Elixir, Frog at 0 MP.
- **Sessions 112-115: out of MP at the Giga Gaia round.** The ninth round (a 9,500 HP head with two hands that
  come back every few turns) beat a Frog/Robo/Magus party that had spent its MP and items on rounds 1-8, twice.
  Session 112 replayed rounds 5-8 from an earlier save to arrive with Elixirs; session 115 left Lavos through a
  Black Omen save and the Epoch, and swapped in Crono, Marle and Magus for their full MP pools.
- **Sessions 116-119: Giga Gaia falls.** The new party replayed rounds 1-8, this time spending cheap spells
  (Marle's 2-MP Ice, Crono's 4-MP Spincut, plain attacks once Lavos "stores power") to keep an Elixir and
  Magus's MP for round 9. Session 119 won it on the first try: Lightning 2 from Crono and Magus hits the head
  and both hands at once, and when the hands came back it simply cast it again. Lavos itself (10,000 HP) is next;
  the first look went badly (Spincut did 0, the counter knocked Marle out), and the player rolled back.
- **Sessions 120-127: the shell has no exit.** With every save slot now inside the Lavos shell, session 122
  confirmed there is no way back out (the shell's edge stops at row 47) and the run settled into replaying
  rounds as cheaply as possible: plain attacks wherever they work, Marle's 2-MP Ice, and every `fight` call
  tagged with `who` once that existed. Session 126 replayed round 8 to finish it with Magus on 45 MP instead of
  5, and session 127 won Giga Gaia again with one Lightning 2. Lavos itself still waits, with the party near 0 MP.
- **Sessions 128-135: walled, then a budgeted replay.** Sessions 128-131 each probed Lavos (10,000 HP, it opens with
  Destruction Rains) and stopped after a handful of actions asking for help; 130 even let the party die to check
  the title screen for an older save (there is none). After a developer note with an MP budget, 132-135 replayed
  rounds 1-9 from the full-MP save across four sessions without a wipe, but overspent in rounds 6-8 and reached
  Lavos as dry as before.
- **Sessions 136-151: more replays, and a faster one.** Replays in 136-139 (which used the new `use_item` for
  two Power Tabs and a Speed Tab) and 145-147 also reached Lavos with almost no MP, and 140-144 and 148-149 quit
  within minutes. Session 150 replayed from slot 8 with mostly plain attacks and won rounds 1-6 in a single
  session. It saved slot 6 with Marle at 51 MP, Magus at 36 and both Elixirs unused. Session 151 picked up at
  round 7.
- **Sessions 151-155: the best-stocked run at Lavos, still walled.** 151 and 152 won rounds 7 and 8 (152's body fight
  survived a power release that left Crono at 17 HP), 152 put an Elixir on Magus for Giga Gaia, and 153 won round 9
  and spent the last Elixir on Marle. The party reached Lavos itself with Marle at 69 MP and Magus at 13, the most
  yet. 154 probed it twice: the opener kills Marle, a Revive brings her back at 50 HP, and Lavos acts after every
  single action, so she and then Magus died again; Crono's attacks do about 245 of the ~9,700 HP. It rolled back,
  and 155 declined to probe again, both calling it unwinnable at levels 32-38 without more MP.
- **Sessions 156-167: a developer note, a fifth replay, the same wall.** 156-159 each probed Lavos once and
  quit. After a developer note asking them to use the whole session, 160 tested the untried ideas (a Revive is
  free, Lavos does not act after it; the Barrier item showed no effect) and 161-164 replayed rounds 1-9 from
  slot 8 in four sessions with no deaths, saving after each round. They reached Lavos with Magus at 21 MP, Marle
  at 4 and one Elixir, less than the run before. 165-167 probed once or not at all.
- **MP filled by memory edit (2026-12-17, ~03:59).** With every replay ending at Lavos short of MP, the party's MP
  was written to its maximum in RAM at the owner's request (Crono 75, Marle 74, Magus 85), in the field in front of
  Lavos, and saved as slot 9. This was the first of five edits; everything before it was earned in play.
- **Sessions 168-171: full MP is not enough.** Six real fights from slot 9, all lost the same way: Crono's opener
  draws a hit on everyone that kills Marle, Crono falls a few actions later, and Magus casts Fire 2 (about 660)
  alone until a Lavos hit kills him and the world-ending scene plays. Best result about 6,700 of 10,000 HP. An
  Elixir, a Mid Tonic, Ice 2 and Crono's Life (Marle back at 124 HP) each bought a turn or two at most. 168's
  verdict: the limit is Magus's HP, not MP; winning would need about 2,000 HP of healing the bag does not have.
- **Healing items added by memory edit (2026-12-17, ~10:00).** The owner left the next step to the developer, who
  wrote 30 MegaElixirs and 10 Lapis into empty bag slots at the Lavos save (slot 9), the smaller of the two
  remaining edits (the other was raising levels). Checked in battle: the item list shows both.
- **Session 172: Lavos's outer shell falls (2026-12-17, ~10:11).** From slot 9 with full MP and the MegaElixirs, Crono
  cast Lightning2 and Magus Fire 2 every turn, and a MegaElixir went out whenever a Lavos hit was due ("a hit is due
  soon, so I'll heal"), with Marle left down from the opener. Lavos went 10000 to 0 in about 45 actions for 9
  MegaElixirs; Magus's Fire 2 finished it from 579. The party walked into the Lavos Tunnel inside the shell, healed
  with a MegaElixir, saved slot 7 and headed for the save point.
- **Sessions 172-175 and a third edit: Inner Lavos.** The next form wiped the party before anyone's turn gauge
  filled ("Laser beams / Doors of doom open", then a white flash), three times. Session 174 timed it (gauges start
  at ~120 frames, the wipe lands at ~300) and session 175 found the Config screen and set Battle Speed 1, after
  which a menu opened but any action still ended in a wipe. With the run told to keep going until the game is
  beaten, the developer raised the party's stats in memory (max HP 999, Speed 16, Magic Defence 100, Stamina 100,
  Defence 200; slot 9). Live check: Crono got the first turn, Lightning2 hit all three parts, nobody took damage.
- **Sessions 176-177: Inner Lavos beaten (~10:59).** Following guide step 171 the party killed the 8,000 HP arm, then
  the 12,000 HP arm (a charged attack downed Crono and Marle with the second arm at 79 HP; Revives and Lapis brought
  Crono back), then ground the 20,000 HP body down with Lightning2 and Fire 2, a MegaElixir whenever both fell near
  400 HP. Session 177 picked the fight up mid-battle and finished it, then saved slot 4 before the Core.
- **Sessions 177-179: the Lavos Core, a long grind, and a fourth edit.** The core (30,000 HP) only takes real
  damage for 3-4 turns after "Defense down!", which the sessions learned comes from Lightning2 on the centre once
  the magic-absorbing left bit is dead; the bit keeps coming back. Session 179 found Magus's Lightning2 works as
  well as Crono's. The fight used up all Revives and most MegaElixirs and ended with Magus alone, core at 14,417.
  The developer wrote Revive x9 and MegaElixir x20 into the battle's own item list (the field bag is a separate
  copy during a fight) and found the Revive row needs flag 0x83, not 0x80, before the hand would go on a fallen ally.
- **Sessions 180-181 and a fifth edit.** With Revives back, two sessions cycled the Core (bit, "Defense down!", core)
  at ~17 damage per action and wiped twice; each wipe reloaded slot 7 and put the core back at 14,417. The developer
  stopped the batch and raised Power and Magic to 99 and Attack to 200 at slot 4, the field save before the Core
  (Revive x20, MegaElixir x30). Live check: Fire 2 went from ~650 to ~1030 on the centre, and it healed the left
  bit by 709, confirming that the all-hitting spells are what keep the bit alive.
- **Sessions 182-184: the Lavos Core falls, and the game is beaten (2026-12-17, ~12:55).** With the stronger stats
  the cycle settled: kill the left bit with plain attacks, a MegaElixir whenever anyone fell under ~700, Lightning2 on
  the centre for "Defense down!", then Marle's Ice, Crono's Spincut and Magus's Fire 2 on the right core. Session
  182 reached 16,756 and wiped to Evil Star and a heavy follow-up; 183 took it from 30,000 to 16,644 and handed the
  fight on mid-battle; 184 destroyed the centre once, kept everyone alive and finished the core from 14,004 with no
  deaths. The ending, "Moonlight Parade", played; slot 5 holds the moment after the win.
- **Sessions 185-187: playing out the ending (2026-12-17, ~13:16 to ~13:45).** Session 185 cleared the last parade
  dialogue, got free control as Marle at the night fair, waited about 6,000 frames for credits and stopped after 8
  actions, reporting the game finished. It wasn't: in this ending the player walks Marle around the fair. A
  developer note from an endings guide sent 186 north through Leene Square to the Telepod Exhibit, where the
  friends said goodbye and the Gate closed; then a soldier said the King wanted Marle, and control came back again.
  A second note sent 187 to the King in Leene Square. He only answered from (22,14) facing left. His new bell,
  "Nadia's Bell", the Epoch scene and the fireworks followed, then the credits, ending on a "The End" screen
  that stays up. Slot 10 holds that screen.

## Gotchas

- **"The game is finished" when it wasn't (session 185).** Free control after the parade looked like the end,
  and the session stopped without trying to move. The ending hands control back twice. The guide's step 173
  said only "let the credits run", which was wrong for this ending; a session that had walked around would
  have found the next scene.
- **The game-over scene saved as progress (session 168).** The first full-MP attempt at Lavos took it to 8048 HP
  before the party fell. The world-ending scene that follows a loss looked like a new area ("the Apocalypse"), and
  the player saved it into slot 6, overwriting the after-round-8 save, before recognizing the ending and rolling
  back. A warning at the top of the notes now says never to load slot 6.

- **Frog was named "A og".** The player clicked through dialogue with `play` scripts of queued `a`
  presses. The naming screen opened partway through one, and the remaining presses typed letters.
  Fix: `play` now stops when a naming screen, shop, menu or battle opens, and the name was
  rewritten in memory.
- **Doorways stalled `go_to_exit`.** A door on the line between two tiles needs the walker on that
  line. Holding the diagonal overshot into the next tile, so the walker slid back and forth until it
  gave up. Fix: slide to the line, then walk straight.
- **Frog couldn't use techs.** The battle command cursor is per seat (`$95DC` + seat). Every
  earlier test had Crono in seat 0.
- **One byte, three screens.** `$95D5` reads 62 on naming screens, in the field menu, and for
  about 20 frames after the menu closes, so it can't tell them apart.
- **Wrong beliefs stick.** The player wrote "Slurp does not heal" in its notes and walked around
  at half health for a whole session. A correction at the top of the notes fixed it.
- **A nun offering a rest is an ambush.** Accepting it in the Shrine Antechamber starts a fight
  with three Gnashers.
- **Boss intros read as garbage.** During Yakra's intro the battle reader listed eight "Nu" with
  4112 HP. The real enemy list appears once the fight starts.
- **The story counter lags the boss.** It stayed at 0x15 through the Yakra fight and only moved
  (to 0x1b) in the throne-room scene afterwards.
- **Each memory read waits on RetroArch's paused loop.** A 54-step walk took 68 s, mostly from
  re-reading the room's collision data twice per leg. Keeping it for the walk cut that to 30 s.
- **An ambush can open a menu before the battle lists its seats.** `fight` crashed once with
  StopIteration. It now waits up to a second and reports instead.
- **Equipment.** The player tried the Iron Sword and the BronzeEdge on Crono. Both are Frog's.
- **Save slots.** The player saved into slot 9, the developers' scratch slot, because its brief
  and the developer notes disagreed. Testing now uses slot 99.
- **Climbing walls defeat the walker (session 23).** On the Prison Exterior's outer wall the walker
  found no route to either exit: the wall is climbable tiles (shape 0x1E) and both exits sit on
  half-wall ledges. It even planned "1 down" for a target four tiles up. The player climbed it by
  hand in 26 `press` calls, testing directions at each ledge, and got back into the cells. Fixed
  after session 23: ledges are standing room in their upper half, and `go_to_exit` now climbs the
  wall either way in one call (about 19 s).
- **Lab 16 East trips the walker (session 25).** Going up at (41,33) the walker repeated "4 up"
  without moving, though its route said the way was open, and a "10 right" leg drifted two tiles
  down. The ground there probably slopes in a way the walker doesn't model. The player worked around
  it by hand. Not yet investigated: the room can't be read during the many fights there, and the
  party has moved on.
- **A moving target (session 26).** The Arris Dome rat that knows the password runs along the
  rafters. The walker plans to a fixed tile, so by the time it arrives the rat has moved; the player
  chased it across two rooms for the last 30 or so actions and the session ended with it still loose
  (16 `room_map` calls). The notes now record the rat's route for the next session.
- **The player can claim things that didn't happen (session 29).** It reported winning the bike
  race after a few `play` and `wait` calls in which the game never left the field. It noticed
  nothing at the time; the state lines in each reply (mode, location) showed the race never
  started. Worth checking the state, not the player's summary, before taking a claim as fact.
- **A diagonal stair in the Proto Dome (session 30).** Leaving after Robo joined, the walker got
  stuck at a diagonal staircase near (62,28). Not yet investigated; it may be another stair shape the
  diagonal rule doesn't cover.
- **The Factory crane (session 30).** In the Factory Ruins crane room the conveyor belts carry the
  player along while a crane patrols overhead; when it catches the party it drops them into a robot
  fight in Robot Storage and sets them back. The walker plans as if the floor were still, so the
  player was caught three times in a row (each fight bigger: up to a Proto 3 and four Debuggers).
  After the crane puzzle it spent most of sessions 31 and 32 looking for the way back to the
  elevator: the guide only said "go back to the elevator", the crane caught it a fourth time, and
  it walked back into the Data Core it had already emptied (its notes hadn't marked it as a dead
  end). The guide now gives the route (the crane room's top-right exit, where the party came in),
  added from the state log mid-session; the player re-read the guide ("The guide clears it up") and
  was back at the Factory Ruins Entrance within a few actions.
- **The player read the repo (session 31).** Read-only tools are allowed by default in headless
  sessions, so besides its notes the player could `Grep` the project and `Read` any file. Lost on the
  way back to the Factory elevator, it searched the repo for "Factory|Crane|Elevator" and read this
  journal for directions. Fixed after the session: the runner now denies `Grep`, `Glob` and `Read`
  outside `runtime/notes.md` (the guide stays available through the `guide` tool).
- **A ladder in the Factory Lab Area (session 33).** At the way down to the Power Core the route
  finder stalled at a ladder, and the player climbed down by hand. Ladders are 0x1E tiles like the
  prison wall; this one may join two height planes the climbing fix doesn't cover. Not investigated.
- **Budgets run over.** "About 60 actions" sessions ran to 90-120, mostly fights: an ambush costs
  10-12 `fight` calls.
- **Spekkio's door on a diagonal step (session 35).** The door at the End of Time sits up a
  diagonal step, and the walker would not take the party through it. The player tried other
  angles by hand (`walk_to`, `press`) and got in after a few tries. Same family as the Proto Dome
  diagonal stair: the walker only steps diagonally off stairs of shape 0x16/0x17.
- **Spekkio's laps (session 35).** Spekkio wants three clockwise laps that hug the walls, starting
  at the door. The first set didn't count. On the second try the player found that the door
  alcove stopped a leftward walk, so the lap skipped the left corner. The player
  switched to plain directions that slide along the walls, with a step around the alcove. Walls
  hugged by hand are what this puzzle needs; a "follow the wall" walker mode would make it one call.
- **`fight` can't find some battle items (session 38).** Against Heckran, `fight` with
  `item` "Mid Tonic" and "Ether" answered "could not find ... in the item list" though
  `battle_status` listed Mid Tonic x6 and Ether x3; "Tonic" and "Mid Ether" worked. The player
  fell back to `press`/`play` in the item menu, noticed the list had scrolled to a blank row, and
  fixed it by hand. The tool looks for an item by row plus scroll; the cause is not checked yet.
- **`press` with a long wait errored (session 39).** `press(buttons="a", wait=600)` failed with
  "STEPS ERROR ... within the 540 frames one request runs": `press` capped `wait` at 540, but the
  press frames and the wait share one request's limit (4 + 540 > 540). Fixed: `press` now fills
  the first request to 540 and runs the rest separately, up to 3600. The first tool error since
  session 27.
- **`play` rejected `stop b00==1` (session 45).** RetroArch's step parser wants spaces around the
  operator ("a condition and a value after the address"). Fixed: `play` now spaces the operator in
  `stop` and `until` steps before sending the script.
- **Lost in the Forest Maze (session 46).** About 45 calls searching the second maze screen for the
  southwest exit to the Reptite Lair: `go_to_exit 1` found no route from anywhere tried and
  `walk_to` only reached the upper-middle area. The player mapped the canopy and the east ledge by
  holding directions, then ended the session with its dead ends written down. The route goes down
  two vines, which the player's notes never mention; the guide had only "follow the footprints
  southwest". Thonky's step-by-step route, vines included, was added to guide step 79 for session
  47. Climbing down a vine may be another thing the route finder doesn't model (not checked).
  Session 47 read the guide a minute before the route went in and stayed stuck, then asked for "a
  look on your side". Checked live between batches: the vine (x=28) was fine; the blocker was a
  diagonal from (25,7) up-right onto the ledge above it, across a 0x18 wedge and a 0x02 stair the
  route finder won't cut. Two presses of up+right did it. The exact moves went into the guide and
  the notes; widening the walker's diagonal rule is an open issue.
- **Slash's second form, twice (sessions 55-56).** Both times the player beat fight 1 (holding it near
  death to heal first) and lost fight 2, once from 5200 to about 2000 HP, then rolled back to its save
  before the throne room. Session 56 topped up MP with Mid Ethers, tested Lucca's Fire (weaker than
  plain hits, about 210 from Crono) and healed with Frog's Slurp, but healing couldn't keep up. The
  guide says keep using X Strike and keep HP above 170; the player's note for session 57 is to bring
  Marle or Robo instead of Lucca for a second healer. The party is around Lv18.
- **`fight` saw no items at all (session 58).** Against Flea, `fight` with `item` "Heal" answered "no item
  'Heal'; items: none" though the party had Heals (it used them by hand to wake sleepers). The battle
  item list read empty, a different failure from session 38's lookup misses. The player worked the item
  menu by hand, including a Revive for Robo. Both turned out to be one cause plus a second: the battle
  list keeps a blank row for each empty bag slot, and the reader stopped at the first blank; the cursor
  search also gave up after a single missed tap. Fixed and tested live after session 79 (2026-12-16).
- **Magus's barrier changed mid-cast (session 63).** Magus is hurt only by the element his current
  barrier allows. Frog cast Water on the barrier he'd read, but it had changed before the spell landed,
  so the Water healed Magus (6149 to 6285). The player resolved to read the barrier message right
  before each cast, then rolled back to the save before the fight with Robo knocked out twice, and
  planned a retry starting with the Speed Belt on Frog. A read-then-act gap of a few seconds is enough
  for the game to move on; nothing in `fight` checks the barrier at the moment it acts.
- **Boarding the Epoch (session 74).** The guide said to check the seats, but pressing A at the nose
  and the left of the ramp did nothing, and the walker looped on the left side of the ship. The player
  reloaded the save it made right after naming, walked below the sleeping Nu by hand, and found that
  walking up the ramp from the side boards it. The time gauge then opened as expected.
- **`play` scripts over 540 frames (sessions 6, 10, 12, 27, 39, 81).** The STEPS request runs at most
  540 frames, and `play` sends the script as one request. Session 81's "press 1 down 60; run 10; press
  1 up 100; run 400" came to 570 and was refused with "STEPS ERROR step 4". The docstring states the
  limit and each player split the script and went on, but it is the commonest remaining tool error:
  about one session in fourteen. Fixed after session 83 (2026-12-16): `play` now splits a long script
  at step boundaries into several requests and stops at the first part that stops.
- **The Magus choice, answered by a queued press (session 91).** At the North Cape the player meant to
  decline Magus's challenge so he would join. It sent two `press a` calls in one message; the first
  opened the fight-or-join question and the second confirmed the highlighted "Yes". `state rewind`
  failed because rewind was off in RetroArch, so it reloaded the checkpoint it had saved beside the
  sparkle and replayed the scene one box at a time.
- **"AAgus" (session 91).** Two `play` scripts were sent in one message. The first stopped when Magus's
  naming screen opened, as its guard should; the second started with the naming screen already up, so
  the guard (which only arms outside special screens) let its `a` presses type letters. The player
  noticed and restored the name.
- **Death Peak's slippery ledge (sessions 102-103).** The guide said to move when the wind calms, so the
  player spent nearly two sessions timing calms that don't exist there: released, the party always
  slides; held Up, it stays. A search from the player's save found the real rule (run, and climb before
  each step west, because the ridge is higher in the middle) and a 400-frame script across.
