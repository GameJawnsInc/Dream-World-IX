# Running the work on a zone

Open this when a plan is about to become rooms: what order to work in, what must be true before each stage, how rooms are
given to agents, what to ask the owner and when to stop. How one room is made is the skill `building-ff9-zone-rooms`.

Contents: 1. The order. 2. Giving rooms to agents. 3. Asking the owner. 4. Branches, the shared machine, long jobs.
5. Picking up a zone half-way. 6. When to stop. 7. When a decision changes. 8. Done.

## 1. The order

| Step | What it leaves | Before going on |
|---|---|---|
| 1. The plan | `README.md`, `zone.toml` | `zone.py check` has no errors; the owner has agreed the story, the rooms and who leads |
| 2. Scratch rooms | an answer for everything not played before: a new camera at every corner of its floor, the party, each mechanic a room is drawn round | each worked, or the plan has changed. Highgale's took an hour and gave two cameras and four build rules |
| 3. The scene list | one paragraph a scene in `story.toml`, no lines: cast with every extra counted, marks, the first view, hour, trigger, flag | the kit features it lacks are listed, by how many scenes wait on each, and started |
| 4. Blockout | every room built and walked, `zone.py rooms` first | no check warns without a written reason; rooms that see each other were made one after the other |
| 5. The owner plays it | the blockout with its doors, people, fights and scenes, from New Game to the end | the notes are done. This is the cheapest look at scale, gaps, pace and behavior there is |
| 6. Style guide and briefs | `brief/STYLE.md`, built on the laws, sun, wind and sizes the plan has fixed; `brief/<key>.md` | every ranked item is a [[show]] row that passes |
| 7. Two pilot rooms | two finished rooms, one a side, with different cameras, and the shared kit | the owner has walked both, with people standing at their doors; what the look at them found is mended in the kit |
| 8. The other rooms | one art pass each, later states in the same sitting | texts read again against the pictures |
| 9. One review of all rooms side by side | a list of faults by kind | each kind mended once, at its source |
| 10. Lines, scenes, balance | wired in the order of play, one scene a commit | each played in the game |

Steps 1 to 4 follow this order in both zones. Steps 5, 7 and 9 did not happen like this in either: they are what their
records say would have saved the most. Highgale had its owner's first look at size after seven art passes; the village had its
first playthrough after two.

**Do not move the final lines or the fine balance numbers earlier.** Both use the rooms: scenes drew on things already
standing there, and the fights were worked out on real distances. What they need from the rooms (floor, marks, places for fights,
saves and shops) is in the plan.

## 2. Giving rooms to agents

One agent a room, one room at a time, one commit a room. Rooms share one game, one graphics card and a few files, so two at
once collide; overlap two only when the owner says the machine is free. Name the model for every agent.

A room agent needs a written brief that says:
- what to read, in order: the zone's README entry for the room, its row in `zone.toml`, its brief if it has one, two finished rooms
  to copy from, the notes of the last room;
- what done means, as a list it can check;
- what it may not change: the doors, the room table, other rooms, shared builders except by adding an option whose default is
  the old look;
- where it writes, and what to report: what was built, check results, what is weak, what it changed outside its room.

`studies/aerie-campaign/blockout/BUILDING.md` and `artpass/ARTPASS.md` are the two that worked; start from them. After each
agent, look yourself: is the tree clean, is the commit there, is no game or Blender left running, does one frame of the
walk look right? Then add what this room taught to the procedure, not only to the room's notes. Nothing from Highgale's
six later passes reached ARTPASS.md, so a new room made from it alone would repeat their faults.

## 3. Asking the owner

They decide the setting, the story's turns, names, difficulty, every final line, what is parked, and every merge. They leave
the room list, doors, cameras, ids, numbers and staging to you, and correct those from the game.

- **End a report with one next step that a "yes" answers**, or two options with a recommendation and what each costs. These were
  answered within minutes.
- **Several questions: ask them directly, four at most, each with a suggested answer.** Six questions left at the end of a script
  waited four hours; asked directly, they took two minutes.
- **Give them something to look at or to edit**, not a list of weak points. Lists of weak points and of places to play were
  almost never answered.
- **Ask before** a floor changes in a room that is wired and walked; before a merge, a relaunch of the game, a run of several hours; at
  the start, which model does which stage and how hard the fights are. **Do not ask** before mending your own faults, copying what
  the original game does, or building a kit feature the zone needs.
- **A short doubtful question means "justify it or change it".** Answer straight, and admit a fault where there is one.
- Write down every answer, with what was turned down, in the README's table of decisions. What they did not answer is a working
  number, not an agreement.

## 4. Branches, the shared machine, long jobs

- Commit freely on your branch, before the first render and after every final, with the render's options in the message. Ask before
  merging to master. Never push: the owner does.
- Run the tests of the files you touched. The full suite is the nightly gate's.
- The owner edits `story.toml` by hand in the main checkout, and may not have committed. Read `git diff` there before any story work.
- Other sessions use the same game, graphics card and mod folder. Deploy a room to its own id with `--id`; never run
  `deploy-campaign` for a zone whose `campaign.toml` names the shared `FF9CustomMap` folder: it replaces the whole folder.
- `studies/<zone>/out/` holds the renders, is not in git, and is lost with the worktree: copy it, or render again.
- Expect the machine, a usage limit or the owner to stop a long job. One commit a room makes that cheap. At a limit, finish the
  room in hand, commit, and write the prompt the next session starts from.

## 5. Picking up a zone half-way

1. `zone.py status` and `check`; `git log -15 --oneline -- studies/<zone>`; `git worktree list` and the list of sessions, for who else is
   working on it. What they hold is not on master, and their files are not yours.
2. Make one table of what is left, a row for each scene, room, fight and person, with what each waits for: a room in its later state,
   a door under a flag, a mark, floor to stand on, a step the kit lacks ([what-a-room-can-do.md](what-a-room-can-do.md)), a number, the
   owner's word.
3. Do first what the most rows wait for and what changes a floor or a picture. Then go in the order of play.
4. Walk the story on the door graph once for each state of the zone: can the party get to the next scene, does nothing play twice, does
   every room they can enter have an hour and people that fit? Start from New Game, with the level and gear the first room really gives.
5. Scenes need not wait for art. A later room can first be a copy of its base room with its own id, doors and people, wearing the
   finished picture; its own picture replaces that one without touching the logic. (Not tried yet.)

## 6. When to stop

1. One art pass a room, three final renders at most.
2. One review of all the rooms together, at the game's size, with a person standing in each. It lists faults by kind. A kind seen in
   two rooms is mended once in the shared builder.
3. One polish pass with that fixed list. An item earns a place only if, in a frame a player sees, it reads as another object, is
   the wrong size for a person, contradicts the text or the story, hides the way or a walker, or shows a hole. A tone darker or a
   line fainter does not.
4. Then the owner plays. No further pass without a fault named from play.

Stop at once when a pass is mostly mending the one before, or when two tries at one small thing have failed: take that thing out.
"Judged and kept" is not a sign that a room is done; on Highgale it meant that the budget did not reach what was left. If the
owner asks for another pass, show them the sheet of rooms and the kinds of fault left, and ask which.

## 7. When a decision changes

Change every document that states it, in the same commit: the row in `zone.toml` first, then README, story, briefs, and the texts
in the rooms. Search for the old value. Then ask which other rooms the same reason touches. Progress is not a
document: `zone.py status` reads it from the files.

## 8. Done

A zone is done when the owner has walked it from New Game to its ending. Until then say what has been checked and by whom: a green
harness walk proves arrivals, heights, doors and messages; it does not prove that a scene looks right, that a fight is fair or that
a room is good.
