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
label = "gEventGlobal bit"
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

Add the two core interaction pieces to a field: a branching **choice menu** on an NPC, and a
scripted **actor cutscene** that plays on entry. Both are built in the Workspace's forms, which
write declarative blocks into the `field.toml`.

**Starting from:** a field project of your own, open in the Workspace and deployed once: the core
track's room ([S1](s1-fork-and-deploy.md)) or a new field from [03](03-original-art-field.md). Author in your own project, never in a bundled example.

The positions below fit a field made in [tutorial 03](03-original-art-field.md). On any other
room — the core track's fork included — pick your own spots on its floor: the room drawn beside
the Editor's forms has a **Place** tool that puts a new NPC where you click, and lint and **Check
staging** flag anything off the walkable floor.

## 1. A dialogue choice

A choice attaches a menu to an NPC (or to a floor zone, for a lever or sign). Its options can give
items, charge gil, and set story flags.

1. **The NPC.** In the left-hand tree, select the field's **NPCs** group, click **Add NPC**, and set
   **Name** to `Merchant` and **Position (x, z)** to `300, -700`, clear of where the player
   starts ([S2](s2-add-an-npc.md) covers the NPC form). A new NPC has no position, and the build
   refuses one without it.
2. **A story flag.** Select **Flags** → **Add Flag** and name it `bought_potion`. Its
   **gEventGlobal bit** is filled in for you from the safe author band.
3. **The choice.** Select **Choices** → **Add Choice**. In its form, set **NPC** to `Merchant`
   (it must match the NPC's **Name**) and **Prompt** to `Buy a Potion for 100 gil?`.

A new choice starts with two options, `Yes` and `No`, in the list under
**Options (top-to-bottom; Cancel/B picks the last)**. Select a row to edit it below the list:

- `Yes` row: **Option text** `Yes.`, **Reply** `A wise purchase.`, **Give item** `Potion, 1`,
  **Gil** `-100` (negative charges the player), and **Set flag (name/idx, val)** `bought_potion, 1`.
- `No` row: **Option text** `No.`, **Reply** `Another time.`

Keep the decline row **last**: Cancel/B picks the last row unless you change **Cancel row**. The
buttons under the list add, update, remove and reorder rows. **Ctrl-S** saves; the **Problems**
panel lints as you go.

For a lever or sign instead of an NPC, leave **NPC** empty and fill **Zone (x z; x z; ...)** with 4
convex corners on the walkmesh. Leaving **Trigger (zone)** blank makes it press-to-open and
re-usable; `walk` makes it pop up when the player steps in.

The forms write this (**Add Flag** fills in the first free bit of the author band, 8712 on a
field with no flags yet):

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

Story flags gate other content across the whole field (and, with campaign or journey scopes, across
fields). Add a second NPC that only appears after the purchase: **NPCs** → **Add NPC**, name it
`Collector`, set **Position (x, z)** to `500, -700`, give it a **Dialogue** line, and set
**Appears when flag set** to `bought_potion`.

```toml
[[npc]]
name = "Collector"
preset = "steiner"
pos = [500, -700]
dialogue = "So you found a Potion..."
requires_flag = "bought_potion"        # hidden until the flag is set (a [[flag]] name or an index)
```

Hand-picked flag indices belong in the safe author band **[8712, 16048)**: start at 8712. The kit's
automatic once-guards (events, cutscenes, choices, on-entry, ATEs) live at the top of it, in per-lane
bands from **14664**. The allocator skips any index your project uses explicitly, so a hand-picked
flag never collides with an automatic one in the same build. Lint reports the remaining collisions.
Mechanics (save-persistent GLOB vs. per-visit MAP, scopes):
[FORMAT.md §Story flags](../FORMAT.md#story-flags--branching).

## 3. An entry cutscene

A cutscene runs ordered steps with player control locked, and can drive NPCs: walk, turn, gesture,
speak. This one has Vivi walk in and greet the player.

1. **The actor.** Add an NPC named `vivi` with the `vivi` preset, and set its **Position (x, z)**
   to `0, -300`: where it rests, and where it stands on replay visits.
2. **The scene.** Open **Fields ▸ Cutscene** and press **＋ Add scene…**. Its **Settings** open:
   leave **Play once** checked (it plays once ever, guarded by a save-persistent flag the kit picks;
   uncheck it to play on every entry).
3. **The cast.** In the **In this scene** row above the steps, pick `vivi` from **Add someone…**.
4. **The steps.** A new scene already holds one placeholder step (the line `A new scene.`). Select
   it and turn it into the first step below: set **Who:** to `vivi`, choose what it **Does:**, fill
   the value, and press **Apply** (that updates the placeholder). Then press **＋ Step** once:
   from there on, each **Apply** adds the step and opens the next row, so the rest type straight
   through:
   1. **Appear at a place** — `-2000, -300` (off-screen, so he can walk in);
   2. **Walk to a place** — `0, -300` (his resting spot; **Pick on the stage** takes a click instead);
   3. **Turn to face the player**;
   4. **Play an animation** — **Browse…** plays the actor's own clips and writes the name you pick
      (`glad`);
   5. **Say a line** — `...hi.`, with **Speaker name** `[VIVI]` under **More options**.

**Check staging** warns about any walk that would stall the scene, and **▶ Storyboard** steps
through it moment by moment. A gesture name works for any actor, not only the playable presets: an
NPC wearing a plain model, or the player, resolves it against that rig's own clips, and the alias
words `idle` / `walk` / `run` / `left` / `right` work everywhere.

The Cutscene tab writes the equivalent of this (it stores the scene as a one-entry `[[cutscene]]`
list with its own `flag` number written in; the single table below builds the same scene):

```toml
[[npc]]
name = "vivi"
preset = "vivi"
pos = [0, -300]              # where the actor RESTS (and stands on replay visits)
dialogue = "..."

[cutscene]
actors = ["vivi"]            # a cast of ONE: the steps below default to it, no per-step tag needed
once = true                  # play once ever (save-persistent); false = every entry
steps = [
  { teleport = [-2000, -300] },   # snap off-screen so he can walk IN
  { walk = [0, -300] },           # walk to the resting spot
  { face_player = true },
  { animation = "glad" },         # gesture by name
  { say = "...hi.", speaker = "[VIVI]" },
]
```

Without a cast, a scene is pure narration (say, wait and set-flag steps). Either kind may end by
warping: set **Then warp to field** in **Settings**. With a bigger cast (`"player"` is a normal cast
member), each step names its actor in **Who:**, a line given to an actor points its window at them,
and **Runs together with the previous step** runs a walk, route, animation or turn in parallel with
the step before it. Schema: [FORMAT.md §cutscene](../FORMAT.md#cutscene--cutscene-optional).

## 4. Test

Press **Deploy** (**F9**) with the destination you picked on **Play ▸ Build & Deploy** (see
[03 §2](03-original-art-field.md#2-deploy-the-placeholder-first)), then in the game **~** → **Go** →
**Reload field**. The `~` menu comes with the Dream World IX engine bundle.

**What you should see:** on entry Vivi walks in, turns to you, gestures and says his line, then
control returns. Talking to the Merchant opens the menu; picking **Yes.** takes 100 gil and gives a
Potion. The Collector checks the flag only when the field loads: leave and re-enter (or
**~** → **Go** → **Reload field**) and the Collector is there.

A **Play once** cutscene does not replay after its flag is set. To see it again: clear its flag in
**~** → **Flags** (the bit number is the scene's **Once-flag override** in **Settings**, under
**Advanced options** in **Guided** mode), start a fresh New Game, or uncheck **Play once** while you
iterate.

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
plain model). `ff9mapkit deploy <field.toml> --id <id> --apply` is the reversible per-id deploy
the Build tab runs ([C3](c3-deploy-automation.md)); installing a build by hand is
[01 §4-5](01-first-fork.md#4-lint-build-install).
