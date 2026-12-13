# The fight simulator

`ff9mapkit battle-sim` fights a battle outside the game a thousand times (about 15 seconds for each player
policy), and says what usually happens: how often the party wins, how long it takes, how much HP and how many potions it costs.
It exists so a campaign's numbers can be tuned without hours of play. It reads the game's own tables and
battle scenes from your install and builds nothing.

**Checked against the running game on 2026-12-09** (see *Checking it against the game* below). Across three
runs, all 123 recorded changes in HP were amounts the simulator can produce, the turn gauge ran at exactly the
rate the simulator uses, and seven played fights all came out as ordinary results for it. The lengths it uses
for a weapon swing, a Jump, a Potion and eleven enemy attacks were measured there. A fourth run recorded Regen
(its tick, amount and length are the simulator's, to within a tick) and timed four of the party's skills. What is still an estimate or
missing is listed below, and every report repeats it.

## Run it

Write a scenario file:

```toml
label = "The Flag Stair"

[bag]
Potion = 10
"Hi-Potion" = 5
"Phoenix Down" = 3

[[party]]
who = "freya"
level = 22
equipment = { weapon = "MythrilSpear", head = "IronHelm", wrist = "MythrilGloves", body = "ChainMail" }
abilities = ["High Tide"]                  # support abilities switched on (checked against her magic stones)
moves = ["Attack", "Jump", "Lancer", "Reis's Wind"]

[[party]]
who = "steiner"
level = 22
equipment = { weapon = "MythrilSword" }

[[fight]]
scene = "FR_R005"                          # a stock battle scene: see `ff9mapkit battle-scene FR_R005`
formation = 0                              # leave out to draw one by the scene's own odds on every try

[fight.retune.Griffin]                     # proposed numbers, fought before anything is built
max_hp = 1800
level = 20
attacks = { 0 = { power = 33 } }           # attack index as `battle-scene` lists it
```

```
py -m ff9mapkit battle-sim flag-stair.toml
py -m ff9mapkit battle-sim flag-stair.toml --tries 5000 --seed 7
py -m ff9mapkit battle-sim flag-stair.toml --policy careful
py -m ff9mapkit battle-sim flag-stair.toml --trace        # one fight, blow by blow
```

With several `[[fight]]` tables it also plays them **in a row** with one party and one bag, the way a walk
between two rest points goes, and says how many tries were still standing after each fight and what was
left in the bag on arrival. That run uses half the tries of the single fights.

Optional settings:

| | |
|---|---|
| `tries`, `seed`, `policies` (top of the file) | defaults for the command's flags |
| `row = "front"` / `"back"` on a member | default: the row the game itself starts that character in (`CharacterParameters.csv`). **Freya, Vivi and Garnet start in the back row**, which halves their short-weapon blows and the physical blows aimed at them |
| `back_attack = true` / `preemptive = true` on a fight | who starts with a full gauge |
| `[timing] battle_speed` | the game's own setting: `"slow"`, `"normal"` (default), `"fast"`. The gauge fills at Memoria's default `[Battle] ATBSpeedFactor` of 4.0; on an install set to another factor every gauge fills faster or slower than the simulator's |
| `[timing] mode` | `"queue"` = commands play one at a time (stock). `"together"` = Memoria `[Battle] Speed` 3 to 5 |
| `[timing] attack`, `skill`, `item`, `jump`, `landing`, `enemy_attack`, `enemy_skill` | the whole length of each kind of action, in battle ticks (15 a second); each has a `..._hit` (when in it the blow lands). `think` = how long a player takes to choose. An enemy attack that was timed in the game uses its own measured length instead (`fight.MEASURED`) |

`retune` takes the fighter's stat names: `max_hp`, `max_mp`, `level`, `speed`, `strength`, `magic`, `spirit`,
`phys_def`, `phys_evade`, `mag_def`, `mag_evade`, `exp`, `gil`; and per attack `power`, `rate`, `mp`, `weight`,
and `ticks` / `hit_ticks` (that attack's own animation length).

`reactions` on a retuned enemy sets how it **answers being hit**, on top of its ordinary turns. Each entry
names an attack and when it is used:

| | |
|---|---|
| `attack` | the attack's index, as `battle-scene` lists it |
| `hp_share` | only when it is hit under this share of its HP |
| `chance` | only this often when hit (0.25 = one time in four) |
| `mp` | only with this much MP |
| `once` | once a fight. Default: yes for a plain `hp_share` answer, no for a roll |
| `at` | `"attacker"` = on whoever hit it; left out = the attack's own target |
| `spare_last` | with `at = "attacker"`: never on the last party member standing |

```toml
[fight.retune.Griffin]
reactions = [{ attack = 3, hp_share = 0.5, mp = 14 }]      # White Wind at half HP instead of an eighth
# reactions = []                                           # or none at all
```

Left out, an enemy keeps the answers read from its own script. Two stock ones, both seen in the game: a
Griffin heals itself with White Wind the first time it is hit under an eighth of its HP; a Zuu answers one hit
in eight with White Wind and about one in five with Swallow, which takes whoever hit it out of the fight.

`phases` gives a retuned enemy **other attacks to draw from while its HP is low**: a boss that changes under
half. Each entry is a share of its HP and the attacks it uses under it, with their odds. Under two lines at
once, the lower one counts.

```toml
[fight.retune.Griffin]
phases = [{ hp_share = 0.5, attacks = { 0 = 1, 2 = 2 } }]   # under half: Tail one time in three, Aera two
```

In the game this is a branch written into the enemy's script (`[[scene.ai_insert]]`, or `[[scene.ai_phase]]`
for the plain case of one attack above the line and one below). The simulator does not read such a branch from
a stock script; it only plays the ones a retune gives it.

## The two players

A result always says which player produced it. They are fixed rule sets, not people.

- **careful**: revives a fallen ally at once, heals anyone under half HP with the smallest potion that does
  the job, takes a bad status off an ally with the plainest item in the bag that does it (Eye Drops before a
  Remedy), puts Regen up when the enemies have enough HP left to make it pay, uses a Break (Armour, Power,
  Mental, Magic) once on an enemy when that cuts what the enemy is expected to deal by a tenth or more, counting
  the turn it costs and its chance to miss, and otherwise uses whichever
  attack does the most damage for the time it takes (an attack that costs MP has to beat the best free one
  by a quarter).
- **careless**: attacks, and nothing else.

Both top up from the bag between fights in a run, and both use a cure item there on a status the battle left
behind. The bag can hold `Potion`, `Hi-Potion`, `Ether`, `Phoenix Down`, `Eye Drops`, `Antidote`, `Echo Screen`
and `Remedy`.

**Statuses that outlast a fight.** As in the game, Blind, Silence, Venom, Petrify, Zombie, Virus and Trouble are
still on a character in the next fight of a run unless an item took them off. Everything else ends with the
fight.

## What is exact, what is estimated, what is missing

| | |
|---|---|
| Exact, and seen to match the game | Damage for a weapon swing, the Jump landing, an enemy's blow, an enemy's spell, a Potion and White Wind, with rows and elements; the level formulas (level, HP, MP, magic stones); the turn gauge's rate; a Jump's time in the air; Regen (a tick is a sixteenth of maximum HP; the time between ticks and how long it lasts, for two characters of different spirit) |
| Exact by the engine's source, not yet seen in a recording | The other scripts listed below; hit, dodge and critical chances; how long the other statuses last and how often Poison ticks (Regen, which runs on the same two rules, has been seen) |
| Read from the enemy's script | How often an enemy uses each attack, when its script is the common "deck of attack slots" kind (the report says `GUESSED` when it is not and equal odds were used). How it answers being hit, when that follows one of the two stock shapes: under a share of its HP, or on a roll (the report says `SIMPLIFIED` when the script has a further condition that was not read) |
| Measured in the game | A weapon swing (Steiner 35 ticks, Freya 55), a Jump (take-off 37, then the countdown, then a 49-tick landing whose blow comes 9 in: about 15 seconds in all for a level-22 Freya), a Potion (97), and these enemy attacks: Slash 41, Tail 63, Claws 64, Blizzara 83, Fira 111, Aero 139, Aera 170. Spells are long: an Aera holds the stage for 11 seconds. Four of the party's skills: Reis's Wind 133 (it lands 107 in), Lancer 62, Armour Break 147, Minus Strike 60 (three, three, two and one recorded uses: few) |
| Estimated | How long a player's other skills and spells take (6 seconds, 90 ticks; the four that were recorded ran from 4 to 10); an enemy attack with no measurement uses the middle of those that have one; how long a player takes to choose. The order of an enemy's attacks: the game shuffles its deck and works through it, the simulator draws each turn independently with the same long-run odds, so streaks are slightly likelier here |
| Missing | Any other condition in an enemy's script (the report lists those attacks under `NEVER USED HERE`), Trance commands, Confuse, Stop, Petrify, Silence, Doom, Reflect, Auto-Life, stealing, running away, and any script not in the list (the report lists each one it met under `NOT SIMULATED`; it had no effect) |

Ported damage scripts: plain weapon attack (1), the Blood Sword's draining blow (6), enemy physical (8, 100),
magic attack (9), healing magic
(10), status magic (11), drain (16), gravity (17), weapon-scaled skills (19, 20), Darkside (32), Lancer (39),
White Draw (41), Might (43), the Jump landing (48), potions (69), ethers (70), Phoenix Down (72), the items
that cure a status (73: Eye Drops, Antidote, Echo Screen, Remedy), set-HP-by-level
(22), Minus Strike (29), White Wind (30), the four Breaks (Armour 33, Power 34, Mental 35, Magic 36),
good-status skills such as Reis's Wind (103),
Swallow-type removal (106), Iai Strike (108). `battle/sim/rules.py` holds the list.

Support abilities that are modelled: Accuracy+, Distract, MP Attack, the eight Killers, High Jump, Chemist,
Gamble Defence, Counter, Eye 4 Eye, Cover, Auto-Potion, Restore HP, High Tide, HP+10%, HP+20%, MP+10%,
Auto-Regen, Auto-Haste, and the status immunities (Antibody, Insomniac, Bright Eyes and so on).

## Checking it against the game

Done on 2026-12-09 with the test harness, in three runs (`studies/aerie-campaign/balance/bench/`; the output
is kept in `studies/aerie-campaign/balance/evidence/`):

- `level_check.py` plays stock battles in the running game (a Griffin, a Zuu, three Alexandrian soldiers) and
  writes down every published frame of each: every unit's HP, turn gauge, animation, row and statuses.
- `compare_tape.py` reads those recordings. For every change in HP it asks the simulator's own formula for
  every amount it can produce for that attacker, attack and target, and checks the recorded amount is among
  them. It times each action from the gauges.
- `sim_as_played.py` fights the same fights in the simulator, the same way, and lays the results side by side.

What it found, and what changed because of it:

| | |
|---|---|
| Damage | 123 of 123 recorded changes in HP were producible, once the party stood where the game puts them: **Freya starts in the back row** |
| The turn gauge | 40 a tick, 15.00 ticks a second, over 106 fills: as modelled |
| Animation lengths | the first guesses were far too short for spells, potions and the Jump; all replaced by the measured ones above |
| An enemy's answers | a Griffin healed itself the first time it was hit under an eighth of its HP, and a Zuu swallowed Steiner out of a fight. The simulator had listed both attacks as never used; it now reads both kinds of answer from the script |
| Attacks an enemy never picks | scripted events in a scene's attack list (Escape, Death) were being drawn as turns when the script was not understood; they are left out now |

The seven fights, played once each in the game and 800 times here, both sides attacking only unless marked:

| Fight | HP at the start (Freya / Steiner) | In the game | Simulator |
|---|---|---|---|
| Griffin | 982 / 1,134 | lost | wins 19%, 147 s |
| Zuu | 982 / 1,134 | won at 68 s | wins 99%, 75 s (8 in 10 between 47 and 124) |
| Zuu | 982 / 1,134 | won at 62 s | the same |
| Three soldiers | 553 / 1,064 | lost at 92 s | wins 30%, 110 s (87 to 136) |
| Zuu, Jump and Potion | 811 / 1,035 | won at 40 s | wins 100%, 43 s (37 to 64) |
| Three soldiers, Jump and Potion | 811 / 903 | won at 142 s | wins 95%, 139 s (116 to 145) |
| Griffin, Jump and Potion | 685 / 93 | lost at 85 s | wins 17%, 100 s (53 to 143) |

One played fight is one draw, so this does not test the win rates themselves. It shows that nothing the game
did was a surprise to the simulator.

**What the check did not cover.** It ran on an install set to Memoria's `[Battle] Speed = 5` (commands play
together), so the stock one-at-a-time mode's lengths are the same measured animations in a queue, not a
recording of that mode. No player skill or spell was used (the two have none in the stock starting gear), no
status was inflicted, and nobody was revived.

**The fourth run: Regen and the party's skills** (`regen_check.py` on `regen_bench.field.toml`, read by
`regen_tape.py`; the output is `evidence/regen-check.txt`). The bench room puts gear on the pair with
`[[on_entry]] equip` so that they have Reis's Wind, Lancer, Armour Break and Minus Strike. Freya cast Reis's
Wind and both defended for two and a half minutes, so the only rises in HP were Regen's.

| | In the game | In the simulator |
|---|---|---|
| A tick's amount | 61 HP on Freya (982), 70 on Steiner (1,134): a sixteenth of maximum HP, on every one of 22 ticks (less only where it filled the character up) | the same |
| Between two ticks, Freya (spirit 26) | 137 ticks (9.1 s), 9 gaps | 136 |
| Between two ticks, Steiner (spirit 24) | 145 ticks (9.7 s), 6 gaps | 144 |
| How long it lasts, Freya | 937 ticks (62.5 s), twice | 936 |
| How long it lasts, Steiner | 865 and 867 ticks (57.7 s) | 864 |
| The first tick after it comes on | one tick's time: 138 and 146 | 136 and 144 |

The game is one tick late each time because it acts on the pass after a countdown runs out. Nothing was
skipped: a tick that fell due at full HP showed no rise (two of Steiner's), and one fell due while he was in
the middle of a command and paid all the same. Regen ended with the fight when the fight was won first.

The skills were timed as the earlier actions were (from the command going busy to the gauge starting again).
The simulator had every skill at 90 ticks; the four recorded ones now carry their own lengths
(`fight.MEASURED_SKILLS`), and a skill that was not recorded still uses 90. Armour Break's landing cannot be seen
on a recording (it changes a defence, not HP), so the moment it lands is an estimate.

To repeat it after a change to the formulas (maintainers, in a source checkout): deploy the bench room
(`ff9mapkit deploy studies/aerie-campaign/balance/bench/level_bench.field.toml --id 30975 --apply`), run
`level_check.py` through `tools/play.py`, then `compare_tape.py <run folder>`. It needs the game and the
harness engine.
