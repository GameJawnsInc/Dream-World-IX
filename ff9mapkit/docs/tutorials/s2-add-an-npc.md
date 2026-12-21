# S2 — Add an NPC and dialogue

```toml
[tutorial]
track = "S"
step = 2
builds_on = ["s1-fork-and-deploy"]
goal = "Add an NPC with your own dialogue line, and learn the edit → deploy → reload loop."
requires = ["game", "gui", "assets", "engine-bundle"]

[[tutorial.ui]]
label = "Name"
widget = "form:npc.name"

[[tutorial.ui]]
label = "Preset"
widget = "form:npc.preset"

[[tutorial.ui]]
label = "Dialogue"
widget = "form:npc.dialogue"

[[tutorial.ui]]
label = "Position (x, z)"
widget = "form:npc.pos"

[[tutorial.ui]]
label = "Appears when flag set"
widget = "form:npc.requires_flag"
```

The room from S1 has no NPCs of your own yet. A verbatim fork still shows the donor room's own cast.
This step adds one NPC with a line of dialogue, and introduces the edit, deploy and reload loop that
every later step uses.

**Starting from:** the S1 fork, open in the Workspace. To recreate it: **Fields ▸ Import** →
**Suggest a test room…** → **Import field** ([S1](s1-fork-and-deploy.md)).

## 1. Add the NPC

Select the field in the left-hand tree. The **Editor** tab shows its forms, with the room drawn
beside them. Pick the room's **Place** tool and click a spot on the walkable floor. A new NPC stands
there and its form opens.

You can also use **Add NPC** on the tree's **NPCs** group. That NPC has no position yet, so type its
x and z before you deploy, or the build stops with an error.

![An NPC entry in the Editor forms — name, model, dialogue with the live wrap preview, position, and story-flag gates](../../../docsite/assets/shots/editor-npc_mist.png)

- **Name** — any label. It names the entry in the tree.
- **Preset** — which character it looks like. **Browse…** opens a searchable list.
- **Dialogue** — the line it says when you talk to it. The preview under the box shows how the line
  fits FF9's window, so you can fix one that is too long before you deploy.
- **Position (x, z)** — where it stands. Type it, or drag the NPC on the room with the **Select**
  tool. (**Place** always adds a new one.) **Check** warns about a position off the walkable floor.
- **Appears when flag set** — shows the NPC only after a story flag is set. Leave it blank for now;
  [S4](s4-story-flags.md) uses it.

Press **Ctrl-S** to save, then **Check** in the toolbar. The **Problems** panel at the bottom lists
anything wrong with the field. A clean check doesn't prove the room plays right, so look at it in the
game too.

## 2. Deploy and look

Press **Deploy** above the tabs (**F9**). It saves everything and deploys in one press.
**Build / Deploy** on **Play ▸ Build & Deploy** does the same job. In the game, press
**~ → Reload field**. You don't need to relaunch, because S1 already registered the id.

**What you should see:** the NPC stands at the spot you chose. Talk to it, and your line opens,
wrapped as in the preview.

## 3. The development loop

That is the whole cycle: edit, deploy (**F9**), **~ → Reload field**, look. Two habits help:

- **Make one change per reload.** When something breaks, you know which edit did it.
- **Watch the status bar.** It shows `game: in sync`, or `game: N ahead` when the open project has N
  changes you haven't deployed. Click it to list them. It can't see the running game, so press
  **~ → Reload field** after each deploy.

## Next

- [S3 — Connect two fields with gateways](s3-gateways.md).
- Every NPC setting this step skipped: [`[[npc]]` in the reference](../FORMAT.md#npc-optional-repeatable).
