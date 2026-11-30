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
