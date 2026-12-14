# C1 — The CLI: fork, edit, deploy

```toml
[tutorial]
track = "C"
step = 1
goal = "The core-track competence, terminal-native: fork a room, add an NPC, deploy, reload in-game."
requires = ["game", "assets"]
```

Everything the Workspace does routes through the `ff9mapkit` command line; this step does the
core track's S1–S2 directly in the terminal. If `ff9mapkit` is not on PATH, `py -m ff9mapkit
<cmd>` is identical.

One scope note up front: S1–S2 is where Track C's *step-by-step* depth deliberately stops. The
track does not re-walk gateways, flags, cutscenes, and encounters one feature at a time — all of
them work identically from the terminal, [C2 §3](c2-field-toml-by-hand.md) shows the whole set
as text, and [`FORMAT.md`](../FORMAT.md) documents every key. For the walked, deploy-and-verify
treatment of each feature, use the core track's [S3](s3-gateways.md)–[S6](s6-encounters.md) —
the forms there are writing exactly the TOML you will write here.

**Starting from:** a toolkit set up for command-line use ([CLI.md](../CLI.md#setup-by-hand), with the `assets` extra).
Verify:

```powershell
ff9mapkit doctor
```

It must report the game install found and `templates : extracted`.

## 1. Pick a donor field

```powershell
ff9mapkit list-fields glgv          # filter by zone code: iccv, grgr, alxt, trno, vgdl, ...
```

Zone codes are FBG-folder substrings. `ff9mapkit find-field` matches a field id or part of a
field's file or script name (`ff9mapkit find-field treno`, `grgr`). Friendly place names
(`"ice cavern"`) work only from a source checkout, which carries the name table the installed kit
leaves out; the Workspace's **Fields ▸ Import** ▸ **Cards…** shows every real field's background
art instead. To see what a fork will and won't reproduce before committing:

```powershell
ff9mapkit fork-report glgv_map792_gv_rm1_0 --explain
```

## 2. Fork it

```powershell
ff9mapkit import glgv_map792_gv_rm1_0 --out myroom --name MYROOM --verbatim
```

This writes `myroom\MYROOM.field.toml` plus the scene sidecars — and, with `--verbatim` (the
truest mode), the donor's real event script and text. The command prints the **walkmesh
bounds** — the box the walkable floor sits in. The floor is usually a smaller shape inside it, so
a point inside the bounds can still be off the floor (the position in step 3 is on this donor's floor).

## 3. Add the NPC — in the file

The forms the Workspace showed in S2 were writing TOML; here is the same NPC written directly.
Open `myroom\MYROOM.field.toml` and add:

```toml
[[npc]]
name = "Guide"
preset = "vivi"              # a cast model by name; `ff9mapkit archetypes` lists them
pos = [600, -450]            # world (x, z) on the walkable floor, clear of the spawn
dialogue = "This line is not in the original game."
```

On a verbatim fork the donor's script keeps running; the `[[npc]]` is layered on top.
(`ff9mapkit edit myroom\MYROOM.field.toml` opens the same file in the form editor — the two
surfaces edit one file.)

## 4. Lint

```powershell
ff9mapkit lint myroom\MYROOM.field.toml
```

Every offline validator: off-walkmesh content, wall clearance, dead flags, layer geometry. A
clean lint is the offline half of verification — the in-game look still decides.

## 5. Deploy and reload

The test-slot deploy:

```powershell
ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply
```

`--id` names the slot the deploy owns; without `--apply` it only prints the plan. It reverts the
slot's previous deploy first and writes a `revert_deploy_30001.py` to undo this one. From a repo
checkout, `py tools\deploy_field.py myroom\MYROOM.field.toml --id 30001` is the same deploy,
applied straight away; pass `--id` explicitly there too, or it uses the shared default slot.

The first deploy of a new id needs one game relaunch (it registers the id). After that, the
loop from S2 applies unchanged:

**edit → deploy → ~ → Go → Reload field → look.**

Verify in-game: the field renders, the NPC is present, talking to it shows the line. To undo:

```powershell
py tools\scroll_out\revert_deploy_30001.py
```

That is the path on a repo checkout. On an installed copy the script lives in the per-user cache:
the deploy prints its path. The Workspace lists every deploy with an undo script in the **Deployed here** box on
**Play ▸ Build & Deploy**, where **Revert selected…** runs it. To install a field into a mod folder of its own instead, drop `--id`
(`ff9mapkit deploy myroom\MYROOM.field.toml --apply`), or build and register the folder by hand —
[tutorial 01 §4–5](01-first-fork.md) covers that route and the New Game override.

## The bridge back to the GUI

Every Workspace action streams the verbs it runs into the Output console —
[C4](c4-gui-cli-bridge.md) maps the two surfaces action by action. The reverse holds too:
anything built here opens in the Workspace (**Field ▸ Open Field…** → the `field.toml`).

## Next

- [C2 — `field.toml` by hand](c2-field-toml-by-hand.md): what every form was writing.
- Deploy internals — slots, reverts, mod-folder resolution, relaunch rules:
  [C3 — Deploy automation](c3-deploy-automation.md).
- The full first-fork walkthrough with install-folder registration:
  [01 — First fork](01-first-fork.md).
