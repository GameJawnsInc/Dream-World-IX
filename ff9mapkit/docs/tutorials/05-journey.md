# 05 — Assemble a journey

```toml
[tutorial]
goal = "Chain campaigns behind a World-Hub selector and wire New Game."
requires = ["game", "assets"]
```

> **This is the command-line route.** In the Workspace, the same flow — **New Journey** → *Multi-campaign arc*, fork the regions, deploy, point New Game at the hub — is
> [07 — Fork FF9 in the Workspace](07-gui-journey.md). Use this page for scripting or expert use.

A **journey** chains one or more campaigns into a playable arc behind a generated **World Hub** —
a selector field where New Game lands, the player picks a journey, its starting state is seeded,
and the warp fires. One `journeys.toml` declares all of it.

**Prerequisites:** at least one built campaign or verbatim fork
([tutorial 04](04-campaign.md) / [01](01-first-fork.md)). Schema reference:
[JOURNEYS.md](../JOURNEYS.md).

## 1. Write `journeys.toml`

The minimal form — a hub plus one journey per row (`entry` = a field id you deployed):

```toml
[hub]
name         = "WORLD_HUB"
id           = 4500
borrow_bg    = "GRGR_MAP420_GR_CEN_0"   # a real room as the backdrop (any area >= 10 field)
area         = 21
borrow_field = 950                      # the field the backdrop belongs to (camera source)
prompt       = "Which journey will you take?"
stay_text    = "Stay here."             # the trailing cancel row
player_model = 220                      # walk the hub as a moogle
player_spawn = [404, 127]               # where you stand on this backdrop's floor...
narrator_pos = [600, 127]               # ...and the narrator, 152+ clear of you (they jam closer)

[[journey]]
id    = "ice"
name  = "The Ice Cavern"
entry = 4100                            # warp target: a campaign entry or a lone fork
set_scenario = 2600                     # optional story beat set right before the warp
```

Multi-campaign arcs add `campaigns = [...]`, `[[journey.link]]` rows (how one campaign hands off
to the next), and a `[journey.seed]` block (destination-side party / inventory / scenario
capstone) — the full arc form is in [JOURNEYS.md](../JOURNEYS.md#2-schema--journeystoml).

To scaffold FF9's real story arcs instead of writing rows by hand:

```powershell
ff9mapkit reference-arcs             # print the curated arc -> seed table
ff9mapkit reference-arcs --emit .    # write ./journeys.toml (a chained scaffold; the fork playbook is in its header)
```

## 2. Validate and generate the hub

```powershell
ff9mapkit lint-journey journeys.toml       # id/flag disjointness, links resolve, entries valid
ff9mapkit assemble-journey journeys.toml --extract-camera   # lint + emit the World-Hub field.toml + its camera
```

`--extract-camera` copies the backdrop's camera next to the hub; without it the hub won't build
until you do (`assemble-journey` prints the step). `deploy-journey --apply` extracts it for you.

`lint-journey` enforces the namespace guarantee — every field id, story-flag band, and text block
distinct across all member campaigns (the engine's registries are global).

## 3. Deploy

```powershell
ff9mapkit deploy-journey journeys.toml                            # dry-run: prints the full playbook
ff9mapkit deploy-journey journeys.toml --apply --newgame hub      # install + wire New Game to the hub
```

The deploy installs every member campaign named in a journey's `campaigns` list, applies the
links, and builds and installs the hub. A minimal-form journey like the one above has no
`campaigns`: it points at a field you have already deployed (tutorial 04 with `--apply`), and the
deploy installs only the hub.
New Game is only wired with `--newgame hub` (or `--newgame entry` to skip the menu and land
straight in the first journey); a plain `--apply` leaves New Game untouched. Register the printed
mod folder(s) in `Memoria.ini [Mod] FolderNames` **and** `Priorities`, same order (the launcher
rewrites `FolderNames` from `Priorities`) and relaunch. To keep the whole journey in one mod
folder instead (one entry to register), add `--single-folder` (optionally with a name).


## 4. Verify

New Game → the hub field → the selector menu lists each journey → picking one seeds its state and
warps to its entry field. To re-point New Game later without a re-deploy, use
`ff9mapkit newgame <id> --retarget`: the journey keeps its New Game entry in the hub's folder,
and `--retarget` updates it there (a plain `newgame <id>` writes a new one into `FF9CustomMap`,
which the hub folder's entry outranks).

## Next

- The GUI does this whole flow, including bulk-forking the regions: [07 — Fork FF9 in the Workspace](07-gui-journey.md)
- Journey-scope story flags and seeding layers: [JOURNEYS.md](../JOURNEYS.md)
