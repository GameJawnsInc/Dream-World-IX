#!/usr/bin/env bash
# s179 ROUND SA -- NEW, on the s179 build (deployed after OLD): every GM1 leg once, one leg per launch, in the design's order -- the proof
# (GM1-PROOF / CODEC / LANE / WIPE), the forward and its echo on the selftest bench (loop), the crafted refusals (inv), the tripwire (trip),
# the hold and its late answer (hold), the link down (linkdown) -- no view only on S (round_sa_lib.sh S_LEGS: the bench frame copies
# this install's sets; VIEWONLY's positive case is the proof's view.* rows, the duo's and the stand-in's); the host-crafted legs (apply, invh: this
# machine the host); then the duo's D legs (APPLY's guest half, PATHS, IMPACT, STALE, SLOT, REDRAW, CUT). Every row green is the verdict,
# but for the rows each scenario names unrun (the S bench's case-id knobs unset read "not reached", never a pass; the duo's configuration
# rows "not run (configuration)"). GM1-RESTART is the two-PC sheet's (TWO-PC-CHECKS-S173.md C3); GM1-REDRAW's shots are READ by a person.
# Then round_sa_lever.sh, then round_sa_regress.sh.
#   bash studies/field-coop/s179/round_sa_new.sh            (ROUND_SA_DLL=<sha16> pins the build under test)
ROUND_SA_KIND=new
. "$(dirname "$0")/round_sa_lib.sh"
preflight new duo h

for l in $S_LEGS; do
  sa_solo NEW $l
done
for l in $H_LEGS; do
  sa_h NEW $l
done
for l in $D_LEGS; do
  sa_duo NEW $l
done
say "   GM1-RESTART: the two-PC sheet (TWO-PC-CHECKS-S173.md C3) -- duo has no single-side relaunch"
say "   GM1-REDRAW: READ the two host shots (s179-redraw-before / -after) -- the row judges the mechanics, a person the pixels"
proof_report new
say "== all done (NEW). Next: round_sa_lever.sh (each lever alone), then round_sa_regress.sh, then the owner's two-PC look (Part C)"
