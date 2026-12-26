# Tutorials

Most tutorials use the **Workspace**, the Dream World IX desktop app. Track C and the few marked
*command line* use the terminal instead. Before you start any of them, install Dream World IX and
finish the setup rows of its Home checklist ([SETUP.md](../../../SETUP.md) §2–§3).

## The core track — start here

You build one mod in the Workspace. Each step adds to the mod from the step before, and ends with
something you can check in the game.

| # | Step | Result |
|---|---|---|
| S1 | [Fork and deploy a field](s1-fork-and-deploy.md) | A forked room in-game under your own id |
| S2 | [Add an NPC and dialogue](s2-add-an-npc.md) | A talking NPC, and the edit → deploy → reload loop |
| S3 | [Connect two fields with gateways](s3-gateways.md) | Two rooms, walkable both ways |
| S4 | [Story flags: a chest and a gated NPC](s4-story-flags.md) | A chest that stays opened, and an NPC who appears after it |
| S5 | [A cutscene and music](s5-cutscene-and-music.md) | A scene that plays once, and field music of your choice |
| S6 | [Random encounters](s6-encounters.md) | Random battles, with a rate you set |
| S7 | [Package a campaign](s7-package-a-campaign.md) | A campaign, a New Game entry, and a zip to share |
| S8 | [Give your stories a hub](s8-give-your-stories-a-hub.md) | A room that your stories start from and lead back to |

## Track C — the command line (advanced)

The core track's work done from a terminal, for scripting and expert use. Reference:
[CLI.md](../CLI.md).

| # | Step | Result |
|---|---|---|
| C1 | [The CLI: fork, edit, deploy](c1-cli-fork-edit-deploy.md) | S1–S2's build, done from the terminal |
| C2 | [`field.toml` by hand](c2-field-toml-by-hand.md) | Read and write the project file directly |
| C3 | [Deploy automation](c3-deploy-automation.md) | Slots, reverts, mod-folder resolution, relaunch rules |
| C4 | [The GUI ↔ CLI bridge](c4-gui-cli-bridge.md) | The command behind each main Workspace action |

## Standalone tutorials

Each of these has one goal and can be done on its own. They use the Workspace where it has the
controls, and most end with the matching commands. The ones marked *command line* are taught from
the terminal.

| # | Tutorial | Goal | Needs |
|---|---|---|---|
| 01 | [First fork](01-first-fork.md) | *Command line.* Fork a real field, add an NPC, play it. Replaced by [S1](s1-fork-and-deploy.md) / [C1](c1-cli-fork-edit-deploy.md); kept for how a mod folder is registered | UnityPy |
| 02 | [The dev loop](02-dev-loop.md) | Moved — now C3 above | |
| 03 | [Original-art field](03-original-art-field.md) | A from-scratch field with your own painted background | an image editor |
| 04 | [Fork a region into a campaign](04-campaign.md) | *Command line.* Fork a connected slice of FF9 into one mod. In the Workspace, see 07 | UnityPy |
| 05 | [Put a campaign into a hub](05-journey.md) | *Command line.* Put a campaign into a hub, the room that stories start from and lead back to. In the Workspace, see S8 | a campaign from 04 |
| 06 | [One field in the Workspace](06-gui-field.md) | Moved — now S1 + S2 above | |
| 07 | [Fork FF9 in the Workspace](07-gui-journey.md) | Fork a multi-arc slice of the game into campaigns and a story, edit a line, deploy | the engine bundle |
| 08 | [Dialogue choices & a cutscene](08-dialogue-cutscene.md) | A branching choice menu + a scripted actor scene | a field from S1 or 03 |
| 09 | [Custom battle background](09-battle-background.md) | Fork a 3D battle map, retexture/reshape it, fight in it | Blender |
| 10 | [Edit a character model](10-custom-model.md) | Round-trip a model through Blender (mesh + textures) in Assets ▸ Models | Blender 4.2+ |
| 11 | [Transplant a model onto a summon](11-summon-transplant.md) | *Command line.* Put your own model on a stock summon's bones and camera, using Blender | Blender 4.2+; one of its two methods (hybrid) needs the engine bundle |
| 12 | [Create a creature from scratch](12-creature-from-scratch.md) | *Command line.* An original mesh, rig and animations under a new model id, placed as an NPC | UnityPy |
| 13 | [Edit an animation](../ANIMATION_EDITING.md) | *Command line* (Assets ▸ Models has the same buttons: **Dump editable clips…**, **Export .glb…**, **Import model**). Keyframe-edit a real animation clip in Blender | Blender 4.2+ |
| 14 | [Recolour and reframe a stock summon](14-summon-reskin-rescore.md) | Edit a stock summon's colours in Battles ▸ Summons, and its camera and textures from the command line | Nothing extra: stock Memoria works |
| 15 | [A new playable character](15-playable-character.md) | Recruit a new party member (Editor ▸ Playables) with their own name, stats, model and command menu | |
| 16 | [A custom continent on the overworld](16-custom-continent.md) | Deploy the example four-island archipelago, walk it, and add to it in Maps ▸ World | the engine bundle |
| 17 | [Play FF9 together: co-op](17-coop.md) | Host a session in the Workspace; a friend on another PC joins and follows your screens and battles | the engine bundle on both PCs |
| 18 | [Remix a real field](18-remix-a-real-field.md) | Fork a story room and change it: choose the fork mode and the story beat, add to it, edit its lines, re-route its doors | the engine bundle |

Topics without a tutorial yet, and where to read about them:

- **World map: coasts, landmarks, fights and boats** (**Maps ▸ World** ▸ **Edit the map** has *Shape a coast*, *Carry a coast*, *Add a landmark*, *Set the fights* and *Add a boat*) — [OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md) · [OVERWORLD_ENGINE.md](../OVERWORLD_ENGINE.md). Tutorial 16 covers a continent.
- **Custom music and sound effects** (the **Assets ▸ Sounds** tab plays every track and imports your own) — [S5 §2 — Field music](s5-cutscene-and-music.md#2-field-music) · [FEATURES.md §Audio & video](../FEATURES.md#audio--video)
- **Items, equipment and saves** (the **Play ▸ Story State** and **Play ▸ Item & Equip** tabs edit a real save) — item text and shops: [FORMAT.md](../FORMAT.md) · [CLI.md](../CLI.md#command-reference)
- **World map from the command line** (continents, islands, mountains, offline renders, reloading) — [OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md)
- **Field particle effects (SPS)** — [SPS.md](../SPS.md)
- **Active Time Events (ATEs)** — [ATE_SYSTEM.md](../ATE_SYSTEM.md)
- **Battle tuning** (enemy stats, AI and difficulty; the **Battles ▸ Battle** tab) — [BATTLE_DESIGN.md](../BATTLE_DESIGN.md)
- **MOGNET (moogle mail)** (`[savepoint.mognet]`) — [SAVEPOINT.md](../SAVEPOINT.md)
- **NPC behavior** (patrols, waves of enemies, minigames; the **Fields ▸ Behavior** tab) — [BEHAVIOR.md](../BEHAVIOR.md)
- **Save points and props** (`[[savepoint]]` / `[[prop]]`) — [SAVEPOINT.md](../SAVEPOINT.md) · [props](../FORMAT.md#prop-optional-repeatable)
