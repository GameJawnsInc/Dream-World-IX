# Running the work on a zone

Open this when a plan is about to become rooms, or when you pick up a zone somebody else began: what order to work in, how
rooms are given to agents, what to ask the owner and when to stop. How one room is made is the skill
`building-ff9-zone-rooms`.

Contents: 1. The order. 2. Giving rooms to agents. 3. Asking the owner. 4. Branches, the shared machine, long jobs.
5. Picking up a zone half-way. 6. When to stop. 7. When a decision changes. 8. Done.

## 1. The order

| Step | What it leaves | Before going on |
|---|---|---|
| 1. The plan | `README.md`, `zone.toml` | `zone.py check` has no errors; the owner has agreed the story, the rooms and who leads |
| 2. Scratch rooms | an answer for everything no painted room has used: a new camera at every corner of its floor, the party, each mechanic a room is drawn round | each worked, or the plan has changed. Highgale's took an hour and gave two cameras and four build rules |
| 3. The scene list | one paragraph a scene in `story.toml`, no lines: everybody on stage counted, marks, the first view, hour, trigger, flag | the kit features it lacks are listed, by how many scenes wait on each, and started |
| 4. Blockout | every room built and walked, `zone.py rooms` first. A later state is a copy of its base room with its own id and people | no check warns without a written reason; rooms that see each other were made one after the other |
| 5. The owner plays it | the blockout with its scenes wired in draft lines and stand-in fights, from New Game to the end | their notes are done. This is the cheapest look at scale, gaps, pace and behavior there is |
| 6. Style guide and briefs | `brief/STYLE.md`, built on the laws, sun, wind and sizes the plan has fixed; `brief/<key>.md` | every ranked item is a `[[show]]` row that passes |
| 7. Two pilot rooms | two finished rooms, one a side, with different cameras, and the shared kit | the owner has walked both, with people standing at their doors; what the look at them found is mended in the kit |
| 8. The other rooms | one art pass each, later states in the same sitting. The first is a room of the ground between the two sides: it builds what the path's rooms share | texts read again against the pictures |
| 9. One review of all rooms side by side | a list of faults by kind. The sheet: `artpass/people.py --room all`, then `blockout/hm.py sheet` writes `out/sheet_rooms.png` | each kind mended once, at its source |
| 10. Final lines, staging, balance | put into the scenes and fights that stand since step 5, one scene a commit | each played in the game |

**For step 2, copy from `studies/aerie-campaign/checks/`**: for a camera `low_room.field.toml`, its numbered picture
(`make_tall_art.py --art art_low`) and `check_angles.py`; for the party and who leads `freya_room.field.toml`,
`steiner_room.field.toml` and `check_rooms.py`. What each proved: Highgale's README, *Checks before the blockout*.

Both zones went from a plan to a blockout to art. **The rest of the order is a recommendation**, from what the records say
would have saved the most: the scene list before the blockout (Highgale's came nine hours after it), the owner playing the
blockout, two pilots walked before the kit is frozen, later states painted with their base room, one review of all rooms
together. Highgale's owner met the first fault of size on a test render of the eighth room; the village had its first
playthrough after two art passes on every room.

**Do not move the final lines or the fine balance numbers earlier.** Both use the rooms: scenes drew on things already standing
there, and the fights were worked out on real distances. What they need from the rooms (floor, marks, places for fights, saves
and shops) is in the plan.

**What the steps took on Highgale**, by the commits, renders and walks included: three scratch rooms, one hour; fourteen rooms
blocked out, ten hours, 30 to 50 minutes a room; an art pass 106 to 190 minutes at first and 45 to 75 at the end, follow-ups on
top; nine scenes, a boss and her arena, seven and a half hours. Tell the owner with the plan, in hours, how long it is until
they can play it from New Game to the end, and how long until it is painted.

## 2. Giving rooms to agents

One agent a room, one room at a time, one commit a room. Rooms share one game, one graphics card and a few files, so two at
once collide; overlap two only when the owner says the machine is free. Name the model for every agent.

A room agent needs a written brief that says:
- what to read, in order: the skill `building-ff9-zone-rooms` with its reference for the stage (it holds the sizes and the later
  lessons, which BUILDING.md and ARTPASS.md lack); the zone's README entry for the room; its row in `zone.toml`; its brief if it
  has one; two finished rooms to copy from; the notes of the last room;
- what done means, as a list it can check;
- what it may not change: the doors, the room table, other rooms, shared builders except by adding an option whose default is
  the old look;
- where it writes, and what to report: what was built, check results, what is weak, what it changed outside its room.

`studies/aerie-campaign/blockout/BUILDING.md` and `artpass/ARTPASS.md` are the two that worked; start from them. After each
agent, look yourself: is the tree clean, is the commit there, is no game or Blender left running, does one frame of the
walk look right? Then add what this room taught to the procedure, not only to the room's notes. Nothing from Highgale's
six later passes reached ARTPASS.md, so a new room made from it alone would repeat their faults.

## 3. Asking the owner

They decide the setting, the story's turns, names, difficulty, every final line, what is parked, and every merge. Doors, ids,
angles and staging they leave to you while a room is being planned, within a wish they state ("1 or 2 low or high"), and correct
from the game. Balance numbers they go through with you: one section at a time, one table, one question.

- **End a report with one next step that a "yes" answers**, or two options with a recommendation and what each costs. These were
  answered within minutes.
- **Several questions: ask them directly, four at most, each with a suggested answer.** Six questions left at the end of a
  script waited four hours; asked directly, they took two minutes.
- **Mend what you would list as weak.** A list of weak points got one answer for all of it ("fix your issues", "Fix the Roost
  first"). Name only what needs their word. Lists of places to play were almost never answered: give them one thing to look at.
- **Ask before** a floor, a door or a camera changes in a room that is wired and walked; before a merge; before pointing the
  install's New Game at the zone, which every session shares; before closing a game they have open (the harness's own runs need
  no question); before a run of several hours; at the start, which model does which stage and how hard the fights are. **Do not
  ask** before mending your own faults, copying what the original game does, or whether to build a kit feature the zone needs.
  When several are missing, ask which comes first.
- **A short doubtful question means "justify it or change it".** Answer straight, and admit a fault where there is one.
- Write down every answer, with what was turned down, in the README's table of decisions (Highgale's stand in SCRIPT.md, *Owner
  decisions*, in BALANCE.md and in `.claude/rules/highgale-heights.md`). What they did not answer is a working number, not an
  agreement.

## 4. Branches, the shared machine, long jobs

- Commit freely on your branch, before the first render and after every final, with the render's options in the message.
- **Ask before merging to master.** For a zone this goes before CLAUDE.md's "commit freely": since 2026-12-11 the owner has
  given the word for every merge of a zone's branch. Never push: the owner does.
- Run the tests of the files you touched. If you changed the kit's build core, CLAUDE.md wants the full suite before the merge:
  ask, and offer the narrowed set, which the owner chose on 2026-12-10.
- The owner edits `story.toml` by hand in the main checkout, and may not have committed. Before any story work, and again before
  the merge: `writing-ff9-zone-stories`, *First, whose words are on the page*.
- Other sessions use the same game, graphics card and mod folder. Deploy a room with
  `--id <its id> --name <its name> --mod-folder FF9CustomMap`, all three always. Without the name it is registered as TEST<id>,
  which needs the game started again; without the folder, a worktree that pins its own (`.ff9deploy.toml`) puts it where the
  walk does not read it.
- **Never run `deploy-campaign` on Highgale or the village**: their `campaign.toml` names the shared `FF9CustomMap` folder, and
  it replaces that whole folder. On any zone it also points the install's New Game at that zone.
- `studies/<zone>/out/` holds the renders, is not in git, and is lost with the worktree: copy it, or render again.
- Expect the machine, a usage limit or the owner to stop a long job. One commit a room makes that cheap. At a limit, finish the
  room in hand, commit, and write the prompt the next session starts from.

## 5. Picking up a zone half-way

1. `zone.py status` and `check`; `git log -15 --oneline -- studies/<zone>`; `git worktree list` and the list of sessions, for
   who else is working on it. `status` also names commits for the zone that stand on other branches only. What others hold is
   not yours to change.
2. Make one table of what is left, a row for each scene, room, fight and person, with what each waits for: a room in its later
   state, a door under a flag, a mark, floor to stand on, a step the kit lacks ([what-a-room-can-do.md](what-a-room-can-do.md)),
   a number, the owner's word.
3. Do first what the most rows wait for and what changes a floor or a picture. Then go in the order of play.
4. Walk the story on the door graph once for each state of the zone: can the party get to the next scene (once every room has
   its file, `check` asks this one itself), does nothing play twice, does every room they can enter have an hour and people that
   fit? Start from New Game, with the level and gear the first room really gives.
5. Scenes need not wait for art. A later room can first be a copy of its base room with its own id and people, wearing
   the finished picture; its own picture replaces that one without touching the logic. (Not tried yet.)

## 6. When to stop

1. One art pass a room, three final renders at most.
2. One review of all the rooms together, at the game's size, with a person standing in each. It lists faults by kind. A kind
   seen in two rooms is mended once in the shared builder.
3. One polish pass with that fixed list. An item earns a place only if, in a frame a player sees, it reads as another object, is
   the wrong size for a person, contradicts the text or the story, hides the way or a walker, or shows a hole. A tone darker or
   a line fainter does not.
4. Then the owner plays. No further pass without a fault named from play.

Stop at once when a pass is mostly mending the one before, or when two tries at one small thing have failed: take that thing
out. "Judged and kept" is not a sign that a room is done; on Highgale it meant that the budget did not reach what was left. If
the owner asks for another pass, show them the sheet of rooms and the kinds of fault left, and ask which.

## 7. When a decision changes

Change every document that states it, in the same commit: the row in `zone.toml` first (for Highgale and the village, ids,
cameras and doors are in `blockout/rooms.py`), then README, story, briefs, and the texts in the rooms. Search for the old value.
Then ask which other rooms the same reason touches. Progress is not a document: `zone.py status` reads it from the files.

## 8. Done

A zone is done when the owner has walked it from New Game to its ending. Until then say what has been checked and by whom: a
green harness walk proves arrivals, heights, doors and messages; it does not prove that a scene looks right, that a fight is
fair or that a room is good.
