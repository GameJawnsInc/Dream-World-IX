# Command-line reference (advanced)

Everything in Dream World IX can be done from the **Workspace** — the desktop app the
[setup guide](../../SETUP.md) and the [tutorials](tutorials/README.md) are written around. This page
is for experts who would rather script it: the `ff9mapkit` command line runs the same engine the
Workspace does (every Workspace action streams its command into the Output console — see
[C4 — The GUI ↔ CLI bridge](tutorials/c4-gui-cli-bridge.md)), and it adds a few deep verbs the
Workspace has no button for yet.

Commands are written for **Windows PowerShell**; bash differs only in how environment variables
are set. The CLI-first tutorial track starts at [C1](tutorials/c1-cli-fork-edit-deploy.md).

## Install for command-line use

The Windows installer already puts `ff9mapkit` on `PATH` next to the Workspace launcher. Without it:

- **PyPI:** `pip install "ff9mapkit[gui,assets,save]"` (pick the extras needed; **Python ≥ 3.11**,
  the kit uses stdlib `tomllib`).
- **Source checkout:** see [Install from source](#install-from-source) below.


Optional extras:

| Extra | Installs | Unlocks |
|---|---|---|
| `assets` | `UnityPy` | Everything that reads FF9's `p0data*.bin` bundles: `extract-templates`, the `import`/fork family, `list-fields`, `battle-import`, `model-*`, `world-*` extraction, `sps`. |
| `gui` | `PySide6-Essentials ≥ 6.5` | The desktop Workspace (`ff9mapkit-workspace`, or `apps/ff9_workspace.pyw` from a checkout). Essentials (not the full meta-package) keeps the LGPLv3 path clean. |
| `save` | `pycryptodome ≥ 3.10` | `save-edit` and the save-editing family (FF9's AES-encrypted saves). Imported lazily. |
| `dev` | `pytest`, `pytest-xdist` | The offline test suite (`py -m pytest -n 6`). |


## Setup by hand

**`ff9mapkit setup`** does all of this in one shot — it is what the installer and the Workspace's
**Setup & Health ▸ Run setup** run. It auto-detects the FF9 install, persists it in
`~/.ff9mapkit.toml`, runs `extract-templates`, and reports the Memoria engine status. If the
install isn't auto-found, pass the global game flag *before* the subcommand:
`ff9mapkit --game "<path>" setup`. Add `--install-engine <dwix-custom-memoria.zip>` to also
install the engine bundle (with DLL backups). The manual steps are:

### Install from source

The install must run **from the package directory** (`ff9mapkit/`, where `pyproject.toml` lives),
not the repo root:

```powershell
cd ff9mapkit
pip install -e ".[assets]"
# …or with more extras:
pip install -e ".[dev,save,gui,assets]"
```

This registers a console script, so `ff9mapkit <cmd>` works anywhere. If it isn't on PATH,
**`py -m ff9mapkit <cmd>` is identical** and is the safer form when several Pythons are installed
(run it from the package directory so the local checkout shadows any other install).

### Point the kit at the FF9 install

Resolution order: **`--game` flag → `$FF9_GAME_PATH` → `~/.ff9mapkit.toml` → auto-detect**.
Auto-detect reads the Steam and GOG registry keys, scans Steam `libraryfolders.vdf`, then falls
back to common locations (`Program Files (x86)\Steam\...`, `D:\SteamLibrary\...`, `C:\GOG Games`,
GOG Galaxy). A default-location install is found without configuration.

To set it explicitly (PowerShell — `$env:`, **not** bash `export`):

```powershell
# this session only:
$env:FF9_GAME_PATH = "C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX"

# persist for future sessions (user-scoped):
[Environment]::SetEnvironmentVariable("FF9_GAME_PATH",
  "C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX", "User")
```

Or persist it in `C:\Users\<you>\.ff9mapkit.toml`:

```toml
game_path = "C:/Program Files (x86)/Steam/steamapps/common/FINAL FANTASY IX"
```

### Regenerate base assets from the install

The repo ships **no Square-Enix bytes**. The base assets a build starts from — the blank field,
the exit-region template, test fixtures — are *derived* from FF9's own data via copy/insert
patches + a SHA-256 manifest. `extract-templates` reads the install, applies the patches, and verifies
every output:

```powershell
py -m ff9mapkit extract-templates
# → "OK -- <N> assets regenerated + verified against the manifest."
```

Run **once per checkout** (the extracted files are gitignored, so each new checkout or worktree
needs its own run). Until it runs, byte-level commands raise a "run extract-templates" message
and the byte-level tests skip. If the kit's own data folder is read-only, point
`$env:FF9MAPKIT_DATA` at a writable folder (an installed kit already uses a per-user folder).

### Verify

```powershell
py -m ff9mapkit doctor
```

Prints the kit version, UnityPy presence, the resolved game install (launcher + StreamingAssets),
the mod root + `DictionaryPatch.txt`, and `templates : extracted`. If templates report
`NOT extracted`, re-run *Regenerate base assets* above. `doctor` exits non-zero if the game path can't be resolved
(`ff9mapkit --game <path> doctor` overrides). The Workspace GUI surfaces the same checks in its
Setup & Health dialog.

### Run the test suite

```powershell
pip install -e ".[dev]"
py -m pytest -n 6        # the offline golden-master suite
```

## The dev loop from a terminal

The Workspace's **Play ▸ Build & Deploy** + **F9** is this loop with buttons. From a terminal:

```powershell
ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply   # sandbox a field.toml at a scratch id
# in-game: ~ → Go → Reload field   (or Warp to field → <id>)
```

`deploy --id` merges the one field into a shared mod folder (`--mod-folder`, else `$FF9_MOD_FOLDER`,
else `.ff9deploy.toml`, else the one the game already shows this room from, else `FF9CustomMap`) and
leaves every other field there registered. Without
`--apply` it prints the plan. It deploys under a test name (`TEST<id>`, `TESTROOM` at 4003) unless
you pass `--name`; `--text-block` sets the dialogue block (an in-place fork keeps its donor's). A
repo checkout also has `py tools\deploy_field.py <field> --id N`: the same deploy, applied at once
(no `--apply`), and without `--id` it falls back to the id the checkout's `.ff9deploy.toml` pins,
else 4003.

Always pass `--id`: the repo script without it lands in the shared default test slot. A relaunch is
only needed for: the first deploy into a mod folder or of a new id, a `BattlePatch.txt` change, start-state
CSVs / `TextPatch.txt`, or an engine DLL change. Each deploy writes `revert_deploy_<id>.py`, which undoes
it, and a redeploy of the same id runs that script first. The script goes in `tools\scroll_out\`
on a checkout and in the per-user cache on an installed copy; the deploy prints its path. Slots,
reverts and mod-folder resolution in depth: [C3 — Deploy automation](tutorials/c3-deploy-automation.md).

Campaigns/journeys: `ff9mapkit deploy-campaign` / `deploy-journey` are dry-run by default (`--apply`
to write); `ff9mapkit newgame` writes immediately (`--dry-run` to preview).

### The mod list

The game loads only the mod folders that `Memoria.ini` names under `[Mod] FolderNames`, and asks the first
one first. `deploy`, `deploy-campaign`, `deploy-journey` and `battle-deploy` switch the folder they deploy
into on there:

- one that is not in the list yet goes to the top, so that the game shows what you just deployed;
- one that you switched off in the launcher comes back to its old place;
- one that is on stays where it is.

A hub's folders always go to the top, the hub's first. The rest of the list stays as it is, and the old
`Memoria.ini` is kept beside the deploy's other backups. The undo of the deploy takes all of that back, but a
folder stays in the list while another deploy still has something in it.

The game reads the list only when it starts, so relaunch once. If the Memoria launcher is open, the deploy
says so: close it and start it again, because it would write its own old list back.

`--no-mod-list` leaves `Memoria.ini` alone. The deploy then ends with what to do by hand.

### Without the repo

`ff9mapkit deploy <field.toml> --apply` installs one field into a mod folder of its own. By hand it is
`ff9mapkit build … --mod-name MyMod`, then copy the folder into the game install, add its name to
`Memoria.ini [Mod] FolderNames` **and** `Priorities` (same order: the Memoria Launcher makes the first out of
the second each time it starts, so an edit to `FolderNames` alone is lost), and launch.

## Command reference


155 subcommands, invoked as `ff9mapkit <cmd>` (or `py -m ff9mapkit <cmd>` from a source checkout).
Global flags — `--game <path>`, `--mod-folder <name>`, `--version` — go **before** the subcommand
(`ff9mapkit --game <path> doctor`). A verb that has its own `--mod-folder` also takes it after the
verb, and that one wins. Commands that read FF9's asset bundles need the `assets`
extra (UnityPy).

**Setup / doctor**

| command | what it does |
|---|---|
| `setup` | One-shot: find the FF9 install, remember it, extract base assets, report Memoria status (`--install-engine ZIP`, `--force`, `--no-extract`). |
| `doctor` | Resolve paths + sanity-check the install (game/mod paths, templates extracted). |
| `extract-templates` | Regenerate base assets from the local install (`--no-fixtures` = templates only). |

**Author a field**

| command | what it does |
|---|---|
| `new <name>` | Scaffold a field project (`--area` 10–99, default 11; `--id`, `--pitch`). |
| `guide` | Author a camera + emit a paint guide (`--pitch/--distance/--fov`, `--png`, `--template`). |
| `paint-template` | Project a field.toml's floor + content onto per-layer trace-over PNGs + a legend. |
| `camera <bgx>` | Inspect / regenerate a `.bgx` camera (`--regen OUT.bgx`). |
| `walkmesh <obj\|fix\|verify>` | Convert `.obj`→`.bgi`, rebuild neighbor links, or run checks. |
| `edit [field]` | Open the form-based logic editor. |
| `disasm <eb>` | Disassemble a `.eb` field script (`-e N`, `-a`). |

**Build & ship**

| command | what it does |
|---|---|
| `build <field…>` | Compile project(s) into a Memoria mod (`--out`, `--mod-name`, `--author`). |
| `lint <field>` | Every offline validator in one pass (schema, flags, geometry, layers, camera). |
| `pack <mod>` | Zip a built mod for distribution (`--out`, `--name`). `--moguri both` makes one zip for players with Moguri Mod and one for players without, which a mod with forked rooms needs. It stops when rooms or stories have other numbers than in the last zip beside `--out`, because your players' saves would not fit; `--reflow-flags` packs all the same. |
| `deploy <field>` | Install one field reversibly (dry-run by default; `--apply`). Without `--id`: into a dedicated `FF9CustomMap-<name>` folder it owns, with name/id-collision checks. With `--id N`: merged at id N into a shared folder (`--mod-folder`, `--name`, `--text-block`), the slot's earlier deploy undone first, and `revert_deploy_<N>.py` written. A room of a campaign or a story that is in the game goes with its own `--id` and `--name` into the folder the game has it in. |
| `export-art [target]` | Assemble a field's background PNGs offline (`--all`, `--composite`). |
| `repaint-native <fork>` | Unpack a native fork's atlas into repaintable layers; `--pack` re-packs seamlessly. |

**Fork / import real fields**

| command | what it does |
|---|---|
| `import <field>` | Fork a real field (`--editable` / `--native` / `--verbatim`, `--swap-player`, `--dialogue`, `--carry-text`, `--id` def: the next free id from 4100). |
| `import-all` | Bulk-import a foldered, Blender-ready archive — whole game / `--pattern` zone (`--editable`). |
| `import-chain <seed>` | Fork a connected region into a campaign (`--zones`, `--whole-zone`, `--ids <ranges>`, `--verbatim`, `--id-base`, `--out`). `--story-name` and `--scenario` write the card of a story that starts there. |
| `fork-report <field>` | Preview a fork's fidelity offline (`--explain` decodes NPC talk routines). |
| `story-trace <run…>` | Read the engine's story-write trace (`story.jsonl`, harness + s88): join each write to its instruction, or `--fork` runs to diff stock vs fork (`--strict`). |
| `list-fields [pat]` | List real fields available to import (`--players`, `--non-zidane`). |
| `find-field <q>` | Resolve a field id / name / FBG substring. |
| `find-rooms` | Sweep all fields for the best swap/demo test rooms. |
| `logic-map <field>` | Read-only legible map of a real field's whole `.eb` (entries, call graph, effects). |
| `lint-eb <field>` | Structurally lint a `.eb` — the offline soundness check for verbatim edits. |
| `extract-field <ids…>` | Cache a real field's camera+walkmesh in the workspace cache. |
| `chocobo-export <forest>` | Export a Chocobo Hot & Cold forest's dig prize pool + timer as an editable `[chocobo]` block. |

**Campaigns and hubs**

| command | what it does |
|---|---|
| `new-campaign <dir>` / `add-field <camp>` | Create an empty campaign / add a member: a blank room (`--name`), a fork of a real field (`--source`), or a field you already made, at its own id (`--existing <field.toml>`). |
| `add-battle <camp> [battle.toml]` | Give a campaign a battle of its own, so that it is built, checked, installed and packed with its rooms: one you made, or a copy of one of the game's to change (`--fork-scene EF_R007 --name MOTH`). |
| `build-all <camp>` / `lint-campaign <camp>` | Compile / check a `campaign.toml` and its rooms. `lint-campaign` checks each room as the build does and follows the doors in the rooms' own files. `build-all --newgame` also writes the New Game entry into the output folder, so a zip of it starts New Game in the campaign. |
| `reid <camp> --id-base N` | Move a campaign's field ids (manifest, every member, every door) and the numbers of its own battles in one verified transaction. `--map OLD=NEW` moves one room or battle. Dry-run unless `--apply`. |
| `new-hub <dir>` | Make a hub for your stories: a `journeys.toml` with a row for each `--story FOLDER`, and the room they start from and lead back to (`--name`, `--borrow-bg PICTURE`). Its field id follows from the name, unless you give one with `--id`. `<dir>` is the folder that holds your campaigns' folders. |
| `gen-hub <journeys>` | Generate the hub alone, from the `[hub]` table of a `journeys.toml` whose hub is not a room of yours. |
| `lint-journey <journeys>` / `assemble-journey <journeys>` | Check a `journeys.toml`: every room of its campaigns as the build does, and that no two campaigns share a field id, a room name or a story flag / check the story, then write its hub field. |
| `write-numbers <file>` | Write the numbers that saves go by into the rows of a hub's `journeys.toml` with its campaigns, of a `campaign.toml`, or of a room in no campaign, so that rooms and stories can be moved, added and taken out ([JOURNEYS](JOURNEYS.md#the-numbers-that-saves-go-by)). Shows what it would do (`--diff`: every line); `--apply` changes the files. `--from game`, or a mod folder or a zip, brings back the numbers that this copy of the mod has. `--new-flags` gives a campaign story flags that nothing near it has. |
| `convert-journey <journeys>` | Make the hub a home: move how each story starts out of the `journeys.toml` onto a card in its campaign, and the generated hub into a room of yours. `--more-rooms` does one thing only: it makes a campaign of a hub that is one room, so that it can have [several](JOURNEYS.md#a-hub-of-several-rooms). Shows what it would do; `--apply` changes the files and keeps the old ones beside them. |
| `reference-arcs` | Scaffold FF9's real story arcs: list the arc table, print the fork playbook, or write a hub with one story that goes through the arcs. |
| `deploy-campaign <camp>` | Reversibly install a built campaign + wire New Game (dry-run by default; `--apply`). |
| `deploy-journey <journeys>` | Deploy a hub with all of its stories into one mod folder, with one revert (dry-run by default; `--apply`). `--separate-folders` gives each campaign its own ([JOURNEYS](JOURNEYS.md#a-mod-folder-for-each-campaign)). |
| `newgame <id>` | Point New Game at a deployed field id (field-70 override; FMV preserved). It replaces the entry the game reads now, in whichever mod folder that is; `--mod-folder` names another. Refuses an id no mod folder has. |

**Battle backgrounds & tuning**

| command | what it does |
|---|---|
| `battle-import <bbg>` | Fork a real battle background → editable FBX + `battle.toml` (`--fork-scene`, `--ship-as`). |
| `battle-build <toml>` | Compile a `battle.toml` into a mod. |
| `battle-deploy <toml>` | Build + deploy a `battle.toml` reversibly into a live mod folder (`--trigger-field`, `--mod-folder`); writes a revert script. Without `--mod-folder` it goes where the game takes this battle from now, else to the rooms of the campaign that lists it, else into `FF9CustomMap`. |
| `battle-list` | List battle backgrounds (and `--scenes`). |
| `battle-scene <donor>` | Inspect a battle scene's enemy data (stats/affinities/rewards/attacks). |
| `battle-ai [donor]` | Disassemble enemy AI (read-only; `--asm`/`--asm-block`/`--lint`). |
| `battle-seq <scene>` | Disassemble / lint / assemble attack choreography (`btlseq.raw17`). |
| `battle-patch [toml]` | Preview the `BattlePatch.txt` a field emits (`--fields`). |
| `battle-actions` | List shared player abilities + the scriptId formula catalog. |
| `battle-telemetry` | Log every battle calc to a JSONL via the Scripts-DLL hook (`--off`, `--report`). |
| `characters` / `ability-gems` | List stat / gem-cost tuning targets. |
| `ability-features` | Preview the `AbilityFeatures.txt` a field emits (ability-effect DSL). |

**Custom 3D models**

| command | what it does |
|---|---|
| `model-gltf <model>` | Export a real model + animations to Blender-openable glTF (`--anims auto\|all\|none\|…`). |
| `model-import <glb>` | Bring an edited glTF back as a loose-FBX override (`--like`, `--id`, `--deploy`, `--no-anims`). With a new model's `--id`, changed animations are left out: they belong to the original. |
| `model-mint <source>` | Mint a NEW additive GEO model id (≥ 6000) from a source model (`--id`, `--deploy`). |
| `model-anim <model>` | Dump/deploy animation clips as editable loose `.anim` JSON. |
| `model-anim-new <model>` | Author a wholly NEW clip (a Blender `.glb` action, or the spin demo) — registered via `3DModelAnimation`. |
| `image-field <image>` | *Experimental:* synthesize a walkable field from an image + a hand-traced floor polygon (`--floor`). |
| `model-preview <model>` | Software-render a model to a PNG still (textured, posed at its stand clip). |
| `model-reskin <model>` | The cheapest edit: export a model's textures / deploy edited PNGs as a loose reskin. |
| `model-deployed <mod>` | List (or `--revert` one of) a mod folder's loose model overrides / reskins / mints / anim overrides. |
| `model-export <model>` | Export a raw skinned FBX (the non-glTF path). |
| `playable-anims <field>` | Route edited donor clips onto a custom playable character's own minted animset. |
| `summon-export <ef>` | *Experimental:* export a stock summon creature's `ef###.bytes` → a Blender-openable glTF (rig + skin + motion clips; `--anims`, `--rest`). Output is **local-only by design** (a stock export is Square-Enix content — it refuses a repo / mod-folder / install path, no `--force`). |
| `summon-rig-ref <ef>` | *Experimental:* export ONLY a summon's rig reference (`bone000..bone09N`, no mesh, no clips) to skin your own mesh onto. Use `--rest clip0` when you mean to skin a mesh; the default puts every bone on one straight line. Output is **local-only by design** (same refusal — the rig is stock-derived). |
| `summon-import <model_file>` | *Experimental:* package YOUR retargeted summon model (a Blender `.glb` from `summon-rig-ref`, or a ready `.fbx`) into your mod folder — validates the `bone000..bone09N` rig, mints the GEO id, deploys the host `.seq` (+ overlay clips/`.sfxmodel`/`FileList.txt` for `--lane overlay`). Flags: `--donor`, `--lane`, `--id`/`--name`/`--group`, `--private-ef`, `--node-count`, `--hide-mask`, `--hide-meshes`, `--clips` (overlay), `--scale`, `--from-toml`, `--mod-folder`, `--game`, `--dry-run`. Hybrid lane still needs `summon-deploy --arm` to write `[SfxHybrid]`. |
| `summon-deploy` | *Experimental:* deploy a `[[summon]]` transplant's assets (same flags as `summon-import` plus `--model`) and, with `--arm`, ARM `Memoria.ini [SfxHybrid]` (hybrid lane) — backs the ini up, string-probes the DLL for `SfxHybridDrive`, prints the diff; **refuses** to arm on a stock engine. Confirm-first: omit `--arm` to stage the assets and print the `[SfxHybrid]` block without writing it. Standalone (flags or `--from-toml <field.toml>`), or `--dry-run` to stage everything under a mirror in the per-user summon folder (`%LOCALAPPDATA%\ff9mapkit\summons`, or `$FF9MAPKIT_SUMMON_DIR`). |
| `summon-reskin <sub-verb> [<spec.toml>]` | CLUT-recolour a STOCK summon's creature and/or its own scenery, and/or REPAINT its own creature texture pages, IN PLACE — no donor swap, no new model, stock bytes never edited. Sub-verbs: `scaffold --ef <id>` (read the install, emit a fully guarded `[[reskin.target]]` spec toml), `export-art --ef <id> [--out DIR] [--art-lane indexed] [--no-coverage]` (decode every creature texture page to a paintable INDEXED PNG + a UV-coverage overlay + a guarded `[[reskin.texel]]` scaffold, local-only), `plan <spec>` (resolve every target/texel row, print the delta, no write), `build <spec>` (splice + self-check + stage locally; a spec may declare `[[reskin.target]]`, `[[reskin.texel]]`, or both in ONE container), `verify <spec>` (re-derive and byte-compare what's staged), `deploy <spec>` (write the override into a mod folder — **refuses** a folder with a `ModFileList.txt`, never creates one), `revert <spec>` (undo exactly what `deploy` wrote). Refuses a creature recolour OR a creature texel repaint on a TEXANIM-armed effect outright, a DUAL-DEPTH or unnamed MULTI-WRITER CLUT cell, a DERIVED-shared palette or a zero-headroom `value` lift without their `acknowledge_*` key, a texel edit crossing the transparent-index (cutout) boundary without `acknowledge_cutout_reshape`, any scenery texel target (co-transform / same-bytes-two-bindings / u-spill / 15bpp — a later rung), and (build/deploy) any destination inside a checkout, a mod-asset tree, or the install without an explicit allow. |
| `summon-rescore <sub-verb> [<spec.toml>]` | Reframe a STOCK summon's camera pose/focal distance IN PLACE, durations and byte length untouched (the camera and the effect program are two clocks kept aligned by construction — a content rescore moves neither). Same six sub-verbs as `summon-reskin`, plus `read --ef <id>` (print the full shot READ-OUT — every keyframe in human terms, the table a rescore author picks a target from; writes nothing). Refuses any `duration` key outright, a re-serialised block of a different length, an unacknowledged runtime-chosen `PLAY_CAMERA arg2=3` op (`acknowledge_dynamic_ops`), a single-track edit on a block whose alternate takes genuinely differ (`all_sequences`), and the same local-only/`ModFileList.txt` refusals as `summon-reskin`. |
| `summon-retime <sub-verb> [<spec.toml>]` | Make one PHASE of a STOCK summon's cinematic longer or shorter IN PLACE. Moves four clocks in one build: the effect program's phase threshold and ramps, one `WAIT` of the sequence, the camera's frame words, and one `Wait:` line of the install's text `Sequence.seq` (shipped as a second override; one ledger, one revert). Sub-verbs: `clocks --ef <id>` (the phases on the sequence clock, and for each whether it can be retimed or what stops it; writes nothing), `scaffold --ef <id> --machine cN --state S` (a guarded spec at `ticks = 0`, the identity), then the same `plan` / `build` / `verify` / `deploy` / `revert` as the other two. A narrow lever: of the 372 stock effects two phases qualify, Bahamut's entrance and one phase of Ark. A phase with no clean run on the game's effect engine on record is refused unless acknowledged. Needs the install on every building sub-verb. |

> **Summons:** [`docs/SUMMONS.md`](SUMMONS.md) documents the `[[summon]]` schema,
> the hybrid-vs-overlay lane split, the `summon-reskin`/`summon-rescore` spec-toml format and
> every refusal, and the texel lane (`[[reskin.texel]]` — creature texture pages only; scenery
> pages deferred). [Tutorial 14](tutorials/14-summon-reskin-rescore.md) is the
> step-by-step workflow.

**Overworld** *(the mesh-writing commands — `world-terrain`, `world-reclaim`, `world-coast`,
`world-transplant`, `world-fuse`, `world-island`, `world-forest`, `world-hill`,
`world-mountain`, `world-water`, `world-entrance`, `world-deploy`, `world-mesh-build`,
`world-mirror` — need the engine bundle's `s34` mesh-override patch; the atlas/texture,
encounter, environment, marker, and minimap commands are stock-engine)*

| command | what it does |
|---|---|
| `world-terrain` | Reshape walkable terrain (hill/crater/ridge/flatten) across blocks, seamlessly. |
| `world-reclaim` | Reclaim ocean cells as walkable land. |
| `world-coast` | Place a real FF9 coastal block (terrain + animated beach/foam) on reclaimed ocean (`--list` browses donors). |
| `world-transplant` | Carry a complete real island (land + beach + Wang'd ocean) to a cell, with 90° rotation + 0-mod-4 shift, offline-gated; `--in-place` runs the coast-morph verbs on a deployed block. |
| `world-fuse` | Validate + deploy a multi-placement transplant LAYOUT (the cross-donor fuse) — several verbatim landmasses in adjacent rects, every shared border certified open water. |
| `world-island` | Synthesize a fully-CUSTOM cliff island/landmass on open ocean: organic coastline + faithful rock wall + the real grass language, offline-gated (geometry + UV + placement census). |
| `world-forest` | Carry a REAL canopy blob (verbatim topo-37) onto a deployed kit island — gated by the canopy STEP LAW + a perimeter walk-in simulation. |
| `world-hill` | Raise a raised-cosine grass hill on a deployed kit island by pure-Y displacement, inside the measured grass-language envelope. |
| `world-mountain` | Carry a REAL rock massif (verbatim rock + alcove floor + object-aperture plugs) onto a deployed kit island — ROCK-RIGID, the grass apron conforms. |
| `world-morphs` | The coast WINDOW SCANNER: print a real block's lawful morph windows with per-verb depth ceilings (each line deploys as printed via `world-transplant --in-place`). |
| `world-beaches` | Where a NEW beach fits on a real block's coast: every passing stretch as a ready-to-run `world-transplant --in-place --virgin-mint ...:landable` line (a boat can land there; `--graft-parts` where the block lacks foam or shallows: memoria-patch s178). `--all-tries` says why the rest refused. |
| `world-handling` | How each vehicle handles on the world map: speed, turning, climb, random battles, the ground it goes on, its music (the folder's `TransportControls.csv`, read at every world load, stock Memoria). With no edit, says the table the game reads. Speeds stop where proven: 200 on the ground, 500 flying, 480 the boat. |
| `world-boat` | A boat of your own on the world map: a point on the water by a shore and a name. The Blue Narciss hull in every world state the game's own boat is not in, boarded the game's way (its nameplate, Confirm), landed on a beach with Cancel, waiting where you leave it across fields, reloads and saves. `--when FLAG` shows it only while a story flag is set; `--model ID` gives it a hull of your own (a world model minted from the Narciss); `--remove` takes it out; with no `--at`, says the folder's boat. |
| `world-minimap` | Draw a mod folder's deployed overworld land onto the in-game all-world map image (no DLL; relaunch to apply). |
| `world-mirror` | Mirror a mod folder's Disc1 WorldMap overrides into the Disc4 tree (+ pin free-ride donor parts) — run after any custom-ocean deploy. |
| `world-water` | Synthesize graded open-ocean water (shallow→deep bands) on sea cells. |
| `world-entrance` | Author a whole custom overworld entrance: trigger func + event tiles + optional building (`--cell`, `--field`, `--building`). |
| `world-encounters` | Inspect / re-table the overworld encounter table (which monsters spawn where). |
| `world-encounter-frequency` | Retune the ORDINARY overworld encounter rate (the per-zone `ENCRATE` ladder); `--zone Z`, `--list`. |
| `world-encounter-rate` | Retune `w_frameEventBattleProb` — the Ragtime Mouse's spawn probability, *not* the encounter rate. |
| `world-environment` | Author overworld weather/effects (Memoria `Environment.txt`). |
| `world-extract` / `world-locate` / `world-retarget` | Extract a block's mesh / decode entrance dispatch / edit tile ids. |
| `world-mesh-export` / `-build` / `-trim` | OBJ round-trip for block meshes (Blender surgery, buildings, floor-apron trim). |
| `world-atlas-extract` / `-catalog` / `-reskin` / `-add-tile` | Extract / browse / repaint / extend the shared overworld texture atlas. |
| `world-texture-palette` | Inspect the learned topograph→tile UV palette used to texture new geometry. |
| `world-rename-markers` | Rename overworld minimap marker labels. |
| `world-deploy` | Deploy reshaped blocks as loose mesh overrides. |

**Audio**

| command | what it does |
|---|---|
| `audio-import <audio>` | Import a custom music/SFX track (any common format, transcoded to Ogg Vorbis): replace an id or mint a new one — DLL-free. It goes into one mod folder; the song of a campaign's room is `[music] file` in that room ([more](CAMPAIGN_IMPORT.md#35-songs-and-models-of-its-own)). |
| `music-list` / `sfx-list` | List song/SFX id → ResourceID (what `audio-import` replaces). |

**Multiplayer** *(experimental; needs the engine bundle's netsync patches)*

| command | what it does |
|---|---|
| `coop host` / `coop join <code>` / `coop show` | Two-player co-op ghost sync: set up + run a session in one command (LAN or internet relay; `--guest-slots`, `--ghost-as`, `--follow-host`; a running game hot-reloads config changes). |

**Catalogs / Info Hub**

| command | what it does |
|---|---|
| `catalog <q>` | Search every reference catalog (models/items/scenes/fields). |
| `models` / `animations` / `archetypes` / `items` / `scenes` / `flags` | Browse models / gestures / NPC archetypes / items / battle scenes / story flags by name. |
| `encounters` | Browse battle *locations*: what fights happen in a real place, and where a monster appears. |
| `sps` | List/decode/preview a field's SPS particle effects. |

**Dialogue**

| command | what it does |
|---|---|
| `dialogue <field>` | View authored dialogue + on-screen wrap preview (also takes a `campaign.toml`). |
| `dialogue-import <field>` | Read a real field's (or a built mod's) dialogue (`--lang`, `--mod`). |

**Save / story-state editing** *(the `items-set-*` family shares `--slot/--save-no/--autosave/--apply/--no-backup`; dry-run by default)*

| command | what it does |
|---|---|
| `flags-inspect` / `flags-diff` | Decode / diff a save's scenario + story flags. |
| `save-edit` | Set a save's story state (ScenarioCounter + flags). |
| `items-inspect` | Read items / equipment / gil from a save. |
| `items-set-gil` / `-item` / `-equip` / `-keyitem` / `-stat` / `-ap` | Write gil / inventory / equipment / key items / permanent stats / AP. |
| `journal` | Read a save's 100%-completion state (report, A→B diff, or the row catalog). |
| `flags-writers` | Which script the game loads sets a story flag (field, world and battle scripts in the mod folders, read statically). |

**Scripts, logic and story**

| command | what it does |
|---|---|
| `eb-src` / `eb-asm` | Decompile a field `.eb` to re-assemblable `.ebs` source (byte-exact round trip, self-verified) / assemble it back. |
| `behavior compile\|lint\|view` | The `[behavior]` tree: dry-compile and report, lint with route sweeps, or view the generated bytecode. |
| `motion` | Check a field's moving props (`[[prop]] motion`) and print the build's per-mover report; `--csv` writes the predicted pose tick by tick. |
| `story lint` | Check a campaign's script (`story.toml`): every speaker in its scene's cast, every room a member, every flag it reads set by something, every line fits its window. |
| `story-seed` | Emit a `[startup]` block seeding only the story bits a field reads, at a target beat. |
| `floorplan` | Compose a hand-drawn multi-room `floorplan.json` into a wired dungeon. |
| `verify-build` | What a built or installed mod folder is, and whether its files still match the build that wrote them. |
| `fetch-assets` | Re-make a campaign's game-derived files, of its rooms and of its own battles, from your own install, without touching the authored tomls. With one `battle.toml`: the files of that battle. With the `.field.toml` of one room that borrows a picture: get that picture's camera and floor. |

**Battle, sound and summons (more)**

| command | what it does |
|---|---|
| `battle-sim` | Fight a scenario file many times outside the game: win rate, length, cost ([BATTLE_SIM.md](BATTLE_SIM.md)). |
| `audio-export` | Write one of the game's sounds out as a plain `.ogg` (edit it, then `audio-import`). |
| `summon-view` | View a stock summon cast in Blender: the game's camera, the creature and the effect's props. View only. |
| `summon-seq-lint` | Lint a hand-authored SFX `.seq` / `.sfxmodel` (the engine drops an unknown op or key with no log). |

**Overworld (more)** *(see [OVERWORLD_RECIPES.md](OVERWORLD_RECIPES.md))*

| command | what it does |
|---|---|
| `world-blank` | Start (or take back) a blank world: a third overworld of open sea for land you make yourself (needs the custom engine). |
| `world-landmark` | The front door for an enterable place on the world map: a point, the field it enters, its name and building. |
| `world-promote` | Write a World-tab draft into its live mod folder (refuses if a file changed there since the draft). |
| `world-render` | Offline textured render of deployed overworld blocks (read-only). |
| `world-ledger` | Read the world deploy ledger (`.ff9world.jsonl`); `--drift` finds deployed meshes no ledger entry matches. |
| `world-forms` | List the cells that switch form with the story, and check a mod folder for overrides that replace only one form. |
| `world-readback` | Reconcile a debug-menu block dump against the deployed override tree. |
| `world-river` / `world-prefab` / `world-sink` | Carry a stock river onto a kit island / place a landmass prefab / sink a real island into the sea. |
| `world-rim-retile` / `world-coastnav` | Re-tile a carried island's rim with the donor's own transition tiles / stamp vehicle-legality classes on a coast's water. |
| `world-donors` | Print the qualified-donor catalog for the world carry verbs. |
| `world-atlas-catalog` / `world-atlas-reskin` / `world-atlas-add-tile` | Tile catalog thumbnails / a repainted atlas as a reskin / paint a new tile into a free atlas region. |
| `world-mesh-trim` | Remove the flat base courtyard faces from a building OBJ. |


The complete, always-current verb list with every flag is generated from the parser on the
documentation site (`reference/cli/`), or `ff9mapkit <verb> -h`.
