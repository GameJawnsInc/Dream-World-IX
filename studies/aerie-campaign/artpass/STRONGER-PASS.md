# Highgale Heights: the stronger pass, rooms 7-14 (handoff)

Paste the section **"Prompt for the next session"** into a new Claude Code session opened on this repo.
Everything it needs is in this file.

## Where it stands

- Four light polish passes ran over all 14 Highgale rooms (31700-31713), then a **stronger pass** (up to three
  final renders per room) ran over rooms 1-6 only: Lift Landing, Cloister Terraces, Rain Hall, Bell Loft, Flag
  Stair, Long Ledge. All of it is merged to master (the stronger pass is merge `5cc1607b5`).
- It stopped there for usage. **Rooms 7-14 have not had the stronger pass:** Offering Shrine, Windpipe, Roost,
  Watch Steps, Spur Gate, Drill Yard, Captain's Quarters, Signal Tower.
- The owner has not played any of the polish yet.

## Prompt for the next session

> Continue the Highgale Heights **stronger pass** on rooms 7-14, as `studies/aerie-campaign/artpass/STRONGER-PASS.md`
> describes. Work on a feature branch in a worktree. Run one **Opus** subagent per room (`model: "opus"`, not Fable),
> one room at a time, in this order: shrine, windpipe, roost, watch, gate, yard, cabin, tower. Give each agent the
> per-agent brief in that file with the room's values filled in, plus that room's notes from the file's room table.
> After each agent reports, check that the tree is clean, the commit exists, and no game or Blender process is left
> running. Look at one of its walk frames before starting the next room. A kit.py change needs `art.py kitcheck
> --against <commit before it>` for each room that uses the changed builder. When all eight are done, lint all 14
> rooms' field.toml (`py -m ff9mapkit lint`, run from `ff9mapkit/`), run `py -m ff9mapkit story lint
> studies/aerie-campaign`, compile `artpass/*.py`, and confirm no `ff9mapkit/` diff from master. Then ask me before
> merging to master.

## Setup notes for the orchestrator

- **Renders folder.** `studies/aerie-campaign/out/` is gitignored and about 10 GB. The agents need it: it holds each
  room's renders, plates and npz files. Copy it into the new worktree first, for example
  `robocopy <old worktree>\studies\aerie-campaign\out <new worktree>\studies\aerie-campaign\out /E` (robocopy's
  exit 1 means success). The latest copy is in
  `C:\gd\Dream-World-IX\.claude\worktrees\highgale-fields-polish-29aeda\studies\aerie-campaign\out`.
- **Templates.** Run `py -m ff9mapkit extract-templates` (from `ff9mapkit/`) once in a fresh worktree.
- **Deploy target.** Pin `.ff9deploy.toml` (`mod_folder` only, never `id`). Deploy in place at each room's own id
  with `--id`.
- **Timing.** Each room took 20-40 minutes in rooms 1-6. The nightly test gate holds the machine for an hour or two
  from about 04:00.
- **Story file.** The owner edits `studies/aerie-campaign/story.toml` by hand and may have uncommitted edits in the
  main repo. Never touch it.

## Per-agent brief

Fill in `{NAME}`, `{KEY}`, `{ID}`, `{FOLDER}`, `{LOWER}` and the worktree path.

```text
You are doing a STRONGER weak-spot pass on ONE Highgale Heights room: {NAME} ({KEY}, id {ID}, folder
`studies/aerie-campaign/HG_{FOLDER}/`). Four light polish passes already ran; the owner then asked for "a stronger
pass". The light passes stopped at whatever needed a new render or a lamps pair; that is now in scope. Other rooms
are done one at a time by other agents before/after you; you own only this room.

Repo: the git worktree <WORKTREE PATH>, on its current branch. Work and commit ONLY there; run commands from its
root. `studies/aerie-campaign/out/` (gitignored renders, plates, overlays) is already in place.

## What to do
1. Read your room's section of `studies/aerie-campaign/README.md` (its **Weak** list is your worklist),
   `brief/{KEY}.md`, and skim `brief/STYLE.md` and `artpass/ARTPASS.md` (Steps + Rules + the lessons near your
   room). Also look at the room's `field.toml` for small obvious faults: a typo, an NPC facing a wall, a look-at
   answered by the wrong message, a line that breaks STYLE/README canon (about a year since Burmecia; the red law;
   the Mist is a leftover pool in the basin).
2. Pick the two to five weak spots that most improve how the room looks in the game, biggest visible gain first.
   Items earlier passes left because they "need a new render" or "a lamps pair" are fair game now. Skip anything
   that needs the floor, camera, doors or walk spots moved: leave those listed as still weak.
3. Make the fixes. Budget: test renders as needed (`--spp 24 --res 50` / `--tag test`, and a full-size test before
   a final), AT MOST THREE final renders (160 samples; a lamps pair counts as two). Batch fixes so one final carries
   several. If you change `artpass/kit.py` or a shared scene module (`gorge.py`, shared by the Shrine and the Watch
   Steps), make it a defaulted argument and prove the other rooms unchanged: `art.py kitcheck --room <other>
   --against <the commit before your first one>` (its default baseline is HEAD, which cannot fail after you
   commit), or `art.py dry --room <other> --scale 4 --npz`. Do not re-render another room.
4. If anything visible changed: redeploy in place with
   `py tools/deploy_field.py studies/aerie-campaign/HG_{FOLDER}/hg_{LOWER}.field.toml --id {ID} --name HG_{FOLDER}`
   and walk it: `HG_ROOM={KEY} py tools/play.py studies/aerie-campaign/blockout/walk_room.py` (the game is shared;
   one at a time; if it refuses because one runs, wait and retry). Every check must pass. Read the shot PNGs: does
   the fix land in the game's window? The harness quits the game at the end; make sure it is closed.
5. Update your room's README Weak list in place (strike or reword what you fixed, one short line each, with what it
   measured) and add a short "stronger pass" note. Keep the README's plain style.
6. Commit only your room's files plus shared files you touched:
   `polish(aerie): <room>, stronger pass -- <what>`, ending with the line
   `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`

## Known from rooms 1-6
- First judge the latest pass that changed your room, in its newest walk frames (`.harness-runs/*-walk_room/shots/`).
  If it made anything worse at game size, fix that first.
- Measure every change at game size: `finish` a TEST render and compare crops before spending a final. Light must
  come from a source the viewer can see; compose inside the game's 224-row window; judge small repeated marks on a
  crop at game size.
- The biggest gains in rooms 1-6 came from: rock that still read as rounded rolls (fixed with a scene-local
  `SlabBeds`/`slabs()` copied from flagstair.py or roost.py, not imported, same beds and random draws); the Mist
  reading as one flat field (fixed scene-locally: a smaller calm zone round rock feet, stronger creases and tops,
  larger puffs); and small Burmecian-blue cloth accents in grey areas. Most rooms 7-14 already got slabs in the
  fourth pass: judge whether more of their rock still reads as rolls.
- Render trap: overlapping translucent lumps (smoke, plumes, wisps) go dark past Cycles' default transparent-bounce
  limit. Set `transparent_max_bounces = 32` if your room has smoke or wisps and you re-render (the Windpipe and the
  Signal Tower already do).
- An earlier pass misjudged a light on the raw render: always judge the FINISHED test.
- `walk_room.py` sets the flags that keep wired cast scenes from taking over a walk; use it as is. If a walk still
  stalls on a scene, fix that in `walk_room.py` generally, not per room.
- `run.py` often rewrites `scene.toml`/`walkmesh.obj` with line endings only: restore those.

## Rules (hard)
- The floor, camera, doors, arrivals and walk spots are fixed. Do not edit `blockout/rooms.py`, another room's
  files, or kit code under `ff9mapkit/`.
- Do NOT edit `studies/aerie-campaign/story.toml` or `SCRIPT.md`, and do not change wired cast scenes' logic. Text
  you may fix is the room's own look-at / NPC lines in its field.toml, and only clear faults; invent no lore.
- Do not shift the campaign's sun colour (`kit.SUN`). The red law: red is Alexandria's only.
- Do not merge to master, push, or do anything outward-facing. Do not edit the project memory store.
- One Blender at a time. Do not leave the game running.
- Aim for about three hours. A fix still fighting you after two test cycles: drop it, note why in the README.

## Report (short)
What you fixed (and measured), the walk result + run folder, one or two frames worth looking at (absolute paths),
the commit sha, what is still weak, and anything you touched outside the room's own files.
```

## Room table (rooms 7-14)

| # | Room | key | id | folder / lower | Latest pass that changed it | Notes for its agent |
|---|---|---|---|---|---|---|
| 7 | The Offering Shrine | shrine | 31706 | SHRINE / shrine | 4th, `a9296211a`: the basket and cables throw no shadows (`gorge.rigging(span_tag=)`) | Shares `gorge.py` with the Watch Steps: prove the Watch unchanged after any change there. The basket now hangs in sun with no shadow and may look floaty; judge it. The 3rd pass made the bird lime splashed crusts with drips. |
| 8 | The Windpipe | windpipe | 31707 | WINDPIPE / windpipe | 4th, `9997468bf`: the vapour at the crack's foot as thin drawn-out wisps | Judge whether the haze reads as vapour. Its daylight was moved between cream and cold blue in passes 1-2; the owner should judge it. Left weak: the far mouth's view is plain pale light, the north-west wall reads a little as slabs, the arch's ring stones are lumpy. |
| 9 | The Roost | roost | 31708 | ROOST / roost | 4th, `c68807769`: the shoulder and knee as `SlabBeds` | Uses `kit.far_mist`/`far_crags`, which gained defaulted options in the Bell Loft's stronger pass (`relief=`, `ridge=`, `beds=`, `shade=`). The Stormroc battle arena (BBG_B320) was rebaked from the scale pass's scene (2026-12-21). Left weak: the gorge head's bank is bluer than STYLE, the fallen blocks are still rounded (shared kit builder). The field.toml's lint warning (`sheathed` key) predates the polish. |
| 10 | The Watch Steps | watch | 31709 | WATCH / watch | 4th, `580621f6f`: high wall and hanging cliffs as `SlabBeds` | Shares `gorge.py` with the Shrine. Left weak: smooth at game size from the large pale floors and the Mist (retexturing floors means changing `gorge.py`); the winch ledge's pillar has a rounded front corner (its plan outline). |
| 11 | The Spur Gate | gate | 31710 | GATE / gate | 4th, `e98372f8c`: the shoulder's two tiers in slabs | Copies the Drill Yard's ruts (`RUT`) and kerb through its gateway. Spur rooms draw Steiner as the leader and grade warm (use the room's recorded finish options). Uses kit smoke without the bounce fix. Left weak: no Signal Tower or forge smoke over the wall, hurdles greyer than the Yard's, "HI" on the cabin small and soft. |
| 12 | The Drill Yard | yard | 31711 | YARD / yard | 4th, `572bf288e`: the shoulder's three tiers in slabs | Later-state rooms 31714 and 31717 are not built yet; they will render from this scene. Keep `WARM` and `K.materials(warm=...)` together. Uses kit smoke without the bounce fix. Left weak: the hull shows its shaded half, the pennants are dark crimson, the far Heights' beds faint, plain Mist behind the Signal Tower, no dust. |
| 13 | The Captain's Quarters | cabin | 31712 | CABIN / cabin | 4th, `409135469`: the map's Burmecia a city of spires; the vellum's curl shows | A cut-away interior; the map, the helmet and most of the table sit in the stove's light (a lamps pair). Uses kit smoke/stovepipe without the bounce fix. Left weak: the deck beam and deckhead show only in the orders box's frame (camera), the doorway reads modestly. |
| 14 | The Signal Tower | tower | 31713 | TOWER / tower | 4th, `cca253163`: the cliff under the lip in slabs | After any re-render or re-finish, re-run `tower_nomirror.py` so the mirror-less plate stays consistent. The low camera; the campaign sun was turned for this room by its art pass (leave it). The Bell Loft's view of the tower is matched to its canvas place: do not move it. Left weak: the back bulwark's inside dark and the deck pole's flags half behind the mirror's rim (both need the mirror-less plate re-made), the nearer pinnacle darker than far rock, a few smoke lumps like small stones. |
