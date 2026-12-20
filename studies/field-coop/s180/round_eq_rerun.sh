#!/usr/bin/env bash
# s180 bench: re-run ONLY the legs the first NEW/LEVER pass left red, after the instrument fixes (no engine change; the same s180 DLL).
# BENCH.md "NEW/LEVER round 2". Same lib, same guards; ROUND_EQ_PLAN=1 prints the plan.
# Narrow it: ROUND_EQ_RERUN_S="<solo legs>" ROUND_EQ_RERUN_D="<duo legs>" (empty = none) ROUND_EQ_RERUN_LEVER=0 (skip the lever legs).
ROUND_EQ_KIND=rerun
. "$(dirname "$0")/round_eq_lib.sh"
preflight new duo h
CHECKS="check:owned check:wearable check:weapon check:room"
for l in ${ROUND_EQ_RERUN_S-loop swap opt ability paths hold wait inv trip moon}; do
  eq_solo NEW $l
done
for l in ${ROUND_EQ_RERUN_D-apply cut abilstale}; do
  eq_duo NEW $l
done
if [ "${ROUND_EQ_RERUN_LEVER-1}" = 1 ]; then
eq_solo LEVER loop COOP_CALIBRATE=1 COOP_EQ_LEVER=applyoffeq
for v in $CHECKS; do
  eq_solo LEVER inv COOP_CALIBRATE=1 COOP_EQ_LEVER=$v
done
eq_solo LEVER trip COOP_CALIBRATE=1 COOP_EQ_LEVER=nocheck
for v in $CHECKS; do
  eq_h LEVER invh COOP_CALIBRATE=1 COOP_EQ_LEVER=$v
done
eq_duo LEVER apply COOP_CALIBRATE=1 COOP_EQD_LEVER=applyoffeq
eq_duo LEVER cut COOP_CALIBRATE=1 COOP_EQD_LEVER=closeold
fi
say "== all done (re-run)."
