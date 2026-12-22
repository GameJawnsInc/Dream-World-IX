---
paths:
  - "**/story.toml"
  - "**/story.review.toml"
  - "studies/*/SCRIPT.md"
---

# Editing a zone's script

- The owner writes `story.toml` by hand, in the main checkout, and marks `story.review.toml` there; neither may be committed.
  First run `git -C C:/gd/Dream-World-IX diff HEAD -- studies/<zone>/story.toml studies/<zone>/story.review.toml` (paths from
  the repo root: with a worktree's own path it prints nothing). Carry their edits over word for word, in a commit of their own.
- Before a merge, look again: they may have typed since, and `git checkout -- story.toml` would delete it. The skill has the
  steps.
- Never re-polish a line the owner wrote. Remarks go in `story.review.toml` under the scene's id. SCRIPT.md, *Whose lines are
  whose*, says which are theirs. After adding remarks, ask the owner to reload the Screenplay tab before they click a verdict:
  it writes its own copy over the file.
- New lines: whole plain sentences, one thought a window, about 9 words on average and 20 at most; no comebacks, no closing
  moral, no narrator. Interrupted speech ends in the game's long dash `─` (U+2500, not an em dash) joined to the last letter,
  trailing speech in `...`; never `--`.
- A wired scene has its words in two more places: the room's `field.toml`, and the few words of each line that
  `checks/play_sNN.py` waits for. Change all three in one commit. On Highgale also run
  `py studies/aerie-campaign/review/build_review.py`.
- Write no comments in `story.toml`: the tab drops them. Use `note`, `staging` or `ending`.
- Before cutting a scene, find a new home for the flags it sets and the facts it tells.
- Then `py -m ff9mapkit story lint ../studies/<zone>` from `ff9mapkit/`, and `py tools/zone.py check studies/<zone> --no-floors`
  from the repo root.

The method, the measured style and how a scene is wired: the skill `writing-ff9-zone-stories`.
