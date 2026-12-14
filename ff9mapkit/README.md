# FF9 Map Kit (`ff9mapkit`)

Author custom *Final Fantasy IX* content (Steam/GOG, via the
[Memoria engine](https://github.com/Albeoris/Memoria)) from declarative TOML projects, compiled
into drop-in Memoria mods. Part of the **[Dream World IX](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/README.md)** project.

**Capabilities:** author any field camera from scratch (single / scrolling / multi-camera) with a
pixel-accurate paint guide · fork any of **~674 real fields** — camera, walkmesh, art, exits,
encounters, music, and (verbatim mode) the real script and dialogue · NPCs, dialogue choices,
gateways, events, story branching, cutscenes, shops, save points from one `field.toml` · custom
**3D battle backgrounds** + battle tuning · multi-field **campaigns** and **journeys** ·
custom **3D character models** (Blender round-trip) and **playable characters** · **overworld**
island/terrain/coast/entrance authoring · custom **music/SFX** · experimental two-player
**co-op** · save and story-state editing.

**The front door is the Workspace** — a desktop app (`ff9mapkit-workspace`) where you fork real
fields, edit them with forms, and deploy into the game with one key. Alongside it: the
[Blender add-on](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/blender/README.md) for cameras and walkable floors in 3D, and the `ff9mapkit`
command line for scripting and expert use.

## What it does

Given a `field.toml` describing one field — camera, painted background layers, walkmesh, NPCs,
dialogue, gateways, encounter, music — a build (the Workspace's **Deploy**, or `ff9mapkit build`)
emits everything a custom field needs:

- the background scene (`.bgx`/`.bgs` + overlay PNGs or atlas) and walkmesh (`.bgi`),
- the field event script (`.eb`) for all seven languages,
- dialogue text (`.mes`),
- the `DictionaryPatch` / `BattlePatch` registration + `ModDescription.xml`.

Battle maps (`battle.toml`), campaigns (`campaign.toml`), and journeys (`journeys.toml`) compile
the same way at their own scopes.

Two steps stay manual, matching how the original pre-rendered backgrounds were made: painting the
background art (over the kit's projected paint guide) and judging final in-game alignment. The
pipeline rationale is in [docs/PIPELINE.md](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/PIPELINE.md).

## Quickstart

On Windows, the easiest install is `DreamWorldIX-Setup.exe` from the project's
[Releases](https://github.com/GameJawnsInc/Dream-World-IX/releases) — it installs this package,
finds your FF9 install, and adds the Workspace to the Start menu. With Python 3.11+:

```powershell
pip install "ff9mapkit[gui,assets,save]"
ff9mapkit-workspace                      # open the Workspace; its Home screen finishes setup
```

Then follow [S1 — Fork and deploy a field](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/tutorials/s1-fork-and-deploy.md). Full setup →
[`SETUP.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/SETUP.md).

## The command line (advanced)

Every Workspace action is also an `ff9mapkit` command (150+ subcommands; `ff9mapkit -h` lists them),
for scripting, batch work, and a few deep verbs that have no button yet. Install notes, the manual
setup steps and the grouped reference: [`docs/CLI.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/CLI.md). The CLI tutorial track starts
at [C1](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/tutorials/c1-cli-fork-edit-deploy.md).

## Docs

- [`SETUP.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/SETUP.md) — install, first launch, a tour of the Workspace.
- [`docs/tutorials/`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/tutorials/README.md) — walkthroughs (start with
  [S1 — Fork and deploy a field](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/tutorials/s1-fork-and-deploy.md)).
- [`docs/CLI.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/CLI.md) — the command-line reference (advanced).
- [`docs/FEATURES.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/FEATURES.md) — the full capability list.
- [`docs/FORMAT.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/FORMAT.md) — the `field.toml` / `battle.toml` schema reference.
- [`docs/PIPELINE.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/PIPELINE.md) — the from-scratch authoring workflow.
- [`docs/ENGINE.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/ENGINE.md) — stock vs. patched Memoria; the engine bundle.
- [`docs/FORK_FIDELITY.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/FORK_FIDELITY.md) — what forks do and don't reproduce.
- [`docs/PROVENANCE.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/PROVENANCE.md) — the kit ships no game data; how base assets are
  regenerated from the local install.
- [`docs/TECHNICAL.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/TECHNICAL.md) — the reverse-engineered foundations (camera math,
  `.eb` format, import frame).
- [`docs/GLOSSARY.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/GLOSSARY.md) — terms used across the docs.
- [`docs/TROUBLESHOOTING.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/TROUBLESHOOTING.md) · [`docs/KNOWN_ISSUES.md`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/KNOWN_ISSUES.md)
- [`docs/gallery/`](https://github.com/GameJawnsInc/Dream-World-IX/tree/master/ff9mapkit/docs/gallery) — the planned in-game captures list.
- [`examples/`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/examples/README.md) — the worked examples (start with `SHOWCASE/`; they come with the source repo, not the pip install).
- [`blender/`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/blender/README.md) — the Blender add-on (camera, walkmesh, markers, model
  round-trip; Blender 4.2+/5.x).

## Validation

The package is organized by domain: `eb` (event-script codec + content injectors), `scene`
(camera math, `.bgx`/`.bgs`, `.bgi` walkmesh, paint guides), `build` (the `field.toml` compiler),
plus `battle/`, `world/`, `models/`, `content/`, deploy/journey orchestration, and the
`editor/`+`workspace/` front-ends.

Correctness is proven offline by a golden-master test suite: every codec
round-trips real install assets byte-for-byte (regenerated locally via `extract-templates` — the
repo ships none), and compiling the bundled examples reproduces in-game-verified output exactly.

From a source checkout's `ff9mapkit/` folder (a full run takes hours; run the test files for the area you changed):

```powershell
pip install -e ".[dev]"
py -m pytest -n 6
```
