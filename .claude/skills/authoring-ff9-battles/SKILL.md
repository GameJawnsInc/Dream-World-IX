---
name: authoring-ff9-battles
description: Author custom FF9 battle content, zero DLL rebuild. Use for `battle-import`/`build`/`scene`/`list` (3D battle backgrounds -- reskin, loose-FBX, net-new scene, original `BBG_B###`), `battle-actions`/`ai`/`seq`/`patch`/`telemetry` (enemy+player tuning, AI `B_MEMBER` selectors, raw17 `btlseq` choreography, palette-swap enemies), CUSTOM SUMMONS/eidolons and their VFX (`summon-export`/`summon-rig-ref`/`summon-import`/`summon-deploy`/`summon-seq-lint`, `summon-view` -- watch a stock cast in Blender, the game's own camera, the creature and the textured props where they were drawn (`--no-look` grey props), `summon-reskin`/`summon-rescore` -- recolour or reframe a STOCK summon IN PLACE incl. `summon-rescore read`, the `[[summon]]` block, `.seq`/SFXRework casts, the s58 hybrid drive), battle LOCATIONS (`encounters` -- what is fought where, where a monster appears; `battle.locate`), or the `field.toml` blocks `[difficulty]`/`[rebalance]`/`[deathrules]` and `script`/`script.field`/`status` (the mod Scripts-DLL + Overload one-hub -- engine battle formulas). Also for a 9999 damage cap, a silently-dropped `.seq` op, or `[scene.ledger]` (a battle RECORDS the fight -- killer, hits, outcome -- into a field's persistent table). BattlePatch/DictionaryPatch/Scripts-DLL changes need a RELAUNCH. For a playable character's ability KIT see `creating-ff9-characters`.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Authoring FF9 Battles

Every battle tier is DLL-free (no `Assembly-CSharp.dll` rebuild): backgrounds, stat/AI/choreography tuning, and encounter wiring are data patches on stock Memoria; a genuinely NEW engine formula lives in a separate mod `Memoria.Scripts.<Mod>.dll` compiled at deploy against the installed engine. A `BattlePatch.txt` / DictionaryPatch / Scripts-DLL change needs a game RELAUNCH (not hot-reloadable -- relaunch). The honest gap map + lever catalog: `ff9mapkit/docs/BATTLE_DESIGN.md`.

## The 4-channel model

Which file for which change — the channels do NOT share a format or merge mode:

1. **Per-enemy stats/affinities/rewards** = per-scene BINARY `dbfile0000.raw16` (`[scene]`/`[[scene.enemy]]` byte-patch, or `BattlePatch.txt` by name — the campaign-wide lever).
2. **Shared player abilities / statuses / growth** = `Data/Battle/*.csv` + `Data/Characters/*.csv` deltas (`[[battle_action]]`, `[[status]]`, `[[character]]`, ...).
3. **Enemy AI** = per-scene `EVT_BATTLE_*.eb` (the SAME `.eb` container + interpreter as field scripts).
4. **Encounter wiring** = per-field-script `SetRandomBattles` (`[encounter]` in field.toml) — not a global formation table.

Detail → `references/battle-tuning.md`.

## Backgrounds: the four tiers

Reskin (drop PNGs) / loose-FBX geometry swap / net-new scene mint (`BattleScene <ID> <NAME> <BBG>` DictionaryPatch + 4 mod assets — the `.mes` is LOAD-BEARING, missing = NRE, empty battle) / wholly original `BBG_B###` number (>177, static `.inb` is safe). CLI: `battle-import` → `battle-build` → `tools/deploy_battle.py` (reversible). If you mint a BG-borrow trigger FIELD for testing, its FieldScene `<area>` must be `>= 10` (single-digit areas black-screen — a FieldScene rule, see the `authoring-ff9-scenes` skill and [[project-ff9-bg-borrow-solution]]). Detail + camera authoring → `references/battle-backgrounds.md`.

**A battle that a campaign's room starts belongs in that campaign**: `add-battle <campaign.toml> --fork-scene EF_R007 --name
MOTH` copies one of the game's with a free number and map, `add-battle <campaign.toml> <battle.toml>` takes in an existing
one, and the campaign then builds, checks, deploys and packs it (`ff9mapkit/docs/CAMPAIGN_IMPORT.md`, section 3.4).
`battle-deploy` is for trying one alone; it finds the campaign's folder by itself. `fetch-assets` makes the files from the
game again out of `source_map` / `source_scene`. In a map with a new number, water and sky stand still (static INB).

## Tuning: stats / AI / btlseq

- **Stats:** `battle-scene <donor>` inspects a scene; `[scene]`/`[[scene.enemy]]` (raw16) + `[[battle_enemy]]`/`[[battle_attack]]` (BattlePatch by name) cover ~all per-enemy levers; `battle-actions` lists the player-side Actions.csv.
- **AI:** `battle-ai <scene>` disassembles; read a unit's own stats with `B_MEMBER(N)` — **(36)=cur.hp, (35)=max.hp** (NOT `B_CURHP`/`B_MAXHP`, which are party-slot reads). Boss AI gates on absolute HP — retuning `hp` can strand a phase threshold; patch constants via `[[scene.ai_patch]]` or use `[[scene.ai_phase]]` (relative `cur < max/N`).
- **The fight ledger:** `[scene.ledger]` (`declared_in` a field.toml + `table`, rows `on = init|reaction|dying`, `slot`, `cell`/`flag`, `set`/`add`) writes a field's `persist = true` table from the enemy AI -- tag 5 is the ATB turn, tag 7 the post-hit Reaction, tag 9 Dying needs `die_atk`. Reference: BATTLE_DESIGN.md § (b′); in-game record `studies/fight-ledger/PLAN.md`.
- **Choreography:** `battle-seq <scene>` reads the raw17 `btlseq` body; `[[scene.seq_patch]]`/`seq_replace`/`seq_insert` edit it. The sequence interpreter ticks **~15 fps** — calibrate `Wait`/`Move` frames.

Detail + the B_MEMBER selector map → `references/battle-tuning.md`.

## Palette-swap enemies

`[[scene.enemy]] skin = { id = <mint>, hue = N }` (or `tint`/`textures`; optional `from`) mints a recolored variant model — a battle enemy's `Geo@30` takes a MINTED model id (i16, cap 32767). The variant keeps its OWN skeleton + Mot clips (no attack-retarget quirk). Needs a relaunch (DictionaryPatch `3DModel` line). → memory `[[project-ff9-battle-tuning]]`.

## Custom summons / eidolons (`[[summon]]`)

A `[[summon]]` block wears a stock summon's real cast — live bones, native camera, damage timing — with YOUR model. Two lanes: **hybrid** (default, the proven ceiling — the s58 `SfxHybridDrive` engine feature poses your skinned model from the running native skeleton) and **overlay** (stock Memoria, DLL-free — the FileList/`.sfxmodel`/`.anim` route). Five verbs ship: `summon-export` (a stock creature → a Blender `.glb`), `summon-rig-ref` (the bare `bone000..092` rig to skin onto), `summon-import` (package + mint + deploy your retargeted model), `summon-deploy` (deploy the transplant assets), `summon-seq-lint` (THE SILENT-SKIP GUARD — the engine drops an unknown `.seq` op or arg key with no log at all).

**Watching a stock cast:** `summon-view make|capture|export --ef N` captures a stock summon through the user's OWN effect plugin (Windows x64 + install + a measured plugin build; the Blender import runs on any OS) into `ef###_r0_player_cast.glb` + `.view.json` -- the game's battle camera every frame (15 fps), the creature where the plugin drew it, handedness confirmed, and the PROPS placed per draw under `ff9_cast_props`, one node per track, TEXTURED by default (R5c: each face's modal page/CLUT/uv, stored colour and Memoria's DRAWN blend class off the exact packets, the per-draw fade `props.look.fade` keyed as `ff9_fade`, `fold_q<face>` shape keys; a look cast imports Raw + Non-Color with add-on 0.9.36; `--no-look` writes R5b's grey placeholders byte for byte, `--no-props` leaves the props out; disclosures in the `.view.json` `props` block). VIEW ONLY (the kit's importers refuse it); per-user folder `%LOCALAPPDATA%\ff9mapkit\summon-view\ef###_r0_player\` unless `--out`. The Workspace Summons tab's View in Blender card runs `make` through `run_job`.

**Do not fight the fences — they are deliberate, and enforced in code.** `summon-export`/`summon-rig-ref`/`summon-view` output is LOCAL-ONLY by design (refused inside the repo, a mod folder, or the FF9 install; there is no `--force` — a stock export is Square-Enix content). `summon-deploy` only STAGES the `[SfxHybrid]` ini text; **`--arm` is confirm-first** — it backs `Memoria.ini` up, string-probes the deployed `Assembly-CSharp.dll` for `SfxHybridDrive`, and REFUSES on stock Memoria. Ask the human before arming.

Canonical procedure (schema, both lanes, the recipe, `[summon.staging]` curves, relaunch-vs-recast, arming, the design-risk flag) → **`ff9mapkit/docs/SUMMONS.md`**, plus `ff9mapkit/docs/FORMAT.md` (`[[summon]]` keys) and `ff9mapkit/docs/tutorials/11-summon-transplant.md`. The research arc + its laws → memory `[[project-ff9-custom-summons]]` and `studies/custom-summons/`; `summon-view`'s record → `studies/summon-viewing-export/PLAN.md`. Route there; do not re-derive it here.

## Battle locations (`encounters`)

`encounters` answers "what is fought in this real place" and "where does this monster appear" — it joins the field-`.eb` encounter census to region arcs and real monster/attack names (`ff9mapkit/ff9mapkit/battle/locate.py`, the `battle.locate` module that also enriches `battle-scene` and the Workspace battledoc). `encounters <query>` auto-detects place / monster / `BSC_` scene (force an axis with `--monster`/`--place`); `--scene ID|NAME` = one scene's full detail; `--unresolved` = the honest coverage gaps. Distinct from `scenes` (a bare id/name catalog, no place or monster join) and `world-encounters` (the OVERWORLD terrain table only). The cold name scan is expensive and caches — `--no-names` skips it. → memory `[[project-ff9-battle-locations]]`.

## Scripts-DLL surfaces

Three compile-at-deploy plugin surfaces in ONE mod DLL, no engine rebuild (relaunch to load): battle FORMULAS `script = { template/body }` → `[BattleScript(id>=256)]`; paired FIELD effects `script.field` → `[FieldAbilityScript]` (same scriptId, works in AND out of combat); STATUS behaviours `status = [{ template/body }]` → `[StatusScript]` (CustomStatus 33-63) + a minted StatusData row + `BuffIcon` panel icon + `over_model` on-model visual. Canonical doc: `ff9mapkit/docs/SCRIPTS_DLL.md`. Detail → `references/scripts-dll-overload.md`.

## Overload one-hub

From memory [[project-ff9-overload-hooks]], verbatim: "the engine registers 1 IOverload\* implementer per interface per DLL, last-wins → the kit emits a single regenerated hub; features = plain static classes, mutators-before-observers, a collision gate, GENERIC deploy stickiness". "THE GRANULARITY LAW: a flag-gated Overload feature's toggle latency = its hook's fire cadence." Returning hooks (`OnGameOver`) are SINGLE-OWNER with fail-safe = vanilla. Laws quoted in full → `references/scripts-dll-overload.md`.

## [difficulty] / [rebalance] / [deathrules]

- `[difficulty]` — flag-gateable enemy HP/attack/magic scaling (`OnBattleInit`; flag bites per-BATTLE).
- `[rebalance]` — `player_damage`/`enemy_damage` HP-damage multiplier (`OnDamageFinalChanges`; flag bites per-HIT — the only way to scale what the PARTY deals). Damage past 9999 needs `Memoria.ini [Battle] BreakDamageLimit = 1` (the hook fires pre-cap; the engine clamps right after).
- `[deathrules]` — once-per-battle second-wind revive / `chance` / Eiko-removal on the `OnGameOver` verdict; flag clear = fully vanilla.

All three in-game proven 2026-07-11. → `references/scripts-dll-overload.md`.

## Telemetry & gotchas

- `battle-telemetry <mod> | --off | --report | --clear` — logs every calc to a JSONL; `--report` = per-ability balance stats. Telemetry IS the verification oracle for `[difficulty]`/`[rebalance]` (byte-exact scaled numbers).
- `BattlePatch Music:` = the akao **song-play id** (0 = Battle Theme), NOT a file number.
- BattlePatch / DictionaryPatch / Scripts-DLL changes need a RELAUNCH; ~ → Reload does not re-read them. Fully QUIT FF9 before a redeploy that touches the DLL (the running process memory-maps it — the title screen still holds it).
- FieldScene + BattleScene share the GLOBAL `EventDB[id]` — ids must be distinct across both, and across stacked mod folders.

## Boundary

This skill owns ENGINE formulas (`[BattleScript]`), battle backgrounds/tuning/AI/choreography, and `[difficulty]`/`[rebalance]`/`[deathrules]`. A playable character's `[[playable]]` ability KIT (CharacterPresetId, minted commands, custom active abilities, statuses attached to a character's spells, portraits, battle models/animsets) belongs to `creating-ff9-characters`.

How many fights a new zone needs, where its bosses and saves stand, and how its numbers are agreed: `planning-ff9-zones` (references/fights-and-rests.md); the tool is `ff9mapkit battle-sim` (`ff9mapkit/docs/BATTLE_SIM.md`).

## Additional resources

- Docs (Layer 3): `ff9mapkit/docs/BATTLE_DESIGN.md` (lever map, formats, roadmap), `ff9mapkit/docs/SCRIPTS_DLL.md` (formulas, Overload, toolchain, troubleshooting), `ff9mapkit/docs/SUMMONS.md` (the `[[summon]]` transplant procedure — the canonical summon page).
- Memory recipes (Layer 2, read on demand): [[project-ff9-battle-backgrounds]], [[project-ff9-battle-tuning]], [[project-ff9-battle-ai-members]], [[project-ff9-scripts-dll]], [[project-ff9-overload-hooks]], [[project-ff9-custom-summons]], [[project-ff9-battle-locations]].
