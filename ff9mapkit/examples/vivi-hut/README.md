# Example: "Vivi's House" (interior) — the retired build oracle

> **Not a deploy target — start with [`SHOWCASE/`](../SHOWCASE) instead.** This example is the kit's
> **byte-exact build oracle**: compiling `hut_int.field.toml` reproduces the in-game-verified
> `EVT_HUT_INT.eb` script byte-for-byte, and the test suite asserts it. It is kept for that, not to be
> played. Its `text_block = 1073` is **Black Mage Village's** dialogue block, so deploying it writes over
> that town's lines in your game. Read it; build it offline; don't deploy it.

```bash
# from the kit root (ff9mapkit/) -- an offline build into a scratch folder, nothing touches the game
ff9mapkit build examples/vivi-hut/hut_int.field.toml --out dist --mod-name FF9CustomMap
```

**In the Workspace:** **Field ▸ Open Field…** shows it read-only (a bundled example). To make a field of
your own from it, copy it to a folder of your own (the banner says so; the Cutscene tab's **Copy to a folder
of mine…** button makes the copy and opens it) and remove the `text_block = 1073` line first, so the copy
gets a block of its own. For a field to actually deploy and play, use [`SHOWCASE/`](../SHOWCASE).

It shows every part of the format: a 48° camera, two background layers, a flat quad walkmesh,
a player spawn, a talking NPC (Vivi, with a custom dialogue line), and a door gateway back to
the exterior field 4000.

The art under `art/` is **placeholder** (flat colors) so the example is self-contained — in a
real field you paint these layers to match the camera (`ff9mapkit guide` shows you where the
floor lands). The geometry and the compiled script are the real, proven thing.
