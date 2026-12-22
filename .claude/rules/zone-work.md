---
paths:
  - "studies/aerie-campaign/**"
  - "studies/village-cave-campaign/**"
  - "studies/*/zone.toml"
  - "studies/*/blockout/**"
  - "studies/*/artpass/**"
---

# Working in a zone's folder

These folders hold a zone: a place of connected rooms made from scratch. Load the skill that fits before changing anything:
`planning-ff9-zones` (rooms, doors, what is left, handing out work), `building-ff9-zone-rooms` (a room's floor, scene, picture),
`writing-ff9-zone-stories` (scenes, lines, texts).

- See where it stands with `py tools/zone.py status <folder>` and `py tools/zone.py check <folder>`. Hand-written status lines are behind.
- A person is 530 units tall. Files that say 560 are older.
- On a room that has its art, never run `blockout/run.py` without `--only`, and never the step `finish`: it writes the blockout's
  picture over the art. The village's and Highgale's runners do not stop you.
- A floor, a door or a camera that has been wired and walked changes only on the owner's word.
- A change to a shared builder must leave finished rooms as they are: new behavior behind an option, proved with `art.py kitcheck`.
- Never `deploy-campaign` a zone whose `campaign.toml` names the shared folder `FF9CustomMap`. Deploy one room at a time with
  `tools/deploy_field.py <room>.field.toml --id <id> --name <NAME>`.
- Other sessions share the game, the graphics card and these files. One Blender, one game; commit only your own files.
- Commit on your branch. Ask before merging to master. Never push.
