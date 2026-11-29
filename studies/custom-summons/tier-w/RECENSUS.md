# The re-census under the fixed request (2026-11-28 / 29)

**Status: the censuses are re-run and diffed. The kit's tables are NOT regenerated. One decision is the
owner's (section 8).**

Until 2026-11-28 the headless host asked the plugin for the wrong thing: its request left `flgs` at 0,
so every native program ran its own caster channel first (`headless/README.md`, *The opening and the
frame offset*). Everything the old host wrote is in the old numbering: a particle burst on frames 5–44
that no in-game cast draws, and every later frame 19 to 21 late on an effect that waits on the channel.
This record is the re-run under the fixed request, what moved, and what that means for the kit tables
built from the censuses.

Tools (all read and write `C:\gd\SCRATCH\summon-format` only):

| | |
|---|---|
| `census_dirs.py` | where both generations of every census live; `CURRENT` is the one the gates read |
| `recensus_diff.py raw` / `tables` / `surface` / `surface-diff` | what moved, at three levels |
| `regen_census_tables.py` | rewrites the kit's census tables from `CURRENT`, through each gate's own function |
| `headless/seed_probe.py` | runs a container from another random state: is a read the effect's, or the dice's? |

## 1. What was run

Every container as a player's cast, from a fresh process, into new folders beside the old ones (the old
ones are untouched).

| Census | Command | New folder (`headless\`) | Result |
|---|---|---|---|
| primitives | `sfx_host.py census` (the earlier session) | `census-skip-channel` | 372 / 372 complete |
| routes | `raster.py routes --jobs 4` + `--control` | `raster\routes-skip-channel` | 372, 0 errors, 66 render into the target; control read VRAM |
| feeds | `raster.py routes --only <the 66>` | `raster\feeds-skip-channel` | 66, 0 errors; identical to the routes census field for field |
| draws | `raster.py routes --draw --jobs 8` | `raster\screen-skip-channel` | 372, 0 errors |
| refresh | `stale_census.py` | `raster\stale-skip-channel` | 372, 0 errors; falsifier fired |
| primitives, enemy caster | `sfx_host.py census --caster enemy` | `census-skip-channel-enemy` | 372 / 372 complete (section 7) |

The draw census took about two and a half hours, not 38 minutes, because other runs shared the machine; ef381
(1,747 frames) passed the 20-minute per-container limit and was run again alone
(`routes --resume --timeout`, new). `hx_gates.py` 9 / 9 and `rx_gates.py` 4 / 4 on this checkout.

## 2. What moved, read straight off the two draw censuses

`recensus_diff.py raw`, no kit code in between: every (screen or target, cell, depth, CLUT) any fragment
read, in the old census and the new.

- **Length.** 264 containers end sooner (147 by 21 frames, 89 by 19, 18 by 20, 7 by 2, 3 by 1); 108
  keep their length; none is longer.
- **The channel's burst is gone.** 356 reads on 278 containers were last read by frame 45 and are in no
  new census: `x832_y256@4` (317) and `x832_y384@4` (39), the caster's own textures. They were charged to
  no page (`bytes no container upload supplied`: 573,556,309 fragments before, 54,064,494 now), so **no
  kit row was the burst's**.
- **Fourteen other reads moved, on nine containers.** Six are gone and eight are new; none is in the
  burst's window and none is of the burst's cells:

| | Container | Read | Old census | New census |
|---|---|---|---|---|
| gone | ef052 | `x512_y384@8` through CLUT (0,245) | f78, 1 frame | none |
| gone | ef085 | `x448_y256@4` through (32,244) | f62–90, 17 frames | none |
| gone | ef215 | `x512_y256@8` through (0,247) | f80–87, 7 frames | none |
| gone | ef294 | `x512_y384@4` through (128,244) | f118–129, 12 frames | none |
| gone | ef422 | `x448_y384@4` through (80,244) | f75–127, 53 frames | none |
| gone | ef457 | `x704_y384@4` through (16,244) | f84, 1 frame | none |
| new | ef066 | `x512_y256@8` through (0,247) | none | f46–66, 14 frames |
| new | ef072 | `x448_y256@4` through (32,244) | none | f43–121, 69 frames |
| new | ef215 | `x512_y256@8` through (0,246) | none | f63–68, 6 frames |
| new | ef311 | four cells at 4bpp through (80,244) | none | f42–77 |
| new | ef457 | `x704_y384@4` through (0,244) | none | f65, 1 frame |

The task this re-census was run under says a cell-level change that is not the burst is a finding in its
own right. These fourteen are that finding.

## 3. The dice

**None of the fourteen is the channel's doing. Each is a roll of the plugin's random numbers, and a
census is one roll.**

An effect program draws its random numbers from one generator: the ANSI C `rand()` LCG, inlined, on a
state word in the plugin's data (tier-r `CALLBACK-OPS.md`, HLE ops 48 / 49 / 50). Nothing reseeds it
between effects. A headless run starts from the word the DLL loads with. Under the old request the
channel's burst drew from it first; under the fixed request the effect meets it at its start. So every
random-driven effect was sampled at one phase in the old census and at another in the new one.

`headless/seed_probe.py` sets the state word before `SFX_Play` and runs the container, once per seed.

- **Calibration** (`calibrate`, five containers): the word loads as 0; after a run it sits on the LCG
  orbit of its starting value (452 to 13,143 draws); two runs of one seed give the same primitive stream
  and another seed gives a different one.
- **Each of the fourteen comes and goes with the seed**, with every frame drawn, six seeds, under the
  request it was absent from, or under both:

| Container | Read | Fixed request: seeds that have it | Old request: seeds that have it |
|---|---|---|---|
| ef052 | `x512_y384@8` (0,245) | 3, 4, 5 | 0, 2, 3, 5 |
| ef085 | `x448_y256@4` (32,244) | 1, 2, 3, 4, 5 | 0, 1, 2, 3, 5 |
| ef215 | `x512_y256@8` (0,247) | 2 | 0, 2 |
| ef294 | `x512_y384@4` (128,244) | 1, 2, 3, 4, 5 | all six |
| ef422 | `x448_y384@4` (80,244) | 1, 2, 5 | 0, 3 |
| ef457 | `x704_y384@4` (16,244) | 1, 3, 5 | 0, 2, 3, 4 |
| ef066 | `x512_y256@8` (0,247) | 0, 2, 3, 4, 5 | 1, 2, 5 |
| ef072 | `x448_y256@4` (32,244) | all six | 1, 2, 3, 4, 5 |
| ef215 | `x512_y256@8` (0,246) | 0, 1, 3, 4 | 1, 3, 4 |
| ef311 | four cells (80,244) | all six | 1, 2, 3, 4, 5 |
| ef457 | `x704_y384@4` (0,244) | 0, 1, 2, 4 | 1, 2, 3, 4, 5 |

  Seed 0 is the state a fresh process has, which is what both censuses ran from.
- **Seed 0 is not a typical roll.** From state 0 the generator's first value is 0 (`12345 >> 16`), so
  the first roll of a run from a fresh process always takes the lowest outcome. ef085, ef086 and ef294
  have a read under every other seed tried and not under seed 0 with the fixed request; ef072, ef311 and
  ef457 show the same under the old one, where the effect's own first roll came before the burst's. In
  game this is the first effect a launch plays, the one the logs show matching headless frame for frame
  (`headless/README.md`, *What is left of the difference*).
- **How much of the corpus.** At primitive level, four seeds, all 372 containers (`corpus`, 0 errors):
  every container draws at least one random number; 343 emit a different primitive stream under another
  seed; **none changes length and none changes which cells it blits into**; **9 have a (cell, depth,
  CLUT) read that comes and goes** (ef003, ef062, ef085, ef086, ef250, ef294, ef303, ef305, ef457), and
  on 3 of those a (cell, depth) itself does. Eight seeds on a handful more find more (ef215), and
  drawing every frame finds reads the primitive bounds do not separate (ef052's one-frame reads), so 9
  is a floor.

What this means: the frame numbers, the lengths, the copies and the uploads are the effect's. Which
CLUTs a page is read through, and on a few pages whether it is read at all, depends on the roll on about
one container in forty, and a one-run census reports the roll it got.

## 4. What moved in the kit's tables

`recensus_diff.py tables`: each table re-derived from each generation by its own gate's function.

| Table | Rows | Gone | New | What else moved |
|---|---|---|---|---|
| `draw_census._READ_ROWS` | 2,598 → 2,596 | 2 | 0 | reads on 1,299 rows, shown on 1,568, screen frames on 391, target reads and frames on 4; 990 identical |
| `draw_census._READ_CLUT_ROWS` | 3,417 → 3,419 | 6 | 8 | reads on 1,622; 1,789 identical |
| `render_target._ROUTE_ROWS` | 181 → 181 | 0 | 0 | first and last frame on 114 (19 sooner on 109), mesh renders on 6 |
| `render_target._TARGET_ROWS` | 66 → 66 | 0 | 0 | first frame 19 sooner on 47 |
| `render_target._FEED_ROWS` | 280 → 280 | 0 | 0 | 4 rows, all ef203 (one more frame) |
| `render_target._FEED_CLUT_ROWS` | 371 → 371 | 0 | 0 | fragments on 7 |
| `scroll_blit._TILE_ROWS` | 107 → 107 | 0 | 0 | ef131's five tiles are read by more distinct copies (12 → 29); the tiles are the same |
| `scroll_blit._REFRESH_ROWS` | 12 → 12 | 0 | 0 | nothing: the same pairs, verdicts and counts |

The two read rows that go are ef052 page 53332 (`x512_y384` at 8bpp, 441 fragments on one frame) and
ef294 page 52844 (`x512_y384` at 4bpp, 9,469 fragments on 12 frames). Both were that page's only read,
and both are in section 3's table. The fourteen CLUT rows are section 2's fourteen reads. No row was
the burst's. The executed copies still equal the static bands halfword for halfword on all 63
containers, and the drawn target books still equal the feeds.

## 5. What a one-roll regeneration would change for an author (dry run, not applied)

The tables were regenerated in the working tree from the new censuses, the author-facing surface of all
372 containers dumped before and after (`recensus_diff.py surface`: every page and refusal on the default
edit reading and with the drawn-depth key, the drawn-conflict flag, the render-target verdict and
remedy, the refresh verdict, the bound reading), the two compared, and the kit files put back. The
regenerated tables are a patch in SCRATCH (`recensus-diff\dryrun\kit-tables-one-roll.patch`), not a
commit.

Nothing moves on the bound reading, on any render-target verdict or remedy, on any scroll-blit or
refresh verdict, or on any page's depth on the default edit surface. Eight containers change, every one
on a read from section 3's table:

| Container, page | Today | After a one-roll regeneration | The read |
|---|---|---|---|
| ef294 `cell.s0.x512_y384` (8bpp, default surface) | **an edit refuses** (`acknowledge_drawn_conflict`): the draws read it at 4bpp | **the refusal is gone**: no draw reads it | under 5 of 6 seeds with the fixed request, all 6 with the old |
| ef052 `cell.s0.x512_y384` | handed out at 8bpp behind `acknowledge_drawn_depth` | **not handed out** (`depth-unknown`, no draw reads it) | one frame; 3 of 6 seeds |
| ef072 `cell.s0.x448_y256` (with the key) | palette `pal.s0.x64_y244` | palette `pal.s0.x32_y244` | all 6 seeds fixed, 5 of 6 old |
| ef215 `cell.s0.x512_y256` (with the key) | palette `pal.s0.x0_y247` | palette `pal.s0.x0_y246` | each under some seeds only |
| ef311, four cells (with the key) | palette `pal.s0.x96_y244` | palette `pal.s0.x80_y244` | all 6 seeds fixed, 5 of 6 old |
| ef457 `cell.s0.x704_y384` (with the key) | palette `pal.s0.x16_y244` | palette `pal.s0.x0_y244` | each under some seeds only |
| ef066 `cell.s0.x512_y256` (with the key) | one CLUT | a second CLUT as an alternate | 5 of 6 seeds |
| ef422 `cell.s0.x448_y384` (with the key) | three CLUTs | two | 3 of 6 seeds |

The first row is the one that matters. A refusal would turn into a licence because the one run the
table is built from rolled the read away, while five of six rolls have it. The palette rows are the
same thing at lower stakes: the kit hands a drawn page out in the lowest-addressed CLUT its draws used,
so a CLUT one roll saw and another did not changes which palette the exported PNG is written in.

The wording that quotes a measured number changes on 1,244 pages' evidence sentence with the key (145
of them on the default surface: fragment counts and frame counts) and on 12 render-route sentences
(frame numbers). That is the re-numbering, and is expected.

## 6. The pins a one-roll regeneration would move (dry run, not applied)

The gates run against the regenerated tables and the new censuses. `render_target_gates.py` 6 / 6,
`scroll_blit_gates.py` 8 / 8 and `drawn_gates.py` D1–D4 + D6 pass with **no pin moved**. `screen_gates.py`
C1, C5 and C7 pass; C2, C3 and C4 fail on these, and only these:

| Pin | Now | Would be | Why |
|---|---|---|---|
| `screen_gates.PIN_ROWS` | (2598, 3417) | (2596, 3419) | two read rows and fourteen CLUT rows, all the dice (section 3) |
| `PIN_UNCHARGED`, bytes no container upload supplied | 573,556,309 | 54,064,494 | the channel's burst read the caster's own textures: 519 M fragments |
| `PIN_UNCHARGED`, charged to every page holding the same bytes | 199,204,812 | 200,955,192 | particles land elsewhere under another roll |
| `PIN_UNCHARGED`, container bytes outside any one page | 81,203,770 | 81,203,135 | the same |
| `PIN_PAGES`, so-page read at ONLY another depth | 8 | 7 | ef294 `cell.s0.x512_y384` is no longer read |
| `PIN_PAGES`, so-page unread | 3 | 4 | the same page |
| `PIN_PAGES_ELSEWHERE` | 78 indexed + 11 direct rows | one fewer | `(294, 'cell.s0.x512_y384', 8, 'so-page', (4,))` goes |
| `PIN_REFUSED`, depth-unknown read at one depth | 1665 | 1664 | ef052 `cell.s0.x512_y384` is no longer read |
| `PIN_REFUSED`, depth-unknown read at no depth | 386 | 387 | the same page |
| `PIN_REACH` | (1665, 329, 8bpp 944) | (1664, 329, 8bpp 943) | the same page |
| `PIN_BURST`, `BURST_LAST` | `[(389, 'cell.s0.x448_y256', 'page')]` | the check goes | there is no burst; effects draw from f41, and three surface cells are last read by f45 for their own reasons (ef230, ef312, ef389) |
| kit test `test_summon_render_target.py` | "target exists from f60" | f41 | ef446's target, 19 frames sooner |
| `scroll_blit.EF407_EXECUTED` and the docstring | frames 85–211 | 66–192 | 19 sooner (HX5 already says so) |
| `scroll_blit.H_EXECUTED` | ef509 76–196, ef226 321–473 | ef509 57–177, ef226 unchanged | ef509 19 sooner; ef226 never waited on the channel |
| `render_target.DRAWN_CAVEAT`, `draw_census` docstring, `SUMMONS.md` | "with its opening caster burst" | gone | there is none |

`PIN_BURST`'s replacement, measured on both censuses and so able to fail: **the containers that read the
channel's cells (`x832_y256@4`, `x832_y384@4`) by frame 5 — 278 in the old census, 0 in the new.** It
pins which generation is on disk, which is what the burst check was really guarding.

Not run in the dry run: the pre-run gates (`drawn_gates` D5, `screen_gates` C6, C8, C9). They render
through the host and will print new frame figures; `SUMMONS.md` quotes two of them (36 of 36, 40 of 92).

## 7. Who casts

**Chosen: the census stays "a player casts", and the kit says so where it quotes a frame.** The other
way (find which effects are an enemy's and run those with `--caster enemy`) was not taken, for two
reasons.

- Who casts is a property of a cast, not of a container. The native program branches on the caster's
  id in the request, and many effects are cast from both sides (Goblin Punch is a goblin's attack and
  Quina's Blue Magic). A sound list of "an enemy's effects" would be every `Vfx` op in every battle
  scene's sequence against every player ability's effect ids; the kit can decode both
  (`battle/seqcodec.py`, `Actions.csv`), but an effect on both lists still has two timelines and the
  table holds one.
- It was measured instead (`census-skip-channel-enemy`, all 372 as an enemy's cast, all complete):
  348 containers run 5 to 17 frames sooner (299 of them exactly 9) and 24 keep their length; the blit
  destinations are the same cells on all 372; the sampled (cell, depth, CLUT) reads differ on 3
  (ef312, ef412, ef458 each lose one or two, the size of a roll of section 3's dice). So an enemy's
  cast moves frame numbers, by about 9, and not cells.

## 8. The decision that is the owner's

The frame numbering can be fixed either way. What the tables are built from is the question.

**A. One roll, as planned.** Regenerate from the new censuses as they are (section 6's pins, section
5's eight containers). The tables then describe a player's cast from a fresh process, which is the
first effect a launch plays. It is done in an hour: the patch exists. It turns ef294's drawn-conflict
refusal into a licence on a read five of six rolls have, and it moves four export palettes to whatever
this roll saw. The old tables are one roll too, so this is one sample traded for another; but the new
sample is the roll whose first number is always 0.

**B. Several rolls, combined.** Give `raster.py` a seed (the probe's state word, pinned build only),
run the draw census and the routes census under three more seeds, and build each table as the union:
a row is in the table if any roll read it, with the counts of the first roll that did (seed 0's
wherever seed 0 has it, so the frame figures stay the ones a cast battery log can be held to). No
table changes shape and no kit code changes; the tables gain rows and say how they were chosen.
`drawn_depth` then errs toward refusing (a second depth seen under any roll makes the page dual) and
a refusal no longer depends on one roll. Cost: about three more draw censuses (40 minutes each with
the machine to itself) and a merge in `screen_gates.census`. Four rolls will still miss some one-frame
reads; the count of rows only one roll saw says how far from closed it is.

**Recommended: B.** A missed read is the expensive error in this lane (the kit licenses a page the cast
then shows as a second picture), and section 5's first row is that error, made by regenerating.

Until that word, `census_dirs.CURRENT` stays on the old generation, so the gates and the kit's tables
still agree with each other; both are in the old numbering, and the kit's text still says so where it
said so before.

## 9. Evidence (SCRATCH `summon-format\headless`)

- the censuses: the folders in section 1; the old ones beside them, as they were
- `recensus-diff\raw.json`, `tables.json`, `raw.txt`, `tables.txt`
- `recensus-diff\surface-old.json`, `surface-new.json`, `surface-diff.json`, `surface-diff.txt`
- `recensus-diff\dryrun\kit-tables-one-roll.patch` and the four gates' output under it
- `seed-probe\calibrate`, `sweep`, `sweep-old-request`, `sweep-draw`, `sweep-draw-old-request`,
  `corpus\corpus.json`
