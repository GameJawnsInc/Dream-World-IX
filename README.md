# Dream World IX

**A modding toolkit for building *Final Fantasy IX* content (built on [Memoria engine](https://github.com/Albeoris/Memoria)).**

## What can I make?

Dream World IX edits nearly every layer of FF9 (rooms, story, battles, characters, models, the world map,
music and saves) and mixes them in one mod. Some of what it's for:

**Build new places**
- Paint a background over a 3D camera with perspective guidelines, or trace one from any image
- Map the 3D space in Blender, then add ladders, jumps and moving platforms
- New islands and continents on the world map, faithful to the game's own coastlines, mountains, forests and rivers
- Towns and landmarks with nameplates
- An ocean-only blank world map template to create your own map from scratch
- Battle arenas: new 3D backgrounds, or edits of the existing ones

**Remix the original game**
- Fork any of its ~674 screens, or a whole town or dungeon at once, with art, doors, people and story logic intact
- Edit a forked room's game script
- Recolour, reframe and retime the stock summons; rescore any room or battle
- Re-stock the shops, re-balance the fights, retexture the world map

**Create your own storylines**
- Dialogue, choices, cutscenes with several actors, Active Time Events
- Story flags that change who appears, which doors open and what each scene says
- A screenplay written as data, read and reviewed in the Workspace, and checked before you build
- Point New Game at your opening room and share the whole campaign as one zip
- Several campaigns joined into a journey, picked from a hub at New Game

**Create active and lively scenes**
- NPCs with custom behavior trees: patrols, chases, daily routines
- Levers and switches, moving props, particle effects
- Save points with the real moogle menu and Mognet letters
- Shops and synthesis
- Ferrymen who sail the party to a port on the world map

**New characters and creatures**
- A new playable party member: name, stats, abilities, commands, battle model
- Any model, texture or animation edited in Blender, or a creature built from scratch
- Bone-map your own models onto the stock eidolons (experimental)

**Change how it plays**
- Enemies, stats, AI, rewards and battle music
- New ability formulas and statuses, difficulty settings, game-over rules
- A fight simulator that plays a battle a thousand times, to balance it before you play it
- Items, weapons, armour, starting inventory, and which monsters roam the world map and how often

**New ways to play**
- A tower-defence siege in the style of Fort Condor (`ff9mapkit/examples/siege/` in this repo)
- A life sim: needs, moods, a job and a household
- Roguelike building blocks: seeded dice rolls, data that survives saving, second-wind and back-to-camp death rules
- The Chocobo Hot & Cold dig with your own prizes and timer
- Co-op with a friend: a friend plays as a party member, in battles and in the world (experimental)

**And the tools around it**
- The Workspace: a visual editor, with checks that catch problems before you launch the game
- A Blender add-on for cameras, floors, models and battle maps
- A save editor for gil, items, stats and story progress, and an in-game journal that tracks 100% completion (a preview)
- Every sound in the game, browsable; music and sound effects replaceable

Some of these need the custom engine patches the installer offers: forked rooms, world-map land and
landmarks, the blank world, the journal (off until you turn it on), co-op, a new party member who waits on
the bench, and bone-mapped eidolons. The full list, with what each needs:
**[FEATURES.md](ff9mapkit/docs/FEATURES.md)**.

---

## Get started

1. **Install** — download `DreamWorldIX-Setup.exe` from
   [Releases](https://github.com/GameJawnsInc/Dream-World-IX/releases) and run it. It installs
   everything, including the optional engine patches, and finds your FF9 install. You need a
   legally-owned Steam or GOG copy of FF9 with [Memoria](https://github.com/Albeoris/Memoria).
2. **Open the Workspace** — *Dream World IX (Workspace)* in the Start menu. Its Home screen walks
   you through the rest of setup.
3. **Make your first room** — [S1 — Fork and deploy a field](ff9mapkit/docs/tutorials/s1-fork-and-deploy.md):
   copy a real FF9 screen into your own mod and walk it in the game.

![The Workspace Home screen with the setup checklist and quick-start cards](docsite/assets/shots/home-ready_mist.png)

### Read next

- **[SETUP.md](SETUP.md)** — install, first launch, a tour of the Workspace, the edit → deploy → play loop.
- **[Tutorials](ff9mapkit/docs/tutorials/README.md)** — the core track (S1–S8) builds one mod step by
  step in the Workspace; standalone tutorials cover campaigns, battles, models, the overworld and co-op.
- **[FEATURES.md](ff9mapkit/docs/FEATURES.md)** — the full capability list.
- **[Troubleshooting](ff9mapkit/docs/TROUBLESHOOTING.md)** · **[Known issues](ff9mapkit/docs/KNOWN_ISSUES.md)**
- **For developers and scripting:** the [command-line reference](ff9mapkit/docs/CLI.md) — every
  Workspace action also exists as an `ff9mapkit` command.

## What's in here

| Path | What it is |
|---|---|
| [`ff9mapkit/`](ff9mapkit/) | The toolkit the Workspace runs on (Python package `ff9mapkit`, also a command line), its `docs/`, and worked `examples/`. |
| [`apps/`](apps/) | The desktop **Workspace** app (PySide6) — the main way to use the kit. |
| [`tools/`](tools/) | Repo-checkout dev-loop scripts (test-slot deploy, revert). |
| [`installer/`](installer/) | The Windows `uv`-bootstrap installer. |
| [`memoria-patches/`](memoria-patches/) | Engine patches (see *Engine* below). |
| [`release/`](release/) | A complete kit-authored example mod (build oracle for the test suite). |
| [`SETUP.md`](SETUP.md) | Install, first launch, and a tour of the Workspace. |

## Engine

A **novel** field (from-scratch art or borrowing a real field's background) runs on a **stock,
unmodified Memoria install** — as do custom battle backgrounds, custom 3D models, and custom
music/SFX. No engine patching required.

A **forked** field also runs on stock Memoria for its *physical* layer (scene, walkmesh, camera,
objects), but FF9 hardcodes some behaviors against the original field's id — narrow-map
letterboxing, after-battle and off-mesh fixes — and those need the bundled fidelity patch set
(`memoria-patches/`, `s23`–`s33`). Overworld mesh authoring (terrain, land
reclaim, coasts, islands, water, entrances) requires the `s34` mesh-override patch, and the
experimental **co-op** requires the netsync patch suite. The shipped engine bundle
(`dwix-custom-memoria-*.zip` — the installer's *engine patches* option, or the Workspace's
**Settings** ▸ **Setup & health… ▸ Install engine patches…**) contains all of
these plus the **debug menu** (`s22`, on the `~` key since `s43`) — an in-game
warp/cheat/flag tool available in fields, battles, and on the overworld, opened with the
**`~` tilde/backquote key** (earlier bundles used F6; it moved because stock Memoria binds F6 to
its LvMax cheat).
Details: **[ENGINE.md](ff9mapkit/docs/ENGINE.md)**.

## Legal & provenance

**Dream World IX is an unofficial, fan-made toolkit. It is not affiliated with, endorsed by, or
sponsored by Square Enix.** FINAL FANTASY IX is a trademark of Square Enix Holdings Co., Ltd.

This project **ships no Final Fantasy IX game data.** It is an authoring tool — like a ROM-hack
patcher, it operates only on assets read from **a copy of the game you legally own**, and it does
not distribute or enable piracy. The base assets it needs are regenerated from *your* install
during first-time setup. See **[DISCLAIMER.md](DISCLAIMER.md)** and
**[Provenance](ff9mapkit/docs/PROVENANCE.md)**.

## License & credits

[MIT](LICENSE) (© 2026 GameJawnsInc) — covers the **Dream World IX / `ff9mapkit` source code
only**. It grants no rights to FINAL FANTASY IX game data, which belongs to Square Enix.

Built on the [Memoria engine](https://github.com/Albeoris/Memoria) (MIT, © Albeoris); the bundled
engine patches modify Memoria — see [`memoria-patches/`](memoria-patches/). Claude Code was used
extensively as a coding agent during development.
