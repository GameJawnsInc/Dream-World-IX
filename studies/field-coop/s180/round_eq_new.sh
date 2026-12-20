#!/usr/bin/env bash
# s180 ROUND EQ -- NEW, on the s180 build (deployed after OLD): every GM2 leg once, one leg per launch, in the design's order -- the proof
# (GM2-PROOF / CODEC), HEAD's older policy, the loop and its echo on the selftest bench (E1, ONCE, Off, the hole, the bag re-seat), the swap,
# Optimize and its no-op, the Ability optimize, the three paths, stock's own Off refusals, the same-row snap-back, the hold and its late
# answer, the link down, ONE AT A TIME (wait), the per-kind lever, the crafted refusals (inv), the tripwire and its rollback (trip), the
# Moonstone; the host-crafted legs (oldhost, invh, busy: this machine the host); then the duo's D legs. Every row green is the verdict,
# but for the rows each scenario names unrun ("not reached" for an unset knob, "not run (configuration)" for GM2-HOSTLIST and a stand-in
# duo's cut). The stand-in legs (staterow wide capa viewonly) are never launched. GM2-REDRAW-HOST's and GM2-CASCADE's shots are READ by a
# person. Then round_eq_lever.sh, then round_eq_regress.sh.
#   bash studies/field-coop/s180/round_eq_new.sh            (ROUND_EQ_DLL=<sha16> pins the build under test)
ROUND_EQ_KIND=new
. "$(dirname "$0")/round_eq_lib.sh"
preflight new duo h

for l in $S_LEGS; do
  eq_solo NEW $l
done
for l in $H_LEGS; do
  eq_h NEW $l
done
for l in $D_LEGS; do
  eq_duo NEW $l
done
skip_leg "NEW solo staterow wide capa viewonly" "the stand-in legs: never an in-game launch (tests/test_coop_guest_menu_eq_bench.py)"
say "   GM2-HOSTLIST: not run (configuration) -- no harness lever suppresses the host's redraw; the two-PC sheet's row (Part D)"
say "   GM2-REDRAW-HOST / GM2-CASCADE: READ the shots (s180-redraw-before / -after, s180-cascade-equip / -ability)"
proof_report new
say "== all done (NEW). Next: round_eq_lever.sh (each lever alone), then round_eq_regress.sh, then the owner's two-PC look (Part D)"
