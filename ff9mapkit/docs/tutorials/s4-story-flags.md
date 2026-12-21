# S4 — Story flags: a chest and a gated NPC

```toml
[tutorial]
track = "S"
step = 4
builds_on = ["s3-gateways"]
goal = "A treasure chest that stays looted across saves, and an NPC who appears only after it."
requires = ["game", "gui", "assets", "engine-bundle"]

[[tutorial.ui]]
label = "Position (x, z)"
widget = "form:chest.pos"

[[tutorial.ui]]
label = "Reward item (id/name, count)"
widget = "form:chest.item"

[[tutorial.ui]]
label = "Reward gil"
widget = "form:chest.gil"

[[tutorial.ui]]
label = "Opened-flag"
widget = "form:chest.flag"

[[tutorial.ui]]
label = "Name"
widget = "form:flag.name"

[[tutorial.ui]]
label = "Flag number"
widget = "form:flag.index"

[[tutorial.ui]]
label = "Appears when flag set"
widget = "form:npc.requires_flag"

[[tutorial.ui]]
label = "Opens when flag set"
widget = "form:gateway.requires_flag"

[[tutorial.ui]]
label = "Suggest a test room…"
widget = "import_field.rooms_btn"

[[tutorial.ui]]
label = "Import field"
widget = "import_field.import_btn"
```

A **story flag** is an on/off switch stored in the save file. One thing sets it, and other things
read it: open a chest and an NPC appears, pull a lever and a door unlocks. This step builds a chest
and an NPC that work that way.

**Starting from:** the S3 pair. This step needs only one deployed room, so you can also start fresh:
fork a suggested room (**Fields ▸ Import** → **Suggest a test room…** → **Import field**) and deploy
it ([S1](s1-fork-and-deploy.md)). A fresh room is fine for practice here and in S5, but
[S7](s7-package-a-campaign.md) packages the connected rooms, so it won't be part of the finished mod
unless you connect it.

## 1. Add a chest

In the Editor, add an entry under **Chests** in the tree. You get a solid chest with a lid that
opens, and FF9's centered *"Received …!"* box:

![A chest entry in the Editor forms — position, the item reward, and the required opened-flag](../../../docsite/assets/shots/editor-chest_mist.png)

- **Position (x, z)** — a spot on the walkable floor the player can reach. A new chest starts at
  0, 0, which is often off the floor, so move it.
- **Reward item (id/name, count)** — the treasure, by name (`Potion, 1`) or id. Use **Reward gil**
  instead to give money.
- **Opened-flag** — the flag that records the loot. The Workspace has already filled in a free number
  (8712 in a room with no flags yet).

To read that flag from another entry, give it a name:

1. Add an entry under **Flags** and set its **Name** to `chest_potion`. Its **Flag number** is the
   next free one (8713, since the chest has 8712). Leave it.
2. In the chest's **Opened-flag**, replace the number with `chest_potion`.

The chest and the NPC must both use the name.

A flag number means the same switch in every room, but each room you fork on its own starts counting
at 8712. If you add flags to a second room, give them numbers the first room doesn't use.

## 2. Gate an NPC on the flag

On an NPC entry (a new one, or the one from S2), set **Appears when flag set** to `chest_potion`. Give
the NPC a line that mentions the loot.

Press **Check**. If an NPC waits for a flag that nothing in the room sets, the **Problems** panel says
it can never appear.

## 3. Verify persistence

Deploy, reload, then:

1. Look where the NPC should be. It isn't there yet.
2. Open the chest. The lid opens and the box says *"Received Potion!"*.
3. Press the chest again. It stays open and gives nothing more.
4. Leave the room and come back, or press **~** → **Go** → **Reload field**. The NPC is there. It
   didn't appear at once because the game reads the flag when the field loads.
5. Close the game, start it again, and choose **Continue**. The game autosaves each time a field
   loads, so you don't need a save point.

**What you should see:** after loading, the chest is still open and the NPC is still there. The flag
is stored in the save file.

A locked door works the same way: set **Opens when flag set** on the gateway form from S3, and the
exit stays shut until the flag is set. For an invisible trigger on the floor, such as a message zone or
a pickup with no chest, use the [`[[event]]`](../FORMAT.md#event-optional-repeatable) form. It uses the
same flags.

## Next

- [S5 — A cutscene and music](s5-cutscene-and-music.md).
- Flag ranges, naming, and flags shared across a campaign:
  [story flags & branching](../FORMAT.md#story-flags--branching).
