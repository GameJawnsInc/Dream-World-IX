---
paths:
  - "studies/aerie-campaign/**"
  - "studies/village-cave-campaign/**"
  - "studies/*/zone.toml"
  - "studies/*/blockout/**"
  - "studies/*/artpass/**"
  - "studies/*/brief/**"
  - "studies/*/*_*/*.field.toml"
---

# Working in a zone's folder

These folders hold a zone: a place of connected rooms made from scratch. Load the skill that fits before changing anything:
`planning-ff9-zones` (rooms, doors, what is left, handing out work), `building-ff9-zone-rooms` (a room's floor, scene, picture),
`writing-ff9-zone-stories` (scenes, lines, texts).

- See where it stands with `py tools/zone.py status <folder>` and `py tools/zone.py check <folder>`. Hand-written status lines
  are behind. No errors is the bar; the warnings on a finished zone are known, and a floor is not changed because of one.
- A person is 530 units tall (Freya, Steiner; others: `py tools/zone.py sizes vivi quina`). Files that say 560 are older.
- On a room that has its art, never run `blockout/run.py` without `--only`, and never the step `finish`: it writes the
  blockout's picture over the art. The village's and Highgale's runners do not stop you. Give every test render `--tag test`.
- A floor, a door or a camera that has been wired and walked changes only on the owner's word.
- Never two doors on one spot, not even under opposite flags: the engine asks only the first zone the player stands in. A door
  that leads elsewhere once a flag is set is one door, with a `later` row in the `field.toml` of the room it stands in.
- A change to a shared builder must leave finished rooms as they are: new behavior behind an option, proved with
  `art.py kitcheck --room <key> --against <commit before the change>` for `kit.py`, and for any other shared file with
  `art.py dry --room <key> --scale 4 --npz` before and after.
- Deploy one room at a time: `py tools/deploy_field.py <room>.field.toml --id <id> --name <NAME> --mod-folder FF9CustomMap`
  (both zones' rooms are registered in that folder, and the walk reads the deployed room from there). Never `deploy-campaign`
  Highgale or the village: it would replace that whole folder, every other session's work with it.
- `studies/journeys.toml` makes both zones the stories of one hub (`studies/story-hub/README.md`). Its `deploy-journey` puts a
  copy of every room into a folder of its own, `FF9CustomMap-story_hub`; run it only when the owner asks. While that folder
  stands above `FF9CustomMap`, a room deployed into `FF9CustomMap` does not show, and `deploy_field.py` says so. With
  `--mod-folder FF9CustomMap-story_hub` the owner sees the change; the walk still reads the copy in `FF9CustomMap`.
- Other sessions share the game, the graphics card and these files. One Blender, one game; commit only your own files.
- Never deploy HM_LAIR or HM_WARDEN from master: later versions of both stand on branches that were never merged
  (`zone.py status` names the commits).
- Commit on your branch. Ask before merging to master (for a zone this goes before CLAUDE.md's "commit freely"). Never push.
