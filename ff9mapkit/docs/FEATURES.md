# Capability inventory — what `ff9mapkit` can do

The complete capability list. **✓** = verified **in real gameplay** (not just compiled);
**◐** = offline-validated (builds + passes the codec/golden tests) with the full in-game pass
pending. See the [README](../README.md) for the project overview and
[tutorials/](tutorials/README.md) for walkthroughs.

**Where** says how you get at each one. The Workspace is the way in, so a tab comes first, named
by its group on the rail (**Fields ▸ Editor**, **Play ▸ Build & Deploy**); *Editor form* means a
form in the Editor's object tree. **field.toml** means you write the block by hand: the format is
in [FORMAT](FORMAT.md) and no form edits it yet. **CLI only** means a terminal command
([CLI.md](CLI.md)), the expert path.

Engine requirements: a **novel** field runs on **stock Memoria**. These need the Dream World IX
engine bundle: **forked fields**; **overworld mesh authoring** and the **blank third world**
(`s70`–`s75`); custom-character **bench flags** (`[[playable]] available_when`, `s172`, with `s171`
keeping a benched custom member through the story's party resets); **two-player co-op**; the
in-game **Journal** (`s81`/`s82`, off until `[Journal] Enabled = 1`); and the summon **hybrid**
lane (`s58`). The rule and the full list: [ENGINE.md](ENGINE.md#installing-the-custom-engine).

---

## Fields

| Capability | | Where | Docs |
|---|---|---|---|
| Mint a brand-new field id (declarative `field.toml` → drop-in mod) — stock Memoria | ✓ | **Field ▸ New Field…** (Ctrl-N), then Fields ▸ Editor | [Tutorial 03](tutorials/03-original-art-field.md), [PIPELINE](PIPELINE.md), [FORMAT](FORMAT.md) |
| Turn a photo or painting into a walkable field: trace the floor, set the pitch, generate (`image-field`) | ✓ | **Fields ▸ Trace** | [Tutorial 03](tutorials/03-original-art-field.md), [CLI.md](CLI.md) |
| BG-borrow: render a real field's art/walkmesh/camera under your own script | ✓ | Fields ▸ Import (art: BG-borrow) | [ENGINE](ENGINE.md) |
| Editable custom scene: ship your own art (per-depth layers, occlusion preserved) | ✓ | Fields ▸ Import (art: Editable scene) · Blender add-on | [PIPELINE](PIPELINE.md) |
| Fork any of ~674 real fields (`import`) — camera + walkmesh + art + exits/encounters/BGM | ✓ | **Fields ▸ Import** (logic: Verbatim or Re-authorable; art: Native) | [S1](tutorials/s1-fork-and-deploy.md), [PIPELINE](PIPELINE.md) |
| `--native` fork: seam-free per-tile scene (vanilla `.bgs` + atlas) — the recommended art fork | ✓ | Fields ▸ Import (art: Native) | [FORK_FIDELITY](FORK_FIDELITY.md) |
| `--verbatim` fork: the field's whole real script + dialogue (real doors, story gating, rotating cast); boots at scenario zero unless `[startup]` sets the story beat | ✓ | Fields ▸ Import (logic: Verbatim) · Editor's Startup form | [FORK_FIDELITY](FORK_FIDELITY.md), [FORMAT `[startup]`](FORMAT.md#startup--assert-the-story-beat-preset-state-at-field-entry) |
| Faithful NPC/prop carry on forks (verbatim entry graft, lighting, per-language text) | ✓ | automatic on import | [OBJECT_CARRY](OBJECT_CARRY.md) |
| Fork-fidelity preview before forking (`fork-report`, `--explain`) — roster/story axes, suggested `[startup]` | ✓ | Fields ▸ Import (Preview fidelity) | [FORK_REPORT](FORK_REPORT.md) |
| Bulk archive import of the whole game (`import-all`), donor discovery (`find-field`, `find-rooms`) | ✓ | Fields ▸ Import (Find…, Suggest a test room…, Build archive) | [CLI.md](CLI.md) |
| Edit a verbatim fork's script in place (writes `[[logic_edit]]`); experts: `logic-map`, `lint-eb`, `[[logic_add]]`, `eb-src`/`eb-asm` | ✓ | tree ▸ **Script (verbatim .eb)** ▸ **Edit…** | [Tutorial 07 §3](tutorials/07-gui-journey.md#3-edit-a-line-of-real-dialogue), [DIALOGUE](DIALOGUE.md#workspace-the-gui), [CLI.md](CLI.md) |
| Chocobo Hot & Cold prize pool + timer (`chocobo-export`, `[chocobo]`) — on a verbatim forest fork, so it needs the engine bundle | ✓ | tree ▸ **Chocobo Hot & Cold — prizes & timer** | [FORMAT `[chocobo]`](FORMAT.md#chocobo-optional--chocobo-hot--cold-prize-pool--timer) |
| Non-Zidane donors + walk-as swap (`--swap-player`), party control (`[party]`) | ✓ | Fields ▸ Import · Editor's Party form | [FORMAT](FORMAT.md#party--addremove-party-members-at-field-entry) |
| Closed exits (`[[gateway]] blocked`) — the exit turns the player back with a line instead of warping (`import --close-exits`) | ✓ | Editor's Gateway form | [FORMAT](FORMAT.md#closed-exits-blocked) |

## Camera

| Capability | | Where | Docs |
|---|---|---|---|
| Author any angle from scratch (pitch / yaw / FOV / distance) — the projection is fully solved | ✓ | Blender add-on · pitch at Field ▸ New Field… | [PIPELINE](PIPELINE.md), [TECHNICAL](TECHNICAL.md) |
| Pixel-accurate paint guide for the chosen camera (floor frame, perspective grid, height poles) | ✓ | CLI only (`guide`) | [PIPELINE](PIPELINE.md) |
| Per-layer trace-over paint templates (`guide --template`, `paint-template`) | ✓ | Ctrl-K ▸ Paint template… | [PIPELINE](PIPELINE.md) |
| Scrolling fields (larger-than-screen, view follows the player) | ✓ | field.toml | [FORMAT](FORMAT.md) |
| Multi-camera with script-driven switch zones (after-battle restore) | ✓ | field.toml | [FORMAT](FORMAT.md) |
| Borrow a real field's exact matched camera | ✓ | Fields ▸ Import | [PIPELINE](PIPELINE.md) |

## Walkmesh

| Capability | | Where | Docs |
|---|---|---|---|
| Hand-model in Blender → `.bgi` (byte-exact codec) | ✓ | Blender add-on | [WALKMESH_EDITING](WALKMESH_EDITING.md) |
| Import a real field's walkmesh (single- and multi-floor) | ✓ | Fields ▸ Import · Blender add-on | [WALKMESH_EDITING](WALKMESH_EDITING.md) |
| Reshape a multi-floor fork while preserving cross-floor seams | ✓ | Blender add-on | [WALKMESH_EDITING](WALKMESH_EDITING.md) |
| Footstep surfaces and door strips (`[[surface]]`) — alternate footsteps, triangles closed to the player or to NPCs | ✓ | Editor's Surface form | [FORMAT](FORMAT.md#surface-optional-repeatable--footstep-surfaces-and-door-strips) |
| Build-time validation: reachability, content on-mesh, near-edge, zero-area tris, seams | ✓ | Play ▸ Build & Deploy (Check logic) | [FORMAT](FORMAT.md) |
| `walkmesh verify` standalone checker; `lint` = one pass over every offline validator | ✓ | CLI only | [CLI.md](CLI.md) |

## Background art

| Capability | | Where | Docs |
|---|---|---|---|
| Multiple painted layers with explicit depth; foreground occlusion | ✓ | Blender add-on · field.toml `[[layers]]` | [FORMAT](FORMAT.md), [PIPELINE](PIPELINE.md) |
| Light / shadow (additive & subtractive blend layers) preserved on import | ✓ | Fields ▸ Import | [PIPELINE](PIPELINE.md) |
| Native-fork repaint round-trip (`repaint-native`): atlas → spatial layers → seamless re-pack | ✓ | Fields ▸ Import (Repaint a native fork's art) | [PIPELINE](PIPELINE.md) |
| Layer aspect / size validation | ✓ | Play ▸ Build & Deploy (Check logic) | [FORMAT](FORMAT.md) |

## Content & scripting

| Capability | | Where | Docs |
|---|---|---|---|
| NPCs (archetypes by name, any GEO model + animations) and `[[prop]]` set-dressing | ✓ | Editor's NPC and Prop forms | [FORMAT](FORMAT.md), [ARCHETYPES](ARCHETYPES.md) |
| Custom dialogue (own `.mes`, speaker tags, auto-wrap); view/import real dialogue | ✓ | Editor's NPC and Dialogue forms · Fields ▸ Import (View dialogue) | [DIALOGUE](DIALOGUE.md) |
| Dialogue choices (`[[choice]]`) — NPC or zone triggered, item/gil/flag effects | ✓ | Editor's Choice form | [FORMAT](FORMAT.md#choice-optional-repeatable) |
| Gateways (round-trip doors, walk-out direction) | ✓ | Editor's Gateway form | [FORMAT](FORMAT.md#gateway-optional-repeatable) |
| A door that leads elsewhere once a story flag is set (`[[gateway]] later`) | ✓ | Editor's Gateway form | [FORMAT](FORMAT.md#a-door-that-leads-elsewhere-later-later) |
| Ladders (`[[ladder]]`) and jumps (`[[jump]]`, from-scratch `to=` hops) | ✓ | field.toml | [FORMAT](FORMAT.md#ladder-optional-repeatable) |
| Moving platforms / elevators — carried on verbatim forks, or authored declaratively (`[[platform]]`) | ✓ | field.toml | [FORMAT](FORMAT.md#platform-optional-repeatable) |
| Levers, lamps and bells (`[[mechanism]]`) — layers shown/hidden, walkmesh opened/closed, a save flag, the end state kept on every entry | ✓ | field.toml | [FORMAT](FORMAT.md#mechanism-optional-repeatable--levers-lamps-and-bells-that-change-the-room) |
| Moving scenery in the painting (`[[tile_animation]]`): a flag or a fire as a loop of painted pictures, started as the game starts its own; novel and `--editable` fields | ✓ | field.toml | [FORMAT](FORMAT.md#tile_animation-optional-repeatable-a-painted-patch-that-moves) |
| Computed prop motion (`[[prop]] motion`) — orbit, sine-eased shuttle, bob, spin, swing; exact per-tick path from `ff9mapkit motion`; novel fields | ✓ | field.toml | [FORMAT](FORMAT.md#computed-motion-motion) |
| Photo mode (`[photo]`) — the player pans the camera across the painting, hides characters/set pieces step by step, tints the view, and gets everything back with a camera that eases onto him; novel fields | ✓ | field.toml | [FORMAT](FORMAT.md#photo-optional--player-photo-mode) |
| Behavior trees (`[behavior]`) — NPC AI compiled to field bytecode: patrols/shifts, chase, mutual combat, flee, alarms, wander; `behavior compile\|lint\|view` | ✓ | **Fields ▸ Behavior** | [BEHAVIOR](BEHAVIOR.md) |
| Persistent tables (`persist = true`) — counts and ledgers that survive field entry, battles and save/load | ✓ | field.toml | [BEHAVIOR](BEHAVIOR.md#persistent-tables--state-that-survives-the-save) |
| Roll streams (`[[behavior.stream]]` + `roll`) — seeded randomness the build predicts and a reload cannot re-roll | ✓ | field.toml | [BEHAVIOR](BEHAVIOR.md#roll-streams--seeded-randomness-you-can-predict) |
| Minigame pieces: the number-entry stepper (`[[numeric_input]]`), a button-prompt reaction game (`[[qte]]`), a value bar in the art (`[[gauge]]`), a string bank for dialogue (`[[text_table]]`) | ✓ | field.toml | [FORMAT](FORMAT.md#numeric_input-optional), [`[[qte]]`](FORMAT.md#qte-optional), [`[[gauge]]`](FORMAT.md#gauge-optional), [`[[text_table]]`](FORMAT.md#text_table-optional) |
| A life sim in one block (`[household]`) — one Sim, five needs on a day clock, the player gives orders | ✓ | field.toml | [FORMAT](FORMAT.md#household-optional) |
| Tower defence in one block (`[siege]`) — waves, hireable troops, raiders, a base to hold | ✓ | field.toml | [FORMAT](FORMAT.md#siege-optional), [`examples/siege/`](../examples/siege) |
| Save points (`[[savepoint]]`) — the real moogle menu (Save / Tent / Mognet / Mog Shop / Switch party); save→reload works | ✓ | field.toml | [SAVEPOINT](SAVEPOINT.md) |
| Mognet: the save moogle joins FF9's real letter network as a new identity (`[savepoint.mognet]` — outbound, accepts, read-mail) | ✓ | field.toml | [SAVEPOINT](SAVEPOINT.md) |
| A ferryman's "Where to?" menu (`[[ferry]]`) — talk to a person, pick a port, land on the world map there | ✓ | field.toml | [FORMAT](FORMAT.md#ferry-optional-repeatable) |
| Random encounters (+ battle music, + after-battle reinit) | ✓ | Editor's Encounter form | [FORMAT](FORMAT.md#encounter-optional), [S6](tutorials/s6-encounters.md) |
| Events: chests / gil / messages / story flags (one-shot or repeatable) | ✓ | Editor's Event, Chest and Flag forms | [FORMAT](FORMAT.md#event-optional-repeatable) |
| Story branching: flag-gated NPCs / gateways / events; save-persistent flags | ✓ | Editor forms (requires flag) | [FORMAT](FORMAT.md#story-flags--branching), [S4](tutorials/s4-story-flags.md) |
| Story-state authoring: `[startup]` beat assert, `[[on_entry]]` gated entry beats, gateway `set_scenario` | ✓ | Editor's Startup form · field.toml for the rest | [FORK_FIDELITY](FORK_FIDELITY.md) |
| Cutscenes: narration + multi-actor choreography (walk/turn/gesture/say, parallel beats, player as actor) | ✓ | **Fields ▸ Cutscene** · Editor's Cutscene form | [FORMAT](FORMAT.md#cutscene--cutscene-optional), [S5](tutorials/s5-cutscene-and-music.md) |
| Active Time Events (`[ate]`) — optional (blue) and compulsory (grey) flavors | ✓ | field.toml | [ATE_SYSTEM](ATE_SYSTEM.md) |
| SPS field particles (fire/smoke/magic) — trigger, carry on forks, author | ✓ | Editor's SPS form | [SPS](SPS.md) |
| Field music (`[music]`): a game song, your own audio file, or a verbatim fork rescored | ✓ | Editor's Music form | [FORMAT](FORMAT.md#music-optional), [S5](tutorials/s5-cutscene-and-music.md) |
| Folklore codex entries (`[[folklore]]`) — lore the player collects as Key Items; the engine bundle's Folklore screen is off until `[Folklore] Enabled = 1` | ✓ | field.toml | [FORMAT](FORMAT.md#folklore--a-codex-entry-the-player-collects-optional-repeatable) |
| New-game starting state: `[start_inventory]`, `[[equipment]]` (CSV deltas) | ✓ | field.toml | [FORMAT](FORMAT.md#start_inventory--equipment--new-game-starting-bag--default-gear) |
| Custom shops + synthesis shops (`[[shop]]`, `[[synthesis]]`, `opens_shop`) | ✓ | field.toml | [FORMAT](FORMAT.md#shop--a-custom-shop-inventory--opener) |
| Item/equipment tuning (`[[weapon]]`/`[[armor]]`/`[[item]]`) + menu text (`[[item_text]]`) | ✓ | field.toml | [FORMAT](FORMAT.md#weapon--armor--item--equip_bonus--tune-existing-item-stats-optional-repeatable) |
| Custom playable characters (`[[playable]]`) — new roster id, own name/stats/kit, custom battle model, save-persistent — zero DLL; a bench flag (`available_when`) needs `s172`, and keeping a benched member through the story's party resets needs `s171` | ✓ | Editor's Playable form (kits in field.toml) | [Tutorial 15](tutorials/15-playable-character.md), [FORMAT](FORMAT.md#playable--a-brand-new-custom-playable-character), [`examples/thirteenth-character/`](../examples/thirteenth-character) |

## Campaigns, journeys & the hub

| Capability | | Where | Docs |
|---|---|---|---|
| Fork a connected region into one campaign (`import-chain`; zone / whole-zone / exact-id scoping) | ✓ | Fields ▸ Import (Fork region) | [CAMPAIGN_IMPORT](CAMPAIGN_IMPORT.md) |
| Campaign build + cross-field lint (`build-all`, `lint-campaign`) — one merged mod | ✓ | Play ▸ Build & Deploy | [CAMPAIGN_IMPORT](CAMPAIGN_IMPORT.md) |
| Lay rooms out on a plan, mark the doors, and compose a wired dungeon (one field per room, gateways both ways) | ✓ | **Maps ▸ Floorplan** | [SETUP §4](../../SETUP.md#4-a-tour-of-the-workspace) |
| A campaign's script as data (`story.toml`: acts, scenes, lines, ATEs, path talks, changing lines) + `story lint` | ✓ | Maps ▸ Screenplay | [STORY_FILES](STORY_FILES.md) |
| Read, edit and review a campaign's script (route, outline, scene pages, lines, details, keep / rework / cut verdicts, room text, problems) | ✓ | **Maps ▸ Screenplay** | [STORY_FILES](STORY_FILES.md) |
| Multi-campaign journeys: links, seeds, per-journey tuning (`journeys.toml`) | ✓ | Play ▸ Build & Deploy | [JOURNEYS](JOURNEYS.md) |
| A hub: New Game → a room where the player picks a journey, which begins with its own party, story point and flags | ✓ | **Journey ▸ New Journey…** | [S8](tutorials/s8-give-your-stories-a-hub.md), [JOURNEYS](JOURNEYS.md) |
| A hub to come home to: one save holds every story, each with *Continue* and *Start over*, and doors, scenes and save points lead back (`to = "hub"`, `then_warp = "end"`) | ◐ | Journey page · the forms' field-id boxes | [S8](tutorials/s8-give-your-stories-a-hub.md), [JOURNEYS](JOURNEYS.md#the-way-home) |
| How a story starts, on a card in its campaign (`[journey]`: party, story point, flags) | ◐ | right-click ▸ **How the story starts…** | [JOURNEYS](JOURNEYS.md#how-a-story-starts-the-card) |
| Add, rename, move, remove and put back the rooms of a campaign and the stories of a hub, without moving anybody's story flags or place in a save: those are numbers in the rows, and `write-numbers` puts them into older files | ◐ | right-click in the tree or on the Map (F2, Alt+Up, Alt+Down, Del); **Write the save numbers down…** | [CAMPAIGN_IMPORT](CAMPAIGN_IMPORT.md#33-rename-move-or-remove-a-room), [JOURNEYS](JOURNEYS.md#rename-move-or-remove-a-story) |
| The hub as a room of your own, with the menu on anybody in it (`[journey_menu]`); an older hub becomes one with `convert-journey` | ◐ | Editor's Journey menu form · **Make this hub a home…** | [FORMAT](FORMAT.md#journey_menu-optional-repeatable--the-menu-of-a-hub) |
| FF9 reference-arc scaffold (`reference-arcs` — the disc-1 spine as a fork playbook) | ✓ | CLI only | [JOURNEYS](JOURNEYS.md) |
| Reversible deploys, New Game wiring and a zip for players (`deploy`, `deploy-campaign`, `deploy-journey`, `newgame`, `build-all --newgame`, `pack`) | ✓ | **Play ▸ Build & Deploy** (F9 deploys; Wire New Game entry; Package (zip)…) | [S7](tutorials/s7-package-a-campaign.md), [tutorials 04–05](tutorials/README.md) |
| Story-flag scopes: field / campaign / journey, with lint-enforced disjointness | ✓ | automatic at build | [GLOBAL_RESOURCES](GLOBAL_RESOURCES.md) |

## Battle maps & tuning

| Capability | | Where | Docs |
|---|---|---|---|
| Fork a real battle background (`battle-import`) — geometry + per-submesh textures → editable FBX | ✓ | **Battles ▸ Battle** (Fork a battle…) | [BATTLE_DESIGN](BATTLE_DESIGN.md), [Tutorial 09](tutorials/09-battle-background.md) |
| Reskin textures / swap custom FBX geometry onto a real slot — stock engine, no relaunch | ✓ | Battles ▸ Battle (battle-map form) · Blender add-on | [FORMAT](FORMAT.md) |
| Mint a new battle scene (`--fork-scene`) or a wholly original map (`--ship-as BBG_B<N>`) | ✓ | Battles ▸ Battle (Fork a battle…) · `--ship-as`: CLI | [FORMAT](FORMAT.md) |
| A campaign brings its own battles (`[[battle]]` in `campaign.toml`): built, checked, installed and packed with its rooms | ✓ | right-click the campaign ▸ **Add battle…**, **Add existing battle…** · `add-battle` | [CAMPAIGN_IMPORT](CAMPAIGN_IMPORT.md#34-battles-of-its-own) |
| Tune the fight: enemy positions / stats / rewards / spawn composition (1–4 enemies) | ✓ | Battles ▸ Battle (enemy forms, Add enemy slot) | [BATTLE_DESIGN](BATTLE_DESIGN.md) |
| Opening-camera tweaks + authored multi-segment opening sweeps (`[[scene.camera_keyframes]]`) | ✓ | Battles ▸ Battle (scene form) · sweeps in battle.toml | [FORMAT](FORMAT.md) |
| Attack choreography disassemble/edit (`battle-seq`, `btlseq.raw17`) | ✓ | Battles ▸ Battle (Add AI / sequence patch…) · CLI | [BATTLE_DESIGN](BATTLE_DESIGN.md) |
| Enemy AI disassembly (`battle-ai`), scene inspection (`battle-scene`); boss AI phases | ✓ | Battles ▸ Battle (Add AI phase) · CLI | [BATTLE_DESIGN](BATTLE_DESIGN.md) |
| Fight simulator (`battle-sim`): play a fight a thousand times outside the game for win rate, length and cost. Checked against recorded fights in the game (damage, clock, animation lengths); player skills' lengths still estimated | ✓ | CLI only | [BATTLE_SIM](BATTLE_SIM.md) |
| Battle locations (`encounters`) — what fights happen in a real place, where a monster appears | ✓ | CLI only | [BATTLE_DESIGN](BATTLE_DESIGN.md) |
| Player-side tuning: base stats, leveling, gems, ability effects (`ability-features`) | ✓ | Battles ▸ Battle (Add party/ability tuning…) | [BATTLE_DESIGN](BATTLE_DESIGN.md) |
| Record how a fight went into a field's persistent table (`[scene.ledger]`) — killer, hits, outcome | ✓ | battle.toml | [FORMAT](FORMAT.md#recording-the-fight--sceneledger), [BATTLE_DESIGN](BATTLE_DESIGN.md#b-the-fight-ledger--sceneledger-a-battle-writes-a-fields-persistent-table) |
| Mint a brand-new battle **formula** (`script = {template/body}` → `Memoria.Scripts.<Mod>.dll`) — drain / %-max-HP / custom C#, no engine rebuild | ✓ | field.toml | [SCRIPTS_DLL](SCRIPTS_DLL.md) |
| Pair a **field effect** (`script.field`) so a scripted ability heals/cures out of combat too — same DLL, same scriptId | ✓ | field.toml | [SCRIPTS_DLL](SCRIPTS_DLL.md) |
| A custom **status** (a minted ailment with C# on the status lifecycle, e.g. an auto-revive) | ✓ | field.toml | [SCRIPTS_DLL](SCRIPTS_DLL.md#and-a-custom-status-behaviour-p7) |
| **`[difficulty]`** — declarative enemy scaling / flag-gated "hard mode" (HP/attack/magic, once per battle; players untouched) | ✓ | field.toml | [SCRIPTS_DLL](SCRIPTS_DLL.md) |
| **`[rebalance]`** — declarative HP-damage multiplier by side (player_damage / enemy_damage, flag-gateable) | ✓ | field.toml | [SCRIPTS_DLL](SCRIPTS_DLL.md) |
| **`[deathrules]`** — declarative game-over rules (once-per-battle second-wind revive — full Phoenix or short no-summon + `revive_hp`, chance, Eiko auto-revive removal, `on_defeat` warp-instead-of-game-over, flag-gateable) | ✓ | field.toml | [SCRIPTS_DLL](SCRIPTS_DLL.md) |
| **`[lowhp]`** — the LowHP threshold (when "HP is low" fires: yellow HP + the `LowHP` status; exact fraction, flag-gateable) | ✓ | field.toml | [SCRIPTS_DLL](SCRIPTS_DLL.md) |
| Battle-calc **telemetry** to a JSONL + balance report (`battle-telemetry`, dev tool) | ✓ | CLI only | [SCRIPTS_DLL](SCRIPTS_DLL.md) |
| Reshape a battle map in Blender (add-on Import/Export Battle Map) | ✓ | Blender add-on | [blender/README](../blender/README.md) |

## Custom 3D models

| Capability | | Where | Docs |
|---|---|---|---|
| Export any model + rig + textures + animations to glTF (`model-gltf`) or FBX (`model-export`) | ✓ | **Assets ▸ Models** (Export .glb…) · FBX: CLI | [CUSTOM_MODELS](CUSTOM_MODELS.md) |
| Blender mesh/texture editing → loose-FBX override, no DLL (`model-import`) | ✓ | Assets ▸ Models (Import model) | [CUSTOM_MODELS](CUSTOM_MODELS.md) |
| Mint a new additive model id ≥ 6000 (`model-mint`) — originals untouched | ✓ | Assets ▸ Models (Mint from model) | [CUSTOM_MODELS](CUSTOM_MODELS.md) |
| Build a creature from scratch: procedural mesh + rig → skinned FBX → a minted model | ✓ | CLI + Blender | [Tutorial 12](tutorials/12-creature-from-scratch.md) |
| Animation editing: keyframe-edit real clips in Blender, loose `.anim` overrides (`model-anim`) | ✓ | Assets ▸ Models (Dump editable clips…) | [ANIMATION_EDITING](ANIMATION_EDITING.md) |
| Custom-character animsets (`playable-anims`) | ✓ | Assets ▸ Models (Export donor .glb…, Route edited .glb…) | [CUSTOM_MODELS](CUSTOM_MODELS.md) |
| One-click add-on Import/Export FF9 Model | ✓ | Blender add-on | [blender/README](../blender/README.md) |
| **Summon transplants** (`[[summon]]`) — wear a stock summon's real bones/camera with your own model; `summon-export`/`summon-rig-ref`/`summon-import`/`summon-deploy` round-trip; hybrid (real motion, needs the custom engine) vs overlay (DLL-free, baked clips) lanes | ◐ *(experimental — the productized pipeline is offline-tested; the hand-built prototype it's built from is in-game proven)* | field.toml + CLI | [SUMMONS](SUMMONS.md) |
| **Summon recolour/reframe in place** (`summon-reskin` / `summon-rescore`) — CLUT-recolour a stock summon's creature *and* its own scenery, or reframe its camera's pose/focal distance, with durations and byte length untouched; stock bytes never edited, ships as a mod-folder override + revert script | ✓ *(cast-proven in-game on Bahamut ef227 — reframed, retimed, whole-set recoloured — and, after generalising past that one effect, on Phoenix ef211 and Madeen ef251)* | **Battles ▸ Summons** (recolour) · reframe: CLI only | [SUMMONS](SUMMONS.md) |
| **Summon retime in place** (`summon-retime`) — make one phase of a stock summon's cinematic longer or shorter; moves the effect program, the sequence, the camera's frame words and the text `Sequence.seq` together; ships as two overrides under one ledger and one revert | ◐ *(narrow: two phases of the 372 stock effects qualify. Bahamut ef227's entrance was cast in game at +48 and the kit rebuilds that container byte for byte; Ark ef381's one phase has an offline engine run and no cast)* | CLI only | [SUMMONS](SUMMONS.md) |
| **Summon texel repaint in place** (`summon-reskin export-art` + `[[reskin.texel]]`) — the second lever on the same verb: rewrites the texel INDICES (shape/edge/silhouette), not the palette; indexed-PNG paint workflow with a UV-coverage overlay, composes onto the CLUT lane in one container | ◐ *(creature texture pages — the one hazard-free texel class: offline-proven, indexed round trip byte-identical 93/93 across the corpus, a composed proof artifact gates clean end to end; in-game cast pending. Scenery pages are explicitly deferred, named W6b)* | CLI only | [SUMMONS](SUMMONS.md) |
| **View a stock summon's cast in Blender** (`summon-view`, or the Workspace's **Summons** tab ▸ *View in Blender*) — play a stock summon through your own install's effect plugin and export a `.glb` holding the game's own battle camera on every frame (15 per second) and the summoned creature, textured and skinned, on every frame the game drew it, and the effect's props placed where the game drew them, textured as the game drew them: each face's texture page, uv, colour and blend, the draw-by-draw fade, and a shape key per face that folds on screen (`--no-look` writes grey placeholders, `--no-props` leaves the props out); the add-on's *Import Cast* (0.9.36 or later for the textured props) plays it, switching a textured cast to the Raw view with its images Non-Color, as the game blends. View only (the kit's importers refuse it) and local only — derived from a stock summon, never commit or share it | ✓ *(the cast's left-right handedness confirmed against in-game stills; the textured props checked by eye against the game on Bahamut, Phoenix and Ramuh, before the fade and the fold; capturing needs Windows x64, the installed game and a measured build of its effect plugin, importing works on any OS; not in the cast yet: the particles, moving textures, the battle background, the party)* | Battles ▸ Summons | [SUMMONS](SUMMONS.md), [blender/README](../blender/README.md) |

## Overworld

Start in **Maps ▸ World**: its **Edit the map** cards place, carry and reshape land where you
click, and **Redraw world map** updates the in-game map picture. The commands that
write overworld mesh need the engine bundle's `s34` mesh-override patch, and a blank world needs
`s70`–`s75`; [ENGINE.md](ENGINE.md#installing-the-custom-engine) lists which commands those are.
The atlas/texture, encounter, environment, minimap and marker commands are stock-engine.

| Capability | | Where | Docs |
|---|---|---|---|
| Reshape walkable terrain (hill/crater/ridge/flatten) across blocks, seamlessly (`world-terrain`) | ✓ | Maps ▸ World (Reshape the ground) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Reclaim ocean as walkable land (`world-reclaim`); carry real coastlines (`world-coast`) | ✓ | CLI only | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Transplant a complete real island — land + beach + Wang'd ocean — to any cell, with 90° rotation + in-cell shift (`world-transplant`) | ✓ | Maps ▸ World (Carry a coast; Shape a coast morphs one in place) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Fuse placements into a continent from one layout toml (`world-fuse`), with per-placement shore tweaks — sink a bank (`bank_lower`) + mint a new real-scale beach on it (`virgin_mint`, `pins_from`) | ✓ | Maps ▸ World (Deploy a world layout…) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Synthesize graded open-ocean water (`world-water`) | ✓ | CLI only | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Synthesize a custom cliff island/landmass on open ocean (`world-island`) | ✓ | Maps ▸ World (Add an island) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Interior topography on a deployed island: carry a real forest canopy (`world-forest`), raise a real-language grass hill (`world-hill`), carry a real rock massif with its object-aperture plugs (`world-mountain`) | ✓ | Maps ▸ World (Add forest, Add a hill, Add mountain) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| A whole landmass in one step: an island with its relief, from a catalog of prefabs (`world-prefab`) | ✓ | Maps ▸ World (Add a prefab) | [OVERWORLD_RECIPES](OVERWORLD_RECIPES.md#a-whole-landmass-in-one-command-prefabs) |
| Carry a real river onto open ocean, or move it (`world-river`) | ✓ | Maps ▸ World (Move the river) | [OVERWORLD_RECIPES](OVERWORLD_RECIPES.md#a-real-river-on-a-new-island) |
| Sink a real island into open water (`world-sink`) | ✓ | Maps ▸ World (Sink an island) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md#world-sink--turn-a-real-island-into-open-water) |
| A blank world of your own: a third overworld of open sea for land you make (`world-blank`; engine `s70`–`s75`) | ✓ | Maps ▸ World (Start a blank world in …) | [OVERWORLD_RECIPES](OVERWORLD_RECIPES.md#a-blank-world-of-your-own) |
| An enterable place from three facts — where, which field, its name — with the game's own approach nameplate (`world-landmark`) | ✓ | Maps ▸ World (Add a landmark) | [OVERWORLD_RECIPES](OVERWORLD_RECIPES.md#an-enterable-place-a-town-a-tower-a-cave-mouth) |
| Mirror custom overworld land into the disc-4 asset tree (`world-mirror`) — run after any custom-ocean deploy | ✓ | CLI only | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Author a custom overworld entrance — trigger + tiles + optional Blender building (`world-entrance`) | ✓ | CLI only | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Draw your land onto the in-game world map picture (`world-minimap`) | ✓ | Maps ▸ World (Redraw world map) | [OVERWORLD_RECIPES](OVERWORLD_RECIPES.md) |
| Overworld encounters: re-table monsters (`world-encounters`), retune the rate (`world-encounter-frequency`), retune the Ragtime Mouse (`world-encounter-rate`) | ✓ | CLI only | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |
| Random battles on land you made: a region's own fights or battles you pick, and how often (`world-fights`; custom engine, patch s176) | ✓ | Maps ▸ World (Set the fights) | [OVERWORLD_RECIPES](OVERWORLD_RECIPES.md#random-battles-on-land-you-made) |
| How each vehicle handles on the world map: speed, turning, climb, random battles, the ground it goes on, its music (`world-handling`) | ✓ | Maps ▸ World (Vehicle handling…) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md#world-handling--how-each-vehicle-handles-stock-memoria-no-relaunch) |
| A boat of your own: boarded with Confirm, landed the game's way, waiting where it is left (`world-boat`) | ✓ | Maps ▸ World (Add a boat) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md#world-boat--a-boat-of-your-own-stock-memoria) |
| Your boat in a hull of your own shape, minted from the Narciss and edited in Blender (`world-boat --model`) | ✓ | Maps ▸ World (Add a boat ▸ Hull) | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md#world-boat--a-boat-of-your-own-stock-memoria) |
| Atlas texturing: extract / catalog / reskin / add tiles (`world-atlas-reskin`); minimap marker renames | ✓ | CLI only | [OVERWORLD_ENGINE](OVERWORLD_ENGINE.md) |

## Multiplayer (experimental)

Two-player co-op ("ghost sync"): each player sees the other walk a shared field in real time, and
the host can grant the guest party slots to command in battle plus a "visitor mode" that dresses the
ghost as a real party member and follows the host between screens. Requires the Dream World IX
custom engine's netsync patch suite ([ENGINE.md](ENGINE.md)), shipped in the pre-built
engine bundle. Every save stays each player's own. The wire protocol still changes from release to
release — both machines must run the same bundle version. Start with
[Tutorial 17](tutorials/17-coop.md).

| Capability | | Where | Docs |
|---|---|---|---|
| Point-and-click host/join + the Play-style panel for everything below | ✓ | **Play ▸ Co-op** | [Tutorial 17](tutorials/17-coop.md) |
| One-command session setup — room deploy + config + session code + TLS bridge (`coop host`, `coop join ff9-XXXX`) | ✓ | Play ▸ Co-op (Start hosting, Join game) | [Tutorial 17](tutorials/17-coop.md#2-host-start-a-session) |
| Internet play through a public rendezvous relay (random private session codes), or direct LAN (`coop host --lan`) | ✓ | Play ▸ Co-op (How do you connect?) | [Tutorial 17](tutorials/17-coop.md#same-home-network-instead-of-the-internet) |
| Battle co-op — guest spectates, or commands granted party slots with the full menu set (`--guest-slots`, `--guest-wait`) | ✓ | Play ▸ Co-op (Your friend in your battles) | [Tutorial 17](tutorials/17-coop.md) |
| Visitor mode — the ghost dresses as a party member, follow-host auto-warp + encounter pause (`--ghost-as`, `--follow-host`) | ✓ | Play ▸ Co-op (They appear as) | [Tutorial 17](tutorials/17-coop.md) |
| World-map co-op — on the early world maps of disc 1 the guest walks its own copy beside the host; elsewhere the host drives | ✓ | Play ▸ Co-op | [Tutorial 17](tutorials/17-coop.md#3-guest-join) |
| The battle diorama — a following guest's screen boots the host's battles live, render-only (s40/s41 engine) | ✓ | Play ▸ Co-op | [Tutorial 17](tutorials/17-coop.md) |
| Co-op field vocabulary (`[[coop]]`) — two-plate gates, zone gathers, held-plate doors, fail-safe vanilla | ✓ | field.toml | [FORMAT](FORMAT.md) |
| Print the current co-op config in human terms (`coop show`); hot-reload — a running game applies changes in seconds | ✓ | Play ▸ Co-op (Apply now) · `coop show`: CLI | [CLI.md](CLI.md) |

## Audio & video

| Capability | | Where | Docs |
|---|---|---|---|
| Custom music and sound effects: replace or mint an Ogg Vorbis track, looping — DLL-free (`audio-import`) | ✓ | **Assets ▸ Sounds** (Replace with my audio…) · minting a new id: CLI | [FORMAT `[music]`](FORMAT.md#music-optional), [S5](tutorials/s5-cutscene-and-music.md) |
| Browse, play, name and export every sound in the install (`audio-export`) | ✓ | Assets ▸ Sounds | [CLI.md](CLI.md) |
| Per-encounter battle BGM (`[[battle_bgm]]`) | ✓ | field.toml | [FORMAT](FORMAT.md#battle_bgm-optional-array-of-tables) |

## Save & story-state tooling

| Capability | | Where | Docs |
|---|---|---|---|
| Decode / diff a save's story state (`flags-inspect`, `flags-diff`); story-flag registry (`flags`) | ✓ | **Play ▸ Story State** · registry: CLI | [GLOBAL_RESOURCES](GLOBAL_RESOURCES.md) |
| Write story state (`save-edit`) — scenario + flags | ✓ | Play ▸ Story State | [GLOBAL_RESOURCES](GLOBAL_RESOURCES.md) |
| Items / equipment / gil / stats / AP read + write (`items-inspect`, `items-set-*`) | ✓ | **Play ▸ Item & Equip** | [CLI.md](CLI.md) |
| The in-game Journal (preview): a 100%-completion checklist on the main menu — engine `s81`/`s82`, off until `[Journal] Enabled = 1`; `journal` reads the same state from a save | ✓ | in game (engine bundle) · `journal`: CLI | [ENGINE](ENGINE.md#forked-fields--the-fidelity-patch-set), [CLI.md](CLI.md) |

## Front-ends

| Tool | What | Docs |
|---|---|---|
| **Workspace** (PySide6) — the main way in | One window: journey ▸ campaign ▸ field ▸ object tree; tabs grouped Fields (Editor / Behavior / Cutscene / Import / Trace) · Maps (Map / Screenplay / Floorplan / World) · Battles (Battle / Summons) · Assets (Models / Sounds) · Play (Build & Deploy / Story State / Item & Equip / Co-op); Info Hub library; Ctrl-K palette; Setup & health; F9 deploy; field-art + 3D-model thumbnails; themes + update check | [SETUP §4](../../SETUP.md#4-a-tour-of-the-workspace) |
| **Blender add-on** | Camera posing, walkmesh modeling, markers, field import, battle-map + model round-trips | [blender/README](../blender/README.md) |
| **Form editor** (`ff9mapkit edit`) | Field logic in forms — stdlib Tkinter, no PySide6 needed | [CLI.md](CLI.md) |
| **Command line** (advanced) | 155 commands across the families above — for scripting and expert use | [CLI.md](CLI.md) |
| **Two-file split** | Blender owns *where* (`scene.toml`), the logic file owns *what* (`field.toml`); merged at build | [FORMAT](FORMAT.md) |

## Validation

- **Byte-exact codecs** — `.eb` script, `.bgi` walkmesh, `.bgx`/`.bgs` scene, `.mes` text all
  round-trip real game data byte-for-byte; building the worked examples reproduces
  in-game-verified assets exactly.
- **Offline golden-master suite** — the kit's tests + the Blender add-on suite; correctness is
  provable without launching the game.
- **Grounded in source** — opcode tables and camera/projection math are baked from the Memoria
  engine source; the `.eb` and scene formats were reverse-engineered and byte-verified.

## Out of scope

- **Painting background art / battle-map textures** — the kit produces pixel-accurate guides and
  forks real geometry; the painting itself is a manual art step.
- **Fully arbitrary battle cameras from absolute coordinates** — the closed
  `FF9SpecialEffectPlugin.dll` hides the world scale, so authored sweeps are expressed as
  offsets/zoom around the donor's proven framing (multi-segment crane/orbit openings ARE
  authorable; a from-nothing world-unit pose is not).
- **Running the game** — final visual alignment and behavior are verified by manual playtesting.
- **Shipping Square Enix game data** — game-derived assets are regenerated from the local install
  ([PROVENANCE.md](PROVENANCE.md)).

Platform: developed and verified on **Windows** (path/launcher resolution assumes a Windows FF9
install).
