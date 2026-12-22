#!/usr/bin/env bash
# s179 ROUND SA -- THE REGRESSION SET, on the s179 build with the guest menu ACT: every s168 round-GM leg (studies/field-coop/s168/
# round_gm_new.sh's solo, T2 and duo legs, each AS IT IS) re-run on s179 -- no s168 row is weakened: each is re-keyed BY STAGE in its
# scenario (S168-P0's keys and levers, GM0-PROOF's guest menu tallies, GM0-REFUSE-A1 / -A2's forward -- CR-1), never dropped.
# THE s168 SOURCE, SET EXPLICITLY ON EVERY s168 LEG: FF9_S168_CLONE=$S168_SRC (ROUND_SA_S168_CLONE, else the caller's FF9_S168_CLONE). It is
# REQUIRED -- the shared clone carries s179 now, so round GM's default would hand every s168 judge s179's sources -- and one that names an
# s179 source (the s179 tag in its NetSyncGuestMenu.cs) is refused. FF9_S179_CLONE rides every leg too (the stage-179 judges' tallies).
# GM0-QUIT-EXIT runs LAST (destructive: the process exits). The round-B / round-A / diorama legs of round_gm_regress.sh are not repeated:
# s179 touches neither the world walk nor the diorama (its proof lines must equal s178's: the proof block below says so).
#   ROUND_SA_S168_CLONE=<an s168 Assembly-CSharp> bash studies/field-coop/s179/round_sa_regress.sh
ROUND_SA_KIND=regress
. "$(dirname "$0")/round_sa_lib.sh"
S168_SRC="${ROUND_SA_S168_CLONE:-${FF9_S168_CLONE:-}}"
if [ "$PLAN" = 1 ]; then
  S168_SRC="${S168_SRC:-<ROUND_SA_S168_CLONE>}"
else
  [ -n "$S168_SRC" ] || refuse "no s168 source: set ROUND_SA_S168_CLONE to an s168 Assembly-CSharp (the shared clone carries s179 now)"
  FF9_S168_CLONE="$S168_SRC" $GUARD sources >>"$SUMMARY" 2>&1 || refuse "ROUND_SA_S168_CLONE=$S168_SRC names an s179 source"
fi
preflight new t2 duo
ENV168="FF9_S168_CLONE=$S168_SRC FF9_S179_CLONE=$FF9_S179_CLONE"
solo() {   # solo <leg>: one s168 solo leg (the world leg on 6603)
  local f=$GM_FIELD
  [ "$1" = "world" ] && f=$FARSHORE
  leg "s168 solo $1" solo "reg_solo_$1.log" -- env $ENV168 COOP_GM_LEG=$1 $SOLO s179-reg-gm-$1 -- py tools/play.py $SC/coop_guest_menu.py --field $f
}
duo() {    # duo <leg>
  leg "s168 duo $1" duo "reg_duo_$1.log" -- env $ENV168 COOP_GMD_LEG=$1 $DUO $SC/coop_guest_menu_duo.py
}
t2() {     # t2 <leg>
  leg "s168 T2 $1" t2 "reg_t2_$1.log" -- env $ENV168 COOP_GMT_LEG=$1 py tools/play.py $SC/coop_guest_menu_duo.py
}

for l in proof seat refuse deep why witness door held master diorama release close quit cfg; do
  solo $l
done
t2 hole
for l in key leave door out rejoin ramp rampquit cut title scene chest stall caps dialog hudstrip; do
  duo $l
done
solo world
duo world
t2 older166
t2 older167
solo quitexit
proof_report new
say "== all done (REGRESSION). Next: the owner's two-PC look (TWO-PC-CHECKS-S173.md Part C, with an s179 package)"
