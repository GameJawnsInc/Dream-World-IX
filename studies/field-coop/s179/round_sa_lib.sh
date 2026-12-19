#!/usr/bin/env bash
# s179 ROUND SA -- THE GUEST'S MAIN MENU, RUNG 1 (support abilities): the runners' shared preconditions, leg launcher and summary (sourced
# by round_sa_old.sh / round_sa_new.sh / round_sa_lever.sh / round_sa_regress.sh). Built from s168's studies/field-coop/s168/round_gm_lib.sh
# (its laws kept, re-keyed for s179): one leg per launch, each to its own log in ONE named folder, a summary log beside them. WRITTEN, NOT
# RUN by its builder: the bench runs on the operator's word -- OLD on the live s178 BEFORE the s179 deploy, NEW / LEVER / REGRESS after it.
# THE LAWS IT ENFORCES (round GM's, kept):
#   * NEVER BENCH UNDER A RUNNING TEST SUITE (harness.benchguard) before the script and every leg
#   * FF9 CLOSED before every launch
#   * THE OWNER'S BRIDGE (127.0.0.1:49201) DOWN for every T2 leg -- the script REFUSES; it never stops the owner's bridge
#   * SOLO legs under solo_ini.py (Enabled 0 + FollowHost 1 written BEFORE launch, restored byte-exact)
#   * THE DLL PIN, read FROM THE INSTALL AT RUN TIME (round_sa_guard.py dllstage: the live x64 Assembly-CSharp.dll's stage off its own string
#     heap, and its sha256's first 16):
#       old   the live s178: stage 168 (the s168 guest menu, no s179 support-ability log head); its sha16 is RECORDED as the s178 pin
#             ($S178_PIN_FILE, ROUND_SA_DLL overrides the recorded one) and every OLD leg re-reads it: a deploy mid-run stops the run
#       new   the s179 build: stage 179, and never the recorded s178 pin (ROUND_SA_DLL pins the build under test exactly)
#   * A CUTOFF BEFORE THE NIGHTLY GATE (ROUND_SA_NOT_AFTER / ROUND_SA_NOT_BEFORE, default 0230 -> 0700; `off` disables): no leg STARTS
#     inside it; the refusal names the leg to resume from (ROUND_SA_FROM)
#   * BENCH PORTS CLEAR OF THE EXCLUDED RANGE (the duo's bridges and relay, the H legs' COOP_SA_PORT, the T2 world port): netsh's excluded
#     ranges and a 127.0.0.1 probe (a bind with no listen, a connect; never Any) before any launch
#   * THE PROOF BLOCK: every solo leg's block kept beside its log; OLD records s178's as the reference (ROUND_SA_REF); NEW / REGRESS judge
#     theirs against it (round_sa_guard.py proofdiff: only the guest menu line may move -- to the s179 source's tallies; the world walk and
#     seat bracket lines and round GM's MUST_EQUAL heads identical)
#   * THE STAGE'S SOURCES: FF9_S179_CLONE (default the shared clone, which carries s179) names the s179 source the s179 judges derive their
#     tallies from; FF9_S168_CLONE is NEVER defaulted -- the shared clone carries s179 now -- and one that names an s179 source is refused
#     (the REGRESS runner sets it EXPLICITLY on every s168 leg, from ROUND_SA_S168_CLONE)
# THE OPTIONS:
#   ROUND_SA_FROM=N   ROUND_SA_NOT_AFTER=HHMM   ROUND_SA_NOT_BEFORE=HHMM   ROUND_SA_DLL=<sha16>
#   ROUND_SA_DUO_PORTS=H,G (duo.py --bridge-ports)   ROUND_SA_RELAY_PORT=P (duo.py --relay-port)   ROUND_SA_FADE=MS (duo.py --root-ini)
#   ROUND_SA_INSTANCE=<root>   the H legs' --instance root (default C:/gd/ff9-inst/host)
#   ROUND_SA_PORT=P            the H legs' bench port (COOP_SA_PORT; default 49263)
#   ROUND_SA_REF=<file>        s178's proof block (default .harness-runs/s179-round-sa/s178-proof-block.txt; OLD writes it)
#   ROUND_SA_LOGS=<dir>        the run folder (default .harness-runs/s179-round-sa/<stamp>-<kind>)
#   ROUND_SA_PLAN=1            THE PLAN: print every leg's [N], name, route and command and launch NOTHING -- no guard, no DLL read, no
#                              install read; the run folder a fresh temp dir unless ROUND_SA_LOGS names one (the offline tests read it)
#   COOP_SA_CASE_<NAME>, COOP_SA_TRIP, COOP_SA_H_ADD   the S / H legs' operator knobs (coop_guest_menu_sa.py), passed through as set
# THE KNOWN-GOOD KNOBS (the s179 triage, read off this install's CSVs for the New-Game COOPPARTY party at level 1, no AP: 'learned' is only
# what DefaultEquipment teaches). DEFAULTS the operator overrides by setting the variable; the judges never hardcode them. Each is put on
# the leg's command line, so the plan shows it:
#   COOP_SA_CASE_LEARNED=+24:-     (both routes) Healer: on Vivi's list (S slot 1) but unlearned, not on Zidane's (H slot 0): not_learned
#   COOP_SA_H_ADD=+46:-            (H) Flee-Gil, taught by Zidane's Wrist, 3 of his 18 stones: applied
#   COOP_SA_CASE_SHAPE             PER ROUTE (the S inv and H invh legs read the same variable; ROUND_SA_SHAPE_S / _H override each):
#     S  3@+13,14:-   Steiner (CharacterId 3, bench slot 3): Bird + Bug Killer, taught by his Bronze gear, 5 of 17 stones, two
#                     hierarchies: shape. The `3@` names him -- S crafts on slot 1 (Vivi) by default, and she has learned no SA at all
#     H  +38,46:-     Zidane (slot 0): Protect Girls + Flee-Gil, both taught by his gear, 7 of 18 stones, two hierarchies: shape
#   LEFT UNSET (each row reads "not reached", named): COOP_SA_CASE_STONES and COOP_SA_TRIP -- no New-Game member's learned set exceeds
#   its max.capa (pa[] all zero: Zidane 7/18, Steiner 9/17, Vivi and Garnet none); COOP_SA_CASE_FORCED / _HIDDEN -- this data has no
#   forced, hidden or banished SA (no ActivateFreeSA / HiddenSA / BanishSA in any stacked AbilityFeatures.txt), so gates 9-10 never fire
set -u
WT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$WT" || exit 9
SC=studies/test-harness/scenarios
GUARD="py studies/field-coop/s179/round_sa_guard.py"
GM_GUARD="py studies/field-coop/s168/round_gm_guard.py"
SOLO="py studies/world-coop/s166-handoff/solo_ini.py"
DUO_PORTS="${ROUND_SA_DUO_PORTS:-}"
RELAY_PORT="${ROUND_SA_RELAY_PORT:-}"
SA_PORT="${ROUND_SA_PORT:-49263}"
SA_LEARNED="${COOP_SA_CASE_LEARNED:-+24:-}"
SA_H_ADD="${COOP_SA_H_ADD:-+46:-}"
SA_SHAPE_S="${ROUND_SA_SHAPE_S:-${COOP_SA_CASE_SHAPE:-3@+13,14:-}}"
SA_SHAPE_H="${ROUND_SA_SHAPE_H:-${COOP_SA_CASE_SHAPE:-+38,46:-}}"
INSTANCE="${ROUND_SA_INSTANCE:-C:/gd/ff9-inst/host}"
DUO="py tools/harness/duo.py${DUO_PORTS:+ --bridge-ports $DUO_PORTS}${RELAY_PORT:+ --relay-port $RELAY_PORT}${ROUND_SA_FADE:+ --root-ini Interface.FadeDuration=$ROUND_SA_FADE}"
GAME="${FF9_GAME:-/c/Program Files (x86)/Steam/steamapps/common/FINAL FANTASY IX}"
NOT_AFTER="${ROUND_SA_NOT_AFTER:-0230}"
NOT_BEFORE="${ROUND_SA_NOT_BEFORE:-0700}"
GM_FIELD=30801
FARSHORE=6603
RUNS=/c/gd/Dream-World-IX/.harness-runs/s179-round-sa
REF="${ROUND_SA_REF:-$RUNS/s178-proof-block.txt}"
S178_PIN_FILE="$RUNS/s178-dll.sha16"
export FF9_S179_CLONE="${FF9_S179_CLONE:-C:/gd/FFIX/Memoria/Assembly-CSharp}"
export COOP_GMD_STRIP_FIELD="${COOP_GMD_STRIP_FIELD:-30890}"
export COOP_GM_BAG_FIELD="${COOP_GM_BAG_FIELD:-30816}"
STAMP="$(date +%Y%m%d-%H%M%S)"
PLAN="${ROUND_SA_PLAN:-0}"
if [ "$PLAN" = 1 ]; then
  RUN="${ROUND_SA_LOGS:-$(mktemp -d)}"
else
  RUN="${ROUND_SA_LOGS:-$RUNS/$STAMP-$ROUND_SA_KIND}"
fi
mkdir -p "$RUN" || exit 9
SUMMARY="$RUN/summary.log"
N=0
PROOF_LOGS=""
KIND_PIN=""

say() { echo "$*" | tee -a "$SUMMARY"; }

dll_read() {      # '<stage> <sha16>' of the live DLL, or 'unreadable'
  $GUARD dllstage "$GAME/x64/FF9_Data/Managed/Assembly-CSharp.dll" 2>/dev/null | tr -d '\r' || echo unreadable
}

guard_suite() {   # 0 = clear; prints the refusal otherwise
  py - <<'EOF'
import sys
sys.path.insert(0, "tools")
from harness.benchguard import bench_blockers, refuse_message
refusals, notes = bench_blockers()
for n in notes:
    print("  note:", n)
if refusals:
    print(refuse_message(refusals))
    sys.exit(1)
EOF
}

ff9_closed() {
  py -c "import subprocess,sys; o=subprocess.run(['tasklist','/FI','IMAGENAME eq FF9.exe'],capture_output=True,text=True).stdout; sys.exit(1 if 'FF9.exe' in o else 0)"
}

bridge_down() {   # 0 = the owner's bridge is DOWN (nothing accepts on 127.0.0.1:49201)
  py -c "import socket,sys; s=socket.socket(); s.settimeout(0.5); r=s.connect_ex(('127.0.0.1',49201)); s.close(); sys.exit(0 if r!=0 else 1)"
}

refuse() { say "!!! REFUSED: $*"; say "== stopped (nothing further launched)"; exit 3; }

bench_ports() {   # bench_ports <duo 0|1> <t2 0|1> <h 0|1>: the ports this run's legs bind
  local d="${DUO_PORTS:-49211,49212}" out=""
  [ "$1" = 1 ] && out="${d//,/ } ${RELAY_PORT:-7787}"
  [ "$2" = 1 ] && out="$out 49231"
  [ "$3" = 1 ] && out="$out $SA_PORT"
  echo $out
}

dll_ok() {        # dll_ok <old|new>: 0 = the live DLL is the kind's (prints why otherwise)
  local got stage sha
  got="$(dll_read)"; stage="${got%% *}"; sha="${got##* }"
  case "$1" in
    old) [ "$stage" = 168 ] || { echo "the live DLL reads stage '$stage' ($got): OLD runs on the live s178 (stage 168) only"; return 1; }
         [ -z "$KIND_PIN" ] || [ "$sha" = "$KIND_PIN" ] || { echo "the live DLL $sha is not the s178 pin $KIND_PIN (a deploy under the run)"; return 1; } ;;
    new) [ "$stage" = 179 ] || { echo "the live DLL reads stage '$stage' ($got): deploy the s179 build first (FF9 closed, the owner's go)"; return 1; }
         [ -z "$KIND_PIN" ] || [ "$sha" != "$KIND_PIN" ] || { echo "the live DLL $sha is the recorded s178 pin"; return 1; }
         if [ -n "${ROUND_SA_DLL:-}" ] && [ "$sha" != "$ROUND_SA_DLL" ]; then echo "the live DLL $sha is not ROUND_SA_DLL=$ROUND_SA_DLL"; return 1; fi ;;
  esac
  return 0
}

preflight() {   # preflight <old|new> [t2] [duo] [h]
  local kind="$1"; shift
  local t2=0 duo=0 h=0 a
  for a in "$@"; do
    [ "$a" = "t2" ] && t2=1
    [ "$a" = "duo" ] && duo=1
    [ "$a" = "h" ] && h=1
  done
  case "$kind" in old|new) ;; *) refuse "preflight: no kind '$kind' (old, new)" ;; esac
  KIND="$kind"
  if [ "$PLAN" = 1 ]; then
    say "== PLAN (nothing launched, nothing checked): s179 round SA $ROUND_SA_KIND; preflight $kind t2=$t2 duo=$duo h=$h"
    say "   PLAN: the port check would probe: $(bench_ports $duo $t2 $h)"
    say "   PLAN: the knobs: S COOP_SA_CASE_LEARNED=$SA_LEARNED COOP_SA_CASE_SHAPE=$SA_SHAPE_S; H COOP_SA_CASE_LEARNED=$SA_LEARNED COOP_SA_CASE_SHAPE=$SA_SHAPE_H COOP_SA_H_ADD=$SA_H_ADD; unset unless set: STONES TRIP (no learned set past max.capa) FORCED HIDDEN (no such SA in this data)"
    say "   PLAN: the DLL pin: $( [ "$kind" = old ] && echo "the live DLL at stage 168, its sha16 recorded to $S178_PIN_FILE" || echo "the live DLL at stage 179, never the recorded s178 pin" )"
    return 0
  fi
  say "== s179 round SA $ROUND_SA_KIND -- $WT (branch $(git -C "$WT" rev-parse --abbrev-ref HEAD) $(git -C "$WT" rev-parse --short HEAD)); logs $RUN"
  say "   the knobs: S LEARNED=$SA_LEARNED SHAPE=$SA_SHAPE_S; H LEARNED=$SA_LEARNED SHAPE=$SA_SHAPE_H H_ADD=$SA_H_ADD; STONES=${COOP_SA_CASE_STONES:-unset} TRIP=${COOP_SA_TRIP:-unset} FORCED=${COOP_SA_CASE_FORCED:-unset} HIDDEN=${COOP_SA_CASE_HIDDEN:-unset}"
  local src rc
  src="$($GUARD sources 2>&1)"; rc=$?
  say "$src"
  [ "$rc" = 0 ] || refuse "FF9_S168_CLONE names an s179 source (see above): name an s168 source, or unset it"
  guard_suite >>"$SUMMARY" 2>&1 || refuse "a test suite / the nightly gate is running (benchguard: see above)"
  $GM_GUARD window "$(date +%H%M)" "$NOT_AFTER" "$NOT_BEFORE" >>"$SUMMARY" 2>&1 || refuse "inside the nightly gate's window: start after ROUND_SA_NOT_BEFORE=$NOT_BEFORE"
  ff9_closed || refuse "FF9 is running -- close it first"
  if [ "$t2" = 1 ]; then
    bridge_down || refuse "the owner's Workspace bridge is UP on 127.0.0.1:49201 -- ask the owner to stop it; never stop it from a bench"
  fi
  if [ "$duo" = 1 ] || [ "$t2" = 1 ] || [ "$h" = 1 ]; then
    # shellcheck disable=SC2046
    $GM_GUARD ports $(bench_ports $duo $t2 $h) >>"$SUMMARY" 2>&1 || refuse "a bench port is excluded or held -- pick others (ROUND_SA_DUO_PORTS / ROUND_SA_RELAY_PORT / ROUND_SA_PORT)"
  fi
  local got sha
  got="$(dll_read)"; sha="${got##* }"
  say "   the live DLL: $got"
  if [ "$kind" = old ]; then
    local why; why="$(dll_ok old)" || refuse "$why"
    KIND_PIN="${ROUND_SA_DLL:-$sha}"
    [ "$sha" = "$KIND_PIN" ] || refuse "the live DLL $sha is not ROUND_SA_DLL=$ROUND_SA_DLL"
    mkdir -p "$RUNS" && echo "$KIND_PIN" > "$S178_PIN_FILE"
    say "   the s178 pin, read from the install now: $KIND_PIN (recorded to $S178_PIN_FILE)"
  else
    KIND_PIN="$(tr -d '\r\n ' < "$S178_PIN_FILE" 2>/dev/null || true)"
    say "   the recorded s178 pin: ${KIND_PIN:-none (round_sa_old.sh records it)}"
    local why; why="$(dll_ok new)" || refuse "$why"
  fi
}

summ() {   # name exit log
  say "== $1 exit $2"
  grep -E "checks passed|-CAL|S179-INI|S179-H0|S179D-LEG|GMD-D0|REFUSED|restore (OK|FAILED)|refusing to start" \
       "$RUN/$3" | cut -c1-300 | tail -6 | tee -a "$SUMMARY"
  grep -E "^\s+FAIL  " "$RUN/$3" | cut -c1-260 | head -14 | tee -a "$SUMMARY"
  tr -d '\r' < "$RUN/$3" | sed -nE 's/^\[duo\] FAIL  (GM[01]-[A-Z0-9-]+) .*  \[(not run \(configuration\): .*)\]$/   NOT RUN  \1  [\2]/p' | cut -c1-260 | tee -a "$SUMMARY"
}

skip_leg() {   # skip_leg <name> <why>: counted (the resume numbers stay stable) and NAMED, never hidden
  N=$((N + 1))
  say "-- [$N] $1: NOT RUN -- $2"
}

leg() {   # leg <name> <kind: solo|h|t2|duo> <log> -- <command...>
  local name="$1" kind="$2" log="$3"; shift 4
  N=$((N + 1))
  if [ "$N" -lt "${ROUND_SA_FROM:-1}" ]; then say "-- [$N] $name: skipped (ROUND_SA_FROM=$ROUND_SA_FROM)"; return 0; fi
  if [ "$PLAN" = 1 ]; then say "-- [$N] $name ($kind): $*"; return 0; fi
  $GM_GUARD window "$(date +%H%M)" "$NOT_AFTER" "$NOT_BEFORE" >/dev/null 2>&1 || \
    refuse "it is $(date +%H:%M), inside the nightly gate's window $NOT_AFTER-$NOT_BEFORE -- resume with ROUND_SA_FROM=$N"
  guard_suite >/dev/null 2>&1 || refuse "a test suite started under the run (before leg $N: $name)"
  ff9_closed || refuse "FF9 is still running before leg $N ($name) -- the previous launch did not close it"
  if [ "$kind" = "t2" ]; then bridge_down || refuse "the owner's bridge came UP before leg $N ($name)"; fi
  local why; why="$(dll_ok "$KIND")" || refuse "before leg $N ($name): $why"
  say "-- [$N] $name ($kind): $*"
  local t0; t0="$(date +%s)"
  "$@" >"$RUN/$log" 2>&1
  local rc=$?
  summ "[$N] $name" $rc "$log"
  if [ "$kind" = "solo" ]; then
    $GM_GUARD proofs "$GAME" "$t0" "$RUN/$log.proofs" >>"$SUMMARY" 2>&1 && PROOF_LOGS="$PROOF_LOGS $log.proofs"
  fi
}

proof_reference() {   # OLD: the first solo leg's block becomes s178's reference
  if [ "$PLAN" = 1 ]; then say "== PLAN: proof_reference (the first solo leg's block -> $REF)"; return 0; fi
  local first
  first="$(echo "$PROOF_LOGS" | awk '{print $1}')"
  if [ -z "$first" ] || [ ! -s "$RUN/$first" ]; then say "== NO s178 proof block captured: the reference $REF is unchanged"; return 0; fi
  mkdir -p "$(dirname "$REF")" && cp "$RUN/$first" "$REF" && say "== s178's proof block ($first) recorded as the reference: $REF"
}

proof_report() {   # proof_report new: every solo leg's block against s178's -- only the guest menu line may move
  if [ "$PLAN" = 1 ]; then say "== PLAN: proof_report $1 (every solo leg's block against $REF)"; return 0; fi
  local p red=0
  [ -n "$PROOF_LOGS" ] || { say "== proof blocks: none captured (no solo leg ran)"; return 0; }
  say "== THE PROOF BLOCK against s178's ($REF), kind $1:"
  for p in $PROOF_LOGS; do
    $GUARD proofdiff "$REF" "$RUN/$p" "$1" >>"$SUMMARY" 2>&1 || red=$((red + 1))
  done
  say "== proof blocks: $red RED of $(echo $PROOF_LOGS | wc -w)"
}

# ---- the s179 legs, shared by OLD / NEW / LEVER (CAL=1 adds COOP_CALIBRATE=1; LEVER adds the lever's env)
# no `viewonly` on S: the bench frame copies this install's own sets, so no seated member is ever view only there and the leg can only read
# "not reached" (an unpredicted red under the CAL rule). VIEWONLY's positive case is the proof's view.* rows, the duo's and the stand-in's.
S_LEGS="proof loop inv trip hold linkdown"
H_LEGS="apply invh"
D_LEGS="apply stale slot redraw cut"
sfx() {       # sfx [env...]: a log-name suffix from the LAST env's value (the lever: unique per launch), ':' -> '-'
  [ $# -gt 0 ] || return 0
  local last="${*: -1}"
  last="${last##*=}"
  echo "_${last//:/-}"
}
sa_solo() {   # sa_solo <tag> <leg> [env...]
  local tag="$1" l="$2"; shift 2
  leg "$tag solo $l${*:+ $*}" solo "${tag,,}_solo_$l$(sfx "$@").log" -- env COOP_SA_LEG=$l COOP_SA_CASE_LEARNED=$SA_LEARNED COOP_SA_CASE_SHAPE=$SA_SHAPE_S "$@" $SOLO s179-sa-${tag,,}-$l$(sfx "$@") -- \
      py tools/play.py $SC/coop_guest_menu_sa.py --field $GM_FIELD
}
sa_h() {      # sa_h <tag> <leg> [env...]
  local tag="$1" l="$2"; shift 2
  leg "$tag H $l${*:+ $*}" h "${tag,,}_h_$l$(sfx "$@").log" -- env COOP_SA_LEG=$l COOP_SA_PORT=$SA_PORT COOP_SA_CASE_LEARNED=$SA_LEARNED COOP_SA_CASE_SHAPE=$SA_SHAPE_H \
      COOP_SA_H_ADD=$SA_H_ADD "$@" \
      py tools/play.py --instance "$INSTANCE" $SC/coop_guest_menu_sa.py
}
sa_duo() {    # sa_duo <tag> <leg> [env...]
  local tag="$1" l="$2"; shift 2
  leg "$tag duo $l${*:+ $*}" duo "${tag,,}_duo_$l$(sfx "$@").log" -- env COOP_SAD_LEG=$l "$@" $DUO $SC/coop_guest_menu_sa_duo.py
}
