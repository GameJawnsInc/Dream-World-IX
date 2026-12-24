# A zone's fights, bosses, saves, shops and rests

Open this while the rooms are still rows in `zone.toml`, to settle which rooms fight, where a party rests and who the boss is; and
again to work out the numbers and build the boss. `balance/`, `artpass/`, `checks/` and `HG_ROOST/` are in
`studies/aerie-campaign`, and "BALANCE 4" is section 4 of its `BALANCE.md`. Only Highgale was worked out like this, as a New Game
of its own: a rule with no other source rests on that one case and a simulator (`ff9mapkit/docs/BATTLE_SIM.md`). Highgale has two
bosses: the Stormroc in the Roost (`020edae24`) and Commander Eisenhild in the Shrine (her arena `2992eb844`; her fight
`275b7021f`). Neither has been fought through yet by the party it is meant for, and no scene starts hers.

`ff9mapkit ...` below is `py -m ff9mapkit ...` run from `ff9mapkit/`; `tools/` and `studies/` scripts run from the repo
root. A "careful player" heals, guards and picks skills; a "careless" one only attacks (the simulator's two).

Contents: 1. Ask the owner. 2. Fights on the path. 3. Saves and rests. 4. Choosing the boss. 5. The seven sections. 6.
Targets. 7. Levels, gear, money, shops. 8. The simulator's limits. 9. The boss as one scene. 10. Highgale's figures.

## 1. Ask the owner

- **How hard**, for every zone: "actually challenging" was said of Highgale only (BALANCE 1).
- **Which battle speed to tune for.** It is the player's Memoria setting (`[Battle] Speed`), so the release notes must
  name it. Highgale took 5, commands play together: `[timing] mode = "together"` in the simulator, whose default is
  the other. Fight each finished boss in both. One command at a time, long spells hold everybody's turn: wins over the
  Stormroc fell from 92 in 100 to 30, and came back only to 54 when she cast less (BALANCE 7).
- **What a wipe does**: a Game Over, one second chance a battle, or waking in a safe room (`[deathrules]`,
  `ff9mapkit/docs/FORMAT.md`). A Game Over needs nothing built but a save beside every boss (BALANCE 1).
- **Then one question in each balance section**, the one that decides most, alone and with your recommendation. The
  rest are working numbers, not agreed ones: from BALANCE 2 to 6 every smaller question went unanswered. Say unasked
  what a party set straight to a level misses in stat growth, and whether the player can grind (BALANCE 2, 7).

## 2. Fights on the path

No random battle can start for 2,400 units of walking after a door or a fight. Then there is a roll every 960, and its
chance climbs (`EventEngine.ProcessEncount`; `balance/encounter_rate.py`; both distances are settings in the player's
Memoria.ini, at their usual values here). On average:

| Walked along the floor of one room | fights at `[encounter] freq` 64, stock's commonest | at 128 | at 255, the most |
|---|---|---|---|
| 3,200 units | 0.03 | 0.06 | 0.12 |
| 4,200 | 0.09 | 0.18 | 0.34 |
| 8,400: the same room, looked round | 0.64 | 0.99 | 1.34 |
| units walked for each fight | 7,900 | 6,000 | 4,600 |

- **Carry the zone on set fights at named spots.** They always happen, so levels and gil can be planned on them.
  Highgale's three fighting rooms give 0.8 random fights a crossing at the highest rate, where twelve had been counted
  on (BALANCE 4). Measured along the floor for this file it is 1.3, or 0.7 at the working rate of 128. Black Lantern
  Village's four rooms give 0.6 at the rates they have, 32 to 64.
- **Give each a row in the README's table under *Fights and rests***: a spot on open floor, a trigger across the whole
  way, the battle it copies, a flag. (Highgale's are in BALANCE 4; its README's *Battles* is out of date.) A room gets 8
  flags, and the Roost's eight fights and two scenes need ten: raise `flags_per_room` before the first room is wired, for
  it is one number for the zone and changing it later moves every later room's flags. After that take the extra ones from
  the shared flags.
- **Play one or two before promising more**: none of Highgale's eighteen is built. The parts have been played: a scene
  with a `battle` step, a trigger on the floor (at most 8 a room, talk scenes counted), a `[behavior]` unit with `battle`
  and `after`.
- **The boss's trigger comes after the room's other fights.** The Roost's scene runs from the door into the Stormroc,
  so its four planned fights (7,200 XP, one level) have no place. If a scene swallows a fight, recount XP and gil.
- **Random battles are for rooms walked again.** Highgale's working number is `freq` 128, stopped by
  `requires_flag_clear` when the boss falls (BALANCE 4; the switch is built and not played yet).

## 3. Saves and rests

- **A save no more than one door from every boss, and no fight between them on any visit.** `py tools/zone.py check` warns
  when the nearest is further, and notes one that lies behind the boss. It does not see a fight in between: walk each
  visit on the doors yourself. The village's last save is three doors from its boss; Highgale's first plan had five to
  each of two, and one room between them can serve both (BALANCE 1).
- **Start the boss a few steps into the room, not at the door.** The game also saves by itself on entering a room, and
  Continue after a Game Over loads that, with the HP, MP and bag the party walked in with (`EventEngine.StartEvents`,
  `TitleUI.LoadAutosave`; read, not tried). If the fight starts at once, a worn-out party cannot walk out to rest.
- **A free full rest in a hub (`[[bed]]`, not played yet), a paid half rest at the boss's door (a Tent; two make a full
  one, and Highgale's bosses are tuned for two: 81 wins in 100, 58 with one).** Tune the boss for a rested party: on half
  MP Highgale's two fell from 90 to 66 and from 81 to 46 wins in 100 (BALANCE 5).
- **Mark saves, beds, counters and fight spots in the ground plans the day they are decided.** The Windpipe's save was
  proposed on 2026-12-09, the room was painted from 2026-12-11, and its plan still has no spot for it.
- **Keep the talk before a boss short: every loss plays it again.** Highgale's last boss has 27 windows before her
  (`story.toml`, S20 and S21); BALANCE 6 asks for few. A long talk goes one room earlier, behind its own flag; or it ends
  by loading its room again, so that the game's own save stands after it (then give the player a moment to use a Tent
  first).
- **Say which save, bed and shop still work in each later state.** Highgale's S18 shuts a forge that BALANCE 6 needs. A later
  state does not take over its base room's `save`: say it again in its row. The check counts a save that is there at any one of
  the beats in the boss's room, and says so when another of them has none: the plan does not say which beat is the fight, so look
  yourself.

## 4. Choosing the boss

1. **A body in both places.** About 30 monster models exist for the field (`ff9mapkit models --field -g MON`; by name,
   `ff9mapkit archetypes`). The village's boss was a Prison Cage in its room and Gizamaluke in battle, and the owner
   noticed on the first playthrough (`studies/village-cave-campaign/HANDOFF.md`, note 3).
2. **Beatable by the party that arrives.** No New Game party could beat that Gizamaluke, so the repairs to what follows
   the win were first checked on a copy of the room with another battle. A Prison Cage that a level-1 Zidane beats, won in
   the real room, is on a branch that was never merged (`d72acda67`) and is what the game holds now: build on that one,
   and do not deploy HM_LAIR or HM_WARDEN from master.
3. **A stock fight you have read** (`ff9mapkit battle-scene <donor>`, `battle-ai <donor>`): a copy keeps all you do not
   change. Beatrix's third fight (`AC_E077`) closes itself as a win at 10,000 HP left or after her tenth turn, both times
   with the party on 1 HP, and its opening sends the game to field 1225, Alexandria Castle, afterwards: a won copy leaves
   the zone. Look for `RunBattleCode(37` in `battle-ai` before copying a story fight (`275b7021f` takes all of it out).
   The Prison Cage's (`EF_E007`) is built round a captive. A Griffin heals once when nearly beaten; a Zuu can swallow its
   attacker. The Stormroc, a copied Griffin, keeps its drops: her file sets no `drop`.
4. **Copied and retuned, nobody added** (`battle-import --fork-scene`, a formation the stock battle already has, with
   `--ship-as`, `--id` from the zone's block and `--name`: the header of `HG_STORMROC/battle.toml` has a whole line). For
   a level-22 pair everything under level 15 was no fight and two level-19 Mistodons a wall (BALANCE, *A first look*).

## 5. The seven sections

Work out the balance in this order in the zone's own BALANCE.md, each section agreed before the next, its script and
output kept beside it (as in `balance/`). First list what the kit can set and the stock game's figures for that
moment: so Highgale found that a starting level could not be set yet (`375b5dfb0`). `ff9mapkit battle-sim <file>.toml`
plays single fights and a row of them. Purses, shops and levels gained on the way need a script: copy the shape of
`section6_economy.py`, whose `the_campaign()` is the zone as a list of steps.

| Section, and what it decides | The question for the owner | What it leaves behind |
|---|---|---|
| 1. The frame: length, number and kind of fights, levels at the start, each boss and the end | the right size? | targets for every later section |
| 2. The party at the start: level, gear, known skills, bag, gil | a lean start or a veteran one? | one loadout, and what each change to it is worth |
| 3. The level on reaching each beat | do story fights pay XP? | XP and AP for every fight |
| 4. The path: each fight's stock battle, numbers, order, pay | set, random, or both? | each fight's cost alone, and a room's in a row |
| 5. Bosses and story fights, each for one named party: level, gear, bag, HP and MP at the door | the right size, or harder? | rows for less gear, more gear, a fuller bag, half MP |
| 6. Shops, rests, money: every price, and what is not sold | sized for a starting bag or a full one? | the purse at each landmark, for several shoppers |
| 7. The whole zone walked, timed, XP counted, in both battle modes | agreed as checked? | the zone on a page, the working numbers, what is left to build |

**Take one thing away at a time, in section 5.** Fight the finished boss without each skill and support ability in
turn, and with each thing you mean to sell. Highgale found only in section 7 that one healing skill carried both
bosses: 96 and 80 wins in 100 with Reis's Wind, 47 and 16 without. Have somebody near the start tell the player (no
text does yet). Keep what wins alone off every shelf and out of every drop: armor that halves the boss's element (100
wins in 100), a sword that heals its owner (74 for a careless player), Auto-Potion (BALANCE 2, 6).

## 6. Targets

Working numbers for a hard zone (BALANCE 1 and 4). For a gentler one start from Highgale's first proposal: a fifth of
one character's HP a fight, and a boss that a careful player simply wins.

| | Careful player | Careless player, who only attacks |
|---|---|---|
| An ordinary fight; for a small party without a healer, one where nothing hits everyone, disables or removes a character | a quarter to a third of one character's HP, 2 to 3 turns each | wins it, at a higher cost |
| The fights between two rests | arrives with 1 or 2 Hi-Potions left | without potions, falls within 4 or 5 fights |
| A boss | wins 8 in 10, 10 to 14 turns each, one character falls about once | loses more than 8 in 10 |

## 7. Levels, gear, money, shops

- **XP to give** is party size x (the last level's XP total - the first's), and 8 percent more so that levels come
  early. Let story fights pay XP, which stock bosses do not: a level then comes whatever was skipped (BALANCE 3).
- **Start each character one step behind the first shop, and sell one step a shop**: one shop before the path, one
  after a boss has paid, potions and Tents at the save (BALANCE 6). Set shelves and enemy defense together: damage
  goes with attack minus defense, and one step of spear did what two levels do (BALANCE 2, 3).
- **Set gil by walking the zone with one purse and several shoppers.** The poorest must afford the step the next
  stretch is tuned for: the Stormroc's pay went from 1,500 to 3,000 for that (BALANCE 6).
- **Expect a full bag at the boss** (99 and 98 wins in 100). A far tighter purse did not prevent it (BALANCE 6, 7).
- **Decide early whether the zone gets its own mod folder.** Prices, item stats, `[start_inventory]`, `[[equipment]]`,
  `[[learn]]` and `[deathrules]` reach everything in the folder; what `[[on_entry]]` gives (levels, skills, gear, items,
  gil) does not.
- **Wire levels, skills, gear and bag into the first room before the first boss**, and count what a New Game brings: its
  500 gil, its bag, and the old gear that the new one sends into the bag sell for more than a lean purse holds. Highgale's
  first room (`HG_LIFT`) fills up to the planned amounts (`top_up`) and takes the rest out (`remove_items`).

## 8. The simulator's limits

- **A skill nobody has timed runs on a guess of 6 seconds.** Highgale's four took 4.0 to 9.8 once timed, and its last
  boss went from 81 wins to 73 and back to the owner (BALANCE 7). Time first what a boss leans on
  (`balance/bench/regen_check.py`). Of weapon swings only Freya's and Steiner's are timed.
- **So does the boss**: an enemy attack nobody has timed runs on 3.8 seconds for a blow and 8.3 for a spell. Eisenhild had
  been agreed on such guesses; once built and timed, 79 wins in 100 became 46, and her speed went from 30 to 24
  (`275b7021f`, `28060873f`; her figures below are from before). Time the boss's own attacks on a harmless copy, and give
  them to the simulator (`ticks`, `hit_ticks`), before the owner agrees a number.
- **Its careful player heals with potions and Regen only**: no Cure, no Life, no Ether (`choose` in
  `ff9mapkit/ff9mapkit/battle/sim/policy.py`; tried with Garnet for this file). Teach it before tuning for a healer.
- **Read the lines under every table.** GUESSED is equal odds; `battle-ai` often shows the real ones (soldiers cast
  Blizzara one turn in three). What stands under NEVER USED HERE or NOT SIMULATED did nothing.
- It has no drops, stealing, running away or Trance commands, and lacks some statuses. Phases, the Breaks and one
  command at a time have no recording beside them (BATTLE_SIM.md).
- At 200 tries less than 10 points is noise (BALANCE 2). Highgale ran 600 for the number it asked the owner to agree.

## 9. The boss as one scene, its arena, its test copies

- **Approach, talk, fight and aftermath are one `[[cutscene]]` with a `battle` step.** Copy the steps of
  `HG_ROOST/hg_roost.field.toml` and not its start: that scene has no `trigger` and runs as the party comes in. Give
  yours `trigger = { zone = [four corners] }` a few steps inside, as S05 has in `HG_FLAGSTAIR/hg_flagstair.field.toml`.
  Coming back from a battle is not entering the room, so a separate scene for the win waits for the next visit unless it
  has `after_battle = true`. Marks and steps: writing-ff9-zone-stories, `references/scenes-in-rooms.md`.
- **The win sets the story flag.** A behavior's `after` writes it as the battle returns; a scene's `set_flags` only when
  the scene ends, so put a `set_flag` step right after the `battle` step. Nobody may flee (`can_escape = false`). The
  village first set it further on, and its boss could be fought twice (`dd4005138`).
- **The trigger lies across the whole way in, control is held from the first step, and a press on the boss does
  nothing** (the village's HANDOFF.md, note 2). A branch not on master has all that and the boss theme (`3a3caafd3`).
- **Bake the battle map from the room, after its last art pass.** All three bosses so far have one, and two fell
  behind their rooms: the Stormroc's was baked on 2026-12-13 and again on 12-21 (`363c8f4d0`). In the plan, keep bare
  floor where the party stands. How: authoring-ff9-battles, `references/battle-backgrounds.md`.
- **Size and turn it as the game does.** People keep their field size. The ground grows until the floor is about 3,500
  from its middle to its edge, 5,800 at most (2.7 times the room for Eisenhild); what people use grows 1.5 times. Turn
  the map to the fight's own camera, which one deploy shows: her first was made for a view from behind the party, and
  the game showed posts and an empty sky (README, *Commander Eisenhild's arena*).
- **Look round it** at eye level (`artpass/battle_look.py`), then for holes and missing backs in the built map
  (`artpass/battle_holes.py`), then in the game (`checks/look_arena.py`). Found: sky through the cliffs' feet, cloth
  gone from one side, black patches (`16c41592e`), copied opening cameras that show mostly sky (`e7bc0b7d2`).
- **Keep three copies to deploy.** `py studies/aerie-campaign/checks/_fight_copy.py harmless|weak|real` does it for the
  Stormroc only (it needs `out/stormroc_battle/project`, which `artpass/stormroc_arena.py` makes): write one like it for
  your boss. Harmless is for looking at the arena, weak (60 HP) for playing the win and what follows, real for seeing it
  start as agreed; put the real one back each time. A new scene id or BattlePatch line needs the game started again.

## 10. Highgale's figures

Work these out again for any party but Freya and Steiner, two characters without a healer: levels 22, 24 and 26; 2,500
gil and a Tent at 400; bosses of 8,500 and 14,000 HP; every win rate above; what a gear step (50 wins in 100), a
second Tent (23) and a level (4 to 16) are worth; that potion prices and gil set the difficulty; that Reis's Wind and
a spear skill from the back row carry the long fights; 18 minutes for 21 fights, openings and victories not counted.
