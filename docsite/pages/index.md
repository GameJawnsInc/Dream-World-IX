# Dream World IX Manual

Build brand-new FINAL FANTASY IX content — fields, campaigns, worlds, characters, battles — in the
**Workspace**, the Dream World IX desktop app. This manual is the explorable form of the
repository's documentation: same sources, plus Workspace screenshots and, for experts, a generated
command-line reference.

## Pick a task

| I want to… | Start here |
|---|---|
| Install and open the Workspace | [Setup](SETUP.md) |
| See what's possible — or get a random idea | [What can I do?](docsite/pages/what-can-i-do.md) |
| Build my first mod (start here) | [S1 — Fork and deploy a field](ff9mapkit/docs/tutorials/s1-fork-and-deploy.md) · [the core track](ff9mapkit/docs/tutorials/README.md) |
| Learn the edit → deploy → reload loop | [S2 — Add an NPC and dialogue](ff9mapkit/docs/tutorials/s2-add-an-npc.md) |
| Build a field from scratch, with original art | [Tutorial 03 — an original-art field](ff9mapkit/docs/tutorials/03-original-art-field.md) |
| Chain fields into a campaign or story | [S7 — Package a campaign](ff9mapkit/docs/tutorials/s7-package-a-campaign.md) · [Tutorial 07 — fork FF9 in the Workspace](ff9mapkit/docs/tutorials/07-gui-journey.md) |
| Offer several stories in one mod | [S8 — Give your stories a hub](ff9mapkit/docs/tutorials/s8-give-your-stories-a-hub.md) · [The hub and its stories](ff9mapkit/docs/JOURNEYS.md) |
| Write dialogue and cutscenes | [Tutorial 08](ff9mapkit/docs/tutorials/08-dialogue-cutscene.md) |
| Add custom music or SFX | **Assets ▸ Sounds** (*Replace with my audio…* / *Add as a new track…*) · [S5 §2 — Field music](ff9mapkit/docs/tutorials/s5-cutscene-and-music.md#2-field-music) |
| Add custom 3D models, or a from-scratch creature | [Tutorial 10](ff9mapkit/docs/tutorials/10-custom-model.md) · [Tutorial 12](ff9mapkit/docs/tutorials/12-creature-from-scratch.md) (command line, source checkout) |
| Model a scene or walkmesh in Blender | [The Blender add-on](ff9mapkit/blender/README.md) |
| Add a new playable character | [Tutorial 15 — a new playable character](ff9mapkit/docs/tutorials/15-playable-character.md) |
| Fork or retexture a 3D battle background | [Tutorial 09](ff9mapkit/docs/tutorials/09-battle-background.md) |
| Transplant or reskin/rescore a summon, or view its cast in Blender | [Tutorial 11](ff9mapkit/docs/tutorials/11-summon-transplant.md) · [Tutorial 14](ff9mapkit/docs/tutorials/14-summon-reskin-rescore.md) · [SUMMONS §`summon-view`](ff9mapkit/docs/SUMMONS.md#view-a-stock-summons-cast-in-blender--summon-view-view-only) |
| Build a custom overworld or island | [Tutorial 16 — a custom continent](ff9mapkit/docs/tutorials/16-custom-continent.md) |
| Tune battle difficulty or enemy AI | The Workspace's **Battles ▸ Battle** tab · [BATTLE_DESIGN.md](ff9mapkit/docs/BATTLE_DESIGN.md) |
| Add shops, or tune items & equipment | [FORMAT §`[[shop]]`](ff9mapkit/docs/FORMAT.md#shop--a-custom-shop-inventory--opener) |
| Try two-player co-op (experimental) | [Tutorial 17 — co-op](ff9mapkit/docs/tutorials/17-coop.md) |
| Look up a `field.toml` block | [`field.toml` reference](ff9mapkit/docs/FORMAT.md) |
| Work from the terminal (advanced) | [C1 — The CLI: fork, edit, deploy](ff9mapkit/docs/tutorials/c1-cli-fork-edit-deploy.md) · [the command-line reference](ff9mapkit/docs/CLI.md) · [every verb](reference/cli/index.html) |
| Fix something that broke | [Troubleshooting](ff9mapkit/docs/TROUBLESHOOTING.md) · [Known issues](ff9mapkit/docs/KNOWN_ISSUES.md) |

## The authoring surfaces

- **The Workspace** — the desktop app, and the main way in: fork, edit with forms, deploy with one
  key. Its screenshots in this manual are rendered by the toolkit's own headless harness and
  regenerate on demand, so they track the real interface.
- **The Blender add-on** — the spatial surface: camera, walkmesh, and scene markers authored in
  Blender as `scene.toml`, merged with the field at build
  ([add-on guide](ff9mapkit/blender/README.md)).
- **`field.toml`** — the project file the Workspace's forms write: one file describes a field's
  camera, walkmesh, NPCs, dialogue, gateways, events. The [reference](ff9mapkit/docs/FORMAT.md)
  documents every block, for anyone editing it by hand.
- **The command line** (advanced) — `ff9mapkit`, the same engine from a terminal, for scripting.
  The [reference](ff9mapkit/docs/CLI.md) groups it by task; the [verb index](reference/cli/index.html)
  is generated from the argument parser itself, so it cannot drift from the code.

## How this manual stays honest

Every internal link and anchor is verified at build time — a broken link fails the build.
