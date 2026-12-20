#!/usr/bin/env bash
# s180 ROUND EQ -- LEVER, on the s180 build: each calibration lever ALONE (one change per test by lever). COOP_CALIBRATE=1 + the leg +
# its lever: exactly the leg's LEVER_PREDICTED red, each red row MEASURING its lever's shape -- the CAL row of every launch is the verdict.
#   S (coop_guest_menu_eq.py COOP_EQ_LEVER): loop applyoffeq; inv check:{owned,wearable,weapon,room}; trip nocheck; hold nodrop;
#     linkdown nostale
#   H: oldhost applyoffeq; invh check:{owned,wearable,weapon,room}
#   D (coop_guest_menu_eq_duo.py COOP_EQD_LEVER, ANY-ROLE ops only): apply applyoffeq (the host's `apply off eq`); cut closeold (the
#     guest's `close old`)
#   GM2-REGRESS (coop_guest_menu.py's s180-only `applyoffeq` on the s168 refuse and deep legs): GM0-REFUSE-E1 / -E2 / -E3 keep the s168
#     refusal shape under `apply off eq`
# The legs with no lever have nothing to calibrate here: their way to fail is the stand-in's fault, offline
# (tests/test_coop_guest_menu_eq_bench.py, tests/test_coop_guest_menu_eq_duo.py).
#   bash studies/field-coop/s180/round_eq_lever.sh
ROUND_EQ_KIND=lever
. "$(dirname "$0")/round_eq_lib.sh"
preflight new duo h
CHECKS="check:owned check:wearable check:weapon check:room"

eq_solo LEVER loop COOP_CALIBRATE=1 COOP_EQ_LEVER=applyoffeq
for v in $CHECKS; do
  eq_solo LEVER inv COOP_CALIBRATE=1 COOP_EQ_LEVER=$v
done
eq_solo LEVER trip COOP_CALIBRATE=1 COOP_EQ_LEVER=nocheck
eq_solo LEVER hold COOP_CALIBRATE=1 COOP_EQ_LEVER=nodrop
eq_solo LEVER linkdown COOP_CALIBRATE=1 COOP_EQ_LEVER=nostale
eq_h LEVER oldhost COOP_CALIBRATE=1 COOP_EQ_LEVER=applyoffeq
for v in $CHECKS; do
  eq_h LEVER invh COOP_CALIBRATE=1 COOP_EQ_LEVER=$v
done
eq_duo LEVER apply COOP_CALIBRATE=1 COOP_EQD_LEVER=applyoffeq
eq_duo LEVER cut COOP_CALIBRATE=1 COOP_EQD_LEVER=closeold
for l in refuse deep; do
  leg "LEVER solo $l applyoffeq (GM2-REGRESS)" solo lever_solo_${l}_applyoffeq.log -- env COOP_CALIBRATE=1 COOP_GM_LEG=$l \
      COOP_GM_LEVER=applyoffeq $SOLO s180-eq-lever-$l-applyoffeq -- py tools/play.py $SC/coop_guest_menu.py --field $GM_FIELD
done
proof_report new
say "== all done (LEVER). Next: round_eq_regress.sh"
