# The Screenplay tab: a campaign's script, in one file and one tab

**Status: agreed (2026-12-10). Rungs 1-6 BUILT; rungs 4-6 (the Screenplay tab) wait on the owner running the app.**

The owner wants a better script editor than the Highgale review page, reusable for future campaigns, as part of
the kit. The agreed shape:
- **Where:** a user-facing Workspace tab.
- **What it edits:** a structured story file that is the script's source of truth.
- **First version:** read, edit and review. Wiring into rooms comes in a later rung.

## Why a story file, not SCRIPT.md

SCRIPT.md is prose: good to read, impossible to check or build from. A story file in TOML holds the same things as
data: who says what, in which room, started by what, setting which flag. That buys:
- **Lint:**
  - a speaker who isn't in the scene's cast;
  - a flag a scene requires that nothing sets;
  - a room name that isn't a campaign member;
  - a line too long for its window (the Cutscene tab's own wrap check).
- **One source for every view:** the review page, a printable script, and later each room's `[[cutscene]]` blocks.
- **A format other campaigns can use.** Black Lantern Village's one scene and Highgale's 28 are the two test cases.

## The file: `story.toml` beside `campaign.toml`

Found by its place, beside `campaign.toml` (no manifest key: the kit's campaign writers rewrite that file). The
format as built is `ff9mapkit/docs/STORY_FILES.md`; this was the first sketch, and differs from it (characters,
scene parts, `starts`, the line kinds):

```toml
[story]
title = "Highgale Heights"
when  = "After the war. About a year since Burmecia fell."          # free text, shown at the top

[[side]]                                  # colours a speaker's name; a campaign defines its own
name = "Burmecian"
color = "#2f5f8f"
members = ["Freya", "Ondine", "Corvin", "Pell", "Elder", "Trainee", "Mother", "Child"]

[[act]]
id = "I"
title = "The Bells"

[[scene]]
id     = "S01"
act    = "I"
title  = "Up out of the Mist"
room   = "HG_LIFT"                        # a [[field]] name from campaign.toml
starts = { on = "entry", requires_flag_clear = "arrived" }   # entry | talk | zone | ate | after
sets   = ["arrived"]
cast   = ["Pell", "Sentry", "Steiner", "player"]
staging = """The party arrives on the lift platform. ..."""   # prose, kept
lines = [
  { who = "Pell", say = "Last turn... and... there. Up you come.", act = "cranks, then stops" },
  { who = "Sentry", do = "walks to Steiner, stops short" },          # an action with no line
  { who = "Sentry", say = "Halt! That armour. That's Alexandrian plate." },
  { narration = "The basket swings and settles." },
]
ending = "Steiner walks to Freya's side and hides."

[[ate]]          # optional ATEs: id, title, rooms, gate, lines (the same line shapes)
[[talk]]         # conversations along the path: id, room, where, gate, lines
[[line_change]]  # an NPC's line in a later story state: room, npc, after (flag), say
[[examine_change]]  # an examine text that changes: room, event, after, text
```

**Kept apart from the rooms on purpose:** room NPC lines and examine text stay in each room's `field.toml`. The tab
**reads** them for review, and editing them in place is a later rung. `[[line_change]]` and `[[examine_change]]` are
the script's *plans* for them until wiring turns them into gated rows.

**Review state** (keep / rework / cut, and notes) lives in `story.review.toml` beside it, so the script file stays
clean and a review can be thrown away. Notes travel with the campaign, unlike the artifact's browser-only notes.

## Who owns what: the Screenplay tab beside the Editor and Cutscene tabs

The Editor tab edits one room's `field.toml` by section (NPCs and their lines, events and their examine text,
choices, flags). The Cutscene tab edits one room's `[[cutscene]]` blocks (scenes, steps, staging chart,
storyboard). Both write the room's file, which is what the build reads. The Screenplay tab is campaign-wide and
planning-first. The rule that keeps them from fighting: **every piece of text has exactly one owner at a time.**

- **A scene not yet wired** lives only in `story.toml`; the Screenplay tab owns it. No room has it.
- **Wiring a scene** (a later rung) writes its `[[cutscene]]` into the room and leaves in `story.toml` only a
  reference to that block (plus act, order and review). From then on **the room owns the scene**: the Cutscene tab
  edits it, and the Screenplay tab reads its lines from the room and writes any line edit straight back into the
  room's file, never into a copy. "Open in the Cutscene tab" is one click for staging work.
- **Room NPC lines and examine text** stay the Editor tab's. The Screenplay tab shows them read-only.
  `[[line_change]]` / `[[examine_change]]` are plans until wiring turns them into gated rows in the room, which
  the Editor tab then owns.
- **Shared vocabulary, not copies:**
  - triggers use the Cutscene tab's words (`entry` / `talk` / `zone`);
  - flags resolve through the campaign's own `[[flag]]` names;
  - line wrapping and window checks reuse `cutscenescan`, so a line reads the same in both tabs.

So in rungs 1-6 nothing overlaps on disk: the Screenplay tab writes only `story.toml` and `story.review.toml`.
The overlap starts with wiring, and the rule above is designed for that point.

### Passing between them

| Moment | Screenplay tab | Cutscene / Editor tab | Direction |
|---|---|---|---|
| A scene is planned | full edit (`story.toml`) | does not see it | none |
| **Wire** (one action, per scene) | writes the room's `[[cutscene]]`; keeps a reference | the scene appears in its list | Screenplay → room, once |
| A wired scene, its **line text** | edit, written straight into the room's block | full edit | both ways, ONE copy |
| A wired scene, its **staging** (walks, turns, `with_prev`, markers, triggers) | read-only rows + "Open in the Cutscene tab" | full edit | room → Screenplay (display) |
| **Adopt** a scene first made in a room | adds a reference; copies nothing | unchanged | room → Screenplay, once |
| Room NPC lines and examine text | read-only (later: text write-through, as for lines) | full edit (Editor tab) | room → Screenplay (display) |
| A planned NPC / examine change | full edit until wired | gets a gated row at wiring | Screenplay → room, once |

- "Both ways, one copy" means the Screenplay tab never holds the text of a wired line. It reads it from the room, and
  an edit changes the room's block itself. So whichever tab you edit in, the other shows the change, and nothing
  syncs or merges.
- Writes go through the Workspace's open document for that room (the same one the Editor and Cutscene tabs edit),
  not to the file behind their back, so undo, unsaved changes and the Problems list stay consistent.
- **Kit support it needs:** a reference must survive reordering, so a `[[cutscene]]` gains an optional stable
  `id` key; the Screenplay tab refers to `HG_LIFT/S01`, not "block 0". A broken reference (the block was deleted or
  renamed) shows in Problems with "re-link" and "plan it again".
- There is no un-wire that copies the scene back into `story.toml`. To rework a wired scene from scratch, delete
  it in the room and plan it again: two copies is exactly what the rule forbids.

## The tab

One doc tab, **Screenplay** (not "Story": the Workspace already has a Story State tab, for a save's flags; not
"Script": the Cutscene tab already shows "Script (verbatim .eb)"), opened from a campaign (like the campaign's other views), in the Behavior / Cutscene idiom:
- **The route** (top band): acts as coloured segments, scenes as stations, each showing room and trigger, and a
  mark for its review verdict. The review page's strip, as a painted widget that takes the CALIBRE scale.
- **The outline** (left rail): acts, then scenes, ATEs, path talks and changing lines, filterable by text, speaker,
  room and verdict.
- **The scene editor** (centre): the scene's header fields (room from the campaign's members, trigger, flags,
  cast) and its lines as a list: speaker picker, line text, action. Lines wrap with the game's own window wrap
  (`cutscenescan`'s preview). Add, remove, reorder, undo through the shell's checkpoint like every doc.
- **The review strip** (bottom of the editor): keep / rework / cut and the note, saved to `story.review.toml`.
- **The room panel** (inspector): the scene's room's current NPC lines and examine text, read-only for now.
- **Problems** (the instruments column): the lint above, live.

Commands:
- **Export the review page:** the current artifact, generated from `story.toml` instead of parsing Markdown.
- **Export as script:** a readable Markdown script.
- **Open the room:** jumps to the scene's room in the Fields tab.

## Rungs

1. **The format and its lint** (`ff9mapkit/storyfile.py`, no GUI). **BUILT.**
   - parse, validate and write back in one canonical layout. Comments follow the kit's writers: not kept, the
     commented original kept as `.bak` (prose has `note` / `staging` / `ending`);
   - `ff9mapkit story lint <campaign>`;
   - `docs/STORY_FILES.md` (its own page: FORMAT.md is the field.toml reference).
   - Tests: `tests/test_storyfile.py`, parse, round-trip, every lint rule broken once.
   - Not checked yet, left to wiring: a cast member's `[[npc]]` row in the room, a flag's index in the campaign.
2. **Highgale's script into it.** **BUILT** (2026-12-10): `studies/aerie-campaign/story.toml`, made by
   `review/script_to_story.py` (kept as the record; it refuses to overwrite story.toml). 28 scenes, 3 ATEs, 9 talks,
   300 lines (297 table rows checked word for word, counted per scene against the Markdown; S26's three directions
   come from its "What happens" bullet), 26 line changes, 7 examine changes. `story lint`: clean, 0 warnings.
   SCRIPT.md now says story.toml is the source and its tables are frozen until rung 3 removes them.
   - Found by the lint: S20's cast bullet leaves out Lotte, who has a line ("The hunters! On the Walk!"); she is in
     S20's and S21's cast in the story file.
   - The format gained one rule: a part with no `cast` is a narration scene (S06), whose speakers are not checked
     against a cast.
   - Judgment calls, each the owner's to change: the two Alexandrian sentries are "Gate Sentry" (G1, HG_GATE_E) and
     "Watch Sentry" (P6), M1's stays "Sentry"; B2's "after B1" became B1 `sets = ["b1_heard"]` and B2 requires it;
     B4's "lever pulled" is the flag `lever_pulled` (a `[[flag]]` row: the P4 lever is not built); S22 requires
     `eisenhild_down` set by the battle (its bullet says so; the glance table said S22 sets it); the G2 epilogue
     column is HG_YARD_E from `bridge_rebuilt`; Corvin's and the Shopkeeper's epilogue cells (notes, not lines) are
     notes on their previous change; the two courtyard deserters are new rows Deserter_A / Deserter_B. Three said
     lines keep SCRIPT.md's emphasis asterisks (*lean*, *for*, *Thistle*), which the game would print.
3. **The review page from the story file.** **BUILT** (2026-12-10): `ff9mapkit/storyreview.py` +
   `data/story_review.html` (package data; fetches nothing), `ff9mapkit story review <campaign> [--out] [--preface]`,
   `tests/test_storyreview.py`. Any campaign gets the page; Highgale's `review/build_review.py` is now a thin call
   that adds the README's story and keeps the first page's browser key, so notes left in it still show. Looked at
   in a browser, light, dark and phone width, and its verdicts, notes, search and speaker filter driven there.
   SCRIPT.md's scene tables are gone (in git history; `script_to_story.py --from` the old text still reproduces
   story.toml exactly). The "Who leads where" and owner-decision panels of the first page stay in SCRIPT.md: they
   are Highgale's, not the story file's.
4. **The Screenplay tab, read-only.** **BUILT** (2026-12-10): `workspace/screenplayscan.py` (Qt-free: the read,
   the outline, the route, the filter, the pages' HTML) and `workspace/screenplaydoc.py` (the tab: a painted route
   strip, the outline with a find box and a speaker filter, the beat page, "In these rooms today", Problems).
   - The read runs on a worker thread when a campaign opens; building the tab and showing it read nothing. A
     problem jumps to its beat and marks its line. Reload, Open story.toml, Review page (writes and opens it).
   - Its own top-level tab, in the Maps group after the Map; both shell side panes shut (`panes.TAB_SPECS`).
   - `gui_snap` surfaces `screenplay:guide|nostory|scene|multi|problems|changes|narrow`, read at 100/110/125/150
     in light, dark and Mist. Found by looking: the default split is in text units held under a share of the
     width (at 150% the text-unit widths alone took 740 of 1280 px), and it is sized after the first layout
     (before it, a placeholder width made the outline 153 px); a dragged split stands; an empty problems list is
     hidden; route and outline tooltips carry the whole title; the picked station scrolls into view.
   - Tests: `tests/test_workspace_screenplay.py`: the scan headless, the doc driven inline, the worker read and a
     stale read dropped, the shell's wiring (tab, panes, rail group, open and close a project), the theme and
     text-size call sites, and speaker and act colours fenced on every palette (4.5 text, 3.0 marks).
5. **Editing.** **BUILT** (2026-12-10): `ff9mapkit/storyedit.py` (Qt-free: a line's fields and kind, add / remove /
   move a line, a beat's, a part's and an act's keys, a scene's place in its act and an act's place) and
   `workspace/screenplayeditor.py` (the tab's **Lines** and **Details** views beside **Read**; Move up / Move down
   under the outline).
   - An edit refuses only what could not be written or is not there (an unknown key, an empty title, a missing
     line). A speaker outside the cast, an empty line, an act nobody declared: the lint says them, live, so an edit
     never blocks the author half-way through a change.
   - The doc keeps its own undo: the shell's Undo / Redo land on it while the tab is current, as on Trace and
     Floorplan, and the toolbar names the step. A run of typing in one field is one step.
   - Save (the tab's button, Ctrl+S, the shell's Save All) writes through `storyfile.save`. A story.toml changed
     outside the tab since it was read is not written over without asking (write over it / read it again /
     cancel). The shell asks Save / Discard / Cancel before a project switch or a close, as it does for the Battle
     tab's battle.toml. The review page waits for a save (it is written from the file).
   - Not in this rung: adding or removing a scene, a part or an act; renaming an id (it is the scene's name in
     every file that points at it); editing the lines that change with a flag (they show read-only).
   - Found by looking: in one column the picked line's editor squeezed the list to two rows and the wrap preview's
     note painted over its box at the Workspace's 1280 x 620; the list and the editor now share a splitter, the
     editor scrolling in its half. Closing the snapped window with edits waited on the Save / Discard / Cancel the
     harness could not answer: `gui_snap` now discards. Found by the tests: moving a scene past a neighbour that
     was not next to it in the file swapped them and carried the neighbour across the scenes between; a move now
     puts the scene beside its neighbour and leaves the rest where they were.
   - Tests: `tests/test_storyedit.py` (every edit round-tripped through the file, Highgale's own too) and
     `tests/test_workspace_screenplay.py` (the editor driven through its widgets; save, the outside-edit guard,
     reload; the shell's Undo, Ctrl+S, Save All and switch prompt). `gui_snap`
     `screenplay:lines|lines-narration|details|details-multi|act|edited`.
6. **Review in the tab.** **BUILT** (2026-12-10): `ff9mapkit/storyverdicts.py` (Qt-free: the review file, the
   review page's notes text both ways, a merge) and a review strip under the tab's centre.
   - Keep / Rework / Cut (press again to clear) and a note on the picked scene, ATE or path talk, saved to
     `story.review.toml` beside `story.toml` as they are made: a verdict at once, a note when the typing pauses, and
     before anything would drop it (a reload, a project switch, Copy notes). The review is not the story's edit: it
     has no undo step and never makes the story "unsaved".
   - The file names each entry by the review page's own key (a beat's id; the page's "Room HG_LIFT" and "Lines that
     change" too), so the page starts from the file (`storyreview.write` puts it in the page's data; the browser stores
     only what is marked in it, which then wins, so the file's later changes still show on every entry the browser
     never touched; checked in a browser) and the tab keeps what the page marks on rooms though it does not mark them.
   - Copy notes writes the page's own text (`<title> script review notes`, then `- S13: rework -- the note`); Paste
     notes reads that text back, so notes left in a browser come into the file. Where the tab already holds a
     different verdict or note it keeps its own and says which.
   - The outline shows each verdict in its row (`S13  rework · The north gate`) and filters by verdict, the counts
     in the filter (`Rework (2)`, `Not marked yet (36)`). An entry the review file gets wrong is said in Problems and
     mended by the next save, which keeps the file as it was in a `.bak`.
   - **Two writers, one file** (2026-12-22). Sessions leave remarks in `story.review.toml` while the tab is open, and
     each click wrote the tab's old copy over them. Every save now reads the file again and joins the two sides'
     changes (`storyverdicts.update` / `merge3`), shows what came from the file and names the scenes. A scene both
     changed keeps the tab's verdict and both notes, joined by lines. A file that cannot be read is never written over
     (`save` itself refuses); its marks wait in the tab, through a Reload too, and leaving without them is asked about.
     Traps it closed on the way: the note field did not follow the review while it had the cursor, so the next key would
     have saved the text without the joined remark; a mark made while a re-read ran was dropped when the read landed; a
     second `[[verdict]]` on a scene hid the first. Not done: the tab still does not notice a remark before its next save.
   - Found by looking: a second outline column for the verdict squeezed every title to a few letters and split the
     selection in two; the verdict now sits between the id and the title, so a row cut short for width loses the
     end of its title, never its verdict.
   - Tests: `tests/test_storyverdicts.py`, `tests/test_workspace_screenplay.py` (the strip driven through its
     buttons, the note's save points, the filter and its counts, copy and paste, a broken file, the page's data; the
     file written by somebody else at every point). `gui_snap screenplay:review|review-outside|review-broken`.
7. **Later, not in this plan:**
   - wiring: generate each room's `[[cutscene]]` and gated NPC rows from scenes whose lines use kit step words;
   - editing room text in place;
   - a new-campaign template with an empty `story.toml`.

Each rung ends committed and merged with its tests. Rungs 4-6 end with the owner running the app.

## Open points for the owner

- **Line shapes:** settled by the script itself: `say` / `do` / `narration` / `blackout` / `caption` /
  `direction` / `wait` (Highgale has eight speakerless directions, five waits and one ATE caption).
- **Where the Screenplay tab opens:** rung 4 made it its own top-level tab in the Maps group, beside the Map.
  The alternative is from the campaign tree (like Build). The owner's call after running it.
