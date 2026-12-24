# C2 — `field.toml` by hand

```toml
[tutorial]
track = "C"
step = 2
builds_on = ["c1-cli-fork-edit-deploy"]
goal = "Read and edit the project file that the forms and commands write."
requires = ["game", "assets"]
```

A field project is one TOML file, plus the art, camera and floor files it names. The Workspace forms
and `ff9mapkit edit` write that file. On this page you edit it by hand.

**Starting from:** C1's fork (`myroom\MYROOM.field.toml`). Any field project works.

## 1. What the import wrote

Open `myroom\MYROOM.field.toml`. The parts every field has:

```toml
[field]
id = 4100             # your field's id: 4000 to 32767, except 9000-9012 (the world map) and 16000 (the ending)
name = "MYROOM"       # names the script and the background folder
area = 36             # 10 to 99 (the game reads exactly two digits)
```

C1's import didn't pass `--id`, so the import picked a free id and printed it as `field id: N`. That
is 4100 on an install with no other custom fields. C1's `deploy --id 30001` used a different id for
that deploy only. It did not change this line.

A verbatim fork also has a `[verbatim_eb]` block, which points at the donor's real event script. Leave
it alone. Your content is added on top of it.

`[field]`, a camera and a walkmesh (the walkable floor) make a complete field that builds. Every other
block is optional.

## 2. The one syntax rule that matters

TOML has two kinds of block, and the kit uses both:

- `[encounter]`, in single brackets, appears once per field. Writing it twice is an error.
- `[[npc]]`, in double brackets, can repeat. Each `[[npc]]` block is one more NPC.

The headings in [`FORMAT.md`](../FORMAT.md) show which kind each block is.

## 3. The core track, as text

These are the blocks the core track builds with forms in S2–S6. Use them as a reference. If one
doesn't behave, [S3](s3-gateways.md)–[S6](s6-encounters.md) build each of them step by step.

```toml
[[npc]]
name = "Guide"
preset = "vivi"
pos = [600, -450]
dialogue = "This line is not in the original game."
requires_flag = "chest_potion"     # S4: appears only after the chest is opened

[[gateway]]
to = 30002                         # S3: exit to the second room
entrance = 0
zone = [[1950, -750], [2350, -750], [2350, -600], [1950, -600]]   # far edge first

[[chest]]
pos = [0, 80]
item = ["Potion", 1]
flag = "chest_potion"              # S4: remembers the chest was opened, kept in the save

[[flag]]
name = "chest_potion"
index = 8720                       # yours: 8712 to 14663 (the kit's own flags start at 14664)

[cutscene]                         # S5: three steps, control locked, plays once
once = true
steps = [
  { say = "The hut is silent..." },
  { wait = 30 },
  { say = "...for now." },
]

[encounter]                        # S6: random battles
scene = "BSC_EF_R007"
freq = 64

[music]
song = 9                           # S5: field BGM (9 = Vivi's Theme)
```

C1's room already has the Guide, so leave out the first block if you paste these there. The result
builds, but C1's room is a verbatim fork, and `lint` warns about two of the blocks:

- `[cutscene]` is ignored. A verbatim fork plays only a scene with a cast, set with `actors`.
- `[encounter]` adds no battles. It only sets the battle music, and the donor's own encounters still
  play.

Use those two in a re-authorable fork or a new field ([S5](s5-cutscene-and-music.md),
[S6](s6-encounters.md)). The other blocks work on a verbatim fork.

To find out what a block does, look its name up in the [reference](../FORMAT.md). It lists each block's
keys, defaults and limits.

## 4. Edit, lint, deploy

Check and deploy a hand edit the same way as any other:

```powershell
ff9mapkit lint myroom\MYROOM.field.toml
ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply
```

`lint` catches common hand-editing mistakes: a position off the floor, a flag number the game already
uses, a `requires_flag` that nothing sets, a zone with the wrong number of points.

If you open the file in the Workspace, the forms show your hand edits. Saving a form writes back to
the same file.

## 5. The optional scene split

One file is the default. If you work in Blender, a project can be two files:

- `<x>.scene.toml` holds the cameras, walkmesh, layers and positions. The Blender add-on writes it and
  overwrites it on each export.
- `<x>.field.toml` holds the dialogue, conditions and events. You write it.

`build` joins the two by each entity's `name`, so exporting again never overwrites your logic. See
[the split in the reference](../FORMAT.md#two-files-scene-spatial--field-logic).

## Next

- [C3 — Deploy automation](c3-deploy-automation.md): slots, reverts and when to relaunch.
- [`FORMAT.md`](../FORMAT.md): the reference for every block.
