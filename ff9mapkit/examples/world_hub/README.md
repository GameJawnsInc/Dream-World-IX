# World Hub — a playable journey selector (MVP scaffold)

A **World Hub** is a playable field that lets the player pick which **journey** to play, then warps them
in. A *journey* = a complete playable arc (one or more chained campaign slices). The hub's only job is
**select → (optionally seed) → warp**; it's decoupled from journey internals — it needs only
`{id, name, entry field id, optional seed}` per row. It is **NOT** a custom worldmap (no engine fork — just a
field + a dialogue-choice menu + warps). It is the older kind of hub:
[`docs/JOURNEYS_OLDER.md`](../../docs/JOURNEYS_OLDER.md) has its keys, [`docs/JOURNEYS.md`](../../docs/JOURNEYS.md) today's; the
walkthrough is [tutorial 05](../../docs/tutorials/05-journey.md).

**Open it in the Workspace:** **Journey ▸ Open Journey…** and pick `journeys.toml` to see the hub and its
rows. A bundled example is read-only, so copy this folder somewhere of your own first; to deploy the hub
itself, open your copy's `hub.field.toml` with **Field ▸ Open Field…** and press **Deploy (F9)**. The
command line below is the expert path.

The hub is one field; its journeys warp into **real verbatim forks of actual FF9 fields** (real logic + lines):

| What | Id / mod folder | Role |
|---|---|---|
| `hub.field.toml` | 4500 / `FF9CustomMap-ow` | The hub. Walk as a Moogle, talk to Stiltzkin → a journey menu. |
| **Dali** (journey 1) | 4100 / `FF9CustomMap-ow` | A **verbatim** fork of Dali's entrance (source field 359) — the real story, real lines. **Not shipped:** you fork it yourself (*Setup*, below). The hub seeds `scenario = 2600` ("Waking up in Dali") before warping. |
| **Treno** (journey 2) | 4501 / `FF9CustomMap-ow` | A **verbatim** single-field fork of the **Treno Pub** (source field 1900, `TR_BAR`) — a clean, beat-agnostic field with 3 real NPCs + 17 real lines. You fork it into `journey_treno/`; the hub seeds `scenario = 7550` ("Treno"). One door is a *live seam* back into the real game. |

`journeys.toml` is the **generator input** — `ff9mapkit gen-hub journeys.toml` emits the `hub.field.toml`
above (see *Generate the hub* below). The hub stays **thin**: per journey it knows only `{id, name, entry id,
optional seed}`; HOW a journey plays internally is the fork's own business.

> The two trivial stub fields `journey_one.field.toml` (id **4501**, `JOURNEY_BMV`) /
> `journey_two.field.toml` (id **4502**, `JOURNEY_TRENO`) are the original **zero-dependency scaffold** — they
> just prove the warp landed (a Moogle greets you), with no fork to deploy. Point a `journeys.toml` `entry` at
> one of them to demo the select→warp loop without first deploying a real fork.
>
> **Heads-up — pick distinct free ids before deploying these stubs.** As shipped, `journey_two.field.toml` and
> `hub_lobby.field.toml` both claim id **4502**, and `journey_one.field.toml`'s id **4501** collides with the
> real Treno journey entry (`journeys.toml` `treno` → 4501). EventDB is global, so colliding ids in stacked
> folders black-screen one of the fields — renumber any stub you actually deploy to a free scratch id first.

## How it works

- **Moogle PC** — `[player] model = 220` re-skins the field avatar to the iconic Moogle (`GEO_NPC_F0_MOG`,
  the save moogle — **not** 199, which is a bat-winged variant). Movement clips are auto-resolved via the
  Info Hub model→animation join. Control ≠ party — the party menu is unchanged; the Moogle is just who you
  *walk* as.
- **The menu** — a normal `[[npc]]` (Stiltzkin) + `[[choice]]`. Each option has `warp = <entry id>` (the
  choice **warp action**) and optionally `set_scenario`. Picking a row plays the transition sound and
  `Field()`s into that journey — grounded in real FF9 talk-handler warps (the Dali innkeeper, the airship).
- **One-way** — to switch journeys, start a New Game, which lands you back on the hub once New Game points
  at it (`ff9mapkit newgame 4500`, below). The override keeps the opening's FMV and fade.
- **Camera on entry** — `[camera] entry_settle = N` adds a black hold on entry so Memoria's smooth-camera
  follower (`CameraStabilizer`) eases the camera to the player *behind* the fade, and you see it already at
  rest (the generator emits 45; set `0` to drop it). You only need it for the **debug-menu (~) warp** (an instant,
  fade-less dev jump players never use) — every real way in already has a transition (New Game's fade, the
  journeys' own verbatim entrances). To test a faded entry yourself, ~ → Warp **4502**
  (`hub_lobby.field.toml`) and walk through its door into the hub.

## Setup (provenance: you supply the game bytes)

Work on a **copy** of this folder (a bundled example is a build oracle — never edit it in place). The
commands below assume you copied it to `my_hub/` and run them from the kit root (`ff9mapkit/`) of a repo
checkout, or anywhere with an installed `ff9mapkit`.

**1. The borrowed cameras.** The hub and the stub fields BG-borrow real FF9 rooms, so each needs that room's
camera, extracted from *your* install (the repo ships zero game data — `*.bgx` is gitignored here). Pull
all three rooms into the kit's extract cache, then copy each `camera.bgx` beside the tomls under the name
they expect:

```bash
ff9mapkit extract-field 950 1463 908   # Gargan Roo (hub), Black Mage Village (journey_one), Treno gate (journey_two, hub_lobby)
# each line prints where its camera landed, e.g. .ff9mapkit-cache/fields/950/camera.bgx
#   copy fields/950/camera.bgx  -> my_hub/camera_hub.bgx
#   copy fields/1463/camera.bgx -> my_hub/camera_j1.bgx
#   copy fields/908/camera.bgx  -> my_hub/camera_j2.bgx
```

(The cache is the repo's `ff9mapkit/.ff9mapkit-cache/` in a checkout, a per-user folder for an installed kit,
or `$FF9MAPKIT_DATA` when set. For the hub alone, `gen-hub --extract-camera` does this for you — *Generate
the hub*, below.)

**2. The Treno journey** is a verbatim fork you generate from your install (`journey_treno/` is gitignored).
The name `tr_bar` matches two fields (900 and 1900), so fork by id:

```bash
ff9mapkit import 1900 --verbatim --out my_hub/journey_treno --name JOURNEY_TRENO --id 4501
```

The fork keeps its donor's own text block (the emitted toml's `text_block`), which is where its 17 real
lines live — leave it as emitted.

**3. The Dali journey** is not shipped. Fork Dali's entrance the same way, at the id the hub's Dali row
warps to:

```bash
ff9mapkit import 359 --verbatim --out my_hub/journey_dali --name JOURNEY_DALI --id 4100
```

Or point the `dali` row's `entry` (in `journeys.toml`) at a journey of your own and regenerate the hub.
Until something is registered at 4100, picking Dali black-screens. Pick ids your install does not already
register (see the black-screen entry in [`docs/TROUBLESHOOTING.md`](../../docs/TROUBLESHOOTING.md#black-screen-on-a-custom-field)).

## Deploy + playtest the loop

Deploy the forks and the hub into the folder the table names. Each `deploy` is a dry run until you add
`--apply`; `--name` keeps each field's own identity instead of a `TEST<id>` slot name:

```bash
ff9mapkit deploy my_hub/journey_dali/JOURNEY_DALI.field.toml   --id 4100 --name JOURNEY_DALI  --mod-folder FF9CustomMap-ow --apply
ff9mapkit deploy my_hub/journey_treno/JOURNEY_TRENO.field.toml --id 4501 --name JOURNEY_TRENO --mod-folder FF9CustomMap-ow --apply
ff9mapkit deploy my_hub/hub.field.toml                          --id 4500 --name WORLD_HUB     --mod-folder FF9CustomMap-ow --apply
ff9mapkit newgame 4500        # optional: New Game lands on the hub (field-70 override; --dry-run to preview)
```

Each `deploy --id` merges into the folder by id: the lines it owns are replaced and every other field keeps
its registration, and it prints the path of its own undo script (`revert_deploy_<id>.py`). The New Game
override is **single-owner** — whatever you point it at last wins. In the Workspace: open each field, then
**Play ▸ Build & Deploy** (**F9**); its **New Game entry** section has **Point New Game here**.

Then **relaunch once** (new ids and a new folder only register on a fresh launch; the deploy has put
`FF9CustomMap-ow` into the game's mod list). In-game:

1. **New Game** (lands on the hub), or **~ → Warp → 4500**.
2. You're a Moogle. Walk to **Stiltzkin** and talk.
3. Pick **The Village of Dali** → the real verbatim Dali entrance (real lines/NPCs, seeded to the "waking up"
   beat). Pick **Treno, City of Nobles** → the Treno Pub (real NPCs + dialogue).
4. **Stay here, kupo...** closes the menu without warping.

That's the full **select → seed → warp into real content** loop.

## Generate the hub from `journeys.toml`

Instead of hand-authoring `hub.field.toml`, describe the journeys in a small registry and let the kit emit
the hub field — the **"hardcoded MVP → generator"** step. The hub stays *thin*: per journey just
`{id, name, entry field id, optional seed}`.

```bash
ff9mapkit gen-hub my_hub/journeys.toml --out my_hub/hub.field.toml
```

That reads [`journeys.toml`](journeys.toml) (a `[hub]` table + one `[[journey]]` row per destination) and
writes the hub field. **Regenerate before you deploy:** the shipped `hub.field.toml` is an older output of
the generator, kept byte-stable as a test fixture. It has the same field, Moogle PC, narrator and warp menu,
but today's `gen-hub` also hides the borrowed room's area-title card (`hide_area_title`,
`area_title_overlays`) and pops the menu fully drawn (`[[choice]] instant = true`). Add or reorder journeys
by editing `journeys.toml` and regenerating; the emitted `hub.field.toml` is a build artifact (don't
hand-edit it). The generator validates the registry offline (id band, duplicate journey ids, the
`text_block` 1073 shadow trap, and a long-menu warning) before emitting.

### Let the generator fetch the hub's camera

Set `[hub] borrow_field = 950` in `journeys.toml` (the real field this room *is* — already set here) and add
`--extract-camera`:

```bash
ff9mapkit gen-hub my_hub/journeys.toml --extract-camera --out my_hub/hub.field.toml
```

That pulls field 950's camera into the extract cache (the same one `extract-field` fills) and points the
emitted `[camera] borrow` at that one copy, instead of `camera_hub.bgx` — so `gen-hub` then build/deploy
just works for the hub, and a second hub borrowing the same room reuses the cache. The stub fields still
need their `camera_j1.bgx` / `camera_j2.bgx` from *Setup* step 1.

## Scaffold → real hub (all three steps now done)

- **(a) New Game lands on the hub** — `ff9mapkit newgame 4500` (or **Point New Game here** in the Workspace),
  seamless after the opening FMV. ✓
- **(b) Real journey destinations** — the journeys warp into real verbatim forks (Dali 4100, Treno 4501),
  not trivial stubs. The hub seeds each journey's beat with `set_scenario`; the fork's own
  `[startup]`/`[party]`/verbatim party-setup does the rest. ✓
- **(c) The `[[journey]]` block + generator** — `ff9mapkit gen-hub journeys.toml` (see above). ✓

**The cross-folder contract:** the hub `Field()`-warps into ids that may be registered by *other* mod
folders. That works because all folders are stacked in `Memoria.ini`'s `FolderNames` and field ids are
globally distinct (EventDB is global). So adding a real journey is just: deploy its chain into *some* stacked
folder, then point a `[[journey]] entry` at its entry id — no change to the hub's own build. To add your
own: `ff9mapkit import-chain <seed> --out … --verbatim` → `build-all` → `deploy-campaign` → add a
`[[journey]]` row → regenerate + redeploy the hub.

## Placement

Spawn / NPC coordinates are confirmed **in-game** (per the kit's hard constraint — the camera/walkmesh are
the borrowed field's). The player spawns use each room's real player spawn (guaranteed on-floor); nudge the
narrator if it lands off the walkmesh.
