# 08 — Dialogue choices & a cutscene

```toml
[tutorial]
goal = "A branching choice menu and a scripted actor scene."
requires = ["game", "gui"]

[[tutorial.ui]]
label = "Prompt"
widget = "form:choice.prompt"

[[tutorial.ui]]
label = "Option text"
widget = "form:choice-option.text"

[[tutorial.ui]]
label = "Reply"
widget = "form:choice-option.reply"

[[tutorial.ui]]
label = "Give item"
widget = "form:choice-option.give_item"

[[tutorial.ui]]
label = "Set flag (name/idx, val)"
widget = "form:choice-option.set_flag"

[[tutorial.ui]]
label = "Zone (x z; x z; ...)"
widget = "form:choice.zone"

[[tutorial.ui]]
label = "Flag number"
widget = "form:flag.index"

[[tutorial.ui]]
label = "Appears when flag set"
widget = "form:npc.requires_flag"

[[tutorial.ui]]
label = "Play once"
widget = "form:cutscene.once"

[[tutorial.ui]]
label = "Then warp to field"
widget = "form:cutscene.then_warp"
```

Add two things to a field: a choice menu on an NPC, and a cutscene that plays when the player enters.
You build both in the Workspace's forms, which write them into the project's `field.toml` file.

**Starting from:** a field project of your own, open in the Workspace and deployed once. Use the core
track's room ([S1](s1-fork-and-deploy.md)) or a new field from [03](03-original-art-field.md). The
bundled examples open read-only.

The positions below fit a field made in [tutorial 03](03-original-art-field.md). On any other
room, including the core track's fork, pick your own spots on its floor. The room drawn beside the
Editor's forms has a **Place** tool that puts a new NPC where you click. **Check** and
**Check staging** report anything placed off the walkable floor.

## 1. A dialogue choice

A choice attaches a menu to an NPC, or to a floor zone for a lever or sign. Its options can give
items, charge gil and set story flags. A story flag is a yes/no value kept in the save.

1. **The NPC.** In the left-hand tree, select the field's **NPCs** group, click **Add NPC**, and set
   **Name** to `Merchant` and **Position (x, z)** to `300, -700`, clear of where the player
   starts. A new NPC has no position, and the build refuses one without it.
   [S2](s2-add-an-npc.md) covers the rest of the NPC form.
2. **A story flag.** Select **Flags** → **Add Flag** and name it `bought_potion`. Its
   **Flag number** is filled in for you, from the range the game itself doesn't use.
3. **The choice.** Select **Choices** → **Add Choice**. In its form, set **NPC** to `Merchant`
   (the same text as the NPC's **Name**) and **Prompt** to `Buy a Potion for 100 gil?`.

A new choice starts with two options, `Yes` and `No`, in the list under
**Options (top-to-bottom; Cancel/B picks the last)**. Select a row to edit it below the list:

- `Yes` row: **Option text** `Yes.`, **Reply** `A wise purchase.`, **Give item** `Potion, 1`,
  **Gil** `-100` (negative charges the player), and **Set flag (name/idx, val)** `bought_potion, 1`.
- `No` row: **Option text** `No.`, **Reply** `Another time.`

Keep the decline row last, because Cancel/B picks the last row unless you change **Cancel row**. The
buttons under the list add, update, remove and reorder rows. **Ctrl-S** saves. The **Problems** panel
updates as you go.

For a lever or sign, leave **NPC** empty and fill **Zone (x z; x z; ...)** with the 4 corners of an
area on the floor. The shape must be convex (no corner pointing inwards). With **Trigger (zone)**
blank, the player presses the action button to open the menu, and can open it again. With `walk`, the
menu opens when the player steps in.

The forms write this. The flag number is the first free one, which is 8712 on a field with no flags
yet:

```toml
[[npc]]
name = "Merchant"
preset = "vivi"
pos = [300, -700]

[[flag]]
name = "bought_potion"
index = 8712

[[choice]]
npc = "Merchant"                       # must match an [[npc]] name
prompt = "Buy a Potion for 100 gil?"
[[choice.options]]
text = "Yes."
reply = "A wise purchase."
give_item = ["Potion", 1]              # [item name-or-id, count]
gil = -100
set_flag = ["bought_potion", 1]        # a [[flag]] name or an index
[[choice.options]]
text = "No."                           # put the decline row LAST: cancel/B selects it
reply = "Another time."
```

## 2. Branch on the flag

Other content in the field can depend on the flag. Add a second NPC that appears only after the
purchase: **NPCs** → **Add NPC**, name it `Collector`, set **Position (x, z)** to `500, -700`, give it
a **Dialogue** line, and set **Appears when flag set** to `bought_potion`.

```toml
[[npc]]
name = "Collector"
preset = "steiner"
pos = [500, -700]
dialogue = "So you found a Potion..."
requires_flag = "bought_potion"        # hidden until the flag is set (a [[flag]] name or an index)
```

If you number flags by hand, start at 8712 and stay below 14664. The kit uses numbers from 14664 up
for its own flags, such as the one that makes a cutscene play once. **Check** reports collisions. Flags
that last only for one visit, and flags shared between fields, are covered in
[FORMAT.md §Story flags](../FORMAT.md#story-flags--branching).

## 3. An entry cutscene

A cutscene runs a list of steps in order while the player's controls are locked. Steps can make NPCs
walk, turn, gesture and speak. In this one, Vivi walks in and greets the player.

1. **The actor.** Add an NPC named `vivi` with the `vivi` preset, and set its **Position (x, z)**
   to `0, -300`. He stands there after the scene, and on later visits.
2. **The scene.** Open **Fields ▸ Cutscene** and press **＋ Add scene…**. Its **Settings** open. Leave
   **Play once** checked: the scene plays once per save, and the kit picks a flag to remember it.
   To play the scene on every entry instead, uncheck it and press **Apply**.
3. **The cast.** In the **In this scene** row above the steps, pick `vivi` from **Add someone…**.
4. **The steps.** A new scene already holds one placeholder step, the line `A new scene.`. Select it
   and turn it into the first step below: set **Who:** to `vivi`, choose what it **Does:**, fill in the
   value, and press **Apply**. Then press **＋ Step** once. From there on, each **Apply** adds the step
   and opens the next one:
   1. **Appear at a place**: `-2000, -300` (off-screen, so he can walk in).
   2. **Walk to a place**: `0, -300`. **Pick on the stage** lets you click the spot instead.
   3. **Turn to face the player**.
   4. **Play an animation**: `glad`. **Browse…** previews the actor's animations and writes the name
      you pick.
   5. **Say a line**: `...hi.`, with **Speaker name** `[VIVI]` under **More options**.

**Check staging** warns about any walk that would stall the scene. **▶ Storyboard** steps through the
scene one moment at a time. Every actor has its own list of animation names, and the words `idle`,
`walk`, `run`, `left` and `right` work for all of them.

The block below builds the same scene. The Cutscene tab writes it slightly differently, as a
one-entry `[[cutscene]]` list with its own `flag` number:

```toml
[[npc]]
name = "vivi"
preset = "vivi"
pos = [0, -300]              # where he stands after the scene, and on later visits
dialogue = "..."

[cutscene]
actors = ["vivi"]            # with one actor, every step below is his
once = true                  # once per save; false = every entry
steps = [
  { teleport = [-2000, -300] },   # start off-screen
  { walk = [0, -300] },           # walk to the resting spot
  { face_player = true },
  { animation = "glad" },         # gesture by name
  { say = "...hi.", speaker = "[VIVI]" },
]
```

Other things a scene can do:

- Without a cast it is narration only: lines, waits and flag changes.
- It can end by moving the player to another field. Set **Then warp to field** in **Settings**. In a story that a
  [hub](s8-give-your-stories-a-hub.md) offers, `end` there sends the player home and marks the story as finished.
- It can have several actors, the player included. Pick the actor of each step in **Who:**. A spoken
  line points its window at that actor.
- Two steps can happen at once. Tick **Runs together with the previous step** on a walk, route,
  animation or turn.

Every key: [FORMAT.md §cutscene](../FORMAT.md#cutscene--cutscene-optional).

## 4. Test

Press **Deploy** (**F9**) with the destination you picked on **Play ▸ Build & Deploy** (see
[03 §2](03-original-art-field.md#2-deploy-the-placeholder-first)), then in the game **~** → **Go** →
**Reload field**. The `~` menu comes with the Dream World IX engine bundle.

**What you should see:** on entry Vivi walks in, turns to you, gestures and says his line, then
control returns. Talking to the Merchant opens the menu; picking **Yes.** takes 100 gil and gives a
Potion. The Collector checks the flag only when the field loads, so leave and come back (or
**~** → **Go** → **Reload field**) to see them.

A **Play once** cutscene does not play again on the same save. While you work on it, uncheck
**Play once** in the scene's **Settings** and press **Apply**. You can also start a New Game, or clear
the scene's flag in **~** → **Flags**. The flag number is **Once-flag override** in those settings,
under **Advanced options** in Guided mode.

## From the command line

The same blocks can be written by hand in the `field.toml` (every key:
[`[[choice]]`](../FORMAT.md#choice-optional-repeatable),
[`[cutscene]`](../FORMAT.md#cutscene--cutscene-optional)). Check and build it with:

```powershell
ff9mapkit lint <project>\<name>.field.toml
ff9mapkit animations vivi
ff9mapkit build <project>\<name>.field.toml --out dist --mod-name MyRoom
```

`animations vivi` lists a preset's gesture names (`ff9mapkit models <GEO name>` does the same for a
plain model). `ff9mapkit deploy <field.toml> --id <id> --apply` deploys to one id and can be undone, as
the Build & Deploy tab does ([C3](c3-deploy-automation.md)). Installing a build by hand is in
[01 §4-5](01-first-fork.md#4-lint-build-install).
