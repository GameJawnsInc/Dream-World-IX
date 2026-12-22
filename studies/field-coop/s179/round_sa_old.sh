#!/usr/bin/env bash
# s179 ROUND SA -- OLD, measured on the LIVE s178 BEFORE the s179 deploy (the first s179 deploy replaces it, and OLD can no longer be
# measured after). Every GM1 row's OLD prediction, one leg per launch, COOP_CALIBRATE=1: each leg reads the STAGE off the probe
# (`netsync.guestmenu` without `host` = s178), so no s179 op is ever sent (the scenarios gate it themselves), every leg row reads "not
# reached", and each launch MEASURES s178's shape -- the probe's `guestmenu` with no `host` / `sa` block (S, H), the seated guest's A1
# refused by the s168 census (D). The CAL row of each launch (S179-CAL / S179D-CAL) is the verdict.
# THE DLL PIN is read from the install at run time (round_sa_lib.sh preflight old: stage 168, its sha16 recorded as the s178 pin; every
# leg re-reads it). Last, the first solo leg's proof block is recorded as s178's reference (ROUND_SA_REF).
#   bash studies/field-coop/s179/round_sa_old.sh            (logs: .harness-runs/s179-round-sa/<stamp>-old/, summary.log there)
ROUND_SA_KIND=old
. "$(dirname "$0")/round_sa_lib.sh"
preflight old duo h

# 1. the solo rows (coop_guest_menu_sa.py, the forced selftest role): 'proof' first (the reference block)
for l in $S_LEGS; do
  sa_solo OLD $l COOP_CALIBRATE=1
done
# 2. the host-crafted rows (this machine the host, coop_peer serve-guest the guest)
for l in $H_LEGS; do
  sa_h OLD $l COOP_CALIBRATE=1
done
# 3. the duo rows (a mirroring guest's A1 refused by the s168 census)
for l in $D_LEGS; do
  sa_duo OLD $l COOP_CALIBRATE=1
done
proof_reference
say "== all done (OLD on s178). Next: the s179 deploy (the owner's go, FF9 closed), then round_sa_new.sh"
