# The re-census under the fixed request (2026-11-28 / 29)

**Status: done. The censuses are re-run under the fixed request, the kit's tables are regenerated from
the union of several rolls of each effect's dice (the owner's choice, section 8), and the gates read the
new generation. Sections 1 to 7 are the re-run and what it found; 8 to 13 are the union that was built
from it; 11a is the union held to nine in-game casts of an open container, with no read missing.**

Until 2026-11-28 the headless host asked the plugin for the wrong thing: its request left `flgs` at 0,
so every native program ran its own caster channel first (`headless/README.md`, *The opening and the
frame offset*). Everything the old host wrote is in the old numbering: a particle burst on frames 5–44
that no in-game cast draws, and every later frame 19 to 21 late on an effect that waits on the channel.
This record is the re-run under the fixed request, what moved, and what that means for the kit tables
built from the censuses.

Tools (all read and write `C:\gd\SCRATCH\summon-format` only):

| | |
|---|---|
| `census_dirs.py` | where both generations of every census live, a folder per roll; `CURRENT` is the one the gates read |
| `recensus_diff.py raw` / `tables` / `surface` / `surface-diff` | what moved, at three levels |
| `recensus_diff.py rolls` | which rolls saw each draw-census row (the union's readable record) |
| `regen_census_tables.py` | rewrites the kit's census tables from `CURRENT`, through each gate's own function |
| `headless/seed_probe.py` | runs a container from another random state: is a read the effect's, or the dice's? |
| `headless/raster.py routes --roll N`, `stale_census.py --roll N` | a whole census from roll N's state (pinned build only) |
| `deep_rolls.py` | the containers with a row some roll lacks, rendered under more rolls |
| `cast_log_check.py` | every read the archived in-game casts show, held against the tables |
| `open_container_cast.py` | casts an open container on the live path through the harness, and reads the log back per cast (section 11a) |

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

*This dry run is what led to section 8's decision. It was never applied; what was applied is section 12.*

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

*Also the dry run. The pins that did move are section 13.*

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

## 8. The decision: several rolls, combined

The frame numbering could be fixed either way. What the tables are built from was the question, and it
was put to the owner as two options.

**A. One roll.** Regenerate from the new censuses as they are (section 6's pins, section 5's eight
containers). The tables then describe a player's cast from a fresh process, which is the first effect a
launch plays. It turns ef294's drawn-conflict refusal into a licence on a read five of six rolls have,
and it moves four export palettes to whatever this roll saw. The old tables are one roll too, so this is
one sample traded for another; but the new sample is the roll whose first number is always 0.

**B. Several rolls, combined.** Give `raster.py` a roll, run the censuses under more of them, and build
each table as the union: a row is in the table if any roll read it. `drawn_depth` then errs toward
refusing (a second depth seen under any roll makes the page dual) and a refusal no longer depends on one
roll.

**The owner chose B** (2026-11-29). The session that briefed this one set the terms it was built to:

1. The fixed request only. No old-request census is folded into the union: it carries the channel's
   burst.
2. Roll 0's counts and frames wherever roll 0 has the row, so the headless gates (HX7) and the cast
   battery's logs can still be held to them. A row roll 0 lacks carries the figures of the lowest roll
   that has it, and SCRATCH keeps which rolls saw each row.
3. Deepen where the census is known to be open: a container with a row that differs between the
   corpus-wide rolls is run under many more, and the rows only one roll saw are counted before and
   after.
4. A check from the game that can fail (section 11).
5. The surface diff from today's tables to the union goes in this record before the tables are committed
   (section 12).
6. The roll is an explicit opt-in on the pinned build. No roll is the run the gates know.
7. The kit says its tables are the union of N rolls and that N rolls is a sample.

## 9. The rolls

A ROLL is a starting value of the generator's state word (section 3). Roll 0 is the value a fresh
process has, 0, which is the run every census before this one was. Roll N sets the word to
`N * 0x9E3779B9 mod 2^32` after `SFX_InitBattle` and before `SFX_Play` (`sfx_host.set_roll`; pinned build
only, because the word is an RVA). `raster.py run --roll N`, `raster.py routes --roll N` and
`stale_census.py --roll N` take it; each roll writes its own folder (`...-skip-channel-rollN`), and
`census_dirs.NEW` lists them with roll 0 first. With no `--roll` nothing is set: `hx_gates.py` 9 / 9 and
`rx_gates.py` 4 / 4 after the option went in, and a test holds roll 0 to the first census's summary
field for field.

| Census | Rolls | Containers | Result |
|---|---|---|---|
| routes | 0 to 3 | 372 each | 0 errors; 66 render into the target on every roll |
| feeds | 0 to 3 | 66 each | 0 errors |
| refresh | 0 to 3 | 372 each | 0 errors; the falsifier fired on every roll |
| draws | 0 to 3 | 372 each | 0 errors |
| draws, the open containers (section 10) | 4 to 15 | 15 each | 0 errors |

**What does not depend on the roll.** Over rolls 0 to 3 every route key (181), target (66), feed key
(280), feed CLUT key (371), flipbook tile (107 on 8 bands), refresh verdict (123 pairs, 12 not fresh)
and upload is the same. The one figure that moves is how many distinct copies read a flipbook tile on
ef131 and ef250. So `render_target._ROUTE_ROWS`, `_TARGET_ROWS`, `_FEED_ROWS`, `_FEED_CLUT_ROWS` and
`scroll_blit._TILE_ROWS`, `_REFRESH_ROWS` carry roll 0's figures and no roll mask, and their gates assert
that no key depends on the roll (R1, D1, S7, S8). The draw census is the table the dice reach.

## 10. What the union holds

`recensus_diff.py rolls` prints it, and SCRATCH `recensus-diff\rolls-seen.json` lists every row that is
not on every roll of its container, with its rolls and each roll's seed. In the kit the same thing is the
last column of each `draw_census` row: a bit mask of the rolls that read it.

- **The open containers.** After the four corpus-wide rolls, 15 containers have a read row or a CLUT row
  that some roll lacks: ef003, ef052, ef062, ef066, ef085, ef086, ef215, ef216, ef250, ef294, ef303,
  ef305, ef410, ef422, ef457. All nine that section 3's primitive-level sweep named are among them; the
  other six are separated only by drawing every frame. None renders into the target.
- **The deep rolls.** Those 15 were rendered under rolls 4 to 15 as well (`deep_rolls.py --run`), 16
  rolls in all. The other 357 were not rolled further.

| | Read rows | CLUT rows |
|---|---|---|
| the old tables (one roll, old request) | 2,598 | 3,417 |
| roll 0 alone, fixed request | 2,596 | 3,419 |
| the union of rolls 0 to 3 | 2,601 | 3,430 |
| the union with the open containers at 16 rolls: **the tables** | **2,603** | **3,432** |
| rows only ONE roll saw, over rolls 0 to 3 | 3 | 6 |
| rows only ONE roll saw, over all the rolls | 1 | 1 |
| rows not on every roll of their container | 11 | 31 |
| rows roll 0 lacks (their counts are a later roll's) | 7 | 13 |

- **No row of the old tables is lost.** Old tables against the union (`recensus_diff.py tables`):
  `_READ_ROWS` 0 gone and 5 new, `_READ_CLUT_ROWS` 0 gone and 15 new. The two read rows and six CLUT
  rows the one-roll regeneration dropped (section 4) are each read under other rolls, ef294's
  `x512_y384` at 4bpp under 15 of 16.
- **The five new read rows:** ef052 `x448_y256` at 8bpp (14 of 16 rolls) and `x448_y384` at 8bpp (7 of
  16, none of them a corpus-wide roll); ef303 `x448_y256` at 4bpp (rolls 3 and 11); ef305 `x576_y384` at
  8bpp (11 of 16); ef457 `x640_y384` at 8bpp (roll 5 alone, one frame).
- **Before and after the deep rolls.** The three read rows only one of rolls 0 to 3 saw were all roll
  3's (ef052 `x512_y384` at 8bpp, ef303 `x448_y256` at 4bpp, ef305 `x576_y384` at 8bpp); over 16 rolls
  they are on 10, 2 and 11. The deep rolls also found two read rows no corpus-wide roll had, and one of
  those (ef457's) is the row that is still on one roll only.
- **It is a sample, and the record says where it is thin.** Sixteen rolls on the open fifteen still end
  with a read one roll saw, so more rolls would find more. A container the four corpus-wide rolls agreed
  on was never deepened: ef072 and ef311 show a read on all four rolls here that one roll under the old
  request did not have. The kit's text says so (`draw_census.CAVEAT`, `SUMMONS.md`, *The dice*).

The frame figures and the other tables are section 4's: they are roll 0's under the fixed request, and
the union changes none of them.

## 11. The check from the game

`cast_log_check.py`, gate C10 of `screen_gates.py`.

The archived probe logs (SCRATCH `repaint-w6b\capture-logs`, 16 logs) are casts made in the game, from
generator states no headless run started from. A MESH row says a mesh key was drawn: its texture page,
depth and CLUT. Where a log carries UVR rows the key also has a u,v bound. The check holds every read a
log shows on the scenery surface against the tables at the grain the log has: a draw-census row at that
depth through that CLUT somewhere in the key's bound (on its page where the log has no bound), or, for a
15bpp read, a render-target route.

Against the union: **16 logs, 34 casts of 9 censused effects (ef038, ef179, ef211, ef226, ef227, ef251,
ef407, ef424, ef446); 559 reads on the scenery surface; 536 in the draw census, 23 routed 15bpp, 0
missing.** 24 more reads are at page grain on a page whose origin lies left of the surface (an 8bpp
page there spans a creature column and the first scenery column): a row that names only the key cannot
say which it read, so they are counted and not scored. The falsifier: with ef179's most-read CLUT withheld from
the table, the check names the read.

What this does and does not show. It can fail, and it holds the tables to the game wherever the game
has been logged. It has not yet been given a cast whose roll matters: none of the nine logged effects is
one of the fifteen open containers, and the old tables pass it with the same figures. A probe log of any
open container (ef294 is the one with a refusal resting on it) would be that test.

That test was run the same day: section 11a. The figures above are the check as it stood before it.

## 11a. The cast of an open container: ef294, in the game (2026-11-29)

`open_container_cast.py`. Nine casts of ef294 (Boomerang) in two launches, both logs archived, both held
to the tables.

**Result. No read is missing, and the roll is real in the game.** Every read the nine casts show is in
the union's tables. The read ef294's `cell.s0.x512_y384` refusal rests on (4bpp, CLUT (128,244)) was
made by all eight casts that were not the first effect of their launch, and not by the one that was.
That one cast shows exactly roll 0's rows, with roll 0's frame counts.

### The route, and why a plain bench row would not do

The probe writes MESH and UVR rows (a draw's page, depth, CLUT and u,v bound) only on the live path
(`CAST-BATTERY.md`). An effect is played live when its `LoadSFX` is given the camera. A summon's stock
player sequence says `UseCamera=True`. **None of the fifteen open containers' does.** Each has a
`LoadSFX` with the argument left out (ef003, ef052, ef250 and ef422 have a second one that says
`UseCamera=False`), and where it is left out the engine decides by Battle Speed
(`UnifiedBattleSequencer`, the `LoadSFX` case): live below 3, pre-recorded at this install's 5. A
pre-recorded effect logs PRIM rows only, which name no page and no CLUT. So a row with `vfx1 = 294`
would have given the check nothing.

The bench row `"Stock Boomerang"` (`rung8.field.toml`, id 208, 2 MP) therefore points at a private effect
folder, ef263, one of the 24 ids stock ships no folder for. It holds one file: ef294's stock
`PlayerSequence.seq` with ` ; UseCamera=True` added to its one `LoadSFX` line. `open_container_cast.py
stage` derives it from the install at stage time and `revert` removes it; no sequence text is in the
repository. Nothing of ef294 is overridden. The folder id is only the path of the player sequence, and
`LoadSFX: SFX=Boomerang` loads the stock container and the stock `Sequence.seq` by the resolved id. What
the wrapper asks for is what a default-speed game does with the stock file. The scenario refuses when
ef294 has an override in any mod folder or the staged file is not the derived one.

### The casts

Bench 30301, scene 67, Steiniv casting on one Goblin, each cast its own battle.

| Launch | Log (`repaint-w6b\capture-logs`) | The launch, in the order it played |
|---|---|---|
| A | `sfxmeshprobe.open-container-ef294.2026-11-29.log` | ef074, **A1**, **A2**, ef074, ef074, **A3**, **A4**, ef320, **A5**, ef074, **A6** |
| B | `sfxmeshprobe.open-container-ef294-first.2026-11-29.log` | **B1**, ef329, ef353, **B2**, **B3**, ef074 |

The other effects are the enemy's (ef074 is Goblin Punch), each pre-recorded. Who acts first is the
battle's: in launch A a Goblin Punch ran before the first cast, so none of A's six is a fresh-process
roll. Launch B is the
third of three short launches made for a cast that is (`OPEN_CAST_FIRST=1`): the first two were stopped
after one cast because an enemy's effect had run first, and nothing of them is archived.

Every cast drew frames 91 to 116, the headless run's own span, at offset 0 (`cast_battery_score.py`).

**The four rows of ef294 that are not on every roll, per cast.** A figure is the number of frames on
which a mesh at that depth through that CLUT had a bound reaching the cell; a dash is no such mesh on any
frame.

| Row | Census rolls | A1 | A2 | A3 | A4 | A5 | A6 | B1, first of its launch | B2 | B3 |
|---|---|---|---|---|---|---|---|---|---|---|
| `x512_y384` 4bpp CLUT (128,244) | 15 of 16, not roll 0 | 12 | 12 | 12 | 12 | 12 | 12 | **-** | 11 | 12 |
| `x576_y384` 4bpp CLUT (144,244) | 13 of 16 (not 1, 2, 8) | 12 | 12 | 12 | 12 | 12 | **-** | 12 | 11 | 12 |
| `x640_y256` 4bpp CLUT (176,244) | 15 of 16 (not 8) | 11 | 10 | 8 | 13 | 8 | 14 | 12 | 12 | 13 |
| `x640_y384` 4bpp CLUT (176,244) | 15 of 16 (not 8) | 11 | 10 | 8 | 13 | 8 | 14 | 12 | 12 | 13 |

The six rows that are on every roll were made by every cast. No cast has a bound in a scenery cell the
table has no row for at that depth and CLUT. (B2's log holds 25 of the cast's 26 frames, so its counts
sit one low.)

- **The refusal's read is the game's.** `x512_y384` at 4bpp through CLUT (128,244): 8 of the 8 casts
  that followed another effect, on 12 frames (the table's figure) on seven of them and 11 on B2.
- **A fresh process in the game is roll 0.** B1 lacks the one row roll 0 lacks and has the other nine.
  Its texture keys are the fresh headless run's, 7 and 7 with none on one side only. Its frames per read
  row are 18, 24, none, 12, 15, 15, 10, 10: the table's figures, which are roll 0's, on every row. No
  other cast matches them (A1: 18, 24, 12, 12, 14, 14, 15, 15).
- **A row comes and goes between casts of one launch.** A6 did not read `x576_y384`, which A1 to A5 did.
  The headless rolls 1, 2 and 8 lack the same row.

### The check

`cast_log_check.py`, both logs in: **18 logs, 43 casts of 10 censused effects; 620 reads on the scenery
surface; 597 in the draw census, 23 routed 15bpp, 0 missing** (24 straddling, not scored). The two new
logs are 41 of 41 and 20 of 20.

It has now been given casts whose roll matters, and it can tell. `cast_log_check.roll_falsifier` holds a
log's casts to the rows ONE roll of the census read:

| The table from | Reads named missing, launch A | Launch B |
|---|---|---|
| roll 0 alone, the fresh process (section 8's option A) | 6, one on every cast | 2 (B2 and B3; none on B1) |
| roll 1 alone, or roll 2 alone | 5 (A1 to A5) | 3 |
| roll 8 alone | 11 | 6 |
| any one of the other twelve rolls | 0 | 0 |
| the union | 0 | 0 |

So the one-roll regeneration would have failed the game on eight of these nine casts, and would have
licensed `cell.s0.x512_y384` against a read every cast but the first of a launch makes.

### What this does not show

- One container of the fifteen, nine casts, two launches, one scene, one caster. The other fourteen are
  as unlogged as before, and a tenth cast could still make a read no roll did.
- The live path only. At Battle Speed 3 and up stock pre-records these effects, and that path logs no
  read. The plugin is handed the same program and the same request either way; what it reads there is
  not observed.
- The grain is section 11's: a bound, not a fragment.
- "A fresh process is roll 0" rests on one cast of one effect, at the grain of rows and frame counts.
  The primitive stream itself matches the headless one on 2 of 26 frames on every cast, B1 included: the
  battle's camera and actors are not the headless stage's.

### Pins and resting state

`screen_gates.py` C10: `PIN_GAME` (16, 34, 9, 559, 536, 23, 24) became **(18, 43, 10, 620, 597, 23, 24)**.
New: `GAME_OPEN` / `GAME_OPEN_LOGS` (the logs hold casts of exactly one open container), `PIN_GAME_ROLLS`
(the table above, per log) and `GAME_FIRST` (B1 held to roll 0's rows shows nothing missing). Broken on
purpose, each fails: naming B2 the first-of-launch cast, and the old `PIN_GAME`.

The bench was deployed to slot 30301 for the casts and reverted after them, and the wrapper folder
removed: against a manifest of `FF9CustomMap` taken before the deploy (2,535 files), none gone, none
new, none changed, and `Memoria.ini` the same. To cast again: `py open_container_cast.py stage`, deploy
`rung8.field.toml` with `--id 30301`, relaunch, and revert both after.

## 12. What an author sees move (today's tables to the union)

The author-facing surface of all 372 containers, dumped under the tables as shipped (`surface-old.json`)
and under the union (`surface-union.json`), then compared (`recensus_diff.py surface-diff`, SCRATCH
`recensus-diff\surface-diff-union.json` and `.txt`).

**Nothing moves on the default edit surface.** 289 pages before and after. No page, depth, palette,
refusal, drawn-conflict flag, bound reading, render-target verdict or remedy, scroll-blit or refresh
verdict changes. ef294 `cell.s0.x512_y384` keeps its drawn-conflict refusal.

With the drawn-depth key (`acknowledge_drawn_depth`: 1,954 pages before, 1,957 after) nine containers
change:

| Container, page | Today | With the union | The read |
|---|---|---|---|
| ef052 `cell.s0.x448_y256` | not handed out (`depth-unknown`, no draw read it) | **handed out at 8bpp**, CLUT (0,245) | 14 of 16 rolls; roll 0 lacks it |
| ef052 `cell.s0.x448_y384` | not handed out | **handed out at 8bpp**, CLUT (0,245) | 7 of 16; found by the deep rolls |
| ef305 `cell.s0.x576_y384` | not handed out | **handed out at 8bpp**, CLUT (0,243) | 11 of 16 |
| ef457 `cell.s0.x640_y384` | not handed out | **handed out at 8bpp**, CLUT (0,245) | 1 of 16 (roll 5), one frame |
| ef303 `cell.s0.x448_y256` | handed out at 8bpp | **refused**: read at two depths (4, 8) | at 4bpp on 2 of 16 (rolls 3 and 11) |
| ef072 `cell.s0.x448_y256` | palette `pal.s0.x64_y244` | palette `pal.s0.x32_y244` | CLUT (32,244) on all 4 rolls; the old-request roll lacked it |
| ef215 `cell.s0.x512_y256` | palette `pal.s0.x0_y247` | palette `pal.s0.x0_y246` | (0,246) on 8 of 16, (0,247) on 5 |
| ef311, four cells | palette `pal.s0.x96_y244` | palette `pal.s0.x80_y244` | CLUT (80,244) on all 4 rolls; the old-request roll lacked it |
| ef457 `cell.s0.x704_y384` | palette `pal.s0.x16_y244` | palette `pal.s0.x0_y244` | (0,244) on 14 of 16, (16,244) on 9 |
| ef066 `cell.s0.x512_y256` | one CLUT | (0,247) added as a read-only alternate | 13 of 16 |
| ef410 `cell.s0.x512_y384` | one CLUT | (0,246) added as a read-only alternate | 7 of 16 |

The palette rows are the kit handing a drawn page out in the lowest-addressed CLUT its draws used, now
taken over more rolls; the palette it used before is kept as an alternate on each. The first five rows
are the union doing what it was chosen for. Four pages gain a measured depth because some roll reads
them, and one loses its licence because two rolls read it at a second depth. All five sit behind the
key, so each is still the author's word against a named read, and each message now says how many rolls
the read was on. ef457 `cell.s0.x640_y384` is the thinnest: one frame of one roll in sixteen.

ef085, ef086 and ef422 gain CLUT rows too (section 10) and no page of theirs moves: the pages were
already read at two depths, or already listed the CLUT.

The wording that quotes a measured number changes on 1,246 pages' evidence sentence with the key (145
of them on the default surface) and on 38 render-route sentences (22 on the default surface): fragment
counts and frame numbers, which is the re-numbering.

## 13. The pins that moved

Every gate was run against the union's tables. `render_target_gates.py` 6 / 6, `scroll_blit_gates.py`
8 / 8 and `drawn_gates.py` 6 / 6 pass with **no pin moved**. `screen_gates.py` moved these:

| Pin | Old | New | Why |
|---|---|---|---|
| `PIN_ROWS` | (2598, 3417) | (2603, 3432) | five read rows and fifteen CLUT rows some roll read (section 10); none gone |
| `PIN_UNCHARGED`, bytes no container upload supplied | 573,556,309 | 54,064,494 | the channel's burst read the caster's own textures: 519 M fragments, gone with the fixed request |
| `PIN_UNCHARGED`, charged to every page holding the same bytes | 199,204,812 | 200,955,192 | roll 0 under the fixed request: the effect meets the generator at another phase, so particles land elsewhere |
| `PIN_UNCHARGED`, container bytes outside any one page | 81,203,770 | 81,203,135 | the same |
| `PIN_REFUSED`, depth-unknown read at no depth | 386 | 382 | ef052 `x448_y256` and `x448_y384`, ef305 `x576_y384`, ef457 `x640_y384` are now read |
| `PIN_REFUSED`, depth-unknown read at one depth | 1665 | 1668 | those four in, ef303 `x448_y256` out |
| `PIN_REFUSED`, depth-unknown read at two depths | 214 | 215 | ef303 `x448_y256`: 8bpp, and 4bpp on rolls 3 and 11 |
| `PIN_REACH` | (1665, 329, 8bpp 944) | (1668, 329, 8bpp 947) | the same five pages |
| `PIN_BURST`, `BURST_LAST`, `LAST_READ` | `[(389, 'cell.s0.x448_y256', 'page')]` | removed | there is no burst; three surface cells are last read by f45 for their own reasons |
| `PIN_CHANNEL_OLD` (new, replaces the burst check) | | 278 | the containers that read the channel's cells (`x832_y256@4`, `x832_y384@4`) by frame 5: 278 in the old census, 0 in every roll of the new. It pins which generation is on disk |
| `PIN_OPEN` (new) | | 15 | the open containers (section 10) |
| `PIN_ONE_ROLL` (new) | | wide (3, 6), all (1, 1) | read and CLUT rows only one roll saw, before the deep rolls and after |
| `PIN_GAME` (new, gate C10) | | (16, 34, 9, 559, 536, 23, 24) | section 11's counts; (18, 43, 10, 620, 597, 23, 24) since section 11a |

`PIN_PAGES` and `PIN_PAGES_ELSEWHERE` did not move: the one-roll dry run would have moved both
(section 6), and the union keeps ef294's row. New checks with no pin: every corpus-wide roll covers the
corpus with 0 errors, the deep rolls hold exactly the open containers, the kit's `DEEP` set is the
re-derived one, and the uploads are the same under every roll (C2).

Outside the gates:

| Where | Old | New | Why |
|---|---|---|---|
| kit test `test_summon_render_target.py`, ef446 | "target exists from f60" | f41 | 19 frames sooner |
| `scroll_blit.EF407_EXECUTED` and the module text | frames 85-211 | 66-192 | 19 sooner (HX5 already said so) |
| `scroll_blit.H_EXECUTED` | ef509 76-196, ef226 321-473 | ef509 57-177, ef226 unchanged | ef509 waited on the channel; ef226 never did |
| `render_target.DRAWN_CAVEAT`, `draw_census` text, `SUMMONS.md` | "with its opening caster burst" | gone; a player's cast, over rolls | there is no burst |
| `render_target.FRAMES_NOTE` (new), on every route sentence | | "frames are a player's cast; an enemy's cast of the same effect runs about 9 sooner" | section 7 |
| `draw_census` rows | 10 and 8 columns | 11 and 9: the roll mask | section 10 |

**The pre-run gates.** They render through the host and take their frame windows from the census, so
they are the ones that print frame figures. Against the union: ef383 `cell.s0.x448_y256`, painted with
the key, changes 36 of 36 frames (C6); ef150's largest target feeder changes 40 of 92, through the target
only (D5); the two staged casts rebuild to the same bytes and run as before (C8, C9: Leviathan's drawn
page direct on 263 of 279 frames, Fenrir's conflict page a second picture on 55 of 367). These are the
figures `SUMMONS.md` quotes, and no pin of theirs moved. In between, while the host was the fixed one and
the gates still read the old censuses, D5's window sat 19 frames late and it changed 21 of 73.

**The tally on this branch.** `screen_gates.py` 10 / 10, `drawn_gates.py` 6 / 6,
`render_target_gates.py` 6 / 6, `scroll_blit_gates.py` 8 / 8, `hx_gates.py` 9 / 9, `rx_gates.py` 4 / 4.
Tests, each set in its own run: headless 65 passed; the kit's summon tests (19 files) 968 passed and 4
skipped (each of the four needs a live deployment and says so); the tier-w study tests 360 passed and 1
skipped. Every output is in SCRATCH `recensus-diff\union-gates`.

## 14. Evidence (SCRATCH `summon-format\headless`)

- the censuses: the folders in sections 1 and 9; the old ones beside them, as they were
- `recensus-diff\raw.json`, `raw.txt`: the two draw censuses, roll 0 of each
- `recensus-diff\tables.json`, `tables-union.txt`: the old tables against the union;
  `tables-rolls.json`, `tables-rolls.txt`: roll 0 against the union; `tables-roll0.json`: the old tables
  against roll 0 alone (section 4)
- `recensus-diff\rolls-seen.json`: which rolls saw each row
- `recensus-diff\surface-old.json`, `surface-union.json`, `surface-diff-union.json`, `.txt`: section 12;
  `surface-new.json`, `surface-diff.json`, `.txt` and `dryrun\kit-tables-one-roll.patch`: the one-roll dry
  run of sections 5 and 6
- `recensus-diff\game-check-old-tables.json`: section 11's check against the tables before the union
- section 11a: the two logs in `repaint-w6b\capture-logs`;
  `recensus-diff\game-check-open-container-2026-11-29.json` (the check with both in);
  `repaint-w6b\open-container-cast\rows-2026-11-29.json` and `rows-first-2026-11-29.json` (each cast's
  rows and the launches' order); the headless scores in
  `cast-battery\skip-channel\2026-11-29-open-container` and `...-open-container-first`
- `recensus-diff\union-gates\`: every gate's output against the union, and the three test runs
- `raster\rolls.log`, `raster\deep-rolls.log`: the rolls as they ran
- `seed-probe\calibrate`, `sweep`, `sweep-old-request`, `sweep-draw`, `sweep-draw-old-request`,
  `corpus\corpus.json`
