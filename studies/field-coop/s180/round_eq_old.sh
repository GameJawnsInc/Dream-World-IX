#!/usr/bin/env bash
# s180 ROUND EQ -- OLD, measured on the LIVE s179 BEFORE the s180 deploy (the first s180 deploy replaces it, and OLD can no longer be
# measured after), and THE K READS (S180-DESIGN 10.4: K2 the lock-1 save, K3 the encounter-swirl BUSY predicate -- stock behaviour, read
# before the build). Every GM2 row's OLD prediction, one leg per launch, COOP_CALIBRATE=1: each leg reads the STAGE off the probe
# (`netsync.guestmenu` without `eq` = s179), so no s180 op is ever sent from S (the scenarios gate it themselves), every S leg row reads "not
# reached", and each launch MEASURES s179's shape -- the probe's `guestmenu` with `host` but no `eq` (S), the peer's kind 2 answered `older`
# with the host's players fingerprint unchanged (H), the seated guest's E1 refused by the census (D). The CAL row of each launch
# (S180-CAL / S180D-CAL) is the verdict. The K launches predict nothing red (engine-independent): K2-LOCK1 red DROPS TWE6's lock-1/3 half.
# THE DLL PIN is read from the install at run time (round_eq_lib.sh preflight old: stage 179, its sha16 recorded as the s179 pin; every
# leg re-reads it). Last, the first solo leg's proof block is recorded as s179's reference (ROUND_EQ_REF).
#   bash studies/field-coop/s180/round_eq_old.sh            (logs: .harness-runs/s180-round-eq/<stamp>-old/, summary.log there)
ROUND_EQ_KIND=old
. "$(dirname "$0")/round_eq_lib.sh"
preflight old duo h

# 1. the solo rows (coop_guest_menu_eq.py, the forced selftest role): 'proof' first (the reference block)
for l in $S_LEGS; do
  eq_solo OLD $l COOP_CALIBRATE=1
done
# 2. the host-crafted rows (this machine the host, coop_peer serve-guest the guest: kind 2 answered `older` on s179)
for l in $H_LEGS; do
  eq_h OLD $l COOP_CALIBRATE=1
done
# 3. the duo rows (a mirroring guest's E1 refused by the census)
for l in $D_LEGS; do
  eq_duo OLD $l COOP_CALIBRATE=1
done
# 4. the K reads (stock: k2 under [Battle] LockEquippedAbilities = 1, written and restored by round_eq_guard.py lockini)
for l in $K_LEGS; do
  eq_k OLD $l COOP_CALIBRATE=1
done
proof_reference
say "== all done (OLD on s179, the K reads). Next: the s180 deploy (the owner's go, FF9 closed), then round_eq_new.sh"
