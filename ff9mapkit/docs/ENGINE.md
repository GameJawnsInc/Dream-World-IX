# Engine requirements & notes

This page answers one question: does your mod need the bundled custom engine? The one-line rule —
a **novel** field runs on stock Memoria; **forked** fields, overworld mesh authoring and the blank
third world, bench flags for custom characters, and two-player co-op need the bundle.
[Installing the custom engine](#installing-the-custom-engine) below gives the three install routes
and how to go back to stock, and [`FORK_FIDELITY.md`](FORK_FIDELITY.md) has the per-behavior
breakdown.

## Novel fields run on stock Memoria

A **novel** field — built from scratch, or borrowing a real field's background art — needs **no
engine modifications**. Everything it relies on already ships in
[Memoria](https://github.com/Albeoris/Memoria):

- the `FieldScene` **DictionaryPatch** directive that registers a custom field id
  (how the kit *mints* that id — area `>= 10`, BG-borrow vs custom scene — is in
  [`TECHNICAL.md`](TECHNICAL.md) §1),
- loading a **pure-Memoria background scene** (`.bgx`) + its overlay PNGs,
- loading the **walkmesh** (`.bgi.bytes`),
- loading the per-language **event script** (`.eb`),
- **cumulative mod text** (`.mes`) merged over the base block.

The after-battle freeze fix (the entry-0 tag-10 "Main_Reinit") is emitted as **script
bytecode** by the kit, not an engine change, so encounters work on stock Memoria too.

**Scrolling** (larger-than-screen rooms) is likewise pure data: the kit widens the scene's
`Range`/`Viewport` and emits the standard `EnableCameraServices` opcode, and Memoria's built-in
3D scroll does the panning. No engine change.

Several whole pillars are also stock-engine (no DLL): custom 3D **models**
(`model-gltf` / `model-import` / `model-mint` / `model-anim` / `model-export` — Memoria's loose-FBX
model importer already ships), custom **battle backgrounds**, custom **music and SFX**
(`audio-import`), **FMV** swaps, and custom **playable characters** (the `[[playable]]` block). Two
`[[playable]]` behaviors are the exception: an `available_when` bench flag needs engine patch `s172`,
and a custom member staying on the bench through the story's party resets needs `s171` (on stock
Memoria such a reset drops a benched custom member from the Party menu for good).

**Installing a built mod.** In the Workspace, **Play ▸ Build & Deploy** builds and deploys the open
field into your game's mod folder (or press **F9**, *Deploy now*), and its **Deployed here** list
undoes a deploy with **Revert selected…**. From a terminal, `ff9mapkit deploy <field.toml> --id N
--apply` does the same reversible deploy at id `N`. Either way the mod folder is switched on in the game's
mod list ([CLI.md](CLI.md#the-mod-list)). No DLL is required for a novel field.

By hand (for a mod someone gave you, or a folder zipped with `ff9mapkit pack`): copy the mod folder
next to `FF9_Launcher.exe` and register its name in `Memoria.ini` under `[Mod] FolderNames`. Edit
`[Mod] Priorities` to the same order in the same edit (game + launcher closed) — the Memoria
Launcher rewrites `FolderNames` from `Priorities` each time it starts, so a `FolderNames`-only edit
is silently reverted.

### Which Memoria release the kit targets

The kit reads your install's own data tables and writes for your install's own engine, so it follows whichever
Memoria you run. One release changed formats enough to matter: **v2026.11.09** renamed columns in ten stock tables,
turned element and status cells into index lists, and changed seven `BattlePatch.txt` fields from a bitmask to a
name list. The kit handles both shapes:

- Tables describe themselves (their `#!` option lines and legend), so the kit needs nothing from you.
- `BattlePatch.txt` does not, so the kit asks the installed engine DLL. To build for a different engine than the
  one installed, set `FF9MAPKIT_BATTLEPATCH=mask` (Memoria before v2026.11.09, and Dream World IX engine bundles
  built on it) or `FF9MAPKIT_BATTLEPATCH=list` (v2026.11.09 and newer, and the bundles built on it). A built mod
  folder that patches enemy elements is therefore specific to one of the two.

**The Dream World IX engine bundle is built on Memoria v2026.11.09.** Install that Memoria release first, then the
bundle: its engine expects that release's data tables, scripts and plugins, and on an older Memoria it reads the
tables wrongly. Bundles from before this change were built on Memoria's July 2025 source and belong on that older
install instead; do not mix the two.

## Forked fields & the fidelity patch set

A **forked** field (`import --verbatim` / `--native` / `--editable`) reproduces a real field on a
custom id. Its *physical* layer — scene, walkmesh, camera, NPCs/props, dialogue, gateways,
encounters — works on **stock Memoria**. But FF9 hardcodes a number of behaviors against the
*original* field's id (`fldMapNo`), and those are lost when the fork runs under a new id:
narrow-map letterbox masking, a few off-mesh / after-battle / per-actor fixes, the overworld→field
entry redirect, and similar. They cannot be restored from script bytecode alone.

The bundled fidelity patch set restores them: **[`memoria-patches/`](../../memoria-patches/) `s23`–`s33`**
wrap the hardcoded `fldMapNo` engine gates with an *effective field id* (and an *effective field name*)
so they fire for a custom fork, `s23` gives a forked narrow field the donor's exact tuned width, and
later fork-fidelity gates extend the same suite.
These patches are applied to a local Memoria build; the showcase opening ships with that custom Memoria.
The disc-1 gates, the s30/s31 walk+occlusion and s33 menu-LOCATION fixes, and `s32` (proven in-game
through the fork-verification harness) are verified; some `s29` sites and `s33` sibling sweeps remain
unverified until those zones are forked and playtested.

The engine bundle carries more than the fidelity wraps. By theme:

- **Overworld authoring & stability** — the **`s34`** loose **overworld-mesh override** loader (a new
  capability, not a fork wrap) required by the custom-overworld mesh commands, plus overworld
  stability fixes, corrected vehicle-physics data rows, and the **third-overworld substrate** (a
  `WorldScene` DictionaryPatch directive, a sentinel disc namespace, and CLONE/BLANK modes on ids
  9013–9099 — inert until a mod arms it), and **story terrain on any cell** (`s92`: a cell with a loose
  `Terrain2` and a `Form.txt` condition switches ground with the story; inert without those files), and its building
  too (`s93`: a loose `Object2` shows in form 2 only, also where the cell has no stock building).
- **Two-player co-op** — the **netsync patch suite** behind the experimental `coop`
  ([FEATURES §Multiplayer](FEATURES.md#multiplayer-experimental)), including field-follow and
  link-reliability fixes. The wire protocol is versioned, so bundles from different releases refuse
  to pair instead of silently desyncing.
- **The debug menu (`~`)** — a user-facing in-game tool (**`s22`** plus later refinements: the `~`
  key bind, a wider warp reach, corrected flag-band labels) — context-adaptive tabs (**Go / Cheats /
  Flags**, with time control under Cheats; on the overworld the Go tab adds *Teleport on the map* and the
  reload rows) available in the field, in battle, and on the overworld.
- **The Folklore codex and the Journal** — two optional main-menu screens, both **off by default**:
  the Folklore lore reader (`[Folklore] Enabled = 1` in `Memoria.ini`) and the in-game completion
  Journal (`s81`/`s82`, kept off by `s150`; `[Journal] Enabled = 1`, an early preview that takes
  Folklore's menu row when on).
- **Custom characters on the bench** — `s171` keeps a custom party member on the bench through the
  story's party resets, and `s172` lets a story flag decide whether one is on the bench (the
  `[[playable]] available_when` key).
- **The launcher badge** — `s173` stamps the engine with its version, and the bundle's
  `FF9_Launcher.exe` shows it (see "Checking which engine you run" below).
- **Fixes** — two stock Memoria bugs (`s87`: an error storm in the New Game opening; `s155`: custom
  FBX models opened read-write) and one of ours (`s174`, a fix to `s23`'s width fallback: a custom field
  entered from a field of a different width sat 22 screen pixels off its actors).
- **Authoring and test instrumentation** — the SFX probe suite and an inert SFX hybrid drive
  (`[SfxProbe]` / `[SfxHybrid]`), the in-game test harness agent (`s83` and later) and the
  story-write trace (`s88`). Every one is **disabled by default** behind its own `Memoria.ini`
  switch and never touches normal play.

An earlier bundle member, **`s35`** (an overlay-texture decode cache), has been **retired**: the
cache served stale art decodes for the whole session, and removing it means background-art edits now
hot-reload in-game (**~ → Reload field**). Current bundles do not carry it.

Apart from `s174`, none of the above are fork-fidelity patches; like the rest of the stack, they are maintained locally
and ship in the dwix engine bundle.
The authoritative per-patch inventory — which patches are live, in what order, and which are dead
history — is [`memoria-patches/README.md`](../../memoria-patches/README.md).

The full per-behavior breakdown — stock, patch-restored, or genuinely engine-blocked — is in
[`FORK_FIDELITY.md`](FORK_FIDELITY.md) and [`FORK_IDGATE_MAP.md`](FORK_IDGATE_MAP.md) (the per-site
verification ledger); the per-file history and status of every patch in `memoria-patches/` (what each
file covers and folds, live vs dev-tool vs superseded vs not bundled) is in
[`memoria-patches/README.md`](../../memoria-patches/README.md).

## Installing the custom engine

A **forked** field needs this engine, and so does overworld mesh authoring: every `world-*` command
that writes loose `.ff9mesh` overrides relies on the `s34` mesh-override loader. That is
`world-terrain`, `world-reclaim`, `world-coast`, `world-transplant`, `world-sink`, `world-river`,
`world-rim-retile`, `world-retarget`, `world-fuse`, `world-island`, `world-forest` / `world-hill` /
`world-mountain`, `world-water`, `world-coastnav`, `world-entrance`, `world-landmark`,
`world-prefab`, `world-forms`, `world-promote`, `world-mirror`, `world-deploy` and
`world-mesh-build` (and the World tab's edits, which promote through the same writes).
`world-blank`, the blank third world, needs it as well (`s70`–`s75`). The atlas/texture, encounter,
environment, minimap and marker commands run on stock Memoria, and the read-only ones (`world-locate`,
`world-extract`, `world-render`, `world-ledger` and the like) change nothing. Custom-character bench
flags (`[[playable]] available_when`) need it (`s172`, with `s171`), and so does two-player co-op
(`coop`, the netsync patch suite). A **novel** field does not need it, and neither do the
custom-models, battle-background, or audio pillars. Three ways to get it:

1. **Windows installer or the Workspace (easiest).** The installer's "engine patches" task
   installs the bundled `dwix-custom-memoria-<version>.zip`; afterwards, the Workspace's **Settings** ▸
   **Setup & health…** ▸ **Install engine patches…** installs a downloaded bundle zip (from a
   terminal: `ff9mapkit setup --install-engine <that-zip>`). All three back up what they replace
   automatically before overwriting, to `<FF9>\dwix-engine-backups\<timestamp>\`: the three managed
   DLLs in both arches, then, last, `FF9_Launcher.exe` when the bundle carries it (an open launcher
   cannot be replaced; the engine still installs and only the badge is missing). A bundle that
   carries `Plugins\<arch>\SaXAudio.dll` (b20–b22 did) also has that plugin installed into each
   arch's `FF9_Data\Plugins\`, backed up first; current bundles carry none, so the installer leaves
   `Plugins\` alone.
2. **Pre-built bundle (manual).** Download `dwix-custom-memoria-<version>.zip` from the project's
   GitHub **Releases** and follow its `INSTALL.txt`: back up your `x64\FF9_Data\Managed\` and
   `x86\FF9_Data\Managed\` folders and `<FF9>\FF9_Launcher.exe`, copy the bundle's three managed
   DLLs (`Assembly-CSharp.dll` + the matched `Memoria.Prime.dll` / `UnityEngine.UI.dll`) into
   **both** Managed folders, overwriting, then copy the bundle's `FF9_Launcher.exe` over
   `<FF9>\FF9_Launcher.exe`.
   **Leave `FF9_Data\Plugins\` alone.** The sound-effect memory-leak fix that b20–b22 shipped as
   their own `SaXAudio.dll` (Memoria `5b49756c`) is part of Memoria v2026.11.09 itself, so the
   release's own plugin already has it and current bundles carry no plugin. Do not copy an older
   bundle's `SaXAudio.dll` over it (`tools/build_saxaudio.py` refuses to install one on this base
   for the same reason).
   The bundle is a compiled, **MIT-licensed** Memoria build (© Albeoris) plus the Dream World IX
   patches, with the launcher's third-party notices (it embeds 7-Zip), and ships **zero** game data.
   It is built on **Memoria v2026.11.09** (see above): put it on that release. If you run a newer
   Memoria and hit crashes, use option 3.
3. **Build from source (version-robust).** Apply the live patch series from
   [`memoria-patches/`](../../memoria-patches/) (its README maps every file — which patches are
   live, in what order, and which are dead history) to a
   [Memoria](https://github.com/Albeoris/Memoria) source clone and compile `Assembly-CSharp` with
   VS MSBuild; this matches whatever Memoria version you build against. The build replaces your
   install's `Assembly-CSharp.dll`.

**Checking which engine you run.** A Dream World IX engine built since `s173` names itself in the product
version of its `Assembly-CSharp.dll` (an `AssemblyInformationalVersion` such as `DWIX 1.0.0b24 (s174) on Memoria
2026.11.09`; the kit reads it with `memoria.read_product_version`). Memoria's launcher, built from the same patch
series, shows it as a **DREAM WORLD IX** badge beside **MEMORIA ENGINE**, with the engine version, the last engine
patch it holds and the Memoria release it is built on. The b24 bundle is the first to carry that launcher. Updating
Memoria from the launcher puts stock Memoria back and the badge goes with it: install the engine bundle again afterwards. `ff9mapkit doctor` and the Workspace's
Setup & Health page name the same engine on Windows, and say when the installed Memoria is stock. An engine from before
`s173` has no version to read; they call it a Dream World IX engine "from before s173".

**Going back to stock Memoria.** Close the game and the launcher, then either copy the original files
back from `<FF9>\dwix-engine-backups\<timestamp>\` (the managed DLLs per arch, and `FF9_Launcher.exe`
if the install replaced it), or re-run the Memoria patcher, which reinstalls stock Memoria (updating
Memoria from its launcher does the same). Your mod folders are untouched either way. Until the bundle is
back, forked fields lose the fidelity patches, and custom overworld content, bench flags and co-op stop working.

The fidelity wraps (`s23`–`s33` and the later fork-fidelity gates) are small and
`EffectiveFieldId`-gated, so stock-game behavior is untouched. They are maintained locally in
`memoria-patches/` and ship as the dwix engine bundle, which is why a forked field needs that bundle
rather than stock Memoria. `s34` is a different case — a new capability rather than an identity-safe
fidelity wrap — and ships in the same bundle.

## Earlier engine polish items (resolved)

Two items once listed here as optional engine improvements are closed:

- **The FieldCreatorScene PNG-path bug** — Memoria's in-editor scene export wrote overlay PNGs to the
  game root instead of the field folder. Memoria fixed it itself (upstream #1543): the
  v2026.11.09 base writes each overlay beside its scene (`BGSCENE_DEF.ExportMemoriaBGXOverlay(bgOverlay,
  folder + fileName)`), so nothing is needed. The kit's own pipeline never used that editor.
- **An overlay-texture decode cache** — built, shipped for a while as `s35`, and then retired: see
  "Forked fields & the fidelity patch set" above.

## Data provenance / redistribution

**The kit ships no Final Fantasy IX game data** — the base assets it needs are regenerated from
your own install via `ff9mapkit extract-templates`. **Background art and walkmeshes you author are
yours;** the kit never ships copyrighted content. See [`PROVENANCE.md`](PROVENANCE.md) for the full
rationale and the patches-not-bytes mechanism.
