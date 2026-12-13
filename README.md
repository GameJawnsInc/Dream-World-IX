# Dream World IX

**A modding toolkit for building *Final Fantasy IX* content (built on [Memoria engine](https://github.com/Albeoris/Memoria)).**

What can I change?

- Maps and their scripts
  - Draw 2D backgrounds over 3D floors
  - make your own campaign
  - add to/subtract from/edit the original game
  - control story flags, progression
  - define cutscene or NPC behavior
- Models, cameras
  - edit in Blender or the Dream World IX GUI
  - edit existing models or add new ones from scratch
- Battles, rewards
  - create new or modify existing encounters
  - support for different enemy AI
  - create new 3D backgrounds from scratch or reuse/edit existing maps
- World Map
  - Create your own landmasses
  - Create new towns
  - Create new vehicles
- 2 Player
  - experimental, still in development
  - play with a friend on their campaign
  - create your own co-op maps
- Game Modes
  - Make a roguelike
  - Make a Tower Defense ('Fort Condor' template included)

And more!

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

![The Workspace Home screen with the setup checklist and quick-start cards](docsite/assets/shots/home-ready_light.png)

### Read next

- **[SETUP.md](SETUP.md)** — install, first launch, a tour of the Workspace, the edit → deploy → play loop.
- **[Tutorials](ff9mapkit/docs/tutorials/README.md)** — the core track (S1–S7) builds one mod step by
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
experimental **co-op** requires the `s36`–`s41` netsync patches. The shipped engine bundle
(`dwix-custom-memoria-*.zip` — the installer's *engine patches* option, or the Workspace's
**Setup & health ▸ Install engine patches…**) contains all of
these plus an overlay-load cache (`s35`) and the **debug menu** (`s22`) — an in-game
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
