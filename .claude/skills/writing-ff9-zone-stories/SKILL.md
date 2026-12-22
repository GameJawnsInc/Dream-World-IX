---
name: writing-ff9-zone-stories
description: Write, review and stage the story of an original FF9 zone, from its premise to scenes that play in its rooms. Use when drafting or editing `story.toml`, `story.review.toml` or a zone's SCRIPT.md, when the user asks for story beats, a plot hole or a timeline check, dialogue in their style, how a stock character (Freya, Steiner, Vivi, Quina) would speak, examine text, or whether a scene makes sense; when a scene is cut or brought back; and when wiring a written scene into a room as a `[[cutscene]]` or proving it with a replay. Covers the questions a premise must answer, looking facts up in the original game's text, the scene list a room plan needs, the owner's dialogue style by measurement, whose lines are whose, what `story lint` does not see, and staging (marks, triggers, one flag a scene, walks, poses, camera, boss scenes). Rooms and beats as data are `planning-ff9-zones`; `.eb` logic and cutscene bytecode are `authoring-ff9-field-scripts`; file formats are STORY_FILES.md and FORMAT.md.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Writing a zone's story

The owner writes the final lines. Your work is everything that makes those lines easy to write and safe to build: a premise with
no hole in it, a list of scenes the rooms can hold, a draft close to their style, checks, and the wiring.

## First, whose words are on the page

1. In the main checkout, `git -C C:/gd/Dream-World-IX diff -- studies/<zone>/story.toml`: the owner edits that file by hand and may
   not have committed. Carry their edits over word for word, commit them as theirs, and say when to reload the Screenplay tab.
2. **Never re-polish a line the owner wrote.** Put a remark beside it, in `story.review.toml`, under the scene's id. The script
   never reads that file.
3. Read what they have already answered. A remark on S12 that they had turned down was offered again nine days later, because
   their answer was not written down. Record question, answer and what was refused.

## The premise

Answer these before any scene is written; the README's tables hold the answers.

- **When is it?** Pick the event everybody counts time from, and the most time that can have passed. For everything the setting leans
  on (Mist, airships, a ruler, a war) and every borrowed character: what does the game say of it at that date, and in which field?
- **Who wants what, fears what, and does not know what?** For each secret: who holds it, how it is kept, the object in a room that
  hints at it, the scene that tells it.
- **At every turning point, what is the simplest thing these people could do instead?** List every way across the map at that moment
  and who can use it. Write the line on screen that rules the simple thing out. Highgale sent a signal that nobody could read over a
  path that had just been opened, and half its script was written twice.
- **What hour is each beat?** One picture has one hour.
- **What is different at the end**, and in which pictures? Each is another room to build.

Keep one list of names, counts, dates and colors that dialogue, examine text and pictures all follow. After any change to a fact,
search for every other place that states it, in the script and in the rooms.

### Looking a thing up

From `ff9mapkit/`: `py -m ff9mapkit dialogue-import <field id> --lang us --all --out <scratch file>` writes one field's lines; the
voice study in `studies/aerie-campaign/research/freya-steiner.md` says how all of them were read. Keep the output out of the
repository: it is the game's text (`ff9mapkit/docs/PROVENANCE.md`). Say with every answer what was not searched: battle text and
films are elsewhere. Before you report that the game never does something, show that the same search finds a case you know exists. An
answer from memory is not a lookup.

## The scene list, before the rooms are blocked out

One paragraph a scene in `story.toml`, with no lines: room; what starts it; its one flag; who leads; **everybody on stage,
unnamed knights and soldiers too**; where each starts, stops and leaves; what must be on screen at the first line; the state of any
machine; the state of the room; the hour; what the player knows afterwards. Then:

- Mark the scenes that carry a fact the plot needs. They play by themselves, in a zone across the whole way.
- Walk the list on the door graph in the order of play. Is the player in that room while the scene's flag is open? Does it close?
- Check each gesture against the stand-in model's own clips, and that people who meet do not share one model.
- List what the kit cannot do yet, by how many scenes wait on it, with a fallback each, and let the owner choose what is built.
- A scene between the last save and a boss is seen again after every loss: keep it short.

Seven of Highgale's scenes name knights, hunters or soldiers in their staging and not in `cast`, so nothing counted the crowd.

## The lines

Draft one scene, let the owner change it, and learn from what they changed before drafting twenty. The measured style, pairs of
draft and rewrite, punctuation, and stock characters: [references/how-people-talk.md](references/how-people-talk.md). In short:
people say what they mean in one or two whole sentences; nobody has a comeback ready; nobody states the moral; nothing is narrated
during a scene.

Give the owner one page to read it on: `py -m ff9mapkit story review ../studies/<zone>` (run from `ff9mapkit/`), or the
Workspace's Screenplay tab. Reading it
in one piece is how both premise errors of Highgale were found, within the hour.

**Cutting.** Name what the scene sets, what it teaches, and which later lines lean on it. Give those to something else first. Keep
the cut scene recoverable: one was deleted, wanted back, and written again within a day.

## What `story lint` does not see

`py -m ff9mapkit story lint ../studies/<zone>`, from `ff9mapkit/`, checks speakers, casts, rooms, flags nobody sets and lines too wide for the window.
`py tools/zone.py check studies/<zone>` adds the scene's player against the room's leader, the rooms and later states the plan has,
and changed lines for people a room does not hold. Neither sees whether the player can reach a scene in time, facts that contradict
each other, day and night, or a hole in the plot. Every late hole in Highgale passed lint without a warning.

## Into the rooms

One scene, one commit, one played check, in the order of play. From then on the room's `field.toml` holds a copy of the words: change
a line in both. How to choose a trigger, place marks, walk people about, hold a pose, move the camera, stage a boss and prove it:
[references/scenes-in-rooms.md](references/scenes-in-rooms.md). A replay that passes does not mean the movement looks right: the
owner found every jam, block and jolt by watching.

## Boundary

Owns: premise, scene list, lines, examine text, the owner's script files, staging. Not: the table of rooms and beats
(`planning-ff9-zones`), the script file's keys (`ff9mapkit/docs/STORY_FILES.md`), cutscene keys (`ff9mapkit/docs/FORMAT.md`,
*[cutscene]*), raw script logic
(`authoring-ff9-field-scripts`), item and key-item text (`editing-ff9-items-and-saves`), spacing (`laying-out-ff9-fields`).

## Additional resources

- [references/how-people-talk.md](references/how-people-talk.md), [references/scenes-in-rooms.md](references/scenes-in-rooms.md)
- `studies/aerie-campaign/SCRIPT.md`, *Whose lines are whose*; `studies/story-editor/PLAN.md`: the Screenplay tab
- Memory: [[project-ff9-highgale-heights-campaign]], [[feedback-trust-user-game-knowledge]], [[project-ff9-cutscene-multiactor]]
