# Highgale Heights: the balance numbers

The numbers for the campaign's fights, levels, gear and shops, agreed with the owner one section at a time.
The plan they belong to is [`README.md`](README.md). Nothing here is built into a room or a battle until the
owner says a section is agreed and asks for it.

**Status.** What the kit can set, and the stock game's own figures, are written down (the two sections below).
Section 1's size is agreed (2026-12-09). The owner wants the campaign actually challenging, and tuned with a
fight simulator instead of hours of play: kit additions are made as the sections need them (*Kit additions*
below). The simulator is built and has given a first look at where a level-22 pair stands; it has not been
checked against the game yet. Sections 2 to 7 are not opened yet.

| # | Section | State |
|---|---|---|
| 1 | The frame: length, how hard, levels gained | **size and levels agreed**; the harder targets and the wipe rule wait for the owner |
| 2 | Freya and Steiner at the start | not opened |
| 3 | The level curve by story beat | not opened |
| 4 | The random encounters, zone by zone | not opened |
| 5 | The two bosses | not opened |
| 6 | The two shops and the rest points | not opened |
| 7 | A check of the whole | not opened |

Every number below is marked with whether the kit can set it today:
**yes** (played in the game), **built** (the kit writes it, nobody has played it yet), or **no** (not supported; the
nearest thing is named).

---

## What the kit can set

"Played" means someone saw it work in the running game. Where it was played is in the last column.

### The party

| What | Can the kit set it? | How, and where it was played |
|---|---|---|
| Who is in the party | **yes** | `[party]` on the first room: remove Zidane, add Freya and Steiner. Played for this campaign (README, *Checks* item 1). |
| Who you walk as, per room | **yes** | `[player] model` per room. Played for this campaign. |
| Starting equipment, every slot | **yes** | `[[equipment]]` on the first room, one block per character; a slot left out starts empty. Played: a New Game party with Steiner in authored gear. |
| Starting items | **yes** | `[start_inventory]` on the first room: the whole starting bag. Played. |
| Starting gil | **yes** | A once-only gift on entering the first room (`[[on_entry]] gil`). The same "give gil" command chests and events use, played many times. |
| **Starting level** | **built** (added 2026-12-09) | `[[on_entry]] levels = { freya = 22, steiner = 22 }` on the first room, once only, beside the starting gil. It sends the engine's own "set this character's level" command, which sets experience to exactly that level's threshold and rebuilds strength, speed, HP, MP and magic stones for it, then fills HP and MP. The bytes are tested; **it has never been run in the game**, and every level number in this file depends on that one check passing. |
| Abilities already learned | **built** | `[[learn]]` rewrites a character's ability list with new costs; a cost of 0 means "known from the start". Played on a custom character's list. Freya's and Steiner's own lists use the same file and loader, not yet played. |
| AP partly earned toward an ability | **no** | Nearest: lower that ability's cost with `[[learn]]`, so less is left to earn. |
| Which learned abilities start switched on | **no** | The player switches them on in the menu. The party has the magic stones to do it at once. |
| A character's base stats (speed, strength, magic, spirit, magic stones) | **yes** | `[[character]]`. Played (a retuned Vivi at New Game). Not planned here: Freya and Steiner keep their own. |
| The XP needed per level, and HP/MP per level | **built** | `[[leveling]]` rewrites the whole 99-level table. Built and checked against the game's file; not played. |
| A level cap | **no** | Nearest: make the levels past a chosen one cost far more XP with `[[leveling]]`, or simply give only as much XP as the plan wants. |

### The enemies

| What | Can the kit set it? | How, and where it was played |
|---|---|---|
| An enemy's HP, level, the four stats, defences, element weaknesses, status immunities | **yes** | A copy of a stock battle with `[[scene.enemy]]` edits, or by enemy name with `[[battle_enemy]]`. Played: HP, physical defence, a starting status and the AP reward on a retuned Goblin. Level, the four stats, XP and gil ride the same edit and are checked by reading the built file back; element weaknesses were checked that way too, not yet with a spell in the game. |
| XP, gil, AP per fight | **yes** | Same place. AP is per formation and every character gets all of it. XP is shared: with two characters each gets half of what the enemies are worth. Gil is not shared. |
| Drops and steals, and their chances | **yes** | Same place (`drop_rates` by enemy name). Played: a guaranteed drop. |
| What an attack does: power, element, the status it adds | **yes** | `[[battle_patch.attack]]` or `[[battle_attack]]` by name. Played. |
| Which attack an enemy picks, and phases | **yes** | `[[scene.ai_phase]]`: "below half HP, use this attack instead". Played as a boss that changes below half HP. Anything richer is hand-written enemy script (`[[scene.ai_function]]`, `[[scene.ai_insert]]`): played, but slow to write. |
| How many enemies in a formation | **yes, with a limit** | `monster_count`, up to the engine's four. Adding more enemies than the stock battle's script expects can break it, so the safe way is to pick a stock battle that already has the formation wanted. |
| A recoloured enemy | **yes** | `[[scene.enemy]] skin` (a new colour on the same model). Played. Needs a restart of the game. |
| A new enemy model | out of scope | Stock monsters stand in. |
| Battle music per battle | **yes** | `[[battle_bgm]]`. |
| A boss that cannot die until its script says so | **no, by default** | The engine setting that allows it is off on this install. Nearest: give the boss spare HP and end the fight from its script. |

### The rooms

| What | Can the kit set it? | How, and where it was played |
|---|---|---|
| Which battle a room's random encounters use, and how often | **yes** | `[encounter] scene` and `freq` (0 to 255). Played; Black Lantern Village uses 32, 48 and 64. A room can name one battle or a pool of exactly four. |
| Different random encounters after a story flag (the hunter scouts) | **no** | `[encounter]` has no "only after this flag" switch. Nearest, and all played: scouts as **visible soldiers on the path** who start a fight when they reach you (`[behavior]` with a `battle` action, as the Root Warden does) and who exist only while a flag is set. |
| A fixed fight started by a scene | **yes** | `[behavior]` `battle` action with what happens after. Played (Black Lantern's boss). |
| A shop's stock | **yes** | `[[shop]]` and a shopkeeper with `opens_shop`. Played, with a real purchase. |
| Prices | **yes** | `[[item]] price` and `sell`. The same table edit as weapon power, which was played. Needs a restart of the game. |
| What a weapon or armour does (attack, defence, element, stat bonus, the abilities it teaches, who can wear it) | **yes** | `[[weapon]]`, `[[armor]]`, `[[equip_bonus]]`, `[[item]] teaches` / `equippable_by`. All played. An item can only teach an ability the wearer's own list already has. |
| A new name and description for a stock item (a Burmecian name for a spear) | **yes** | `[[item_text]]`. Played. It renames the item everywhere in the game. |
| A brand-new item | **no** | The game has 255 item slots, all used. Nearest: retune and rename a stock item the campaign does not otherwise use. |
| Better stock later in the story | **yes, by composition** | Two shops with different stock and two versions of the shopkeeper, each present for one story state. Both parts played; the pair not yet. |
| A save moogle, with a Tent option | **yes** | `[[savepoint]]`, `tent = true`: a Tent restores half of maximum HP and MP to the living, as in the stock game. Played. |
| A free full rest (the Rain Hall) | **no** | No ready-made block. Nearest today: the Tent option. A full rest is a small addition: the same two engine commands the Tent option already writes. |

### The whole campaign

| What | Can the kit set it? | How, and where it was played |
|---|---|---|
| All enemies stronger or weaker at once (HP, attack, magic) | **yes** | `[difficulty]`. Played. Needs a C# compiler on the build machine and a restart of the game. |
| All damage up or down, by side | **yes** | `[rebalance]`: what the party deals, what enemies deal. Played. Same needs. |
| What happens when the party is wiped | **yes** | `[deathrules]`: either a once-per-battle "get back up", or instead of Game Over the party wakes at the last safe room with some HP and less gil. Played. Same needs. |

**One caution for the build, not for the numbers.** Starting gear, the starting bag, ability costs, item
prices and by-name enemy changes are written per mod folder, not per campaign: anything else deployed in the
same folder sees them too. Highgale is its own New Game, but today it shares the folder `FF9CustomMap` with
Black Lantern Village. Whether it gets a folder of its own is a build decision (see *Left open*).

---

## The stock game's own figures

Read from the owner's install with the kit's read-only commands (`characters`, `items`, `battle-actions`,
`battle-scene`, `encounters`) and from the game's `Leveling.csv`, `DefaultEquipment.csv`, `InitialItems.csv` and
`Abilities/Freya.csv`, `Abilities/Steiner.csv`.

### Levels

How a level turns into numbers (the engine's own formulas):

- Strength = base + level x 3 / 10. Magic the same. Speed = base + level / 10. Spirit = base + level x 3 / 20.
- Maximum HP = the level's HP figure x Strength / 50. Maximum MP = the level's MP figure x Magic / 100.
- Magic stones = base + level x 4 / 10.
- Base stats: Steiner speed 18, strength 24, magic 12, spirit 21, stones 17. Freya speed 20, strength 20,
  magic 16, spirit 22, stones 18.

| Level | Total XP to be this level | XP from the level before, each character | Steiner HP / MP | Freya HP / MP |
|---|---|---|---|---|
| 20 | 15,989 | 2,662 | 1,040 / 61 | 901 / 74 |
| 21 | 19,030 | 3,041 | | |
| 22 | 22,486 | 3,456 | 1,134 / 63 | 982 / 78 |
| 23 | 26,392 | 3,906 | | |
| 24 | 30,786 | 4,394 | 1,278 / 70 | 1,113 / 85 |
| 25 | 35,706 | 4,920 | | |
| 26 | 41,194 | 5,488 | 1,395 / 73 | 1,215 / 89 |
| 27 | 47,291 | 6,097 | | |
| 28 | 54,041 | 6,750 | 1,570 / 81 | 1,374 / 98 |
| 30 | 69,680 | 8,192 (from 29) | | |

HP and MP here are for a character set straight to that level, before gear and before "HP+10%".

### What the two start with in the stock game

| | Weapon | Head | Wrist | Body | Accessory |
|---|---|---|---|---|---|
| Steiner | Broadsword (attack 12) | Bronze Helm | none | Bronze Armor | none |
| Freya | Javelin (attack 18) | Rubber Helm | Bronze Gloves | Linen Cuirass | none |

The stock starting bag: 7 Potion, 2 Hi-Potion, 2 Ether, 2 Phoenix Down, 2 Remedy, 1 Phoenix Pinion, 1 Tent.

### Healing without a healer

| | Does | Cost |
|---|---|---|
| Potion | 150 HP in battle, 100 outside | 50 gil |
| Hi-Potion | 450 HP in battle, 300 outside | 200 gil |
| Phoenix Down | revives with a sliver of HP | 150 gil |
| Tent | half of maximum HP and MP, at a save moogle | 800 gil |
| Ether | MP | 2,000 gil |
| Freya: Reis's Wind | Regen on the whole party | 12 MP; learned from the Mythril Spear, 40 AP |
| Freya: White Draw | MP to the whole party | 36 MP; 90 AP |
| Freya: Lancer | damage to HP and MP | 10 MP; 20 AP |
| Either: Chemist | doubles what a potion heals | Steiner 20 AP, Freya 35 AP |
| Either: Auto-Potion | drinks a potion when hit | Steiner 20 AP, Freya 30 AP |
| Either: Auto-Regen | Regen all battle | Freya 25 AP, Steiner 75 AP |
| Steiner: Cover | takes hits meant for a weak ally | 20 AP |

Neither has a healing spell or a revive spell. Healing is items, Regen, and rest.

### The story moment's own enemies

What the stock game sends around this point, in story order, as the yardstick for "after Brahne's death":

| Enemy | Where | Level | HP | Attack power | XP | Gil |
|---|---|---|---|---|---|---|
| Zuu | Cleyra's trunk (before) | 8 | 1,149 | 16 | 320 | 384 |
| Soldier (Alexandrian) | Alexandria Castle (before) | 9 | 459 | 17 | 357 | 292 |
| Bandersnatch | Alexandria Castle (before) | 14 | 899 | 23 | 787 | 347 |
| Beatrix, third fight | Alexandria Castle (before) | 19 | 15,709 | 29 | 0 | 0 |
| Griffin | Fossil Roo (before) | 16 | 1,470 | 29 | 1,858 | 602 |
| **Mistodon** | **Alexandria under attack, soon after Brahne's death: Steiner fights these** | **19** | **1,473** | **31** | **2,548** | **747** |
| Garuda | Esto Gaza (later) | 35 | 3,521 | 38 | 6,933 | 1,279 |

The party's level at this point is not a figure the game holds: it depends on the player. About 22 to 28 is my
estimate for an ordinary playthrough; the Mistodon's level 19 is the game's own marker for the moment.

---

## Kit additions

The owner's direction (2026-12-09): add what the kit lacks as the sections need it, and tune with a fight
simulator instead of hours of play.

| Addition | State | What it is |
|---|---|---|
| The fight simulator (`ff9mapkit battle-sim`) | **built, not yet checked against the game** | Fights a written-down scenario a thousand times outside the game: win rate, length, HP and potions spent, for a careful player and a careless one. Doc: `ff9mapkit/docs/BATTLE_SIM.md`. Scenario files for this campaign: [`balance/`](balance/) |
| A starting level (`[[on_entry]] levels`) | **built, not yet played** | Sets a character straight to a level, once, at full HP and MP. One check in the game is owed: enter the first room, open the menu, read the level, HP and experience |
| A full rest at a rest point | not built | See *Left open* |

**What the simulator's numbers are worth.** The damage arithmetic is the game's own, ported formula by formula,
and the tests check it by hand. The turn gauge and the status timers follow the game's clock. Two things are
estimates until a recorded fight from the game is laid beside a simulated one: how long each animation takes
(which sets the seconds, and how many turns fit in a fight), and a few things enemies do on a condition (each
report lists them). So trust it today for comparisons, one enemy or one sword against another, more than for
exact seconds. The check against the game needs the game, which the art session is using.

### A first look: level 22 against the stock game's enemies, unchanged

Not a proposal: a measurement, to see where the pair stands. Placeholder gear (Mythril Spear and Mythril Sword,
Iron Helm, Mythril Gloves, Chain Mail), 10 Potions, 5 Hi-Potions, 3 Phoenix Downs, 500 tries each
([`balance/first-look.toml`](balance/first-look.toml)).

| Fight | Careful player wins | Careless player wins | Length | HP lost, as a share of each one's maximum (Freya / Steiner) | Hi-Potions a careful player spends | XP for the pair |
|---|---|---|---|---|---|---|
| One Zuu (level 8) | 100% | 100% | 19 s | 6% / 6% | 0 | 320 |
| Three Alexandrian soldiers (level 9) | 100% | 100% | 40 s | 16% / 13% | 0 | 1,071 |
| One Griffin (level 16) | 100% | 100% | 36 s | 45% / 40% | 0.8 | 1,858 |
| One Mistodon (level 19) | 93% | 80% | 60 s | 90% / 76% | 2.0 | 2,548 |
| Two Mistodons | 10% | 0% | 114 s | both fall | 4 and a Phoenix Down | 5,096 |

What it shows:

- **Anything from the first half of the game is no fight at all** for a level-22 pair. Stock enemies cannot be
  dropped in unchanged below about level 15.
- **One Griffin is already close to the "ordinary fight" target** in what it costs (a third to a half of a
  character's HP, two or three rounds each) and its 1,858 XP is almost exactly the average the level plan needs
  (about 37,400 XP over about 20 fights).
- **One Mistodon is a small boss for two characters, and two are a wall.** Its Mist hits both at once and can
  put both to sleep. That is the "enemies that hit both are far more dangerous here" point from section 1,
  measured.
- **The usable range is narrow**: between a Griffin and a single Mistodon. The fights will have to be tuned,
  not picked off the shelf.

---

## 1. The frame

**Agreed 2026-12-09: the size** (about 2 hours, about 20 fights) **and the levels** (22 off the lift, 24 at the
Stormroc, 26 at Eisenhild). **Still open:** the harder targets under *How hard*, and what a wipe does.

### How long

| | Proposed | Why |
|---|---|---|
| A first play, start to credits | about 2 hours (1 h 45 to 2 h 15) | Fourteen rooms, twelve beats, and two long talking stretches (the monastery; the confession, signal and landing). An estimate: about 50 minutes of battle and a little over an hour of walking and talking. Nobody has timed it. |
| Of that, in battle | about 50 minutes | See the count below. |
| Fights in all | about 20 | About 12 random fights on the first crossing, 5 or 6 scout fights on the way back, and 3 set fights (the Stormroc, the hunters' landing, Eisenhild). |

The count comes from the plan: three rooms have random battles (the Long Ledge, the Windpipe, the Roost), walked
once on the first crossing with a little going back to shop and save, at 2 to 3 fights a room and about 4 a room
for someone who wanders. After the Stormroc "the flock scatters", so the birds stop; from there to the hunters'
landing nobody fights (the story's quiet stretch). The return crossing meets scouts.

### How hard

The first proposal was "firm, never a wall". The owner's answer: **actually challenging.** So the targets are
raised, and each is written as something the fight simulator can measure over thousands of tries with two kinds
of player: a **careful** one (Regen up, heals below half HP, revives at once) and a **careless** one (attacks
only, heals between fights only).

| | First proposal | Raised, proposed |
|---|---|---|
| An ordinary fight | 2 to 3 rounds; a fifth of one character's HP | 3 to 4 rounds; a quarter to a third of one character's HP |
| A careless player on the path | in the yellow after 4 or 5 fights | wiped within 4 or 5 fights without potions |
| A careful player, one zone between rests | 2 or 3 Hi-Potions to spare | arrives at the next rest with 1 or 2 left of a sensibly bought bag |
| A boss, careful player | wins; one character may fall | wins about 8 tries in 10; 10 to 14 rounds; one character usually falls once |
| A boss, careless player | | loses more than 8 tries in 10 |
| Grinding | never needed | never needed, and never enough on its own: levels help less than preparation |
| Running away | allowed in random fights; not from scouts or bosses | the same |

### What two characters and no healer means

- **Healing is bought, not cast.** Every point of HP comes from a potion, from Regen (Freya's Reis's Wind), or from
  rest. So the shops' potion prices and the gil the fights give are the difficulty dial, more than enemy HP is.
- **A knock-out is half the party.** The one left must spend a turn on a Phoenix Down and then another on a potion,
  taking hits the whole time. Enemies that hit both characters at once are far more dangerous here than in a
  party of four. So: few attacks that hit both, and none that hit both hard, outside the bosses.
- **MP is small.** At level 22 Freya has 78 MP (six Reis's Winds and nothing else) and Steiner 63. MP comes back
  only from rest, Ethers (2,000 gil each in the stock game) or Freya's White Draw.
- **Status effects bite harder.** One character asleep or stopped is half the party gone for a while. So: few of
  them, and the cure always on sale.

### How many levels

| | Proposed | The stock figure beside it |
|---|---|---|
| Level on stepping off the lift | **22**, both | the game's marker for the moment is the level 19 Mistodon; an ordinary playthrough is about 22 to 28 (my estimate) |
| Level at the Stormroc | 24 | |
| Level at Commander Eisenhild | 26 | |
| Levels gained before the last boss | 4 | |
| XP that takes, each character | 18,708 (from 22,486 to 41,194) | |
| XP the fights must give in all | about 37,400 (two characters share it) | a Mistodon gives 2,548; a Griffin 1,858 |

Why 22 and not 25 or higher: at 22 the gear of that part of the stock game fits (Mythril Spear to Trident for
Freya, Mythril Sword to Diamond Sword for Steiner), the two shops have somewhere to go, and four levels in two
hours is a level about every half hour, which a player notices. Starting high and gaining one level would make the
fights feel like they gave nothing.

**This depends on one unplayed lever:** the starting level is built into the kit now but has not been run in
the game (see *What the kit can set*). If that check fails, the fallback is a level 1 start with weak stock
enemies, as Black Lantern Village does, and every number in this file is redone on that base.

### Questions for the owner

1. **How punishing should a wipe be?** Three ways the kit can do, all played: (a) a plain Game Over back to the
   last save, as the stock game; (b) once per battle the party gets back up; (c) no Game Over: the party wakes at
   the last save moogle with a fifth of its HP and a tenth less gil. Proposed: **(a)**, with a save moogle one room
   before each boss's room, because (b) and (c) change how the game feels everywhere and need the extra build step.
2. **Is "about 2 hours, about 20 fights, level 22 to 26" the right size?** Or should it be shorter and lighter
   (fewer random fights, 3 levels), or longer with more fighting on the path?

---

## 2. Freya and Steiner at the start

Not opened.

## 3. The level curve by story beat

Not opened.

## 4. The random encounters, zone by zone

Not opened.

## 5. The two bosses

Not opened.

## 6. The two shops and the rest points

Not opened.

## 7. A check of the whole

Not opened.

---

## Left open

- **The starting level is built and needs one check in the game** before any level number here is real: a
  scratch room with `levels = { freya = 22, steiner = 22 }`, then read level, HP, MP and experience in the menu
  (expect 22; 982 and 1,134 HP; 22,486 experience), fight once to see the next level arrives on time, leave and
  come back to see the level is not reset. Not run: the game and the test harness are in use by the art session.
- **`[[learn]]` on Freya's and Steiner's own lists is built but not played.** Section 2 will lean on it.
- **A full rest at the Rain Hall needs a small addition**; until then the Tent option is what exists.
- **Hunter scouts cannot be random battles that start on a flag.** Visible scouts on the path are what the kit
  can do. Section 4 decides.
- **A mod folder of its own for this campaign?** Starting gear, the bag, ability costs and prices are per folder.
- **The simulator is not checked against the game.** Owed: record a few fights in the game, fight the same ones in
  the simulator, compare damage (should match exactly) and seconds per turn (sets the animation estimates).
- **Which battle setting is the campaign balanced for?** The simulator assumes the stock game: commands play one
  at a time, battle speed "normal". The owner's own install runs Memoria's `[Battle] Speed = 5` (commands play
  together), which the simulator can also do. One has to be the target.
