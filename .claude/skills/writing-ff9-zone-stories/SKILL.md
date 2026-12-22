---
name: writing-ff9-zone-stories
description: Write, review and stage the story of an original FF9 zone, from its premise to scenes that play in its rooms. Use when drafting or editing `story.toml`, `story.review.toml` or a zone's SCRIPT.md, when the user asks about a scene, a plot hole or a timeline, dialogue in their style, how a stock character (Freya, Steiner, Vivi, Quina) would speak, examine text, or whether a scene makes sense; when a scene is cut or brought back; when wiring a written scene into a room as a `[[cutscene]]` or proving it with a replay. Covers the questions a premise must answer, looking facts up in the original game's text, the scene list a room plan needs, the owner's dialogue style by measurement, whose lines are whose, what `story lint` does not see, and staging (marks, triggers, one flag a scene, walks, poses, camera, boss scenes). The premise, beats and rooms of a zone not planned yet are `planning-ff9-zones`; `.eb` logic and cutscene bytecode are `authoring-ff9-field-scripts`; file formats are STORY_FILES.md and FORMAT.md.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Writing a zone's story

The owner writes the final lines. Your work is everything that makes those lines easy to write and safe to build: a
premise with no hole in it, a list of scenes the rooms can hold, a draft close to their style, checks, and the wiring.

## First, whose words are on the page

1. The owner edits `story.toml` by hand in the main checkout and marks scenes in `story.review.toml` there; neither may be
   committed. `git -C C:/gd/Dream-World-IX diff HEAD -- studies/<zone>/story.toml studies/<zone>/story.review.toml` shows
   it (paths from the repo root). Carry their edits over word for word, in a commit of their own.
2. **Before the merge, look again**: git refuses it while that copy has edits, and `git checkout -- story.toml`, the
   obvious way out, deletes whatever they have typed since. Compare the copy with your commit of their edits, save it to
   the main repository's `backups/`, and only then restore it and merge. Then ask them to reload the Screenplay tab: it
   still holds the script as it was, and saving an edit there would make them choose between that edit and your merge.
3. **Never re-polish a line the owner wrote.** Put a remark beside it, in `story.review.toml`, under the scene's id. The
   script never reads that file. You may write there while the Screenplay tab is open: it takes your remarks in at its next
   save and joins them to the owner's note line by line, so give each remark a line of its own.
4. Read what they have already answered. A remark on S12 that they had turned down was offered again nine days later.
   Record question, answer and what was refused: about a line, beside the remark in `story.review.toml`; about the plan,
   in the README's table of decisions (Highgale's: SCRIPT.md, *Owner decisions*, and `.claude/rules/highgale-heights.md`).

## The premise

The plan has answered three questions: when it is, what the simplest way out would be at every turn, and the hour of each
beat (planning-ff9-zones, references/the-plan.md, sections 3 and 4). Test its answers again on the scenes as you write
them, and add these:

- **Who wants what, fears what, and does not know what?** For each secret: who holds it, how it is kept, the object in a
  room that hints at it, the scene that tells it.
- **Which line on screen rules the simple way out?** An answer in the README is no answer for the player. List every way
  across the map at that moment and who can use it. Highgale sent a signal that nobody could read over a path that had
  just been opened, and five scenes had to be written again, with a new character to carry them.
- **What is different at the end**, and in which pictures? Each is another room to build.

Keep one list of names, counts, dates and colors that dialogue, examine text and pictures all follow. After any change to
a fact, search for every other place that states it, in the script and in the rooms.

### Looking a thing up

From `ff9mapkit/`: `py -m ff9mapkit dialogue-import <field id> --lang us --all --out <scratch file>` writes one field's
lines; the voice study in `studies/aerie-campaign/research/freya-steiner.md` says how all of them were read. Keep the
output out of the repository: it is the game's text (`ff9mapkit/docs/PROVENANCE.md`). Say with every answer what was not
searched: battle text and films are elsewhere. Before you report that the game never does something, show that the same
search finds a case you know exists. An answer from memory is not a lookup.

## The scene list, before the rooms are blocked out

One paragraph a scene in `story.toml`, with no lines: room; what starts it; its one flag; who leads; **everybody on stage,
unnamed knights and soldiers too**; where each starts, stops and leaves; what must be on screen at the first line; the
state of any machine; the state of the room; the hour; what the player knows afterwards. Then:

- Mark the scenes that carry a fact the plot needs. They play by themselves, in a zone across the whole way.
- Walk the list on the door graph in the order of play. Is the player in that room while the scene's flag is open? Does it
  close?
- Check each gesture against the stand-in model's own clips, and that people who meet do not share one model.
- List what the kit cannot do yet, by how many scenes wait on it, with a fallback each, and ask the owner which comes
  first.
- What stands between the last save and a boss is seen again after every loss. The game saves by itself whenever the party
  enters a room, so end the scene before the boss's with a reload of the room, and only the boss's own words are repeated.
- Give every extra a `[[character]]` row ("Knight 1") and a place in `cast`, or lint refuses the scene; then count them
  against the room's open floor yourself, for no check does. Seven of Highgale's scenes left theirs out.
- Hour, marks, the first view and a machine's state go into `staging` as prose: a key that the file does not know is an
  error, and a comment is dropped at the next save from the tab.

## The lines

Draft one scene, let the owner change it, and learn from what they changed before drafting twenty. The measured style,
pairs of draft and rewrite, punctuation, and stock characters:
[references/how-people-talk.md](references/how-people-talk.md). In short: people say what they mean in one or two whole
sentences; nobody has a comeback ready; nobody states the moral; nothing is narrated during a scene.

Give the owner one page to read it on: `py -m ff9mapkit story review ../studies/<zone>` (run from `ff9mapkit/`), or the
Workspace's Screenplay tab. Reading it in one piece found two of Highgale's premise errors within the hour. It did not
find the third, the signal: that took eleven more days, until the owner edited the scene. Ask the turning-point question
yourself as well.

**What a change leaves behind.** For each flag that alters the place, list every look-at, standing line and picture the
player can still reach afterwards, and read each as if the change had happened. Two readers of Highgale's plan found what
nobody had: after the bells are untied the Bell Loft's picture still shows their blue cloth, and the look-ats in three
rooms say they are tied; after Hilde has burned her orders, the box on her desk still holds them.

**Cutting.** Name what the scene sets, what it teaches, and which later lines lean on it. Give those to something else
first. Keep the cut scene recoverable: one was deleted, wanted back, and written again within a day.

## What `story lint` does not see

`py -m ff9mapkit story lint ../studies/<zone>`, from `ff9mapkit/`, checks speakers, casts, rooms, flags nobody sets, and a
single word too wide to wrap. It never says that a window is too long: count the words
([references/how-people-talk.md](references/how-people-talk.md)). `py tools/zone.py check studies/<zone>`, from the repo
root, adds the scene's player against the room's leader, the rooms and later states the plan has, changed lines for people
a room does not hold, and, for a scene with a `[[beat]]` row that says its `light`, the hour of the room. (On Highgale no
error is the bar; its warnings are known.) Neither sees whether the player can reach a scene in time, facts that
contradict each other, or a hole in the plot. Lint saw none of Highgale's late holes. Its one warning in those days, that
S07 had no lines yet, was read as expected, and the emptied scene was one of the holes.

## Into the rooms

One scene, one commit, one played check, in the order of play. From then on the words are in three places: the script, the
room's `field.toml`, and the few words of each line that the scene's `checks/play_sNN.py` waits for. Change them in one
commit; on Highgale also run `py studies/aerie-campaign/review/build_review.py`, which rebuilds the review page kept
there. How to choose a trigger, place marks, walk people about, hold a pose, move the camera, stage a boss and prove it:
[references/scenes-in-rooms.md](references/scenes-in-rooms.md). A replay that passes does not mean the movement looks
right: the owner found every jam, block and jolt by watching.

## Boundary

Owns: scene list, lines, examine text, the owner's script files, staging, and testing the premise of a story that exists.
Not: the premise, beats and rooms of a zone that has no plan yet (`planning-ff9-zones`), the script file's keys
(`ff9mapkit/docs/STORY_FILES.md`), cutscene keys (`ff9mapkit/docs/FORMAT.md`, *[cutscene]*), raw script logic
(`authoring-ff9-field-scripts`), item and key-item text (`editing-ff9-items-and-saves`), spacing
(`laying-out-ff9-fields`).

## Additional resources

- [references/how-people-talk.md](references/how-people-talk.md),
  [references/scenes-in-rooms.md](references/scenes-in-rooms.md)
- `studies/aerie-campaign/SCRIPT.md`, *Whose lines are whose*; `studies/story-editor/PLAN.md`: the Screenplay tab (its
  rule that a wired scene leaves only a reference in the script is not built: both copies exist)
- Memory: [[project-ff9-highgale-heights-campaign]], [[feedback-trust-user-game-knowledge]],
  [[project-ff9-cutscene-multiactor]]
