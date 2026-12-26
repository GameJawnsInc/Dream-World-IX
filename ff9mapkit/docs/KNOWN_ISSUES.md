# Known issues & limitations

This page maps the rough edges in the public beta — what's not wired up yet, what's
authored by hand rather than in a form, and the handful of things the engine genuinely can't do on
a custom field id. None of these block the core loop (fork or author a field → build → deploy →
play); they're the places where you'll reach for Blender, a text editor, or the command line instead
of the Workspace, or accept a faithful-but-not-identical result.

It splits into two parts: **[the Workspace GUI](#part-a--the-workspace-gui)** and
**[engine & authoring](#part-b--engine--authoring-limitations)**.

---

## Part A — the Workspace GUI

The desktop **Workspace** is the main way to use the kit; these are the places it doesn't reach yet.

### Launching it

The installer adds **Dream World IX (Workspace)** to the Start menu; for any installed copy the
launcher is the **`ff9mapkit-workspace`** entry point. From a repo checkout:
`py apps\ff9_workspace.pyw` (or `py -m ff9mapkit.workspace.shell`). There is no `ff9mapkit gui`
subcommand, and `ff9mapkit edit` opens an **older, single-field** Tkinter form editor — *not* the
Workspace.

### Camera and walkmesh are posed in Blender

The Workspace authors what a field contains and does, and where content stands — the Editor's
**Place** tool drops content by clicking the field's art. It does **not** pose the **camera** or
reshape **walkmesh geometry**: those are done in **Blender** (via the add-on → a `scene.toml`) or
written by hand, and in the editor tree **Camera** is a note pointing to Blender for that reason. See
the [Blender add-on README](../blender/README.md).

### Only some `field.toml` sections have visual forms

These sections have dedicated forms in the editor:

> **Field**, **Player & entry**, **Dialogue**, **Encounter**, **Music**, **Cutscene**, **Party**,
> **Startup beat**, **NPCs**, **Props**, **Gateways**, **Events**, **Surfaces**, **Chests**,
> **Flags**, **Markers**, **Choices**, **Story menu**, **Effects (SPS)**, and **Playables**. (**Camera** is a tree note pointing to Blender — see above.) Shared `[[flag]]`
> tables also have modal editors at campaign and story scope.

Every **other** documented section is authored **directly in TOML** (by hand or in your editor of
choice) — including `[[ladder]]`, `[[jump]]`, `[[savepoint]]`,
`[[on_entry]]`, `[start_inventory]`, `[[equipment]]`, `[[shop]]`, `[[item_text]]`, and the
ATE blocks. The full schema for all of these is in [`FORMAT.md`](FORMAT.md). A field's TOML and its
forms stay in sync, so hand-edited sections coexist with form-edited ones in the same file.

### The campaign Map view is read-only

The campaign **Map** shows the field graph (which field exits to which), but it's a **viewer, not a
canvas** — there's no drag-to-place or draw-a-connection yet. To change the graph, open a node and
edit its gateways/exits in the form.

### A failed background job can grey its buttons

A background job (Build / Import / Deploy) that fails to **launch** can leave its panel buttons
greyed out until you reopen the window. This is a known bug; reopening the Workspace clears it.

### A few command-line features have no Workspace button yet

Use the terminal ([CLI.md](CLI.md)) for:

- `export-art` (offline background-PNG assembly) and the single-camera paint guide (`guide`) — the
  per-layer **paint template** *is* in the Workspace (Ctrl-K → "Paint template for …"),
- `model-export` (a raw skinned FBX) — the **Assets ▸ Models** tab exports `.glb`, imports (onto
  the original or a minted id), mints, reskins and dumps clips,
- parts of the `world-*` overworld suite — the ground retile, water, reclaim and `world-mirror`.
  **Maps ▸ World** deploys a `world-fuse` layout (into an empty folder too) and redraws the in-game
  world map, and **Edit the map** covers the rest on a deployed overworld: prefab landmasses,
  islands, mountains, forests, hills, reshaping the ground, story-driven changes, enterable
  landmarks, coasts, the river, and sinking an island,
- `logic-map` / `lint-eb` (whole-script analysis of a verbatim fork — the Script panel covers the
  edit flow, not these reports).

(Region forks, the whole-game archive import, campaign / story builds, and custom music and sound
effects all have Workspace panels: the Import tab, the Build & Deploy tab, and the **Sounds** tab.
`audio-import`'s loop-point and quality options are still terminal-only.)

### A hub's own words are set in `journeys.toml`, not in a form

The Workspace edits a hub's room, its menu, and how each story starts. Two things have no form yet: the
words the kit puts around the stories (*Begin*, *Continue*, *Go home*), and the switch that takes *Go
home* out of their save points. They are `words` and `savepoints` under `[hub]`. See
[`JOURNEYS.md`](JOURNEYS.md#which-stories-the-hub-offers-journeystoml).

### Stories of one hub share items, gil and levels

One save holds every story of a hub. Each keeps its own place, party, story point, story flags and
saved tables. Items, equipment, gil, levels and learned abilities belong to the whole save, so what the
player earns in one story comes along into the next. *Start over* closes a story's chests again but
takes nothing away. The whole list: [`JOURNEYS.md`](JOURNEYS.md#what-a-save-holds).

`own_things = true` under `[hub]` gives each story [its own](JOURNEYS.md#own-things-for-each-story). It is
off by default. The test harness has played it in the game, also with a save from the middle of a normal game, but nobody has
tried it with one from the end.

### A dialogue edit can be "(saved)" yet still show the old line in-game (text-block shadow)

A saved Script-panel edit still needs a rebuild + redeploy, and can be shadowed by a higher-priority
mod folder's copy of the same text block — full symptom → cause → fix in
[`TROUBLESHOOTING.md`](TROUBLESHOOTING.md#wrong-dialogue-but-correct-behavior--or-a-saved-edit-that-still-shows-the-old-line).

---

## Part B — engine & authoring limitations

These are the structural limits — what depends on the bundled engine patches, and the small set of
behaviors that are genuinely blocked on a custom field id even with them.

### Novel fields run on stock Memoria; forked fields want the patch set

A **novel** field (from scratch, or borrowing a real field's background art) runs on a **stock,
unmodified Memoria** install — no engine patching needed.

A **forked** field reproduces its *physical* layer (scene, walkmesh, camera, NPCs/props, dialogue,
gateways, encounters) on stock Memoria too, but FF9 hardcodes a number of behaviors against the
*original* field's id — narrow-map letterbox masking, a few off-mesh / after-battle / per-actor
fixes, the overworld→field entry redirect. Those are lost when the fork runs under a new id and
**cannot be restored from script bytecode alone.** The bundled fidelity patch set
([`memoria-patches/`](../../memoria-patches/), `s23`–`s33`) restores them for fork fidelity;
the bundle also carries `s22` (the in-game debug menu (~)), `s34` (the worldmap mesh-override
lever behind the `world-*` mesh commands), and the netsync patch suite (experimental co-op).
The showcase opening ships with that custom
Memoria build. Exactly what's stock vs. patch-restored is in [`ENGINE.md`](ENGINE.md).

### A few behaviors are engine-blocked even with the patches

A small set of behaviors are keyed to a real field id (or a fixed compile-time engine structure) in
ways that no script and no `fldMapNo` wrapper can reach. These remain genuinely blocked on a custom
id:

- a **brand-new FMV slot** (beyond the existing movie table) plus its paired audio,
- **ATE seen-state / trophy bookkeeping** on a custom id (the ATE itself plays fine; only the
  achievement bookkeeping is id-bound).

(A custom **playable party member** is no longer on this list — the `[[playable]]` block defines
and recruits one with zero engine changes; see
[`examples/thirteenth-character/`](../examples/thirteenth-character/).)

The full per-behavior breakdown — stock, patch-restored, or genuinely engine-blocked, with the
stock-Memoria workaround for each — is in [`FORK_FIDELITY.md`](FORK_FIDELITY.md).

### Custom overworld — shipped, with residual limits

The custom-overworld pillar shipped in 1.0.0b12. The `world-*` suite reshapes walkable terrain
(`world-terrain`), reclaims ocean cells as land (`world-reclaim`), carries real coastlines onto
reclaimed ocean (`world-coast`), synthesizes graded open-ocean water (`world-water`), and adds a
new overworld entrance into a custom field (`world-entrance`), alongside encounter, texture, and
minimap tooling. Every command that writes overworld mesh (terrain, reclaim, coast, water, islands,
entrances, the relief verbs) needs the bundled `s34` engine patch; the texture, encounter, and
environment commands run on stock Memoria.

The residual limits: beyond a blank third world (on **Maps ▸ World**, the folder list's **Start a blank world in …**
entry, or `world-blank`, which gives open sea to build on and needs the engine bundle), overworld authoring
edits the real world map in place; coastlines are placed from real coastal tiles rather than drawn from
scratch; and continent-scale layouts and texturing brand-new geometry remain frontier work. A
multi-field structure that doesn't need the overworld is still built as a **field-chain campaign**
(`import-chain` + a `campaign.toml`, or a `journeys.toml` over several campaigns). Engine detail:
[`OVERWORLD_ENGINE.md`](OVERWORLD_ENGINE.md).

### Per-door arrival spawn on a re-authorable fork

A **verbatim** fork carries the donor's real entry logic, so the player arrives at the right spot for
each door. A **re-authorable** (non-`--verbatim`) fork rebuilds it as `[[player.arrival]]` rows, one
per door the import finds; check them in the Editor when the room has several entrances, since a door
the import missed falls back to the single spawn point.

---

## See also

- [`ENGINE.md`](ENGINE.md) — stock vs. enhanced Memoria, and the full engine-bundle patch map.
- [`FORK_FIDELITY.md`](FORK_FIDELITY.md) — the full map of what a fork does and doesn't reproduce.
- [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) — first-run failures as symptom → cause → fix.
- [`FORMAT.md`](FORMAT.md) — the complete `field.toml` schema (every section above).
- [`../../SETUP.md`](../../SETUP.md) — install, the dev loop, and the GUI overview.
