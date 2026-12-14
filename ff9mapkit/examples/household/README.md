# household — a living sim from one block

Bilba lives in this room. A single `[household]` table gives her five needs (hunger, thirst, energy,
hygiene, fun) that drift down on their own, and a prop for each. Leave her alone and she looks after
herself, turns in at night, and sleeps. Or order her about: stand at an object, press Confirm at the "!"
bubble and pick the row. Orders queue behind what she is doing. A need at 0 makes her faint (never die):
she lies there while it creeps back, then gets up.

`[household.job]` adds a workday: she sorts mail at the desk (a shift pays real gil, cashed at the ledger on
the desk) and studies to raise a skill that survives the save. `[household.shop]` adds buy mode: press
SELECT anywhere (or walk up to the moogle) and buy a toy that appears where you stand.

```
ff9mapkit lint  examples/household/household.field.toml
ff9mapkit build examples/household/household.field.toml --out dist --mod-name Household
```

(From the kit root, `ff9mapkit/`; `build` is offline and writes only to `dist`.)

**In the Workspace:** **Field ▸ Open Field…** and pick `household.field.toml`. A bundled example opens
read-only, so copy it to a folder of your own first (the banner says so; the Cutscene tab's **Copy to a
folder of mine…** button makes the copy and opens it), then in **Play ▸ Build & Deploy** pick **Deploy at
its own id** and press **Build / Deploy** (F9). From the command line:
`ff9mapkit deploy examples/household/household.field.toml --id 4811 --apply` (a dry run without `--apply`).

## What the one block generates

Everything below the `[household]` line: the need table, the day clock, the drift rates, the HUD strip, her
whole behavior tree and the steward's menus. Every number defaults to the value the Manor arc tuned
in-game; override any of them under `[household]`, `[household.need.<name>]`, `[household.job]` and
`[household.shop]`. Every dial is in [`docs/FORMAT.md`](../../docs/FORMAT.md) § `[household]`.

The defaults place the objects for **this** room (x ±1220, z 257..-1931). In another room, give each
need's `pos` and `spot` yourself.

## Reaching it

It is an ordinary **novel field** (id 4811) with placeholder art in `art/`, and it runs on **stock
Memoria** — no donor, no engine patches. Getting into it in-game is up to you: after a deploy and a
relaunch, warp there with the debug menu (**~ → Warp to field → 4811**; the `~` menu comes with the
Dream World IX engine bundle), or give another field a gateway to it.
