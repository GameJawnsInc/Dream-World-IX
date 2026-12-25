# 05 — Assemble a journey

```toml
[tutorial]
goal = "Put a campaign into a hub, the room that stories start from and lead back to, and start New Game there."
requires = ["game", "assets"]
```

> **This is the command-line route.** [S8 — Give your stories a hub](s8-give-your-stories-a-hub.md) does the same in
> the Workspace. Use this page if you want to script it.

A **journey** is a story the player can start. A **hub** is the room they pick one in and come back to. One
`journeys.toml` lists the stories and names the hub's room. This page takes the Ice Cavern campaign of
[tutorial 04](04-campaign.md) and makes it a story in a hub.

> **Not played yet:** the hub's memory of each story, its *Continue* and the ways back are checked without the game so
> far.

**Prerequisites:** a campaign ([tutorial 04](04-campaign.md)). The reference for all of this is
[JOURNEYS.md](../JOURNEYS.md).

## 1. Make the hub

```powershell
ff9mapkit new-hub campaign --name MY_HUB --story ice
```

`campaign` is the folder that holds your campaigns' folders, and `ice` is one of them. The command writes two files:

- `campaign\journeys.toml` lists the stories.
- `campaign\MY_HUB\my_hub.field.toml` is the hub's room: Mognet Central, with a moogle to walk as and Stiltzkin to talk
  to. It is a field project like any other, so you can change all of it.

Repeat `--story` for each story. Two folders behind one `--story` are played as one, in that order. `--borrow-bg` takes
another room of the game as the hub's picture (`ff9mapkit list-fields` has their names).

The hub's field id comes from its name, and the command prints it: 4163 for `MY_HUB`, unless one of your rooms has that
one. `--id` sets another. Give a hub that you want to share a name of its own: its room and its mod folder are called
that, so two hubs with the same name can't be in one game.

## 2. Say how the story starts

Add a `[journey]` table to `campaign\ice\campaign.toml`:

```toml
[journey]
name     = "The Ice Cavern"                          # its row in the hub's menu
blurb    = "The only way out of the Mist."           # a text before it begins
party    = ["Zidane", "Vivi", "Steiner", "Garnet"]   # the whole party
scenario = "Ice Cavern"                              # the story point
```

`scenario` is the name of a place, or a number. Every key is optional. Without the table the story starts with Zidane
alone, at the beginning of the game's story. It starts in the campaign's `entry_field`.
[JOURNEYS.md](../JOURNEYS.md#how-a-story-starts-the-card) has the other keys.

## 3. Give it a way back

The cavern's exit leads to field 312, which you didn't fork, so the fork left that door out. Make it the end of the story
instead. In `campaign\ice\IC_XIT\IC_XIT.field.toml`, find the `SEAM` comment about field 312, take the `# ` off the four
lines of the `[[gateway]]` under it, and change its `to`:

```toml
to = "end"
```

Where a file has no such comment, write the `[[gateway]]` yourself, with a `zone` on the spot where the player should leave
([FORMAT](../FORMAT.md#gateway-optional-repeatable)).

`"end"` sends the player home and marks the story as finished. `"hub"` sends them home with the story still open. Both work
as the target of a door, of a menu row (`warp`) and of a scene (`then_warp`). A
[`[[savepoint]]`](../FORMAT.md#savepoint-optional-repeatable) in a room of the story has a *Go home* row by itself.

They only work for a player who came from the hub. Deployed without one, the campaign plays as before, with that exit
shut.

## 4. Check it

```powershell
ff9mapkit lint-journey campaign\journeys.toml --graph
```

`lint-journey` checks every campaign's fields as the build does, that the doors and links lead to real fields, and that no
two campaigns use the same field ids, field names or story flags. `--graph` adds how each story starts, and which rooms
lead back to the hub.

## 5. Deploy

```powershell
ff9mapkit deploy-journey campaign\journeys.toml                         # dry run
ff9mapkit deploy-journey campaign\journeys.toml --apply --newgame hub   # install
```

The dry run prints the steps. With `--apply`, the deploy builds everything before it changes your game. Then it installs the hub
and all of its campaigns into one mod folder, `FF9CustomMap-my_hub`. One revert script undoes all of it.

A plain `--apply` leaves New Game alone:

- `--newgame hub` starts New Game in the hub.
- `--newgame entry` skips the hub and starts in the story itself. It works only when the file has a single journey.

The deploy also puts its folder at the top of the game's mod list. The mods that you have in the list stay in it, below. Then
relaunch the game, because it reads the list only when it starts.

If you have deployed one of the campaigns by itself before, the deploy names its old folder, which you can untick in the
launcher. To deploy one campaign without the others later, give every campaign a folder of its own with
[`--separate-folders`](../JOURNEYS.md#a-mod-folder-for-each-campaign).

After that, a change to the hub's room needs only that room:

```powershell
ff9mapkit deploy campaign\MY_HUB\my_hub.field.toml --id 4163 --name MY_HUB --mod-folder FF9CustomMap-my_hub --apply
```

## 6. Verify

Start New Game. You should arrive in the hub as a moogle. Talk to Stiltzkin: his menu lists each story, and picking one
takes you to its first room. Walk through the cavern to its exit. You are in the hub again, the story is marked as
finished, and picking it offers *Continue* and *Start over*.

To point New Game somewhere else later without deploying again, use `ff9mapkit newgame <id>`. It changes
the entry the game reads now, which is in that mod folder.

## Other stories a hub can offer

### A room that is installed already

Such a room, a single fork for example, has no campaign. Give it a row with an `entry` in `journeys.toml`. Every pick
then starts it from the beginning:

```toml
[[journey]]
id    = "dali"
name  = "The Village of Dali"
entry = 4200                 # the field id of the room
set_scenario = 2600          # the story point
```

[JOURNEYS_OLDER.md](../JOURNEYS_OLDER.md#rows-with-an-entry) has the other keys of such a row.

### Several campaigns as one story

Rooms you made lead from one campaign to the next through an ordinary door. In forked regions the game's own warps
connect themselves at deploy. [JOURNEYS.md](../JOURNEYS.md#how-one-campaign-leads-to-the-next) says how.

### FF9's own story, region by region

The kit writes a starting file that follows disc 1. It has a generated hub and one journey through 12 regions:

```powershell
ff9mapkit reference-arcs                             # list the regions
ff9mapkit reference-arcs --emit .                    # write ./journeys.toml
ff9mapkit reference-arcs --reconcile journeys.toml   # after forking them
```

The commands to fork each region are at the top of the new file. `--reconcile` then fills in the field that the journey
starts in.

### A file from before the hub was a home

`ff9mapkit convert-journey journeys.toml` shows what it would change, and `--apply` does it.
[JOURNEYS_OLDER.md](../JOURNEYS_OLDER.md#make-an-older-hub-a-home) says what becomes of each part.

## Next

- Fork several regions and play them as one journey, in the Workspace: [07 — Fork FF9 in the Workspace](07-gui-journey.md)
- What one save holds, and story flags that several campaigns share: [JOURNEYS.md](../JOURNEYS.md)
