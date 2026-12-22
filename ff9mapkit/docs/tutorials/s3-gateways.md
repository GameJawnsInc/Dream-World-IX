# S3 — Connect two fields with gateways

```toml
[tutorial]
track = "S"
step = 3
builds_on = ["s2-add-an-npc"]
goal = "Fork a second room and connect the two with gateways, both directions."
requires = ["game", "gui", "assets", "engine-bundle"]

[[tutorial.ui]]
label = "Suggest a test room…"
widget = "import_field.rooms_btn"

[[tutorial.ui]]
label = "To field id"
widget = "form:gateway.to"

[[tutorial.ui]]
label = "Zone (x z; x z; ...)"
widget = "form:gateway.zone"

[[tutorial.ui]]
label = "Entrance"
widget = "form:gateway.entrance"

[[tutorial.ui]]
label = "Opens when flag set"
widget = "form:gateway.requires_flag"

[[tutorial.ui]]
label = "Later leads to"
widget = "form:gateway.later"
```

This step forks a second room and connects it to the first. A **gateway** is an area on the floor
that sends the player to another field when they walk into it.

**Starting from:** the S1/S2 room, deployed **at its own id** (say `4200`). If you deployed it
In-place or to the Test slot in S1, deploy it again with **Deploy at its own id**. Build & Deploy
remembers that choice for this room. To recreate the room, fork any suggested one
(**Suggest a test room…**) and deploy it ([S1](s1-fork-and-deploy.md)).

## 1. A second room

Repeat the S1 fork on **Fields ▸ Import** with another room. Before you press **Import field**, set
two boxes:

- **Field id:** a different id, say `4201`. If you leave it on *auto*, the room gets the next free
  one. You can change **Field ID** later in the Editor's field form.
- **Name (optional):** a name of its own, say `MYROOM2`. Without one, a fork is named after its
  donor's area, so every Treno room becomes `TRNO_NATIVE`. The name also names the room's script and
  art files, so two rooms with one name would overwrite each other. A deploy that would do that stops
  and says so.

Deploy it with **Deploy at its own id**. The Test slot holds one room at a time, so it can't hold
both. The first deploy of each new id needs one game relaunch.

## 2. A gateway out

Forking the second room opened it in the Editor. Go back to the first room with
**Field ▸ Open Field…**, or its row under **Recent** on Home. Then add an entry under **Gateways** in
the tree:

![A gateway entry in the Editor forms — destination field, entrance, and the walk-out zone corners](../../../docsite/assets/shots/editor-gateway_mist.png)

- **To field id** — the destination (`4201`).
- **Zone (x z; x z; ...)** — the four corners of the area the player walks into, as `x z` pairs. The
  first two corners are the far edge, where the player leaves the room. Put the zone on open floor,
  well away from the donor's own doors. Those doors still work, and one can start several steps before
  the doorway you see, so it would catch the player before your gateway does. **Check** warns when
  your zone overlaps one. To use a donor door, point it at your room instead (end of step 3).
- **Entrance** — which arrival spot to use in the destination. `0` is the default. In a verbatim fork
  the donor's own script decides where each number lands, so `0` puts you at the donor's default
  arrival.

You can also draw the zone on the room beside the form: pick the **Regions** tool and click the four
corners.

In a field you author yourself, you set the arrival spots with
[`[[player.arrival]]`](../FORMAT.md#playerarrival-optional-repeatable--per-door-arrival-spots). A
verbatim fork ignores them.

Press **Ctrl-S**, deploy, press **~ → Reload field**, and walk into the zone.

**What you should see:** a fade, then the second room, with the party at its arrival spot.

## 3. The return gateway

Open the second room and add a gateway the same way, with **To field id** set to `4200`. Keep its zone
off the spot where the player arrives, and away from the donor's doors. Deploy, reload, and walk the
loop both ways. If you end up in a real FF9 room, you walked into a donor door: move your zone away
from it.

The donor's own doors are still there, and they still lead into the real game, at whatever point of
the story your save has reached.

You can send one of those doors to your other room instead:

1. Open the room's `.field.toml` in a text editor. It is in the folder you forked into.
2. Under `[verbatim_eb]`, add a line that sends an exit to your room's id, e.g.
   `retarget = { 1907 = 4201 }`. For more doors, add more pairs on the same line, separated by commas.

A new fork lists the room's exits in a comment there, above a ready-made `retarget` line. Saving in the
Workspace removes comments, so by now both are in the copy it kept beside the file,
`<NAME>.field.toml.bak`.

[Tutorial 18](18-remix-a-real-field.md#6-send-its-doors-somewhere-new) covers doors in more detail.

The gateway form's **Opens when flag set** box keeps a door shut until a story flag is set, and
**Later leads to** turns it to another room once one is. The next step covers flags.

## Next

- [S4 — Story flags](s4-story-flags.md): a chest that stays looted, and an NPC who appears after it.
- Every gateway setting, including world-map exits: [`[[gateway]]` in the reference](../FORMAT.md#gateway-optional-repeatable).
