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

The room from S1 has no NPCs of your own yet (a verbatim fork still shows the donor's own
cast). This step adds one with a dialogue line, and teaches the loop every later step runs on.

**Starting from:** the S1 fork open in the Workspace. To recreate it: **Fields ▸ Import** →
**Suggest a test room…** → **Import field** ([S1](s1-fork-and-deploy.md)).

## 1. Add the NPC

Select the field's node in the left-hand tree → the **Editor** tab shows its forms, with the
room drawn beside them. The quickest way to add an NPC is to place it: pick the room's **Place**
tool and click a spot on the walkable floor. That adds a new NPC standing there and opens its
form. (**Add NPC** on the tree's **NPCs** group adds one with no position yet: type its x and z
before you deploy, or lint stops the build.)

![An NPC entry in the Editor forms — name, model, dialogue with the live wrap preview, position, and story-flag gates](../../../docsite/assets/shots/editor-npc_mist.png)

- **Name** — any label; it names the entry in the tree.
- **Preset** — which model it uses; **Browse…** opens the catalog with portraits.
- **Dialogue** — the line spoken on talk. The preview under the box renders it in FF9's real
  window geometry, so overflow is visible *before* the game shows it.
- **Position (x, z)** — where it stands. Type it, or drag the NPC on the room (the **Select**
  tool moves what is already placed; **Place** always adds a new one). A position off the
  walkable floor gets a lint finding, not a silent no-show.
- **Appears when flag set** — gates the NPC behind a story flag. Leave it blank for now;
  [S4](s4-story-flags.md) uses this control.

**Ctrl-S** saves. The **Problems** console (bottom) lints live — a clean save here is the
offline half of the verification, never a replacement for looking at the game.

## 2. Deploy and look

**Play ▸ Build & Deploy** → **Build / Deploy** (or **Deploy** above the tabs, **F9**, which saves everything and deploys in one press). In the
game: **~ → Reload field**. No relaunch — the id is already registered from S1.

**What you should see:** the NPC standing at the chosen spot; talking to it opens your line,
wrapped exactly as the preview showed.

## 3. The development loop

That was the whole cycle: **edit → Deploy (F9) → ~ Reload → look.** Two rules make it reliable:

- **One change per reload.** When something breaks, the last edit is the suspect — a batch of
  edits has no suspect.
- **The status bar tracks drift.** The `game: in sync` / `game: N ahead` chip compares the open
  project with what you last deployed (it can't see the running game, so press ~ → Reload field
  after each deploy); the change list behind it answers "what did I change since the last
  deploy?"

## Next

- [S3 — Connect two fields with gateways](s3-gateways.md).
- Every NPC key this step skipped: [`[[npc]]` in the reference](../FORMAT.md#npc-optional-repeatable).
