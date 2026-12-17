# Tutorials

The tutorials are written for the **Workspace**, the Dream World IX desktop app (Track C and the
few marked *command line* use the terminal instead). Prerequisite for all of them: Dream World IX installed and its Home checklist's setup rows done
([SETUP.md](../../../SETUP.md) §2–§3).

## The core track — start here

One continuing build in the Workspace GUI: each step extends the mod made in the previous one,
and ends with a verifiable result in the game.

| # | Step | Result |
|---|---|---|
| S1 | [Fork and deploy a field](s1-fork-and-deploy.md) | A forked room in-game under your own id |
| S2 | [Add an NPC and dialogue](s2-add-an-npc.md) | A talking NPC; the edit → deploy → reload loop |
| S3 | [Connect two fields with gateways](s3-gateways.md) | Two rooms, walkable both ways |
| S4 | [Story flags: a chest and a gated NPC](s4-story-flags.md) | Save-persistent state |
| S5 | [A cutscene and music](s5-cutscene-and-music.md) | A once-only entry scene + a BGM pick |
| S6 | [Random encounters](s6-encounters.md) | Battles: scene pool + frequency |
| S7 | [Package a campaign](s7-package-a-campaign.md) | A campaign, a New Game entry, a distributable zip |

## Track C — the command line (advanced)

The same competence as the core track, from a terminal — for scripting and expert use. Reference:
[CLI.md](../CLI.md).

| # | Step | Result |
|---|---|---|
| C1 | [The CLI: fork, edit, deploy](c1-cli-fork-edit-deploy.md) | S1–S2's build, done from the terminal |
| C2 | [`field.toml` by hand](c2-field-toml-by-hand.md) | Read and write the project file directly |
| C3 | [Deploy automation](c3-deploy-automation.md) | Slots, reverts, mod-folder resolution, relaunch rules |
| C4 | [The GUI ↔ CLI bridge](c4-gui-cli-bridge.md) | Every Workspace action mapped to its verb |

## Standalone tutorials

Single-goal walkthroughs, each independently completable, done in the Workspace where it has the
controls; each ends with its command-line equivalents for experts. A few deep topics (marked
*command line*) have no Workspace controls yet and are taught from the terminal.

| # | Tutorial | Goal | Needs |
|---|---|---|---|
| 01 | [First fork](01-first-fork.md) | *Command line.* Fork a real field, add an NPC, play it — superseded by [S1](s1-fork-and-deploy.md) / [C1](c1-cli-fork-edit-deploy.md), kept for its install-folder-registration detail | UnityPy |
| 02 | [The dev loop](02-dev-loop.md) | Moved — now C3 above | |
| 03 | [Original-art field](03-original-art-field.md) | A from-scratch field with your own painted background | an image editor |
| 04 | [Fork a region into a campaign](04-campaign.md) | *Command line.* Fork a connected slice of FF9 into one mod — in the Workspace, see 07 | UnityPy |
| 05 | [Assemble a journey](05-journey.md) | *Command line.* Chain campaigns behind a World-Hub selector, wire New Game — in the Workspace, see 07 | campaigns from 04 |
| 06 | [One field in the Workspace](06-gui-field.md) | Moved — now S1 + S2 above | |
| 07 | [Fork FF9 in the Workspace](07-gui-journey.md) | Fork a multi-arc slice of the game into campaigns and a journey, edit a line, deploy | the engine bundle |
| 08 | [Dialogue choices & a cutscene](08-dialogue-cutscene.md) | A branching choice menu + a scripted actor scene | a field from S1 or 03 |
| 09 | [Custom battle background](09-battle-background.md) | Fork a 3D battle map, retexture/reshape it, fight in it | Blender |
| 10 | [Edit a character model](10-custom-model.md) | Round-trip a model through Blender (mesh + textures) in Assets ▸ Models | Blender 4.2+ |
| 11 | [Transplant a model onto a summon](11-summon-transplant.md) | *Command line.* Wear a stock summon's real bones/camera with your own model (Blender round-trip) | Blender 4.2+; hybrid lane needs the custom engine bundle |
| 12 | [Create a creature from scratch](12-creature-from-scratch.md) | *Command line.* An original mesh + rig + animset on a minted id, placed as an NPC | UnityPy |
| 13 | [Edit an animation](../ANIMATION_EDITING.md) | *Command line* (Assets ▸ Models has the same buttons: **Dump editable clips…**, **Export .glb…**, **Import model**). Keyframe-edit a real animation clip in Blender | Blender 4.2+ |
| 14 | [Recolour and reframe a stock summon](14-summon-reskin-rescore.md) | Edit a stock summon's palette in place in Battles ▸ Summons; its camera and texture pages from the command line | none — stock Memoria |
| 15 | [A new playable character](15-playable-character.md) | Recruit a genuinely new party member (Editor ▸ Playables) — own name, stats, model, command menu; zero DLL | |
| 16 | [A custom continent on the overworld](16-custom-continent.md) | Deploy the proven four-island archipelago, walk it, grow it in Maps ▸ World | the engine bundle |
| 17 | [Play FF9 together: co-op](17-coop.md) | Two PCs, one story: host a session in the Workspace, a friend joins and follows your screens and battles | the engine bundle on both PCs |
| 18 | [Remix a real field](18-remix-a-real-field.md) | Fork a story room and steer it: read it first, choose the mode and the story beat, add to it, edit its own lines, re-route its doors | the engine bundle |

Pillars without a tutorial yet (reference docs instead):

- **Coast/beach/cliff morphing and overworld entrances** (**Maps ▸ World** ▸ **Edit the map** has *Shape a coast*, *Carry a coast*, *Add a landmark*, *Set the fights* and *Add a boat*; tutorial 16 covers a continent) — [OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md) · [OVERWORLD_ENGINE.md](../OVERWORLD_ENGINE.md)
- **Custom music / SFX** — the **Assets ▸ Sounds** tab plays every track and imports your own; [S5 §2 — Field music](s5-cutscene-and-music.md#2-field-music) · [FEATURES.md §Audio & video](../FEATURES.md#audio--video)
- **Items / equipment / saves** — the **Play ▸ Story State** and **Play ▸ Item & Equip** tabs edit a real save; item text and shops: [FORMAT.md](../FORMAT.md) · [CLI.md](../CLI.md#command-reference)
- **Custom overworld** (continents, islands, relief, offline renders, the ~1s reload loop) — [OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md)
- **SPS field particles** — [SPS.md](../SPS.md) · **ATEs** — [ATE_SYSTEM.md](../ATE_SYSTEM.md)
- **Battle tuning** (enemy stats/AI/encounter difficulty, distinct from battle backgrounds; the **Battles ▸ Battle** tab) — [BATTLE_DESIGN.md](../BATTLE_DESIGN.md)
- **MOGNET (moogle mail)** (`[savepoint.mognet]`) — [SAVEPOINT.md](../SAVEPOINT.md)
- **Behavior-tree / looping actor AI** (patrols, waves, Fort Condor; the **Fields ▸ Behavior** tab) — [BEHAVIOR.md](../BEHAVIOR.md)
- **Save points & props** (`[[savepoint]]` / `[[prop]]`) — [SAVEPOINT.md](../SAVEPOINT.md)
