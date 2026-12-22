#!/usr/bin/env bash
# s180 ROUND EQ -- THE REGRESSION SET (GM2-REGRESS), on the s180 build with the guest menu ACT: every s179 round-SA leg (studies/field-coop/
# s179/round_sa_new.sh's solo, H and duo legs, each AS IT IS) and every s168 round-GM leg (s179's round_sa_regress.sh set) re-run on s180
# -- no row is weakened: each is re-keyed BY STAGE in its scenario (S168-P0 / S179's keys and levers, the proof's guest menu tallies,
# GM0-REFUSE-E1 / -E2 / -E3's forward), never dropped. They keep the GMBAG-only route (COOP_GM_EQ_FIELD is never theirs).
# THE STAGE SOURCES, SET EXPLICITLY ON EVERY LEG (S180-DESIGN 10.3): FF9_S179_CLONE=$S179_SRC (ROUND_EQ_S179_CLONE, else the caller's) and
# FF9_S168_CLONE=$S168_SRC (ROUND_EQ_S168_CLONE, else the caller's). Both REQUIRED -- the shared clone carries s180 now, so a default would
# hand every s179 / s168 judge s180's sources -- and one that names a later stage's source is refused. FF9_S180_CLONE rides every leg too.
# GM0-QUIT-EXIT runs LAST (destructive: the process exits).
#   ROUND_EQ_S179_CLONE=<an s179 Assembly-CSharp> ROUND_EQ_S168_CLONE=<an s168 one> bash studies/field-coop/s180/round_eq_regress.sh
ROUND_EQ_KIND=regress
. "$(dirname "$0")/round_eq_lib.sh"
S179_SRC="${ROUND_EQ_S179_CLONE:-${FF9_S179_CLONE:-}}"
S168_SRC="${ROUND_EQ_S168_CLONE:-${FF9_S168_CLONE:-}}"
if [ "$PLAN" = 1 ]; then
  S179_SRC="${S179_SRC:-<ROUND_EQ_S179_CLONE>}"
  S168_SRC="${S168_SRC:-<ROUND_EQ_S168_CLONE>}"
else
  [ -n "$S179_SRC" ] || refuse "no s179 source: set ROUND_EQ_S179_CLONE to an s179 Assembly-CSharp (the shared clone carries s180 now)"
  [ -n "$S168_SRC" ] || refuse "no s168 source: set ROUND_EQ_S168_CLONE to an s168 Assembly-CSharp (the shared clone carries s180 now)"
  FF9_S179_CLONE="$S179_SRC" FF9_S168_CLONE="$S168_SRC" $GUARD sources >>"$SUMMARY" 2>&1 || \
    refuse "ROUND_EQ_S179_CLONE=$S179_SRC or ROUND_EQ_S168_CLONE=$S168_SRC names a later stage's source"
fi
preflight new t2 duo h
SRC_ENV="FF9_S168_CLONE=$S168_SRC FF9_S179_CLONE=$S179_SRC FF9_S180_CLONE=$FF9_S180_CLONE"
SA_LEARNED="${COOP_SA_CASE_LEARNED:-+24:-}"
SA_H_ADD="${COOP_SA_H_ADD:-+46:-}"
SA_SHAPE_S="${COOP_SA_CASE_SHAPE:-3@+13,14:-}"
SA_SHAPE_H="${COOP_SA_CASE_SHAPE:-+38,46:-}"
SA_PORT="${ROUND_EQ_SA_PORT:-49263}"
solo() {   # solo <leg>: one s168 solo leg (the world leg on 6603)
  local f=$GM_FIELD
  [ "$1" = "world" ] && f=$FARSHORE
  leg "s168 solo $1" solo "reg_solo_$1.log" -- env $SRC_ENV COOP_GM_LEG=$1 $SOLO s180-reg-gm-$1 -- py tools/play.py $SC/coop_guest_menu.py --field $f
}
duo() {    # duo <leg>
  leg "s168 duo $1" duo "reg_duo_$1.log" -- env $SRC_ENV COOP_GMD_LEG=$1 $DUO $SC/coop_guest_menu_duo.py
}
t2() {     # t2 <leg>
  leg "s168 T2 $1" t2 "reg_t2_$1.log" -- env $SRC_ENV COOP_GMT_LEG=$1 py tools/play.py $SC/coop_guest_menu_duo.py
}
sa_solo() {   # sa_solo <leg>: one s179 solo leg (round_sa_new.sh's, unchanged)
  leg "s179 solo $1" solo "reg_sa_solo_$1.log" -- env $SRC_ENV COOP_SA_LEG=$1 COOP_SA_CASE_LEARNED=$SA_LEARNED COOP_SA_CASE_SHAPE=$SA_SHAPE_S \
      $SOLO s180-reg-sa-$1 -- py tools/play.py $SC/coop_guest_menu_sa.py --field $GM_FIELD
}
sa_h() {      # sa_h <leg>: one s179 H leg (its own port: 49263 is s179's, never the s180 H legs')
  leg "s179 H $1" h "reg_sa_h_$1.log" -- env $SRC_ENV COOP_SA_LEG=$1 COOP_SA_PORT=$SA_PORT COOP_SA_CASE_LEARNED=$SA_LEARNED \
      COOP_SA_CASE_SHAPE=$SA_SHAPE_H COOP_SA_H_ADD=$SA_H_ADD py tools/play.py --instance "$INSTANCE" $SC/coop_guest_menu_sa.py
}
sa_duo() {    # sa_duo <leg>
  leg "s179 duo $1" duo "reg_sa_duo_$1.log" -- env $SRC_ENV COOP_SAD_LEG=$1 $DUO $SC/coop_guest_menu_sa_duo.py
}

# 1. the s179 set (round_sa_new.sh)
for l in proof loop inv trip hold linkdown; do
  sa_solo $l
done
for l in apply invh; do
  sa_h $l
done
for l in apply stale slot redraw cut; do
  sa_duo $l
done
# 2. the s168 set (round_sa_regress.sh)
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
say "== all done (REGRESSION). Next: the owner's two-PC look (TWO-PC-CHECKS-S173.md Part D, with an s180 package)"
