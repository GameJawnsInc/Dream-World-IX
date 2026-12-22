---
paths:
  - "**/story.toml"
  - "**/story.review.toml"
  - "studies/*/SCRIPT.md"
---

# Editing a zone's script

- The owner writes this file by hand, in the main checkout, and may not have committed. Read
  `git -C C:/gd/Dream-World-IX diff -- studies/<zone>/story.toml` first (the path from the repo root: with a worktree's own path it
  prints nothing). Carry their edits over word for word.
- Never re-polish a line the owner wrote. Remarks go in `story.review.toml` under the scene's id. SCRIPT.md, *Whose lines are
  whose*, says which are theirs.
- New lines: whole plain sentences, one thought a window, about 9 words on average and 20 at most; no comebacks, no closing
  moral, no narrator. Interrupted speech ends in the game's long dash, trailing speech in `...`; never `--`.
- A scene that is already wired has a second copy of its words in the room's `field.toml`. Change both.
- Before cutting a scene, find a new home for the flags it sets and the facts it tells.
- Then `py -m ff9mapkit story lint ../studies/<zone>` from `ff9mapkit/`, and `py tools/zone.py check studies/<zone> --no-floors` from
  the repo root.

The method, the measured style and how a scene is wired: the skill `writing-ff9-zone-stories`.
