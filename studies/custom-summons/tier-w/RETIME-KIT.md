# The kit retime — `summon-retime`

Record of promoting the W3 retime into the kit. Written as the work goes; this first section is a
prediction committed before the runs it predicts finished.

## 1. Registered prediction: Ark's clean lengths (2026-11-30)

**What was measured before this was written.** `retime_kit_headless.py` ran Ark (ef381) `c3` state 4
on the game's effect engine outside the game, dice pinned, at five lengths. At +24 and +48 the
retimed run equals the stock run N frames later on every recorded column from the phase's end to
the end of the effect. At -6, +7 and +12 it does not, and the difference is the same small thing
each time: the primitive count differs by exactly 1 on 19 or 20 frames, between stock frames 709
and 782, and nowhere else. The creature's root, the view matrix and the projection distance match
on every frame.

The spacing of those frames depends on the length:

| N | N mod 8 | gaps between differing frames |
|---|---|---|
| -6 | 2 | 2, 6 |
| +7 | 7 | 1, 7 |
| +12 | 4 | 4 |
| +24 | 0 | clean |
| +48 | 0 | clean |

That is what an emitter firing once every 8 frames looks like when its phase is moved by N mod 8:
two frames in each period of 8 disagree, one where the stock run fires and one where the retimed
run does.

**The prediction.** Ark's phase is clean exactly when N is a multiple of 8. Four runs are queued
and had not finished when this was committed:

| N | predicted |
|---|---|
| -12 | NOT clean, primitive count off by 1, gaps of 4, inside stock frames 709 to 782 |
| +36 | NOT clean, the same |
| +72 | clean |
| +96 | clean |

**Bahamut's entrance (ef227 `c0` state 0)** is clean at every length run so far (-18 to +96, 18
lengths). An earlier reading called +7 not clean. That reading was wrong and is kept here so it is
not cited: the board compared the creature's root translation on frames where the creature has
already left (the bone block holds recycled memory there, values near 2,000,000,000, which differ
between two runs for reasons that are not choreography). The board now compares the root only where
the host's own creature test says it is a pose, and +7 is clean.

**Bahamut's `c0` state 2** is not clean at any length run (-6, +7, +12, +24, +48): the creature keeps
moving for the added ticks and ends 384 units per tick off its path until the next program takes
over. That is a real motion, not a cycle, and no choice of length fixes it.

### 1.1 Result (2026-11-30, the same afternoon)

| N | predicted | measured |
|---|---|---|
| -12 | NOT clean, primitives off by 1, gaps of 4, stock frames 709 to 782 | NOT clean. Primitives off on 20 frames, stock frames 708 to 781. **Also stock frame 708, the first after the phase: the view matrix differs, and the primitive count by 10.** The prediction did not say that |
| +36 | NOT clean, the same | NOT clean: primitives off by 1 on 19 frames, gaps of 4, stock frames 709 to 781. As predicted |
| +72 | clean | clean |
| +96 | clean | clean |

All four verdicts held. The detail held at +36 and not at -12, where one more frame differs, at the
boundary itself. Every other shortening run so far (-6 on Ark; -6, -12, -18 on Bahamut's entrance)
left that frame alone.

### 1.2 Second registered prediction: does a shortened multiple of 8 stay clean on Ark?

If the rule is only the 8-frame emitter, Ark is clean at -8 and -16. If shortening by 12 disturbed
the boundary frame for a reason of its own, -8 and -16 may show the same one-frame difference at
stock frame 708. Predicted, before the runs: **-8 and -16 are clean** (the rule stands as written).

**Result.** -8 clean, as predicted. **-16 NOT clean: the prediction failed.** Shortened by 16, the
phase has 9 of its 25 ticks left. After it, the camera, the view matrix and the creature's root
match stock on every frame, but the primitive count differs on 129 of 1,039 frames, from stock frame
728 to 1325, by up to 22 (the totals over those frames: 255,399 stock, 255,760 retimed). The phase
spawns less when it is that short, and the difference surfaces 600 frames later.

**What the rule became.** The kit's record applies a row's rule only between the shortest and the
longest clean length that was actually run. Ark: a multiple of 8, from -8 to +96. Bahamut's
entrance: any length, from -18 to +96. Outside that span a length is not clean until someone runs
it, and `plan` says so.

## 2. Registered prediction: the cast of a kit-built retime (2026-11-30)

**What is cast.** Bahamut's entrance (ef227 `c0` state 0) shortened by 12 ticks: 70 ticks become 58.
Built by `ff9mapkit summon-retime` from a scaffolded spec with `ticks = -12` (container sha256
`87e76b0a3891…`, 23 bytes from stock; one `Wait:` line of `Sequence.seq`, `Time=56 -> 44`). This
container is not the one cast on 2026-07-26: that was +48. It is the first shortened retime of any
summon to be cast.

**The stock control is not cast again.** The cast battery's stock Bahamut log of 2026-11-28
(`repaint-w6b/capture-logs/sfxmeshprobe.cast-battery-set1.2026-11-28.log`) was held to the engine's
stock run first: the projection distance H agrees on all 475 logged frames from f58 to f552
(`retime_kit_cast_score.py`, K1).

**The prediction is the engine's** (`retime-kit/ef227_c0_s0_-12/retimed.pinned.frames.csv`, made
before the launch):

| | stock (logged) | predicted for the cast |
|---|---|---|
| H changes to 256 | f58 | f58 (before the phase: unmoved) |
| H changes to 415 | f153 | **f141** |
| H changes to 512 | f302 | **f290** |
| H changes to 490 | f529 | **f517** |
| the effect's last frame | f561 | f549 |

Scored by `retime_kit_cast_score.py` K2-K4: the cast's H on every logged frame equals the engine's
retimed run; every H change after the cut lands 12 frames earlier and none before it moves; and
the cast's log disagrees with the stock run, so the scorer could have failed.

**Not predicted, and not judged here.** Whether the shorter entrance looks right, and whether the
sounds and the damage number land with it (they come from the text sequence, which the engine run
does not have). Those are the frames, and the owner's.

## 3. What was built

`ff9mapkit summon-retime`, the third in-place verb, on the ladder `summon-reskin` and `summon-rescore`
already use: `clocks`, `scaffold`, `plan`, `build`, `verify`, `deploy`, `revert`. A spec names the
effect, the program image, the state and a length in ticks. Everything else is derived, and what
`scaffold` writes under `[retime.expect]` is guards.

| kit module | what it is | where it came from |
|---|---|---|
| `summons/mips.py` | the reachability-driven MIPS reader for a program image | `tier-r/tier_r_disasm.py`, 42 of its 69 top-level names |
| `summons/mips_annot.py` | function segmentation | `tier-r/tier_r_annot.py`, 12 names |
| `summons/phases.py` | the state machine: phases, thresholds, the guard instruction | `tier-r/summon_inspect.py` |
| `summons/retime_program.py` | one phase's clock constants, RETUNE or KEEP per reciprocal, refusals by name | `tier-w/retime_derive.py`, plus the arithmetic it took from `w3_program_edits.py` and `w3_clock_emu.py` |
| `summons/retime.py` | the lane | sections (0) to (8b) from `tier-w/retime.py`; section (K) new |

The first four are carried by dependency closure: each kept definition is the study's own text.
The study's 199 KB host-call dictionary stayed behind, because the derivation reads the same sites
with it and without it on all 85 clock-guarded phases (measured before the carry). What section (K)
adds: a target named by machine and state instead of hand-recorded offsets; every shot that
straddles the cut instead of one; the shared-block refusal; the run-time camera op and the unread
program as named refusals with acknowledgements; the text clock for any effect; the self-check; one
ledger for the two overrides; the engine record.

**One defect found while testing, fixed.** On a shortening the text clock counted a later `Wait` as
moved by its NEW start against the anchor's STOCK end, so the `Wait` right after the anchor was
never counted, and with only one such `Wait` the outer-text gate failed. The study's
`build_text_edit` has the same test and was only ever run at +48. Not edited there: the study file
is the record of the cast-proven build.

## 4. The evidence

| board | what it holds | result |
|---|---|---|
| `retime_kit_parity.py` | the carried reader against the study's: 385 program images, 85 phases at four lengths, Bahamut's W3 edit set | 4 of 4 |
| `retime_corpus_check.py` | `summon-retime` over all 372 stock effects: `clocks` never raises, every RETIMABLE phase scaffolds to the identity, builds at every clean length on record, refuses a withheld acknowledgement and an off-rule length | see section 6 |
| `retime_kit_headless.py` | every phase the bytes pass, run on the effect engine with the dice pinned, against the kit's record | 28 of 28 runs agree with the record; more since (section 1) |
| `ff9mapkit/tests/test_summon_retime.py` | the lane on synthetic containers, the CLI end to end, and three install-gated checks on Bahamut | 130 passed |

The kit builds Bahamut's +48 from a four-line spec with sha256 `692ec8cb…`, the container cast on
2026-07-26, and the same text override. Its build with the program edit left out is the W3
mis-retime, byte for byte.

**How the engine record came to exist.** The first version of the lane had no engine record. Its
self-check passed three phases. The headless board, written to show those three were sound, showed
one was not: Bahamut's `c0` state 2. Its creature moves at a per-tick rate the phase does not
normalise, so the added ticks carry it 384 units a tick off its path, and nothing in the bytes marks
that. The byte-level gates are a regression harness; the engine run is the closest thing to a cast
that can be made without the owner.

**How the dice were found.** The first headless comparison did not pin the random generator. Two
of the three phases then looked broken in the primitive count everywhere after the phase, because a
longer phase draws more random numbers and every later particle moves. Resetting the generator's
state word before every frame (`SEED_RVA`, `seed_probe.py`'s address) removed that noise without
touching the program.
