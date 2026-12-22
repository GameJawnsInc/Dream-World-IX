#!/usr/bin/env bash
# s180 ROUND EQ -- THE GUEST'S MAIN MENU, RUNG 2 (equipment): the runners' shared preconditions, leg launcher and summary (sourced by
# round_eq_old.sh / round_eq_new.sh / round_eq_lever.sh / round_eq_regress.sh). Built from s179's studies/field-coop/s179/round_sa_lib.sh
# (its laws kept, re-keyed for s180): one leg per launch, each to its own log in ONE named folder, a summary log beside them. WRITTEN, NOT
# RUN by its builder: the bench runs on the operator's word -- OLD (and the K reads) on the live s179 BEFORE the s180 deploy, NEW / LEVER /
# REGRESS after it.
# THE LAWS IT ENFORCES (round SA's, kept):
#   * NEVER BENCH UNDER A RUNNING TEST SUITE (harness.benchguard) before the script and every leg; no bench while the owner plays
#   * FF9 CLOSED before every launch (and every scenario closes the game after its lab)
#   * THE OWNER'S BRIDGE (127.0.0.1:49201) DOWN for every T2 leg -- the script REFUSES; it never stops the owner's bridge
#   * SOLO legs under solo_ini.py (Enabled 0 + FollowHost 1 written BEFORE launch, restored byte-exact); K2 also under round_eq_guard.py
#     lockini ([Battle] LockEquippedAbilities = 1 written before launch, restored byte-exact)
#   * THE DLL PIN, read FROM THE INSTALL AT RUN TIME (round_eq_guard.py dllstage: the live x64 Assembly-CSharp.dll's stage off its own string
#     heap, and its sha256's first 16):
#       old   the live s179: stage 179 (the s179 support-ability head, no s180 equipment decision head); its sha16 is RECORDED as the s179
#             pin ($S179_PIN_FILE, ROUND_EQ_DLL overrides the recorded one) and every OLD leg re-reads it: a deploy mid-run stops the run
#       new   the s180 build: stage 180, and never the recorded s179 pin (ROUND_EQ_DLL pins the build under test exactly)
#   * A CUTOFF BEFORE THE NIGHTLY GATE (ROUND_EQ_NOT_AFTER / ROUND_EQ_NOT_BEFORE, default 0230 -> 0700; `off` disables): no leg STARTS
#     inside it; the refusal names the leg to resume from (ROUND_EQ_FROM)
#   * BENCH PORTS CLEAR OF THE EXCLUDED RANGE (the duo's bridges and relay, the H legs' COOP_EQ_PORT -- never 49201 / 49231 / 49257 / 49263
#     -- the T2 world port): netsh's excluded ranges and a 127.0.0.1 probe (a bind with no listen, a connect; never Any) before any launch
#   * THE PROOF BLOCK: every solo leg's block kept beside its log; OLD records s179's as the reference (ROUND_EQ_REF); NEW / REGRESS judge
#     theirs against it (round_eq_guard.py proofdiff: only the guest menu line may move -- to the s180 source's tallies)
#   * THE STAGE'S SOURCES (S180-DESIGN 10.3): FF9_S180_CLONE (default the shared clone, which carries s180) names the s180 source the s180
#     judges derive their tallies from; FF9_S179_CLONE and FF9_S168_CLONE are NEVER defaulted -- the shared clone carries s180 now -- and
#     one that names a later stage's source is refused (the REGRESS runner sets both EXPLICITLY on every s179 / s168 leg, from
#     ROUND_EQ_S179_CLONE / ROUND_EQ_S168_CLONE)
# THE OPTIONS:
#   ROUND_EQ_FROM=N   ROUND_EQ_NOT_AFTER=HHMM   ROUND_EQ_NOT_BEFORE=HHMM   ROUND_EQ_DLL=<sha16>
#   ROUND_EQ_DUO_PORTS=H,G (duo.py --bridge-ports)   ROUND_EQ_RELAY_PORT=P (duo.py --relay-port)   ROUND_EQ_FADE=MS (duo.py --root-ini)
#   ROUND_EQ_INSTANCE=<root>   the H legs' --instance root (default C:/gd/ff9-inst/host)
#   ROUND_EQ_PORT=P            the H legs' bench port (COOP_EQ_PORT; default 49265)
#   ROUND_EQ_REF=<file>        s179's proof block (default .harness-runs/s180-round-eq/s179-proof-block.txt; OLD writes it)
#   ROUND_EQ_LOGS=<dir>        the run folder (default .harness-runs/s180-round-eq/<stamp>-<kind>)
#   ROUND_EQ_PLAN=1            THE PLAN: print every leg's [N], name, route and command and launch NOTHING -- no guard, no DLL read, no
#                              install read; the run folder a fresh temp dir unless ROUND_EQ_LOGS names one (the offline tests read it)
#   COOP_EQ_CASE_<NAME>, COOP_EQ_TRIP, COOP_EQ_H_E1, COOP_EQD_LAST_HAT   the legs' operator knobs, passed through as set
# THE KNOWN-GOOD KNOBS (studies/field-coop/s180/K1.md, read off this install's CSVs for the route's party: COOPPARTY + GMBAG + GMEQUIP).
# DEFAULTS the operator overrides by setting the variable; the judges never hardcode them. Each is put on the leg's command line, so the
# plan shows it (C@slot:id: CharacterId, EquipUI slot 0 weapon / 1 head / 2 wrist / 3 body / 4 accessory, the item id; 255 = Off):
#   COOP_EQ_CASE_SLOTTYPE=1@2:114    Vivi's wrist <- the Feather Hat (a head piece): not_equippable
#   COOP_EQ_CASE_UNWEARABLE=3@0:70   Steiner's weapon <- the Mage Staff (Vivi's): not_equippable
#   COOP_EQ_CASE_POTION=1@4:236      Vivi's accessory <- a Potion (no equipment slot): not_equippable
#   COOP_EQ_CASE_GONE=2@2:88         Garnet's wrist <- the Wrist (Zidane wears the only one; the bag has none): gone
#   COOP_EQ_CASE_BAGFULL=1@3:255     Vivi's body Off while the bag's Leather Shirt row sits at 99: bag_full
#   COOP_EQ_TRIP=2@2:88              the trip's not-owned equip (`check off owned`): the remove twin returns 0 -> engine
#   COOP_EQ_H_E1=0@4:192             (H) Zidane's accessory <- the Desert Boots (GMBAG): a change the host applies
set -u
WT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$WT" || exit 9
SC=studies/test-harness/scenarios
GUARD="py studies/field-coop/s180/round_eq_guard.py"
GM_GUARD="py studies/field-coop/s168/round_gm_guard.py"
SOLO="py studies/world-coop/s166-handoff/solo_ini.py"
DUO_PORTS="${ROUND_EQ_DUO_PORTS:-}"
RELAY_PORT="${ROUND_EQ_RELAY_PORT:-}"
EQ_PORT="${ROUND_EQ_PORT:-49265}"
INSTANCE="${ROUND_EQ_INSTANCE:-C:/gd/ff9-inst/host}"
DUO="py tools/harness/duo.py${DUO_PORTS:+ --bridge-ports $DUO_PORTS}${RELAY_PORT:+ --relay-port $RELAY_PORT}${ROUND_EQ_FADE:+ --root-ini Interface.FadeDuration=$ROUND_EQ_FADE}"
GAME="${FF9_GAME:-/c/Program Files (x86)/Steam/steamapps/common/FINAL FANTASY IX}"
NOT_AFTER="${ROUND_EQ_NOT_AFTER:-0230}"
NOT_BEFORE="${ROUND_EQ_NOT_BEFORE:-0700}"
GM_FIELD=30801
FARSHORE=6603
RUNS=/c/gd/Dream-World-IX/.harness-runs/s180-round-eq
REF="${ROUND_EQ_REF:-$RUNS/s179-proof-block.txt}"
S179_PIN_FILE="$RUNS/s179-dll.sha16"
# 10.3: FF9_S180_CLONE defaults to the shared clone (it carries s180); FF9_S179_CLONE / FF9_S168_CLONE are NEVER defaulted here
export FF9_S180_CLONE="${FF9_S180_CLONE:-C:/gd/FFIX/Memoria/Assembly-CSharp}"
export COOP_GMD_STRIP_FIELD="${COOP_GMD_STRIP_FIELD:-30890}"
export COOP_GM_BAG_FIELD="${COOP_GM_BAG_FIELD:-30816}"
export COOP_GM_EQ_FIELD="${COOP_GM_EQ_FIELD:-30817}"
CASE_SLOTTYPE="${COOP_EQ_CASE_SLOTTYPE:-1@2:114}"
CASE_UNWEARABLE="${COOP_EQ_CASE_UNWEARABLE:-3@0:70}"
CASE_POTION="${COOP_EQ_CASE_POTION:-1@4:236}"
CASE_GONE="${COOP_EQ_CASE_GONE:-2@2:88}"
CASE_BAGFULL="${COOP_EQ_CASE_BAGFULL:-1@3:255}"
EQ_TRIP="${COOP_EQ_TRIP:-2@2:88}"
EQ_H_E1="${COOP_EQ_H_E1:-0@4:192}"
KNOBS="COOP_EQ_CASE_SLOTTYPE=$CASE_SLOTTYPE COOP_EQ_CASE_UNWEARABLE=$CASE_UNWEARABLE COOP_EQ_CASE_POTION=$CASE_POTION COOP_EQ_CASE_GONE=$CASE_GONE COOP_EQ_CASE_BAGFULL=$CASE_BAGFULL COOP_EQ_TRIP=$EQ_TRIP"
STAMP="$(date +%Y%m%d-%H%M%S)"
PLAN="${ROUND_EQ_PLAN:-0}"
if [ "$PLAN" = 1 ]; then
  RUN="${ROUND_EQ_LOGS:-$(mktemp -d)}"
else
  RUN="${ROUND_EQ_LOGS:-$RUNS/$STAMP-$ROUND_EQ_KIND}"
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
  [ "$3" = 1 ] && out="$out $EQ_PORT"
  echo $out
}

port_clear() {    # 10.3: the H legs' port is never another bench's
  case "$EQ_PORT" in 49201|49231|49257|49263) return 1 ;; esac
  return 0
}

dll_ok() {        # dll_ok <old|new>: 0 = the live DLL is the kind's (prints why otherwise)
  local got stage sha
  got="$(dll_read)"; stage="${got%% *}"; sha="${got##* }"
  case "$1" in
    old) [ "$stage" = 179 ] || { echo "the live DLL reads stage '$stage' ($got): OLD runs on the live s179 (stage 179) only"; return 1; }
         [ -z "$KIND_PIN" ] || [ "$sha" = "$KIND_PIN" ] || { echo "the live DLL $sha is not the s179 pin $KIND_PIN (a deploy under the run)"; return 1; } ;;
    new) [ "$stage" = 180 ] || { echo "the live DLL reads stage '$stage' ($got): deploy the s180 build first (FF9 closed, the owner's go)"; return 1; }
         [ -z "$KIND_PIN" ] || [ "$sha" != "$KIND_PIN" ] || { echo "the live DLL $sha is the recorded s179 pin"; return 1; }
         if [ -n "${ROUND_EQ_DLL:-}" ] && [ "$sha" != "$ROUND_EQ_DLL" ]; then echo "the live DLL $sha is not ROUND_EQ_DLL=$ROUND_EQ_DLL"; return 1; fi ;;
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
  if [ "$h" = 1 ]; then port_clear || refuse "ROUND_EQ_PORT=$EQ_PORT is another bench's (49201 / 49231 / 49257 / 49263)"; fi
  if [ "$PLAN" = 1 ]; then
    say "== PLAN (nothing launched, nothing checked): s180 round EQ $ROUND_EQ_KIND; preflight $kind t2=$t2 duo=$duo h=$h"
    say "   PLAN: the port check would probe: $(bench_ports $duo $t2 $h)"
    say "   PLAN: the knobs: $KNOBS COOP_EQ_H_E1=$EQ_H_E1"
    say "   PLAN: the sources: FF9_S180_CLONE=$FF9_S180_CLONE; FF9_S179_CLONE=${FF9_S179_CLONE:-unset (never defaulted)}; FF9_S168_CLONE=${FF9_S168_CLONE:-unset (never defaulted)}"
    say "   PLAN: the DLL pin: $( [ "$kind" = old ] && echo "the live DLL at stage 179, its sha16 recorded to $S179_PIN_FILE" || echo "the live DLL at stage 180, never the recorded s179 pin" )"
    return 0
  fi
  say "== s180 round EQ $ROUND_EQ_KIND -- $WT (branch $(git -C "$WT" rev-parse --abbrev-ref HEAD) $(git -C "$WT" rev-parse --short HEAD)); logs $RUN"
  say "   the knobs: $KNOBS COOP_EQ_H_E1=$EQ_H_E1"
  local src rc
  src="$($GUARD sources 2>&1)"; rc=$?
  say "$src"
  [ "$rc" = 0 ] || refuse "a stage source names a later stage's (see above): FF9_S179_CLONE must be an s179 source, FF9_S168_CLONE an s168 one"
  guard_suite >>"$SUMMARY" 2>&1 || refuse "a test suite / the nightly gate is running (benchguard: see above)"
  $GM_GUARD window "$(date +%H%M)" "$NOT_AFTER" "$NOT_BEFORE" >>"$SUMMARY" 2>&1 || refuse "inside the nightly gate's window: start after ROUND_EQ_NOT_BEFORE=$NOT_BEFORE"
  ff9_closed || refuse "FF9 is running -- close it first"
  if [ "$t2" = 1 ]; then
    bridge_down || refuse "the owner's Workspace bridge is UP on 127.0.0.1:49201 -- ask the owner to stop it; never stop it from a bench"
  fi
  if [ "$duo" = 1 ] || [ "$t2" = 1 ] || [ "$h" = 1 ]; then
    # shellcheck disable=SC2046
    $GM_GUARD ports $(bench_ports $duo $t2 $h) >>"$SUMMARY" 2>&1 || refuse "a bench port is excluded or held -- pick others (ROUND_EQ_DUO_PORTS / ROUND_EQ_RELAY_PORT / ROUND_EQ_PORT)"
  fi
  local got sha
  got="$(dll_read)"; sha="${got##* }"
  say "   the live DLL: $got"
  if [ "$kind" = old ]; then
    local why; why="$(dll_ok old)" || refuse "$why"
    KIND_PIN="${ROUND_EQ_DLL:-$sha}"
    [ "$sha" = "$KIND_PIN" ] || refuse "the live DLL $sha is not ROUND_EQ_DLL=$ROUND_EQ_DLL"
    mkdir -p "$RUNS" && echo "$KIND_PIN" > "$S179_PIN_FILE"
    say "   the s179 pin, read from the install now: $KIND_PIN (recorded to $S179_PIN_FILE)"
  else
    KIND_PIN="$(tr -d '\r\n ' < "$S179_PIN_FILE" 2>/dev/null || true)"
    say "   the recorded s179 pin: ${KIND_PIN:-none (round_eq_old.sh records it)}"
    local why; why="$(dll_ok new)" || refuse "$why"
  fi
}

summ() {   # name exit log
  say "== $1 exit $2"
  grep -E "checks passed|-CAL|S180-INI|S180-H0|S180-K0|S180D-LEG|GMD-D0|REFUSED|restore (OK|FAILED)|refusing to start" \
       "$RUN/$3" | cut -c1-300 | tail -6 | tee -a "$SUMMARY"
  grep -E "^\s+FAIL  " "$RUN/$3" | cut -c1-260 | head -14 | tee -a "$SUMMARY"
  tr -d '\r' < "$RUN/$3" | sed -nE 's/^\[duo\] FAIL  (GM[0-2]-[A-Z0-9-]+) .*  \[(not run \(configuration\): .*)\]$/   NOT RUN  \1  [\2]/p' | cut -c1-260 | tee -a "$SUMMARY"
}

skip_leg() {   # skip_leg <name> <why>: counted (the resume numbers stay stable) and NAMED, never hidden
  N=$((N + 1))
  say "-- [$N] $1: NOT RUN -- $2"
}

leg() {   # leg <name> <kind: solo|h|t2|duo> <log> -- <command...>
  local name="$1" kind="$2" log="$3"; shift 4
  N=$((N + 1))
  if [ "$N" -lt "${ROUND_EQ_FROM:-1}" ]; then say "-- [$N] $name: skipped (ROUND_EQ_FROM=$ROUND_EQ_FROM)"; return 0; fi
  if [ "$PLAN" = 1 ]; then say "-- [$N] $name ($kind): $*"; return 0; fi
  $GM_GUARD window "$(date +%H%M)" "$NOT_AFTER" "$NOT_BEFORE" >/dev/null 2>&1 || \
    refuse "it is $(date +%H:%M), inside the nightly gate's window $NOT_AFTER-$NOT_BEFORE -- resume with ROUND_EQ_FROM=$N"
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

proof_reference() {   # OLD: the first solo leg's block becomes s179's reference
  if [ "$PLAN" = 1 ]; then say "== PLAN: proof_reference (the first solo leg's block -> $REF)"; return 0; fi
  local first
  first="$(echo "$PROOF_LOGS" | awk '{print $1}')"
  if [ -z "$first" ] || [ ! -s "$RUN/$first" ]; then say "== NO s179 proof block captured: the reference $REF is unchanged"; return 0; fi
  mkdir -p "$(dirname "$REF")" && cp "$RUN/$first" "$REF" && say "== s179's proof block ($first) recorded as the reference: $REF"
}

proof_report() {   # proof_report new: every solo leg's block against s179's -- only the guest menu line may move
  if [ "$PLAN" = 1 ]; then say "== PLAN: proof_report $1 (every solo leg's block against $REF)"; return 0; fi
  local p red=0
  [ -n "$PROOF_LOGS" ] || { say "== proof blocks: none captured (no solo leg ran)"; return 0; }
  say "== THE PROOF BLOCK against s179's ($REF), kind $1:"
  for p in $PROOF_LOGS; do
    $GUARD proofdiff "$REF" "$RUN/$p" "$1" >>"$SUMMARY" 2>&1 || red=$((red + 1))
  done
  say "== proof blocks: $red RED of $(echo $PROOF_LOGS | wc -w)"
}

# ---- the s180 legs, shared by OLD / NEW / LEVER (CAL=1 adds COOP_CALIBRATE=1; LEVER adds the lever's env)
# The stand-in legs (staterow wide capa viewonly) are NEVER launched: coop_guest_menu_eq.py refuses them in game (no S route reaches their
# condition); their rows are the stand-in's and the proof's (tests/test_coop_guest_menu_eq_bench.py).
S_LEGS="proof headolder loop swap opt ability paths off samerow hold linkdown wait lever inv trip moon"
H_LEGS="oldhost invh busy"
D_LEGS="apply cascade abilstale staleslot stalebag slot redraw hostlist cut save lever"
K_LEGS="k2 k3"
sfx() {       # sfx [env...]: a log-name suffix from the LAST env's value (the lever: unique per launch), ':' -> '-'
  [ $# -gt 0 ] || return 0
  local last="${*: -1}"
  last="${last##*=}"
  echo "_${last//:/-}"
}
eq_solo() {   # eq_solo <tag> <leg> [env...]
  local tag="$1" l="$2"; shift 2
  leg "$tag solo $l${*:+ $*}" solo "${tag,,}_solo_$l$(sfx "$@").log" -- env COOP_EQ_LEG=$l $KNOBS "$@" $SOLO s180-eq-${tag,,}-$l$(sfx "$@") -- \
      py tools/play.py $SC/coop_guest_menu_eq.py --field $GM_FIELD
}
eq_h() {      # eq_h <tag> <leg> [env...]
  local tag="$1" l="$2"; shift 2
  leg "$tag H $l${*:+ $*}" h "${tag,,}_h_$l$(sfx "$@").log" -- env COOP_EQ_LEG=$l COOP_EQ_PORT=$EQ_PORT COOP_EQ_H_E1=$EQ_H_E1 $KNOBS "$@" \
      py tools/play.py --instance "$INSTANCE" $SC/coop_guest_menu_eq.py
}
eq_duo() {    # eq_duo <tag> <leg> [env...]
  local tag="$1" l="$2"; shift 2
  leg "$tag duo $l${*:+ $*}" duo "${tag,,}_duo_$l$(sfx "$@").log" -- env COOP_EQD_LEG=$l "$@" $DUO $SC/coop_guest_menu_eq_duo.py
}
eq_k() {      # eq_k <tag> <leg> [env...]: the K reads (k2 under the lock-1 ini wrapper as well)
  local tag="$1" l="$2"; shift 2
  local lock=""
  [ "$l" = k2 ] && lock="$GUARD lockini - --"      # '-': the install (FF9_GAME, else the Steam path) -- a path with spaces never word-split
  leg "$tag K $l${*:+ $*}" solo "${tag,,}_k_$l$(sfx "$@").log" -- env COOP_EQ_LEG=$l "$@" $SOLO s180-eq-${tag,,}-$l -- \
      $lock py tools/play.py $SC/coop_guest_menu_eq.py --field $GM_FIELD
}
