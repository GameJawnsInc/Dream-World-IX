# 18 — Remix a real field: what a fork keeps, and how to steer it

```toml
[tutorial]
goal = "Fork a story room of the real game and remix it: read it first, pick the mode and the story moment, add to it, edit its own lines, re-route its doors."
requires = ["game", "gui", "assets", "engine-bundle"]

[[tutorial.ui]]
label = "Preview fidelity"
widget = "import_field.preview_btn"

[[tutorial.ui]]
label = "+ explain NPC logic"
widget = "import_field.explain_chk"

[[tutorial.ui]]
label = "Study logic…"
widget = "import_field.study_btn"

[[tutorial.ui]]
label = "Verbatim — the truest fork (recommended)"
widget = "import_field.mode_verbatim"

[[tutorial.ui]]
label = "Re-authorable — editable content; you rebuild the logic (advanced)"
widget = "import_field.mode_authorable"

[[tutorial.ui]]
label = "Close every exit (the player is turned back until you open it)"
widget = "import_field.close_exits"

[[tutorial.ui]]
label = "Import field"
widget = "import_field.import_btn"

[[tutorial.ui]]
label = "Scenario beat"
widget = "form:startup.scenario"

[[tutorial.ui]]
label = "Set story flags"
widget = "form:startup.flags"

[[tutorial.ui]]
label = "Dialogue"
widget = "form:npc.dialogue"

[[tutorial.ui]]
label = "Field BGM song id"
widget = "form:music.song"
```

[S1](s1-fork-and-deploy.md) forks a quiet room and moves on. This tutorial stays with one busy
room, a Lindblum street with townspeople whose lines change as the story moves (field 552), and
works through every decision a remix asks of you:

1. read the room before you fork it;
2. choose how much of the original to keep;
3. choose which moment of the story it plays;
4. add things of your own;
5. change the original's own lines and rewards;
6. send its doors somewhere new;
7. choose where it deploys.

Each step ends with what you should see.

**Starting from:** Dream World IX set up ([Setup](../../../SETUP.md) §2–§3) with the engine
patches installed — a forked room needs them (**Settings** (sliders icon, top right) ▸ **Setup &
health…** ▸ **Install engine patches…**). The S1 → S2 loop (fork, deploy, **~ → Reload field**)
should feel familiar; this page does not repeat it.

> **Play a fork on a spare save.** A forked room runs the original room's script, and that script
> writes story progress into the save you play it on. A Startup beat (step 3) also sets the story
> point every time the room loads. Load a save you don't mind changing.

## 1. Read the room before you fork it

Open **Fields ▸ Import** and type `552` in the field box (or pick it with **Find…**).

Click **Preview fidelity**. Nothing is written yet; the Output console shows the report. The lines
that matter for a remix:

- **Roster** — what stands in the room: here 7 NPCs and 2 props, and the verdict *STORY-EVENT*:
  the cast changes as the story moves on.
- **Interactions** — which of them still respond when you talk to them or push them. *Fully
  interactive* ones work in any fork. *Render-only* ones (6 here) are drawn, but their talk runs
  the room's own shared script, so only a Verbatim fork (step 2) keeps them talking.
- **Dialogue** — how many lines the cast speaks (24 here). Both fork modes carry them, in every
  language the game has.
- **Story gating** — the story beats the room checks: 3115 to 3180, all in Lindblum. A room that
  checks beats shows different people, lines or doors at each one.
- **Home beat** — a suggested starting beat (the earliest one it checks). Step 3 uses it.
- **Story writes** — the story flags the room sets as you play it (12 here). A Verbatim fork runs
  them, which is why the spare-save note above matters.
- **Lost on mint** — anything the engine ties to the room's real id, which a fork at a new id
  loses unless the engine patches stand in for it (step 7).

Tick **+ explain NPC logic** and click **Preview fidelity** again: each NPC's talk is decoded
into what it says, gives and runs. A render-only NPC's entry points into the room's shared logic
(*runs shared field logic*), which is the logic only a Verbatim fork ships.

**Study logic…** opens the room's whole script as a read-only map: every routine, the lines it
shows, the items it gives, the flags it sets and the fields its doors lead to.

**What you should see:** a report that names 7 NPCs, 6 render-only, and five Lindblum beats.

## 2. Choose how much of the original to keep

The **Fork mode** choice decides what you get:

| | **Verbatim — the truest fork (recommended)** | **Re-authorable — editable content; you rebuild the logic (advanced)** |
|---|---|---|
| The room's script | ships whole and runs as the original did | rebuilt from entries you can edit |
| Its NPCs and props | all of them, each talking as in the game | carried as entries you can move and rewrite; the render-only ones lose their talk |
| Its doors | the original doors, each arriving at its own spot | written as editable gateways; per-door arrival spots only where the import can work them out |
| Its cutscenes | play, as in the game | a cutscene that plays on entering the room is dropped (re-author it) |
| Art | the native scene, seamless | you choose: Native, BG-borrow or Editable scene |
| What you change | add on top (step 4) and edit values in place (step 5) | anything, as forms |

Re-authorable also offers **Close every exit (the player is turned back until you open it)**,
which writes each door closed until you point it somewhere. A Verbatim fork's doors stay the
original's; step 6 re-routes them instead.

(*Walk as a different character*, folded below the mode, swaps who you control. It always forks
Verbatim, and on a story room the swapped character's scripted gestures can glitch.)

For this room, keep **Verbatim**. In **Field id:** type `4300`, in **Name (optional):** type
`LBSTREET`, pick an empty folder under **Write to:**, and click **Import field**.

**What you should see:** the Output console reports a VERBATIM fork with 8 exits. The new room's
row in the left-hand tree reads **· verbatim**, and its **NPCs** and **Gateways** lists are empty.
That is by design: the cast and doors live in the original script, which the
**Script (verbatim .eb)** node at the bottom of the room's tree shows.

## 3. Choose which moment of the story it plays

This step is for a fork at **its own id** (4300 here), reached by a warp or by doors of your own.
A fork deployed **in place** of the real room (step 7) needs none of it: players reach it in
ordinary play, and their own story progress decides what the room shows.

A fork at its own id knows nothing of where your save is in the story. It starts as if the game had just begun
(beat 0), so a room that checks beats plays whatever it shows before any of them. For this
street that may be the wrong people, or nobody at all.

Click the room's **Startup beat** node (dim until you set it). In **Scenario beat**, type `3160`
(or use its picker to browse the named beats), and **Ctrl-S**. The room now sets that beat every
time it loads, before the original script decides who appears. It really sets it: the beat is
written into the game's story state, not just shown in this room. That's why it belongs only on a
fork at its own id.

**Set story flags** does the same for individual flags the room checks (the report's *Story
gating* and the explain lines name them); this room doesn't need any.

Deploy at its own id (**Play ▸ Build & Deploy** ▸ **Deploy at its own id**; with a Startup beat set,
the tab no longer picks In-place for you), relaunch the game
once to register 4300, and warp there: **~** ▸ **Warp to field** ▸ `4300`.

**What you should see:** the street as the story has it at that beat, its people talking. Change
**Scenario beat** to `3115`, deploy, and **~ → Reload field**: who stands there and what they say
can differ from beat to beat. Pick the beat whose street you want to remix.

## 4. Add things of your own

New entries you add are placed alongside the original script, so they work together. On a
Verbatim fork you can add:

- **NPCs**, with their own **Dialogue**, as in [S2](s2-add-an-npc.md);
- **Gateways** of your own: a new exit zone, as in [S3](s3-gateways.md);
- **Events** and chests that fire from a zone;
- a **Choice** menu, when it belongs to an NPC you added (set its NPC);
- a cutscene with a cast (the first one only);
- **Music**: **Field BGM song id** replaces the room's own track (the room has to have one);
- props, including readable ones.

Some entries can't be added to a Verbatim fork, because the original script would have to make
room for them. These are markers, ladders, jumps, moving platforms, save points, ATEs, objects
and beds, plus a cutscene with no cast and a **Choice** with no NPC. Random encounters can't be
added either; a Verbatim fork keeps the room's own, and an Encounter entry only sets their battle
music. Arrival spots, facing and the player's model come from the original script too. The
**Problems** console names any of these you add, and the build skips them. For any of them, fork
Re-authorable instead.

Try two: place an NPC near the entrance with a line of your own in **Dialogue**, and on the
**Music** node set **Field BGM song id** to `3` (**Browse…** lists the songs by name).

**What you should see** after a deploy and **~ → Reload field**: your NPC among the original
townspeople, both answering when you talk to them, and the street playing the song you picked.

## 5. Change the original's own lines and rewards

Expand **Script (verbatim .eb)**. It lists the room's script entries; open one and pick a
routine (a talk routine, say). The panel lists everything in that routine you can change, each
with an **Edit…** button:

- a dialogue line;
- an item the routine gives, or an amount of gil;
- the field a warp leads to (*warps to field …*);
- the story flag it reads or sets.

Change a line and **Ctrl-S**. The change is saved as an edit in the room's `.field.toml` and
applied at build time; the forked script itself is never rewritten. Each edit remembers the value
it replaced. If the original ever differs from that, the build stops and says so instead of
patching the wrong spot. A changed line is written for every language the room ships.

What a Verbatim fork can't do is take something out or move it: the original's NPCs stand where
the original script puts them. To rearrange the cast, fork Re-authorable.

**What you should see:** the NPC whose line you changed says your words, in the original window.

## 6. Send its doors somewhere new

The room's 8 original exits still lead into the real game, to real fields, at whatever point the
story is at. They work, which makes them a quick way back into the game, but it may not be what
your remix wants. To send one of them to a field of your own:

- **In the file.** Open `LBSTREET.field.toml` (in the folder you forked into) in a text editor.
  Under `[verbatim_eb]` a comment lists the room's exits, and below it is a commented
  `retarget` line. Remove the `# ` and set the exit's new field id, for example
  `retarget = { 553 = 4200 }` to send the door into field 553 to your S1 room. For more than one
  door, add pairs on the same line, separated by commas. An exit you leave out keeps leading into
  the real game, and the build refuses an exit left at `0`.
- **In the app**, one door at a time: in **Script (verbatim .eb)**, find the routine that shows
  *warps to field 553* and change it with **Edit…**.

Which door is which: **Study logic…** (step 1) names the field each exit leads to.

**What you should see:** after a deploy and a reload, walking out through that door lands you in
your own room instead of the real game.

## 7. Choose where it deploys

**Play ▸ Build & Deploy** offers the same destinations as in [S1](s1-fork-and-deploy.md#3-deploy).
For a remix, two of them matter:

- **In-place on the real field** — your remix replaces the original street in the game. Players
  reach it the normal way, and anything the engine ties to the real id (the report's *Lost on
  mint* line; here an ATE trophy) keeps working. **Remove the Startup beat first** (right-click
  its node ▸ **Remove startup beat**): in place, it would rewrite the story progress of every save that walks
  onto the street. The tab's destination line, the deploy and lint all warn about it.
- **Deploy at its own id** — the remix sits beside the original at 4300, reached by a warp or by
  your own doors. The engine patches stand in for most of what *Lost on mint* lists.

The room keeps the original's text block (`text_block` in its `.field.toml`: 276, Lindblum's).
That keeps its voice acting and every language working, and your added lines go after the
original ones. Leave it as the import wrote it.

## Command line

The same remix from a terminal ([C1](c1-cli-fork-edit-deploy.md) covers the loop):

```powershell
ff9mapkit fork-report 552 --explain
ff9mapkit import 552 --verbatim --id 4300 --name LBSTREET --out lbstreet
```

Then edit `lbstreet\LBSTREET.field.toml`. Uncomment `[startup]` and set `scenario = 3160`; add
`[[npc]]` and `[music]` blocks ([FORMAT.md](../FORMAT.md)); set `retarget` under `[verbatim_eb]`.
Check it, then deploy it (without `--apply`, `deploy` only prints what it would do):

```powershell
ff9mapkit lint lbstreet\LBSTREET.field.toml
ff9mapkit deploy lbstreet\LBSTREET.field.toml --id 4300 --apply
```

## Next

- What every fork carries and drops, field by field: [Fork fidelity](../FORK_FIDELITY.md).
- Every line of the report: [`fork-report`](../FORK_REPORT.md).
- A whole connected stretch of the game, doors wired between the forks:
  [07 — Fork FF9 in the Workspace](07-gui-journey.md).
