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
| **Starting level** | **yes** (added and played 2026-12-09) | `[[on_entry]] levels = { freya = 22, steiner = 22 }` on the first room, once only, beside the starting gil. It sends the engine's own "set this character's level" command, then fills HP and MP. Played on a scratch room: the menu and the battle both read level 22, Freya 982/982 HP and 78/78 MP with 26 magic stones, Steiner 1,134/1,134 and 63/63 with 25; the result screen of the first won fight opened on exactly 22,486 experience, 3,906 to the next level. |
| **Starting row** | **built** | `[[character_param]] row` (per mod folder). It matters: **the game starts Freya in the back row**, which halves her spear blows and halves physical blows on her (seen in the recorded fights). The player can also change it in the menu (Order). Not played. |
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
| Whether commands play one at a time or together | **not by the kit** | It is the player's own Memoria setting (`[Battle] Speed`), not something a campaign's files set. The nearest thing: the Memoria launcher offers to apply a `Preset.ini` it finds in a mod folder when the mod is switched on (a yes/no box listing the settings). The kit does not write that file today, and it has not been tried. |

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
| The fight simulator (`ff9mapkit battle-sim`) | **built and checked against the game** | Fights a written-down scenario a thousand times outside the game: win rate, length, HP and potions spent, for a careful player and a careless one. Doc: `ff9mapkit/docs/BATTLE_SIM.md`. Scenario files for this campaign: [`balance/`](balance/) |
| A starting level (`[[on_entry]] levels`) | **built and played** | Sets a character straight to a level, once, at full HP and MP. Checked in the game on scratch room 30975 (see *The checks in the game* below) |
| A full rest at a rest point | not built | See *Left open* |

**What the simulator's numbers are worth.** The damage arithmetic is the game's own, ported formula by formula,
and it has now been laid beside recorded fights from the running game: every number matched (below). The turn
gauge runs at the game's rate. The lengths of a weapon swing, a Jump, a Potion and seven enemy attacks are
measured. Still estimates: how long Freya's dragon skills and Steiner's sword arts take (none was recorded: the
stock starting gear teaches none), and any enemy attack that was not on a recording. Still missing: anything an
enemy's script does on a condition other than the two kinds the simulator reads (each report lists them).

### The checks in the game (2026-12-09)

Three short runs of the test harness, with the owner's yes, on a scratch room (30975, taken out again
afterwards). Level 22, the stock game's own starting gear, nothing else changed. The scripts are in
[`balance/bench/`](balance/bench/) and what they printed is in [`balance/evidence/`](balance/evidence/).

| Checked | Result |
|---|---|
| The starting level | Level 22 in the menu and in battle. Freya 982/982 HP, 78/78 MP, 26 magic stones. Steiner 1,134/1,134 HP, 63/63 MP, 25 magic stones. The first result screen opened on exactly 22,486 experience, 3,906 to the next level |
| It is set once | After two won fights, and after leaving the room and coming back, experience carried on (22,646, then 22,806). The level was not put back |
| Damage | 123 of 123 recorded changes in HP are amounts the simulator's formulas can produce: weapon swings, Jump landings, enemy blows and spells, Potions |
| The clock | The turn gauge gained exactly 40 a tick at 15.00 ticks a second, over 106 fills |
| Whole fights | Seven fights were played once in the game and 800 times in the simulator, the same way. All seven results are ordinary ones for the simulator (table below) |

| Fight (both attack only, unless marked) | HP at the start, Freya / Steiner | In the game | In the simulator |
|---|---|---|---|
| Griffin | 982 / 1,134 | lost | wins 19%, 147 s |
| Zuu | 982 / 1,134 | won at 68 s | wins 99%, 75 s (8 in 10 between 47 and 124) |
| Zuu | 982 / 1,134 | won at 62 s | the same |
| Three soldiers | 553 / 1,064 | lost at 92 s | wins 30%, 110 s (87 to 136) |
| Zuu, with Jump and Potions | 811 / 1,035 | won at 40 s | wins 100%, 43 s (37 to 64) |
| Three soldiers, with Jump and Potions | 811 / 903 | won at 142 s | wins 95%, 139 s (116 to 145) |
| Griffin, with Jump and Potions | 685 / 93 | lost at 85 s | wins 17%, 100 s (53 to 143) |

**What the game showed that changes the numbers in the sections to come:**

- **Freya starts in the back row.** The game's own default. Her spear does half from there: the Javelin is the
  stronger weapon, yet it landed 156 to 180 on a Zuu beside the Broadsword's 180 to 198. Physical blows on her
  are halved too. A Jump is not halved: 552 on a Zuu, 320 to 360 on a Griffin or a soldier. Section 2 has to
  say which row she starts in.
- **The stock starting gear is far too weak for level 22.** With a Javelin and a Broadsword, attacking only, the
  pair loses to one Griffin four times in five. In shop gear of the story moment (the first look below) the same
  play wins every time. So the starting gear is the largest single lever in section 2.
- **A Jump takes about 15 seconds** from take-off to landing (25 with the wait for her turn, beside 14 for a
  plain attack). From the back row it does about three times a plain attack, so it is still the better use of
  her time, and nothing can hit her for 12 of those seconds: every blow in that time goes to Steiner.
- **A Potion takes 6.5 seconds to use and gives 150 HP.** A soldier's sword takes 90 to 220 off Steiner. In the
  142-second soldiers fight Steiner drank seven Potions and ended it at 93 HP. "No healer" is slow as well as
  small: Hi-Potions (450) and how many the bag holds matter more than the section 1 text assumed.
- **Enemy spells are long.** An Aero holds the stage for 9 seconds, an Aera for 11. Where commands play one at
  a time (the stock setting) everyone waits for them.
- **Enemies answer back.** A Griffin heals 490 HP the first time it is hit under an eighth of its HP: it turned
  a near win into a loss. A Zuu answers about one hit in five by swallowing whoever hit it, who is then out of
  the fight until it ends. With two characters that is half the party. The simulator had both down as "never
  used"; it now reads both from the scripts.

**Not covered by the check.** Every recording was made with commands playing together, which is the setting the
campaign is balanced for (section 1). The stock one-at-a-time mode uses the same measured animations in a queue
but was not itself recorded. No dragon skill, sword art or spell of the party's was used, no status was
inflicted, nobody was revived.

### A first look: level 22 against the stock game's enemies, unchanged

Not a proposal: a measurement, to see where the pair stands. Placeholder gear (Mythril Spear and Mythril Sword,
Iron Helm, Mythril Gloves, Chain Mail), 10 Potions, 5 Hi-Potions, 3 Phoenix Downs, 500 tries each
([`balance/first-look.toml`](balance/first-look.toml)). **In the setting the campaign is balanced for**
(commands play together), with the measured animation lengths, the enemies' answers, and Freya in the back row
where the game puts her. Two earlier versions of this table are in the file's history: the first guess, and the
stock one-at-a-time setting (compared in section 1).

| Fight | Careful player wins | Careless player wins | Length (careful / careless) | HP lost, as a share of each one's maximum (Freya / Steiner, careful) | Hi-Potions a careful player spends | XP for the pair |
|---|---|---|---|---|---|---|
| One Zuu (level 8) | 100% | 100% | 23 s / 30 s | 5% / 5% | 0 | 320 |
| Three Alexandrian soldiers (level 9) | 100% | 100% | 41 s / 44 s | 20% / 20% | 0 | 1,071 |
| One Griffin (level 16) | 100% | 100% | 31 s / 58 s | 28% / 29% | 0.3 | 1,858 |
| One Mistodon (level 19) | 99% | 85% | 56 s / 78 s | 50% / 56% | 1.0 | 2,548 |
| Two Mistodons | 36% | 0% | 159 s / 65 s | both fall, more than once | 4.1, and a Phoenix Down | 5,096 |

All five in a row with one bag, no rest between: a careful player is still standing after the Griffin in 68% of
tries and after the first Mistodon in 56%; a careless one in 44% and 14%.

What it shows:

- **Anything from the first half of the game is no fight at all** for a level-22 pair in shop gear. Stock
  enemies cannot be dropped in unchanged below about level 15.
- **One Griffin is close to the "ordinary fight" target** in what it costs (a little under a third of each one's
  HP, about two turns each) and its 1,858 XP is almost exactly the average the level plan needs (about 37,400 XP
  over about 20 fights). In shop gear nobody loses it; a careless player comes out at a little over half HP.
- **One Mistodon is a small boss for two characters, and two are a wall.** Its Mist hits both at once and can
  put both to sleep. That is the "enemies that hit both are far more dangerous here" point from section 1,
  measured.
- **The usable range is narrow**: between a Griffin and a single Mistodon. The fights will have to be tuned,
  not picked off the shelf.
- **Careful play is worth a lot.** On a Mistodon the careful player wins 99% and the careless one 85%; five
  fights in a row leave 56% of careful tries standing and 14% of careless ones. That is room to make the
  campaign hard without making it unfair.

---

## 1. The frame

**Agreed 2026-12-09: the size** (about 2 hours, about 20 fights), **the levels** (22 off the lift, 24 at the
Stormroc, 26 at Eisenhild) **and the battle setting** (commands play together). **Still open:** the harder
targets under *How hard*, and what a wipe does.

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

### The battle setting

**Agreed 2026-12-09.** The owner: "balance on my current settings. I'll put in the release notes that it's meant
to be played with that option enabled. it shouldn't be too far off if a player wants the stock experience."

| | The campaign is balanced for | The stock game |
|---|---|---|
| Memoria `[Battle] Speed` | **5, "Simultaneous"**: commands play together | 0: one command plays at a time |
| How fast the turn gauge fills (`ATBSpeedFactor`) | 4.0 | 4.0, the same |
| The game's own battle-speed option | normal | normal |

Every number from here on is a simulator result in that setting, and every recorded fight was played in it.

**How far off the stock setting is** (the first-look fights, same party, same gear, same bag):

| Fight | Careful player wins, together / one at a time | Careless player wins, together / one at a time | Length for a careful player, together / one at a time |
|---|---|---|---|
| One Zuu | 100% / 100% | 100% / 100% | 23 s / 33 s |
| Three soldiers | 100% / 100% | 100% / 100% | 41 s / 52 s |
| One Griffin | 100% / 100% | 100% / 91% | 31 s / 49 s |
| One Mistodon | 99% / 98% | 85% / 67% | 56 s / 65 s |
| Two Mistodons | 36% / 33% | 0% / 0% | 159 s / 192 s |

So the owner's reading holds for someone who plays carefully: within three points on every fight. A careless
player has a harder time one at a time (9 to 18 points on the two fights that are not already decided), because
an enemy's long spell holds everybody's turn. And fights run a sixth to a half longer (the Griffin, with its
spells, a little more), so "about 50 minutes of battle" becomes a little over an hour. Section 7 repeats this
comparison on the finished numbers.

**For the release notes:** say the campaign is meant to be played with Memoria's battle mode set to the
simultaneous one (`[Battle] Speed = 5` in Memoria.ini; the last choice of the launcher's battle-mode setting
writes it), and that the stock setting works and is a little harder and slower.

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

**The lever this depended on is proven:** the starting level was added to the kit and checked in the game on
2026-12-09 (see *What the kit can set*).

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

- **`[[learn]]` on Freya's and Steiner's own lists is built but not played.** Section 2 will lean on it.
- **A full rest at the Rain Hall needs a small addition**; until then the Tent option is what exists.
- **Hunter scouts cannot be random battles that start on a flag.** Visible scouts on the path are what the kit
  can do. Section 4 decides.
- **A mod folder of its own for this campaign?** Starting gear, the bag, ability costs and prices are per folder.
- **The party's skills have not been timed.** Lancer, Reis's Wind and the sword arts use an estimated length
  (6 seconds). Once section 2 fixes the gear and the abilities, one more short run in the game measures them.
- **Freya's row.** She starts in the back row by the game's default; `[[character_param]] row` can change it.
  Section 2 decides.
- **The battle setting is the player's to switch on.** The release notes will say so (section 1). The Memoria
  launcher can also offer it when the campaign is switched on, from a `Preset.ini` in the mod folder; the kit
  does not write that file and nobody has tried it. Worth a look only if the campaign gets a folder of its own.
