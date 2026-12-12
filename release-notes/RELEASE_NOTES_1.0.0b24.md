# Dream World IX 1.0.0b24 — Overworld Editing, New Memoria Stable, Map Editor Revamps, and more

> 1.0.0b24 is the release that was tagged as 1.0.0b23: that tag's CI run found a Linux-only bug and nothing shipped under it. Same content, plus the fixes listed in the CHANGELOG.

**Dream World IX** is a modding toolkit for the [Memoria engine](https://github.com/Albeoris/Memoria) (Steam/GOG FF9).

This update moves the engine onto Memoria's November 2026 release, turns the World tab into a 3D overworld editor, and adds new cutscene and room tools, a reworked Editor and a Sounds tab.

*Labels:* **playtested** = played by a person · **proven in game** = run by the automated in-game test harness · **tested offline** = build and unit tests only.

## Upgrading? Read these first

- **The engine bundle is now built on Memoria v2026.11.09.** Update Memoria to that release first, then install this bundle. Older bundles (b22 and before) belong on the older Memoria; don't mix them. Updating Memoria from its launcher replaces the Dream World IX engine with stock Memoria, so reinstall the bundle afterwards.
- **Co-op has not been tested on two PCs on the new engine yet.** It passed our single-machine checks, but no real two-PC session has been played on it. Both players need this release's bundle: b22 and b24 games refuse to pair.
- **The new Memoria changed some data formats; the kit now reads and writes both.** Item, equipment, weapon, ability and character tables just work. `BattlePatch.txt` elements (enemy and attack) and enemy categories are written in the format your installed engine expects, so a built mod folder that patches them only works on one side of the change. To build for someone else's game, set `FF9MAPKIT_BATTLEPATCH=mask` (older) or `=list` (v2026.11.09 and newer). `weak = []` is now a build error on the new engine.
- **Update the Blender add-on to 0.9.37.**

## Highlights

### 🌍 The World tab edits the overworld in 3D *(needs engine bundle)*

- **The map is drawn in 3D**, and also as the game's camera sees it, on foot or from a vehicle. From there you can add an island (drawn by hand, up to 900u across), a whole prefab landmass, a forest, a mountain or a hill; carry a coast; move the river; sink an island; reshape the ground; and place an enterable landmark with its name. *(proven in game)*
- **Every edit is a draft** with undo, redo, save and open, and **Promote** puts it in the game. A change can also wait for the story: ground, buildings and entrances that switch when a story flag is set, with a Before/After view.
- **Start a blank world**: a third overworld that begins as open sea, so you can create your own world map from scratch. *(playtested)*

### 🎬 Scenes that start themselves *(no engine patch)*

- **New scene steps:** move the camera to a marker or an NPC, flash the screen, shake it, and hide or show an actor *(proven in game)*, and play a sound *(tested offline)*.
- **New ways to start a scene:** when the player walks into a floor zone or presses there, or talks to an NPC. *(proven in game)*
- **The Cutscene tab was redone**: the cast is its own row, the stage draws the room's walls and what starts the scene, each step reads as a sentence, and a problem shows on the step it is about.
- **`story.toml`** holds a campaign's script as data: `ff9mapkit story lint` checks it, and the Workspace's new **Screenplay** tab reads, edits and reviews it. *(tested offline)*

### 🏡 Rooms that change

- **`[[mechanism]]`**: levers, lamps and bells that show or hide art, open or close floor, and are remembered after battles and saves. *(proven in game)*
- **Footstep surfaces and door strips** on the walkmesh: forks keep the real room's, and novel fields can paint their own with `[[surface]]`. *(proven in game; the alternate footsteps playtested)*
- **Closed exits** (`[[gateway]] blocked = true`) turn the player back instead of warping, the way Dali does. `import --close-exits` closes every exit of an editable, native or BG-borrow fork so it can't leak into the live game.
- **Also:** starting gear and starting levels on first entry *(playtested)*; `[[bed]]` for a free (or paid) full rest, and a story flag that switches a room's random battles off or on *(both tested offline)*.

### ⚔️ Characters and battles

- **Up to 52 custom playable characters** (was 4). They can now equip gear *(tested offline)* and be renamed, on stock Memoria. On the engine bundle, a story flag can put one on the bench, and the story's party resets no longer drop them *(proven in game)*.
- **`ff9mapkit battle-sim`** fights a battle outside the game a thousand times and reports win rate, length and cost, so you can tune a fight before you build it. *(checked against recorded fights)*
- **A battle map can have a light layer**: the game's own additive glow, for lamps, shafts of light and flames. *(proven in game)*

### 🖥️ The Workspace: edit the room visually, browse game sounds

- **The Editor shows the room beside the form.** Click an NPC, prop, spawn or zone on the art to open its form, drag it to move it, and switch to a top-down map with **Art | Map**. The Place tab's tools moved here.
- **A new Sounds tab** lists every music track, sound effect, ambience and movie-audio track in your install (about 3,200), plays them in the app with a loop option, and files each under one of twenty categories. Most unnamed sounds now say what they are, from where the game uses them.
- **Smaller things:** facing is a compass that follows the camera, renaming a row updates the rows that name it, rows with a problem are marked in the project tree, and the forms are split into sections with Save pinned underneath.

### 🐉 Summons, from the inside

- **`summon-view`** opens a stock summon's cast in Blender, through the game's own camera, with the creature and its textured props.
- **The Workspace's Summons tab** looks inside a stock summon and recolours it.
- **`summon-retime`** makes one phase of a summon's cinematic longer or shorter. *(a retime was cast in game)*

### 🎮 Co-op *(BETA, needs engine bundle)*

> **Not yet tested on two PCs on the new engine.** Everything below except the world-map walk and the guest menu was proven on two PCs on the old engine; those two have only ever run on one PC.

- **The guest climbs ladders and takes jumps on its own** copy of the room instead of waiting for a warp, and sees the host's Active Time Events and chest opens.
- **On the world map, the guest follows the host out**, and can walk its own copy on foot beside the host (not into towns, and both PCs need the same world map). The guest's Menu now opens the main menu, view only.
- **Fixes:** the guest no longer appears twice in story scenes, a 3x-speed host no longer leaves the guest behind (both PCs need the same speed settings), the guest lands right behind the host on a field change, leaving co-op returns the guest to its own game, co-op setup no longer loses a `Memoria.ini` mod list, and the bridge no longer drops its relay connection every 25 seconds or so.

## Also new, and fixed

- **`ff9mapkit doctor`** and Setup & Health name the installed engine.
- **Checks:** Check warns when two rows stand too close to walk past, chests and once-flags get their flags filled in for you, and `lint` warns about a layer PNG's 1-pixel edge line.
- **Fixed:** a chest no longer loses its item when the bag is full, choice menus appear fully drawn, a save moogle's menu comes back after saving, `[difficulty]` no longer breaks scripted boss fights, and on the engine bundle, a custom field entered from a field of a different width no longer sits 22 screen pixels off its actors.

## Engine bundle

**Rebuilt this release:** `dwix-custom-memoria-1.0.0b24.zip`, a from-source build of the full patch stack, **now on Memoria v2026.11.09** (it was on Memoria's July 2025 source). New since b22: the co-op rounds above (protocol v15), custom characters that stay on the bench, a fix for the first-entry offset, a fix for a stock Memoria bug that held custom FBX files open, and a **DREAM WORLD IX** badge in the Memoria launcher that names the installed engine. The Journal menu, the in-game test harness and the story-write recorder still ride along switched off; co-op stays off until `[Netsync]` is configured.

**Do you need it?** A **novel** field needs no engine patch. Forks, overworld editing, custom-character bench flags, and co-op need the bundle. Anyone can rebuild it from `memoria-patches/` ([ENGINE.md](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/ENGINE.md)).

## Getting started

- **Windows:** grab the installer `.exe` from the release assets — it bootstraps everything, and can optionally install the engine patches (backed-up, version-aware).
- **From PyPI:** `uv tool install "ff9mapkit[gui,assets,save]"` then `ff9mapkit setup`. **Already installed?** `uv tool upgrade ff9mapkit`, update Memoria to v2026.11.09, then reinstall the engine bundle and the Blender add-on (**0.9.37**).
- [SETUP.md](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/SETUP.md) has the full walkthrough · every change: [CHANGELOG.md](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/CHANGELOG.md) · [known issues](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/KNOWN_ISSUES.md).

## Provenance

Dream World IX ships **NO** FINAL FANTASY IX game data. It operates only on a copy of the game **you** already own, reading and patching your local install at build time. Base templates are regenerated from your own install via `ff9mapkit extract-templates`; no Square-Enix bytes are distributed, apart from the small, owner-granted exceptions listed in [PROVENANCE.md](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/PROVENANCE.md). This is an unofficial, fan-made toolkit and is **not affiliated with, endorsed by, or associated with Square Enix**.

## License

Dream World IX / `ff9mapkit` is released under the **MIT License** (© 2026 GameJawnsInc). The bundled engine patches modify [Memoria](https://github.com/Albeoris/Memoria), which is likewise MIT-licensed (© Albeoris).
