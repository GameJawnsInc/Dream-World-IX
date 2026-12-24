<!-- Brainstorm board -- NOT an open arc. Nothing here is in-game proven. -->

> **Provenance:** research workflow, 2026-11-27, on master `2c845c38`. Seven domain surveys mapped what FF9 does against what the kit covers; candidates were merged and ranked by value for effort (**72**); the **top 24** were each re-checked by an independent verifier against the kit and the Memoria source; a completeness critic then named what the ranking missed and which census claims were wrong. Ranks 25-72 were **not** verified.
>
> **Read it as a map, not a spec.** Every entry was written by an agent that could read the repo but could not play the game (CLAUDE.md §2, §7: offline is not in-game proof). Line numbers drift; re-check an entry's evidence before building on it. The verifier's correction outranks the candidate's own text.

# Untapped FF9 features -- the board

What FF9 does that the kit cannot author yet, or only partly. **Coverage** is the survey's call (`untapped` = no kit surface, `partial` = some of it is reachable). **Verdict** (top 24 only) is the verifier's. **Built on**: stock `.eb` = existing opcodes, no DLL; data files = mod-folder data (CSV/patch/text), no DLL; Scripts-DLL = the mod's own Overload hub; engine patch = a `memoria-patches/` change (ships only with the custom engine). **Size**: S / M / L.

## Since this board was made

- **Verbatim forks remap `ChangeDisc`** (`652b8efa`). A fork of stock 70, 1800 or 2750 no longer changes disc into the real game; a fork id above 16383 is refused, because a disc change packs its field into 14 bits. Groundwork for #21 (chapter cards); the chapter-card verb itself is not built.
- **`non_dying_boss` says it is inert** (`652b8efa`). The MON flag only drives HP logic under Memoria.ini `CustomBattleFlagsMeaning = 1` (default 0, install-wide). Setting it now warns, and the docs stop promising a boss that survives 0 HP. Bears on #13, #14 and #39 and on the NonDyingBossBattles theme.
- **Painted layers take `parallax`, `tint` and `drift`** (`content/layer_motion.py`; `[[tile_animation]]` came before it). Covers the sliding and glowing part of #35; looping sheets (0x5C, snow and rain) are not built. Not yet seen in the game.
- **`[difficulty]` keeps the stock boss HP buffer** (`a639241c`). Under the default ini, `enemy_hp` scaling had cut Beatrix 1 from 13630 to 6815, below the 10000 her AI ends the fight on; it now scales only the HP above the buffer. Lab-tested on Beatrix 1.

## Themes

Cross-cutting findings from the synthesis -- each touches several entries.

- RUNTIME TILE OPS ARE THE ONE MISSING SUBSTRATE: ShowTile/SetTileColor/RunTileAnimation/EnablePath(Triangle)/SetTilePosition are emitted today only at LOAD (areatitle hide, gauge frames, walkmesh hotfix). A single runtime emitter, replayed in Main_Init AND Main_Reinit, unlocks [[mechanism]] puzzles, authored area titles, trophy walls, animated layers and sequence-lock feedback.
- TEXT IS THE BOTTLENECK UNDER MANY LANES: battle .mes (minted enemies still show donor names), TextPatch >BATTLE/>DIALOG/>INTERFACE and LocalizationPatch are all un-emitted, although content/itemtext.py already holds the merge/revert machinery for >DATABASE. Widening it unblocks battle text, Ragtime quizzes, stock-NPC rewrites, renames, tutorial pages and mod options without touching the text-block shadow trap.
- PRODUCTIZE PROVEN STUDY SCRIPTS BEFORE MINTING NEW SURFACE: the TransportControls writer, the boat [[vehicle]], the scene-ladder world objects and the FMV swap/crush are all in-game proven but live only in studies/ or memory. Each is a carry with an offline byte-identical golden available, which is the cheapest way to honour 'the defect follows the authorship'.
- VERBATIM FORKS ALREADY CARRY THE MINIGAMES; THE NEXT LAYER IS THE [chocobo]-STYLE TUNING LANE (scan, zero-edit export, literal edit) applied to jump rope, Hippaul, Quale, auction, shuffle and Stella. New-field versions of those minigames should carry the stock loop bytes (Jump_Rope_Loop, Vivi_17, the 657 catch handler) rather than re-author them.
- THE NonDyingBossBattles / CustomBattleFlagsMeaning TRAP CROSSES DOMAINS: with the live ini at 0, the HP floor comes from a hardcoded scene-id set (btl_para.cs:373-413), so minted story bosses, friendly monsters and Ragtime True/False enemies can be killed. The kit's non_dying_boss flag doc overstates what it does. This is a fork-gate-style engine candidate in its own right, and a lint at minimum.
- ID-KEYED ENGINE SPECIAL CASES MISS CUSTOM IDS: the Bran Bal reflection renderQueue (fldchar.cs:73, 2653/2654), the H&C HUD (2950-2952, wrapped by s24), the Ragtime/friendly scene sets, ChangeDisc's 14-bit destination and the 3000-3012 ending booster clears. Each needs either the EffectiveFieldId fork-gate pattern or an explicit refusal. EMinigame id gates are achievement-only and never block mechanics.
- FORK-FIDELITY GAPS SURFACED OUTSIDE THE NARRATIVE AXIS: reshaped forks silently drop donor triFlags (alternate footsteps, player-only door strips), and derived mid-story boots may lack engine-owned battle state (g[16] Trance bar, g[17]/[18] Garnet/eidolon state) because storyseed.py never mentions those bytes. Both are cheap and checkable offline first.
- ENGINE-OWNED SAVE BYTES BELOW THE SAFE BAND (g[16-18], 190/191, 198, 227, 355) are legitimate to write WITH their engine meaning but need a clear-path lint. Any NEW state (pond populations, tournament rounds, dig spots, trophies, collections) must allocate from 8712+, never copy stock's low GLOB bytes.
- USER-GLOBAL SETTINGS GATE SEVERAL LANES: [VoiceActing] Enabled=0, SkipIntros=3, DisplayPSXDiscChanges, CustomBattleFlagsMeaning=0, TranceDecreaseFormula and the [TetraMaster] rules all sit in the single Memoria.ini, which no mod folder can ship. Lanes depending on them need a preflight lint and confirm-first writes, never silent ini edits; a ModDescription SubMod is the packaging route for opt-ins.
- WHOLESALE HIGHEST-PRIORITY CSVs (TransportControls, WeatherColors, TripleTriad, SPS/SHP prototypes) mean regenerate-from-install plus deltas (provenance gate) and one-mod-wins conflicts; world co-op also fingerprints the world CSVs, so both PCs must match.
- OVERLAPS WITH THE PRIOR eb-uses-board: the held grade and overlay lights (mood lighting), 'Vista' tile tweening (mechanism/living backgrounds), the refused name lane (distinct from stock recruit naming) and LOS stealth (not pitched: no stock FF9 sneaking sequence found). The friendly-monster sweep also refutes BOARD.md:218's claim that enemy AI cannot sense the player's action, because the ledger already reads B_SYSVAR[28]/[29].

## The board at a glance

| # | Feature | Domain | Size | Built on | Coverage | Verdict |
|---|---|---|---|---|---|---|
| 1 | Story-state battle switches: Trance unlock, Garnet's handicap, eidolon loss, anti-magic, learn/unlearn | Battle mechanics | S | stock `.eb` | partial | Partly there already |
| 2 | Switch-driven world state: levers, lamps and bells that visibly change the room ([[mechanism]]) | Field gameplay & puzzles, Narrative presentation & AV | M | stock `.eb` | partial | Untapped (confirmed) |
| 3 | Walkmesh triangle attributes: footstep surfaces and player-only door strips | Field gameplay & puzzles | S | data files | untapped | Untapped (confirmed) |
| 4 | Battle text authoring: enemy names, attack names and in-battle lines | Battle mechanics, Memoria data surface | M | data files | partial | Untapped (confirmed) |
| 5 | Tetra Master in the field: card players, card gifts and the tournament ladder | Minigames & side activities, Memoria data surface | M | stock `.eb` | partial | Untapped (confirmed) |
| 6 | Cutscene cue track: camera pan/return, screen shake, fade/flash, music cues | Narrative presentation & AV | M | stock `.eb` | partial | Untapped (confirmed) |
| 7 | Tuning FF9's real minigames on verbatim forks (the [chocobo] lane generalised) | Minigames & side activities | M | stock `.eb` | partial | Partly there already |
| 8 | Key-item locks and 'use the item?' prompts | Field gameplay & puzzles, Minigames & side activities | S | stock `.eb` | partial | Untapped (confirmed) |
| 9 | Area title cards: FF9's arrival lettering for new places | Menus, UI & meta, Narrative presentation & AV | S | stock `.eb` | partial | Partly there already |
| 10 | Vehicle feel and traversal table (TransportControls.csv) as a kit verb | World map travel, Memoria data surface | S | data files | partial | Partly there already |
| 11 | Enemy traits Memoria adds: out-of-reach, enemy support abilities, enemy Trance glow, enemy weapons | Battle mechanics | S | data files | untapped | Untapped (confirmed) |
| 12 | In-place stock dialogue rewrites (TextPatch >DIALOG, gated on story state) | Memoria data surface, Narrative presentation & AV | M | data files | untapped | Untapped (confirmed) |
| 13 | Friendly Monsters: battles where a creature asks for an item | Battle mechanics, Minigames & side activities, World map travel | M | stock `.eb` | untapped | Partly there already |
| 14 | Scripted story battles: fights that end on a condition, plus a field branch on the result | Battle mechanics | M | stock `.eb` | partial | Partly there already |
| 15 | Field ambience bed: resident looping sounds and streams | Narrative presentation & AV | M | stock `.eb` | untapped | Untapped (confirmed) |
| 16 | Field weather: rain, carried into the following battle | Narrative presentation & AV | S | stock `.eb` | untapped | Untapped (confirmed) |
| 17 | Standalone party-formation screen (party_select at dungeon gates and act starts) | Menus, UI & meta | S | stock `.eb` | partial | Partly there already |
| 18 | Inns: pay, sleep, wake restored | Field gameplay & puzzles | S | stock `.eb` | untapped | Partly there already |
| 19 | Stock battle command definitions (Commands.csv): Skill, Dyne, Dragon, Flair, Throw, Blu Mag, Summon | Battle mechanics | S | data files | partial | Partly there already |
| 20 | Trance presentation and pacing for the stock cast | Battle mechanics | S | data files | partial | Partly there already |
| 21 | Act-break chapter cards via ChangeDisc (the disc-seam moment) | Menus, UI & meta, Narrative presentation & AV | S | stock `.eb` | untapped | Untapped (confirmed) |
| 22 | Fail states and the Game Over screen ([[fail]] + gameover art) | Menus, UI & meta | S | stock `.eb` | partial | Partly there already |
| 23 | Name-entry screen for recruits | Menus, UI & meta | S | stock `.eb` | untapped | Partly there already |
| 24 | Voice acting for authored dialogue and battle barks | Narrative presentation & AV, Memoria data surface | M | data files | untapped | Untapped (confirmed) |
| 25 | Acoustic environments: per-field and per-battle reverb, EQ and echo presets | Memoria data surface | S | data files | untapped | -- |
| 26 | Custom UI sprites via atlas append: item and key-item icons, status icons, card and chocograph art, window skins | Menus, UI & meta, Memoria data surface | S | data files | partial | -- |
| 27 | Menu, ability and command text: LocalizationPatch + TextPatch >INTERFACE / widened >DATABASE | Menus, UI & meta, Memoria data surface | S | data files | partial | -- |
| 28 | Campaign finale through FF9's real ending sequence (and post-clear unlocks) | Menus, UI & meta, Narrative presentation & AV | M | stock `.eb` | untapped | -- |
| 29 | Overworld music: WorldMusicList slots and per-vehicle music | World map travel, Memoria data surface | S | data files | untapped | -- |
| 30 | Frog ponds: Quina's frog catching as an authorable lane | Minigames & side activities, Field gameplay & puzzles | M | stock `.eb` | partial | -- |
| 31 | A fourth Chocobo Hot & Cold forest on a custom id | Minigames & side activities | S | stock `.eb` | partial | -- |
| 32 | Wading and sinking: the body cut at a water or sand line | Field gameplay & puzzles | S | stock `.eb` | untapped | -- |
| 33 | Per-field model texture swaps and off-hand weapon models | Memoria data surface | S | data files | untapped | -- |
| 34 | Mix, double-cast and half-trance battle commands | Memoria data surface, Battle mechanics | M | data files | untapped | -- |
| 35 | Living backgrounds: animated, looping and parallax painted layers | Narrative presentation & AV | M | stock `.eb` | partial | -- |
| 36 | Mid-battle reinforcements and departures | Battle mechanics | M | stock `.eb` | partial | -- |
| 37 | Mood and time-of-day lighting: held grade plus per-floor actor light (minted MapConfigData) | Narrative presentation & AV | M | stock `.eb` | partial | -- |
| 38 | Actor visual FX: water/floor reflections, tint and scale | Narrative presentation & AV, Field gameplay & puzzles | M | stock `.eb` | untapped | -- |
| 39 | Ragtime Mouse quizzes: answer by attacking | Battle mechanics, Minigames & side activities, World map travel | L | stock `.eb` | partial | -- |
| 40 | Title screen skin, attract and boot identity | Menus, UI & meta, Narrative presentation & AV | M | data files | untapped | -- |
| 41 | Custom FMV lane: swap, era-crush and a cinematic step | Narrative presentation & AV | L | data files | partial | -- |
| 42 | Ordered-sequence and combination locks | Field gameplay & puzzles | S | stock `.eb` | partial | -- |
| 43 | Dig sites with hidden prizes (Fossil Roo mining) | Field gameplay & puzzles | M | stock `.eb` | partial | -- |
| 44 | Sand-trap struggle: mash to escape the pull | Field gameplay & puzzles | M | stock `.eb` | untapped | -- |
| 45 | Overworld sky, fog and light palette (WeatherColors.csv) | World map travel, Memoria data surface | S | data files | partial | -- |
| 46 | Tetra Master data: designed opponent decks, card stats, card art and Triple Triad rules | Minigames & side activities, Memoria data surface | L | data files | untapped | -- |
| 47 | Collection quests with a trophy wall (the Stellazzio / Morrid shape) | Minigames & side activities | M | stock `.eb` | partial | -- |
| 48 | Choco's ability ladder: reef/mountain/ocean/sky as authored progression, plus chocobo tracks | World map travel | M | data files | partial | -- |
| 49 | Per-language dialogue authoring | Narrative presentation & AV | M | data files | partial | -- |
| 50 | Play-time, step, frog and card-count gates (Excalibur II's rule) | Minigames & side activities | S | stock `.eb` | untapped | -- |
| 51 | Boardable custom vehicle from one TOML block ([[vehicle]]) | World map travel | L | stock `.eb` | partial | -- |
| 52 | The party on the field: members step out and act | Field gameplay & puzzles | L | stock `.eb` | partial | -- |
| 53 | World-map set-dressing particles: waterfall spray, smoke, sandstorm, Memoria motes | World map travel | S | data files | untapped | -- |
| 54 | Swinging-blade gauntlet and track pursuer (knockback hazards) | Field gameplay & puzzles | M | stock `.eb` | partial | -- |
| 55 | Counter-powered moves and kill tallies: an in-game bestiary and bounty quests | Battle mechanics, Menus, UI & meta | M | Scripts-DLL | partial | -- |
| 56 | Rhythm/cadence minigame (the jump rope as kit vocabulary) | Minigames & side activities | M | stock `.eb` | untapped | -- |
| 57 | Alternating-button race (Hippaul racing) | Minigames & side activities | M | stock `.eb` | untapped | -- |
| 58 | Auction house with rival bidders | Minigames & side activities | M | stock `.eb` | partial | -- |
| 59 | Chocograph treasure hunt: dig spots and chest contents | World map travel, Minigames & side activities | L | stock `.eb` | partial | -- |
| 60 | Status visuals for minted statuses: tint, overhead sprite loop, particle | Memoria data surface, Battle mechanics | M | data files | partial | -- |
| 61 | Custom trophies and unlock toasts in the Journal ([[trophy]]) | Menus, UI & meta | M | stock `.eb` | partial | -- |
| 62 | World-map moogle help menu (Square-button topics) | World map travel | S | stock `.eb` | untapped | -- |
| 63 | World-map ambient sound emitters | World map travel | S | stock `.eb` | untapped | -- |
| 64 | Flee and command-run rules ([fleerules] on the one Overload hub) | Memoria data surface, Battle mechanics | M | Scripts-DLL | untapped | -- |
| 65 | A replayable Festival of the Hunt | Minigames & side activities | L | stock `.eb` | partial | -- |
| 66 | Double-or-nothing wager game (the Nero brothers' shuffle) | Minigames & side activities | S | stock `.eb` | untapped | -- |
| 67 | Authored world-map scenes and moving actors ([[world_object]], [[world_scene]]) | World map travel | L | stock `.eb` | partial | -- |
| 68 | Navigation-map markers and airship autopilot destinations | World map travel | M | engine patch | partial | -- |
| 69 | In-game mod options page in the Config menu | Menus, UI & meta | M | engine patch | untapped | -- |
| 70 | How-to-play tutorial cards via TutorialUI | Menus, UI & meta | M | engine patch | untapped | -- |
| 71 | Continent title cards for custom regions | World map travel | M | engine patch | untapped | -- |
| 72 | Ruleset profile: Memoria.ini formula hooks and minigame knobs (read and lint first) | Memoria data surface | S | data files | untapped | -- |

Missed by the ranking (see [the last section](#missed-by-the-ranking)): Movie-backed fields: live 3D actors walking over a playing FMV whose own camera moves; Guest allies and level-synced joins (Marcus, Blank, Cinna, Beatrix; recruits who join at the party's level); Footfall and animation sound bindings (footsteps, armour clank, swing whooshes per animation frame); Knights of Pluto orders: match each knight to the task that suits him; Ramuh's story: collect five fragments, then recite four in the right order.

## The verified 24

### 1. Story-state battle switches: Trance unlock, Garnet's handicap, eidolon loss, anti-magic, learn/unlearn

*Battle mechanics -- size S, built on stock `.eb`, coverage partial.*

**In FF9:** How the story reaches into combat. There is no Trance bar until the Evil Forest (field 251 sets it). After Alexandria, Garnet 'can't concentrate' and has no Trance bar. Brahne strips her eidolons at Alexandria Castle (1202), they return at Lindblum Castle (1353/1364), and summons cost 4x MP in between. Oeilvert's anti-magic field greys out Magic. Victory poses are toggled per character.

**Why build it:** One TOML verb (battle_state = {trance, garnet_depressed, magic_off, summon_mpx4} plus learn/unlearn lists) gives authors FF9's own story handicaps and unlocks. It is also a fork-fidelity lever: a derived mid-story boot past field 251 that never ran Setting_TranceOn has no Trance bar. These engine-owned bytes belong in the narrative-state seed.

**Kit today:** ff9mapkit/ff9mapkit/flags.py:174-213 names TranceGaugeFlag 16, GarnetDepressFlag 17, GarnetSummonFlag 18, TonberiCount 192, SummonAllLongFlag 207 and MagicDisabledFlag 227 for inspection only. LearnAbility 0xF4, UnlearnAbility 0xF3 and EnableVictoryPose 0xDB appear only in eb/_optables.py, with no emitter in content/. A consolidator grep of storyseed.py finds no trance or g[16] seeding.

**Engine surface:** Global/battle/battle.cs:38-43 (gEventGlobal 16/17/18/192/193/207). btl_cmd.cs:951 (Garnet's commands fail). btl_init.cs:382 and BattleUnit.cs:1038 (no gauge when [16]==0). AbilityUI.cs:28,881 ([227] magic off). BattleHUD.cs:1303 (summon MP<<2). DoEventCode.cs:2925-2940 Learn/UnlearnAbility. Stock writers: test2_68.txt:551 (251 Setting_TranceOn), test2_315.txt:2252-2262 (1202 DaggerDepresses, MPx4, UnlearnAbility x5), test2_366/377 (LearnAbility returns), test2_615/616 (Oeilvert Setting_MagicOff).

**First rung:** Offline first: check whether the proven Dali-morning derived boot seeds g[16] (read its save with flags-inspect). Then on a bench field: [[on_entry]] writes g[227]=1 and the Magic menu greys out. As a separate change, g[16]=0 starts a fight with no Trance bar.

**Risks:** These are save-persistent engine bytes: a field that sets one and never clears it curses the save, so the emitter needs a clear-path lint. They sit below 8712, so write them only with their engine meaning and never allocate from them. Garnet's logic is hardcoded to CharacterId.Garnet. Whether derived boots actually lack g[16] is unverified.

**Why it ranks here:** This is the only candidate that is both a north-star fork-fidelity lever and an S-effort carry of stock writers, with every engine consumer cited. Grounding is strong. The fidelity gap itself still needs one offline check.

*Merged from:* Battle: Story-driven battle switches

> **Verifier: Partly there already.** The kit already has more than the candidate says. content/startup.py:63-97 plus build.py:598-616 and :5989 accept `[startup] bytes = [{byte, value}]`, a single-byte gEventGlobal write at field load. So `{byte=16,value=1}` (Trance gauge), `{byte=17}`, `{byte=18}` and `{byte=227}` (magic off) can be authored TODAY as raw bytes. What is missing: (a) there is no named verb; (b) there is no runtime write. `_validate_story_writes` gets bytes_key only from [startup] (build.py:1895), not from [[event]]/[[gateway]]/[[cutscene]] (build.py:697, 1520, 3256); (c) LearnAbility 0xF4, UnlearnAbility 0xF3 and EnableVictoryPose 0xDB have no emitter (they appear only in eb/_optables.py:509, 532-533 and the eb/pressclosure.py:109/112 buckets). The fidelity gap is real by construction. storyseed.py:15-17 refuses any bit that aliases a named word, and seeding is demand-driven (only bits the field's script READS), while byte 16 is read only by battle C#. studies/narrative-state/PLAN.md:92 planned a curated 'trance/Garnet' word seed as rung 2. At :182-186 that rung was replaced by ATE-only mechanical derivation, so the trance/Garnet seed was never built. Stock writers I checked: test2_68.txt:551 (251 Evil Forest/Trail) `set Setting_TranceOn = 1` before Battle(0,302); test2_315.txt:2252-2262 (1202 A. Castle/Staircase) MPx4=1 + UnlearnAbility x5 + EnableVictoryPose x3; test2_366.txt:295 (1353) `Setting_MPx4 = 0`; test2_617.txt:100 (2252 Oeilvert/Hall) MagicOff=1; test2_565.txt:1004 (2105) and test2_584.txt:269 (2161) DaggerDepresses=1; LearnAbility in test2_11.txt:542-546 (60 Prima Vista), test2_18, test2_78 (261).
>
> **Engine check:** Confirmed. battle.cs:38-43 maps gEventGlobal 16/17/18/192/193/207. btl_init.cs:382 and BattleUnit.cs:1038 give no gauge when [16]==0 or when Garnet is depressed. btl_cmd.cs:951: with GARNET_DEPRESS a declared command fails 25% of the time ('Dagger cannot concentrate'), bypassed by Memoria.ini Configuration.Battle.GarnetConcentrate. GARNET_SUMMON_FLAG doubles summon MP x4 at BattleHUD.cs:1303-1304 and btl_cmd.cs:1206-1207. AbilityUI.cs:28 FF9FABIL_EVENT_NOMAGIC = 227. NCalcUtility.cs:273 also exposes IsGarnetDepressed.
>
> **Correction:** eb-stock is right. Most of the 'one TOML verb' is already reachable as raw [startup] bytes at load. The genuinely new work is the runtime (event-time) byte write, the Learn/Unlearn/VictoryPose emitters, and a curated trance/Garnet entry for the story-seed (an engine-reader exception to the named-word refusal).
>
> **Notes:** Citation corrections: (1) LearnAbility 'returns' are NOT at test2_366/377. Those fields CLEAR Setting_MPx4 (and 366 even runs UnlearnAbility x5 again at :323-327); LearnAbility appears in test2_11/18/78. (2) Setting_MagicOff=1 is at test2_617 (2252); test2_615 (2250) only clears it. (3) test2_315 (1202) CLEARS DaggerDepresses (=0). The depression is SET in 2105 (Lindblum Shopping Area) and 2161 (L. Castle Guest Room), i.e. disc 3 after Alexandria falls, not at Alexandria Castle. The game description is otherwise accurate. The first rung should start with the offline flags-inspect check, because the Dali-morning boot's g[16] state is still unverified; by design nothing seeds it.

### 2. Switch-driven world state: levers, lamps and bells that visibly change the room ([[mechanism]])

*Field gameplay & puzzles, Narrative presentation & AV -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** The backbone of FF9 dungeon puzzles. Desert Palace lamps and stained glass light up and reveal stairs (2214/2220). Gizamaluke's bell door animates open (704). Ice Cavern ice walls melt (302-306). Fossil Roo track switches show a 'Current Course' panel (1401-1404, 1419-1420). There are also the Mt. Gulug well lever (2351) and the Pandemonium bridges (2710/2714). The state persists and is replayed on re-entry.

**Why build it:** Turns the kit's invisible flag levers into FF9's real puzzle vocabulary. Pull a lever and the bridge appears and becomes walkable; light a lamp and the stair is revealed; the state survives reloads and battles. One lane covers doors, bridges, ice walls, track switches and secret stairs. It works on --native forks (donor overlays by index) and reuses [[gauge]]'s overlay generator for novel art.

**Kit today:** Logic only: [[choice]] levers set flags and gateway/event requires_flag reads them (FORMAT.md:1167-1190, 2140-2252). Tile and walkmesh ops are emitted only at LOAD: ShowTile(i,0) area-title hide (content/areatitle.py:24-38, verified), EnablePathTriangle fork hotfixes (content/walkmesh_hotfix.py:21-29), and SetTileAnimationFrame for [[gauge]]. Nothing emits RunTileAnimation, EnablePath 0xCB or SetTilePosition at runtime. pathfind.PlayerWalkmesh already models script-closed triangles (content/pathfind.py:729-735). Verbatim forks carry the real puzzles. Overlaps eb-uses-board 'Vista' (cosmetic tile tweening).

**Engine surface:** ShowTile 0x5B, SetTileColor 0x59, RunTileAnimation 0x5F/0x65, SetTilePosition 0x5E, EnablePathTriangle 0x9A (WalkMesh.BGI_triSetActive, DoEventCode.cs:2679), EnablePath 0xCB (BGI_floorSetActive, DoEventCode.cs:2668). Census across 817 exports (files/uses): ShowTile 257/7359, SetTileColor 424/9774, RunTileAnimationEx 215/1709, EnablePathTriangle 91/1310, EnablePath 109/842. Goldens: test2_608.txt:75-216 (2214), test2_188.txt:1269-1310 (704), test2_82.txt:56-68 (302).

**First rung:** On a --native fork of Gizamaluke Bell Room 704, one [[choice]] lever runs RunTileAnimationEx(0,0,4) + EnablePathTriangle(212,1) and sets a flag. Main_Init and Main_Reinit replay the end state when the flag is set. Pass: the door opens, is walkable, and stays open after ~ Reload and after a battle return.

**Risks:** Triangle ids are global file order, so a rebuilt walkmesh re-points them (the fork walkmesh-literal lint, build.py:5218). BG-borrow overlays are shared per scene. Novel art hits the OVERLAY-TEXTURE-CACHE law. State must be replayed in BOTH Init and Reinit. The build-time router and layout probe must learn about runtime-closed triangles. Carry stock's replay-on-entry shape rather than inventing a state machine.

**Why it ranks here:** This is the most reused mechanic in FF9 dungeons. The census and three goldens ground it byte for byte, and every op it needs is stock. The same runtime tile emitter also unlocks area titles, trophy walls and animated layers. Effort M keeps it just below rank 1.

*Merged from:* Field: Switch-driven world state [[mechanism]] (incl. track/route switching, sliding walls)

> **Verifier: Untapped (confirmed).** No runtime emitter exists for RunTileAnimation/Ex, SetTilePosition, EnablePath 0xCB, or a runtime ShowTile/EnablePathTriangle. A grep of ff9mapkit/ff9mapkit (excluding _optables/tests) finds these ops only in: content/areatitle.py:24-38 (ShowTile(i,0) prepended to Main_Init, load-only); content/walkmesh_hotfix.py:21-29 (load-time EnablePathTriangle); content/gauge.py (runtime SetTileAnimationFrame for the gauge only); and analysis code (pathfind.py:729-741, guest_traversal.py:634-850, eb/disasm.py:462-478, build.py:5153/5224). [[layers]] (FORMAT.md:217-230) has no flag/runtime key. [[logic_add]] kinds (logic_add.py docstring) are set_flag/give_item/give_gil/show_line/add_case/menu_row, with no tile or path effect. Gates are flag/scenario only. Prior brainstorm overlap: studies/eb-uses-board/BOARD.md:143-144 ('Vista' tweened scenery, overlay lights) is cosmetic only and does not touch walkability. studies/field-coop/GUEST-TRAVERSAL-TWO-PC.md:888-898 documents Dali 351's door as RunTileAnimationEx(0,0,4) in a region.
>
> **Engine check:** Confirmed. EventEngine.DoEventCode.cs:1743 BGLMOVE 0x5A SetTilePositionEx, :1754 SetTilePositionTimed, :1764 BGLACTIVE 0x5B ShowTile, :1822 BGAANIME 0x5F RunTileAnimation, :2668 BGI_floorSetActive (EnablePath), :2679 BGI_triSetActive (EnablePathTriangle). Goldens verified: test2_188.txt (704 Gizamaluke/Bell Room). The 'Ring the bell / Forget it' branch runs RunTileAnimationEx(0,0,4)+SetTileAnimationSpeed(0,256) and (1,...), then RemoveItem(269) or (268), then EnablePathTriangle(212,1) at :1310. Main_Init closes 212 at :134/:208, which is the stock replay-on-entry shape. test2_82.txt:56-68 (302 Ice Cavern/Ice Path): ShowTile(4,0)/(0,0), EnablePath(1,0), EnablePathTriangle(115/116/192,0). test2_608 (2214 Palace/Light Chamber) has 44 tile/path lines in 75-216. I did not re-run the 817-file census counts.
>
> **Correction:** eb-stock is correct. Every op is stock and already has disasm support.
>
> **Notes:** The claim stands. A verbatim fork carries the real puzzles (partial), but no authored lane exists. The candidate's risks are accurate: Init+Reinit replay, global triangle ids re-pointed by a walkmesh rebuild, and per-scene overlay sharing on BG-borrow. Pair it with candidate 3's SetTriangleFlagMask observation (0x27, already emitted by conductor/onentry) for player-only strips.

### 3. Walkmesh triangle attributes: footstep surfaces and player-only door strips

*Field gameplay & puzzles -- size S, built on data files, coverage untapped.*

**In FF9:** Footsteps change sound between surfaces. The alternate-surface bit sits on 62/130 triangles in field 1450, 70/180 in 950 and 49/302 in Lindblum Inn 553. Doorway strips the player cannot step onto but NPCs and scripted walks can (triFlags 0xA001/0x9001) appear in Dali's doorways and elsewhere.

**Why build it:** Fixes a silent fork-fidelity regression: any fork whose walkmesh is reshaped loses its alternate footsteps and door strips today. The same per-face channel gives novel fields audible surface polish (wood bridge vs stone floor) and lets authors draw player-only door strips like stock.

**Kit today:** scene/bgi.py build() writes a uniform tri_flags=1 (bgi.py:914, :988; obj_to_bgi :1142-1151), and the [walkmesh] obj path uses it (build.py:5515-5516). Novel fields therefore never get STEP bits, and a RESHAPED fork silently drops its donor's surface bits and door strips. The kit only reads the 0x80 bit (content/pathfind.py:709-741, guest_traversal.py:1947).

**Engine surface:** FF9Snd.ff9fieldSoundCharService (Global/ff9/Snd/FF9Snd.cs:1325-1372) picks sndEffectID by (triFlags>>8 & BGI_ATTR_STEP2). Attribute bits: Global/BGI.cs:103-111 (CPC 0x80, NPC 0x40, STEP1 0x20, STEP2 0x10). Per-actor sound pairs come from RunModelCode 0x88 codes 16-19 (Global/fldchar.cs:122-150; ~11.6k stock uses each). Memoria FieldCreatorScene.cs:195 'Alternate footstep' = 0x1000.

**First rung:** Carry donor triFlags through the [walkmesh] obj rebuild (match faces to donor triangles by centroid, or by OBJ face-group/material tags such as surface_alt / door). Then flag one area 0x1001 on a novel field and confirm with the harness footstep witness (steps_fired, HarnessAgent.cs:4752-4757) that the second sound fires.

**Risks:** Only two surfaces per actor. STEP bits share the high byte with the CPC/NPC door bits, so the writer must preserve them. The vendored Blender bgi.py must change in lockstep. Run a stock census via extract-templates before designing the author surface.

**Why it ranks here:** A north-star fidelity fix that is data-only and S, grounded in engine consumer, bit table and the kit writer line numbers. The player-visible payoff is subtle (audio and pathing), which keeps it below the two above.

*Merged from:* Field: Walkmesh triangle attributes (footsteps + player-only door strips)

> **Verifier: Untapped (confirmed).** scene/bgi.py:121 defaults Tri.tri_flags=1; bgi.build(…, tri_flags=1) at :914/:988 stamps every triangle uniformly; build.py:5513-5516 runs every [walkmesh] obj (incl. reshaped --editable forks) through bgi.build with no flag carry. The links sidecar (_apply_links) restores only seams. docs/WALKMESH_EDITING.md:17 and :37 already list flags among what the .obj intermediate loses, and :68 designs an `[[edge_flag]]` sidecar row. That row was never implemented: no reader in build.py, and the only edge_flag hits are behaviortoml roll_edge_flags, which is unrelated. The doc also conflates edge flags with the per-TRIANGLE attribute byte. Read-only census of the 139 .bgi.bytes deployed in FF9CustomMap: 93 carry non-1 triFlags, e.g. FBG_N11_O1_TH_CGR {0x1001:113, 0x2001:78, 0xA001:12}, FBG_N11_O1_TH_MET {0x2001:77, 0x1001:19, 0xA001:4}. Stock tris are mostly 0x2001 (STEP1), with 0x1001 (STEP2, alternate footstep) and 0xA001 (CPC player-closed + STEP1) strips. The kit's 1 drops all of these on any obj rebuild. No Blender or other-branch prior art (git log --all for footstep/tri_flags finds only unrelated co-op dress commits).
>
> **Engine check:** Confirmed. FF9Snd.cs:1356-1360 reads the actor's current triangle's triFlags through BGI_TRI_BITS_GET and picks sndEffectID[(bits & BGI_ATTR_STEP2)!=0]; FF9Snd.cs:2589 BGI_ATTR_STEP2=16 (=0x1000 in triFlags). BGI.cs:105-111 defines CPC 0x80 / NPC 0x40 / STEP1 0x20 / STEP2 0x10. WalkMesh.cs:1155/1955 masks the high byte with attributeMask, which stock toggles at runtime with SetTriangleFlagMask 0x27 (DoEventCode.cs:2694; e.g. test2_448 Main_Reinit SetTriangleFlagMask(127/255)). Memoria FieldCreatorScene.cs:195 'Alternate footstep' toggles 0x1000. STEP1 has no engine reader that I found, so losing 0x2000 is sound-neutral. The material losses are STEP2 and the CPC/NPC strips.
>
> **Correction:** data-only is correct (the .bgi is a mod-folder data file). The vendored Blender bgi.py must change in lockstep.
>
> **Notes:** A real fork-fidelity regression for any reshaped fork, and cheap. The census numbers quoted in the candidate (1450/950/553) I did not reproduce (no template cache in this worktree), but the deployed-file census shows the same pattern at scale.

### 4. Battle text authoring: enemy names, attack names and in-battle lines

*Battle mechanics, Memoria data surface -- size M, built on data files, coverage partial.*

**In FF9:** The name over every enemy and in the target cursor (Goblin, Black Waltz No.3), the attack-name banner (Thunder Slash, Stock Break), and boss lines spoken mid-fight (Beatrix, Kuja, the Ragtime Mouse's questions). Each battle scene has its own text pool.

**Why build it:** Every mint lane (palette swap, model transplant, seq authoring) produces a new monster or attack still wearing the donor's name. This lane names them ('Goblin Mage', 'Hex Fang') and gives scripted bosses lines. Scripted story battles and Ragtime quizzes both depend on it.

**Kit today:** Read-only: battle-scene/encounters print names (CHANGELOG.md:6792-6798). A minted scene copies the donor .mes verbatim (battle/build.py:582-584), so the in-game-proven green palette-swap Goblin at mint 6210 still reads 'Goblin'. BattleDialog 0xD0 appears only in disasm tables (eb/_optables.py:501). content/itemtext.py documents four TextPatch scopes but emits only >DATABASE (consolidator grep: >BATTLE has 0 emitters).

**Engine surface:** Global/btl_init.cs:110-130 (per-scene battle .mes layout: enemy names, then attack names, then each type's MesCnt lines via FF9TextTool.BattleText). EventEngine.DoEventCode.cs:2726-2733 0xD0 BattleDialog -> UIManager.Battle.SetBattleMessage (plus battle voice). Memoria/Configuration/TextPatcher.cs:107-110,167-205 >BATTLE block (NCalc Condition) for renames without a fork.

**First rung:** On the existing green-Goblin mint (scene 30056 / BBG_B251), rewrite string 0 of its minted <lang>.mes with the kit's .mes codec, redeploy, and check the target cursor shows the new name.

**Risks:** Battle .mes is a GLOBAL namespace keyed by scene id: editing a REAL scene's text shadows the base game (same law as field text blocks). Author only on minted ids, or through >BATTLE Conditions. Every language file must carry the edit. Line counts must agree with raw16 MesCnt per type. Voice is keyed by text id.

**Why it ranks here:** A data-only unblocker under three other lanes (minted-enemy identity, story battles, quizzes). The engine layout and patcher are cited and the first rung reuses a proven mint. Effort M.

*Merged from:* Battle: Battle text authoring

> **Verifier: Untapped (confirmed).** battle/build.py:581-584 copies the donor `sd/mes/<lang>.mes` verbatim into every minted scene with no edit path. The palette-swap `skin` key's optional `name` (CHANGELOG.md:7638-7646; battle/skinmint.py:13, 67, 125) is a GEO model asset name, NOT the display name. content/itemtext.py:8 documents >BATTLE, but the kit emits only >DATABASE. battle/aipatch.py:16 only mentions BattleDialog as an AI-script op it skips past; there is no 0xD0 emitter. Player-side minted command and ability names ARE covered (characterdelta.py:1036-1046 com_name/aa_name overlays), so keep those out of scope. Branch commits 21f3200d7, cc3e3ed6f, 36717bab4 and 114bcfe44 read, strip or fork-carry battle text; none author it.
>
> **Engine check:** Confirmed with one correction. btl_init.cs:113-130: names come from FF9TextTool.BattleText(nameIndex++), first TypCount enemy names then AtkCount attack names, with messages starting at TypCount+AtkCount and each type's MesCnt lines. DoEventCode.cs:2726-2731 MESB 0xD0 BattleDialog -> UIManager.Battle.SetBattleMessage. TextPatcher.cs:109 routes >BATTLE to BattleDialogPatchers, applied by PatchBattleDialogString, which is called only from BattleHUD.Public.cs:294/315 (the command title banner and battle-dialog display).
>
> **Correction:** data-only is correct for minted scene ids. Correction: Memoria's >BATTLE patcher rewrites only the displayed banner and dialog strings, conditioned on CommandId/AbilityId/ScriptId. It cannot rename ENEMY_TYPE.name (the target-cursor name, set at scene init), so a 'rename without a fork' through >BATTLE covers attack banners and lines but not enemy names. Enemy names need the per-scene .mes on a minted id.
>
> **Notes:** The claim stands. The GLOBAL scene-id namespace risk is correct: author only on minted ids. Every language's .mes must be edited.

### 5. Tetra Master in the field: card players, card gifts and the tournament ladder

*Minigames & side activities, Memoria data surface -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Any NPC who asks to play cards (116 stock field exports carry a card player, from Alexandria to Treno). Hidden card pickups and cards as prizes (jump rope, Hippaul). The Treno Card Stadium: a random opponent in discs 1-2 (903) and a multi-round tournament in disc 3 (1903).

**Why build it:** The kit's most iconic missing side activity, with no DLL: seat a card player with a chosen stock deck, give cards from chests and events, branch on win or lose (a card shark who hands over a key item), and chain matches into a tournament bracket for any hub town.

**Kit today:** eb/_optables.py:467 only names 0xAE; disasm.py:155 and eblint.py:68 treat it as a terminator. The only card give is the battle win_card (editor/battle_forms.py:129). grep give_card|card_player|card_deck finds nothing in the package. The study lives on unmerged branch claude/feature-research-88c755 (studies/tetra-master/PLAN.md, commit 11d916cb7). Memory project-ff9-tetra-master: near-fully data-moddable.

**Engine surface:** EventEngine.DoEventCode.cs:2433 0xAE MINIGAME(u16 deck) returns 7, so it is a flow terminator. GetSysvar case 19 = card count (the >=5 gate) and case 18 = MiniGame_GetLastBattleResult (EventEngine.GetSysvar.cs:57-68); only test2_530.txt (1903) reads it, 10 times. ff9item.2.cs:428/466: AddItem(512+cardId) gives a card. Stock wrapper test2_25.txt:1780 TetraMaster(4). Stadium random pick test2_243.txt:1176-1264. DictionaryPatch TetraMasterSound (DataPatchers.cs:445).

**First rung:** Add [[npc]] card_deck = 4, emitting the stock wrapper verbatim (count>=5 gate, Yes/No, music swap, fade-white, TetraMaster(4) as its function's last op) on a scratch id. Prove the match launches and the field resumes. Then add give_card on a chest. Then bench the result-sysvar encoding.

**Risks:** 0xAE must be the function's last op, and the post-match re-entry is a lifecycle a probe must reproduce. The result sysvar has one stock reader, so its values are unbenched. Gifts are refused at MaxCardCount. EMinigame stadium hooks are uid-keyed but achievement-only. Tournament state must sit in 8712+.

**Why it ranks here:** High FF9-signature value at eb-stock cost, carried from 116 stock sites. It is discounted from the top three by the unbenched result encoding and the re-entry lifecycle risk.

*Merged from:* Minigames: Tetra Master card players, card gifts and the tournament ladder; Data surface: Card-game data lane (rung 1: the [[card_player]] wrapper)

> **Verifier: Untapped (confirmed).** No card authoring in the package. grep for tetra/card_deck/card_player/give_card/MINIGAME hits only ailint.py:32, disasm.py:152-155 (terminator modelling) and battlepatch.py:74 (the battle win_card drop). items.resolve rejects ids >255 (items.py:42-43), so event.give_item cannot give a card (512+id). give_folklore (event.py:265-273) is the pool-encoding precedent. Research only: commit 11d916cb7 on the unmerged branch claude/feature-research-88c755 (studies/tetra-master/PLAN.md). Memory project-ff9-tetra-master.md says 'no build yet'. Branch claude/tetra-master-sound-effects-5e83d6 is already an ancestor of master and has no commits ahead, so it holds no card lane.
>
> **Engine check:** Confirmed with a correction. DoEventCode.cs:2433-2440 MINIGAME 0xAE reads one u16 deck, calls EventService.SetMiniGame plus the EMinigame stadium/thief/fat-chocobo hooks, and returns 7. GetSysvar.cs:55-57 case 18 = QuadMistDatabase.MiniGame_GetLastBattleResult. ff9item.2.cs:196-201/219/230 route card ids through QuadMistDatabase. The test2_530 (1903 Card Stadium) reads of GetTetraMasterResult are confirmed (:373, :422, :1866...), and no other export reads it. CORRECTION: the stock wrapper does NOT end with TetraMaster(N). test2_25.txt:1780-1792 (103 Alexandria/Square) continues after TetraMaster(4) with `set VAR_GlobBool_160 = 0`, a music restore (RunSoundCode2 34305) and a FadeFilter fade-back. ProcessEvents.cs:315-318 copies the event context on result 7, so the function resumes after the match. The 'must be the function's last op' rule comes from the kit's own modelling (eb/disasm.py:155 TERMINATOR_OPS lists 0xAE), which would treat that stock post-match tail as unreachable.
>
> **Correction:** eb-stock is correct. Carry the stock wrapper verbatim, including its post-match tail. Re-check the kit's 0xAE-as-terminator assumption before emitting: it conflicts with stock's resume-after-match shape.
>
> **Notes:** Highest-signature missing side activity and still fully unbuilt. The result-value encoding is still unbenched, as the candidate says. Before rung 1, reconcile the terminator modelling (disasm.py/ailint.py) with the stock tail at test2_25:1781-1792.

### 6. Cutscene cue track: camera pan/return, screen shake, fade/flash, music cues

*Narrative presentation & AV -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Every directed FF9 scene. The camera glides to reveal a place (the Ice Cavern entrance pan). The screen shudders before a fight (the Madain Sari Eidolon Wall before Ralvurahva). There are white flashes, fades between beats, and music cut or ducked on the dramatic line.

**Why build it:** Turns kit cutscenes from slideshows into directed scenes. Each cue is an existing, in-game-proven encoder exposed as a step, so the new code is thin. It also unblocks visual-novel beats: music faded on a line, a shudder, a flash, a camera reveal.

**Kit today:** content/conductor.py step vocab is say/open/close/wait_window/raise/signals/wait/set_flag/turn/animation/walk/path/teleport/face_player. A consolidator grep of conductor.py finds no MoveCamera, shake or music step, only the entry-fade and then_warp fade. studies/cutscene-authoring/REVIEW.md item B9 names this gap. photo.py already drives MoveCamera/ReleaseCamera in-game, and behaviortoml has flash/sfx verbs for [behavior] only.

**Engine surface:** 0x6F MoveCamera (destX, destY, duration, type 8 = sinusoidal) + 0x70 ReleaseCamera + CalculateScreenOrigin. Shake golden test2_448.txt Main_12 (1605): 16 alternating MoveCamera(+-2) + Wait(1). Pan golden test2_80.txt MoveCamera(176,112,96,8). 0xEC FadeFilter (DoEventCode.cs:632). RunSoundCode 34305 All Musics Volume Intpl (3,567 stock sites), 2048/2304 suspend/restore, 16903 skip phrase.

**First rung:** Add a { shake = 16 } step to the narration flavor only, emitting the exact test2_448 Main_12 loop. Bench on a scratch id; the owner compares it against the Eidolon Wall shudder.

**Risks:** MoveCamera holds until ReleaseCamera, and EnableCameraServices(0,0,0) silently drops later moves (photo-mode findings). FadeFilter's two channels are shared with the dim brackets (the raise law). A music-volume fade must be restored or the next field inherits silence. Fix the REVIEW section A dispatch/editor defects first.

**Why it ranks here:** High-value presentation pillar for every campaign, grounded with stock goldens and encoders already proven in photo mode. Effort M, with known channel-sharing hazards.

*Merged from:* Narrative: Cutscene cue track (incl. mid-scene music direction)

> **Verifier: Untapped (confirmed).** Conductor/cutscene step vocabulary: content/conductor.py:172 TAG_STEP_KINDS (walk/path/teleport/face_player), content/cutscene.py:174/183 TEXT/WINDOW_STEP_KINDS, build.py:3328/9074 global keys say/wait/set_flag + window steps. There is no camera, shake, fade, music or sfx step. Prior art names the gap exactly: studies/cutscene-authoring/REVIEW.md:372-377 ('No fade, music, SFX, camera, show/hide or give-item step, while every encoder exists'; 'Music is entry-only'), item B9 at :448 ('Five cue steps — fade, music, sfx, camera, give_item'), still listed as deferred at :39. Encoders exist: eb/opcodes.py:461 fade_filter, :466 move_camera, :480 release_camera. Only content/photo.py:577-648 calls move_camera/release_camera. [music] stop/song is entry-only (FORMAT.md:3073).
>
> **Engine check:** Confirmed. Shake golden: test2_448.txt:1002-1015 (1605 Mdn. Sari/Eidolon Wall) Main_12 = Wait(4), then a 16-iteration loop of CalculateScreenOrigin + MoveCamera(GetScreenCalculatedX±2, GetScreenCalculatedY, 1, 0) + Wait(1). Pan golden: test2_80.txt:220/2048/2710 (300 Ice Cavern/Entrance) MoveCamera(176,112,96,8). FadeFilter 0xEC and RunSoundCode 34305 appear in the stock card wrapper too (test2_25:1779-1792).
>
> **Correction:** eb-stock is correct.
>
> **Notes:** A planned-but-deferred item (REVIEW B9), not new discovery, but unbuilt. The candidate's hazards are accurate: MoveCamera must pair with ReleaseCamera; the FadeFilter channels are shared with the raise law; a music volume fade must be restored.

### 7. Tuning FF9's real minigames on verbatim forks (the [chocobo] lane generalised)

*Minigames & side activities -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** The prize ladders and difficulty of the shipped side games: jump rope thresholds (20/50/100/200/300/1000, King of Jump Rope), Hippaul's level ladder (10..80, Athlete Queen), Quale's frog rewards, the Treno auction's lots and prices, the Nero shuffle payout and cap, and Queen Stella's rewards.

**Why build it:** One block per minigame ([jumprope], [hippaul], [quale], [auction]), exported as zero edits and edited like [chocobo]. Modders rebalance FF9's own side games without touching bytecode. Edits land where the prize is set, so popup and reward always agree. A pure carry lane on top of proven machinery.

**Kit today:** The machinery exists in content/chocobo.py (scan, export_toml, resolve_edits) and logic_edit.py's kinds (item, gil, txid, flag_index, operand, item_display, item_count, switch_case, expr_literal). Only Hot & Cold has a resolver, proven in place on 2950-2952. grep jumprope|hippaul|quale|stella|auction in content/ finds no resolver.

**Engine surface:** Jump rope test2_25.txt:959-1153 (VAR_GlobInt24_43 thresholds; AddItem 535/590/605/588; key 282). Hippaul test2_510.txt:968-1260 (level >= 10..80; key 283). Quale test2_182.txt:1080-1105 (switchex on GetFrogAmount). Auction test2_249.txt:1572-1650 (lot cascade). Shuffle test2_518.txt:1293-1325 (payout doubling, cap 25600).

**First rung:** Write a jump-rope scanner over a verbatim 103 fork that finds the six threshold compares and prize literals, and round-trip export_toml to zero edits (byte-identical), mirroring chocobo.scan. Then make one prize edit on a scratch id.

**Risks:** Quale's thresholds are switchex KEY values, and no logic_edit kind rewrites a key yet. FrogHandler.Rewards clamps in C#. Disc-1 and disc-3 copies (103/2456, 909/1909, 911/1911) need parallel edits. Every language's .eb must be patched. HUD text needs the donor block.

**Why it ranks here:** Extends an in-game-proven lane across five stock minigames, grounded to export line ranges. It is pure carry with zero new runtime surface, which is exactly the project's law. Effort M.

*Merged from:* Minigames: Tuning the real minigames on verbatim forks

> **Verifier: Partly there already.** The generic [[logic_edit]] lane already reaches most of the claimed bytes on ANY verbatim fork. logic_edit.py:44-45 kinds field/item/gil/txid/flag_index/operand/item_display/item_count/switch_case/expr_literal; the handlers at :366-390 include expr_literal for a B_CONST inside an expression (thresholds like `>= 10`) and item/item_count/item_display for prizes. So an author with logic-map can re-prize jump rope, Hippaul or the auction today. What is missing is the per-minigame scanner/exporter (the content/chocobo.py pattern: scan -> export_toml -> resolve to logic_edit dicts); a grep of content/ for jumprope/hippaul/quale/auction/stella finds none. One genuine byte-level gap: Quale's ladder is switchex KEY values (test2_182.txt:1080 `switchex 6 ( GetFrogAmount ) case 2/5/9/15` -> `set VAR_GlobUInt16_66 = <item>`), and switch_case (logic_edit.py:245-260, :436) only redirects arms, it does not re-key them.
>
> **Engine check:** Goldens verified. Hippaul test2_510.txt (1850 Alexandria/Main Street) :968-989 `Minigame_HippaulLevel >= 10..80`, with key 283 gated at :989. Jump rope test2_25.txt (103) :1151 `>= 1000 && GetItemCount(282)==0`, :2994-3006 the 100/200/300 bands, card prize in the 959-975 region. Quale test2_182 (657 Marsh/Pond) :1080-1090. Shuffle test2_518 (1858 Alexandria/Wpn. Shop) :1308/:5459 `< 25600` cap. The auction cascade at test2_249 (909 Treno/Auction Site) was not opened.
>
> **Correction:** eb-stock is correct, but most of the value is a convenience layer over an existing, proven lane. The only new byte machinery needed is a switch-KEY rewrite kind for Quale.
>
> **Notes:** This fits the carry law well, but its incremental value is lower than stated: power users can already do the prize and threshold edits with [[logic_edit]]. I could not confirm which named game the 1858 'Nero shuffle' is; the 25600 cap is there. The disc-1/disc-3 duplicate fields and per-language .eb copies need parallel edits, as the candidate notes.

### 8. Key-item locks and 'use the item?' prompts

*Field gameplay & puzzles, Minigames & side activities -- size S, built on stock `.eb`, coverage partial.*

**In FF9:** Gizamaluke's Grotto 'Ring the bell / Forget it' doors that use up a Gizamaluke Bell, with the Holy Bell for the last (704/705). Also the Ipsen mirrors, Kupo Nut, the Unusual/Beautiful/Strange Potion turn-ins, and Morrid's three coffees traded for the Theater Ship Maquette.

**Why build it:** Lock-and-key dungeons and fetch or turn-in quests that use the game's real Key Items menu (plus the kit's Folklore key items) instead of invisible flags. It also enables 'bring 3 of X' ladders and the collection-quest lane.

**Kit today:** Gates are flag-only (FORMAT.md:1167-1190, 1464-1515, 2190-2195). A consolidator grep of FORMAT.md for requires_item/have_item finds nothing. give_item/take_item resolve REGULAR items only (content/event.py:257-283). give_folklore grants custom key items silently (folklore.py:198-200). behavior have_item refuses ids outside 0..254 (behavior.py:2272-2285). keyitems.py resolves real key-item names, but no gate compiles from them.

**Engine surface:** B_HAVE_ITEM -> ff9item.FF9Item_GetCount_Generic (EventEngine.DoCalcOperationExt.cs:13-19). AddItem/RemoveItem -> FF9Item_Add/Remove_Generic (DoEventCode.cs:1496/1512; ff9item.2.cs:185/206), with key items encoded as 256+id. Golden test2_188.txt:1254-1310 (GetItemCount(269), RemoveItem, EnablePathTriangle). Morrid test2_119.txt:556-565 (GetItemCount(285..287) -> RemoveItem x3).

**First rung:** Add requires_item = '<key item name>' (plus consume = true) to [[gateway]], [[choice]] options and [[event]], compiling const(256+k) B_HAVE_ITEM. Bench a door that refuses until the ~ menu grants a Gizamaluke Bell, then opens and consumes it exactly once.

**Risks:** Consuming a REAL story key item on a fork or real save can break later stock progression, so lint stock key ids unless the author opts in. Key items keep obtained and used bits in a legacy bitfield plus rareItemsEx, so bench what RemoveItem does to 'used'. Regular and key item names can collide in the resolver.

**Why it ranks here:** S-effort, eb-stock, with a stock golden. A staple RPG mechanic composing with shipped gates and folklore items. Grounding is solid.

*Merged from:* Field: Key-item locks and 'use the item?' prompts; Minigames: Morrid's coffee trade (item-gated [[choice]] row)

> **Verifier: Untapped (confirmed).** Authored gates are flag/scenario only. In FORMAT.md the requires_* keys are just requires_flag, requires_flag_clear and requires_scenario (no requires_item or have_item). items.resolve caps at 0-255 (items.py:42-43), so give_item/take_item (content/event.py:257-279) cannot touch key items (256+id) or cards. Partial prior art exists ONLY in the [behavior] lane: behavior.py:2272-2285 have_item (regular items 0..254, refuses others), the item-pool currency at behavior.py:840-848 (B_HAVE_ITEM gate + RemoveItem), and a display-only HUD `expr:const(256) B_HAVE_ITEM` (behavior.py:979). None of these is a door, choice or event gate. give_folklore grants pool-encoded key items silently (event.py:265-273) but nothing gates on them.
>
> **Engine check:** Confirmed. ff9item.2.cs:185-233 FF9Item_Add/Remove/GetCount_Generic route 256+id to rare_item_obtained; GetCount returns 0/1 for key items. The candidate's 'used bit' risk is resolved by the source: FF9Item_RemoveImportant (ff9item.2.cs:327-331) removes the id from BOTH rare_item_obtained and rare_item_used, and AddImportant clears 'used'. Goldens: test2_188.txt (704 Gizamaluke/Bell Room) :1305-1310 GetItemCount(269) -> RemoveItem(269,1), else RemoveItem(268,1), then EnablePathTriangle(212,1). test2_119.txt:556-565 (457 Mountain/Shack, Morrid) GetItemCount(285)&&(286)&&(287) -> 'Sure/No way' -> RemoveItem x3.
>
> **Correction:** eb-stock is correct.
>
> **Notes:** The claim stands. It composes naturally with candidate 2 (the 704 golden is the same branch: item check + consume + tile animation + triangle enable). The lint against consuming real story key items on forks is the right guard.

### 9. Area title cards: FF9's arrival lettering for new places

*Menus, UI & meta, Narrative presentation & AV -- size S, built on stock `.eb`, coverage partial.*

**In FF9:** The large stylized place name that fades in on first arrival: 'Evil Forest', 'Ice Cavern', 'Dali', 'Lindblum', 'Burmecia', 'Chocobo's Forest' (38 fields). It drifts while the camera pans, holds, and fades away.

**Why build it:** FF9's best-known 'you have arrived somewhere new' moment for custom regions. The script is carried verbatim from Ice Cavern, the overlay pipeline is already proven by [[gauge]], and the human paints only the lettering PNG.

**Kit today:** content/areatitle.py (verified) only prepends ShowTile(i,0) to HIDE an inherited title, plus [field] hide_area_title (build.py:8591-8602). There is no authoring key. The substrate exists: content/gauge.py appends PNG overlays to a novel .bgx or a USE_BASE_SCENE hybrid and drives them with SetTileColor. Note: the data census marked 'mapLocalizeAreaTitle' covered, but that is only the read/hide side.

**Engine surface:** Stock lifecycle test2_80.txt:222-237 / Main_Loop (300 Ice Cavern): SetTilePositionEx drift, MoveCamera(176,112,96,8), ShowTile(2/3,1), a SetTileColor ramp 0->128 in steps of 2 per Wait(1), Wait(60), ramp down, once-flag. FieldMap.cs:2267 fieldMapNameWithAreaTitle only re-textures the 38 stock maps per language, so a novel card is a painted overlay.

**First rung:** Add [area_title] image = 'title.png', once = true on a novel bench: append one overlay through the gauge path, emit test2_80's ramp in Main_Init behind a safe-band once-flag, ~ Reload, and capture the fade with game_snap.

**Risks:** Overlays are world-anchored, so on scrolling fields the card scrolls with the art. Lettering is per language (7 PNGs or one neutral). The OVERLAY-TEXTURE-CACHE law needs content-hashed names. The ramp must not race the entry fade. On verbatim forks the donor's title must not double-fire.

**Why it ranks here:** Verbatim stock carry on a proven overlay pipeline, S effort, high presentation payoff. Two sweeps independently converged on it. Art is a human task.

*Merged from:* UI: Area title cards ([area_title]); Narrative: Location title card

> **Verifier: Partly there already.** Kit: ff9mapkit/ff9mapkit/content/areatitle.py (hide() only prepends ShowTile(i,0)); ff9mapkit/ff9mapkit/areatitle.py (reads mapLocalizeAreaTitle manifest); build.py:8591-8602 ([field] hide_area_title); FORMAT.md:98; FORMAT.md:217-234 ([[layers]] = static PNG overlays, no show/fade keys). The only ShowTile/SetTileColor emitters in the package are areatitle.hide and gauge.py's daemon (0x59). Prior art that was DELIBERATELY removed: commit 6bef21c2b 'drop the speculative area-title fade scaffold -- verbatim forks carry their own title' (deleted apply(mode='fade') + SETTILECOLOR const). No branch holds an authoring lane (git branch -a / git log --all --grep 'area.title|title card' -> only hide/autohide commits 617dd94d2, 8613e22f6, 640364ae6). Stock: C:/gd/FFIX/reference/test2/test2_80.txt (= field 300 Ice Cavern/Entrance) lines 66-67 ShowTile(2/3,0) in Main_Init, 191-192 SetTilePositionEx(2/3,24,0,0), 220-237 MoveCamera(176,112,96,8), Wait(96), ShowTile(2/3,1), SetTileColor ramp +2/frame to 128, Wait(60), ramp down. Engine: FieldMap.cs:2267 fieldMapNameWithAreaTitle (38 entries counted); DoEventCode.cs:1725-1752 BGLCOLOR(0x59)->EBG_overlaySetShadeColor, BGLMOVE(0x5A)->EBG_overlayMove.
>
> **Engine check:** Exists and works as claimed: ShowTile 0x5B / SetTileColor 0x59 / SetTilePositionEx 0x5A are stock opcodes with handlers in EventEngine.DoEventCode.cs (1725-1752); the stock Ice Cavern lifecycle is verbatim in test2_80.txt. One description nit: SetTilePositionEx(2,24,0,0) is a one-shot overlay MOVE (dx/dy/depth) issued once in Main_Loop before the pan, not a continuous drift. The stock ramp uses a gEventGlobal scratch word (VAR_GlobUInt16_43) and stock once-flags (GlobBool_162/163); a kit emit should use entry locals (gauge.py's loc-byte daemon pattern) and a safe-band (>=8712) once-flag instead.
>
> **Correction:** eb-stock holds. Simpler substrate than claimed: a novel field's [[layers]] already appends overlays, so the title PNG can ride as a front (small-z) layer plus a ShowTile/SetTileColor ramp; the gauge overlay path is only needed for BG-borrow hybrids.
>
> **Notes:** Coverage is PARTIAL as the candidate says (read + hide; verbatim forks carry the donor's own card, in-game proven on Ice Cavern journey 6200), so the gap is precisely an authored card for NOVEL/synth fields. Do NOT emit for verbatim forks (6bef21c2b's verdict: it doubles the card and re-fires the donor's warp). Art (lettering PNG) is a human task; overlays are world-anchored, so scrolling fields must place it at the post-pan camera position as Ice Cavern does.

### 10. Vehicle feel and traversal table (TransportControls.csv) as a kit verb

*World map travel, Memoria data surface -- size S, built on data files, coverage partial.*

**In FF9:** How every mode of travel feels and where it may go: walking, the five chocobo colours (reef, mountain, ocean, gold ground/air), Blue Narciss, Hilda Garde III, Invincible. This covers speed, turning, flight, camera type, engine SE, music slot, whether random battles fire, collision radius, and the topograph mask (why the red chocobo climbs mountains).

**Why build it:** The cheapest high-impact world lane: a faster Choco, an airship that can't land in forests, a boat that may beach, encounters on the airship for hard mode. It hot-applies on a world re-entry, and productizing the proven study script is pure carry. It is also the substrate for custom vehicles, the chocobo ladder and per-vehicle music.

**Kit today:** Read-only in world/gamecam.py and workspace/worldview3d.py (consolidator grep confirms only readers in the package). The writer exists only as a study: studies/custom-vehicle/transport_controls.py --deploy, with rung 0 in-game proven ('walks on water / up mountains', memory project-ff9-overworld-vehicles). The cli.py world-* list has no transport verb.

**Engine surface:** StreamingAssets/Data/World/TransportControls.csv (19 columns) -> Memoria/World/WorldConfiguration.cs:123 PatchWorldCHRControl (GetCsvWithHighestPriority, re-read every world load via WMScriptDirector.cs:27). Consumed by ff9.w_movementChange (ff9.cs:5949). Rows map 1:1 to gEventGlobal[190] mode.

**First rung:** world-transport --list prints the stack's effective 12 rows by name (regenerated from the install). Then one --set edit (Yellow Chocobo speed_move 200 -> 300) deployed to FF9CustomMap-world with a revert. The owner rides Choco after a field round trip.

**Risks:** Whole-table highest-priority wins. type_cam must be carried explicitly (the FixTypeCam pass is skipped). Type 3 has no input handler. Rows beyond 9 hit THE LOAD LAW. limit0/limit1 are easy to invert. A bad mask can strand the player. World co-op fingerprints the csv (NetSyncClient c3). Never commit stock rows.

**Why it ranks here:** Data-only, S, already in-game proven as a study script, and it hot-reloads. Value is high for any overworld mod. It ranks below the field-side signature lanes only because it is retuning rather than a new mechanic.

*Merged from:* World: Vehicle feel & traversal table lane; Data surface: Vehicle tuning as a kit verb (TransportControls.csv)

> **Verifier: Partly there already.** Readers only in the package: ff9mapkit/ff9mapkit/world/gamecam.py:12,88,122-126 (transport_table reads the stack's TransportControls.csv), workspace/worldview3d.py. No writer: cli.py has no transport/vehicle verb (grep of add_parser). Writer exists only as a study: studies/custom-vehicle/transport_controls.py (12 rows transcribed, --deploy to FF9CustomMap-world) and studies/terrain-malleability/ingame/veh_PLAN.md. Memory project-ff9-overworld-vehicles.md:336 'RUNG 0 -- CUSTOM VEHICLE PHYSICS IS PURE DATA ... IN-GAME PROVEN', :419-420 lists '[[vehicle]] productization (... CSV row from one TOML block)' as still to do; :457 the limit0/limit1 topograph-mask law. No vehicle/transport branch (git branch -a). Engine: Memoria/World/WorldConfiguration.cs:21-25 PatchAllWorldConfig -> :123-140 PatchWorldCHRControl (GetCsvWithHighestPriority, requires >=12 rows, replaces ff9.w_moveCHRControl wholesale), called from Global/WM/WMScriptDirector.cs:27 on world load; DataResources.cs:124 CHRControlFile. Base install ships StreamingAssets/Data/World/TransportControls.csv. Co-op fingerprints it: NetSyncWorldWalk.cs:2184 / NetSyncClient.cs:11000 (c3).
>
> **Engine check:** Confirmed: the CSV replaces the whole control table on every world-scene load (hot-applies on a world re-entry, no relaunch). The study script's own notes (type_cam must be explicit because the FixTypeCam static-ctor block never re-runs; type 3 has no input arm) are corroborated by the in-game rung 0.
>
> **Correction:** data-only confirmed. Note FF9CustomMap-world currently has NO StreamingAssets/Data/World folder (world layer moved to backups in the 2026-11-08 world reset), so the study deploy is not live; a kit verb must regenerate the 12 base rows from the user's install (base StreamingAssets copy) rather than committing the transcribed stock rows.
>
> **Notes:** Coverage claim (partial: read-only + study writer) is accurate. Game nit: the chocobo set is Yellow (Choco) plus Light Blue/reef, Red/mountain, Deep Blue/ocean, Gold ground/air. Value pitch 'a boat that may beach' needs care: memory records Blue Narciss's mask as deep-sea only and landing as scripted UX, so beaching is a mask edit plus the existing scripted landing, not a free toggle. Whole-table highest-priority-wins means co-op peers must ship the identical file (c3 fingerprint).

### 11. Enemy traits Memoria adds: out-of-reach, enemy support abilities, enemy Trance glow, enemy weapons

*Battle mechanics -- size S, built on data files, coverage untapped.*

**In FF9:** Enemies hovering out of melee reach (where Freya's Jump and long-range attackers matter), bosses with their own support abilities (Auto-Regen, counters), enemies that Trance with their own glow (vanilla needed a separate scene for Trance Kuja), and enemies holding a weapon model.

**Why build it:** Reuses the kit's BattlePatch emitter and validator unchanged. Designers get airborne enemies, boss support-ability kits in the same [[ability_feature]] DSL the kit already emits for players, enemy Trance phases, and armed enemies.

**Kit today:** battle/battlepatch.py:55-81 ENEMY_FIELDS ends at max_mp_damage_limit (consolidator-verified at line 79). There is no OutOfReach, SupportingAbilityFile, WeaponModel, TranceGlowingColor or TextureFiles field. Only the scene-wide no_neighboring flag is covered.

**Engine surface:** Global/SB2/SB2_MON_PARM.cs:150-175 [PatchableField]s (verified: OutOfReach :151, SupportingAbilityFile :157, TranceGlowingColor :174, Weapon*). Consumers: btl_init.cs:170 (out_of_reach); BTL_SCENE.cs:169-181 (per-enemy SA file -> ff9abil.LoadAbilityFeatureFile); btl_init.cs:186-188 and btl_stat.cs:431 (trance glow); BattleCaster.cs:40-45 EnemyTranceBonusAttack; SV_FunctionEnemy[110] toggles reach at runtime (btl_scrp.cs:346).

**First rung:** Add [[battle_enemy]] name='Goblin' out_of_reach=true on the bt_goblin bench and relaunch. Zidane's melee Attack should fail to reach while Vivi's Fire lands.

**Risks:** BattlePatch needs a RELAUNCH. Check the array-valued PatchableField syntax against DataPatchers. Per-enemy SA features may be limited like the GlobalEnemy blocks. Enemy Trance needs a scripted way in (an AI write to member 148).

**Why it ranks here:** Cheapest battle lane: data-only and S, extending an existing emitter, with engine fields verified. Value is moderate-high and mostly for new content rather than fidelity.

*Merged from:* Battle: Enemy traits Memoria adds

> **Verifier: Untapped (confirmed).** Kit: ff9mapkit/ff9mapkit/battle/battlepatch.py:55-81 ENEMY_FIELDS ends at max_mp_damage_limit; :108 only the scene-wide no_neighboring. grep OutOfReach|out_of_reach|SupportingAbilityFile|TranceGlowingColor|WeaponModel|TextureFiles over ff9mapkit/ff9mapkit and docs -> no authoring hits (palette-swap enemies go through battle/skinmint.py GEO mints, not TextureFiles). No commits (git log --all --grep 'out.of.reach|SupportingAbilityFile|enemy trance|enemy weapon'). Engine: Global/SB2/SB2_MON_PARM.cs:150-175 [PatchableField] OutOfReach, TextureFiles, SupportingAbilityFile, WeaponModel/WeaponTextureFiles/WeaponSize/WeaponAttachment/WeaponOffsetPos/WeaponOffsetRot, TranceGlowingColor. Consumers: btl_init.cs:170 (out_of_reach = OutOfReach || NoNeighboring), btl_init.cs:186-188 (trance glow defaults FF/60/60), btl_stat.cs:431, BTL_SCENE.cs:169-181 (SA file -> ff9abil.LoadAbilityFeatureFile), btl_scrp.cs:346 (SV 110 reads reach), btl_scrp.cs:690-698 (member 148 sets trance, needs HasTrance), btl_init.cs:64 (enemy t_gauge=1 unless resists Trance). DataPatchers.cs:719-734 parses array PatchableFields space-separated; DataPatchers.cs:209-222 applies Enemy tokens to SB2_MON_PARM by reflection.
>
> **Engine check:** Exists and does what is claimed. Ordering verified: BTL_SCENE calls DataPatchers.ApplyBattlePatch(this) BEFORE the SupportingAbilityFile load loop, so a BattlePatch-set SupportingAbilityFile is honored. The btl_init comment's '.memnfo' route is stale (AssetManager.cs:872: memnfo no longer used except sound) -- BattlePatch is the real route. Enemy Trance is reachable from existing kit surface too: resist_status controls t_gauge, and an [[scene.ai_insert]] write to member 148 = 255 triggers it.
>
> **Correction:** data-only confirmed (BattlePatch emitter extension; SupportingAbilityFile additionally needs a text asset shipped in the mod folder, loaded via AssetManager.LoadString). Array fields are space-separated on one line.
>
> **Notes:** Cheapest real battle gap: ENEMY_FIELDS just needs the remaining PatchableFields. TranceGlowingColor is cosmetic; the trance mechanic itself is already reachable. Weapon* fields need a model name the engine can resolve (the kit's custom-model mint path). Relaunch required (BattlePatch).

### 12. In-place stock dialogue rewrites (TextPatch >DIALOG, gated on story state)

*Memoria data surface, Narrative presentation & AV -- size M, built on data files, coverage untapped.*

**In FF9:** Any line any NPC says in the real game, e.g. an Alexandria townsperson, a Lindblum guard, a Treno noble, made to react to a mod's campaign state. Later rungs extend to battle messages (>BATTLE) and UI labels (>INTERFACE).

**Why build it:** Edit what a REAL field's NPC says without forking it and without the text-block shadow trap: no .mes is replaced, so the location's other lines and voice keys are untouched. Lines can be gated on story flags, so stock NPCs react to a mod's campaign. It works the same on verbatim forks, because a fork keeps its donor's FieldZoneId.

**Kit today:** content/itemtext.py documents all four TextPatch scopes (lines 7-8) and has merge_text_patch/revert_splice machinery, but emits only >DATABASE. Searched FieldZoneId, SpeakerModelId, >DIALOG and PatchDialogString in the package: no hits.

**Engine surface:** Memoria/Configuration/TextPatcher.cs:107 '>DIALOG' and :118 PatchDialogString (verified). NCalc params RawText, FieldZoneId, TextId, SpeakerModelId, DialogFlags, LineCount, plus commonNCalcFunctions (GetEventGlobalByte, HasKeyItem, GetItemCount, IsCharacterInParty), :296-306. Called at Global/Dialog/Dialog.cs:743 and DialogManager.cs:126/144. Mod-root TextPatch.txt, read at launch.

**First rung:** Pick one stock line (the kit .mes reader gives block and TextId) and emit one >DIALOG patcher with [code=Condition]FieldZoneId == X && TextId == Y[/code] and a full replace, through itemtext.merge_text_patch. Relaunch and game_snap. Then add GetEventGlobalByte(n) and flip it with the ~ menu.

**Risks:** Every patcher's condition runs on every dialog box (time cost). TextId for multi-page and choice boxes must match the kit's .mes indexing. Needs a RELAUNCH. TextPatch.txt is mod-folder global, so merge with markers and never overwrite.

**Why it ranks here:** A genuinely new pillar (the living stock world reacts to mod state), data-only on a verified patcher, and it sidesteps the project's worst text trap. Effort M and a per-dialog cost keep it out of the top ten.

*Merged from:* Data surface: In-place stock dialogue rewrites (TextPatch >DIALOG)

> **Verifier: Untapped (confirmed).** Kit: ff9mapkit/ff9mapkit/content/itemtext.py:1-40 documents all four scopes but emits only >DATABASE; grep '>DIALOG|FieldZoneId|SpeakerModelId|PatchDialogString|>INTERFACE|>BATTLE' in ff9mapkit/ff9mapkit -> only that docstring. No dialogue-patch verb in cli.py (dialogue / dialogue-import are read/view; import --dialogue re-authors on a fork). git log --all --grep 'TextPatch|>DIALOG' -> only deploy-splice and item_text commits. Studies mention it only as a hazard: studies/story-trace/research/o6_design.md:2661 (a stacked >DIALOG patcher would void story-trace P-TEXT runs) and studies/coop-review/REVIEW.md:424 finding 59 (SpeakerModelId differs on a self-dressed guest). Engine: Memoria/Configuration/TextPatcher.cs:105-116 scope leaders, :118-163 PatchDialogString (params RawText, FieldZoneId, TextId, DialogFlags, SpeakerModelId, SpeakerAnimationId, SpeakerIdleAnimationId, LineCount, + SearchCount/SpriteExists/GetTextVariable), :291-306 GetExpression attaches NCalcUtility.commonNCalcFunctions; NCalc/NCalcUtility.cs:92-125 GetItemCount, HasKeyItem, IsCharacterInParty, GetEventGlobalByte. Call sites Global/Dialog/Dialog.cs:743, DialogManager.cs:126/130/144. DataPatchers.cs:29/123 read TextPatch.txt per mod folder at startup.
>
> **Engine check:** Verified as claimed: >DIALOG patchers run on every field dialog page with story-state NCalc functions available, so a stock NPC line can be rewritten conditionally without replacing any .mes.
>
> **Correction:** data-only confirmed; RELAUNCH to load (DataPatchers.Initialize). Merge into the folder's TextPatch.txt under the kit's existing // marker splice (itemtext/deploy already do this atomically).
>
> **Notes:** Genuinely new and sidesteps the text-block shadow trap. Project-specific risks beyond the candidate's list: (1) it silently perturbs the story-trace harness's P-TEXT/page witnesses on any stock page it rewrites (o6_design.md:2661), so patched TextIds must be disclosed to that harness; (2) SpeakerModelId-keyed conditions diverge on a co-op guest whose speaker is self-dressed (coop finding 59) -- key on FieldZoneId+TextId instead. ApplyPatch applies only the first matching modifier per patcher (itemtext.py note).

### 13. Friendly Monsters: battles where a creature asks for an item

*Battle mechanics, Minigames & side activities, World map travel -- size M, built on stock `.eb`, coverage untapped.*

**In FF9:** Ghost, Mu, Ladybug, Jabberwock, Yeti, Nymph, Feather Circle, Garuda and Yan. A polite monster in a world-map special area asks for an item (Ore, Emerald...). Give it and it leaves bonus AP and a gift; attack it and it flees. Finishing them all weakens Ozma.

**Why build it:** An iconic FF9 side-quest shape as an authoring lane: a creature that wants item X, pays Y AP plus item Z, records a story bit, and escalates across encounters. Placement rides the kit's existing world-encounter codec; the sensors are already proven by the ledger.

**Kit today:** world/worldpack.py parses and writes the 9x12 'specials' table byte-exact (SPECIAL_IDX=4), but apply_config exposes only [[set]]/[remap] on the 355 encounters. journal.py:984-991 marks friendly monsters untracked; only Yan's bit 1584 is decoded. grep 'friendly' in battle/ finds only adjective uses. Prior art that de-risks it: the fight ledger already reads the gift sensor B_SYSVAR[28]/[29] in-game (battle/ledger.py:78-99), refuting eb-uses-board's 'AI cannot sense the player' claim (BOARD.md:218).

**Engine surface:** Scene ids in Global/btl_para.cs:405-411 (NonDyingBossBattles). Gift sensor EventEngine.GetSysvar.cs:88-98 / btl_scrp.GetCurrentCommandData. Payout: SetBattleData 44 bonus AP (btl_scrp.cs:862), result 7 flee (:801-804). World placement: ff9.cs:8864-8879 sworldEncountSpecial + w_friendlyBattles; activation ff9.cs:9052 ORs gEventGlobal[194] | [198]<<8. BattleAchievement.cs:47-52 (Yan 1584).

**First rung:** Offline: battle-ai disassembly of Friendly Mu (scene 252) to find the gift compare and payout idiom, plus world-encounters --specials listing each creature's 12 area indices. Then retune Mu's wanted item with a same-length [[scene.ai_patch]] and meet it.

**Risks:** Minted scene ids fall outside the hardcoded NonDyingBossBattles set, so under the default CustomBattleFlagsMeaning=0 an attacked friendly can die instead of fleeing. THE ZONE-KEY LAW: minted terrain is area 0, shared with the Alexandria start. Byte 198 also holds the Ragtime counter. Battle .eb whole-clobbers per folder.

**Why it ranks here:** Three sweeps converged on it; it is FF9-signature and the battle and world halves are both grounded. The NonDyingBossBattles trap and the zone-key law discount feasibility for minted content.

*Merged from:* Battle: Friendly Monsters; Minigames: Friendly monsters (item-request encounters); World: Friendly Monster sidequest lane

> **Verifier: Partly there already.** Kit already has a placement slice: ff9mapkit/ff9mapkit/world/worldpack.py:12-17 documents scene[3] as 'the friendly/special variant', and apply_config (:258-290) lets world-encounters [[set]] write scene0..scene3 per record, so the friendly SCENE in a record is authorable; the specials table (SPECIAL_IDX=4, 9x12 areas) is parsed and LISTED (cli.py:7341-7344 prints each creature's areas) but not writable. Battle side: stock friendly AI is retunable via existing [[scene.ai_patch]]/ai_insert (battle .eb codec). journal.py:984-991 marks meta.friendly_monsters untracked (only Yan bit 1584). Sensors: battle/ledger.py:78-99 already reads B_SYSVAR[28]/[29] in-game. No friendly-monster study/branch (studies grep hits only the completion-journal; friendly-* branches are unrelated worktree names, fully merged). Engine: Global/ff9/ff9.cs:8864-8879 (w_friendlyBattles built once from specials' scene[3]), ff9.cs:9052-9066 w_worldMapConstructor, btl_para.cs:405-411 NonDyingBossBattles (Garuda 723, Ghost, Jabberwock, Ladybug, Mu 252/363/364/838, Nymph, Yeti; no Feather Circle/Yan rows), btl_scrp.cs:785-805 code 33 with BTL_RESULT_ENEMY_FLEE, :861-862 code 44 AP, EventEngine.GetSysvar.cs:88-98, EventEngine.cs:198-205 IsFriendlyBattleOnly, BattleCalculator.cs:79-80 IsFriendlyBattle. Memoria.ini:189 CustomBattleFlagsMeaning = 0.
>
> **Engine check:** Mostly as claimed, one correction: gEventGlobal[194] | [198]<<8 at ff9.cs:9052 is a COMPLETION mask that RETIRES a creature (for each set bit, every special area's scene[3] is overwritten with scene[2]); it does not activate anything. w_friendlyBattles is built once per process (Count==0 guard), so specials edits are relaunch-only (already true of the discmr override). Gift sensor, flee result 7 and bonus-AP code 44 verified.
>
> **Correction:** Split it: the CARRY lane is data-only + eb-stock and already half-present -- re-place a STOCK friendly scene via world-encounters [[set]] scene3 and retune its wanted item/payout with a same-length [[scene.ai_patch]]; stock scene ids stay inside the hardcoded NonDyingBossBattles set, avoiding the overkill trap. Minting NEW friendly scenes is the risky part (outside the hardcoded set while CustomBattleFlagsMeaning=0, which is user-global). Writing the specials table needs a small worldpack extension (codec already byte-exact).
>
> **Notes:** Candidate said 'untapped'; it is partial (scene3 slot writable, specials listed, AI patchable). Game check: the nine are Ghost, Mu, Ladybug, Jabberwock, Yeti, Nymph, Feather Circle, Garuda, Yan; completing the set (Yan last) weakens Ozma -- consistent with the Yan bit 1584. Minted terrain is area 0 (zone-key law) and byte 198 is shared with the Ragtime counter -- both risks stand.

### 14. Scripted story battles: fights that end on a condition, plus a field branch on the result

*Battle mechanics -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Unwinnable or interrupted story fights: Beatrix 1-3 ending after Stock Break, the first Black Waltz 3 interruption, Festival of the Hunt fights ending when the clock runs out, Vice stealing and fleeing. Afterwards the field plays a different scene depending on how the fight ended.

**Why build it:** Story battles are FF9's main way of telling story through combat. Campaign authors could stage a boss you can't beat, an HP-threshold exit with a line, or a timed escape, and have the field react. It adds the missing 'how did it end' branch beside the fight ledger.

**Kit today:** [deathrules] handles only the defeat path (FORMAT.md:3034-3040). [[scene.ai_insert]] can emit any opcode raw, but there is no declarative outcome block. battle/battleai.py:146-168 only DETECTS the clock-coupled end. No kit content branches on B_SYSVAR[27]. The non_dying_boss flag doc says 'survives HP=0' (scene_data.py:52-59).

**Engine surface:** 0x4A RunBattleCode (DoEventCode.cs:1517-1526) -> btl_scrp.SetBattleData (btl_scrp.cs:768-865). Codes: 32 disable ATB, 35 enable ATB, 33 end with result (1 victory, 2 no-pose, 3 defeat, 4 escape, 5 interrupted, 6 game over, 7 enemy flee), 36 camera, 37 next field, 38 gil, 44 AP. The field reads B_SYSVAR[27] = btl_result (GetSysvar.cs:86-87). HP floor: btl_para.cs:15-55, 344-413.

**First rung:** On the bt_goblin bench, add an [[scene.ai_insert]] in the proven HP<50% branch emitting RunBattleCode(32) then (33,5). The trigger field's tag-10 handler shows a message only when B_SYSVAR[27]==5.

**Risks:** non_dying_boss floors HP only when CustomBattleFlagsMeaning=1, and the live ini has 0. Otherwise the floor comes from a hardcoded scene-id set (btl_para.cs:373-413), so a minted boss can be overkilled before its scripted end and the kit's flag doc overstates. Code 33 needs PHASE_EVENT. The co-op diorama skips code 37.

**Why it ranks here:** High narrative value with fully cited engine codes. Discounted by the CustomBattleFlagsMeaning trap, which is user-global or needs engine work for minted bosses, and by M effort.

*Merged from:* Battle: Scripted story battles

> **Verifier: Partly there already.** Raw path exists: eb/cmdasm.py assembles any opcode by name for [[scene.ai_insert]]/ai_function (BATTLE_DESIGN.md:150-154), so RunBattleCode(33,N) is emittable today; no declarative 'end with result' block. Field-side outcome branching is partly shipped via the fight ledger: BATTLE_DESIGN.md:182-220 and studies/fight-ledger/PLAN.md:108-110 (the field narrates 'THEY FELL' / 'YOU RAN' from a persistent table the AI wrote, in-game proven). No kit code reads B_SYSVAR[27] (grep SYSVAR in package: only 0/2/6/17/28/29/31/191). [deathrules] covers only wipes (FORMAT.md:3026-3046). battle/battleai.py:146-168 only detects the clock-coupled end. scene_data.py:53-59 documents non_dying_boss as 'SURVIVES HP=0'. Engine: btl_scrp.cs:768-865 SetBattleData (32 disable ATB, 33 end battle requires PHASE_EVENT, 34 game over, 35 enable ATB, 36 camera, 37 next field -- skipped under NetSyncDiorama, 38 gil, 44 AP); GetSysvar.cs:86-87 case 27 = btl_result; stock fields branch on it (test2 census: 'GetBattleResult == 3' x26, '== 1' x8, '!= 3' x3). btl_para.cs:14-27 GetLogicalHP / :30-52 SetLogicalHP: FLG_NON_DYING_BOSS honored only when CustomBattleFlagsMeaning == 1; otherwise only the hardcoded NonDyingBossBattles set (btl_para.cs:373-413) gets the HP>=1 floor. Memoria.ini:189 CustomBattleFlagsMeaning = 0.
>
> **Engine check:** All cited codes exist and behave as described; the 'kit flag doc overstates' claim is correct -- under the live ini the kit's non_dying_boss bit is inert. Mitigation the candidate omits: the vanilla +10000-HP buffer pattern (AI ends the fight at HP<10000) still works for minted bosses because a single hit is capped at 9999 by default, so only multi-hit/same-tick overkill or a raised max_damage_limit breaks it.
>
> **Correction:** eb-stock confirmed for the declarative layer (it would wrap ai_insert + a Main_Reinit branch on B_SYSVAR[27]). A true HP floor for minted bosses is either the ini flip (user-global) or an engine-patch; the 10000-HP-buffer idiom is the stock-carry alternative and should be the default.
>
> **Notes:** Coverage claim (partial) is accurate, but the pitch's 'adds the missing how-did-it-end branch' is overstated: the fight ledger already lets a field branch on engaged/fell outcomes. The real gap is a declarative scripted END (interrupt/flee/no-pose victory) plus reading btl_result directly. Fix the scene_data.py non_dying_boss docstring regardless.

### 15. Field ambience bed: resident looping sounds and streams

*Narrative presentation & AV -- size M, built on stock `.eb`, coverage untapped.*

**In FF9:** The environmental loop under a location, separate from music: the Dali windmill creak, the Ice Cavern wind, the Burmecia rain hiss, crowds, waterfalls. Fields start these in Main_Init as resident sounds; some cutscenes use stream tracks.

**Why build it:** Between music cues a novel field is silent today. An ambience bed is the cheapest immersion win, and it is carry-first: pick any stock loop by name from the Sounds tab, or import a custom loop via audio-import --kind sfx.

**Kit today:** content/ambient.py only restores the Main_Init ambient report/clear tail (Int16[9]/Byte[13], '65535 = none'). content/music.py emits only SONG_PLAY 0 / SONG_LOAD 1792 / STOPCURRENT 265. sound.py: 'Only music + sfx are importable' (stream is read-only). The new Sounds tab (master 2c845c38) already knows which field plays which sound.

**Engine surface:** RunSoundCode3(53376 Play Sound Res, id, 0, -128, vol) + 54145 Sound Res Volume Intpl (1,072 / 2,882 stock sites): test2_100.txt:218-219 (357 Dali Windmill, id 1490), test2_80.txt:183-184 (300, id 3106). 20864 Stop Sound Res; 40960/25089/8448 stream play/volume/stop. Ambient prologue Int16[9] := K (test2_193.txt:20). Two resident slots (HonoluluFieldMain.cs ~355).

**First rung:** Add [ambience] sound = 1490, emitting the exact Dali pair in Main_Init and 20864 in the exit idiom. Bench one field, listen, then walk into a stock field to confirm no leak and no developer-report window.

**Risks:** The Byte[13]/[14] arrival protocol: get it wrong and the next stock field opens the developer report window. A resident sound survives Field() unless stopped. The battle-return reinit must restart it. Minting a new SFX id is unproven.

**Why it ranks here:** Pure stock carry with byte-level goldens, high immersion per byte, and it leverages the just-shipped Sounds tab. The arrival-protocol hazard and M effort place it mid-top.

*Merged from:* Narrative: Field ambience bed

> **Verifier: Untapped (confirmed).** Kit: content/ambient.py restores only the report/clear tail and ships exit_stop(k) (RunSoundCode1(20864,k,0) + Byte[13]:=3) and ambient_id(); exit_stop's only consumer is newgame.py:93-96 (the New-Game override). No emitter of 53376/54145 Play/Volume Sound Res anywhere (grep 53376|54145|RunSoundCode3 -> only one-shot SFX in chest/jump/savepoint/behavior with bank 53248). sound.py:27-32 treats 'stream' as read-only. soundcat.py:105,113-120,1131 already classifies resident 'sustain' sounds and an 'Ambience loop' category. Prior brainstorm overlap only partial: studies/eb-uses-board/BOARD.md:82,146 (positional 0x89/0x8A sound on a moving actor, unbuilt). All ambient-* branches fully merged into master. Stock: test2_100.txt (= 357 Dali/Windmill 2F) 214-218 'if Byte13<9 set 2; RunSoundCode3(53376,1490,0,-128,87); RunSoundCode3(54145,1490,...)'; test2_80.txt (= 300) 180-184 same with 3106; 1,072 '53376' sites across 523 exports. Engine: HonoluluFieldMain.cs:330-335 suspends resident sounds on the battle swirl, :352-364 two resident slots (GetResidentSndEffectSlot [0]/[1]).
>
> **Engine check:** Verified: Play Sound Res + Volume Intpl is the stock resident-loop idiom, two resident slots exist, resident sounds survive Field() unless the exit idiom stops them, and the battle transition suspends (not stops) them.
>
> **Correction:** eb-stock confirmed; effort may be closer to S than M because half the protocol (exit_stop, ambient_id, the clear TAIL) is already in content/ambient.py. The lane must also set Main_Init's Int16[9] := K (the blank ships 65535) so the arrival protocol knows the field owns slot 0, and every kit gateway must emit exit_stop(K), or the next STOCK field opens the developer report window.
>
> **Notes:** Strong carry lane; pair with the Sounds tab picker. Minting a NEW resident SFX id remains unproven; v1 should restrict to stock ambience ids (the catalog's 'Ambience loop' set) plus audio-import overrides of an existing id.

### 16. Field weather: rain, carried into the following battle

*Narrative presentation & AV -- size S, built on stock `.eb`, coverage untapped.*

**In FF9:** Burmecia's perpetual rain (fields 750-769), Iifa Tree/Bottom and Memoria/Recollection. A battle that starts in a raining field rains too.

**Why build it:** One opcode gives a novel field a storm, and the next battle matches. Paired with the ambience bed and a held grade it gives a full 'Burmecia mood' from three keys.

**Kit today:** Consolidator grep: SetWeather appears in the package only in eb/_optables.py and pressclosure.py tables. 'weather|rain' hits only the overworld Environment.txt lane. No field TOML key exists.

**Engine surface:** 0xD8 RAIN SetWeather(strength, speed), EventEngine.DoEventCode.cs:3377 (verified: 'works on the world maps, fields and in battles'), which calls fieldmap.rainRenderer.SetRainParam and sets _ff9.btl_rain. FieldMap.cs:86 FieldRainRenderer; BattleRainRenderer.cs:13 reads btl_rain. Stock census: 12 exports (test2_192-229 Burmecia, test2_473 Iifa, test2_767 Memoria), e.g. SetWeather(24,56), (0,255) to stop.

**First rung:** Add [weather] rain = [24, 56], emitting one SetWeather in Main_Init on a scratch novel field. Capture with game_snap, then trigger a random battle and confirm it rains.

**Risks:** btl_rain persists, so the exit must clear it or the next field or battle rains. Strength/speed semantics are known only from census values. Rain depth against foreground occluders is untested. Verbatim forks already carry it.

**Why it ranks here:** One stock opcode, S, verified engine handler, high mood payoff. Lower than ambience only because rain suits fewer fields.

*Merged from:* Narrative: Field weather: rain

> **Verifier: Untapped (confirmed).** Kit: SetWeather appears only as a name in eb/_optables.py:506 (0xD8) and the pressclosure.py:118 opcode list; no field TOML key. Weather authoring exists only for the overworld (cli.py:6782, 11502-11503: Environment.txt rain/mist/light zones). git log --all --grep 'weather|rain|SetWeather' -> only overworld/workspace fog commits. Engine: EventEngine.DoEventCode.cs:3377-3389 RAIN 0xD8 (field/world: fieldmap.rainRenderer.SetRainParam + _ff9.btl_rain; battle: btl_rain); FieldMap.cs:86 adds FieldRainRenderer to the FieldMap camera for every field (novel included); FieldRainRenderer.cs:114-126 caps strength at 130 and ignores strength/speed 0; BattleRainRenderer.cs:13,27 reads btl_rain; EventEngine.cs:680 resets btl_rain = 0 on every non-battle script start; ff9.cs:9151-9157 world rain sets btl_rain. Stock census: 12 exports (test2_192-195, 201, 205, 208-210, 229 = Burmecia 750-769; 473 = 1755 Iifa Tree/Bottom; 767 = 2907 Memoria/Recollection); most common SetWeather(24,56) x12; test2_193.txt (751) issues SetWeather(12,38) in BOTH Main_Init (:58) and Main_Reinit (:175).
>
> **Engine check:** Verified. Correction to the risk list: btl_rain does NOT leak to the next field -- EventEngine.cs:680 zeroes it on every field/world script start, and the FieldMap (and its rain renderer) is rebuilt per field. The real requirement is the opposite: re-issue SetWeather in Main_Reinit (tag 10) after a battle, exactly as Burmecia's 751 does, or the rain is gone on battle return.
>
> **Correction:** eb-stock, S -- confirmed. Emit SetWeather in Main_Init AND in the kit's after-battle reinit handler (content/reinit.py add_reinit takes a prologue). No exit clear needed.
>
> **Notes:** Verbatim forks already carry it. Pairs naturally with the ambience bed (Burmecia also runs a resident rain-hiss loop). Strength semantics beyond the census values are unmeasured; renderer clamps to 130.

### 17. Standalone party-formation screen (party_select at dungeon gates and act starts)

*Menus, UI & meta -- size S, built on stock `.eb`, coverage partial.*

**In FF9:** The 'choose who comes with you' screen outside save moogles: forming the team at Esto Gaza before Mount Gulug, at the Blue Narciss, at the Chocobo's Air Garden, and the late-game team picks with locked members (Zidane always in).

**Why build it:** A one-key lane for FF9's own team-pick beat, reusing savepoint's already-proven, softlock-safe emitter. Combined with [party] and --swap-player it covers FF9's split-team storytelling without new UI.

**Kit today:** content/savepoint.py:127/257 emits 0xB2 only as the [[savepoint]] 'Switch party members' row (party_min clamp, party_locked mask). content/party.py handles add/remove at field entry. storyseed.py:619 recognizes 0xB2. There is no standalone trigger (zone, NPC, cutscene step).

**Engine surface:** EventEngine.DoEventCode.cs:2390-2425 PARTYMENU 0xB2 (min size, locked-slot bitmask -> EventService.OpenPartyMenu); PartySettingUI.cs:434 confirm gate. Census: Party(4,1) x274, Party(0,1) x160, Party(VAR,1) x4 (test2_628 Esto Gaza 2301, test2_735 Blue Narciss 2855, test2_738 Air Garden 2952).

**First rung:** Expose the savepoint row's emitter as an [[event]]/cutscene step party_select = {locked=[...], min=...} on a scratch field. Pick a different team and confirm the battle roster changes.

**Risks:** A fixed min above the available roster traps the player (keep the clamp as default). Locked bits are character slots. A donor's SetPartyReserve in Main_Init can overwrite the pick. The netsync SpectatorField gate declines it for a co-op guest.

**Why it ranks here:** Nearly free: an in-game-proven emitter re-exposed, grounded by a 450-site census. Value is solid for campaigns but narrower than the lanes above.

*Merged from:* UI: Standalone party-formation screen

> **Verifier: Partly there already.** Kit: content/savepoint.py:249-259 party_dispatch() emits 0xB2 + UpdatePartyUID (0xE9) only as the [[savepoint]] 'Switch party members' row; build.py:2063-2068/8262-8265 wire party_min/party_locked; _fieldschema.py shows 0xB2 is not reachable from any other block (party=('add','remove'); choice.options has party_add/party_remove only; cutscene.steps has no menu/party step; logic_add kinds are set_flag/give_item/give_gil/show_line only, logic_add.py:52). forkreport.py:142/183/846 and storyseed.py:619 only READ it. git log --all found only d740b6de8 (the savepoint row). Engine: Memoria Global/Event/Engine/EventEngine.DoEventCode.cs:2390-2425 PARTYMENU confirmed (party_ct=getv1, fixedMembers=getv2 bitmask, EventService.OpenPartyMenu). Census over C:\gd\FFIX\reference\test2: Party(4,1) x274, Party(0,1) x160 confirmed; story picks confirmed at test2_628.txt:1762 (2301 Esto Gaza Party(4,3)), test2_735.txt:475-943 (2855 Blue Narciss Party(4,1)/(0,1)/(4,3)/(0,3)), test2_738.txt:4061-4161 (2952 Air Garden Party(4,1)/Party(VAR_LocInt8_33,1)).
>
> **Engine check:** Exists and does what is claimed: 0xB2 with min-size + locked-slot bitmask opens PartySettingUI. The netsync SpectatorField decline is in the custom-engine patch (not stock), harmless on stock. The kit's softlock-safe runtime clamp (savepoint.py:127-140, current_party_size_expr) is reusable as-is.
>
> **Correction:** eb-stock / S is correct. Minor census correction: the Party(VAR,1) form appears only in test2_738 (Air Garden, x4); Esto Gaza uses the literal Party(4,3) (slots 0+1 locked) and Blue Narciss alternates (4,x)/(0,x) pairs.
>
> **Notes:** Worth building: a re-exposure of an in-game-proven emitter. Note the stock story picks use mask 3 (two locked slots) and an explicit Party(0,...) fallback arm, so the lane should accept a locked list and keep the clamp default. Verbatim forks of 2301/2855/2952 already carry their picks.

### 18. Inns: pay, sleep, wake restored

*Field gameplay & puzzles -- size S, built on stock `.eb`, coverage untapped.*

**In FF9:** Every town's inn (Lindblum 553, Dali 351, Alexandria 111...): 'Our rate is N Gil per night', the fade and inn jingle, full HP/MP and status cure, and the morning room on waking.

**Why build it:** A staple town service missing from authored towns; trivial to use and grounded byte for byte.

**Kit today:** Only the save-moogle Tent half-heal exists (content/savepoint.py:152-179). 'innkeeper' is only an NPC archetype (docs/ARCHETYPES.md:22-23). No inn block in FORMAT.md, FEATURES.md or the CHANGELOG (consolidator grep of FEATURES.md: no hit).

**Engine surface:** test2_131.txt:593-650 (Lindblum Inn): GetGil gate, RemoveGil, SFX 1045, music duck, FadeFilter, jingle SFX 1230, then SetHP 0xF1(slot,9999), SetMP 0xF2(slot,999) and CureStatus 0xD9(slot,123) for slots 0-8, then Field(554) at entrance 55. Handlers DoEventCode.cs:2847/2886/2941.

**First rung:** Add [[inn]] npc = '...', price = 100, wake = {field, entrance}, desugared into a [[choice]] arm carrying the 553 rest sequence. Bench the HP/MP restore and gil deduction.

**Risks:** Bench whether SetHP 9999 revives KO. CureStatus mask 123 must not clear the wrong statuses. The morning re-entry must not double-fire [[on_entry]] beats.

**Why it ranks here:** S, eb-stock, a desugar over shipped [[choice]] with a byte-exact golden. Everyday value but not signature.

*Merged from:* Field: Inns

> **Verifier: Partly there already.** No inn lane: rg over package/docs/CHANGELOG for inn/innkeeper/full heal finds only the archetype (archetypes.py:111, docs/ARCHETYPES.md:22-23) and no heal primitive except the tent (content/savepoint.py:152-200 tent_rest_body: HALF heal, KO-guarded). Pieces exist: [[event]]/[[choice]] gil negative = unconditional RemoveGil (content/event.py:284-286, FORMAT.md:1497) with no GetGil>=price gate; the gil gate idiom exists only inside [behavior] pool price (CHANGELOG.md:6505-6508, 'the inn-553 idiom'). Partial by the task's definition because a verbatim fork of an inn carries the real rest (CHANGELOG.md:449, Dali 351 inn rest to 352 under co-op). Engine/stock: test2_131.txt:593-650 (553 Lindblum/Inn) confirmed verbatim: GetGil gate, RemoveGil, SFX 1045, music duck, FadeFilter, SFX 1230, SetHP(slot,9999) x9, SetMP(slot,999) x9, CureStatus(slot,123) x9, Wait(136), General_FieldEntrance=55, Field(554). 96 test2 exports contain SetHP(0,9999).
>
> **Engine check:** Verified: DoEventCode.cs:2847 SETHP (9999 -> Int32.MaxValue clamped to max.hp, so a 0-HP KO is restored), :2886 SETMP, :2941 CLEARSTATUS. Mask 123 = 0x7B, which deliberately omits bit 4 (Virus) - stock inns do not cure Virus; only 0x7F is widened to AllStatuses by Memoria. The slot-8 (Beatrix) SetHP call is load-bearing: Memoria heals every character index > Amarant (except Beatrix) through it, so a minted 13th [[playable]] is healed only if the recipe keeps slot 8.
>
> **Correction:** eb-stock / S correct. Risk 'bench whether SetHP 9999 revives KO' is answered by source: it sets cur.hp=max.hp unconditionally. Keep mask 123 verbatim (not 127) to match stock Virus behaviour.
>
> **Notes:** Coverage is untapped for NOVEL/authored fields; only verbatim forks carry inns. Strong, cheap lane: desugar over [[choice]] plus a lifted copy of the 553 body (include slot 8). Morning-room wake = Field(self or other) at an entrance, which re-runs Main_Init - check [[on_entry]] once-gates.

### 19. Stock battle command definitions (Commands.csv): Skill, Dyne, Dragon, Flair, Throw, Blu Mag, Summon

*Battle mechanics -- size S, built on data files, coverage partial.*

**In FF9:** What each battle command contains: Zidane's Skill and Dyne lists, Freya's Dragon, Amarant's Flair/Elan and what Throw can throw, Steiner's Sword Art, Quina's Blu Mag list, Garnet's Summon/Eidolon lists, Vivi's Black/Double Black.

**Why build it:** Re-kit the stock heroes without minting a 13th character: different Dyne finishers, a custom throwable, extended Blue Magic, a minted eidolon in Garnet's list. The emitter already exists.

**Kit today:** Explicitly deferred: BATTLE_DESIGN.md 2(e) and memory project-ff9-battle-tuning. battle/characterdelta.py:954-1031 build_commands_delta already emits partial Commands.csv rows, but only for minted custom-band commands. [[command_set]] only re-points menu slots.

**Engine surface:** StreamingAssets/Data/Characters/Commands.csv (Id;Type;Ability;Abilities; ids 0-46; type 0 single, 1 list, 2 item, 3 throw list; row 15 = throwables 190+, 24 Blu Mag, 25 Skill, 26 Dyne, 27 Dragon, 28 Flair, 30 Swd Art, 16/18 Summon/Eidolon). Parsed by CharacterCommands.cs / BattleCommandHelper.cs.

**First rung:** Write a partial Commands.csv delta replacing one entry of row 25 (Skill), with a matching [[learn]] entry. Relaunch and see Zidane's Skill submenu change.

**Risks:** Submenus show the pool intersected with the learned list, so a new ability also needs [[learn]]. Rows are shared by guests (Seiken 32/33, Magic 35-40). Merges are whole-row. Throw lists take item ids.

**Why it ranks here:** Data-only, S, with the emitter already written; the deferral is a policy choice, not a technical gap. Moderate value for character mods.

*Merged from:* Battle: Stock battle command definitions (Commands.csv)

> **Verifier: Partly there already.** docs/BATTLE_DESIGN.md:323 marks Commands definitions 'deferred (cross-ref into Actions/abilities)' and :720 'Still deferred: ... Commands/CommandSets'; memory project-ff9-battle-tuning.md:215/506 agrees. battle/characterdelta.py:1000-1033 build_commands_delta emits partial Commands.csv rows but refuses any id outside _CMD_CUSTOM_BAND=(46,35..40) (characterdelta.py:965, :1014-1016), so stock rows 15-34 cannot be edited. [[command_set]] (characterdelta.py:829-834) only re-points CommandSets slots. No hits on other branches. Install file StreamingAssets/Data/Characters/Commands.csv read: '#! IncludeId', 'Id;Type;Ability;Abilities', rows 0-46; 15 type 3 (throw list 190+), 16/18 Summon/Eidolon, 24 Blu Mag, 25 Skill, 26 Dyne, 27 Dragon, 28 Flair, 29 Elan, 30 Swd Art all as described.
>
> **Engine check:** Verified: Memoria/Database/CharacterCommands.cs and Memoria/Data/Battle/BattleCommandHelper.cs exist; BattleCommandId.cs:53/71 bound definable ids (<48; 48-99 reserved). Memory battle-tuning:56-58 records Commands as an EnumerateCsvFromLowToHigh per-id partial delta (AssetManager.cs:849), so a partial row override is data-only.
>
> **Correction:** data-only / S correct; the emitter needs only a stock-row path (lifting the custom-band refusal behind an explicit key) plus the per-file '#! IncludeId' legend it already copies.
>
> **Notes:** Worth building for character re-kits. Value pitch 'a minted eidolon in Garnet's list' is right: docs/SUMMONS.md:85-89 says [[summon]] never edits Actions.csv and the cast trigger is repointing an existing ability, so appending to row 16/18 is genuinely missing. Remember the menu shows pool INTERSECT learn list (memory project-ff9-ability-preset-system.md:17/33).

### 20. Trance presentation and pacing for the stock cast

*Battle mechanics -- size S, built on data files, coverage partial.*

**In FF9:** How Trance looks and how fast it comes. Zidane glows pink and Garnet blue. Each character swaps to a trance model with its own animation set. The bar fills from damage taken (scaled by Spirit) and drains with each action.

**Why build it:** A declarative [trance] block per character (glow colour, model and animations, a fill multiplier as a >SA Global TranceIncrease feature). Trance is FF9's signature battle mechanic, and recolouring or retuning it is a staple of character mods.

**Kit today:** Trance command slots are covered (characterdelta.py:833-834). BattleParameters rows are only CLONED for a minted playable (characterdelta.py:564-613). TranceGlowingColor/TranceAnimationId are never written for stock serials (BATTLE_DESIGN.md 2(e) lists BattleParameters as 'absent'). Fill is reachable only through an opaque [[ability_feature]] body.

**Engine surface:** Data/Characters/BattleParameters.csv TranceModelId and TranceGlowingColor (row 0 '255, 96, 96'; row 2 '104, 120, 255'), plus the optional TranceAnimationId block (CharacterBattleParameter.cs:15,55-57; btl_mot.cs:115-122,884-891; btl_stat.cs:431). Fill: [code=TranceIncrease] (AbilityFeatures.txt:336-345; SBattleCalculator.cs:385-393). Drain: global ini TranceDecreaseFormula (btl_cmd.cs:1309-1313).

**First rung:** Write a partial BattleParameters.csv delta setting Zidane's TranceGlowingColor to blue. Force Trance on a bench battle (SettingsState.SetTranceFull booster) and game_snap.

**Risks:** BattleParameters needs ids 0-18 after merge, and the animation block is positional (the kit already handles the first-ANH-run rule, characterdelta.py:671-703). Drain and NoAutoTrance are user-global ini, so never write them. Visibility is still gated by g[16].

**Why it ranks here:** Data-only S on an FF9-signature mechanic, reusing characterdelta's proven BattleParameters handling. Mostly cosmetic and tuning value.

*Merged from:* Battle: Trance presentation and pacing

> **Verifier: Partly there already.** Kit: characterdelta.py:552-623 only CLONES a donor BattleParameters row into a NEW serial (>=19) for a minted [[playable]], swapping ModelId/TranceModelId (:578, :610); no code writes TranceGlowingColor (rg TranceGlowingColor/trance_glow: 0 hits) or edits stock serials 0-18. BATTLE_DESIGN.md:329 lists BattleParameters as 'absent' for stock and :720 'Explicitly NOT BattleParameters.csv'. Trance command slots covered (characterdelta.py:831-832). Fill reachable only via a raw [[ability_feature]] body. git log --all -E --grep='\btrance\b' hits only battle-coop replay timing (s137/s138), not authoring. Install: BattleParameters.csv header 'Id;AvatarSprite;ModelId;TranceModelId;TranceGlowingColor;...' row 0 '255, 96, 96', row 2 '104, 120, 255', 'You must set at least 19 different items'.
>
> **Engine check:** Verified: CharacterBattleParameter.cs:15/55-56 parses TranceGlowingColor; btl_stat.cs:431 reads it for players by SerialNumber; AbilityFeatures.txt:345/753 shows [code=TranceIncrease] usage and CharacterAbilityGems.cs:667 applies it; SBattleCalculator.cs:385-393 applies the gauge change; base fill is BattleCalculator.cs:177 random16 % Will (Spirit); btl_cmd.cs:1309-1313 drain = global ini TranceDecreaseFormula (user-global, correctly excluded).
>
> **Correction:** data-only / S correct. BattleParameters is a per-id partial delta (memory battle-tuning:57), so a stock-serial override row is legal; the positional ANH block handling already exists (characterdelta.py:692-700 _first_anh_run).
>
> **Notes:** Worth building as a [trance] per-character block, mostly cosmetic. TranceModelId swap for stock characters also composes with the existing model-mint lane. Fill tuning via a >SA Global TranceIncrease feature affects everyone the feature binds to - document scoping.

### 21. Act-break chapter cards via ChangeDisc (the disc-seam moment)

*Menus, UI & meta, Narrative presentation & AV -- size S, built on stock `.eb`, coverage untapped.*

**Groundwork shipped** (652b8efa): verbatim forks now remap `ChangeDisc` and refuse a fork id above 16383. The chapter-card verb is still to build.

**In FF9:** The disc boundaries: the end of Disc 1 (field 70 hand-off), Disc 2 (Alexandria Castle Tomb 1800) and Disc 3 (Invincible Bridge 2750), where the PSX 'insert Disc N' card shows before the next disc's first scene. Memoria still shows it by default.

**Why build it:** A multi-campaign journey marks its acts with a full-screen chapter card through FF9's own disc seam: one opcode plus up to three authored PNGs, no DLL. It composes with existing gateways and scenario seeding.

**Kit today:** Consolidator grep: ChangeDisc appears only in eb/_optables.py and eb/pressclosure.py (classified as an exit). No TOML lane, no changetodisc art emitter.

**Engine surface:** EventEngine.DoEventCode.cs:604-631 DISCCHANGE: one u16 = field id (14 bits) | disc<<14 -> SceneDirector.InitDiscChange (SceneDirector.cs:309-335, 629), drawing EmbeddedAsset/UI/Sprites/changetodisc{2,3,4}.png during the fade when [Interface] DisplayPSXDiscChanges (live ini = 1). HonoluluFieldMain.cs:305-310 warps via GetFldMapNoAfterChangeDisc. Stock: test2_21.txt:137, test2_478.txt:1619, test2_724.txt:214.

**First rung:** A gateway variant chapter_card = 2 that emits ChangeDisc((1<<14) | target) instead of Field(target), plus a marked changetodisc2.png in the mod folder. Bench that the card shows and the warp lands.

**Risks:** The destination is masked to 14 bits, so 30000+ scratch ids are unreachable (4000-9899 is fine). Three slots only, stack-global. Hidden when DisplayPSXDiscChanges=0. Only the PNG is authorable. Check side effects of the commented-out disc_id write.

**Why it ranks here:** One stock opcode with three stock call sites and a verified engine path, S effort. Niche (journeys only), so mid-rank.

*Merged from:* UI: Act-break chapter cards (ChangeDisc); Narrative: Chapter card via ChangeDisc

> **Verifier: Untapped (confirmed).** Kit: ChangeDisc/0xAC appears only in eb/_optables.py:465 and eb/pressclosure.py:111/1165 (classified as an exit); no TOML key, no changetodisc art lane; git log --all -E --grep='ChangeDisc|changetodisc|disc change|chapter card' returns nothing. Prior brainstorm: studies/eb-uses-board/BRIEFS.md:139 floated 0xAC as 'a diegetic chapter/act break if it still renders' but BOARD.md never adopted it; studies/field-coop/surface-sweep.md:338 marks it SUPPRESS for a co-op guest. Stock sites confirmed: test2_21.txt:137 ChangeDisc(17184) = disc 1 -> field 800 S. Gate/Bohden Gate; test2_478.txt:1619/3812 ChangeDisc(34580) = disc 2 -> 1812 A. Castle/Courtyard; test2_724.txt:214 ChangeDisc(52204) = disc 3 -> 3052 Mage Village/Cemetery. Live Memoria.ini:335 DisplayPSXDiscChanges = 1.
>
> **Engine check:** Verified: DoEventCode.cs:604-631 DISCCHANGE (0xAC) reads one u16, map_id = &16383, disc_id = >>14 &3, calls SceneDirector.InitDiscChange only when Configuration.Interface.DisplayPSXDiscChanges, sets _ff9fieldDisc.FieldMapNo and attr bits; disc_id write is commented out. SceneDirector.cs:309-315 loads EmbeddedAsset/UI/Sprites/changetodisc{_discChange+1}.png (so disc 1..3 -> cards 2..4, disc 0 -> no card); :629 InitDiscChange. HonoluluFieldMain.cs:306-309 routes nextMapNo via GetFldMapNoAfterChangeDisc. Whether AssetManager.Load picks a mod-folder PNG override over the embedded one was not verified.
>
> **Correction:** eb-stock / S correct for the warp; the custom card art override is unverified (bench it first). Field ids above 16383 are unreachable (30000+ scratch excluded; 4000-9899 fine).
>
> **Notes:** Side finding worth recording: content/verbatim.py remap_fields only rewrites FIELD_OP (0x2B), so a --verbatim fork of 70/1800/2750 carries ChangeDisc with its STOCK destination unremapped - the fork would warp out of the mod into the real game. A chapter-card lane should also add 0xAC to the remap. Niche value (journeys/campaigns).

### 22. Fail states and the Game Over screen ([[fail]] + gameover art)

*Menus, UI & meta -- size S, built on stock `.eb`, coverage partial.*

**In FF9:** Field-scripted Game Overs: Disc 2's Alexandria Castle countdown (time runs out, the Game Over theme, GAME OVER) and other timed or forced losses (29 stock fields), plus the GAME OVER card itself.

**Why build it:** Gives the kit's timer, siege and QTE minigames a real lose condition, exactly the Disc 2 castle escape, carried byte for byte. A campaign-specific GAME OVER card ships DLL-free. It complements [deathrules], which can instead turn a loss into a warp.

**Kit today:** battle/deathrules.py ([deathrules]) owns only the BATTLE wipe. A grep for 0xF5|game_over over content/ and build.py finds no emitter. The [behavior] timer has the COUNTDOWN EXIT LAW disarm, but expiry cannot end the game. No gameover.png lane.

**Engine surface:** EventEngine.DoEventCode.cs:2427 GAMEOVER 0xF5 (returns 8, HonoluluFieldMain mode 8). Stock recipe test2_313.txt:160-172 (1200): ChangeTimerTime(0), stop music/stream, RunSoundCode(0,6), SyncSounds, GameOver(). Global/Game/GameOverUI.cs:13-30 swaps in a loose EmbeddedAsset/UI/Sprites/gameover.png via AssetManager.SearchAssetOnDisc.

**First rung:** A [behavior] timer field whose expiry branch emits test2_313's stop-music + music 6 + GameOver() sequence, plus a marked gameover.png. Let it expire and game_snap the card.

**Risks:** Game Over drops unsaved progress, so author it only where stock would. It must coexist with TIMER_DISARM and save-persisted countdowns. Art must match the stock sprite rect. The art override is stack-global.

**Why it ranks here:** S, verbatim stock carry, closes a real gap in the kit's own minigame family. Modest standalone value.

*Merged from:* UI: Fail states and the Game Over screen

> **Verifier: Partly there already.** Kit: no field-side 0xF5 emitter - rg 0xF5/game_over/gameover over the package hits only lint terminator tables (battle/ailint.py:32-34, eblint.py:28/68/186, battle/aiauthor.py:22). Battle-side loss is covered: [deathrules] OnGameOver hub incl. on_defeat warp (battle/deathrules.py:18-64, CHANGELOG.md:7337-7339) and battle_patch no_game_over (battle/battlepatch.py:105). [behavior] timer only offers stop_timer and time_below gates that can fire a battle (docs/BEHAVIOR.md:606-609, 664-700) - no lose-by-clock end. studies/minigame-ui/SURVEY.md:145 only notes 'GAMEOVER 0xF5 exists'. Stock: 63 GameOver() calls in 29 test2 exports; test2_313.txt:155-172 (1200 A. Castle/Throne) confirmed: ShowTimer(0), ChangeTimerTime(0), stop music/stream, RunSoundCode(0,6) Game Over music, SyncSounds wait, GameOver().
>
> **Engine check:** Verified: DoEventCode.cs:2427-2430 GAMEOVER returns 8. Global/Game/GameOverUI.cs:13-30 searches EmbeddedAsset/UI/Sprites/gameover and gameover.png via AssetManager.SearchAssetOnDisc and rebuilds the sprite with the STOCK sprite.rect/pivot (so replacement art must match the stock texture layout); it also disables TimerUI.
>
> **Correction:** eb-stock / S correct for the opcode; gameover.png override is data-only but rect-constrained and stack-global.
>
> **Notes:** Partial because verbatim forks of the 29 GameOver fields carry it and battle wipes are fully authorable. The field-scripted lose condition for the kit's own timer/siege/QTE family is the genuine gap; low effort, modest value.

### 23. Name-entry screen for recruits

*Menus, UI & meta -- size S, built on stock `.eb`, coverage untapped.*

**In FF9:** The naming screen FF9 opens when a character joins (Zidane in the Prima Vista cargo room, Vivi on the rooftop, Freya in the Doom Pub, Quina at the pond, Eiko on the Mountain Path), plus the Daguerreo name-changer.

**Why build it:** Stages FF9's 'name your new ally' beat for any canon character on stock Memoria. With the documented ~2-line s-patch (<12 to <13), it works for a minted 13th character too, making [[playable]] recruits feel native.

**Kit today:** eb/opcodes.py:178 menu() exists; forkreport.py:238 and logic_map.py:40 only LABEL menu id 1. No TOML key opens it. Memory project-ff9-13th-character caveat #1. Distinct from eb-uses-board's refused 'name lane' (BOARD.md:220: reading the name back, a guestbook).

**Engine surface:** EventEngine.DoEventCode.cs:2364-2388 MENU 0x75 -> Menu(1, slot) -> EventService.OpenNameMenu (EventService.cs:49-55), with a Hacks.DisableNameChoice short-circuit. NameSettingUI.cs:33-35 and :137 hardcode id < 12. SetName 0xDE seeds the widget. 43 stock Menu(1,...) sites (e.g. test2_38 (116), test2_182 (657), test2_726 (2800)).

**First rung:** Add an [[event]] key that emits Menu(1, <canon slot>) after a recruit beat on a scratch field. Check the rename lands in the save with flags-inspect/items-inspect after save and reload.

**Risks:** Custom CharacterIds >= 12 overwrite Zidane without the engine fix. DisableNameChoice players skip it silently. The harness cannot type into UIInput, so verification is owner-only. Window ordering vs dialogue matters. Netsync declines it for a co-op guest.

**Why it ranks here:** S, eb-stock, 43-site census. Value is a polish beat; the 13th-character payoff needs an engine patch.

*Merged from:* UI: Name-entry screen for recruits

> **Verifier: Partly there already.** Kit: eb/opcodes.py:178-184 menu() exists and documents id 1 = name, but no TOML key emits Menu(1,...) (rg name_entry/name_menu/OpenNameMenu/SetName: nothing relevant); forkreport/logic_map only label it. Partial only in the definitional sense that verbatim forks carry the 43 stock Menu(1,..) calls in 9 exports (confirmed e.g. test2_38.txt:507/2271 Menu(1,1) on 116 Alexandria/Rooftop, test2_182.txt:1592 Menu(1,5) on 657 Marsh/Pond, test2_726.txt:1302/1307 Menu(1,12)/Menu(1,14) on 2800 Daguerreo). Prior art: studies/eb-uses-board/BOARD.md:220 REFUSED 'the name lane' (read-back/guestbook), whose cited hazards (custom id corrupter, harness cannot type into UIInput, DisableNameChoice) apply here too; studies/minigame-ui/SURVEY.md:141; memory project-ff9-13th-character.md:108-171 caveat #1 (do not open the rename screen for id 12).
>
> **Engine check:** Verified: DoEventCode.cs:2364-2388 MENU 0x75 (netsync guest decline is custom-engine only; Hacks.DisableNameChoice && menuId==1 sets the default name and returns 0) -> EventService.StartMenu -> FF9Menu_Command case 1 -> OpenNameMenu (EventService.cs:14/49-56). NameSettingUI.cs:33-35 IsDefaultName <12 and :135-140 InitID id<12 else id-12 confirmed - a custom id >=12 maps onto Zidane.
>
> **Correction:** eb-stock / S correct for canon characters 0-11; the 13th-character payoff needs an engine patch (memoria-patches), as the candidate says.
>
> **Notes:** Low value as a standalone lane: canon recruits already have names from New Game and the screen cannot be harness-verified (owner-only). Worth it only bundled as an optional [[event]]/recruit step; do not market it as a 13th-character feature without the s-patch. Distinct from the refused BOARD.md:220 idea, but inherits its verification hazards.

### 24. Voice acting for authored dialogue and battle barks

*Narrative presentation & AV, Memoria data surface -- size M, built on data files, coverage untapped.*

**In FF9:** FF9 shipped unvoiced. This is Memoria's Voice Acting framework (the community VA packs): every dialogue window probes for a clip, and battle units can bark on start, victory, flee, damage, status and casting.

**Why build it:** Fully voiced custom scenes and campaigns with zero DLL. The kit already knows every line's txid and text block, so voice = 'line.wav' is a resolve, an ffmpeg encode and a copy. Battle barks give a custom [[playable]] a voice.

**Kit today:** Consolidator grep: VoiceActing has 0 hits in the package. build.py's _verbatim_voiced_npcs only notes that VA keys off the mesID. studies/messages/SURVEY.md section 11 Tier 2 item 6: 'Nothing in the kit touches this today'. audio-import already ships OGGs (sound.py).

**Engine surface:** Memoria/VoiceActing/VoicePlayer.cs:125-175 PlayFieldZoneDialogAudio (file verified) probes Sounds/Voices/{lang}/{FieldZoneId}/va_{txid}[_ID{uid}|_{speaker}][_P{page}].ogg|.akb. BattleVoice.cs reads BattleVoiceEffects.txt from every mod folder (hot-reloaded), with BattleMoment enum :71. [VoiceActing] Enabled (live ini = 0). CloseWindow blocks until the clip ends (DoEventCode.cs ~527-558).

**First rung:** Add [[npc]] voice = 'hello.wav', encoded to <mod>/StreamingAssets/Sounds/Voices/US/<text_block>/va_<txid>.ogg. With Enabled=1 on a backed-up test ini, hear one line and read the VALog to see which candidate path matched.

**Risks:** Needs the user-global [VoiceActing] Enabled=1, so nothing plays until the player opts in (package it as a ModDescription SubMod). [PAGE]-split lines need _P{n}. Speaker-name lookup is language-shaped. Blocking CloseWindow stretches conductor timing. Fork va_ files collide with community packs on the donor's zone. Battle barks need the Overload hub.

**Why it ranks here:** Data-only and grounded on a verified file, a big pillar for authored campaigns. It is a Memoria extension rather than an FF9 aspect, the live ini disables it, and per-line asset cost is human work.

*Merged from:* Narrative: Voice acting for authored dialogue; Data surface: Voice acting lane

> **Verifier: Untapped (confirmed).** Kit: rg VoiceActing/Sounds/Voices/BattleVoiceEffects/voice= over ff9mapkit/ff9mapkit and tools: 0 hits; FORMAT.md 'voice' hits are only window styles (422/514). git log --all -E --grep='voice acting|VoiceActing|BattleVoice' returns nothing relevant. studies/messages/SURVEY.md:625-630 and :692-693 (Tier 2 item 6) record it as a zero-engine-work opportunity not yet built. Live Memoria.ini:387-398 [VoiceActing] Enabled = 0, AutoDismissDialogAfterCompletion = 1, StopVoiceWhenDialogDismissed = 1.
>
> **Engine check:** Verified: Memoria/VoiceActing/VoicePlayer.cs:125-175 PlayFieldZoneDialogAudio returns unless Configuration.VoiceActing.Enabled, probes Voices/{lang}/{FieldZoneId}/va_{msg}[special][_ID{uid}][_{speaker}][_P{n}] as .akb or .ogg; called from Dialog.cs:627 and ETb.cs:150 with FF9TextTool.FieldZoneId (= the text block, so a custom field's own block). BattleVoice.cs:225-240 LoadEffects parses BattleVoiceEffects.txt from EVERY mod folder low->high (FileSystemWatcher hot reload at :41), BattleMoment enum :71; all paths gated on VoiceActing.Enabled (:38, :333, :390, :470, :528).
>
> **Correction:** data-only correct for both halves. Correction: battle barks do NOT need the Overload hub - BattleVoiceEffects.txt is a data file parsed from mod folders; IOverloadVABattleScript (BattleVoice.cs:18) is an optional scripting hook. Effort M is fair (per-line asset pipeline + _P{n} page splits).
>
> **Notes:** Big pillar but opt-in: nothing plays unless the player sets the user-global [VoiceActing] Enabled=1, and AutoDismissDialogAfterCompletion=1 changes window timing that kit conductors/cutscenes assume. A Memoria extension rather than an FF9 game aspect, as the candidate concedes. A verbatim fork keeps the donor's zone, so it inherits any community VA pack keyed there (collision risk if the kit also ships va_ files on a donor zone).

## Ranks 25-72 (not verified)

### 25. Acoustic environments: per-field and per-battle reverb, EQ and echo presets

*Memoria data surface -- size S, built on data files, coverage untapped.*

**In FF9:** How a place sounds: echo in the Ice Cavern or Gizamaluke's Grotto, cathedral reverb in Alexandria Castle, muffled music in a hut. Stock FF9 has none of this; Memoria's SaXAudio backend adds it.

**Why build it:** A cheap feel lever: an [audio] preset in field.toml, or per battle background, makes caves, halls and dream sequences sound different with zero art. Carry-first: the human tunes a preset live in Memoria's Sound Debug Room and the kit captures the row verbatim.

**Kit today:** Consolidator grep: AudioEffects has 0 hits in the package, and the sweep found none in studies/docs/CHANGELOG. The engine bundle already ships the leak-fixed SaXAudio.dll (memoria.py ENGINE_PLUGINS).

**Engine surface:** Global/Sound/SaXAudio/AudioEffectManager.cs (file verified). AudioEffects.txt at each mod root, walked FolderLowToHigh (:253-257). A row is Name;EffectsMask;Reverb;Eq;Echo;Volume;LayerMask;fieldIDs;battleIDs;battleBgIDs;resourceIDs;NCalc Condition (:396-473). Applied at HonoluluFieldMain.cs:186 and battle.cs:79. Tunable live in Memoria's SoundDebugRoom/SoundView.cs.

**First rung:** Hand-write one reverb-only row naming one bench field id, deploy to the mod root, reload, and ask the human whether the echo is audible. Check Memoria.log for '[AudioEffectManager] Applied preset'.

**Risks:** Inert if a player switches [Audio] Backend away from SaXAudio. Keyed by field id, so forks need the CUSTOM id. A higher folder wins. Hot-reload vs relaunch is unverified.

**Why it ranks here:** Data-only S with a verified engine file and a live tuning tool. It is a Memoria addition, not an FF9 aspect, so it ranks just outside the top band.

*Merged from:* Data surface: Acoustic environments (AudioEffects.txt)

### 26. Custom UI sprites via atlas append: item and key-item icons, status icons, card and chocograph art, window skins

*Menus, UI & meta, Memoria data surface -- size S, built on data files, coverage partial.*

**In FF9:** Every menu graphic: item-category icons in the Item/Equip/Shop menus, buff/debuff icons, window frames (Window Color), Tetra Master card faces, chocograph map pictures, tutorial art, movie-gallery thumbnails, ending-text sprites.

**Why build it:** Generalises an already-proven path (portrait.py) to every NGUI atlas. A minted weapon or key item gets its own icon, a minted status its own panel icon, and later lanes (chocograph, tutorial, ending text, cards) get their art channel for free.

**Kit today:** Only Face Atlas is touched, via [[playable]] portrait (content/portrait.py with a loose '<Atlas>.png' + '.tpsheet' and :append=true, in-game proven; config.py:596). grep GraphicsId|ColorId in the package finds 0 hits, so a minted item cannot get its own icon.

**Engine surface:** Global/UI/UIAtlas.cs:31-136 OverrideAtlas / ReadRawSpriteTPSheetFromDisc (FolderLowToHigh, :append). GraphicResources.cs:25-52 lists overridable atlases. Item icon sprite name item{GraphicsId:00}_{ColorId:00} (FF9UIDataTool.cs:24,76; Items.csv columns). DictionaryPatch IconSprite/BuffIcon/DebuffIcon take a sprite name (DataPatchers.cs:268-325).

**First rung:** Append one 'item99_00' sprite to the item icon atlas via the portrait tpsheet writer, point a minted [[item]] at GraphicsId 99, relaunch, and game_snap the Item menu.

**Risks:** Atlases load at launch. Stacked folders appending to one atlas must not collide on sprite names. [Import] Graphics=1 changes the path. Which atlas hosts item icons (Icon vs General) needs a tpsheet check. Ship only authored PNGs.

**Why it ranks here:** Data-only on a proven mechanism and an enabler for several art lanes. Modest standalone value; art is human work.

*Merged from:* UI: UI atlas skins and new sprites; Data surface: Custom UI sprites via atlas append

### 27. Menu, ability and command text: LocalizationPatch + TextPatch >INTERFACE / widened >DATABASE

*Menus, UI & meta, Memoria data surface -- size S, built on data files, coverage partial.*

**In FF9:** Any menu label (Item/Ability/Equip/Status/Order/Card/Config, system strings) plus the names and help text of stock abilities, support abilities, battle commands, Tetra Master cards and key items.

**Why build it:** A re-themed campaign renames what the menus say (a renamed command, a reworded Auto-Potion) with no DLL. It reuses itemtext.py's proven encoding, widens the database list from one entry to six, and adds a LocalizationPatch emitter that later lanes (tutorial pages, mod options) need anyway.

**Kit today:** content/itemtext.py emits only '>DATABASE ... Database == RegularItem'. Consolidator grep: LocalizationPatch has 0 hits in the package. Renaming STOCK abilities, commands, support abilities or any UILabel has no lane.

**Engine surface:** Memoria/Configuration/TextPatcher.cs:107-113 scopes; :215 PatchInterfaceString (TextKey, LabelName, CurrentScene); :256 PatchDatabaseString for SupportAbility/BattleCommandId/TetraMasterCardId/KeyItem/BattleAbilityId (FF9TextTool.cs:709-833). LanguageMap.cs:190-202 LoadModText stacks Data/Text/LocalizationPatch.txt (KEY + 7 languages).

**First rung:** Emit one LocalizationPatch row retitling a main-menu label and one >DATABASE row renaming a stock support ability. Relaunch and game_snap both.

**Risks:** Relaunch-only. >DATABASE cannot tell help-desc from battle-desc. Sprite labels (title menu, ending text) are unreachable by text. LocalizationPatch is mod-global. Ship all 7 languages or none (the LoadExternalText return-not-continue bug).

**Why it ranks here:** Data-only S, a widening of a proven emitter. Useful enabler, modest standalone value.

*Merged from:* UI: Menu, ability and command text

### 28. Campaign finale through FF9's real ending sequence (and post-clear unlocks)

*Menus, UI & meta, Narrative presentation & AV -- size M, built on stock `.eb`, coverage untapped.*

**In FF9:** The game's actual ending: Ending/TH (field 3011) calls Field(16000), which plays FMV059, the poem slideshow (ending-text sprites), FMV060 with the staff roll and music 156, then EndGame. Clearing unlocks the title Movie gallery and hidden Blackjack.

**Why build it:** An authored campaign can END. The trigger is a bare Field(16000) on stock Memoria, and paired with the FMV swap lane and the Ending_Text atlas, the campaign gets its own ending movie and closing lines.

**Kit today:** grep 16000|EVTNO_ENDING|credits|EndGame over content/, build.py, storyseed.py and journey modules finds no ending trigger. FORMAT.md has only cutscene stay_locked. A campaign or journey has no way to END like FF9.

**Engine surface:** FF9Define.cs:211 FLDSCRPT_EVTNO_ENDING = 16000. HonoluluFieldMain.cs:257-262 nextMode 4, :343 Replace('Ending'). Global/Ending/EndingMain.cs:16-90 (FMV059 = MBGDiscTable[4][18], SlideshowUI.PlayEndingText, FMV060 = [4][19], ff9endsnd_song_play(156), SetGameFinishFlagWithTrue, CompleteGame). TitleUI.cs:1119-1135 unlocks. Stock call test2_806.txt:443.

**First rung:** On a scratch field, a [[gateway]] targeting Field(16000). Walk through it and confirm EndingMain starts (FMV059 loads) and returns to the title.

**Risks:** It fires the real Steam CompleteGame achievement and the install-global finish flag, an owner decision. Without swaps it plays FF9's own ending out of context. Movie swaps are stack-global. Custom ids miss the 3000-3012 booster clears. Needs a lint so nothing reaches 16000 by mistake. Netsync special-cases the guest.

**Why it ranks here:** Trivial trigger with clear grounding, but its real value depends on the FMV lane, and achievement side effects need an owner decision.

*Merged from:* UI: Campaign ending and credits roll; Narrative: Campaign finale through the real ending sequence

### 29. Overworld music: WorldMusicList slots and per-vehicle music

*World map travel, Memoria data surface -- size S, built on data files, coverage untapped.*

**In FF9:** 'Over the Hill' on foot, 'Ukulele de Chocobo' on Choco, 'Aboard the Hilda Garde' in the air, 'Another Nightmare' on disc 4, plus the world-encounter battle theme.

**Why build it:** A new world (Path D) or a reshaped continent gets its own overworld theme, and a minted vehicle its own riding music, through data the kit already writes (DictionaryPatch + audio-import ids).

**Kit today:** Searched WorldMusicList, w_musicSet and world_music in the package, studies and docs: 0 hits. audio-import can mint songs, and battle_bgm.py covers FIELD battles only (no WldBtlEncountBgmMetaData). The TransportControls music column has no writer outside the study.

**Engine surface:** DictionaryPatch 'WorldMusicList a b c ...' (DataPatchers.cs:434, verified, >= 7 tokens). Default table ff9.cs:410 (69,100,112,45,95,96,61,62). Slot choice ff9.w_musicChoice ff9.cs:6758 (scene-ptr bands 9600-9910, disc 4). TransportControls.csv 'music' picks each vehicle's slot. World battle BGM FF9SndMetaData.BtlBgmMapperForWorldMap, overridable per scene by BattlePatch Music.

**First rung:** Emit 'WorldMusicList <minted song> 100 112 45 95 96 61 62' to the -world folder's DictionaryPatch, relaunch, walk out, and confirm the track.

**Risks:** One GLOBAL table for every world-state, so per-region music needs an engine patch (w_musicChoice is hardcoded). Relaunch. A higher folder's line wins. Indices beyond 7 clamp.

**Why it ranks here:** Data-only S with a verified patch keyword. Moderate value for world mods. Its per-vehicle half rides the transport lane (rank 10).

*Merged from:* World: World-map music per vehicle, region and story band; Data surface: Overworld music authoring (WorldMusicList)

### 30. Frog ponds: Quina's frog catching as an authorable lane

*Minigames & side activities, Field gameplay & puzzles -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Qu's Marsh ponds (656-659): frogs hop and flee, Quina catches them (keep or let go), ponds repopulate when a male and female remain, there is a gold frog, and Quale rewards milestones. The frog count powers Quina's Frog Drop.

**Why build it:** New ponds anywhere feed the game's one engine-backed collectible counter, so a mod's marsh really powers Frog Drop: a side activity with battle stakes. The same catch verb gives a generic collecting loop (fireflies, chickens) on a private counter.

**Kit today:** archetypes.py:70 'frog' = GEO_NPC_F0_FRM. eb/_optables.py:513 names 0xE0 AddFrog. journal.py:811 reads the count. [behavior] has flee/wander/pooled units. grep AddFrog in content/ finds nothing, so nothing emits frogs, catches or the reward ladder.

**Engine surface:** DoEventCode.cs:2449 AddFrog -> FrogHandler.Increment (clamp {2,5,9,15,23,33,45,99}, Hacks.FrogCatchingIncrement). GetSysvar case 16. Frog Drop 0066_FrogDropScript.cs; NCalc FrogCount. Pond model test2_182.txt (657): population :2180-2200/:2570, catch handler :3225-3260, frog actors :2817-3204, Quale ladder :1080. Water-line slice test2_176.txt:1447.

**First rung:** Verbatim-fork pond 657 to a scratch id and confirm a catch increments the count (via the Journal). Then lift one frog actor plus the catch handler into a novel bench.

**Risks:** The counter is global and save-persistent (balance, the Frog99 achievement), so generic critters should use their own GLOB counter. Stock population bits live in shared vars, so new ponds need 8712+ bits. A Quina-in-party requirement is unverified.

**Why it ranks here:** FF9-signature and grounded with full line ranges. Carries the stock handler. M effort and narrower reuse.

*Merged from:* Minigames: Frog ponds; Field: Catchable critters (Quina's frog catching)

### 31. A fourth Chocobo Hot & Cold forest on a custom id

*Minigames & side activities -- size S, built on stock `.eb`, coverage partial.*

**In FF9:** Chocobo's Forest/Lagoon/Air Garden dig game, played at a new location with its own prize pool instead of replacing a real forest.

**Why build it:** New Hot & Cold sites with their own prize pools reachable from a custom overworld entrance. It may already work with no new code; one bench decides.

**Kit today:** The [chocobo] lane is proven only in place on 2950-2952 (memory project-ff9-chocobo-hot-cold). idgated.py:23-25, 72 and 182 say s24 already wraps EventHUD's fldMapNo alias and the popup keys on text zone 945, untested in-game on a custom id.

**Engine surface:** EventHUD.CheckUIMiniGameForMobile (2950-2952, wrapped by s24). On PC FieldHUD.DisplaySpecialHUD returns early (studies/minigame-ui/SURVEY.md:31-36). Entry gate opD4(190) in [1,6] reads the riding byte 190 (EventCollision.cs:329).

**First rung:** Deploy a verbatim 2950 fork at a scratch id with text_block 945, set the ~ byte-190 recipe, warp in, and check the clock, HUD windows, popup and award.

**Risks:** Real play needs the world entrance to set byte 190. Text block 945 is shared. Beak achievement hooks are id-gated (achievement only). Needs the fork-gate engine.

**Why it ranks here:** Possibly zero-code, S. Modest value; a single bench either ships it or names the missing gate.

*Merged from:* Minigames: A fourth Chocobo Hot & Cold forest

### 32. Wading and sinking: the body cut at a water or sand line

*Field gameplay & puzzles -- size S, built on stock `.eb`, coverage untapped.*

**In FF9:** Characters and creatures standing waist-deep: Qu's Marsh frogs and ponds (656-659), the Evil Forest stream (250/259), Chocobo's Lagoon/Air Garden (2951/2952), Daguerreo (2800), Pinnacle Rocks (1252), Fossil Roo (1420), Cleyra's sand (1014).

**Why build it:** Water and marsh rooms that read as water, with no art: the player wades into a river or pond, and NPCs and creatures stand in it. One opcode per actor, and the substrate for the sand trap.

**Kit today:** The kit emits RunModelCode only for carried player animation packs and footstep loads (content/player.py:81-96). grep slice/geoSlice in content/ and build.py finds nothing.

**Engine surface:** RunModelCode 0x88 code 4 (DoEventCode.cs:2037-2056) -> fldchar.FF9FieldCharDispatch case 4 -> fldchar.geoSlice (Global/fldchar.cs:40-50). 227 stock uses across ~40 exports (e.g. test2_176.txt:1447).

**First rung:** Add slice = <height> on [[npc]]/[[prop]] (a static wading creature), plus a wade zone that slices the player on entry and restores on exit (via the shipped floor sensor). game_snap a frog in a pond.

**Risks:** Plain zones have no leave edge, so the player lane needs a floor sensor or ticker. Height is in model space. Shadows must be disabled alongside. Battle return and netsync-dressed bodies must re-apply it.

**Why it ranks here:** One stock opcode, S, 227-site census. A visual polish primitive with narrow but real use.

*Merged from:* Field: Wading and sinking

### 33. Per-field model texture swaps and off-hand weapon models

*Memoria data surface -- size S, built on data files, coverage untapped.*

**In FF9:** The same character or monster in a different livery in one place only (snow-clad guards, ghostly villagers in a dream field), plus the second-weapon display for dual-wielders.

**Why build it:** Per-place variety without minting models or touching the global reskin. The stock mesh and rig stay; only the texture page changes for that field id, which fits the carry-over-synthesis law. A 13th character's dual-wield finally shows in battle.

**Kit today:** Searched SwapFieldModelTexture, CustomModelField and CharacterSecondWeapon in the package and CHANGELOG: 0 hits. model-reskin replaces a model EVERYWHERE; model-mint makes a new id.

**Engine surface:** DictionaryPatch 'SwapFieldModelTexture <fieldId> <GEO_NAME> <png...>' (DataPatchers.cs:674, verified) -> ModelFactory.CustomModelField, applied at ModelFactory.cs:94 keyed on fldMapNo. 'CharacterSecondWeapon <char> <shape> SAME_AS_MAIN|<GEO> [png]|FORMULA' (DataPatchers.cs:605, verified) -> btl_eqp.cs:88.

**First rung:** Recolour one NPC texture page with the existing model tools, emit a SwapFieldModelTexture line for a bench field id, relaunch, and game_snap the NPC there and in a second field.

**Risks:** Keyed on fldMapNo, so forks need the custom id. Texture count and order must match exactly. Relaunch. The harness notes a CustomModelField texture reads back null in probes.

**Why it ranks here:** Data-only S with verified keywords. Modest value.

*Merged from:* Data surface: Per-field model texture swaps + off-hand weapon models

### 34. Mix, double-cast and half-trance battle commands

*Memoria data surface, Battle mechanics -- size M, built on data files, coverage untapped.*

**In FF9:** Trance Vivi's Double Black Magic and Trance Eiko's Double White (two spells per turn, half trance drain), generalised to any command. Also Memoria's two-item Mix command (FF5 Chemist / FFX Rikku style).

**Why build it:** A 13th character gets a class identity (a Chemist who Mixes, a Red Mage who double-casts) on the zero-DLL [[playable]] lane, and mix recipes give a crafting loop next to [[synthesis]].

**Kit today:** Searched MixItems, MixCommand, DoubleCastCommand and HalfTranceCommand in the package and CHANGELOG: 0 authoring hits (CHANGELOG:609 is only co-op refusing Mix). [[playable]] mints commands but cannot flag them.

**Engine surface:** DictionaryPatch MixCommand (DataPatchers.cs:405), DoubleCastCommand (:388) and HalfTranceCommand (:369), all verified; btl_cmd.cs:1321,1681. Recipes Data/Items/MixItems.csv (ff9mixitem.cs:18-24). UI BattleHUD.cs:1772-1836.

**First rung:** On a [[playable]] minted command, emit 'DoubleCastCommand Add <id>' and relaunch; the menu should ask for two picks. Then add one MixItems.csv row plus a MixCommand line and test two Potions.

**Risks:** Co-op refuses Mix/DoubleCast for guests. MixCommand refuses system-protected commands. Minted ids must parse via TryEnumParse. Relaunch.

**Why it ranks here:** Data-only on verified keywords; adds new-pillar depth to custom characters. It is a Memoria addition rather than an FF9 aspect, except double-cast.

*Merged from:* Data surface: Mix / Double-cast / half-trance battle commands

### 35. Living backgrounds: animated, looping and parallax painted layers

*Narrative presentation & AV -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Flickering torches, Dali's windmill sails and gears, waterfalls and rivers, Lindblum's blinking lights, falling snow sheets (Ice Cavern MoveTileLoop), drifting sky parallax. RunTileAnimation appears in 206 exports, SetTileAnimationSpeed in 411, MoveTileLoop in 61.

**Why build it:** Novel fields stop reading as still paintings. The painter supplies frames and the kit wires them, and the flipbook loop needs no script at all (BGX Loop flag only). Looping snow or rain sheets and parallax skies become one key each.

**Kit today:** scene/bgx.py has an ANIMATION block codec (class Animation: overlays, frame_rate, loop, palindrome) whose only caller is content/gauge.py (script-driven single frames). FORMAT.md [[layers]] keys are image/z/position/size/shader only. Native and verbatim forks carry stock animations implicitly.

**Engine surface:** BGX ANIMATION block (Loop/Palindrome/FrameRate, Memoria BGSCENE_DEF.ProcessMemoriaAnimation) is data only. Opcodes 0x5F/0x60/0x61/0xE7 tile animation, 0x5C MoveTileLoop (DoEventCode.cs:1780), 0xE4, 0xC9 SetupTileLoopingWindow, 0xE6, 0xC3, 0x5D MoveTile, 0x5A/0x5E SetTilePosition. Golden test2_80.txt:83 MoveTileLoop(1,1,128,0).

**First rung:** Add [[layers]] frames = ['torch_0.png','torch_1.png','torch_2.png'], fps = 8, compiled to N overlays plus one Loop ANIMATION block with no script. Two game_snap frames prove it cycles.

**Risks:** Frames add overlays with consistent depth. Loop windows need viewport ids and camera links (BGVSET), or tiles tear. Parallax under a scrolling camera interacts with the scale-1 canvas math. Frame painting is human work.

**Why it ranks here:** The first rung is data-only on an existing codec. High feel value, but it depends on human art and M effort.

*Merged from:* Narrative: Living backgrounds

### 36. Mid-battle reinforcements and departures

*Battle mechanics -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Enemies that join or leave mid-fight: Vice and Magic Vice steal and run, Alexandrian soldiers retreat, the Tonberry creeps in, monsters submerge and resurface, bosses call for help.

**Why build it:** Wave fights, ambush reinforcements and 'it got away with your item' from one stock idiom, with verbatim donors already named by the census (carry-first).

**Kit today:** studies/battle-coop/hidden-enemy-census.md censused all 562 stock battle AIs for codes 32/33 with verified idioms (e.g. Tonberry IP_R000-2, lines 96-98), but only for co-op mirroring. [[scene.ai_insert]] can hand-write the assignment; there is no declarative appear/leave block.

**Engine surface:** B_MEMBER(32) APPEAR -> btl_sys.AddCharacter and B_MEMBER(33) LEAVE -> btl_sys.DelCharacter (btl_scrp.cs:421-437; EventEngine.cs:1045-1058; EBin.cs:1980-1981). These relink units PRE-SPAWNED in the pattern. Enemy flee is SetBattleData(33,7) (btl_scrp.cs:803).

**First rung:** On bt_goblin with monster_count=2: slot 1 LEAVEs in init, and an HP<50% ai_insert APPEARs it. A second Goblin should pop in mid-fight.

**Risks:** No true spawn: units must be in the pattern. Check the victory check with hidden units (btl_sys.CheckBattlePhase). The co-op diorama mirrors the HIDDEN bit, so stay inside the idiom.

**Why it ranks here:** Census-backed carry at M effort. Good encounter-design value but less signature than story battles.

*Merged from:* Battle: Mid-battle reinforcements and departures

### 37. Mood and time-of-day lighting: held grade plus per-floor actor light (minted MapConfigData)

*Narrative presentation & AV -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Evil Forest's standing murk filter, Dr. Tot's sepia flashback (FadeFilter 130,160,170, which Memoria even hard-patches for field 1819), dusk and night visits. Characters darken under shade and warm by a fire through per-floor MapConfigData lights.

**Why build it:** One painted room serves dawn, day, dusk and night beats, and actors sit inside the painting's light instead of at full brightness. The kit mints the MCF bytes, so no SE bytes ship.

**Kit today:** photo.py GRADE is a held FadeFilter SUB, in-game proven but only while photo mode is open. mapconfig.py only decodes and remaps floors (no encoder). [field] mapconfig ships a DONOR MCF verbatim, so a novel field has no actor tint. Overlaps eb-uses-board's unbuilt 'held two-channel grade' and 'overlay lights'.

**Engine surface:** 0xEC FadeFilter held (SceneDirector.InitFade, _FadeColor_ABR1/2; mode bit 1 = ADD/SUB). MCF DMSMapLight.clr per floor, applied every frame by fldmcf.ff9fieldMCFService (fldmcf.cs ~110-120), loaded from MapConfigData/EVT_<name>.bytes. 0x59 SetTileColor (9,774 stock uses). 0x6B SetBackgroundColor.

**First rung:** Add [grade] tint = [40,40,32] emitted once in Main_Init on the channel the dim brackets don't wipe. Second rung: mint an MCF with one light colour and compare an NPC under it.

**Risks:** FadeFilter has only two channels shared with dims and fades (on verbatim forks the donor owns SUB). A minted MCF also takes over shadows. Light floor indices must match the .bgi floors.

**Why it ranks here:** Grounded and eb-stock for the grade; the MCF encoder is new synthesis. Moderate value.

*Merged from:* Narrative: Mood and time-of-day lighting

### 38. Actor visual FX: water/floor reflections, tint and scale

*Narrative presentation & AV, Field gameplay & puzzles -- size M, built on stock `.eb`, coverage untapped.*

**In FF9:** Characters mirrored in still water at Bran Bal Pond (2653/2654) and Terra's Stepping Stones (2602). Flashback and alarm tints (SetModelColor: 1,501 uses in 102 fields). Giants and tiny creatures via SetObjectSize (4,604 uses). Texture-animated eyes (157 uses).

**Why build it:** A reflective lake or polished hall from one key; per-NPC tint and scale give crowd variety, a giant, or a silhouette without minting a model; as cutscene steps a character can flush red or shrink.

**Kit today:** FORMAT.md has no scale/tint/reflection key on [[npc]]/[[prop]]/[player]. grep mirror|reflection in content/ finds nothing. SetObjectSize appears only in content/savepoint.py (the moogle pop). SetModelColor only in battle/ and summons/.

**Engine surface:** RunModelCode 0x88 codes 8-11 (mirror enable/point/normal/colour) -> Global/fldchar.cs:52-118 + FF9FieldCharMirror.cs. Stock test2_694.txt:1003-1005. fldchar.cs:73 sets renderQueue only when fldMapNo is 2653/2654 (verified). 0x8F SetModelColor (RGB, neutral 128, no alpha). 0x9F SetObjectSize. 0xC0-0xC2 texture animation.

**First rung:** Add [reflection] y = 150, emitting the three Bran Bal RunModelCode ops into the player's Init on a scratch field over a painted water layer. game_snap.

**Risks:** The renderQueue fix is hard-coded to 2653/2654, so a custom id may draw the reflection in the wrong order (likely needs an EffectiveFieldId fork gate). Translucency is impossible. An MCF re-tints actors every frame. Scale changes how big the actor reads against the collision radius.

**Why it ranks here:** Stock opcodes with a big census. The reflection half carries a verified id-hardcode risk, discounting it.

*Merged from:* Narrative: Actor visual FX; Field: Character reflections in still water and mirrors

### 39. Ragtime Mouse quizzes: answer by attacking

*Battle mechanics, Minigames & side activities, World map travel -- size L, built on stock `.eb`, coverage partial.*

**In FF9:** The trivia mouse in the world's forests asks true/false questions, answered by attacking the 'True' or 'False' enemy. Rewards scale with correct answers (16 total). FF9's only in-battle choice interface.

**Why build it:** Turns 'answer by attacking' into a reusable shape: lore trivia for a mod's world, riddles, 'pick a door' fights that pay AP or gil, riding FF9's existing quiz battle instead of new UI.

**Kit today:** world/encounter.py retunes only spawn probability (world-encounter-rate, case 205). journal.py RAGTIME_OFF=198 reads progress. There is no battle-text write lane (studies/eb-uses-board/dossier/gap-1.md); battle/extract.py:286-334 reads only.

**Engine surface:** Battle(0,941/942) = BSC_WM_9900/9901 from the world dispatchers. Scenes 941-944 and quiz results 627/634/753/755 in btl_para.cs:412-413. Progress Global byte 198 bits 3-7 (BattleAchievement.cs:38-46). Questions are battle-text lines via BattleDialog 0xD0. NCalc IsRagtimeBattle (ff9.cs:10515-10520).

**First rung:** Offline: battle-ai disassembly of 941 plus 943/944, mapping question index -> text id -> answer branch -> reward and the byte-198 increment. Write the map before forking anything.

**Risks:** Depends on battle text authoring (rank 4). Minted True/False ids fall outside the NonDyingBossBattles set, so answer enemies can die under the default config. Byte 198 is shared with stock and with the friendly-monster bits. Question order may key off progress.

**Why it ranks here:** Three sweeps converged on it. Signature value, but L effort with a hard dependency and the NonDying trap.

*Merged from:* Battle: Ragtime Mouse quizzes; Minigames: Ragtime Mouse quiz authoring; World: Ragtime Mouse quiz authoring

### 40. Title screen skin, attract and boot identity

*Menus, UI & meta, Narrative presentation & AV -- size M, built on data files, coverage untapped.*

**In FF9:** The front door: title backdrop and logo, the New Game/Continue label sprites, the title theme (music033), the FMV000 attract loop, the title_image slideshow cards, the staff-credits panel, the boot logos.

**Why build it:** A journey or total conversion boots into its own title (logo, background, theme, attract images) DLL-free. Pairs with the New Game field-70 override for a complete front door.

**Kit today:** Recon only: studies/title-screen/RECON-2026-07-20.md + probes and memory project-ff9-title-screen (commit 685578263 docs only). grep title_bg|title_logo in the package: 0 hits. content/portrait.py already writes General Atlas tpsheets (a shared surface).

**Engine surface:** TitleUI.cs:299-314 loose hooks <mod>/FF9_Data/EmbeddedAsset/UI/Sprites/title_bg.png and UI/Materials/title_logo.png. Label sprites title_menu_* in General Atlas. Slideshow title_image_00..07. Music033 via audio-import. FMV000 via ma/FMV000.bytes. Credits TitleUI.cs:1475-1487 CreditsImporter.

**First rung:** A title-skin verb copying authored title_bg.png + title_logo.png into the deploy layout with a revert. The owner looks (with SkipIntros lowered on a backed-up test ini if needed).

**Risks:** Live SkipIntros=3 and muted volumes can hide it. Moguri already overrides title_bg/logo/FMV000, so folder priority decides. Menu structure is DLL-only. Stack-global. Ship all 7 System.strings or none.

**Why it ranks here:** Data-only and fully decoded, but it is identity/branding rather than gameplay, and precedence fights with Moguri.

*Merged from:* UI: Title screen and boot identity; Narrative: Title screen skin, attract and staff credits

### 41. Custom FMV lane: swap, era-crush and a cinematic step

*Narrative presentation & AV -- size L, built on data files, coverage partial.*

**In FF9:** The 60 CG movies (FMV000-060): the opening, Alexandria in flames, the ending. The field opcode Cinematic plays them mid-scene.

**Why build it:** Authored story cinematics, a new opening and a new ending video; the calibrated crush makes a clean render read as 1999 Square CG. It is the content half of the ending and title lanes.

**Kit today:** cli.py has no fmv verb. eb/edit.py has CINEMATIC_OP and nop_cinematics (removal only). sound.py treats movie audio as read-only. Memory project-ff9-fmv-pipeline: swap in-game proven (FMV000 at the title), crush calibrated (320x224, posterize 0, grain 3), 'NOT YET WIRED into kit code'.

**Engine surface:** MovieMaterial.Open -> TryFindAssetInModOnDisc('ma/<name>.bytes'), Ogg Theora video-only 1280x960 at 15 fps. Audio is a separate MovieAudio .akb (MovieAudioMetaData.txt). Field 0x28 Cinematic -> fldfmv.FF9FieldFMVDispatch -> MBG.MBGDiscTable[disc][fmvNo].

**First rung:** fmv-swap in.mp4 --slot FMV000 --deploy MOD with a mandatory decode-validate gate (0 ffmpeg errors) and a revert sidecar. The owner watches the attract with SkipIntros lowered.

**Risks:** The libtheora on PATH silently encodes garbage, so a known-good encoder and decode check are mandatory. Duration changes desync paired audio. Movie-audio replacement is unproven. New FMV ids likely need engine support. Large files.

**Why it ranks here:** Already in-game proven as a recipe, so this is productization, but L effort and the output needs human-made video.

*Merged from:* Narrative: Custom FMV lane

### 42. Ordered-sequence and combination locks

*Field gameplay & puzzles -- size S, built on stock `.eb`, coverage partial.*

**In FF9:** Oeilvert Ship Display (2254): an NPC remarks that the order mattered. The Mt. Gulug well lever (2351: Pull up / Pull down), with the moles' bulletin-board hints (2355/2357). Desert Palace Shadow Chamber (2221).

**Why build it:** The most common adventure-dungeon puzzle shape as a one-block declaration (inputs, solution, reset rule, reward), with lit-panel feedback from the [[mechanism]] lane.

**Kit today:** [[choice]] rows set flags. [behavior] counters/tables with adjust and public_flags can hand-roll an order check (FORMAT.md:3110-3160). There is no declarative ordered-input lane with reset-on-wrong (grep sequence/combination: none).

**Engine surface:** Stock uses plain var counters with ShowTile/SetTileColor feedback (test2_619.txt:117-180, ScenarioCounter 9715-9730). Gulug lever choice in test2_634.txt; hint boards in test2_638/640.

**First rung:** [[sequence_lock]] inputs = [zone choice names], solution = [...], reset = 'on_wrong', on_solve = {set_flag}, desugared onto one kit-band byte. Bench a four-panel order.

**Risks:** Keep it a desugar (like [siege]) rather than new runtime surface. Decide persistence. Without [[mechanism]] the feedback is text-only.

**Why it ranks here:** S and composed from shipped parts. Most of its value arrives only with rank 2.

*Merged from:* Field: Ordered-sequence and combination locks

### 43. Dig sites with hidden prizes (Fossil Roo mining)

*Field gameplay & puzzles -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Fossil Roo Mining Site (1421): the Treasure Hunter lets you dig for a Potion; each glittering spot hides a random prize (Ore, Elixir, a once-only rare) and takes a random number of swings.

**Why build it:** Repeatable treasure spots with weighted loot and effort (mining, digging, fishing-like loops) on any field; with roll streams the build can print exactly what each spot holds.

**Kit today:** [chocobo] re-tables pools only on verbatim H&C forks. [[event]] give_item is fixed. Roll streams give seeded draws only inside [behavior] (content/rollstream.py). There is no loot-table or effort block (grep dig/mining finds only the pickaxe prop archetype).

**Engine surface:** test2_405.txt:165-240: per entry, 8 spots roll a prize tier (GetRandom%8 -> item 254/237/203, once-flag on the rare) and an effort count. Dig clips 10647/10651/10655 (:1340-1358); continue prompt WindowAsyncEx (:557); toll NPC (:1144-1167).

**First rung:** [[dig_spot]] zone, table = [{item, weight}], effort = [lo, hi], once_items, re-seeded per entry. Bench three spots and match dig counts and prizes to the build's prediction.

**Risks:** Dig clips are Zidane's rig (swap-player and custom playables T-pose). Stock spot state is in low GLOB bytes 45-73, so the kit must use 8712+. Item ids >= 612 are no-ops. Handle a full inventory.

**Why it ranks here:** Grounded carry, M. A pleasant loop but not signature.

*Merged from:* Field: Dig sites with hidden prizes

### 44. Sand-trap struggle: mash to escape the pull

*Field gameplay & puzzles -- size M, built on stock `.eb`, coverage untapped.*

**In FF9:** The sand whirlpools in Cleyra's Tree Trunk (1014): Zidane sinks waist-deep and is dragged toward the centre ('Mash the button!'); escape and he leaps out, fail and the Antlion fight starts.

**Why build it:** A ready-made tension beat (quicksand, a whirlpool, a monster's grip) with a real fail state, carried verbatim, whose outcomes reuse the shipped battle and jump lanes.

**Kit today:** [[qte]] is prompt-react/score (content/qte.py:1-25) with no mash meter. grep mash/tug/struggle in qte.py and behavior.py: nothing. Only a verbatim fork of 1014 carries it.

**Engine surface:** test2_282.txt:1270-1357 (Zidane_15): RunModelCode(4,1,50,0) slice, 16-frame MoveInstantXZY lerp, then a per-frame loop: IsButton(131072) behind a 3-frame latch pushes -6, else the pull adds +4, with a TurnInstant wobble. z>=420 -> Battle(0,53); else SetupJump 0xE2 + Jump out and restore the slice with RunModelCode(4,1,500,0).

**First rung:** Emit the 1014 loop verbatim on a novel-field zone with author-set pull/push rates and threshold: lose = battle, win = jump. The harness presses Confirm at two rates to show both outcomes.

**Risks:** Per-frame player moves must run inside the lock bracket. The slice must be restored on every exit, including battle return. IsButton is level-triggered. Turbo or held buttons may trivialise it.

**Why it ranks here:** Byte-exact carry from one golden, M. A memorable but single-site mechanic.

*Merged from:* Field: Sand-trap struggle

### 45. Overworld sky, fog and light palette (WeatherColors.csv)

*World map travel, Memoria data surface -- size S, built on data files, coverage partial.*

**In FF9:** The world map's lighting moods: daylight, Treno's evening and night, the Forgotten Continent dusk, the purple sky near Memoria, plus scripted light changes during world events.

**Why build it:** A custom world gets its own look (a blood-red dusk region, a perpetual night continent) with zero art, previewable offline because the Workspace 3D view already renders fog from this table.

**Kit today:** world/fog.py:37-128 and world/gamecam.py READ the csv (consolidator grep: readers only). world/environment.py authors Light zones that PICK rows, but nothing writes the rows. RunWorldCode(0,mode) is unused.

**Engine surface:** StreamingAssets/Data/World/WeatherColors.csv -> WorldConfiguration.cs:144-160 PatchWorldWeatherColor (highest-priority, exactly 23 rows, re-read each world load). Scripted transitions ff9.w_frameSetParameter case 0 -> w_weatherDest, case 15 auto-change (ff9.cs:3849, 3897).

**First rung:** A world-weather verb copying the 23 rows from the install and changing one Night row's sky/fog colour, plus a Light zone selecting it over a custom island. ~ overworld reload and game_snap.

**Risks:** The highest-priority file wins wholesale. Runtime rows must be carried. Defining any Light zone drops stock Treno/Memoria defaults unless re-added. Co-op fingerprints it (c5). Mist distances are ini-side.

**Why it ranks here:** Data-only S with an offline preview already built. Mood-only value.

*Merged from:* World: World sky palette and scripted time of day; Data surface: Overworld sky / fog / light palette

### 46. Tetra Master data: designed opponent decks, card stats, card art and Triple Triad rules

*Minigames & side activities, Memoria data surface -- size L, built on data files, coverage untapped.*

**In FF9:** How strong each card player's deck is and how cleverly their AI plays, the attack/defense/type of FF9's 100 cards, the card faces, and Memoria's optional FF8-style Triple Triad mode.

**Why build it:** The first designed card opponent anywhere: a boss card player with a curated deck and chosen AI level, a rebalanced or redrawn card on a redundant id, and per-journey rule variants, all as mod-folder overrides.

**Kit today:** grep MINIGAME_STAGE|MINIGAME_CARD|TripleTriad.csv in the package: nothing. Design work only in study PLAN sections 2/4 on claude/feature-research-88c755. journal.py:132-135 reads card types for collector points. The sweep's 0xAE census corrects the study: decks 0..127 are all in use (128 operands; test2_530.txt:1859 'Deck 124').

**Engine surface:** Global/ENEMY/EnemyData.cs:62-64 MINIGAME_CARD_LEVEL_ADDRESS / MINIGAME_STAGE_ADDRESS (stage[arg*2] = level, [arg*2+1] = AI). Global/Card/CardPool.cs:98 MINIGAME_CARD_DATA_ADDRESS (5 B x 100). QuadMist Image atlases 0/1. Data/TetraMaster/TripleTriad.csv (needs all 100 rows). Memoria.ini [TetraMaster] (user-global).

**First rung:** Offline: extract the three MINIGAME_* blobs from the user's install with UnityPy and measure them, to decide whether a new deck index can be minted or an existing one must be repointed.

**Risks:** The blobs are SE bytes, so regenerate from the install and ship deltas only. Overriding a stage changes every NPC using it. A 101st card type is a DLL wall. Rule toggles are user-global ini. Card art is human work.

**Why it ranks here:** Signature system, but L effort, provenance-sensitive blobs, and a global-override blast radius. It follows rank 5.

*Merged from:* Minigames: Designed opponent decks, card stats, card art and Triple Triad rules; Data surface: Card-game data lane: Tetra Master decks, card stats, card art, sounds

### 47. Collection quests with a trophy wall (the Stellazzio / Morrid shape)

*Minigames & side activities -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** The 13 Stellazzio zodiac coins hidden worldwide, taken to Queen Stella in Treno (911) for escalating rewards while her wall lights each coin. Keepsake key items such as King of Jump Rope and Athlete Queen.

**Why build it:** A [[collection]] lane: N minted key items placed across a campaign, a collector NPC with a threshold reward ladder, and a wall lighting one painted tile per piece owned. The backbone of RPG side quests.

**Kit today:** content/folklore.py mints key items. [[choice]] has no item-gated row (choice.py:266-358). [behavior] has have_item. [[gauge]] drives tile frames. journal.py:793 reads Stellazzio byte 355. grep collection|turn_in|trophy in content/: nothing.

**Engine surface:** test2_251.txt (911): :185-262 ShowTile + ActivateTileAnimation/SetTileAnimationSpeed per owned bit of VARL_GenUInt16_355; :160-172 grants coin key items 304-316; Code1_11 :447-520 SPS sparkle loop. EMinigame.cs:174-185 (achievement only).

**First rung:** On a novel field with art, carry 911's per-bit ShowTile/ActivateTileAnimation loop over one 8712+ bitmask and light 3 tiles from 3 minted key items. Use requires_item (rank 8) for the turn-in.

**Risks:** The wall needs authored overlay tiles (OVERLAY-TEXTURE-CACHE law). Never reuse byte 355. The key-item id space caps at 255 and folklore already mints in it.

**Why it ranks here:** Grounded carry, but mostly a composition of ranks 2 and 8 plus art. M effort.

*Merged from:* Minigames: Collection quests with a trophy wall

### 48. Choco's ability ladder: reef/mountain/ocean/sky as authored progression, plus chocobo tracks

*World map travel -- size M, built on data files, coverage partial.*

**In FF9:** Choco's beak and colour upgrades won through Chocographs and the Lagoon/Air Garden: Light Blue walks shallows, Red climbs mountains, Navy crosses ocean, Gold flies. Also where Choco can be called with Gysahl Greens (the chocobo tracks).

**Why build it:** A campaign gives Choco a different growth arc (sky first, or a reef chocobo on a custom archipelago), recolours tiers, and lays chocobo tracks on custom land so Gysahl works there.

**Kit today:** content/chocobo.py edits Hot & Cold prizes/timer only. The ~ Flags preset sets b191=5. Searched gysahl, chocobo_track and 191 authoring: none. world/ has no track verb.

**Engine surface:** Tier byte gEventGlobal[191] (ChocographUI.cs:245; world .eb board switch, studies/custom-vehicle/recon_world03.txt ENTRY 2 tag 1 L158 SWITCH(Global.Byte[191])). Colour textures WMWorld.cs:1895 LoadChocoboTextures. Call sites ff9.cs:4332 w_frameChocoboCheck = topographs 3/18/21/22/28. Gysahl ItemUI.cs:975 -> gEventGlobal[181]=1.

**First rung:** Offline census with eb disasm of every writer of Global.Byte[191] across fields and the 13 dispatchers. Then a custom event grants [191]=2 and a loose recoloured texture shows on Choco.

**Risks:** A 6th tier is engine-patch. Track topographs must be stamped without breaking walk legality. [181] latches on some dispatchers. Chocobo textures are SE art (regenerate only).

**Why it ranks here:** FF9-signature progression with mixed grounding (the tier writers are not yet censused). M effort.

*Merged from:* World: Choco's ability ladder

### 49. Per-language dialogue authoring

*Narrative presentation & AV -- size M, built on data files, coverage partial.*

**In FF9:** FF9 ships 7 text languages (US, UK, JP, DE, FR, IT, ES). Today a custom field shows the same authored line in every language.

**Why build it:** Localized custom campaigns: a translator ships a language pack without touching logic. A prerequisite for per-language voice packs.

**Kit today:** build.py broadcasts one string to all languages at 8 sites (lines 6375-6854). Only [[playable]] names is per-language (FORMAT.md:1690). SURVEY.md section 11 open piece A. Verbatim forks carry donor text per language.

**Engine surface:** Per-language field text blocks (EmbeddedAsset/Text/<LANG>/Field/<block>.mes, FF9TextTool per-txid merge). Per-language speaker shapes in VoicePlayer.cs:147-155.

**First rung:** Accept dialogue = { us = '...', fr = '...' } on [[npc]] only, falling back to us, with a byte-identical gate over every existing single-string project.

**Risks:** Wrap widths differ. Speaker shapes must be per language. UK vs US are separate blocks. Every text-bearing block must follow or a field ends half-localized.

**Why it ranks here:** Data-only plumbing with clear demand for public releases, but not an FF9 game aspect per se. M effort across many emit sites.

*Merged from:* Narrative: Per-language dialogue authoring

### 50. Play-time, step, frog and card-count gates (Excalibur II's rule)

*Minigames & side activities -- size S, built on stock `.eb`, coverage untapped.*

**In FF9:** Excalibur II waits in Memoria only if you arrive in under 12 hours. FF9 also counts steps, frogs and cards, and a few NPCs react to these counts.

**Why build it:** Speedrun-style rewards and 'come back later' gates as declarative conditions: a chest that opens only under N hours, an NPC who reacts at 10,000 steps.

**Kit today:** journal.py:1172-1174 emits B_SYSVAR[20] only to display play time. COND_VERBS (behaviortoml.py:93-103) and the [[choice]] requires_* keys have none of these. content/region.py:250 cond_sysvar_eq supports equality only. The stock Excalibur II site was NOT found in the exports (thin grounding there).

**Engine surface:** EventEngine.GetSysvar.cs:70-73 case 20 = Settings.time in seconds (clamped 8,388,607); case 7 = gStepCount; case 16 = frogs; case 19 = cards.

**First rung:** Add play_time_below = <seconds> (B_SYSVAR[20] < const) as a [[chest]]/[[event]] condition. Bench under and over the threshold, setting play time with save-edit.

**Risks:** Settings.time caps at 2,160,001 s. Needs a < compare helper. Play time runs in menus.

**Why it ranks here:** S and trivially grounded on sysvars, but niche, and the stock reference site is unlocated.

*Merged from:* Minigames: Play-time / step / frog / card-count gates

### 51. Boardable custom vehicle from one TOML block ([[vehicle]])

*World map travel -- size L, built on stock `.eb`, coverage partial.*

**In FF9:** Boarding and dismounting the Blue Narciss (beached nose on sand, nameplate prompt, legal shore check), the parked airships, plus brand-new vehicles on a custom map.

**Why build it:** Turns the hardest-won world research into a modder feature: any ship or mount on any world state, with the stock prompt and shore-legality UX, from one block.

**Kit today:** Proven only as study scripts: studies/custom-vehicle/build_boat_world11.py, mint_boat.py, README (rungs 0-2 plus the R5c stock boarding protocol, in-game). No world-vehicle verb in cli.py. Memory lists '[[vehicle]] productization' as a residual.

**Engine surface:** World dispatcher .eb: vehicle entry Init (AttachObject + DefinePlayerCharacter on [190]), board via nameplate case-machine (Map.Byte[24]==169), dismount RunWorldCode(28,0) -> ff9.w_movementGetGetoff (ff9.cs:5754). Physics row in TransportControls.csv. Minted hull GEO_SUB_W0_*. Engine guards s49/s51.

**First rung:** Fold build_boat_world11.py into a kit verb that must reproduce the deployed bench's WORLD11 entry 15 bytes identically (offline golden), before exposing position/model/mode knobs.

**Risks:** Needs the custom engine (s49/s51). Parked-position persistence is unsolved. THE LOAD LAW for modes >9. The x256 f[] domain law. Per-language dispatcher patching. WORLD11 slot/uid budget.

**Why it ranks here:** Proven research, but L effort, engine-bundle dependent and with unsolved persistence. Productizing pays off after the transport lane.

*Merged from:* World: Boardable custom vehicle from one TOML block

### 52. The party on the field: members step out and act

*Field gameplay & puzzles -- size L, built on stock `.eb`, coverage partial.*

**In FF9:** When Zidane examines a puzzle, the party appears and reacts. In the Ice Cavern, Zidane asks Vivi to use magic on the frozen wall, and Vivi melts it (302-306). In the Oeilvert Planetarium (2253) each present member gets a line. 'Whoever is in slot N' joins scenes.

**Why build it:** Novel fields stop feeling solo: puzzles call on a member's field skill (a mage burns the vines), and lines adapt to who is in the party, exactly as FF9 does.

**Kit today:** Novel fields reserve no character band (content/npc.py:248-253). Conductor cutscenes address named [[npc]]s and the player only (conductor.py:1-15, 460-475). Party-slot uids 251-254 are only preserved when grafting (content/object.py:109, 198). B_PARTYCHK is emitted only for the savepoint clamp (savepoint.py:143-243). Verbatim forks carry the real scenes.

**Engine surface:** Party-slot UIDs 251-254 via SetupPartyUID to the field's last-9 'Team Character' entries (memory project-ff9-pc-party-system). B_PARTYCHK 0x6B (EBin.cs:1202-1208). Goldens: test2_82.txt (302), test2_674.txt:681-710 (Ipsen IsInParty chains), test2_618.txt (Oeilvert).

**First rung:** Seat the 9-entry character band on a novel field with Inits carried from a donor, then one cutscene step actor = 'party:Vivi' guarded by B_PARTYCHK. Vivi appears only when in the party.

**Risks:** The band is engine-positional (mis-seating reads an NPC as a character). Gesture clips are rig-specific. It costs .eb budget. It affects co-op dressed bodies. Absent members need fallbacks.

**Why it ranks here:** High feel value and well-grounded, but L effort on a positional engine contract.

*Merged from:* Field: The party on the field

### 53. World-map set-dressing particles: waterfall spray, smoke, sandstorm, Memoria motes

*World map travel -- size S, built on data files, coverage untapped.*

**In FF9:** Ambient overworld particles: Alexandria's waterfall mist, South Gate and Fire Shrine smoke, the desert sandstorm and sand pit, windmill spray, the purple Memoria particles.

**Why build it:** Custom islands get living set dressing (a spraying waterfall, a smoking volcano) by carrying FF9's own effect records through the discmr codec the kit already ships.

**Kit today:** Only a study decode: studies/overworld-topography/discmr_subtables.py (sub-tables 41-52 = WorldEffect spawn areas, 64-B records). world-environment only toggles stock WorldEffect set pieces. grep w_effectRegist/WorldSPSEffect in the package: none.

**Engine surface:** discmr.img sub-tables 41-52 s_effectDataList consumed by ff9.cs ~3550-3582 via w_effectRegist_FixedPoint (gated by WorldConfiguration.UseWorldEffect). Script path RunWorldCode 6-10 -> ff9.w_effectRegist_Event (ff9.cs:3598) -> WorldSPSSystem.EffectRegist. 40 ids in SPSConst.cs:50.

**First rung:** In-place value edit (no count change) of one AlexandriaWaterfall record's x/y/z to a custom island cliff via the existing Discmr writer. Relaunch and look for spray there and its absence at Alexandria.

**Risks:** Adding records changes sub-table lengths (re-layout unsupported). A moved record follows its parent WorldEffect's condition. Disc 1 and 4 tables are separate. The script path may be one-shot.

**Why it ranks here:** Data-only S via an existing codec. Cosmetic, and records can only be moved, not added.

*Merged from:* World: World-map set-dressing particles

### 54. Swinging-blade gauntlet and track pursuer (knockback hazards)

*Field gameplay & puzzles -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** Fossil Roo's opening (1422-1424): pendulum axes swing across the passage and knock Zidane back, while the Armodullahan slides down the track behind him; touch it and you fight, and its progress carries across screens.

**Why build it:** Timing-based traversal (blades, swinging logs) with a fair, non-lethal penalty, plus a chase that persists across screens, building on the in-game-proven sine kit.

**Kit today:** The sine kit's 'swing' turns FACING only (FORMAT.md:847-898). SetPitchAngle 0x37 appears only in content/ladder.py:460. [behavior] chase+battle covers touch-to-fight. There is no hit-test-then-knockback lane (grep knockback/hazard: none).

**Engine surface:** test2_407.txt:511-560 FossileRoo_Axe_Loop: Sin-driven SetPitchAngle 0x37 plus a +-150/+-480 box test -> RunScript(Zidane_20) knockback (lock bracket + Slide 0xA5 +-200 + hurt clip). Armodullahan_Loop (:397-445) MoveInstantXZY along x, DistanceWithEntry<900 -> Battle(0,84), with progress in GLOB vars across screens.

**First rung:** Add a pitch channel to the sine-kit daemon plus hazard = { box = [150,480], knockback = 200 } on that prop, compiling stock's hit test and Zidane_20. Bench one blade across a corridor.

**Risks:** The sine kit ORDER LAW. Keep hit math in the 26-bit envelope. Vibration ops throw on novel fields (s62). Slide must not push into walls. Never fire while a window holds control.

**Why it ranks here:** Grounded single-site carry on proven substrate. M effort, niche.

*Merged from:* Field: Swinging-blade gauntlet and track pursuer

### 55. Counter-powered moves and kill tallies: an in-game bestiary and bounty quests

*Battle mechanics, Menus, UI & meta -- size M, built on Scripts-DLL, coverage partial.*

**In FF9:** Quina's Frog Drop, Freya's Dragon's Crest, Zidane's Thievery and Tonberry Grudge, and the silent kill tallies behind 'Defeat 10,000 enemies'. FF9 has no bestiary, only Libra and the trophies.

**Why build it:** (a) A 'tally' vocabulary for counter-scaled abilities (kills of a family, steals) on the shipped ability_feature. (b) A Journal 'Monsters defeated' page and bounty quests, filling FF9's missing bestiary from a ledger the engine already saves.

**Kit today:** journal.py:77-80,538-700 reads frog, steal, category and per-model kill counts OFFLINE from the save. The folklore 'bestiary' category (content/folklore.py:105) holds lore cards granted by script, not counts. studies/completion-journal/PLAN.md:121-123 lists Bestiary 'nowhere'. The [[ability_feature]] body is opaque NCalc. No field .eb reads per-model kills.

**Engine surface:** NCalc FrogCount, StealCount, TotalKillCount, TonberryCount, GetCategoryKillCount(i), GetModelKillCount(geo), GetAbilityUsageCount (NCalcUtility.cs:90-125,243-275; BattleCalculator.cs:31-70). Increments btl_mot.cs:338-344 (modelKillCount, saved JsonParser.cs:944-955, read :1349-1354). Field sees only frogs (B_SYSVAR[16]). Overload IOverloadOnBattleScriptEndScript could mirror tallies; the s46 FolkloreUI render rig takes a GEO token.

**First rung:** A custom ability [[ability_feature]] kind=AA with Power + GetCategoryKillCount(3) (the Dragon's Crest shape); confirm in the battle-telemetry JSONL that damage changes after dragon kills. That proves the NCalc path before any mirror or UI.

**Risks:** Per-model counts are empty on migrated saves. The ledger is per MODEL, so palette swaps get their own ids while shared-model enemies collapse. One Overload hub per DLL. The bestiary UI is an engine patch with every NGUI construction law. gScriptVector rides only the extra save.

**Why it ranks here:** Real player-facing value, but the visible half needs scripts-dll or engine work. Two sweeps converged; the first rung is cheap.

*Merged from:* Battle: Counter-powered moves and kill tallies; UI: Auto-filling bestiary from the engine's kill ledger

### 56. Rhythm/cadence minigame (the jump rope as kit vocabulary)

*Minigames & side activities -- size M, built on stock `.eb`, coverage untapped.*

**In FF9:** Alexandria Square's jump rope with the girls (disc 1, and at the Steeple in disc 3): press as the rope comes round, the rope speeds up after 20 and 50, and the count shows on screen.

**Why build it:** A timing lane (jump rope, a smith's hammer beat, rowing, a drum) with an accelerating tempo, a streak counter and threshold prizes, carried from the game's own bytes; complements [[qte]].

**Kit today:** grep rhythm|tempo|cadence in content/: nothing; only a comment (behavior.py:1117) and the rope prop archetype (prop_archetypes.py:85). [[qte]] covers random-prompt reaction, not cadence.

**Engine surface:** test2_25.txt:1205-1240 Jump_Rope_Loop (rope phase VAR_GlobInt16_37 0..160 -> SetAnimationInOut(phase/8); press window phase < 80 with a Bubble(1) cue; tempo VAR_GlobUInt8_46). :2955-2990 jumper (SetupJump/Jump at phase 88; count -> SetTextVariable(2) + WindowAsync). :982-983 speed-ups.

**First rung:** Carry Jump_Rope_Loop and the jumper function verbatim into a novel bench with the rope prop and one counter window. Prove in-window presses count, mistimed ones fail, and the tempo step changes speed.

**Risks:** Tempo is tied to the rope clip via frame scrubbing. Fail clips are model-specific. Turbo F9 injects Confirm. Co-op input filtering applies.

**Why it ranks here:** Grounded carry, M effort. A fun but niche shape.

*Merged from:* Minigames: Rhythm/cadence minigame

### 57. Alternating-button race (Hippaul racing)

*Minigames & side activities -- size M, built on stock `.eb`, coverage untapped.*

**In FF9:** Vivi races Hippaul down Alexandria Main Street (disc 1/3) by alternating two buttons. Hippaul's level rises with each win, with cards as prizes and the Athlete Queen at level 80.

**Why build it:** A footrace, tug-of-war or pump-the-handle lane with an AI rival whose pace scales with a saved level: 'beat the champion, come back for a harder race'.

**Kit today:** grep mash|alternat|race in content/: nothing. numinput.py has only a held-ramp. studies/minigame-ui/SURVEY.md:31 mentions Hippaul only as a mobile HUD prefab.

**Engine surface:** test2_510.txt:2493-2530 Vivi_17 alternation edge-detector (IsButton(65536) vs IsButton(524288), state VAR_GlobUInt8_35, a burst of 30 decaying by 5/frame into MoveInstantXZY, meters capped at 1000, loops until GetEntryPosY(255) >= 5000). :1577 rival pace = 2800 + (level-20)*5. :1594-1602 level step.

**First rung:** Carry Vivi_17 and Hippaul's runner into a novel bench on a straight walkmesh. Alternating (not mashing one key) advances the player, and changing the rival pace literal flips the outcome.

**Risks:** Needs a straight walkmesh and camera. Rival clips are Hippaul-specific. Level must live in 8712+. Turbo and co-op caveats.

**Why it ranks here:** Grounded carry, M. Niche.

*Merged from:* Minigames: Alternating-button race (Hippaul racing)

### 58. Auction house with rival bidders

*Minigames & side activities -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** The Treno Auction Site (disc 2/3): lots rotate (rare key items among them), noble NPCs bid against you, and you raise your bid with the digit stepper.

**Why build it:** An [auction] lane: declare lots (item, base price, odds) and a rival roster, and the kit wraps the proven stepper in the bidding loop. A gil sink with tension for any market town.

**Kit today:** [[numeric_input]] (content/numinput.py) is the auction's own stepper, proven on bench 30417. grep auction in content/ finds only docstrings. Lots and rival AI are untouched.

**Engine surface:** test2_249.txt (909): :1572-1650 Code10_Init lot cascade (items 290/295/296/297, base prices, GetRandom&3); :1739-1760 rival roster; :1937-1983 rival budget = base*(rand&255+128)/256; :1244-1251 settle with AddItem/RemoveGil. EMinigame.cs:288-295 (achievement only).

**First rung:** Disassemble 909's Code10 and one rival entry with the kit, then carry a one-lot, one-rival auction onto a novel bench using [[numeric_input]].

**Risks:** The stepper owns gMesValue slot 0 (SLOT-0 TRANSIENCE LAW) and refuses a coexisting HUD. Rival budgets live in entry locals. Only one stock golden (909/1909).

**Why it ranks here:** Grounded, half-built (stepper proven), M. Moderate value.

*Merged from:* Minigames: Auction house with rival bidders

### 59. Chocograph treasure hunt: dig spots and chest contents

*World map travel, Minigames & side activities -- size L, built on stock `.eb`, coverage partial.*

**In FF9:** The 24 Chocographs found in Hot & Cold: read one in the Chocograph menu, ride Choco to the matching world-map spot and dig up the chest (Chocograph pieces, Stellazzio coins, top-tier gear).

**Why build it:** Restock the side quest's biggest prize table, then re-site digs onto custom continents: FF9's signature exploration reward loop for custom worlds.

**Kit today:** Read-only: journal.py:768-778 (bytes 184-189), flags.py bits 1472-1519, Menu(5) in eb/opcodes.py:178. The [chocobo] scan sees the six chocograph AddItems in H&C. world/encounter.py already rewrites world-.eb immediates per language, but nothing touches chocograph treasure. Memory marks world treasure research/blocked.

**Engine surface:** ChocographUI.cs:425-428 HintMapMax=24, :480 ChocographRequirement[24], :250-251 Int24 masks. ff9.cs:4228 world sysvar 198 = hintmap_id for the world .eb (EventDB 9000-9012). Dig machine studies/custom-vehicle/recon_world11.txt ENTRY 3 tag 1 L121-L204 (Map.Byte[37] = 3/4/5).

**First rung:** Offline: follow Map.Byte[37] case 4 into its handler on one free-roam dispatcher (EVT_WORLD_WORLD00), extract the (chocograph -> x,z,radius,item) table, and report the 24 chests.

**Risks:** 13 dispatchers x every language. The world layer was reset (memory project-ff9-world-reset-2026-11). More than 24 chocographs, or changing requirements, is engine-patch. Hint-map art is SE bytes.

**Why it ranks here:** Signature, but L effort across 13 dispatchers and the dig table is not yet located. The first rung is offline.

*Merged from:* Minigames: Chocograph treasure contents; World: Chocograph treasure hunt

### 60. Status visuals for minted statuses: tint, overhead sprite loop, particle

*Memoria data surface, Battle mechanics -- size M, built on data files, coverage partial.*

**In FF9:** How a status looks on a combatant: Poison's bubbles, Haste/Slow's spinning chevrons, Berserk's red tint, Zombie's palette.

**Why build it:** A custom status gets its own readable look (a tint and an overhead sprite loop from user-painted PNG frames) instead of borrowing a stock one.

**Kit today:** battle/actiondelta.py:440-460: a minted CustomStatus row either inherits a stock status's visual or has it turned OFF. Searched SHP.csv, SPS.csv and ColorBase authoring: none.

**Engine surface:** Data/Battle/StatusData.csv visual columns (SPSEffect..ColorBase, '#! IncludeVisuals', BattleStatusDataEntry.cs:41). Prototypes Data/SpecialEffects/Common/SPS.csv and SHP.csv (per-frame PNG sequence). Consumed in BattleSPSSystem.cs:163-195,240-268.

**First rung:** Extend the status mint with look = { tint = [r,g,b] } on a minted status, apply with a bench ability, relaunch, and game_snap.

**Risks:** SPS.csv needs >= 8 rows and SHP.csv >= 4, so carry the stock rows (regenerated). The SHP path convention and shader index need checking. Relaunch. Tint priority conflicts.

**Why it ranks here:** Data-only polish for an already-shipped mint lane. Moderate value.

*Merged from:* Data surface: Status visuals for minted statuses

### 61. Custom trophies and unlock toasts in the Journal ([[trophy]])

*Menus, UI & meta -- size M, built on stock `.eb`, coverage partial.*

**In FF9:** The PC version's 87 achievements (Defeat 1,000 enemies, Frog 99, Excalibur II, All Treasure) and their pop-ups. A mod campaign has its own feats with nowhere to record them.

**Why build it:** Meta-progression for campaigns without Steam: a safe-band latch, a stock-style toast, and a Records row beside FF9's own, from three proven channels with no new engine surface.

**Kit today:** The Journal RECORDS tab renders 'bit'-kind rows from JournalPatch.txt (journalcatalog.py:406-466 render_patch, build.py:10836 _emit_journal_patch), but the catalog is FF9's own data/journal_catalog.toml with no mod-authored row lane. The chest 'Received' window-7 toast is a proven idiom.

**Engine surface:** AchievementManager.cs:72-129/403 (fixed 87-key Steam enum; cannot mint). JournalPatch.txt TSV records (s82 lineage: bit/byte/bitcount/field/sysvar kinds). Window-7 system announce (messages SURVEY section 3).

**First rung:** A [[trophy]] block compiling to a once-flag + window-7 toast on an [[event]], plus one 'bit' row appended to the emitted JournalPatch.txt. Earn it on a bench and check both.

**Risks:** The Journal is default-off in the bundle (s150). Trophy bits must be campaign-disjoint. The toast window collides with chest boxes in the same beat. Steam achievements stay unreachable.

**Why it ranks here:** A composition of proven channels, but its visibility depends on a default-off engine feature. Moderate value.

*Merged from:* UI: Custom trophies and unlock toasts in the Journal

### 62. World-map moogle help menu (Square-button topics)

*World map travel -- size S, built on stock `.eb`, coverage untapped.*

**In FF9:** The world-map help a moogle gives on Square: a topic list that grows as you get Choco, the boat and the airships.

**Why build it:** Built-in tutorial slots for custom content: explain a new vehicle, ferry or continent in FF9's own voice with no new UI, through the block-68 splice world-rename-markers already uses.

**Kit today:** No kit or study reference (grep MogChoice / world map moogle in world/: none). The disassembly was seen only in studies/custom-vehicle/recon_world11.txt ~995-1100. Identification is inferred.

**Engine surface:** World dispatcher ENTRY 3 tag 1: key 16777216 -> RunWorldCode(27,0), RunWorldCode(35,1) (ff9.w_frameMogChoice, ff9.cs:4059), EnableDialogChoices with masks 33..59 by ScenarioCounter 9400/10400 and Byte[191]. Topics WindowSync(3,0,5..7, 70..75) in world text block 68.

**First rung:** Rewrite one topic text (window 73) through the per-language block-68 splice, then press Square in-game to confirm it is the help menu and the text changed.

**Risks:** Identification must be confirmed in-game first. Block 68 is shared world text (marker names), so splices must be line-exact per language. A 7th topic needs .eb mask edits in every dispatcher.

**Why it ranks here:** Cheap via an existing splice, but grounding is inferred and the value is small.

*Merged from:* World: World-map moogle help menu

### 63. World-map ambient sound emitters

*World map travel -- size S, built on stock `.eb`, coverage untapped.*

**In FF9:** Positional overworld ambience: the wind roar rising as you approach Cleyra's sandstorm, the hum near the Wind and Earth Shrines.

**Why build it:** Custom landmarks get presence before you see them (surf at a quay, a howling canyon) with a stock SE and a small world-script loop.

**Kit today:** grep w_worldLoc / SEVolume / RunWorldCode(20 in the package and studies: none. The custom SFX lane is field-side.

**Engine surface:** Hardcoded 3-entry table ff9.cs:1446-1462 (Cleyra, Wind Shrine, Earth Shrine; SE 26/26/25) with w_worldLocDistance. Script path RunWorldCode 16-19 params + 20 w_musicSEPlay / 21 volume / 22 volume interp / 23 stop (ff9.cs:3912-3923).

**First rung:** A WORLD11 loop: play a stock wind SE once at world load at volume 0, then set volume each frame from the distance to a custom quay. The owner walks toward it.

**Risks:** SaXAudio leaks ~0.75 MB per SE play, so play once and modulate. x256 f[] domain law. Wrap-epoch distance. Adds world-tick surface. Extending the native table is engine-patch.

**Why it ranks here:** Grounded but adds per-frame world-script surface for a subtle payoff, with a known leak hazard.

*Merged from:* World: World-map ambient sound emitters

### 64. Flee and command-run rules ([fleerules] on the one Overload hub)

*Memoria data surface, Battle mechanics -- size M, built on Scripts-DLL, coverage untapped.*

**In FF9:** Escaping battle: Zidane's Flee drops gil, and L1+R1 running escapes. Also intercepting a command as it starts, and the HP/MP colours in menus.

**Why build it:** Completes the declarative battle-rules family: 'no escape' hard mode, a steeper flee penalty, a flag-gated cowardice consequence, command-level rules, all without C#.

**Kit today:** Searched IOverloadOnFleeScript, IOverloadOnCommandRunScript and IOverloadPlayerUIScript in the package and docs: 0 hits. battle/overload.py is the one-hub coordinator for [difficulty]/[rebalance]/[deathrules]/[lowhp].

**Engine surface:** Memoria/Battle/Scripts/IOverloadableMethod.cs:13-64. OnFlee called at battle.cs:456 (replaces the default gil-loss block :461-480). OnCommandRun at btl_cmd.cs:516. UpdatePointStatus. Registered ScriptsLoader.cs:347-357.

**First rung:** Add a [fleerules] feature whose hub OnFlee carries a VERBATIM transcription of the default gil loss plus a gil_loss_pct knob. Compile via overload.compile_tree, relaunch, flee a bench battle, and read the dropped-gil message.

**Risks:** OnFlee is single-owner and DISPLACES the default, so transcribe it verbatim. The co-op FleeTailR9b path runs first. Relaunch.

**Why it ranks here:** Scripts-dll on a proven hub, but low player-recognizable value.

*Merged from:* Data surface: Flee and command-run rules

### 65. A replayable Festival of the Hunt

*Minigames & side activities -- size L, built on stock `.eb`, coverage partial.*

**In FF9:** Disc-1 Lindblum's Festival of the Hunt: a 720 s citywide hunt where Zidane, Vivi and Freya race named rivals for points, ending with the Zaghnol fight and a prize in the royal chamber. Stock plays it once per save.

**Why build it:** Fork the Hunt band as one campaign booted at SC 3160 via the narrative-state lane, with a campaign-wide [hunt] block (duration, points, rival pace, prizes): FF9's once-only event becomes replayable and tunable. A direct fork-fidelity exercise.

**Kit today:** [behavior] has timer, announce, counter and roll (behaviortoml.py:93-131), and the siege/fort-condor lanes reuse the Hunt's shapes (studies/fort-condor/RUNG0.md). There is no lane to fork or tune the real Hunt and no rival-leaderboard verb.

**Engine surface:** Fields 550-576 gated on ScenarioCounter 3160-3180. test2_128.txt:427-440 HUD daemon; :246-286 point values; :472-550 rival leader announcements (byte 313/316). Prizes test2_155.txt:1298-1436. LB_E080x battle AI reads B_SYSVAR[17].

**First rung:** import-chain --ids 550-576 --verbatim plus [startup] scenario 3160 on scratch ids. Prove the Hunt starts, the clock runs, and a kill's Main_Reinit awards points. Only then retune one point literal across all its copies.

**Risks:** 27 fields with code duplicated in 12, so edits must be campaign-wide. COUNTDOWN EXIT LAW. Hunt AI ends fights at clock 0. Forks need the fork-gate engine. The seed must reproduce the pre-Hunt party.

**Why it ranks here:** High north-star relevance (a narrative-state fork of a whole event), but L effort and many moving parts. The verbatim boot is the real test.

*Merged from:* Minigames: A replayable Festival of the Hunt

### 66. Double-or-nothing wager game (the Nero brothers' shuffle)

*Minigames & side activities -- size S, built on stock `.eb`, coverage untapped.*

**In FF9:** Disc 4, Alexandria Weapon Shop (1858): the Nero brothers' shuffle. Pick the right brother, double your winnings, pay to continue or walk away.

**Why build it:** A gil gamble with an escalating stake and a walk-away choice for taverns and back alleys; pairs with roll streams for seeded, reload-proof odds.

**Kit today:** grep wager|gambl|ante|shuffle in content/: nothing. [[choice]] can charge or give gil but has no stake-doubling loop.

**Engine surface:** test2_518.txt:1289-1330 (payout VAR_GlobInt24_41 doubles, ante 1.5x via RemoveGil, cap 25600). :3883-3928 shuffle RNG (GetRandom&1/&3). EMinigame.cs:208-228 (achievement only).

**First rung:** Disassemble 1858's shuffle entry, then carry the stake loop (double, ante, cap, walk away) onto a novel bench with a 1-of-3 pick via [[choice]].

**Risks:** The shuffle animates three specific actors. RNG is unseeded unless routed through a roll stream. Check gil cap and overflow.

**Why it ranks here:** S and grounded, but obscure in FF9 and low value.

*Merged from:* Minigames: Double-or-nothing wager game

### 67. Authored world-map scenes and moving actors ([[world_object]], [[world_scene]])

*World map travel -- size L, built on stock `.eb`, coverage partial.*

**In FF9:** Overworld story moments and moving set pieces: the cargo ship crossing, the Hilda Garde departing, Kuja's pursuit, the chocobo treasure flight, ships moored at harbours.

**Why build it:** World travel becomes a stage: harbours with ships, a ferry that really sails, a cutscene when a story beat fires on the overworld, reusing the ladder's proven shapes.

**Kit today:** studies/overworld-topography/scene-ladder/rung0_quay_ship.py through rung3c_origin_departure.py (all owner-confirmed) plus WORLD-SCRIPTED-OBJECT-LANE-2026-07-25.md (INDEX RULE, ANIMATION RULE). No world-scene/world-object verb in cli.py. Stock cutscene states 9001/9004/9006/9012 run only via carried cascades.

**Engine surface:** World dispatcher .eb entry-add (etype-2, SetModel + SetStandAnimation + per-frame RunAnimation), rig camera ops 0xB7/0xB8, WalkXZY waypoint chains, op_1C disposal. ff9.cs eventWorldMaps (:10344). Engine guards s66/s68.

**First rung:** Productize rung 0 only: [[world_object]] model=313 anim=5106 at=(29,-1168) must reproduce the deployed quay ship's WORLD11 entry 16 bytes identically (offline), then one owner look.

**Risks:** Needs the custom engine (s66/s68). Every deviation from stock shape cost a round. The s49 smoother kills the world tick on a bad (uid,anim). WORLD11 slot budget. Per-language patching.

**Why it ranks here:** Proven research but L effort, engine-dependent, and the defect-follows-authorship law argues against a broad authoring surface here.

*Merged from:* World: Authored world-map scenes and moving actors

### 68. Navigation-map markers and airship autopilot destinations

*World map travel -- size M, built on engine patch, coverage partial.*

**In FF9:** The full world map (Select twice): town and dungeon dots, and choosing a destination so the Hilda Garde or Invincible flies there on autopilot.

**Why build it:** Custom towns on a custom continent show on the pause map and become autopilot targets, which is how players navigate the late game.

**Kit today:** world/navimap.py: reveal_markers and world-rename-markers; world-minimap redraws the map image. The navimap.py docstring's 'NAVIPOS COORDINATE GAP': a custom location cannot get a dot without an engine table edit. memoria-patches/ has no navi patch.

**Engine surface:** Hardcoded ff9.navipos[2,64] (ff9.cs ~418). Visibility w_naviLocationAvailable (bits 736-799). Autopilot RunWorldCode(34) -> w_movementAutoPilotON, steering ff9.cs:6341-6380. Render WorldHUD.cs:785-816.

**First rung:** A small patch mirroring PatchWorldCHRControl that overlays navipos entries from a Data/World CSV. Set one free slot (e.g. 50) to a Southern Ring town, reveal it, and check the dot plus autopilot.

**Risks:** The engine patch stays in the local bundle. The map image must also be repainted. A locId 63->49 alias. A disc split at 5990.

**Why it ranks here:** Clear value for custom worlds, but engine-patch on a hardcoded table, so feasibility is discounted.

*Merged from:* World: Navigation-map markers and airship autopilot destinations

### 69. In-game mod options page in the Config menu

*Menus, UI & meta -- size M, built on engine patch, coverage untapped.*

**In FF9:** The Config menu (battle speed, message speed, camera, window colour) extended with the mod's own switches: hard mode, damage rebalance, second-wind rules, low-HP threshold.

**Why build it:** Every flag-gated kit rule becomes a player-facing option persisted in the save. A journey ships 'Hard mode: On/Off' in Config, via a content-free DLL plus a kit-emitted ModOptionsPatch.txt (same pattern as FolklorePatch/JournalPatch).

**Kit today:** FORMAT.md:2998/3017/3039/3058: [difficulty]/[rebalance]/[deathrules]/[lowhp] are flag-gated, and the docs say to toggle with the debug menu (~). grep ControlPanel|ModOptions in the package and memoria-patches finds only unrelated hunks.

**Engine surface:** Memoria/Scenes/ControlPanel/ControlPanel.cs:119-192 (AddToggleOption, AddSlider, ...). MenuUIControlPanel.cs:14-60 (a working subclass). UIKeyTrigger.cs:478-490 opens it from menus.

**First rung:** An s-patch ControlPanel subclass with ONE toggle bound to one safe-band gEventGlobal bit, opened from Config. Bench with a [difficulty] flag field and read the bit back after save/reload.

**Risks:** NGUI construction laws apply. Writing gEventGlobal from a menu must not race field scripts. Bits must be safe-band and disjoint. Netsync guest-menu gating (s168). The engine rebuild auto-deploys.

**Why it ranks here:** Useful quality-of-life, but engine-patch and a Memoria panel rather than an FF9 aspect.

*Merged from:* UI: In-game mod options page

### 70. How-to-play tutorial cards via TutorialUI

*Menus, UI & meta -- size M, built on engine patch, coverage untapped.*

**In FF9:** FF9's tutorial panels: the PC controls pages on the Prima Vista, the ATB battle tutorial at the Masked Man fight, and the Tetra Master rules pages. Stock-framed, multi-page, with art.

**Why build it:** Each kit-built mechanic gets a stock-looking 'how to play' card the first time it appears. The retext half is DLL-free; the trigger half generalizes EventHUD's (zone, mesId) hook into a data-driven TutorialPatch.

**Kit today:** content/text.py:44 offers a 'notail' window style 'for tutorial pages' and build.py:6762 mask_pad, both dialogue windows, not TutorialUI. No LocalizationPatch emitter to retext stock pages.

**Engine surface:** Global/TutorialUI.cs:9-30 Mode {Battle, QuadMist, BasicControl, Libra}; :278-300 page keys (lastPage hardcoded 2); :317-345 runtime sprite injection. Triggers hardcoded: EventHUD.cs:31-37 (zone 2, mesId 35), battle.cs:100-104 (btlMapNo 336). 'TutorialUI Atlas'.

**First rung:** Data-only first: a LocalizationPatch row retexting 'PCBasicControlTutorial0', trigger it on Prima Vista and game_snap. Then a small s-patch mapping one (custom text_block, mesId) to a page set.

**Risks:** Page count and layout are hardcoded. Libra mode is battle-locked. The new trigger hook is engine surface, so keep it to one data-driven hook. It pauses field scripts while open.

**Why it ranks here:** Engine-patch for new triggers, modest value, and depends on the LocalizationPatch lane.

*Merged from:* UI: How-to-play tutorial cards

### 71. Continent title cards for custom regions

*World map travel -- size M, built on engine patch, coverage untapped.*

**In FF9:** The large 'Mist Continent' / 'Outer Continent' / 'Forgotten Continent' / 'Lost Continent' banner that fades in when you first step onto a new region's world map.

**Why build it:** A Path D world or custom continent announces itself like a real FF9 region.

**Kit today:** world/environment.py parses the Title token (rect and fade) but nothing can trigger a card; docs/OVERWORLD_ENGINE.md section 3 says 'the TRIGGER is hardcoded'.

**Engine surface:** ff9.w_worldSystemConstructor sets w_naviTitle from scenePtr 2400/5990/9605/9890 (ff9.cs:8845-8858). Rendered via FF9UIDataTool.LoadWorldTitle (WorldHUD.cs:883), language-keyed. While showing, w_naviTitleElement masks Select and suppresses encounters (ff9.cs:5537).

**First rung:** Data-only rung 0: prove a loose language-sprite override replaces the stock 'Mist Continent' art (relaunch, disc-1 world). Only then patch a condition-driven trigger.

**Risks:** Card art is a per-language painting task. Atlas packing may block loose overrides. A stuck title breaks the minimap and encounters.

**Why it ranks here:** Presentation-only with a hardcoded trigger (engine-patch). The data rung may only reskin stock cards.

*Merged from:* World: Continent title cards for custom regions

### 72. Ruleset profile: Memoria.ini formula hooks and minigame knobs (read and lint first)

*Memoria data surface -- size S, built on data files, coverage untapped.*

**In FF9:** Core rules: status durations and ticks, stat and Magic Stone growth per level, Trance drain, minigame difficulty (jump rope, frog catching, Hippaul, the Blank swordfight, the Excalibur II timer, always-succeed Steal), and Tetra Master rules.

**Why build it:** Covers rules no Scripts-DLL lane reaches (stat growth curves, status duration math, trance drain). A journey declares a recommended ruleset with a preflight that shows the difference and offers to apply it.

**Kit today:** Searched StatusDurationFormula, TranceDecreaseFormula, SpeedStatFormula, MagicStoneStockFormula, RopeJumping, FrogCatching and HippaulRacing in the package: 0 hits. memoria.py:3-5 deliberately never touches Memoria.ini.

**Engine surface:** Memoria/Configuration/Structure/BattleSection.cs (NCalc formulas evaluated at ff9level.cs:84-176, btl_cmd.cs:1313, btl_stat.cs). HacksSection.cs and TetraMasterSection.cs keys. Single ./Memoria.ini only (Configuration.Loading.cs:13, no per-mod ini).

**First rung:** A read-only ruleset show printing the live [Battle] formulas and [Hacks]/[TetraMaster] knobs in game terms, plus a journeys.toml [ruleset] that LINTS the live ini. No writes.

**Risks:** USER-GLOBAL: changes every save and every other mod, so any write is confirm-first with a backup. It cannot ship inside a mod folder. A bad NCalc string fails at battle time.

**Why it ranks here:** Cannot be a mod-folder lane at all; only a lint/preflight is appropriate. It is also the shared preflight for other lanes gated by user-global settings.

*Merged from:* Data surface: Ruleset profile: Memoria.ini formula hooks and minigame knobs

## Missed by the ranking

The completeness critic's additions. Not ranked or verified.

### Movie-backed fields: live 3D actors walking over a playing FMV whose own camera moves

**In FF9:** FF9's signature 'living CG room': Evil Forest escape (field 254, MBG103), Iifa Tree roots (1554, MBG109), Alexandria Castle transforming (2007, MBG111), the Memoria pink castle (2905, MBG118), plus the Prima Vista opening cinematics (field 60, test2_11.txt syncs actors on GetCinematicFrame/SyncCinematic). 46 HW field exports call Cinematic().

**Engine surface:** Global/MBG.cs:332-353 drives _MatrixRT / ff9.cam / ff9.proj from a per-frame camera track (AUDIO_HDR_DEF.mbgCameraA, MBG_CAM_DEF) and also fires per-frame vibration. MBG.cs:925-942 maskSheetData holds occlusion masks for MBG105/108/116/117. MBGDataReader.Load reads 'CommonAsset/MBGData/<name>.mbgdata' through AssetManager.LoadBytes, so mods can override it. Movies are ma/mbg101-119.bytes; NarrowMapList.cs:82-100; FieldMap.cs:635/723; field op Cinematic 0x28. Feasibility: data-only plus eb-stock when it reuses an existing MBG slot (movie .bytes + .mbgdata). A brand-new slot is engine-patch because MBGDiscTable is static (FORK_FIDELITY.md row 6).

**Kit today:** untapped. Zero hits for mbgdata, MBG_CAM or mbgCamera in ff9mapkit/ and in the memory store. The kit only NOPs Cinematic ops (eb.edit.nop_cinematics, tools/skip_opening_fmv.py) and imports 'movie' audio. The device survives only on --verbatim forks. project-ff9-fmv-pipeline.md:52 mislabels mbg101-119 as battle-bg movies; they are field movie backgrounds.

**Why it matters:** It is the one field presentation device FF9 is known for that no sweep named. The kit already owns the projection math (cam.synth_r_t), so turning a Blender camera track into .mbgdata over a rendered movie is a carry-shaped lane. It is also a fidelity gap for the four MBG fields on forks.

### Guest allies and level-synced joins (Marcus, Blank, Cinna, Beatrix; recruits who join at the party's level)

**In FF9:** Temporary party members: Blank in Evil Forest, Marcus on the Disc 2 South Gate/Treno stretch, Cinna, and Beatrix in Disc 3. Each guest fights with fixed gear, uses abilities 'now' but never learns them, and hands the slot back when he leaves. Every formal recruit (Freya, Quina, Eiko, Amarant) joins levelled to the party average.

**Engine surface:** JOIN/SetCharacterData 0xFE (EventEngine.DoEventCode.cs:2779) takes character, an update-level flag, an EquipmentSetId, a category (Subpc bit) and a CharacterPresetId. It calls ff9play.FF9Play_Change (ff9play.cs:495), which sets level = max(own, FF9Play_GetAvgLevel). Guest slot sharing: Cinna/Marcus/Blank occupy Quina/Eiko/Amarant event ids until sub_replaced (ff9play.cs:404-417). PLAYER.IsSubCharacter; AbilityUI.cs:906 'EquipAbilityHelpNow'. Stock use: 122 HW exports call it, guest forms e.g. SetCharacterData(10,1,12,21,11) for Marcus and (8,1,11,22,14) for Beatrix. eb-stock.

**Kit today:** partial. [party] only adds and removes (content/party.py: B_PARTYADD 0x6D, RemoveParty 0xDD). 0xFE is in eb/_optables.py:543 and detected by forkreport.py:141 JOIN_OP, but nothing emits it. [[command_set]] is keyed by the guest presets. Memory project-ff9-pc-party-system.md:46 lists it as a kit gap.

**Why it matters:** Every stock recruit goes through 0xFE. Without it, a [party]/[[playable]] add joins at its stale default level and gear, and a campaign cannot author 'a guest fights beside you with locked gear, then leaves'. That shape is central to FF9's storytelling.

### Footfall and animation sound bindings (footsteps, armour clank, swing whooshes per animation frame)

**In FF9:** Every walking character in every field: Zidane's steps, Steiner's armour, creature footfalls. The player and NPC Init bind a sound to a given animation frame.

**Engine surface:** RunModelCode 0x88 codes 16/17 (Add Sound / Add Secondary Sound: anim, frame, soundID) and 18 (random pitch / remove), at EventEngine.DoEventCode.cs:2037-2050. They fill map.charSoundArray, which FF9Snd.ff9fieldSoundCharService plays (FF9Snd.cs:1326). Stock: 23,256 RunModelCode(16|17,...) lines across 772 HW exports. eb-stock.

**Kit today:** partial. Carried on forks only: content/player.py ensure_player_anim_packs splices just the anim-pack loads, and verbatim forks keep the rest. soundcat.py:1092-1099 only reads the bindings, to label 'moveset' sounds. No authoring exists for [[npc]], minted models or minted 60000+ clips; a grep of content/ and build.py for footstep or 'Add Sound' found nothing.

**Why it matters:** Custom and minted creatures, [[playable]] characters and novel-field NPCs walk in silence. It pairs with the surveyed footstep-surface walkmesh flag (triFlags 0x1000, the FieldCreator 'Alternate footstep') and with the new Sounds tab.

### Knights of Pluto orders: match each knight to the task that suits him

**In FF9:** Disc 1, Alexandria Castle West Tower (field 164): Steiner gives orders to Weimar, Haagen, Dojebon, Mullenkedheim, Laudo, and Blutzen & Kohel, and Breireicht reacts to each assignment. Matching a knight to his talent pays off.

**Engine surface:** Field .eb dialogue choices plus flags (test2_53.txt, Breireicht's 'So you've given orders to ...' lines). eb-stock.

**Kit today:** partial. Only carried by a --verbatim fork of 164. [[choice]] exists, but there is no assignment/matching lane; nothing in the candidate list covers this shape.

**Why it matters:** A memorable FF9 side moment that no sweep named. The 'assign N people to N jobs, score the matches' shape gives campaigns crew or party management on stock Memoria and pure .eb.

### Ramuh's story: collect five fragments, then recite four in the right order

**In FF9:** Pinnacle Rocks (fields 1251-1256): Ramuh's story pieces are found around the rocks, then he asks you to choose 4 of the 5 in order. A correct story earns his reward.

**Engine surface:** Field .eb flags plus a choice-driven ordering test (test2_345.txt, field 1254: 'So you found all 5...', 'the story comprises 4 parts', 'Choose the 4 pieces carefully'). eb-stock.

**Kit today:** partial. Only on a --verbatim fork. It could be hand-built from flags and [[choice]]. The surveyed 'Ordered-sequence and combination locks' candidate covers only the ordering half; no lane does collect-then-assemble.

**Why it matters:** A lore-collection quest that ends in a comprehension test is a strong fit for authored campaigns. It uses the same flag and choice substrate the kit already proves in-game.

## Census corrections

Where the critic found the survey's own coverage labels wrong.

- The census marks 'mapLocalizeAreaTitle (area title cards)' as covered. That is wrong: ff9mapkit/content/areatitle.py only HIDES a borrowed field's inherited title overlays (ShowTile(i,0)), and areatitle.py only reads the manifest. Authoring a new card is untapped, so keep the 'Area title cards' candidate and drop the covered label.
- The census marks 'World/Environment.txt (... continent Title)' as covered. Also wrong: world/environment.py:19 says the Title token is 'intentionally omitted from v1'. The 'Continent title cards for custom regions' candidate is really untapped.
- 'Mix, double-cast and half-trance battle commands' is framed as an FF9 aspect, but Mix does not exist in FF9. It is a Memoria extension (MixItems.csv plus DictionaryPatch MixCommand, DataPatchers.cs:405). Stock double-cast (Trance Vivi's Dbl Blk, Dbl Wht) is already authorable via the [[command_set]] trance slots (CHANGELOG 0.9.87). Only DoubleCastCommand/HalfTranceCommand for a MINTED command is new, so relabel it as a custom-command extension.
- 'Per-field model texture swaps and off-hand weapon models' are Memoria extensions (SwapFieldModelTexture and CharacterSecondWeapon, DataPatchers.cs:605/674), not FF9 game aspects. They are low priority under the 'defect follows the authorship' law.
- 'Act-break chapter cards via ChangeDisc' needs two caveats. The disc card only renders when the user's Memoria.ini [Interface] DisplayPSXDiscChanges is on (DoEventCode DISCCHANGE 0xAC). The destination packs into 14 bits (map_id & 16383) plus a 2-bit disc, so a 30000-band scratch id cannot be the target, and at most 4 'discs' exist.
- 'Ruleset profile: Memoria.ini formula hooks and minigame knobs', and the [Hacks] knobs inside 'Tuning FF9's real minigames', are install-wide settings. Memoria.ini is read only from the game root (Configuration.Loading.cs:13, IniFile.cs:9 './Memoria.ini'), and a mod folder cannot ship it. These are confirm-first user-ini edits, not a reversible per-mod lane.
- 'Counter-powered moves and kill tallies: an in-game bestiary' invents a surface FF9 lacks, because FF9 has no bestiary. The stock substrate is FF9StateGlobal.steal_no, categoryKillCount and modelKillCount (FF9StateGlobal.cs:965-967). The carry-shaped part is reading those counters as gates; a bestiary UI is minted surface.
- 'Custom FMV lane: swap, era-crush and a cinematic step' rests on memory project-ff9-fmv-pipeline.md:52, which calls mbg101-119 'battle-bg movies'. They are FIELD movie backgrounds with per-frame camera tracks (NarrowMapList.cs:82-100, MBGData/*.mbgdata). The lane misses the actor-compositing half (see the movie-backed fields item).
- 'Name-entry screen for recruits' omits the scripted alias: SetName 0xDE (Garnet becoming 'Dagger') is in eb/_optables.py:512 but nothing emits it, and CharacterDefaultName only sets the boot name.
- 'Scripted story battles' omits ContinueBattleMusic 0x1B, which lets the battle theme carry into the aftermath scene. It exists only in eb/_optables.py:332 and is never authored.
- 'Mood and time-of-day lighting' implies a mechanic FF9 lacks. Fields have no time-of-day system; night versions are separate field ids with baked art. The real levers are SetTileColor and MapConfigData lights.
- Friendly Monsters is labelled untapped in the battle sweep but partial in the world sweep. The world-pack special table (pack-4, the 9 creatures, armed by event-globals 194/198) is decoded in memory project-ff9-overworld-worlds.md but not editable by world-encounters, so it is partial (read-only), not untapped.

## What was surveyed

Each domain's system inventory, with the survey's coverage label on every system.

### Battle mechanics & character command kits

- Per-enemy stats, affinities, rewards (HP/MP/EXP/gil/AP/drops/card drops/steal rates) [covered]
- Enemy AI: HP phases, counters (tag 6), post-hit reactions, dying, ATB functions [covered]
- Attack choreography (raw17 btlseq) incl. hit counts [covered]
- Steal + steal tables (Zidane Steal, Bandit/Master Thief) [covered]
- Quina Eat -> Blue Magic learn-on-eat [covered]
- Steiner Sword Magic combo (needs Vivi) [covered]
- Status effects incl. custom statuses and ATB-gating masks [covered]
- AP ability learning from equipment + learn lists + gems [covered]
- Support-ability effect DSL (Auto-Haste, killers, counters, >SA Global) [covered]
- Character growth (BaseStats, Leveling, CharacterParameters incl. BattleParameterFormula string) [covered]
- Per-preset command menu layout incl. Trance slots (Dyne/Dbl Blk/Eidolon slots) [covered]
- Battle formulas, difficulty, rebalance, game-over rules, LowHP [covered]
- Scene rules: preemptive, back attack, can-escape, no game over, no EXP, Ipsen's reversed attack, no magic, NoNeighboring, fixed camera, AfterEvent [covered]
- Battle backgrounds, opening camera sweeps, battle BGM [covered]
- Encounters (random/forced field battles, battle locations) [covered]
- Eidolon visuals (recolour/reframe/texel repaint/transplant) [covered]
- Custom playable characters + minted unique commands [covered]
- Palette-swap / model-transplant enemies [covered]
- Battle -> field record (fight ledger) and battle telemetry [covered]
- Multi-part bosses [partial]
- Trance: gauge fill/drain, trance model, trance glow colour, trance anims [partial]
- Battle text: enemy names, attack names, mid-battle dialogue lines [partial]
- Scripted story battles: battle-ends-when-X, interrupted/unwinnable fights, 10000-HP bosses, field branch on result [partial]
- Friendly Monsters (gift-for-AP battles, Yan's blessing) [untapped]
- Enemy Memoria-extension BattlePatch fields (OutOfReach, SupportingAbilityFile, WeaponModel, TranceGlowingColor, TextureFiles) [untapped]
- Story-state battle switches (Trance unlock, Garnet can't concentrate, summon MPx4, eidolons stripped/returned, Oeilvert anti-magic, victory-pose toggles, full-length summons) [partial]
- Stock battle command DEFINITIONS (Commands.csv: Skill/Dyne/Dragon/Flair/Throw lists, Blu Mag, Summon) [partial]
- Mid-battle reinforcements / departures (APPEAR 32 / LEAVE 33, enemy flee, Vice steal-and-run) [partial]
- Ragtime Mouse quiz battles [partial]
- Counter-powered moves and kill tallies (Frog Drop, Dragon's Crest, Thievery, Grudge, per-model kill counts / bestiary) [partial]
- ATB control (speed, gauge writes, freeze statuses) [partial]
- Mid-battle camera changes (RunBattleCode 36, seq SetCamera) [partial]
- Eidolon summon rules (full vs short summon, Boost, Garnet's trance auto-summon, MPx4 lock) [partial]
- Escape/Flee rules [covered]
- Hidden superbosses (Ozma) / unique boss special-cases [partial]
- Excalibur II play-time constraint [partial]
- Battle tutorial windows / Libra photo window [untapped]
- Victory screen layout / battle HUD menus [untapped]

### Minigames & side activities

- Chocobo Hot & Cold prize pool + timer [covered]
- Hot & Cold deeper axes (dig-spot coordinates, warmer/colder thresholds, drop odds, a custom-id 4th forest) [partial]
- Chocographs / world-map treasure digs [partial]
- Choco's beak level, terrain abilities, Chocobo's Paradise / Mene [partial]
- Tetra Master NPC card players [partial]
- Tetra Master card gifts [partial]
- Tetra Master decks / card stats / card art / Triple Triad CSV / ini rules [untapped]
- Treno Card Stadium tournament [untapped]
- Tetra Master collection / collector rank [partial]
- Prima Vista swordfight with Blank (timed prompts + score) [covered]
- Jump rope (Alexandria Square 103 / Steeple 2456) [untapped]
- Hippaul racing (Alexandria Main Street 1850) [untapped]
- Frog catching / Quale (Qu's Marsh ponds 656-659) [partial]
- Festival of the Hunt [partial]
- Treno auction house [partial]
- Stellazzio coins / Queen Stella [partial]
- Morrid's coffee trade (Moccha/Kirman/Burman Coffee -> Theater Ship Maquette) [partial]
- Ragtime Mouse [partial]
- Friendly monsters [untapped]
- Nero brothers' shuffle game (Alexandria Weapon Shop 1858) [untapped]
- Stiltzkin traveling merchant [covered]
- Mognet letters / moogle network [covered]
- Synthesis shops [covered]
- Gargant rides (Gargan Roo / Cleyra / Treno) [partial]
- Treasure Hunter rank [partial]
- Treno fountain coin toss / thief [partial]
- Excalibur II play-time gate [untapped]
- Dali Inn fortune telling [covered]
- Lindblum Air Cab menu travel [covered]
- Blackjack (post-credits / title-screen extra) [untapped]
- Daguerreo / Quan's Dwelling / Doctor Tot [untapped]

### Menus, UI & meta-game surfaces

- Main menu custom rows (Folklore s45 / Journal s81-s82 seats) [covered]
- Item / Key Items menu text (item names, help, key-item lore popup) [covered]
- Shop / Synthesis / Mog Shop screens [covered]
- Save screen + Mognet letter UI + save-moogle menu [covered]
- Save-slot / pause-menu location name [covered]
- Status / Ability / Equip screens for custom characters [covered]
- Dialogue windows, HUD text strips, timer HUD, numeric input, QTE prompts, tile gauges [covered]
- Field '!' interaction bubble (Bubble 0x68) [covered]
- ATE menu/banners [covered]
- In-game completion Journal (story/side-quest/records tabs) [covered]
- Party-select screen (PartySettingUI, Party 0xB2) [partial]
- Name-entry screen (NameSettingUI, Menu(1,slot)) [untapped]
- Game Over screen + field-scripted Game Over (0xF5) [partial]
- Ending sequence + credits + post-clear unlocks (Field 16000 -> EndingMain) [untapped]
- Disc-change / act-break screens (ChangeDisc 0xAC) [untapped]
- Area title cards (the big 'Ice Cavern' / 'Evil Forest' entry lettering) [partial]
- Title screen / boot logos / attract slideshow / title BGM [partial]
- UI sprite atlases (window skins, item icons, chocograph maps, tutorial art, ending text) [partial]
- UI label / ability / command / support-ability text (LocalizationPatch, TextPatch >INTERFACE, >DATABASE) [partial]
- Config menu / in-game options [untapped]
- Tutorial screens (TutorialUI: BasicControl / Battle / QuadMist / Libra modes) [untapped]
- Bestiary / monster encyclopedia [partial]
- Achievements / trophies [partial]
- Card menu / Tetra Master screens [partial]
- Chocograph menu (ChocographUI, Menu(5)) [partial]
- Battle tutorial / Libra info window [partial]
- Battle results screen (BattleResultUI) [untapped]
- PC Booster panel (9999/speed/no-encounter) lock-outs [untapped]
- Scene transitions (battle swirl, fade styles) [untapped]
- ShowHereIcon 0xEF (player-position arrow) and EIcon card/beach bubbles [partial]
- Pause / Quit / Cloud screens [untapped]
- FMV movie gallery on the title (post-clear) [partial]
- Voice acting for custom fields (VoicePlayer loose Ogg probe) [untapped]

### World map travel, vehicles & world events (excluding terrain/coast sculpting)

- Terrain / coast / island / forest / mountain sculpting [covered]
- The 13 world states (dispatchers 9000-9012) and the exit cascade [covered]
- Custom overworld entrances (trigger + tiles + building) [covered]
- Overworld random encounters: monster table, rate [covered]
- Ragtime Mouse appearance probability [covered]
- Ragtime Mouse quiz content (questions, answers, prize) [partial]
- Friendly Monster sidequest (Mu, Ghost, Ladybug, Yeti, Nymph, Jabberwock, Feather Circle, Garuda, Yan) [partial]
- Mist on/off, rain zones, light zones, place alt-forms (Iifa roots, Cleyra, BMV), stock WorldEffect toggles, Disc4 switch [covered]
- World sky / time-of-day colour palette (WeatherColors.csv) [partial]
- Navigation map: marker reveal + rename, minimap image [covered]
- Navigation map: add/move a marker, airship autopilot destinations [untapped]
- Continent title banner (Mist Continent / Outer Continent card) [untapped]
- Vehicle physics/feel table (speed, turn, flight, camera type, music, SE, encounters, traversal mask) [partial]
- Custom boardable vehicle (minted hull + board/dismount + physics row) [partial]
- Stock vehicles: Blue Narciss, Hilda Garde III, Invincible, gold chocobo flight [partial]
- Airship landing rules [partial]
- Choco tiers (reef/mountain/ocean/sky), colour materials, Gysahl call sites (chocobo tracks) [partial]
- Chocobo Hot & Cold minigame [covered]
- Chocograph dig treasure hunt (24 maps, dig spots, chests) [partial]
- Dead Pepper / Choco dash treasures [untapped]
- World-map set-dressing particles (waterfall spray, smoke, sandstorm, Memoria motes) [untapped]
- Scripted world objects / moving actors / world cutscenes [partial]
- World-map music per vehicle / region / story band [partial]
- World-map ambient sound emitters [untapped]
- World-map moogle help menu (Square button) [untapped]
- Overworld save position / teleport [covered]
- Overworld game camera (per-vehicle nudges, fog) [covered]
- World-map co-op (follow, walk, battles) [covered]

### Narrative presentation & audiovisual devices

- Dialogue window styling (style/window/actor/instant/speed/duration/window_pos/box/no_turbo) [covered]
- Speaker names, tails, coloured text, button-glyph lint [covered]
- Multi-window scenes and text-synchronized beats (open/close/raise, signal/hold/wait_signal) [covered]
- Mid-line signal sync (signal_at = word) [partial]
- Reading brackets (letter/voice/inscription/blackout dims) [covered]
- Active Time Events (blue optional / grey compulsory) [covered]
- Narration and multi-actor cutscenes (walk/path/turn/animation/say, parallel beats) [covered]
- Cutscene cue steps: camera pan, screen shake, fade/flash, music/SFX cues [partial]
- Player-driven field camera pan (photo mode) [covered]
- Multi-camera switch zones / battle opening camera sweeps [covered]
- SPS field particles [covered]
- Field BGM rescore, custom/minted music and SFX, Sounds tab [covered]
- Mid-scene music direction (volume fades, suspend/restore, phrase skip) [untapped]
- Field ambience bed (resident looping SE, ambient id, streams) [untapped]
- Stream (ambience/vocal) and FMV-audio import [partial]
- Field rain (SetWeather 0xD8) [untapped]
- Overworld weather (mist/rain/light zones) [covered]
- Animated, looping and parallax background layers [partial]
- Area-title location card [partial]
- Menu location name [covered]
- Held colour grade / flashback tint [partial]
- Per-floor actor lighting (MapConfigData lights) [partial]
- Actor blob shadows [covered]
- Character reflections (RunModelCode mirror 8-11) [untapped]
- Model tint / scale / texture animation on field actors [untapped]
- Model translucency / fade in-out [untapped]
- Positional/stereo field SFX [untapped]
- Controller rumble cues [untapped]
- Letterbox / screen width [partial]
- Voice acting (field dialogue and battle barks) [untapped]
- Per-language authored text [partial]
- FMV swap / crush / cinematic emit [partial]
- Disc-change (chapter) card [untapped]
- Ending sequence (Field 16000 -> FMV059/slideshow/FMV060 -> EndGame) [untapped]
- Title screen skin, attract and staff credits [untapped]
- Meanwhile / parallel-party control swaps [partial]
- Emote balloons [covered]
- Battle swirl transition [untapped]

### Memoria moddable data-surface census (StreamingAssets/Data/**, DictionaryPatch/BattlePatch/TextPatch keywords, Memoria.ini gameplay sections + NCalc hooks, Memoria.Scripts extension points)

- Items.csv / Weapons.csv / Armors.csv / Stats.csv / ItemEffects.csv (item + equipment stats) [covered]
- ShopItems.csv (merchant stock) [covered]
- Synthesis.csv (synthesis shops) [covered]
- InitialItems.csv / DefaultEquipment.csv (new-game inventory + starting gear) [covered]
- ItemEquipPatch.txt / ItemShopPatch.txt / ItemAbilityPatch.txt (per-character / per-item alternate syntaxes, DataResources.cs:45-47) [covered]
- MixItems.csv + DictionaryPatch MixCommand (two-item Mix battle command) [untapped]
- DictionaryPatch DoubleCastCommand / HalfTranceCommand (Trance Vivi/Eiko-style double cast + halved trance drain) [untapped]
- BaseStats / Leveling / CharacterParameters / BattleParameters / Commands / CommandSets / AbilityGems / ability presets [covered]
- CommandTitles.csv [untapped]
- AbilityFeatures.txt (support-ability NCalc features) [covered]
- Actions.csv / StatusSets.csv / MagicSwordSets.csv [covered]
- StatusData.csv behaviour (custom status mint 33-63) [covered]
- StatusData.csv visuals + SPS.csv / SHP.csv status prototypes (on-model tint, overhead sprite loop, particle) [partial]
- SpecialEffects/ef###/Sequence.seq (battle SFX sequences) [covered]
- World/TransportControls.csv (vehicle physics, music slot, encounters, terrain limit mask) [partial]
- World/WeatherColors.csv (overworld light/fog/sky palette, 23 rows) [partial]
- World/Environment.txt (mist/rain/light zones/effects/place alternate forms/continent Title) [covered]
- TetraMaster/TripleTriad.csv + EmbeddedAsset/QuadMist MINIGAME_* blobs + QuadMist atlases + DictionaryPatch TetraMasterSound [partial]
- Text/LocalizationPatch.txt (UI localization keys: tutorials, system strings) [partial]
- TextPatch.txt >DATABASE (item/ability/card names + descriptions) [covered]
- TextPatch.txt >DIALOG / >BATTLE / >INTERFACE (conditional find/replace on dialogue, battle messages, UI labels) [untapped]
- DictionaryPatch MessageFile / FieldScene / BattleScene / BattleMapModel / LocationName / CharacterDefaultName / 3DModel / 3DModelAnimation / BattleStatus / BuffIcon / DebuffIcon [covered]
- DictionaryPatch WorldScene (new overworld world-state) [covered]
- DictionaryPatch IconSprite (icon index -> sprite name) [partial]
- DictionaryPatch BoostedAbilityColor [untapped]
- DictionaryPatch WorldMusicList (overworld BGM slots) [untapped]
- DictionaryPatch MoogleFieldList (fields that count as a moogle for AutoSaveOnlyAtMoogle) [untapped]
- DictionaryPatch CharacterSecondWeapon (off-hand weapon model) [untapped]
- DictionaryPatch SwapFieldModelTexture (per-field texture swap on a GEO model) [untapped]
- BattlePatch.txt (Battle/Enemy/Attack/Pattern/ByName/Music) [covered]
- ForkDonorPatch / JournalPatch / FolklorePatch (custom-engine registries) [covered]
- AudioEffects.txt (SaXAudio reverb/EQ/echo/volume presets per field / battle / battle-bg / sound) [untapped]
- Voice acting: Sounds/Voices/{lang}/{zone}/va_{textId}.ogg + BattleVoiceEffects.txt + IOverloadVABattleScript [untapped]
- StaffCredits*.txt (title-screen staff credits) [untapped]
- UI atlases (*.png + .tpsheet append: Face/Icon/General/QuadMist/Chocograph/EndGame/Tutorial) [partial]
- Embedded sound manifests (Song/Music/SoundEffect/SpecialEffect/MovieAudio MetaData, BtlEncountBgmMetaData) [covered]
- mapLocalizeAreaTitle (area title cards) [covered]
- Memoria.ini [Battle] NCalc formulas (StatusDuration/Tick, Speed/Str/Mag/Spirit growth, MagicStone, TranceDecrease) + misc [untapped]
- Memoria.ini [Hacks] minigame knobs (RopeJumping, FrogCatching, HippaulRacing, Swordplay, ExcaliburII, StealingAlwaysWorks) [untapped]
- Memoria.ini [TetraMaster] rules (TripleTriad mode, ReduceRandom, EasyWin, MaxCardCount, Discard*) [untapped]
- Memoria.ini [Interface]/[Icons]/[SaveFile]/[Graphics]/[Control]/[Font]/[Speedrun] [untapped]
- Shaders mod directory (DataResources.ShadersModDirectory) + [Shaders] [untapped]
- Scripts-DLL BattleScript / FieldAbilityScript / StatusScript + Overload UnitCheckPoint/OnBattleInit/Start/End/GameOver/DamageModifier [covered]
- Scripts-DLL IOverloadOnFleeScript / IOverloadOnCommandRunScript / IOverloadPlayerUIScript [untapped]
- Scripts-DLL IEstimateBattleScript (target rating for auto-target/SelectBestTarget) [untapped]
- ModDescription.xml SubMod / ActiveSubMods (launcher-toggleable optional variants) [untapped]

### Field gameplay mechanics & dungeon puzzles

- Hidden '!' inspect spots, readable signs, plaques [covered]
- Treasure chests (lid, collision, Received window) [covered]
- Ladders, vines, rope climbs [covered]
- Jumps across gaps ('Jump over? Yes/No', Terra stepping stones) [covered]
- Elevators, lifts, the Gulug well bucket, Iifa leaf, Pandemonium floor lifts [covered]
- Levers as flag toggles and flag-locked doors (logic only) [covered]
- Visible switch state: lamps, bells, bridges, ice walls, secret stairs (overlay + walkmesh change) [partial]
- Track/route switching (Fossil Roo gargant routes, 'Current Course' panels) [partial]
- Transit menus (Lindblum air cab, ferries) [covered]
- Key items as keys / 'use the item?' prompts / turn-ins [partial]
- Party splits and switching control between teams [partial]
- Party members appearing and acting on the field (Vivi melts the ice wall, per-member lines) [partial]
- Escort / follow / pet NPCs [covered]
- Chase and touch-to-battle pursuers [covered]
- Swinging blades and knockback hazards (Fossil Roo axes) [partial]
- Sand-trap struggle, mash to escape (Cleyra antlion vortex) [untapped]
- Wading / sinking (geo slice) [untapped]
- Footstep surfaces (alternate step sound per triangle) [untapped]
- Player-only door strips (walkmesh CPC/NPC bits) [untapped]
- Character reflections (ponds, mirror floors) [untapped]
- Timed puzzles and escapes (Cid's hourglass, Desert Palace 2204, 360 s) [partial]
- Escalating examine menus (Ipsen's lift: Leave/Examine/Push/Pound/Think/Kick...) [covered]
- Ordered-sequence / combination locks (Oeilvert panels, Gulug lever) [partial]
- Dig / mining spots with random prizes (Fossil Roo Mining Site) [partial]
- Catchable critters (Quina's frog catching) [partial]
- Inns (pay, sleep, full restore, morning room) [untapped]
- Stealth / sight-line guards [partial]
- Pushable blocks / crates [untapped]
- Swinging-rope traversal [untapped]
- Walkmesh animation frames (BAFRAME 0x10A) [untapped]
- Moving BG tiles: sliding walls and doors (SetTilePosition, Pandemonium Hall 2707) [partial]
- Field SPS effects fired by events [covered]
- Random encounters, no-encounter zones, save points [covered]
