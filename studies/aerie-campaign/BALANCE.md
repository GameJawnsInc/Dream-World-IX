# Highgale Heights: the balance numbers

The numbers for the campaign's fights, levels, gear and shops, agreed with the owner one section at a time.
The plan they belong to is [`README.md`](README.md). Nothing here is built into a room or a battle until the
owner says a section is agreed and asks for it.

**Status.** What the kit can set, and the stock game's own figures, are written down (the two sections below).
The owner wants the campaign actually challenging, and tuned with a fight simulator instead of hours of play:
kit additions are made as the sections need them (*Kit additions* below). The simulator and the starting level
are built and checked in the running game. **All seven sections are agreed** (2026-12-09). The Regen
check section 7 asked for has been run (the owner: "run it"): the simulator's Regen is the game's, the pair's
skills were timed, and with their real lengths Eisenhild came out harder than agreed, so her HP was put to
the owner again: **14,000, agreed** (section 7, *After the Regen check*). What is left is listed in section 7:
small kit additions, and the other checks in the running game, which wait for a yes. Nothing here is built into a room
or a battle yet.

| # | Section | State |
|---|---|---|
| 1 | The frame: length, how hard, levels gained | **agreed** (the harder targets are working numbers: see the section) |
| 2 | Freya and Steiner at the start | **agreed: the lean start** (the bag and the skipped stat growth are working numbers) |
| 3 | The level curve by story beat | **agreed**: the plan, and XP from the two set fights (3 AP a fight is a working number) |
| 4 | The fights on the path, zone by zone | **agreed: set fights, with random battles on top** (the shorter fight, the enemies' numbers and the return's gear are working numbers) |
| 5 | The two bosses, and the hunters' landing | **agreed: the two bosses' size** (Eisenhild's changed to 14,000 HP by section 7; the stand-ins, the landing and no running are working numbers) |
| 6 | The two shops and the rest points | **agreed: the bosses stay as they are** (the rests, the third moogle, the shelves, the Tent at 400 gil and the Stormroc's 3,000 gil are working numbers) |
| 7 | A check of the whole | **agreed: the plan as checked, with the Stormroc's tail change**; and after the Regen check, **Eisenhild at 14,000 HP** |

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
| Abilities already learned | **built** (2026-12-24) | `[[on_entry]] learn` on the first room: known at once, in this save only. That is what the Lift Landing does. Not played. The other way is per mod folder: `[[learn]]` rewrites a character's ability list with new costs; a cost of 0 means "known from the start". Played on a custom character's list. Freya's and Steiner's own lists use the same file and loader, not yet played. |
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
| Which battle a room's random encounters use, and how often | **yes** | `[encounter] scene` and `freq` (0 to 255). Played; Black Lantern Village uses 32, 48 and 64. A room can name one battle or a pool of exactly four. **How often is less than it sounds:** even at 255 a fight takes about 4,600 units of walking, more than one of this campaign's rooms is long (section 4). |
| Which formation of a battle a set fight uses | **by the battle's odds** | A set fight names a battle; the engine then rolls the formation by that battle's own odds. The odds can be set (`[[battle_patch.pattern]] rate`: built, not played), so a copy can be made to always use one formation. Naming the formation fight by fight is the engine's other battle command (`BattleEx`), which the kit's set fight does not write: a small addition if wanted. |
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
Black Lantern Village. Whether it gets a folder of its own is a build decision (see *Left open*). [The
hub](../story-hub/README.md) puts both into one folder as well.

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
| The simulator fights with the four Breaks, the Blood Sword and the items that cure a status | **built and tested** (2026-12-09) | Section 4 needed them: Steiner's Armor Break, and Eye Drops against the Windpipe's bats. The careful player uses a Break when it pays and cures a status from the bag; Blind now lasts into the next fight, as in the game. Not checked against a recording |
| The simulator plays a boss that changes when its HP is low (`phases`) | **built and tested** (2026-12-09) | Section 5 needed it for the Stormroc. A retune names a share of the enemy's HP and the attacks it uses under it. Not checked against a recording |
| Starting gear (`[[on_entry]] equip`) | **built and played** (2026-12-09) | The room's own script puts a piece of gear on a character, once (the engine's `SetCharacterEquipment`): the old piece goes to the bag. The Regen check needed it, to give the pair Reis's Wind and the sword arts without a per-folder table. It is also a way to set the lean start's gear (section 2) with no mod folder of the campaign's own. Played: the four skills the new pieces lend were in the battle menu. Not looked at: that the old pieces were in the bag afterwards |
| A start that comes out exact (`[[on_entry]] learn`, `top_up`, `remove_items`) | **built** (2026-12-24), not played | Characters know abilities from the start; the bag and the purse are filled up to an amount instead of getting it on top; and what is not to be there goes out again. Section 2 needed all three |
| Random battles that stop on a story flag | **built, on master** (`[encounter] requires_flag_clear` and `requires_flag`; merged `92683178`). Not played in the game from this campaign | Section 4: the birds stop when the Stormroc falls. Today `[encounter]` has no "until this flag" switch. The addition is small: the room sets its frequency to 0 once the flag is set |
| A set fight that names its formation | not built, optional | Section 4: "two bats here, three there" exactly. Without it the battle's own odds decide, and those can be set |
| A bed: a free full rest at a rest point | **built, on master** (`[[bed]]`, merged `ae57ff50`: the stock inn's own sequence, free or paid) | Section 6: the Rain Hall and the barracks. All HP and MP back and statuses gone; the same engine commands the Tent option already writes. Until then a Tent is what there is |

**What the simulator's numbers are worth.** The damage arithmetic is the game's own, ported formula by formula,
and it has now been laid beside recorded fights from the running game: every number matched (below). The turn
gauge runs at the game's rate. The lengths of a weapon swing, a Jump, a Potion and seven enemy attacks are
measured, and so are Regen (its tick, amount and length) and four of the pair's skills: Reis's Wind, Lancer,
Armor Break and Minus Strike (the fourth run, below). Still estimates: any other skill of the pair's, and any
enemy attack that was not on a recording. Still missing: anything an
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

**A fourth run, the same evening: Regen and the pair's skills.** With the owner's yes, on the same scratch room
with gear put on by the room's script (a Partisan and a Gold Helm for Freya, a Mythril Sword and a Rubber Helm
for Steiner). What it found, and what it changed, is in section 7 under *After the Regen check*.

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
Stormroc, 26 at Eisenhild), **the battle setting** (commands play together) **and the wipe rule** (a plain Game
Over). The harder targets under *How hard* are the working numbers: the owner was told they would be taken as
such and did not object, which is not the same as agreeing each line. Sections 4 and 5 test them fight by fight.

### How long

| | Proposed | Why |
|---|---|---|
| A first play, start to credits | about 2 hours (1 h 45 to 2 h 15) | Fourteen rooms, twelve beats, and two long talking stretches (the monastery; the confession, signal and landing). An estimate: about 50 minutes of battle and a little over an hour of walking and talking. Nobody has timed it. |
| Of that, in battle | about 28 minutes: 19 of fighting, and each battle's opening and victory screens at my estimate of 25 seconds (first proposed: 50, then 35) | Section 7 timed every fight of the walk. |
| Fights in all | 21, and a random one now and then | 12 set fights on the first crossing, 6 scout fights on the way back, and 3 boss fights (the Stormroc, the hunters' landing, Eisenhild). |

The count was first a guess at random battles: 2 to 3 a room, about 4 for someone who wanders. Section 4 found
that three rooms cannot give that many (the engine allows about one random fight per room and a half of
walking, at the most), so the twelve are **set fights**, four in each of the Long Ledge, the Windpipe and the
Roost, with random battles on top as a small extra. After the Stormroc "the flock scatters", so the birds
stop; from there to the hunters' landing nobody fights (the story's quiet stretch). The return crossing meets
scouts.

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

**Section 7 did, and the finished Stormroc is the exception.** One command at a time a careful pair beat her 30
times in 100 where the agreed setting gives 92: her two spells are long and hold the pair's turns. The agreed
answer is that she uses her tail one time in two, which moves nothing in the agreed setting and makes it 60 in
100 in the stock one. Eisenhild and the ordinary fights play much the same in both, and the battles run a third
longer (25 minutes of fighting against 19).

**For the release notes:** say the campaign is meant to be played with Memoria's battle mode set to the
simultaneous one (`[Battle] Speed = 5` in Memoria.ini; the last choice of the launcher's battle-mode setting
writes it), and that in the stock mode the ordinary fights and Eisenhild play much the same, the Stormroc is
plainly harder (about 6 in 10 for a careful player), and battles run a third longer (section 7).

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

**Changed by section 4:** an ordinary fight is 2 to 3 turns each for the same cost, not 3 to 4 rounds. The two
could not both hold (blows of 70 HP). A working number like the rest of this table.

**Noted by section 6:** the two boss lines hold for a pair that walks in with a starting-size bag (four
Hi-Potions). A careful pair that fills the bag first wins nearly always. The owner chose to keep the bosses as
they are.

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

### What a wipe does

**Agreed 2026-12-09: a plain Game Over**, back to the last save, as in the stock game. It needs no extra build
step. What it asks of the rooms: **a save moogle no more than one room before each boss's room.**

| Boss | Where | The save before it, as the plan stands |
|---|---|---|
| The Stormroc | P5, the Roost | none near: Mobell is at M2, five rooms back along the path |
| The first hunter fight | G2, the Drill Yard | Mothie is in the same yard |
| Commander Eisenhild | P3, the Offering Shrine | none near: the party comes back from G2 through three rooms of scout fights first |

**The Windpipe (P4) is next door to both the Roost and the Shrine.** One save point there would sit one room
before the Stormroc on the way out and one room before Eisenhild on the way back. Section 6 proposes it.

**Carried from section 6 (a working number):** a third save moogle at the Roost end of the Windpipe, with a
Tent and a small shop. The return's scout fights keep out of the Windpipe, so nothing stands between that save
and Eisenhild but the walk and the standoff.

The two other ways the kit can do (the party gets back up once a battle; or it wakes at the last save moogle
with a fifth of its HP and a tenth less gil) are not used.

---

## 2. Freya and Steiner at the start

**Agreed 2026-12-09: the lean start.** The owner chose it over the veteran start. Two smaller points were put to
the owner in the same message and not answered, so they stand as working numbers, not as agreed: their stats
stay as the engine builds them (the skipped growth is not given back), and the bag and the 2,500 gil are checked
again in section 6. Everything here is in the agreed setting (commands play together).

### The start

| | Freya | Steiner |
|---|---|---|
| Level | 22 | 22 |
| HP / MP | 982 / 78 | 1,134 / 63 |
| Magic stones | 26 | 25 |
| Row | back (the game's own default) | front |
| Weapon | Partisan (attack 25) | Mythril Sword (attack 20) |
| Head | Barbut | Barbut |
| Wrist | Silver Gloves | Silver Gloves |
| Body | Linen Cuirass | Linen Cuirass |
| Accessory | none | none |
| Skills known | Lancer, Reis's Wind (and Jump, her command) | Minus Strike |
| Support abilities known | none | Cover |
| Still to learn from this gear | High Tide (20 AP), Cover (30 AP); also Undead Killer and Dragon Killer, of no use here | Armor Break (30 AP), Alert (60 AP); also Undead Killer |

| The bag | |
|---|---|
| Potion | 10 |
| Hi-Potion | 4 |
| Phoenix Down | 3 |
| Tent | 1 |
| Gil | 2,500 |

The reasons:

- **Weapons one step behind the first shop.** The Cloister's stall sells spears from the start and the forge
  sells swords after the Stormroc, so each has something to buy. Steiner's sword has to last until the forge:
  that is on purpose, the first half is Freya's.
- **A lean set of abilities: who they are, and nothing else.** Freya is the lancer who keeps the pair alive
  (Lancer, Reis's Wind). Steiner hits back hard when hurt and shields her (Minus Strike, Cover). Everything else
  is bought and earned, so the two shops and the AP from fights have a job.
- **Nothing they start with teaches Bird Killer or Man Eater.** The birds of the first half and the hunters of
  the second are exactly what those two answer. They are what the stall and the forge are for.
- **The Barbut, not the Iron Helm beside it.** The Iron Helm teaches Level Up (half as much XP again), which
  would bend the level plan. No gear that teaches Level Up is sold or found (section 6).
- **Freya in the back row.** Measured below: it is the right place for her.
- **2,500 gil is one real choice** at the first stall: a better spear, or armour for both, or a dozen
  Hi-Potions. Not all three.

**It is in the first room since 2026-12-24** (the two `[[on_entry]]` in
[`HG_LIFT`](HG_LIFT/hg_lift.field.toml)) and has not been played. The row needs nothing, because it is the game's
default. Two things to know:

- **The bag and the purse are filled up to these amounts,** not added to. A New Game brings 500 gil, 7 Potions, 2
  Hi-Potions, 2 Phoenix Downs and a Tent, and from [the hub](../story-hub/README.md) the player may come with more.
  Nobody loses anything by it.
- **The rest of a New Game's bag is taken out, once in a save:** 2 Ethers, 2 Remedies, the Phoenix Pinion and the six
  pieces of gear that the pair takes off. They sell for 4,760 gil, almost twice the purse.

### What each choice is worth

One change at a time from the proposal, 200 tries each, against the stock game's enemies unchanged (section 4
tunes the real ones; this only ranks the party's own choices). Differences under about ten points of win rate
are noise at this number of tries. The script is [`balance/section2_levers.py`](balance/section2_levers.py)
and what it printed is in [`balance/evidence/`](balance/evidence/). Every row carries the simulator's own
caveats for these enemies: which attack a soldier picks is guessed at equal odds, and the Mistodon never uses
its Transfer.

**Ordinary fights**, a careful player: length, and the share of their HP each one loses.

| Change | One Griffin | One Mistodon | Three soldiers |
|---|---|---|---|
| **The proposal** | 27 s, 22% | 37 s, 32% | 38 s, 11% |
| No Lancer | 42 s, 32% | 45 s, 43% | 40 s, 14% |
| With Bird Killer on both | 21 s, 15% | no change | no change |
| With Man Eater on both | no change | no change | 26 s, 8% |
| Freya in the front row | 24 s, 21% | 41 s, 47% | 37 s, 14% |
| Armour one step up (Mythril) | 27 s, 19% | 37 s, 26% | 38 s, 9% |
| Freya's spear one step up (Ice Lance) | 23 s, 18% | 27 s, 24% | no change |
| Both weapons two steps up (Trident, Diamond Sword) | 12 s, 8% | 11 s, 8% | 34 s, 10% |
| Gear one step down (the stock game's starter) | 58 s, 45%; a careless player wins 1 in 10 | 72 s, 82%; a careless player never wins | 56 s, 39% |

Reis's Wind, Minus Strike, Cover, Chemist, Auto-Potion, Auto-Regen and HP+10% change nothing measurable in
fights this short.

**Boss-length fights**, a careful player's chance to win. Two stand-ins: two Mistodons at once (they hit both
and put both to sleep), and one Griffin with six times its HP.

| Change | Two Mistodons | The long Griffin |
|---|---|---|
| **The proposal** | 76% | 100%, 216 s, 3.4 Hi-Potions |
| Freya in the front row | 38% | 99% |
| No Lancer | 40% | 100%, 240 s |
| No Reis's Wind | 58% | 86%, 264 s |
| No Minus Strike | 68% | no change |
| With HP+10% on both | 84% | 100%, 3.0 Hi-Potions |
| With Chemist on both | 92% | 100%, 2.8 Hi-Potions |
| Armour one step up | 95% | 100%, 2.7 Hi-Potions |
| With Auto-Potion on both | 100%; **a careless player wins 84%** | 100%, 0.9 Hi-Potions; a careless player wins 16% |

A careless player wins neither of these with anything but Auto-Potion. Cover and Auto-Regen changed nothing.

What it says:

- **The weapon is the dial.** Damage is roughly (weapon attack minus the enemy's defence) times strength, so
  near an enemy's defence every point of attack counts for a great deal: two steps of weapon cut a Mistodon
  fight from 37 seconds to 11. A weapon step is worth more than the four levels the campaign gives. So what the
  shops sell (section 6) and how much defence the enemies have (section 4) have to be set together.
- **Defence points count the same way.** The Barbut in place of the Iron Helm (two points of magic defence and
  one of spirit) moved the two-Mistodon fight from 58% to 76%, more than noise alone.
- **Lancer is what Freya does** from the back row, where her plain attack is halved. Without it a Griffin
  takes half as long again and the two-Mistodon fight is won 40% of the time instead of 76%.
- **The back row is right for her.** In front she is a little quicker on easy fights and wins half as often
  on the hard one.
- **Each killer is worth about a quarter of a fight** against its own kind, and nothing otherwise. That is the
  size a shop's reward should be.
- **Reis's Wind earns its place only in long fights**, which is where it should.
- **Auto-Potion is too strong here.** It takes the careless player from never winning to winning 84%, because
  it heals without spending a turn. Proposal: nobody sells or drops the gear that teaches it. Section 6.
- **Cover showed nothing** in these fights. The simulator covers only a single physical blow aimed at a
  badly hurt ally, and the dangerous attacks here hit both.

### Stat growth and the starting level

The owner's note (2026-12-09): stat growth is decided at each level-up by the gear worn, so starting at a level
may skip it. **That is right.** Read from the engine's source:

| At every real level-up, a hidden pool gains | |
|---|---|
| Strength | 3, plus the strength bonus of the gear worn |
| Magic | 3, plus the gear's magic bonus |
| Spirit | 1, plus the gear's spirit bonus |
| Speed | the gear's speed bonus only |
| Magic stones | 5 |

Every 32 in a pool is one more point of that stat (one more magic stone). The command that sets a level does
not touch the pools, so **Freya and Steiner at level 22 have empty pools**: they skipped 21 level-ups of it.
The game check agrees: their HP, MP and magic stones were exactly the empty-pool figures.

| Against a pair that really levelled to 22 | They are short by |
|---|---|
| Strength | 1 (bare) to 3 (with +2 of strength gear all the way) |
| Magic | 1 to 3 |
| Spirit | 0 to 1 |
| Magic stones | 3 |
| In HP | 38 for each point of strength: 1,134 would be 1,171 to 1,247 for Steiner, 982 would be 1,020 to 1,096 for Freya |
| In damage | about 3% a point of strength |

**Inside the campaign it does nothing.** Four level-ups add 12 to the strength pool, plus four times the gear's
bonus. A point needs 32, which would take +5 strength of gear worn at all four level-ups; the gear of these
tiers gives +4 at most. So what the player wears when they level does not matter here, and nobody has to think
about it.

**It does not make any number wrong.** The simulator builds the pair the way the engine does, with empty pools,
and every fight is tuned against that. They are simply a point or two weaker than the stock game's own
level-22 pair would be.

**One real quirk, about magic stones.** When a save is loaded, the engine fills an *empty* magic-stone pool as
if the character had levelled (it is there for old save files). So a player who loads a save while still
level 22 gets 3 more stones each (29 and 28) for the rest of the game, and a player who reaches level 23
before ever loading does not. Read from the source; not seen in the game. With a lean start it hardly matters,
because the abilities known run out long before the stones do: the proposal uses 6 of Steiner's 25 and none of
Freya's.

Proposed: **leave their stats as the engine builds them.** If the owner would rather they match a real
level-22 pair, the kit can give it back as base stats (`[[character]]`, played): +1 strength, +1 magic and +3
magic stones each. That is per mod folder, like the gear.

### What was asked

1. **A lean start, or a veteran one?** Veteran would have meant they already know what a real level-22 pair
   would (HP+10%, Bird Killer, Man Eater and a few more), and preparing is choosing which to switch on.
   **Answered: lean.** The shops and the AP matter, and there are fewer free levers to keep in check.
2. **The skipped growth:** leave it, or give it back as base stats? Not answered; left as the engine builds it.
3. **2,500 gil and that bag:** the right size for the first choice? Not answered; section 6 checks the bag
   against the finished fights. **Section 6 checked it:** 2,500 gil buys one of the stall's two first purchases
   (the Ice Lance, or Chain Mail for both) and four Hi-Potions, and that pair gets through the first eight
   fights without a loss. Kept.

## 3. The level curve by story beat

**Agreed 2026-12-09: the plan, and that the Stormroc and the hunters' landing give XP** (the owner: "Yes, they
give XP"). Two smaller points were asked and not answered, so they stand as working numbers: 3 AP a fight, and
one level of looseness either way. In the agreed setting, on the agreed start.

### What a level is worth

The agreed start at each level with its gear unchanged, a careful player, 300 tries
([`balance/section3_levels.py`](balance/section3_levels.py)). The two boss stand-ins are section 2's.

| Level | Freya HP | Steiner HP | Two Mistodons, won | The long Griffin: length, HP lost |
|---|---|---|---|---|
| 22 | 982 | 1,134 | 76% | 216 s, 178% of each one's HP |
| 23 | 1,026 | 1,184 | 80% | 213 s, 167% |
| 24 | 1,113 | 1,278 | 88% | 198 s, 145% |
| 25 | 1,163 | 1,335 | 89% | 189 s, 131% |
| 26 | 1,215 | 1,395 | 93% | 186 s, 123% |
| 22, with the Ice Lance | 982 | 1,134 | 81% | 176 s, 144% |

- **A level is a cushion, not an edge.** About 5% more HP and almost no more damage: one point of strength
  in the whole four levels. Four levels take the hard fight from 76% to 93%, about four points a level.
- **One step of spear does what two levels do, and makes fights shorter than all four.** That is the
  "levels help less than preparation" target from section 1, measured.
- **So the plan does not have to be exact.** A player a level ahead or behind is inside the difference between
  playing well and playing badly. The bosses are tuned for the planned level, give or take one.

### The plan

| Beat | Where | Level on arriving | Why there |
|---|---|---|---|
| Off the lift | M1 | 22 | agreed in section 1 |
| Half-way along the first crossing | P4, the Windpipe | 23 | a level inside the first twenty minutes, so the fights are seen to give something |
| The Stormroc | P5, the Roost | 24 | agreed in section 1 |
| After the hunters' landing | G2, the Drill Yard | 25 | carried by the two set fights, so it arrives however many birds the player fought |
| Commander Eisenhild | P3, the Shrine | 26 | agreed in section 1 |

### What the fights give

XP is for the pair. Each gets half; one who is down when the fight ends gets none, and the other takes all of
it (the engine's rule), so a pair that keeps losing the same member drifts apart.

| Stretch | Fights | XP a fight, for the pair | The stretch | AP a fight |
|---|---|---|---|---|
| The Long Ledge | 4 set | 1,200 | 4,800 | 3 |
| The Windpipe | 4 set | 1,500 on average | 6,000 | 3 |
| The Roost | 4 set | 1,800 | 7,200 | 3 |
| The Stormroc | 1 | 5,500 | 5,500 | 10 |
| The hunters' landing | 1 | 5,000 | 5,000 | 6 |
| The return crossing | 6 scouts | 2,000 | 12,000 | 4 |
| Commander Eisenhild | 1 | 0 (the credits follow) | 0 | 0 |
| **All** | 21 | | **40,500** | **76** |

Level 26 needs 37,416 for the pair. This gives 40,500, about 8% over, so each level arrives a fight early and
not a fight late. For the yardstick: the stock Griffin gives 1,858 and the Mistodon 2,548.

Where each level arrives (the twelve are set fights since section 4, so this is no longer "for someone who
fights about four times a room"):

| Level | Arrives |
|---|---|
| 23 | the third fight in the Windpipe |
| 24 | the last fight in the Roost, before the Stormroc |
| 25 | the hunters' landing |
| 26 | the fifth scout of six |

And for players who do not follow the plan:

| Player | Fights won on the first crossing | Level at the Stormroc | Level at Eisenhild |
|---|---|---|---|
| The plan | 12 | 24 | 26 |
| Runs from half of them | 6 | 23 | 25 |
| Walks the cleared rooms for twelve random fights more | 24 | 25, nearly 26 | 27 |

- **Within one level of the plan either way.** Running costs a level, which costs about four points in the
  hard fight. It also costs the gil and the AP of those fights, which will hurt more (section 6).
- **Grinding buys one level for about twelve more fights**, and only before the Stormroc: after it the birds
  are gone and the scouts are a fixed six. At the random battles' rate (section 4) twelve fights are about
  70,000 units of walking, some sixteen lengths of the Long Ledge. Never needed, never enough.

**The AP.** In the game an ability can be used as soon as its gear is worn; AP only decides whether it stays
when the gear comes off. So AP is not power here, it is what the player gets to keep.

| By | AP earned | What that keeps |
|---|---|---|
| The Stormroc | 36 | everything worn since the start that costs 30 AP or less: Freya's High Tide and Cover, Steiner's Armor Break, and Bird Killer if its gear was bought at the first stall |
| Leaving the forge after the landing | 52 | |
| Commander Eisenhild | 76 | anything bought at the forge that costs 30 AP or less (Man Eater, HP+10%) |

About three abilities each, kept for good, over the campaign. The stock game gives 2 AP a fight at this point;
3 is what makes the 30-AP abilities land before each boss.

**What the kit sets.** XP, gil and AP per fight: yes (*What the kit can set*). AP is per formation.

### What was asked

1. **Should the Stormroc and the hunters' landing give XP?** The stock game's bosses give none. **Answered:
   yes**, 5,500 and 5,000, a whole level between them. It makes level 25 arrive whatever the player did on
   the ledges, and a won boss fight is seen to pay.
2. **3 AP a fight** where the stock game gives 2? Not answered; kept.
3. **Is one level either way loose enough**, or should the random fights give less and the set fights more?
   Not answered; kept loose.

## 4. The fights on the path, zone by zone

**Agreed 2026-12-09: set fights on the path, with random battles on top** (the owner, asked which of the two:
"Is both an option?", then "Both"). The shorter fight, the six enemies' numbers and the return crossing's gear
were put to the owner as "working numbers unless you say otherwise" and nothing was said, so they stand as
working numbers. Every number is the simulator's, in the agreed setting, 300 tries
a row ([`balance/section4_zones.py`](balance/section4_zones.py); its output is
`balance/evidence/section4-zones.txt`). Two things came out of the work that change the frame, so they come first.

### First: random battles cannot carry the plan

Sections 1 and 3 counted on about twelve random fights in three rooms. The engine's own rule says that will not
happen. Read from its source, and played 20,000 times by [`balance/encounter_rate.py`](balance/encounter_rate.py):

- Nothing can start in the first 2,400 units of walking after entering a room, or after a fight ends.
- After that there is one roll every 960 units. Its chance starts small and climbs with each roll.
- The three rooms are 3,200 to 4,300 units from door to door.

| Walking | Frequency 64 (the stock game's middle value) | 128 | 255 (the most there is) |
|---|---|---|---|
| The Long Ledge or the Roost, door to door | 0.09 fights | 0.18 | 0.34 |
| The Windpipe, door to door | 0.03 | 0.07 | 0.12 |
| One room, walking twice as far (looking around) | 0.4 to 0.6 | 0.7 to 1.0 | 1.0 to 1.3 |
| All three rooms once, door to door | | | 0.8 |
| Units walked for each fight, on average | 7,900 | 6,000 | 4,600 |

The stock game gets its fights from dungeons of ten or twenty rooms. Three rooms cannot give twelve.

**Agreed: the twelve fights are set fights on the path.** Four in each room, each at its own spot, each
happening once: the flock dives when the party reaches it. It is the same kit feature the scouts already need
(a fight started by the room), so nothing has to be invented. Random battles run on top of them (below).

| | Set fights (agreed) | Random battles only, at frequency 255 |
|---|---|---|
| Fights on the first crossing | 12, always | 3 or 4 for a player who looks around; some players would meet none |
| Section 3's level plan | exact | each fight would have to be three times the size and the XP, and luck decides the level |
| Grinding | not possible | possible, by walking up and down |
| What the simulator can check | the whole crossing, fight for fight | an average |
| Running away | still allowed; a fight run from gives nothing and does not come back | allowed |
| Build | twelve spots and twelve story flags (the band from 10400 has room) | three `[encounter]` blocks |

### The random battles on top

Every fight, set or random, puts the engine's distance counter back to the start, and the set fights stand about
1,000 units apart. So on the first pass a random fight almost never gets its 2,400 units of clear walking. They
come when the party walks a room it has already cleared: going back to the stall, or looking around.

| Walking a cleared room | Frequency 64 | **128** | 255 |
|---|---|---|---|
| The Long Ledge or the Roost, door to door | 1 fight in 11 crossings | **1 in 6** | 1 in 3 |
| The Windpipe, door to door | 1 in 30 | **1 in 14** | 1 in 8 |
| Looking around one room (twice as far) | 0.4 to 0.6 fights | **0.7 to 1.0** | 1.0 to 1.3 |

| | Working number | Why |
|---|---|---|
| Frequency, in the Long Ledge, the Windpipe and the Roost | 128 | One trip back to the stall is about a third of a fight more. At 255 the trip starts to be punished |
| What a random fight is | the same battles as that room's set fights, with the same XP, gil and AP | No new enemies. A level by grinding is about twelve fights, some 70,000 units of walking |
| Running away | allowed | Section 1 |
| When they stop | when the Stormroc falls (`stormroc_down`), as the story says | **Supported since:** `[encounter] requires_flag_clear = "stormroc_down"` switches a room's random battles off (*Kit additions*). Without it birds would still attack beside the scouts and in the epilogue |

### Second: "3 to 4 rounds" and "a quarter to a third of one character's HP" do not fit together

Section 1's working target for an ordinary fight asked for both. An enemy gets about as many turns as each
character does, so four rounds of blows that add up to a third of one character's HP are blows of about 70 HP on
someone with 1,000. Nobody would notice them. One of the two has to give.

**Proposed: keep the cost, shorten the fight.** The cost is what the potion budget rests on.

| An ordinary fight | Section 1's working target | Proposed |
|---|---|---|
| Cost to a careful player | a quarter to a third of one character's HP | the same |
| Length | 3 to 4 rounds | 2 to 3 turns each: half a minute to three quarters |
| One enemy blow | about 70 HP | 150 to 350 HP |
| Battle time in the whole campaign | about 50 minutes | about 35 |

### The fights

Each is a copy of a stock battle with its numbers changed. The names are working names.

| Zone | Fight | A copy of | Level | HP each | Its attacks, with their power | The stock enemy |
|---|---|---|---|---|---|---|
| Long Ledge | a Ledge Hawk | Trick Sparrow | 21 | 2,000 | Beak 24, Drain 18 (heals it), Fire 22 | level 5, 191 HP, 12 / 12 / 13 |
| Long Ledge | a Gale Spirit | Zemzelett | 21 | 1,900 | Aero 26, Rainbow Wind 34, White Wind (heals it) | level 20, 1,571 HP, 30 / 39 |
| Windpipe | two or three bats | Seeker Bat | 12 | 650 | Scratch 22, Absorb 18 (heals it), Darkness (blinds) | 594 HP, 20 / 17 |
| Roost | a whirl of four feathers | Feather Circle | 13 | 300 | Tail 15, Blizzara 18 | 619 HP, 20 / 25 |
| Roost | a Griffin | Griffin | 16 | 1,800 | Tail 26, Aero 30, Aera 34; White Wind once, when nearly beaten | 1,470 HP, 29 / 34 / 40 |
| Return | two or three hunter scouts | Soldier | 22 | 750 | Slash 26, Blizzara 22 | level 9, 459 HP, 17 / 18 |

Also changed: the hawk's speed 26 (stock 20), its strength and magic 14, its defences 8; the spirit's speed 24,
strength and magic 13; the scout's speed 22, strength and magic 13, physical defence 14 (stock 10). The feathers'
Trouble Tail loses its Trouble and is a plain blow. Everything not named stays as the stock enemy has it.

| Fight | XP for the pair | Gil | AP |
|---|---|---|---|
| A Ledge Hawk, a Gale Spirit | 1,200 | 350 | 3 |
| Bats | 600 each: 1,200 or 1,800 | 160 each | 3 |
| A whirl of four feathers | 450 each: 1,800 | 110 each | 3 |
| A Griffin | 1,800 | 450 | 3 |
| Hunter scouts | 800 each: 1,600 or 2,400 | 200 each | 4 |

The XP is section 3's (1,200, 1,500 and 1,800 a fight on the first crossing, 2,000 a scout fight, on average), so
the levels arrive where that section put them. The gil comes to about 4,800 on the first crossing and 3,000 on
the return: working numbers until section 6 has prices to set them against. Section 6 set the prices and kept
both.

**The order.** Long Ledge: hawk, spirit, hawk, spirit. Windpipe: four bat fights. Roost: feathers, Griffin,
feathers, Griffin, and then the Stormroc. Return: six scout fights. Two or three bats, and two or three scouts,
are decided by even odds each time (see *What the kit sets* below).

**Carried from section 6 (a working number):** the return's six scout fights stand on the Watch Steps (two) and
in the Roost (four). The Windpipe has none on the way back.

### What each fight costs

**The party each zone is tuned for.** The first crossing: the agreed start exactly, at the planned level (22,
22, 23). The return: level 25 with one step bought since the start, the Ice Lance, the Ice Brand and Chain Mail
on both. That last one is an assumption section 6 has to make true, or the scouts are tuned again.

"Cost" is the HP the pair is hit for in the fight, as a share of one character's maximum.

| Fight | Careful: length | Turns each | Cost | MP spent | Careless: length | Cost |
|---|---|---|---|---|---|---|
| A Ledge Hawk | 31 s | 1.7 | 31% | 30 | 47 s | 48% |
| A Gale Spirit | 37 s | 2.2 | 31% | 34 | 53 s | 49% |
| Two bats | 28 s | 1.7 | 18% | 17 | 40 s | 28% |
| Three bats | 45 s | 2.8 | 39% | 29 | 68 s | 65% |
| A whirl of four feathers | 41 s | 2.6 | 28% | 16 | 47 s | 32% |
| A Griffin | 29 s | 1.8 | 38% | 35 | 59 s | 71% |
| Two scouts | 23 s | 1.2 | 22% | 21 | 22 s | 23% |
| Three scouts | 36 s | 2.2 | 48% | 42 | 35 s | 48% |

Neither player lost any single one of these in 300 tries. The danger is the string of them:

| A zone's fights in a row | Careful, the starting bag | What it uses | Careless, no potions: still standing after each |
|---|---|---|---|
| Long Ledge, 4 | all get through | 3.3 of the 4 Hi-Potions | 100%, 99%, 90%, 40% (2% after a fifth) |
| Windpipe, 4 | all | 3.1 Hi-Potions, 0.7 Potion | 100%, 91%, 63%, 25% (6%) |
| Roost, 4 | all | 3.5 Hi-Potions, 0.5 Potion | 100%, 100%, 97%, 21% (5%) |
| Return, 6 | 95% | the whole bag but 3 Potions | 100%, 99%, 94%, 79%, 53%, 25% |

And the whole first crossing in one go: twelve fights, no rest, no shop, level 22 all the way.

| Player | Still standing after fight 8, 9, 10, 11, 12 |
|---|---|
| Careful, the starting bag | 99%, 91%, 68%, 30%, 10% |
| Careful, and the starting 2,500 gil spent on 12 more Hi-Potions | all get through, with 1 Hi-Potion and 7 Potions left |
| Careless, the starting bag | 28%, 11%, 1%, none, none |

So the starting bag is eight fights for a careful player and about six for a careless one. The crossing asks for
about 2,500 gil of potions more, or for the rests on the way. Section 6 decides which.

Against section 1's targets:

| Target | Result |
|---|---|
| An ordinary fight costs a quarter to a third of one character's HP | 18% to 39% on the first crossing, 30% on average. Scouts 22% and 48%, 35% on average |
| A careless player without potions is wiped within 4 or 5 fights | Yes on the first crossing. On the return a little later (the sixth), because with a new sword plain blows are enough |
| A careful player reaches the next rest with 1 or 2 Hi-Potions of a sensible bag | The Long Ledge alone leaves about 1 of the 4 |

### What preparation buys

| Bought | What it does |
|---|---|
| The Ice Lance, at the first stall | The Ledge's fights cost 28% and 24%, not 31%. A zone uses half a Hi-Potion less |
| Bird Killer on both | The Ledge's fights cost 26% and 24%. With the Ice Lance at the Roost: the Griffin 28% and not 38%, the feathers 18% and not 28%, and both fights over in 24 seconds |
| Eye Drops, for the Windpipe | A careful player uses 2 or 3, and it saves no potions: the bats blind with one attack in five. A comfort, not a need |
| Nothing: still the starting gear at level 25 | Two scouts cost 47%, three cost 98% and take over a minute. Only 27% get through all six on a starting-size bag. The forge is not optional |
| Man Eater, by wearing the Mythril Gloves | Worse, not better: three scouts cost 58% and not 48%. Man Eater alone would make it 43%, but the gloves replace the Silver Gloves, which halve ice, and the scouts cast Blizzara |

This is section 1's "levels help less than preparation", measured: one purchase is worth as much as a level, and
on the return the forge is the difference between crossing and not.

### What the kit sets, and what it does not

- **HP, level, speed, strength, magic, defences, XP, gil, AP:** yes (*What the kit can set*). HP, physical defence
  and AP are played; the rest ride the same edit and are read back from the built file.
- **An attack's power, and taking Trouble off the Trouble Tail:** yes, played.
- **The formations** are all ones the stock battles already have (two or three bats, four feathers, two or three
  soldiers). No enemy is added to a battle.
- **Two or three, by even odds.** A set fight names a battle and the engine rolls the formation by that battle's
  odds. The odds can be set (built, not played): even for the bats and the scouts, and "always the four
  feathers" for the feathers' battle, which also holds formations of its other enemy. Saying "two here, three
  there" exactly needs a small kit addition.
- **A set fight that happens once:** the scouts' mechanism and a story flag each. Built from played parts; twelve
  on one path is new.

### Left out on purpose

- **The Zuu.** It answers a blow by swallowing whoever struck it, out of the fight. In a party of two that is
  half the party. Section 5 can decide whether the Stormroc does it.
- **Attacks that hit both characters:** none in these fights (section 1).
- **Statuses:** one, the bats' Blind. Its cure is 50 gil in the stock game.

### What the simulator guessed or left out

- **The scouts' attack odds are guessed:** an even choice of Slash and Blizzara. The stock soldier's script is not
  one the simulator reads.
- **Attacks the stock scripts keep for a condition are never used here:** the Gale Spirit's Psychokinesis, the
  bats' two stronger Absorbs.
- **Lancer, Reis's Wind and Steiner's sword arts** still run on an estimated length of 6 seconds (*Left open*).
- **Each zone's four fights start on full MP.** The crossing in one go does not, and shows what running dry costs.
- **New in the simulator this section, and not yet laid beside a recording:** the four Breaks, the Blood Sword,
  and Eye Drops with their kin (*Kit additions*).

### What this changed in the earlier sections

- **Section 1:** the ordinary fight is 2 to 3 turns each; the battle time about 35 minutes; the fight count
  comes from set fights and not from a guess at random ones.
- **Section 3:** "about 4 random" is "4 set" in each room. The player who fights twice as many is now one who
  walks cleared rooms for random fights, a long walk.

### What was asked

1. **Set fights on the path, or random battles only?** **Answered: both**, set fights with random battles on
   top.
2. **The shorter fight** (2 to 3 turns each for the same cost), **the six enemies and their numbers, and the
   return crossing tuned for one step of gear.** Not answered; they stand as working numbers, as section 1's
   targets did.

## 5. The two bosses, and the hunters' landing

**Agreed 2026-12-09: the two bosses' size** (the owner, asked whether they are the right size as proposed or
should be harder: "As proposed"). The stand-ins, the landing as four ordinary hunters and no running from any of
the three were put as "working numbers unless you say otherwise" and nothing was said, so they stand as working
numbers. Every number is the simulator's, in the agreed setting, 200 tries
a row ([`balance/section5_bosses.py`](balance/section5_bosses.py); its output is
`balance/evidence/section5-bosses.txt`). The hunters' landing is here too: it is the third fight that is set by
the story, and section 3 gave it a level's worth of XP.

| | The Stormroc | The hunters' landing | Commander Eisenhild |
|---|---|---|---|
| Where | the Roost (battle 31720) | the Drill Yard | the Shrine (battle 31721) |
| The pair's level | 24 | 24 | 26 |
| A copy of | the Griffin's battle | the soldiers' battle, its formation of four | Beatrix's third fight |
| XP for the pair | 5,500 | 5,000 (1,250 a hunter) | none: the credits follow |
| AP | 10 | 6 | none |
| Gil | 3,000 (section 6; first 1,500) | 1,500 (375 a hunter) | none |
| Running away | no | no | no |

XP and AP are section 3's. The gil is section 6's: 3,000 from the Stormroc is what lets the pair buy the forge's
gear on arriving.

### The Stormroc

One enemy, and no attack of hers hits both characters.

- **Her turns:** Tail (a blow on one), Aero and Aera (wind on one), each one time in three.
- **Under half her HP** an Aero becomes an Aera: Tail one time in three, Aera two.
- **The first time she is hit under an eighth of her HP** she heals 2,833 with White Wind, once. It is the stock
  Griffin's own habit, seen in the recorded fights.

**Changed by section 7 (agreed 2026-12-09): she uses her tail one time in two.** Tail 2, Aero 1, Aera 1; under
half her HP, Tail and Aera evenly. Her numbers stay. The tables below are as first measured. With the change
the tuned party wins 92% and not 90%, in the same 4 minutes, and in the stock battle setting 60% and not 29%.

| | The Stormroc | The stock Griffin |
|---|---|---|
| Level | 24 | 16 |
| HP | 8,500 | 1,470 |
| Speed | 24 | 23 |
| Strength and magic | 13 | 12 |
| Defence, magic defence | 10, 10 | the same |
| Tail, Aero, Aera (power) | 32, 32, 42 | 29, 34, 40 |

| One blow | On Freya, in the back row | On Steiner |
|---|---|---|
| Tail | about 175 | about 350 |
| Aero | about 345 | about 345 |
| Aera | about 495, over two fifths of her HP | about 495 |

What the pair does back: Freya's Lancer about 810 and her Jump about 940; Steiner's blow with the Mythril
Sword about 350.

| The pair | Careful: wins | Length | Turns each | A character falls | Uses | Careless: wins |
|---|---|---|---|---|---|---|
| The start as agreed | 72% | 5 min | 16 | 0.75 times a fight | 3.9 Hi-Potions, 4.9 Potions, 1.1 Phoenix Downs | never |
| **With the Ice Lance** (tuned for this) | **90%** | 4 min | 14 | 0.36 | 3.7, 3.2, 0.6 | never |
| Ice Lance, Bird Killer on both | 97% | 3 min 15 s | 12 | 0.12 | 3.5, 1.3, 0.2 | never |
| With the Ice Lance, and 4 Hi-Potions and 2 Phoenix Downs more | 99% | 4 min | 14 | 0.07 | 5.1, 0.2, 0.1 | never |
| With the Ice Lance, arriving on half MP | 66% | 5 min | 15 | 0.86 | 3.8, 5.3, 1.2 | never |

### The hunters' landing

Four hunters at once, and they are the hunter of section 4's scouts with nothing changed but the XP: level 22,
750 HP each, Slash 26 and Blizzara 22. The pair meets them here first, four together and fresh from the forge
and the save moogle in the same yard, and then in twos and threes on the way back.

| The pair | Careful: wins | Length | Turns each | Cost, as a share of one character's HP | Uses | Careless: wins |
|---|---|---|---|---|---|---|
| **One step up** (tuned for this) | always | 58 s | 3.6 | 109% | 0.6 Hi-Potion | always, at a cost of 89% |
| Still the starting gear | 99% | 1 min 40 s | 6.3 | 222% | 1.9 Hi-Potions | 2% |

It is not a boss and is not meant to be one. It costs three ordinary fights' worth, and what it teaches is the
forge standing next to it: in the starting gear a player who only attacks loses 98 times in 100.

### Commander Eisenhild

One enemy, and no attack of hers hits both characters.

- **Her turns:** Attack (a blow on one) half the time, Thunder Slash a quarter, Shock a quarter. Shock is the
  one to fear: about half a character's HP.
- **The first time she is hit under half her HP** she heals about 870 with Cura, once. The stock fight's own.
- **How the fight ends.** The stock fight ends itself: when 10,000 of her HP are left, her script closes the
  battle as a win. So in the game her HP is 25,000 and the fight is won by taking 15,000 off.

**Changed by section 7 (agreed 2026-12-09, after the Regen check): 14,000 HP to take off, not 15,000**, so
24,000 in the game. The pair's skills were timed in the game and two of them are slower than the simulator had
them; with the real lengths the tuned party won 73% against 15,000 and wins 79% against 14,000. Her other
numbers stay, but for her speed: **24, not 30** (agreed 2026-12-22, once her own attacks were timed: *Left open*). The tables below are as first measured, against 15,000 and with the estimated lengths.

| | Commander Eisenhild | The stock Beatrix, third fight |
|---|---|---|
| Level | 26 | 19 |
| HP to take off | 15,000 | 5,709 |
| Speed | 30 | 48 |
| Strength and magic | 13 | 12 |
| Defence, magic defence | 10, 12 | 10, 14 |
| Attack, Thunder Slash, Shock (power) | 28, 34, 52 | 29, 46, 81 |

| One blow | On Freya, in the back row | On Steiner |
|---|---|---|
| Attack | about 120 | about 260 |
| Thunder Slash | about 375 | about 375 |
| Shock | about 645, over half her HP | about 645 |

What the pair does back, one step up: Freya's Lancer about 810 and her Jump about 940; Steiner's blow with the
Ice Brand about 885.

| The pair | Careful: wins | Length | Turns each | A character falls | Uses | Careless: wins |
|---|---|---|---|---|---|---|
| Still the starting gear | 20% | 6 min | 19 | 1.7 times a fight | nearly the whole bag: 4.0 Hi-Potions, 8.2 Potions, 2.1 Phoenix Downs | never |
| **One step up** (tuned for this) | **81%** | 3 min 45 s | 14 | 0.48 | 3.6 Hi-Potions, 3.8 Potions, 0.7 Phoenix Down | never |
| One step up, Mythril Gloves and Man Eater | 92% | 2 min 35 s | 10 | 0.19 | 2.9, 1.1, 0.3 | 8% |
| One step up, and 4 Hi-Potions and 2 Phoenix Downs more | 98% | 3 min 35 s | 13 | 0.12 | 5.0, 0.5, 0.2 | never |
| One step up, arriving on half MP | 46% | 5 min | 15 | 1.2 | 3.8, 5.5, 1.5 | never |

Against her the Mythril Gloves are plainly better: nothing she does is ice, so the Silver Gloves give nothing
up (section 4 found the opposite against the scouts).

### Against section 1's targets

| Target | The Stormroc | Commander Eisenhild |
|---|---|---|
| A careful player wins about 8 tries in 10 | 90% rested, 66% on half MP | 81% rested, 46% on half MP |
| 10 to 14 turns each | 14 | 14 |
| One character usually falls once | in about one fight in three | in about one fight in two |
| A careless player loses more than 8 in 10 | always loses | always loses |

### What the two bosses hang on

- **MP at the door.** Both are tuned for a pair that walks in rested: full HP and MP and a starting-size bag. On
  half MP, which is what a Tent gives, the Stormroc drops from 90% to 66% and Eisenhild from 81% to 46%. Freya's
  Lancer and Reis's Wind are most of what makes a careful player careful. So section 6 has to settle it: a
  full rest at the save point before each boss (the small kit addition under *Kit additions*), or Ethers the
  pair can afford, or both bosses come down.
- **Potions.** Four Hi-Potions and two Phoenix Downs more, 1,100 gil at the stock game's prices, make either
  boss nearly safe (98% and 99%). Section 1 said the potion budget is the difficulty dial; here it is.
- **Gear.** The Stormroc can be beaten in the starting gear (72%); Eisenhild cannot (20%). That is on purpose:
  the forge stands between them.

### What the kit sets, and what it does not

- **The numbers** (HP, level, speed, strength, magic, defences, attack powers, XP, gil, AP): yes.
- **No running away:** a switch on the copied battle. Built; not played.
- **The Stormroc's change under half her HP** is a branch written by hand into her script. Supported and played
  as a kind of edit, slow to write. The ready-made "phase" block cannot do it: it forces one single attack above
  the line as well as below. With section 7's tail change the same branch chooses her attack above the line too.
- **Her White Wind** is the stock script's. Nothing to do.
- **Eisenhild's HP of 25,000** and the win at 10,000 left: her stock script already works that way.
- **Two things in her stock script have to go**, each one number changed in it (built; I have no record of
  that kind of edit played): the stock fight ends itself after her tenth turn whatever her HP; and her last act,
  Climhazzard, leaves the party on 1 HP as the battle closes, which is wrong for a fight the party has won.
  Her "Talk" action can stand in its place.
- **The landing** uses the soldiers' battle's own formation of four, as a second copy so that it can pay 1,250
  XP a hunter where the scouts pay 800.
- **The stand-ins' looks** (a Griffin, Beatrix) are stock models; a recolour is supported.

### Left out on purpose

- **Swallow.** The Zuu's answer to a blow would have fitted a giant bird, but it takes a character out of the
  fight, and with two characters the fight is then one against one. Not used.
- **An attack that hits both.** Section 1 allowed the bosses one. Neither stock battle has one once
  Climhazzard goes, and both fights reach their targets without.
- **A status.** Neither boss uses any.

### What the simulator guessed or left out

- **The hunters' attack odds are guessed** (section 4).
- **Eisenhild's Cura** is played as an answer to the blow that takes her under half; her stock script casts it
  on her next turn. Her Attack, Thunder Slash and Shock use estimated lengths (4 s and 8 s); the Stormroc's
  three attacks are measured.
- **Phases are new in the simulator** and have not been laid beside a recording (*Kit additions*).
- **Trance is half simulated** (*Left open*). Each character will likely Trance once in a fight this long,
  which helps the pair: the real odds are a little better than these.

### What was asked

1. **Are the two bosses the right size?** A rested, careful pair with one purchase behind it wins the Stormroc
   9 times in 10 and Eisenhild 8 in 10; a careless pair wins neither. **Answered: as proposed.**
2. **The stand-ins** (a Griffin for the Stormroc, Beatrix for Eisenhild), **the landing as four ordinary
   hunters, and no running from any of the three.** Not answered; they stand as working numbers.

## 6. The two shops and the rest points

**Agreed 2026-12-09: the bosses stay as agreed** (the owner, asked whether they should stay now that a full bag
wins them nearly always: "Keep as agreed"). The rests, the third moogle, the three shelves, the Tent at 400 gil
and the Stormroc's 3,000 gil were put as "working numbers unless you say otherwise" and nothing was said, so
they stand as working numbers. The numbers come from walking the whole campaign with one pair
and one purse: every set fight of sections 4 and 5 in order, every rest, and what a player buys where, 200 tries
a shopper ([`balance/section6_economy.py`](balance/section6_economy.py); its output is
`balance/evidence/section6-economy.txt`). A try that loses a fight stops there, as a Game Over does.

### The rests

| Where | What it gives | Cost | The kit |
|---|---|---|---|
| The Rain Hall (M3) | a bed: all HP and MP, statuses gone | free | a small addition, not built |
| Mobell, the Cloister (M2) | save; a Tent | a Tent | played |
| **A third save moogle, at the Roost end of the Windpipe (P4)** | save; a Tent; a small shop | a Tent | save and Tent played; a moogle's shop built, no record of it played |
| The barracks, the Drill Yard (G2) | a bed, until the hunters land | free | the same small addition |
| Mothie, the Drill Yard (G2) | save; a Tent; still there when the airship has landed | a Tent | played |

A Tent gives back half of maximum HP and MP to the living, as in the stock game. Two Tents are a full rest.

Why:

- **The Windpipe's moogle is what the agreed Game Over asks for.** Section 1 wanted a save no more than one
  room before each boss. From the Roost end of the Windpipe the Stormroc is in the next room on the way out,
  and on the way back Eisenhild is in the next room too, the length of the tunnel away.
- **So the return's six scout fights stand on the Watch Steps and in the Roost** (two and four, a working
  split), **and the Windpipe is quiet on the way back.** Nothing then stands between the last save and Eisenhild
  but the walk and the standoff.
- **It settles what section 5 left open.** Both bosses hang on the MP the pair walks in with. With two Tents at
  that moogle the pair is at 99% and 100% of its MP at the two doors. A player who uses one Tent and not two
  wins Eisenhild 58 times in 100, not 81.
- **Beds are free and Tents are not,** because the beds are at the two hubs, far from either boss, and the
  moogle is at the door.
- **Eight fights come before the first Tent** (the Long Ledge and the Windpipe). The pair arrives at the
  moogle on 42% of its MP with one Hi-Potion left of eight, and nobody lost one of those fights in 200 tries.
  The Rain Hall's bed is two rooms behind the Ledge for a player who wants it.

What it asks of the rooms and the story:

- **A third moogle.** The plan says Mobell and Mothie are the only two who have been talking all along. Who
  the one in the Windpipe is, is for the story to say.
- **Margit's forge and Mothie still serve in the yard with the airship on it,** until the pair leaves by the
  gate. The walk buys there after the landing.
- **A second try at Eisenhild watches the standoff again.** It should be short.

### The shops

Every price is the stock game's but the Tent's. The second number is what a piece costs once the piece it
replaces is sold (the game buys back at half).

| | Price | The stall (M2) | The Windpipe's moogle | The forge (G2) |
|---|---|---|---|---|
| Potion | 50 | yes | yes | yes |
| Hi-Potion | 200 | yes | yes | yes |
| Phoenix Down | 150 | yes | yes | yes |
| Eye Drops | 50 | yes | yes | yes |
| Tent | **400** (stock 800) | yes | yes | yes |
| Ice Lance (attack 31; Freya) | 2,430; 1,630 | yes | | yes |
| Chain Mail (defence 12; lends Bird Killer and HP+10%) | 1,200; 800 | yes | | yes |
| Ice Brand (attack 35; Steiner; lends Mental Break) | 3,780; 3,130 | | | yes |
| Mythril Helm (magic defence 11) | 1,000; 700 | | | yes |
| Mythril Gloves (lend Man Eater) | 980; 620 | | | yes |

Why:

- **A Tent at 400, so a full rest costs 800,** the stock price of one Tent. At 800 each the campaign's Tents
  would cost about 3,800 gil and the purse below would not carry them.
- **The stall has two first purchases of the same size and the same worth.** The 2,500 gil of the start buys
  one of them and four Hi-Potions (table below).
- **The forge sells the step the second half is tuned for,** and two extras that are a real choice (the walk,
  below). It also sells the stall's spear and mail, so nobody is shut out of the gear the return needs.
- **Nothing on a shelf is a second step.** One spear, one sword, one coat of mail.

What each piece is worth against the boss it is for, rested, with the starting bag:

| At the Stormroc, level 24 | Careful: wins | Length | Careless: wins |
|---|---|---|---|
| The Ice Lance (section 5's party) | 90% | 4 min | never |
| Chain Mail on both with its Bird Killer, the old spear | 92% | 3 min 50 s | never |
| Both | 96% | 3 min 15 s | never |

| At Commander Eisenhild, level 26 | Careful: wins | Length | Careless: wins |
|---|---|---|---|
| One step up: Ice Lance, Ice Brand, Chain Mail on both (section 5's party) | 81% | 3 min 45 s | never |
| And a Mythril Helm on both | 90% | 3 min 30 s | never |
| And the Mythril Gloves with Man Eater | 92% | 2 min 35 s | 8% |

Not sold, on purpose:

| Left off the shelves | Why |
|---|---|
| Bronze Armor (650 gil) | It halves wind. With it the Stormroc is won 100 times in 100, and 57 in 100 by a careless pair |
| Thunder Gloves | They halve Thunder Slash: Eisenhild 96%, and nothing before her tells a player to buy them |
| The Blood Sword | Its blows heal Steiner: a careless pair beats Eisenhild 74 times in 100 |
| Ether | MP is the rests' job. At the stock 2,000 gil nobody buys one; cheap, it would replace the Tents |
| Anything that teaches Level Up, Ability Up or Auto-Potion | Section 2. None of the ten things above does |
| A better spear or sword than these | One step each is what sections 4 and 5 are tuned for |
| Yellow Scarf | Chain Mail already lends Bird Killer, to both |
| Antidote, Echo Screen, Remedy | No fight uses what they cure |

White Draw comes with the Ice Lance and is harmless: 36 MP of Freya's for about 23 MP to each of the two.

### The money

| What pays | Gil |
|---|---|
| The start | 2,500 |
| The first crossing's twelve fights | about 4,780 (section 4) |
| The Stormroc | **3,000** (section 5 had 1,500 as a working number) |
| The hunters' landing | 1,500 |
| The return's six fights | about 3,000 |
| In all | about 14,800 |

Why the Stormroc pays 3,000: the pair then reaches the forge with 5,731 gil (least 4,940), and one step up
costs 4,730 there, so everyone can buy all of it before the hunters land. At 1,500 the average purse would be
about 4,200: the sword and one coat of mail.

Where it goes, for the plain shopper who finishes (the Ice Lance at the stall; the Ice Brand and Chain Mail for
both at the forge):

| | Gil |
|---|---|
| Gear | 6,360 |
| Potions, Phoenix Downs, Eye Drops | 4,940 |
| Tents (5.7 used; the first is the one in the starting bag) | 1,880 |
| Left at the end | 1,570 |

The purse along the way, the same shopper:

| Where | Gil in hand | Least in 200 | Hi-Potions, Potions, Phoenix Downs | HP, MP |
|---|---|---|---|---|
| Leaving the monastery, the Ice Lance bought | 20 | 20 | 8, 10, 3 | full |
| Reaching the Windpipe's moogle, eight fights on | 3,019 | 2,700 | 0.8, 9.4, 3.0 | 82%, 42% |
| Before the Stormroc, rested, the bag bought back to its starting size | 2,728 | 1,940 | 4, 10, 3 | 100%, 99% |
| Reaching the forge | 5,731 | 4,940 | 0.1, 4.5, 2.8 | a bed |
| Leaving the yard, one step up bought, the bag filled for the road | 392 | 0 | 5.9, 8.8, 3.0 | full |
| Before Eisenhild, rested, the bag bought back | 1,574 | 410 | 3.9, 10, 3 | full |

### What the walk shows

Eight careful shoppers. "Without one loss" is the share that plays the whole campaign and never sees Game Over.

| The shopper | Wins the Stormroc | Wins Eisenhild, of those who reach her | Without one loss |
|---|---|---|---|
| **The plain one:** Ice Lance at the stall; Ice Brand and Chain Mail for both at the forge | 92% | 81% | 74% |
| Chain Mail for both at the stall; Ice Brand and Ice Lance at the forge | 92% | 82% | 76% |
| Only potions at the stall; all four pieces at the forge | 66% | 81% | 50% |
| The plain one, with one Tent before a boss and not two | 90% | 58% | 52% |
| The plain one, buying nothing at the forge | 92% | 31% | 21% |
| The plain one, and Mythril Helms at the forge | 92% | 88% | 72% |
| The plain one, and the Mythril Gloves at the forge when the purse allows (a third of tries) | 92% | 85% | 71% |
| **The plain one, filling the bag before each boss** (8 Hi-Potions, 5 Phoenix Downs) | 100% | 97% | 92% |

- **The plain shopper meets section 5's bosses as agreed:** 92% and 81%.
- **The first purchase is a real choice and both answers are right.** Skipping it costs a third of the tries at
  the Stormroc.
- **The forge is not optional** (31%), **and neither is the second Tent** (58%).
- **The forge's extras are paid for out of the return's potions.** The helms make Eisenhild 88% and not 81%,
  but that shopper leaves the yard with 2 Hi-Potions and not 6, and loses a scout fight on the way 11 times in
  100. Over the whole campaign the extras come out even: 72% and 71% against 74%.
- **A careless player** who shops the same way gets to the Stormroc 88 times in 100 and never beats her.

### The bag decides the bosses, and the purse cannot stop it

Before each boss, rested and with the bag bought back to its starting size, the plain shopper still holds 2,728
and 1,574 gil. Spent on potions, that is the last row above: **the Stormroc won 100 times in 100 and Eisenhild
97.** It has a cost (less to spend at the forge, a thinner bag on the return, a scout fight lost 5 times in
100), but it is plainly the better way to play.

A tighter purse was walked to see whether it changes that. The road paid about 40% less and the Stormroc 5,200,
so the money came after the boss and not before it:

| | The purse as proposed | The tighter purse |
|---|---|---|
| Spare gil before the Stormroc, before Eisenhild | 2,728 and 1,574 | 869 and 854 |
| The least anyone had | 1,940 and 410 | 140 and 0 |
| The plain shopper: the two bosses, without one loss | 92%, 81%, 74% | 92%, 81%, 74% |
| The shopper who fills the bag as far as the purse goes | 100%, 97%, 92% | 100%, 97%, 96% |

**It changes nothing.** 850 gil is three Hi-Potions and a Phoenix Down, and that is enough. A purse tight enough
to stop it would leave an unlucky pair unable to buy back even the starting bag: the least purse before
Eisenhild is already nothing. So the purse stays as proposed, where the spare is also the way out of a save made
with a thin bag.

What it means: section 5's 9 in 10 and 8 in 10 are for a pair that walks in with four Hi-Potions. A pair that
plays as well as the simulator's careful player and walks in with eight wins nearly always. Two things to weigh:

- **The careful player is the best case.** It never forgets Regen, never heals late, never picks the wrong
  target. A careless pair wins neither boss with any bag. A real player is somewhere between.
- **The other way is to size the bosses for a full bag:** tune them so that the pair with eight Hi-Potions wins 9
  in 10 and 8 in 10. Then the pair with four wins well under that, and a first try that fails is answered by
  the shop at the moogle. That reopens section 5's numbers.

### Against section 1's targets

| Target | Result |
|---|---|
| A careful player arrives at the next rest with 1 or 2 Hi-Potions of a sensible bag | Yes: one of eight left at the Windpipe's moogle. The stretch is two zones, not one |
| A boss, careful player: about 8 tries in 10 | 92% and 81% with the starting-size bag; 100% and 97% with a full one |
| A boss, careless player: loses more than 8 in 10 | Loses always |
| Grinding is never needed | Not needed: the set fights alone pay for one step up, the Tents and the potions |
| Levels help less than preparation | The forge is 81% against 31%, the second Tent 81% against 58%, a fuller bag 97% against 81% |

### What the kit sets, and what it does not

- **A shop and what it sells:** yes, played. Opened from a moogle's menu: built; I have no record of it played.
- **A save moogle with a Tent:** yes, played.
- **An item's price:** yes; built on the same table edit as a played change (a weapon's power). I have no record
  of a price itself played. **Item prices are per mod folder:** a 400 gil Tent is 400 gil for every campaign in
  that folder. One more reason for a folder of its own (*Left open*).
- **What a fight pays:** yes.
- **Selling:** the game's own shop buys back at half price. Nothing to do.
- **A bed:** not built. A small addition (*Kit additions*). Until then a Tent is what there is.

### What the walk guessed or left out

- **Random battles are not in it.** They come only when a cleared room is walked again, and pay like the set
  fights.
- **Levels arrive where section 3 put them;** the walk does not count XP.
- **No support ability is switched on that sections 4 and 5 did not switch on.** Chain Mail's HP+10% stays off,
  and its Bird Killer is on only for the shopper who buys it at the stall. The real odds are a little better.
- **The shopper buys in a fixed order** and sells only the piece it replaces. It buys Hi-Potions before Eye
  Drops at the start, so in 78 tries of 100 someone reaches the Windpipe's moogle blind. Section 4 measured
  that as a comfort, not a need.
- **A Tent is used** before a boss when anyone is under 95% of HP or MP, and on the road under 75%.
- **The scouts' attack odds are still guessed** (section 4).

### What this changed in the earlier sections

Carried on 2026-12-09, each as a working number.

- **Section 1:** the save before each boss is the Windpipe's moogle.
- **Section 2:** 2,500 gil and that bag are the right size: one of the two first purchases and four Hi-Potions.
- **Section 4:** the return's six scout fights stand on the Watch Steps (two) and in the Roost (four); the
  Windpipe has none.
- **Section 5:** the Stormroc pays 3,000 gil, not 1,500.

### What was asked

1. **A pair that fills the bag before each boss wins nearly always (100% and 97%). Keep the bosses as agreed,
   or size them for a full bag?** **Answered: keep them as agreed.** The 9 in 10 and 8 in 10 are for a pair that
   walks in with a starting-size bag; the spare gil stays, as the way out of a save made with a thin one.
2. **The rests, the third moogle, the three shelves, the Tent at 400 gil and the Stormroc's 3,000.** Not
   answered; they stand as working numbers.

## 7. A check of the whole

**Agreed 2026-12-09: the plan as checked, with the Stormroc's tail change** (the owner, asked "Is the plan
agreed as checked, with the Stormroc's tail change?": "Agreed"). The game checks were listed and not asked
for; none is run without a yes. The finished campaign walked end to end: section 6's walk with
every fight timed, the XP counted, three more kinds of player and the stock battle setting beside the agreed
one, 200 tries a row ([`balance/section7_whole.py`](balance/section7_whole.py); its output is
`balance/evidence/section7-whole.txt`). It turned up one thing the plan rests on, one thing section 1 got
wrong, and one small change.

### The campaign on one page

| Beat | Where | Level | Fights | Each pays: XP for the pair, gil, AP | Rest and shop |
|---|---|---|---|---|---|
| Off the lift | the Cloister, the Rain Hall | 22 | none | 2,500 gil and the starting bag | the stall; Mobell; a bed |
| The Long Ledge | P2 | 22 | 4: hawk, spirit, hawk, spirit | 1,200; 350; 3 | |
| The Windpipe | P4 | 23 from the third | 4: two or three bats | 600 a bat; 160 a bat; 3 | a moogle at the Roost end: save, Tent, potions |
| The Roost | P5 | 24 after the last | 4: feathers, Griffin, feathers, Griffin | 1,800; 440 or 450; 3 | one room back to that moogle |
| **The Stormroc** | P5 | 24 | 1: 8,500 HP | 5,500; 3,000; 10 | |
| The Drill Yard | G2 | | none | | the forge; Mothie; a bed |
| **The hunters' landing** | G2 | 24, then 25 | 1: four hunters | 5,000; 1,500; 6 | the forge and Mothie still serve |
| The return | P6 and P5 | 26 from the fifth | 6: two or three scouts | 800 a scout; 200 a scout; 4 | the Windpipe's moogle |
| **Commander Eisenhild** | P3 | 26 | 1: 14,000 HP to take off (15,000 until the Regen check) | nothing: the credits follow | |
| **All** | | 22 to 26 | 21 | 40,500 XP; about 12,300 gil on top of the 2,500; 76 AP | |

### How long

| | Section 1 said | The walk |
|---|---|---|
| Fights | 21 | 21 |
| Time in the fights themselves | about 35 minutes | **19 minutes** (25 in the stock setting) |
| With each battle's opening, its victory and its reward screens | | about 28 minutes: my estimate of 25 seconds a fight, not measured |
| A first play | about 2 hours | nearer 1 h 40, if the hour of walking and talking holds. Nobody has timed that hour |

| Stretch | Minutes | A fight |
|---|---|---|
| The Long Ledge | 2.1 | 31 s |
| The Windpipe | 3.0 | 45 s |
| The Roost | 2.2 | 34 s |
| The Stormroc | 3.9 | |
| The hunters' landing | 1.0 | |
| The return | 3.3 | 33 s |
| Commander Eisenhild | 3.7 | |

Section 1's 35 minutes was a count of fights times a guess at their length. A Game Over adds its fight again.

### How hard: who wins

The plain shopper of section 6 (the Ice Lance, then the Ice Brand and Chain Mail for both), in the agreed
setting, played five ways. **No Regen** is the careful player who never casts Reis's Wind. **Heals late** is the
careful player who heals a character under a third of its HP, not under half. **Middling** does both and never
uses a Break. "Game Overs" is how many a playthrough sees if every lost fight is tried again until it is won.

| The player | The bag at a boss | Wins the Stormroc | Wins Eisenhild | Without one loss | Game Overs |
|---|---|---|---|---|---|
| Careful | starting size | 92% | 81% | 74% | 0.3 |
| Careful | full | 100% | 97% | 92% | 0.1 |
| Heals late | starting size | 98% | 85% | 82% | 0.2 |
| Heals late | full | 100% | 95% | 92% | 0.1 |
| No Regen | starting size | 26% | 6% | 2% | 18 |
| No Regen | full | 86% | 51% | 34% | 1.4 |
| Middling | starting size | 24% | 6% | 2% | 18 |
| Middling | full | 72% | 36% | 22% | 2.3 |
| Careless | starting size | never | | never | |

- **The bosses hang on Reis's Wind.** Take it away from the careful player and the Stormroc goes from 92% to 26%
  and Eisenhild from 81% to 6%. One cast gives the pair about 1,100 HP over its minute: more than two Hi-Potions,
  for one turn and 12 MP. In the short fights on the path it changes nothing (section 2); in a four-minute fight
  it is worth more than the whole bag.
- **The simulator's Regen had never been laid beside a recording** when this was written: how often it ticks,
  how much and for how long were the engine's own rules read from its source, and the careful player's 9 in 10
  rests on those three numbers. **Checked in the game since: they are the game's** (*After the Regen check*).
- **The player has to be told.** Freya starts with Reis's Wind, but nothing in the plan says it is what keeps
  the pair alive. One line from someone at the monastery would do. For the story.
- **A full bag is what gives a player who never casts it a fair fight:** 86% and 51%. This is the other side of
  section 6's finding. Only the player who does both wins nearly always.
- **Healing later is not worse.** Healing at half wastes turns on a character who was not about to fall.

### The stock battle setting

Section 1 took the owner's reading that the stock setting "shouldn't be too far off", and the first-look fights
agreed to within three points. The finished bosses do not.

| | The agreed setting | The stock setting |
|---|---|---|
| Careful, starting-size bag: the Stormroc, Eisenhild, without one loss | 92%, 81%, 74% | **30%**, 90%, 26% |
| Careful, full bag | 100%, 97%, 92% | **60%**, 100%, 45% |
| Middling, full bag | 72%, 36%, 22% | 34%, 73%, 15% |
| The first crossing's twelve fights | nobody lost one | nobody lost one; the Windpipe's take 74 s and not 45 |
| Time in the fights | 19 minutes | 25 minutes |

- **The Stormroc is the one fight that breaks.** Her Aero and Aera are long (9 and 11 seconds). When commands
  play together they slow only her. One at a time they hold the pair's turns as well, so the pair gets fewer
  turns for each of hers.
- **Eisenhild is a little easier one at a time,** most likely for the same reason turned round: she is the fast
  one, and waiting her turn costs her more than it costs the pair.
- **The stock setting in the simulator has never been laid beside a recording.** Every recorded fight was in the
  agreed one.

**One change is proposed for it: the Stormroc uses her tail one time in two, not one in three** (Tail 2, Aero
1, Aera 1; under half her HP, Tail and Aera evenly, where section 5 has one to two). Her numbers stay. The same
party against her alone:

| The Stormroc | Together, starting bag | Together, full bag | One at a time, starting bag | One at a time, full bag |
|---|---|---|---|---|
| As section 5 has her | 90% | 99% | 29% | 62% |
| With the tail change | 92% | 100% | 60% | 89% |

Nothing moves in the agreed setting (the same length too, 4 minutes), and the stock setting gets a fight that
can be won: for the careful plain shopper the whole campaign without one loss goes from 26% to 49%. It is the
same hand-written branch in her script that section 5 already needs, a little longer.

**For the release notes,** in place of section 1's line: the campaign is balanced for Memoria's simultaneous
battle mode; in the stock mode the ordinary fights and Eisenhild play much the same, the Stormroc is plainly
harder (about 6 in 10 for a careful player), and battles run a third longer.

### The levels

| | The Stormroc | Eisenhild | Without one loss |
|---|---|---|---|
| Every level one late | 76% | 70% | 50% |
| On the plan | 92% | 81% | 74% |
| Every level one early | 96% | 91% | 87% |

- **The plan holds when the XP is counted.** By the engine's rule (a fight's XP is split between those standing
  when it ends) both are level 24 on reaching the Stormroc in every try, and both are 26 on reaching Eisenhild
  in 95 of 100. In the other 5 one of them is a level short: it was down when a fight ended.
- **A level is worth more at the finished bosses than section 3 measured on the stand-ins:** 4 to 16 points,
  not about 4. It is still small beside how the fight is played (Reis's Wind: 66 points).

### Against section 1's targets

| Target | Result |
|---|---|
| About 2 hours, about 20 fights | 21 fights; the battles are 19 minutes of fighting, so nearer 1 h 40 |
| An ordinary fight: 2 to 3 turns each, a quarter to a third of one character's HP | 1.2 to 2.8 turns; 18% to 48%, about a third on average (section 4) |
| A careless player is wiped within 4 or 5 fights without potions | yes without potions (section 4); with the shops such a player reaches the Stormroc 88 times in 100 and never beats her |
| A careful player reaches the next rest with 1 or 2 Hi-Potions of a sensible bag | one of eight left at the Windpipe's moogle, after two zones |
| A boss, careful player: about 8 in 10; 10 to 14 turns each; one character usually falls once | 92% and 81%; 14 turns each; one falls in a third and in half of the fights |
| A boss, careless player: loses more than 8 in 10 | always loses |
| Grinding is never needed and never enough | holds: the set fights alone carry the levels and the purse |
| Levels help less than preparation | a level 4 to 16 points; the forge 50; the second Tent 23; Reis's Wind 66 |
| Plain Game Over, a save one room before each boss | the Windpipe's moogle |

### What is still a working number

Agreed by the owner in so many words: the size and levels, the battle setting, plain Game Over (1); the lean
start (2); the level plan and XP from the two set fights (3); set fights with random battles on top (4); the two
bosses' size (5); the bosses staying as they are (6). Everything else was put as "a working number unless you
say otherwise":

| Section | Working numbers |
|---|---|
| 1 | the "how hard" targets |
| 2 | stats as the engine builds them; the bag and 2,500 gil |
| 3 | 3 AP a fight; one level of looseness |
| 4 | the shorter fight; the six enemies' numbers; the return tuned for one step of gear; random battles at frequency 128 |
| 5 | the stand-ins (a Griffin, Beatrix); the landing as four hunters; no running from the three |
| 6 | the beds and the Tents; the third moogle; the three shelves; the Tent at 400 gil; the Stormroc's 3,000 gil; the return's scouts on the Watch Steps and in the Roost |

### What has to happen before these numbers go into rooms

**In the kit, not built:**

| Addition | For | Size |
|---|---|---|
| A bed: a free full rest | the Rain Hall, the barracks (section 6) | small |
| Random battles that stop on a story flag | the birds stop when the Stormroc falls (section 4) | small |
| A set fight that names its formation | "two bats here, three there" exactly (section 4) | small, and optional: without it the odds decide |

**In the running game, each with the owner's yes first** (the other session uses the game):

| Check | Why |
|---|---|
| ~~One long fight with Reis's Wind up, recorded~~ | **done 2026-12-09:** Regen's tick, amount and length are the simulator's (*After the Regen check*) |
| The same fight one command at a time | the stock setting has no recording at all |
| ~~The pair's skills~~ and Eisenhild's attacks, timed | the skills: **done on the same run** (Reis's Wind, Lancer, Armor Break, Minus Strike). Still on an estimate: Mental Break, and her three attacks (4 and 8 seconds) |
| The scouts' attack odds | guessed as even (section 4) |
| The start in the Lift Landing (section 2): the four known abilities, the bag, the purse; magic stones after loading a save | built or read from source, not seen |
| Built and never played: a moogle's shop row, an item's price, the no-running switch, a battle's formation odds, the one-number edits to Beatrix's script, the Stormroc's hand-written branch | each rides on played parts |

**What the simulator cannot say:** Trance is half in (Steiner's, not Freya's), and each will Trance about once
in a boss fight, to the pair's good. Phases, the Breaks, the cure items and the stock battle setting are built
from the engine's source and have no recording beside them.

**For the story and the rooms** (not this document's to write): the third moogle; a line that tells the player
about Reis's Wind; the forge and Mothie serving while the hunters hold the yard; a short standoff, since a second
try at Eisenhild sees it again; the scouts' places on the return; the README's Battles line.

### After the Regen check (2026-12-09)

The owner's yes: "run it". One run of the test harness, five minutes, on the scratch room (30975, taken out
again): [`balance/bench/regen_check.py`](balance/bench/regen_check.py), read by
[`regen_tape.py`](balance/bench/regen_tape.py); what they printed is
[`evidence/regen-check.txt`](balance/evidence/regen-check.txt). Against three soldiers Freya cast Reis's Wind
and both defended for two and a half minutes, so every rise in HP was Regen's. Then a Zuu, with the skills.

**Regen in the game is the simulator's.**

| | In the game | In the simulator |
|---|---|---|
| A tick | 61 HP on Freya, 70 on Steiner: a sixteenth of maximum HP, 22 ticks seen | the same |
| Between two ticks | Freya 9.1 s, Steiner 9.7 s | 9.07 s, 9.60 s |
| How long it lasts | Freya 62.5 s (twice), Steiner 57.7 s (twice) | 62.4 s, 57.6 s |

It ticks while its owner is in the middle of a command, and a tick at full HP gives nothing. The simulator does
both the same way.

**The pair's skills are not 6 seconds long.** Timed on the same run, the way the swings and the enemy spells
were timed before:

| Skill | In the game | The simulator had |
|---|---|---|
| Reis's Wind | 8.9 s; it lands 7.1 s in (three casts) | 6 s |
| Armor Break | 9.8 s (two) | 6 s |
| Lancer | 4.1 s (three) | 6 s |
| Minus Strike | 4.0 s (one) | 6 s |

The simulator now uses these four. Few uses were recorded, and each varies by about a second with what else is
on the stage. A skill that was not on the run (Mental Break) still runs on 6 seconds.

**What it does to the plan.** Sections 5 and 7 fought again with the timed skills
([`section5-bosses-after-regen.txt`](balance/evidence/section5-bosses-after-regen.txt),
[`section7-whole-after-regen.txt`](balance/evidence/section7-whole-after-regen.txt),
[`boss-hp-after-regen.txt`](balance/evidence/boss-hp-after-regen.txt)). The tables above this heading are the
run the section was agreed on and are left as they were.

| | As agreed | With the timed skills |
|---|---|---|
| The Stormroc alone (with the tail change), starting bag / full bag | 92% / 100% | 94% / 99% |
| **Eisenhild alone, starting bag** / full bag | 81% / 98% | **73%** / 96% |
| The walk, careful, starting-size bag: the Stormroc, Eisenhild, without one loss | 92%, 81%, 74% | 96%, 79%, 74% in one walk of 200; 94%, 73%, 68% in another |
| The walk, careful, full bag | 100%, 97%, 92% | 100%, 98%, 93% |
| No Regen, starting-size bag | 26%, 6%, 2% | 34%, 14%, 5% |
| No Regen, full bag | 86%, 51%, 34% | 94%, 46%, 35% |
| Every level one late / one early | 76%, 70% / 96%, 91% | 73%, 69% / 96%, 90% |
| The stock setting: the Stormroc alone (the tail change), starting bag / full bag | 60% / 89% (one run of 200) | 56% / 86% over three runs (53% to 62%, 82% to 92%) |
| The stock setting: Eisenhild alone, starting bag | 90% | 90% |
| Time in the fights | 19 minutes (25 in the stock setting) | the same |

- **The risk is gone.** The careful player's numbers no longer rest on rules that had only been read.
- **The bosses still hang on Reis's Wind.** Without it: 34% and 14%.
- **Eisenhild is harder than agreed: 3 in 4, not 8 in 10** (73% over 900 tries alone). Steiner's Armor Break and
  Freya's Reis's Wind each hold their caster for 9 or 10 seconds, not 6, and she is the fast one. The Stormroc
  did not move: Lancer is shorter than the estimate, which pays back what Reis's Wind costs.
- **The stock setting's Stormroc did not clearly move:** 56% over 700 tries where one run of 200 had given 60%.
  The release-notes line stands (a little under 6 in 10).
- The rest of the picture holds: the full bag, the levels, the time, the ordinary fights.

**Agreed: Eisenhild at 14,000 HP, not 15,000** (the owner, asked "Lower Eisenhild from 15,000 to 14,000 HP?":
"Yes, 14,000"). That puts her back on the agreed 8 in 10. The Stormroc stays.

| Eisenhild's HP | Starting bag | Full bag | Length | The stock setting |
|---|---|---|---|---|
| 15,000 (as agreed) | 73% | 96% | 3 min 45 s | 90% |
| **14,000** | **79%** (77% of 300, 80% of 600) | 97% | 3 min 20 s | 91% |
| 13,500 | 84% | 98% | 3 min 10 s | |

([`balance/boss_hp.py`](balance/boss_hp.py); the Stormroc at 9,500 would be 86%, which is why she stays.)

**The campaign as it now stands,** walked whole once more: the timed skills, the Stormroc's tail change,
Eisenhild at 14,000 ([`balance/section7_as_agreed.py`](balance/section7_as_agreed.py), 200 tries a row;
[`evidence/section7-as-agreed.txt`](balance/evidence/section7-as-agreed.txt)). These are the numbers to quote
from now on; *How hard: who wins* above is the same table as first agreed.

| The player | The bag at a boss | Wins the Stormroc | Wins Eisenhild | Without one loss | Game Overs |
|---|---|---|---|---|---|
| Careful | starting size | 96% | 80% | 76% | 0.3 |
| Careful | full | 99% | 98% | 92% | 0.1 |
| Heals late | starting size | 94% | 85% | 78% | 0.3 |
| No Regen | starting size | 47% | 16% | 8% | 6 |
| No Regen | full | 90% | 59% | 45% | 1.0 |
| Middling | full | 88% | 51% | 42% | 1.2 |
| Careful, a level late | starting size | 78% | 71% | 54% | 0.7 |
| Careful, a level early | starting size | 98% | 92% | 90% | 0.1 |
| Careful, the stock battle setting | starting size | 54% | 95% | 48% | 1.0 |
| Careful, the stock battle setting | full | 82% | 99% | 64% | 0.5 |

The battles are 18 minutes of fighting (24 in the stock setting). Both are level 24 at the Stormroc in every
try and 26 at Eisenhild in 96 of 100.

### What this changed in the earlier sections

Carried on 2026-12-09.

- **Section 1:** the battles are 19 minutes of fighting, about 28 with their opening and victory screens; the
  line for the release notes about the stock battle setting.
- **Section 5:** the Stormroc uses her tail one time in two. After the Regen check: Eisenhild has 14,000 HP to
  take off.

### What was asked

1. **Is the plan agreed as checked, with the Stormroc's tail change?** **Answered: agreed.**
2. **The game checks.** The Regen recording, the one that matters: the owner said "run it", and it is run
   (*After the Regen check*). The others are not asked for; nothing is launched without a yes.
3. **Eisenhild at 14,000 HP, not 15,000,** now that the skills are timed? **Answered: "Yes, 14,000".**
4. **"Can the player grind levels here if they wanted to?"** (the owner asked, 2026-12-09.) Yes, but only before
   the Stormroc falls. Random battles run on top of the set fights in the Long Ledge, the Windpipe and the Roost
   (section 4): one for about every 6,000 units walked in a cleared room, a length and a half of the Long Ledge,
   and each pays what that room's set fights pay. Twelve of them are one level at each boss (25, nearly 26, at
   the Stormroc; 27 at Eisenhild: section 3) and about 4,800 gil. After the Stormroc the birds are gone and the
   scouts are a fixed six, so nothing can be ground on the way back. What it buys: a level early is 96% and 90%
   at the two bosses where the plan gives about 94% and 75%, and the gil fills the bag, which the purse already
   could (section 6). Never needed. If grinding should be possible on the return too, or nowhere at all, that is
   a change to section 4 and has not been asked for.

---

## Left open

- **The start is in the Lift Landing and nobody has looked at it in the game** (section 2). Look at the menu there: level
  22 and full HP and MP, the gear, Lancer and Reis's Wind on Freya, Minus Strike and Cover on Steiner, 10 Potions, 4
  Hi-Potions, 3 Phoenix Downs, a Tent and nothing else, 2,500 gil.
- **A full rest at the Rain Hall needs a small addition**; until then the Tent option is what exists. Section 6
  wants the same bed at the barracks in the Drill Yard.
- **Hunter scouts cannot be random battles that start on a flag.** Visible scouts on the path are what the kit
  can do. Section 4 proposes the same kind of fight for the birds and the bats too.
- **Twelve set fights in three rooms have not been built.** Each part is played (a fight started by the room,
  a thing that exists only while a flag says so); twelve of them, each happening once, is new. Whether the
  birds are seen on the path before they dive is for the art pass: nobody has looked for a bird that can stand
  in a room.
- **The scouts' attack odds are guessed** (an even choice of Slash and Blizzara): the stock soldier's script is
  not one the simulator reads. One recorded fight, or a reading of the script, would settle it.
- **The starting Silver Gloves halve ice.** The scouts and the feathers cast Blizzara, so the gloves are worth
  more than they look, and the Mythril Gloves that teach Man Eater are a step down against them. Section 6 sells
  them at the forge as a choice, not as a step up.
- **`README.md`'s Battles section still says random encounters** on the Long Ledge, the Roost and the Windpipe.
  Section 4 is the agreed plan (set fights, random ones on top); the README line is changed at the build.
- **A mod folder of its own for this campaign?** Ability costs and prices are per folder; section 6's 400 gil Tent is
  one of those prices. Nothing of the start is: the first room gives it all (*Kit additions*).
- **Four of the party's skills are timed** (2026-12-09: Reis's Wind 8.9 s, Armor Break 9.8, Lancer 4.1, Minus
  Strike 4.0), from one to three uses each. Mental Break and the rest still use the estimate of 6 seconds.
- **Freya's row.** She starts in the back row by the game's default; `[[character_param]] row` can change it.
  Section 2 decides.
- **The battle setting is the player's to switch on.** The release notes will say so (section 1). The Memoria
  launcher can also offer it when the campaign is switched on, from a `Preset.ini` in the mod folder; the kit
  does not write that file and nobody has tried it. Worth a look only if the campaign gets a folder of its own.
- **The simulator cannot fight with Charge!** (Steiner's, from the Coral Sword). The four Breaks are in since
  2026-12-09, and so is the Blood Sword.
- **Trance is only half simulated.** Steiner's doubled damage is in; Freya's Trance Jump is not. In a campaign
  this short each will Trance once or twice, most likely in a boss fight.
- **What the pair has when it reaches a boss decides the boss** (section 5): on half MP the Stormroc falls from
  90% to 66% and Eisenhild from 81% to 46%. Section 6 settles the rest before each of them.
- **Two numbers in Beatrix's stock script have to change** for Eisenhild (the ten-turn limit, and her last act
  that leaves the party on 1 HP). That kind of edit is built and tested; I have no record of it played.
- **The magic-stone quirk on loading a save** (section 2) is read from the engine's source and not seen in the
  game. One short check would settle it: load a save at level 22 and read the stones.
- **Auto-Potion, Level Up and Ability Up** should not be teachable by anything the campaign sells or drops.
  Section 6's shelves teach none of them, and nothing is dropped.
- **The bosses hang on Reis's Wind** (section 7). A careful pair that never casts it wins the Stormroc about
  1 time in 3 and Eisenhild about 1 in 7. The simulator's Regen has been laid beside a recording since
  (2026-12-09) and is the game's.
- **Eisenhild's 14,000 HP rests on four skill lengths timed from one to three uses each** (section 7, *After
  the Regen check*). Her own three attacks ran on estimates of 4 and 8 seconds.
  **Timed on 2026-12-22 on the built fight, and they move it** (14 of her turns, `checks/play_eisenhild.py`): Attack 49 battle
  ticks (3.3 s; 57 before), Thunder Slash 81 and Shock 84 (5.4 and 5.6 s; 125 before). She acts about an eighth more
  often. 600 tries a row (`balance/eisenhild_timed.py`, `balance/evidence/eisenhild-timed.txt`), careful, commands together:

  | Eisenhild | Starting bag | Full bag | Length, turns each |
  |---|---|---|---|
  | as agreed on the estimates (14,000 HP, speed 30) | 79% | 96% | about 3 min 25 s, 13 |
  | **the same numbers, her real lengths** | **46%** | 78% | 4 min 10 s, 14 |
  | 11,000 HP, speed 30 | 75% | 92% | 2 min 45 s, 11 |
  | **14,000 HP, speed 24** | **78%** | 97% | 3 min 20 s, 13 |

  Speed 24 gives back the fight as it was agreed: the same HP, the same blows, the same length. In the stock setting it is 90% and
  99% (90% before). **Agreed: speed 24** (the owner, 2026-12-22: "Use speed 24").
- **The stock battle setting breaks the Stormroc** (section 7): 30% for a careful pair, 60% with the agreed tail
  change (56% over more tries, once the skills were timed). The simulator's stock setting has no recording
  beside it.
- **A third save moogle, in the Windpipe** (section 6), touches the plan's line that Mobell and Mothie are the
  only two who have been talking all along. For the story to settle.
- **A pair that fills the bag before a boss wins nearly always** (section 6: 100% and 97%), and a tighter purse
  does not change it. The owner chose to keep the bosses as agreed. The simulator's careful player is the best
  case, so how often a real player with a full bag wins is for the game to say.
