#!/usr/bin/env bash
# s179 ROUND SA -- LEVER, on the s179 build: each calibration lever ALONE (one change per test by lever). COOP_CALIBRATE=1 + the leg +
# its lever: exactly the leg's LEVER_PREDICTED red, each red row MEASURING its lever's shape -- the CAL row of every launch is the verdict.
#   S (coop_guest_menu_sa.py COOP_SA_LEVER): loop applyoff; inv check:{known,learned,capacity,allowed,shape}; trip nocheck; hold nodrop;
#     linkdown nostale
#   H: apply applyoff; invh check:{known,learned,capacity,allowed,shape}
#   D (coop_guest_menu_sa_duo.py COOP_SAD_LEVER, ANY-ROLE ops only): apply applyoff (the host's `apply off`); cut closeold (the guest's
#     `close old`)
#   CR-1 (coop_guest_menu.py's s179-only `applyoff` on the s168 refuse leg): GM0-REFUSE-A1 / -A2 keep the s168 refusal shape
# The legs with no lever (S proof / viewonly; D stale / slot / redraw) have nothing to calibrate here: their way to fail is the stand-in's
# fault, offline (tests/test_coop_guest_menu_sa_bench.py, tests/test_coop_guest_menu_sa_duo.py).
#   bash studies/field-coop/s179/round_sa_lever.sh
ROUND_SA_KIND=lever
. "$(dirname "$0")/round_sa_lib.sh"
preflight new duo h
CHECKS="check:known check:learned check:capacity check:allowed check:shape"

sa_solo LEVER loop COOP_CALIBRATE=1 COOP_SA_LEVER=applyoff
for v in $CHECKS; do
  sa_solo LEVER inv COOP_CALIBRATE=1 COOP_SA_LEVER=$v
done
sa_solo LEVER trip COOP_CALIBRATE=1 COOP_SA_LEVER=nocheck
sa_solo LEVER hold COOP_CALIBRATE=1 COOP_SA_LEVER=nodrop
sa_solo LEVER linkdown COOP_CALIBRATE=1 COOP_SA_LEVER=nostale
sa_h LEVER apply COOP_CALIBRATE=1 COOP_SA_LEVER=applyoff
for v in $CHECKS; do
  sa_h LEVER invh COOP_CALIBRATE=1 COOP_SA_LEVER=$v
done
sa_duo LEVER apply COOP_CALIBRATE=1 COOP_SAD_LEVER=applyoff
sa_duo LEVER cut COOP_CALIBRATE=1 COOP_SAD_LEVER=closeold
leg "LEVER solo refuse applyoff (CR-1)" solo lever_solo_refuse_applyoff.log -- env COOP_CALIBRATE=1 COOP_GM_LEG=refuse \
    COOP_GM_LEVER=applyoff $SOLO s179-sa-lever-refuse-applyoff -- py tools/play.py $SC/coop_guest_menu.py --field $GM_FIELD
proof_report new
say "== all done (LEVER). Next: round_sa_regress.sh"
