# Dream World IX Manual

Build brand-new FINAL FANTASY IX content — fields, campaigns, worlds, characters, battles — from
declarative TOML, a Python CLI, and a desktop Workspace. This manual is the explorable form of the
repository's documentation: same sources, plus a generated CLI reference and GUI screenshots.

## Pick a task

| I want to… | Start here |
|---|---|
| Set the toolkit up | [Setup](SETUP.md) |
| See what's possible — or get a random idea | [What can I do?](docsite/pages/what-can-i-do.md) |
| Build my first mod (GUI, start here) | [S1 — Fork and deploy a field](ff9mapkit/docs/tutorials/s1-fork-and-deploy.md) · [the core track](ff9mapkit/docs/tutorials/README.md) |
| Do the same from the terminal (CLI) | [C1 — The CLI: fork, edit, deploy](ff9mapkit/docs/tutorials/c1-cli-fork-edit-deploy.md) |
| Learn the edit → deploy → reload loop | [C3 — Deploy automation](ff9mapkit/docs/tutorials/c3-deploy-automation.md) |
| Build a field from scratch, with original art | [Tutorial 03 — an original-art field](ff9mapkit/docs/tutorials/03-original-art-field.md) |
| Chain fields into a campaign or journey | [Tutorial 04](ff9mapkit/docs/tutorials/04-campaign.md) · [Tutorial 05](ff9mapkit/docs/tutorials/05-journey.md) |
| Write dialogue and cutscenes | [Tutorial 08](ff9mapkit/docs/tutorials/08-dialogue-cutscene.md) |
| Add custom music or SFX | [S5 §2 — Field music](ff9mapkit/docs/tutorials/s5-cutscene-and-music.md#2-field-music) |
| Add custom 3D models, or a from-scratch creature | [Tutorial 10](ff9mapkit/docs/tutorials/10-custom-model.md) · [Tutorial 12](ff9mapkit/docs/tutorials/12-creature-from-scratch.md) |
| Model a scene or walkmesh in Blender | [The Blender add-on](ff9mapkit/blender/README.md) |
| Add a new playable character | [Tutorial 15 — a new playable character](ff9mapkit/docs/tutorials/15-playable-character.md) |
| Fork or retexture a 3D battle background | [Tutorial 09](ff9mapkit/docs/tutorials/09-battle-background.md) |
| Transplant or reskin/rescore a summon, or view its cast in Blender | [Tutorial 11](ff9mapkit/docs/tutorials/11-summon-transplant.md) · [Tutorial 14](ff9mapkit/docs/tutorials/14-summon-reskin-rescore.md) · [SUMMONS §`summon-view`](ff9mapkit/docs/SUMMONS.md#view-a-stock-summons-cast-in-blender--summon-view-view-only) |
| Build a custom overworld or island | [Tutorial 16 — a custom continent](ff9mapkit/docs/tutorials/16-custom-continent.md) |
| Tune battle difficulty or enemy AI | [BATTLE_DESIGN.md](ff9mapkit/docs/BATTLE_DESIGN.md) |
| Add shops, or tune items & equipment | [FORMAT §`[[shop]]`](ff9mapkit/docs/FORMAT.md#shop--a-custom-shop-inventory--opener) |
| Try two-player co-op (experimental) | [FEATURES.md §Multiplayer](ff9mapkit/docs/FEATURES.md#multiplayer-experimental) |
| Look up a `field.toml` block | [`field.toml` reference](ff9mapkit/docs/FORMAT.md) |
| Look up a CLI verb | [CLI reference](reference/cli/index.html) |
| Fix something that broke | [Troubleshooting](ff9mapkit/docs/TROUBLESHOOTING.md) · [Known issues](ff9mapkit/docs/KNOWN_ISSUES.md) |

## The authoring surfaces

- **`field.toml`** — the declarative language: one file describes a field's camera, walkmesh,
  NPCs, dialogue, gateways, events. The [reference](ff9mapkit/docs/FORMAT.md) documents every
  block.
- **The Blender add-on** — the spatial surface: camera, walkmesh, and scene markers authored in
  Blender as `scene.toml`, merged with `field.toml` at build
  ([add-on guide](ff9mapkit/blender/README.md)).
- **The CLI** — `ff9mapkit` with over a hundred subcommands for importing, building, linting, and
  deploying. The [CLI reference](reference/cli/index.html) is generated from the argument parser
  itself, so it cannot drift from the code.
- **The Workspace** — the desktop GUI over the same engine. GUI tutorial screenshots in this
  manual are rendered by the toolkit's own headless harness and regenerate on demand, so they
  track the real interface.

## How this manual stays honest

Every internal link and anchor is verified at build time — a broken link fails the build.
