# Provenance — ff9mapkit ships no game data

**ff9mapkit contains no Final Fantasy IX game data.** It is an authoring *tool*. Like an emulator or a
ROM‑hack patcher, it operates on assets from a copy of the game **you already own** — it does not
distribute Square Enix's copyrighted content.

A few base assets the kit needs are *derived* from FF9's own field data:

| asset | what it is | how it's obtained |
|---|---|---|
| blank field (`data/blank_field/<lang>.eb.bytes`) | the minimal playable field every built field starts from — a *cleaned* clone of a base field (movement fixed, an after‑battle reinit added; the patch drops stock's report windows together with their clear, `build_script` restores the clear without the window, and the blank itself is unchanged, 956 B) | a base field is read from **your** install and a small **patch** (the kit's edits) is applied |
| exit‑region template (`data/region_template.bin`) | the standard field‑exit entry the gateway injector patches | a base field's exit region is read from **your** install + a small patch |
| test fixtures (`tests/fixtures/*`) | a real field script / camera / walkmesh used by the offline test suite | regenerated from **your** install |
| battle-map geometry/textures (`<BBG>.fbx`, `image#.png`) | a real battle background forked into an editable FBX + PNGs by `ff9mapkit battle-import` | read from **your** install at runtime into a user‑chosen dir; gitignored, never committed (no committed battle template — you fork from your own install) |
| minted-scene assets (`scene/*.raw16/.raw17/.eb/.mes`) | a real battle's gameplay/sequence/camera/text, forked by `battle-import --fork-scene` for a tier-c mint | read from **your** install into a user‑chosen dir; gitignored (`*.raw16.bytes`/`*.raw17.bytes`/`scene/eb`/`scene/mes`), never committed. The mint's static `.inb` is *authored* by the kit (pure `struct.pack`), not extracted |

None of those bytes are committed to this repository or packaged in the wheel (one owner‑granted,
frozen exception: see "The release‑demo exception" below). Instead the repo ships only the
project's part:

- **copy/insert patches** (`data/provenance/*.patch`) — each is a list of *copy‑from‑offset*
  directives plus the literal bytes the patch changes. A copy directive references your file by
  `(offset, length)`; it does **not** contain the game's bytes. This is exactly how an IPS/BPS/xdelta
  ROM‑hack patch works, and why patches are legally distributable while ROMs are not. (For reference,
  the blank‑field patches carry 3–39 literal bytes of kit edits per language over a 956‑byte field;
  the region patch carries 5.) Verified: `provision.patch_game_runs` asserts no insert run ever duplicates a
  run already present in the source field — so a patch can't smuggle game bytes in disguise.
- a **manifest** (`data/provenance/manifest.json`) — names the base fields to read and records the
  SHA‑256 of every regenerated blob, so extraction self‑verifies it produced exactly the right bytes
  (a hash is a one‑way digest, not a copy of the data).
- **build goldens are hashes too** — the worked example's expected build output embeds the
  game‑derived blank, so the test compares the fresh build's SHA‑256 to the manifest rather than
  shipping the bytes.

## One‑time setup

In the Workspace: open **Settings** (the sliders icon) ▸ **Setup & health…** and press **Run setup**. It
finds your install, remembers it and regenerates the base assets from it (a minute or two, once);
**Re-check** then shows **Base templates: extracted**. To regenerate them later, the **Import** tab
has a **Regenerate base templates** button. The Windows installer sets up the Workspace and its
asset reader for you.

The same from a terminal (the expert path):

```powershell
pip install "ff9mapkit[assets]"     # the assets extra = UnityPy (reads FF9's p0data assetbundles); in a clone: pip install -e ".[assets]"
$env:FF9_GAME_PATH = "C:/Program Files (x86)/Steam/steamapps/common/FINAL FANTASY IX"   # optional
# full setup detail (auto-detect, ff9mapkit setup): ../../SETUP.md
ff9mapkit extract-templates        # regenerate the base assets into a local (gitignored) cache (Workspace: Import tab → Regenerate base templates)
ff9mapkit doctor                   # should now report: templates : extracted
```

`extract-templates` writes into the package's `data/` dir by default (works for an editable/clone
install). Point `$FF9MAPKIT_DATA` at a writable directory for a read‑only wheel install or a shared
cache. Until it's run, the loaders raise a clear "run extract-templates" message and the byte‑level
test suite is skipped (the pure‑logic suite — camera math, the editor, packaging — still runs).

## What about the field‑name, model, animation, item, and battle‑scene tables?

Several small `ff9mapkit/_*.py` modules hold **id ↔ name** lookup tables. Each is a short list of
**functional identifiers** — never game bytes — transcribed from the **open‑source Memoria** project's
public tables, i.e. the same data Memoria already publishes, *not* extracted from the game:

| module | maps | Memoria source table | regenerate |
|---|---|---|---|
| `_fieldtable.py` | field background folder → event‑script name (`import` / `list-fields`) | `EventEngineUtils` | `python -m ff9mapkit._regen_fieldtable --memoria <Memoria checkout>` |
| `_animdb.py` | the 8 playable characters' anim id → name (cutscene gestures) | `FF9DBAll.AnimationDB` | `python -m ff9mapkit._regen_animdb --memoria <Memoria checkout>` |
| `_animdb_all.py` | **all** anim ids → names (Info Hub model→animation join) | `FF9DBAll.AnimationDB` | `python -m ff9mapkit._regen_animdb_all --memoria <Memoria checkout>` |
| `_modeldb.py` | actor/field model id → `GEO_…` name (Info Hub `models`) | `FF9BattleDB.GEO` | `python -m ff9mapkit._regen_modeldb --memoria <Memoria checkout>` |
| `_modelalias.py` | model name → donor‑prefab name (the engine's rename chain: which prefab a battle form / alt outfit actually loads) | `ModelFactory` (upscaleTable, revertUpscaleTable, GetNameFromFF9DBALL, GetGEOID, GetRenameModelPath) | `python -m ff9mapkit._regen_modelalias --memoria <Memoria checkout>` |
| `_scenedb.py` | battle‑scene name → encounter id (Info Hub `scenes`); scene → battle background (the Fork-a-battle card pickers) | `FF9BattleDB.SceneData`, `FF9BattleDB.MapModel` | `python -m ff9mapkit._regen_scenedb --memoria <Memoria checkout>` |
| `_itemdb.py` | item id → name | `RegularItem` (Memoria enum) | — (by hand) |
| `summons/view/look.py` `PLAY_PARAM` | special‑effect id → its `playParam` bits (sub order, colour intensity, add order, threshold: the render settings a summon cast's props are drawn under) | `SFX.playParam` (the SFX static constructor, `Global/SFX/SFX.cs`) | — (by hand; the stamp sits on the line above the table) |

Two kit modules are **ports of Memoria code** (the owner's ruling, R5c decision 1: "Port with MIT notice"):
`summons/view/look.py` -- its SFX batching rule (`SFXRender` / `SFXKey` / `SFXMesh`: which mesh, and so which blend
alpha, a prop's packet is drawn in), the DR_TPAGE walk state, the `PLAY_PARAM` entries and Ark's sub‑order swap --
and `models/fbx_validate.py` -- the FBX‑ASCII tokenizer and `ReadNode` of `FbxAsciiReader`, so the kit rejects
exactly what the engine's reader would. Each module header names its sources and carries Memoria's MIT notice
(© 2017 Albeoris), and the notice ships with the package as `LICENSES/Memoria.txt` (pyproject's `license-files`).
`tests/test_provenance_tripwire.py` holds every module that calls itself a Memoria port to that.

`<Memoria checkout>` is the path to a local clone of the Memoria source; every generator in the table requires it
(`--memoria`) and transcribes the table from that checkout's source.

Each generated table carries a stamp on the line right after its module docstring, `# generated-from: <source> by <generator>` -- `Memoria@<git revision>` for a table transcribed from the Memoria source, so a regeneration's `git diff` names exactly which Memoria revision moved it (`install` / `examples` for the tables harvested from your install or from the bundled examples). `tests/test_generated_tables.py` checks every table carries one (a table inside a module, `look.PLAY_PARAM`, carries it on the line above the table: `_regen_stamp.INLINE`); `Memoria@unknown` on a generated table means it has not been regenerated since the stamps were introduced, and five in the table above still say so (`_fieldtable.py`, `_animdb.py`, `_animdb_all.py`, `_modeldb.py`, `_modelalias.py`; outside the table, `_fieldtext.py` too). `Memoria@unknown by hand` marks a table transcribed by hand with no generator (`_itemdb.py` and two `eb/` tables).

These hold only labels (`GEO_MAIN_F0_VIV`, `ANH_MAIN_F0_VIV_WALK`, `BSC_AC_E031`, …) and numeric ids —
no model geometry, animation binary, enemy roster, or stats (those live in your install's `p0data`).
They're committed so the `import` / `animations` / Info Hub (`models` / `scenes` / `catalog`) features
work without a game install.

**Item *stats* are the deliberate exception — read live, never committed.** The Info Hub item *detail*
(weapon power, armor defence, equip bonuses, consumable effects, prices) is game DATA, not a label, so
`itemstats.py` reads it **live from your own install** (`<install>/StreamingAssets/Data/Items/*.csv` —
Memoria's editable item tables) and caches it in-memory. Nothing is baked into the repo or the wheel; if the
install isn't reachable the Info Hub simply shows id + name. Only `_itemdb.py` (item **names**) stays committed.

**The stock world cache is yours and stays local.** The World tab's jobs read the stock world map's meshes from
**your** install's `p0data3.bin`. To spare every job the second it takes to load the asset reader, the first job
writes what it decoded into one cache file (about 56 MB) in the kit's local cache: `.ff9mapkit-cache/worldstock/` in
a checkout (gitignored), the per-user cache for an installed kit. It is never committed or redistributed, it is
rebuilt when your install, the kit or UnityPy changes, and an install keeps only its two newest. Set
`FF9MAPKIT_NO_STOCK_CACHE=1` to turn it off.

## What about the `research/` story-flag digests?

The story-flag research folder (`research/`) ships mostly *derived numbers* — flag indices, field
ids, scenario values, area labels — which, like the id ↔ name tables above, are functional
identifiers, not game content. **One file is different in kind and worth naming:
`research/FLAG_LORE.md`**, the per-bit lore digest generated by `research/gen_flag_lore.py` from
**your** install's event + text bundles. To identify *which* dialogue line a flag write sits next
to, a row may quote a short excerpt of the game's English text — hard-capped at 110 characters by
the generator, ~340 distinct excerpts in total (most instances are system messages like
"Received Gil!"), never a scene's continuous dialogue. These are brief identifying quotations, the
way a guide or wiki quotes a line to name a scene — kept committed so the flag research is readable
without a game install. The digest is fully regenerable from your own copy (`research/README.md`
has the commands), and the machine-form output (`research/flag_lore.json`) is gitignored, never
committed. Everything else in `research/` stays in the identifier category.

One further, deliberately tiny exception of the same kind: the save-moogle's default no-mail line
(`content/mognet.py DEFAULT_NOTHING`) is FF9's own four-word stock phrase **"I want mail!  Kupo!"**
— invariant across every donor moogle field, quoted verbatim (double space included) so a kit save
point behaves indistinguishably from a stock one. The same brief-identifying-quotation rationale as
FLAG_LORE's excerpts, granted explicitly by the project owner for the savepoint menu wording
("the wiki-with-dialog case"). These two are the repository's only committed game-text exceptions.

## The release‑demo exception (owner‑granted, 2026‑08‑24)

`release/FF9CustomMap/` — the committed "Vivi's Return" demo mod — is the repository's one
committed exception in the *binary* category. Its painted art, dialogue `.mes`, walkmesh `.bgi`
and camera `.bgx` are kit‑authored, but its built `.eb` files necessarily embed the game‑derived
blank‑field skeleton every kit build starts from — the same fact that makes the build goldens
SHA‑256 hashes rather than bytes (~850 derived bytes of one cleaned 956‑byte base field, per
language file). The 2026‑08 provenance audit measured and surfaced this; the project owner ruled
the demo stays as a deliberate one‑off, on the same brief‑derived‑material rationale as the
FLAG_LORE excerpts above. The grant is **frozen to the exact files present at grant time**: the
tripwire test (`tests/test_provenance_tripwire.py`) enumerates them, so adding any new derived
file under the folder — or committing any other built mod folder anywhere — fails the suite like
any other violation. Nothing in the demo is packaged in the wheel or sdist (`release/` sits
outside the package tree).

## What about the overworld (world) pillar?

The world lane is the one pillar whose *deliverable* is derived bytes. A field ships as a
`field.toml` recipe; a custom overworld exists solely as deployed `.ff9mesh` overrides, and the
flagship verbs derive them straight from your install: `world-transplant` carries a **real donor
block verbatim** (verts, UVs, tangents copied out of your `p0data`), `world-terrain` reshapes stock
geometry, and even the synthetic `world-island` mint is gated against stock statistics read from
your copy. The same rules as everything above apply, plus two world-specific points:

- **None of those bytes are committed or wheeled.** Deployed worlds live only in *your* mod
  folders. Sharing a deployed world folder is sharing Square‑Enix‑derived bytes — fine on your own
  install, never in this repository or its packages.
- **The shareable artifact is the recipe, not the bytes.** A composed world is reproducible from
  its `world-fuse` layout toml: the compose runs the verbs in a fixed order and records
  `world_manifest.json` (per‑file md5 + the spec table that produced each file) beside the deploy,
  and every write lands in the `.ff9world.jsonl` ledger. Measured: re‑composing the same toml
  writes **zero** changed files — so a recipient with their own install re-runs your toml and gets
  your world, byte for byte, without you ever distributing game-derived data.
- **The atlas lane can launder *third-party* art — the kit now warns and records.**
  `world-atlas-add-tile` paints into the atlas the *engine* resolves, which on a Moguri install is
  Moguri's HD artwork (a third party's work, under its own permissions), and deploys the painted
  whole into your mod folder. When the resolved base is a loose third‑party override, the kit
  warns and writes a `<atlas>.png.provenance.json` sidecar recording the source and a
  `third_party` flag (the taint carries forward across repaints of your own override).
  Distributing a mod folder whose atlas derives from third-party art needs that party's
  permission. The clean-room path: `extract_atlas(source="bundle")` → repaint → `deploy_atlas` —
  that base is your own game's vanilla atlas, same category as every derived asset above.

## What about the engine bundle's SFX probes (runtime process-memory reads)?

The custom‑Memoria engine bundle introduces a category nothing above covers: **reading the game's own
live process memory at runtime.** Engine patches **s52, s53, and s58** (in
[`memoria-patches/`](../../memoria-patches/README.md)), when explicitly armed via `Memoria.ini`
(`[SfxProbe] Enabled=1` / `[SfxHybrid] Enabled=1` — **both default OFF, and both ship off**), read
`FF9SpecialEffectPlugin.dll`'s in‑process state during a summon cast. The scope, documented per patch
in that README, is **staging/choreography only**:

- **What is read:** the summoned creature's root transform and its composed node matrices — the
  pose of the running cast. **Never** the per‑bone skeletal array (which would reconstruct stock
  animation data), no asset bytes are read out, no DLL is patched, and no export function is called.
- **Where it goes:** diagnostic text/JSON logs on the user's own machine, produced from the user's
  own running copy of the game — the same class as the camera‑track instrumentation the probes sit
  beside.
- **What is distributed:** nothing. Nothing read is ever redistributed, and the kit's shipped
  artifacts contain none of it.

## What about the headless effect host (running your own effect plugin)?

The kit's headless effect host (`ff9mapkit/sfxhost/`, the player behind the `summon-view` cast export,
[`studies/summon-viewing-export/PLAN.md`](../../studies/summon-viewing-export/PLAN.md)) runs
**your own** `FF9SpecialEffectPlugin.dll` outside the game, so a stock summon's effect can be played
and recorded without launching FF9. It is opt-in, Windows x64 only, and has three rules:

- **The plugin stays yours and stays put.** It is copied, with the two C runtime DLLs it links
  against, from **your** install into a per-user cache outside any git tree
  (`%LOCALAPPDATA%\ff9mapkit\cache\sfxplugin\`), and loaded there in a throw-away child process that
  dies with its parent. It is never committed, never patched (on disk or in memory beyond the two
  words below), never redistributed. Only a build whose sha256 is pinned in `ff9mapkit/sfxplugin.py`
  is run, and the loaded image's PE identity is checked against that pin before any memory access.
- **Exactly two writes at pinned offsets, both into the child's own copy:** the effect programs'
  random generator word, only when a run asks for a roll other than 0; and the summon record's
  body-hide mask (the same field the engine's s58 hybrid drive writes), only for the creature-hidden
  particle run of the viewing plan (no command makes that run yet). Besides those, the host only
  answers the plugin's own callback requests (a position, an angle, a size, a bone's stance, a
  `STORE_IMAGE` copy of its emulated VRAM) into the buffers the plugin hands it, as Memoria's battle
  callback does. Nothing else in the plugin's memory is written.
- **What it reads, and where that goes.** Per frame: the primitives the plugin emits, the GTE camera
  (view matrix, focal distance, screen offsets), and the summon slot. The viewing export goes one
  step past the engine probes above: it reads the creature's **per-bone** world matrices (not just its
  root), its anchor, and where this tick's packet buffer begins and ends (to tell a bone block drawn now
  from a stale one), because a view of the cast needs the pose the plugin drew. To place the effect's
  **props** (recorded by default since they joined the cast; `--no-props` leaves these out) it also
  reads, per frame: the packet arena (where it starts, where each polygon packet lies in it, the view word,
  and the bytes between the packets, where the plugin leaves each prop's matrix), the active effect slots
  (their fields, anchor and last-draw matrices), each model the plugin draws
  as it sits in memory (its header, mesh descriptors and vertex positions), and the plugin's VRAM work:
  a log of its texture uploads and moves, the raw bytes of each upload, and a hash of the emulated VRAM
  per frame. That is the same class of data `summon-export` already decodes from the container (the
  creature's clips, the models, the texture pages), and it has the same destination: files on your
  machine only, written through `summons.export.assert_local_only` (never the repo, a mod folder or the
  install). A capture also embeds the container it played (a stock one is your game's data), so an export
  needs nothing else; it stays on your machine with the rest. Captures (`.ff9cast`) and staged DLLs are
  tripwire classes in `tests/test_provenance_tripwire.py`.
  **The props' page images** (the cast's look, on by default; `--no-look` writes none) are decoded by the
  export from that capture alone: the VRAM replayed from its own log, one whole 256x256 page per page and
  palette the game drew a prop with, written into the cast `.glb` beside the creature's decoded texture
  pages. They are your game's art and go where the cast goes: your machine only, through the same
  `assert_local_only` guard, never committed or shared. The kit ships no page and no texel; its tests
  decode synthetic VRAM the tests build themselves. What the export ports from Memoria to decide each
  face's blend (the batching rule and the `PLAY_PARAM` table above) is Memoria's code under its MIT
  notice, not game data.

## What about the co-op guest-traversal table?

Engine patch s156 lets a following co-op guest climb a stock ladder or take a stock jump on its own
copy of the room, but only when the bytes it is about to run are the ones the kit verified. The kit's
record of those bytes is `data/guest_traversal.json` (package data), and its engine twin is the
generated `Memoria/Netsync/NetSyncGuestLocalTable.cs`, created by the s156 patch and replaced whole by s157's
re-capture. Neither holds game bytes:

- **What they hold:** field ids, entry and tag indices, byte lengths, and **CRC‑32 digests** of the
  stock `.eb` functions a press runs. Every function is 8 bytes or longer (the generator refuses a
  shorter one), and CRC‑32 can be inverted only on inputs of 4 bytes or fewer, so no digest can be
  turned back into its function. The JSON also records each source `.eb` file's SHA‑1, Memoria's
  open‑source EVT script names, and the ids of the rows it refuses or waives with a kit‑written reason.
  The shared selftest vectors are kit‑authored byte strings.
- **Where they come from:** `py -m ff9mapkit.guest_traversal --write` re-derives the JSON from
  **your** install, read‑only, and rewrites the engine's `.cs` too only when given its path with
  `--cs <path to NetSyncGuestLocalTable.cs>`. It reads `StreamingAssets/p0data*.bin` through UnityPy and never writes into the
  install. `--check` (the default) re-derives the table in memory and diffs it against the committed
  copy. The install‑gated pin `tests/test_guest_traversal_install.py` runs the same comparison.

## For maintainers

`python -m ff9mapkit.data._regen_provenance` (run against a **vanilla** install) re‑authors the
patches + manifest and verifies they reproduce the current assets byte‑for‑byte. The wheel
`package-data` is a deliberate list of provenance-clean, kit-authored files (the provenance patches
and manifest, the curated catalogs, the guest-traversal table and the like; see `pyproject.toml`),
never a glob over `data/`, so a build can never bundle FF9 bytes, even on a machine where
`extract-templates` has been run.
