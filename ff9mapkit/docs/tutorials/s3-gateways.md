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

**Starting from:** the S1/S2 room, deployed **at its own id** (say `4200`). If you used In-place
or the Test slot in S1, set its **Field ID** in the Editor's field form to an id of your own and
redeploy it with **Deploy at its own id**. To recreate it: fork any vetted room
(**Suggest a test room…**) and deploy it ([S1](s1-fork-and-deploy.md)).

## 1. A second room

Repeat the S1 fork — **Fields ▸ Import**, another suggestion or any donor — into its own folder,
and give it a **different id** in the **Field id:** box before **Import field** — say `4201`
(left on *auto*, it gets the next free one; every deployed field needs its own id, since the
engine's registry is global). You can also change
**Field ID** later in the Editor's field form. Deploy it with **Deploy at its own id** or
**Install to game**; the Test slot holds one room at a time, so it can't hold both. The first
deploy of each new id needs one game relaunch.

## 2. A gateway out

Open the first room in the Editor and add an entry under **Gateways**:

![A gateway entry in the Editor forms — destination field, entrance, and the walk-out zone corners](../../../docsite/assets/shots/editor-gateway_mist.png)

- **To field id** — the destination (`4201`).
- **Zone (x z; x z; ...)** — four `x z` corner pairs of the region the player walks into, placed at the doorway
  on the walkable floor. Order matters one way: the **first edge is the walk-out direction** —
  the edge the player crosses.
- **Entrance** — which arrival spot in the destination to appear at; `0` (the default) is the
  field's own default arrival. Per-door arrival spots are
  [`[[player.arrival]]`](../FORMAT.md#playerarrival-optional-repeatable--per-door-arrival-spots)
  when one door needs its own landing.

**Ctrl-S**, deploy, **~ → Reload field**, and walk into the zone.

**What you should see:** a fade, then the second room, with the party at its arrival spot.

## 3. The return gateway

Same form in the second room, pointing back at the first (`to = 4200`). Deploy, reload, and
walk the loop both ways.

A gateway can also be drawn directly on the field art: on the **Editor**, the room beside the form has a
**Regions** tool — the visual route (no separate tutorial yet; the form above is the canonical path). The same form's
**Opens when flag set** field locks a door behind a story flag — covered next.

## Next

- [S4 — Story flags](s4-story-flags.md): a chest that stays looted, and an NPC gated on it.
- Every gateway key (including world-map exits): [`[[gateway]]` in the reference](../FORMAT.md#gateway-optional-repeatable).
