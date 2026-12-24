# 05 — Assemble a journey

```toml
[tutorial]
goal = "Put campaigns behind a World Hub menu and start New Game there."
requires = ["game", "assets"]
```

> **This is the command-line route.** [07 — Fork FF9 in the Workspace](07-gui-journey.md) builds a
> journey in the Workspace. Use this page if you want to script it.

A **journey** is one or more campaigns the player goes through in order. The kit generates a
**World Hub** for your journeys: a field with a menu where New Game can start. The player picks a
journey, the hub sets its starting state, and the player is warped in. One `journeys.toml` describes
the hub and the journeys.

**Prerequisites:** at least one built campaign or verbatim fork
([tutorial 04](04-campaign.md) / [01](01-first-fork.md)). Schema reference:
[JOURNEYS.md](../JOURNEYS.md).

## 1. Write `journeys.toml`

The smallest version has a hub and one `[[journey]]` block per menu row. `entry` is a field id you have
deployed:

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
narrator_pos = [600, 127]               # ...and the narrator, at least 152 units away or you block each other

[[journey]]
id    = "ice"
name  = "The Ice Cavern"
entry = 4100                            # where it warps: a campaign's entry field or a single fork
set_scenario = 2500                     # optional: story progress set before the warp (2500 = Ice Cavern)
```

A journey through several campaigns adds `campaigns = [...]`, and it can have a `[journey.seed]` block
(starting party, items and story progress). The hub sets the story progress and the party once, when the
player picks the journey.

Rooms you made lead from one campaign to the next through an ordinary door: a `[[gateway]]` whose `to` is the
id of a room in the other campaign. In forked regions the game's own warps between the campaigns connect
themselves at deploy, and a `[[journey.link]]` row is only for sending one somewhere else. See
[JOURNEYS.md](../JOURNEYS.md#how-one-campaign-leads-to-the-next).

The kit can also write a starting file that follows FF9's disc 1 story:

```powershell
ff9mapkit reference-arcs             # list the 12 regions and the field each one starts from
ff9mapkit reference-arcs --emit .    # write ./journeys.toml; the commands to fork each region are at its top
ff9mapkit reference-arcs --reconcile journeys.toml   # after forking: fill in the field the journey starts in
```

## 2. Validate and generate the hub

```powershell
ff9mapkit lint-journey journeys.toml                        # check the file
ff9mapkit assemble-journey journeys.toml --extract-camera   # check it, then write hub.field.toml
```

`lint-journey` checks every campaign's fields as the build does, that the doors, entries and links lead to
real fields, and that no two campaigns use the same field ids, field names or story flags. All installed
mods share one set of ids.

`--extract-camera` copies the backdrop's camera from your game into the kit's cache. The hub needs it to
build. `deploy-journey --apply` does this for you.

## 3. Deploy

```powershell
ff9mapkit deploy-journey journeys.toml                            # dry run: prints the steps
ff9mapkit deploy-journey journeys.toml --apply --newgame hub      # install, and start New Game in the hub
```

The deploy installs every campaign in a journey's `campaigns` list, connects them, then builds and
installs the hub. The journey above has no `campaigns`. It points at a field you have already deployed
(tutorial 04 with `--apply`), so the deploy installs only the hub.

A plain `--apply` leaves New Game alone:

- `--newgame hub` starts New Game in the hub.
- `--newgame entry` skips the menu and starts in the journey's entry field, which then sets the journey's
  starting state itself. It works only when the file has a single journey.

Add the mod folders it prints to both `FolderNames` and `Priorities` under `[Mod]` in `Memoria.ini`. Keep
the printed order, with the hub's folder first, and use the same order in both lists. The launcher
rewrites `FolderNames` from `Priorities`. Then relaunch the game.

To put the whole journey in one mod folder, add `--single-folder`, with a folder name after it if you
want to choose one.

## 4. Verify

Start New Game. You should arrive in the hub, and its menu should list each journey. Picking one takes
you to its entry field.

To point New Game somewhere else later without deploying again, use `ff9mapkit newgame <id>`. It changes
the entry the game reads now, which is in the hub's mod folder.

## Next

- Fork several regions and build a journey in the Workspace: [07 — Fork FF9 in the Workspace](07-gui-journey.md)
- Story flags shared by a whole journey, and starting states: [JOURNEYS.md](../JOURNEYS.md)
