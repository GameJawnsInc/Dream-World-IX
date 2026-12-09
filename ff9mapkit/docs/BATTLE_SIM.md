# The fight simulator

`ff9mapkit battle-sim` fights a battle outside the game, a thousand times in a few seconds, and says what
usually happens: how often the party wins, how long it takes, how much HP and how many potions it costs.
It exists so a campaign's numbers can be tuned without hours of play. It reads the game's own tables and
battle scenes from your install and builds nothing.

**It has not been checked against the game yet.** The damage arithmetic is the engine's own, ported script
by script. How long animations take is an estimate. Until a recorded fight has been compared with a
simulated one, trust it for comparisons (this enemy against that one, this gear against that) more than for
absolute seconds.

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
left in the bag on arrival.

Optional settings:

| | |
|---|---|
| `tries`, `seed`, `policies` (top of the file) | defaults for the command's flags |
| `row = "back"` on a member | the back row |
| `back_attack = true` / `preemptive = true` on a fight | who starts with a full gauge |
| `[timing] battle_speed` | the game's own setting: `"slow"`, `"normal"` (default), `"fast"` |
| `[timing] mode` | `"queue"` = commands play one at a time (stock). `"together"` = Memoria `[Battle] Speed` 3 to 5 |
| `[timing] think`, `attack`, `skill`, `item`, `jump`, `enemy_attack`, `enemy_skill` | animation lengths in battle ticks (15 a second) |

`retune` takes the fighter's stat names: `max_hp`, `max_mp`, `level`, `speed`, `strength`, `magic`, `spirit`,
`phys_def`, `phys_evade`, `mag_def`, `mag_evade`, `exp`, `gil`; and per attack `power`, `rate`, `mp`, `weight`.

## The two players

A result always says which player produced it. They are fixed rule sets, not people.

- **careful**: revives a fallen ally at once, heals anyone under half HP with the smallest potion that does
  the job, puts Regen up when the enemies have enough HP left to make it pay, and otherwise uses whichever
  attack does the most damage for the time it takes (an attack that costs MP has to beat the best free one
  by a quarter).
- **careless**: attacks, and nothing else.

Both top up from the bag between fights in a run.

## What is exact, what is estimated, what is missing

| | |
|---|---|
| Exact | Damage, hit, dodge, critical and status-chance formulas for the scripts listed below; the level formulas; the turn gauge; how long statuses last and how often Regen and Poison tick; Jump's time in the air |
| Read from the enemy's script | How often an enemy uses each attack, when its script is the common "deck of attack slots" kind. The report says `GUESSED` when it is not and equal odds were used |
| Estimated | Animation lengths (`[timing]`), so seconds and the number of turns that fit in a fight. The order of an enemy's attacks: the game shuffles its deck and works through it, the simulator draws each turn independently with the same long-run odds, so streaks are slightly likelier here |
| Missing | Anything conditional in an enemy's script (the report lists those attacks under `NEVER USED HERE`), Trance commands, Confuse, Stop, Petrify, Silence, Doom, Reflect, Auto-Life, stealing, running away, and any script not in the list (the report lists each one it met under `NOT SIMULATED`; it had no effect) |

Ported damage scripts: plain weapon attack (1), enemy physical (8, 100), magic attack (9), healing magic
(10), status magic (11), drain (16), gravity (17), weapon-scaled skills (19, 20), Darkside (32), Lancer (39),
White Draw (41), Might (43), the Jump landing (48), potions (69), ethers (70), Phoenix Down (72), set-HP-by-level
(22), Minus Strike (29), White Wind (30), Power Break (34), good-status skills such as Reis's Wind (103),
Swallow-type removal (106), Iai Strike (108). `battle/sim/rules.py` holds the list.

Support abilities that are modelled: Accuracy+, Distract, MP Attack, the eight Killers, High Jump, Chemist,
Gamble Defence, Counter, Eye 4 Eye, Cover, Auto-Potion, Restore HP, High Tide, HP+10%, HP+20%, MP+10%,
Auto-Regen, Auto-Haste, and the status immunities (Antibody, Insomniac, Bright Eyes and so on).

## Checking it against the game

Owed. The plan: record a few fights with `battle-telemetry`, fight the same ones here with `--trace`, and
compare damage ranges (should match exactly) and seconds per turn (which sets the `[timing]` numbers).
