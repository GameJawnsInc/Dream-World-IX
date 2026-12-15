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
```

This step forks a second room and wires walk-through exits between the two — a **gateway** is a
region the player walks into that warps to another field.

**Starting from:** the S1/S2 room, deployed **at its own id** (say `4200`). The fork already has
that id; if you deployed it In-place or to the Test slot in S1, redeploy it with **Deploy at its
own id** (Build & Deploy remembers that choice for this room from then on). To recreate it: fork
any suggested room (**Suggest a test room…**) and deploy it ([S1](s1-fork-and-deploy.md)).

## 1. A second room

Repeat the S1 fork — **Fields ▸ Import**, another suggestion or any donor — into its own folder,
and give it a **different id** in the **Field id:** box before **Import field** — say `4201`
(left on *auto*, it gets the next free one; every deployed field needs its own id, since the
engine's registry is global). You can also change
**Field ID** later in the Editor's field form.

Give it its own name too, in **Name (optional):** — say `MYROOM2`. A fork is named after its
donor's area (every Treno room forks as `TRNO_NATIVE`), and the name keys the room's script and
art files, so two forks from one area would share them. A deploy that would do that stops and
says so. Deploy it with **Deploy at its own id** or
**Install to game**; the Test slot holds one room at a time, so it can't hold both. The first
deploy of each new id needs one game relaunch.

## 2. A gateway out

Forking the second room opened it in the Editor. Go back to the first: **Field ▸ Open Field…**
(or its row under **Recent** on Home). Add an entry under **Gateways**:

![A gateway entry in the Editor forms — destination field, entrance, and the walk-out zone corners](../../../docsite/assets/shots/editor-gateway_mist.png)

- **To field id** — the destination (`4201`).
- **Zone (x z; x z; ...)** — four `x z` corner pairs of the region the player walks into, placed at the doorway
  on the walkable floor. Order matters one way: the **first edge is the walk-out direction** —
  the edge the player crosses.
- **Entrance** — which arrival spot in the destination to appear at; `0` (the default) is the
  field's own default arrival. On a verbatim fork like this one, the donor's own script decides
  where each entrance number lands, so `0` puts you wherever the donor's default arrival is. (On a
  field you author yourself, per-door spots are
  [`[[player.arrival]]`](../FORMAT.md#playerarrival-optional-repeatable--per-door-arrival-spots);
  lint says they are ignored on a verbatim fork.)

**Ctrl-S**, deploy, **~ → Reload field**, and walk into the zone.

**What you should see:** a fade, then the second room, with the party at its arrival spot.

## 3. The return gateway

Same form in the second room, pointing back at the first (`to = 4200`). Deploy, reload, and
walk the loop both ways.

The donor's own doors are still there, and they still lead into the real game (at the very start
of the story, since a fork knows nothing of your save's progress). To send one of them to your
other room instead, open the room's `.field.toml` in a text editor (it is in the folder you forked into): under
`[verbatim_eb]` a comment lists each real exit, and below it is a commented `retarget` line. Remove its
`# ` and set the exit to your room's id, e.g. `retarget = { 1907 = 4201 }` (more doors: more pairs on
the same line, separated by commas). [Tutorial 18](18-remix-a-real-field.md#6-send-its-doors-somewhere-new)
covers re-routing doors, and the rest of remixing a real room.

A gateway can also be drawn directly on the field art: on the **Editor**, the room beside the form has a
**Regions** tool — the visual route (no separate tutorial yet; the form above is the canonical path). The same form's
**Opens when flag set** field locks a door behind a story flag — covered next.

## Next

- [S4 — Story flags](s4-story-flags.md): a chest that stays looted, and an NPC gated on it.
- Every gateway key (including world-map exits): [`[[gateway]]` in the reference](../FORMAT.md#gateway-optional-repeatable).
