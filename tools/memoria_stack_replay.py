#!/usr/bin/env python3
"""Replay the memoria-patches stack, per file, from the base commit -- diagnose, snapshot, or EMIT.

WHY: every patch capture in memoria-patches/README.md was gated by hand -- rebuild each file's
pre-round baseline by replaying its lineage, diff to live, apply forward and reverse, compare bytes.
It was done four times by hand for s83 alone and it produced a patch that LOOKED perfect and was
missing a hunk (the README's s83 row). This is that procedure as a tool, with the traps it learned
built in:

  * the DEAD patches (README: s12/s18/s21 never applied; s59 withdrawn; s35 retired; s63/s67 removed)
    are skipped -- applying s21 is what made s22/s37/s44 look fuzzy; without it the whole live stack
    lands at ZERO fuzz. s35/s63/s67 were reverse-applied OUT of the live tree, so replaying them
    reported a false DIFF on BGSCENE_DEF.cs / ff9.cs in every full-file audit;
  * base blobs are CRLF-matched to the autocrlf=true working tree; each patch SECTION's line endings
    are normalised to its target file's (the LF-stored s48 onto a CRLF file);
  * the s22-created DebugMenu blob is BOM-less while the live file carries a BOM -- a BOM is not a
    hunk any patch should own, so comparisons BOM-match; diag likewise EOL-matches an ALL-LF live file
    (BGSCENE_DEF.cs) and labels that row -- mixed endings stay a DIFF;
  * emitted patches are captured as BYTES with `core.autocrlf=false` for that one command (the global
    autocrlf=true clean-filters CRLF worktree files to LF and emits a patch that can never apply), with
    canonical `a/Assembly-CSharp/...` headers and a proper `/dev/null` header for a created file;
  * numbering is CAPTURE order, stack position can differ: POSITION_AFTER pins s84 after s57.

Modes:
  diag       replay and print, per file, whether the result equals LIVE (optionally after stripping
             known insertions from LIVE with --strip, a Python file defining STRIP = {path: [(old,new)]}).
  snapshot   replay (honouring --stop-after) and write the file set to OUT/snap-<label>/.
  emit       replay, then write a patch = diff(tree -> LIVE[stripped]) for --files to --emit-to.

  --skip a,b                extra patch names to skip
  --stop-after NAME         stop after that patch
  --insert-after NAME=PATH  apply PATH right after NAME (an uncaptured patch's stack position)
  --replace NAME=PATH       apply PATH instead of NAME (a regenerated patch, before installing it)
  --files a,b               the file set (default: the netsync / harness / dialog set below)
  --clone PATH              the Memoria source clone (default $MEMORIA_CLONE or C:\\gd\\FFIX\\Memoria)

Gate a capture the way the README rows do: `emit` it, `snapshot` its baseline, `git apply --check` +
`patch -p1 -F0 --dry-run` onto the snapshot, `git apply -R --check` against the clone, then `diag`
with the patch installed -- every file must print `==`.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PATCHES = REPO / "memoria-patches"
# Pinned to the README's RETIRED/REMOVED/WITHDRAWN + "Superseded" rows by test_memoria_stack_replay.py.
DEAD = {"s12-engine-edits.patch", "s18-field-reload-hotkey.patch", "s21-dev-hotkeys-f6-f10.patch",  # never applied
        "s59-debug-warp-settle.patch",      # withdrawn the same day
        "s35-overlay-texture-cache.patch",  # retired, reverted out of BGSCENE_DEF.cs
        "s63-world-scene-probe.patch",      # probe, removed from ff9.cs (its headers do not even parse)
        "s67-rig-probe.patch"}              # probe, removed from ff9.cs at ladder close
BOM = b"\xef\xbb\xbf"

DEFAULT_FILES = [
    "Assembly-CSharp/Global/Dialog/Dialog.cs",
    "Assembly-CSharp/Global/Dialog/DialogManager.cs",
    "Assembly-CSharp/Global/Event/EventCollision.cs",
    "Assembly-CSharp/Global/UI/UIKey/UIKeyTrigger.cs",
    "Assembly-CSharp/Global/UI/UIKey/Ff9mkDebugMenu.cs",
    "Assembly-CSharp/Global/Hono/HonoInputManager.cs",
    "Assembly-CSharp/Global/TitleUI.cs",
    "Assembly-CSharp/Global/Bundle/BundleSceneSelector.cs",
    "Assembly-CSharp/UnityXInput/Input.cs",
    "Assembly-CSharp/Memoria/Harness/HarnessAgent.cs",
    "Assembly-CSharp/Memoria/Data/ff9item.2.cs",  # [s180] CoopItemAchievement wrapper
    "Assembly-CSharp/Memoria/Netsync/NetSyncClient.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncSocket.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncRelay.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncState.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncField.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncBattle.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncDiorama.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncParty.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncVisitor.cs",
    # [ff9mapkit netsync s133] the battle hook sites: btl_cmd.cs (s101's containment backstop; s133's START / describe check /
    # END) and btlseq.cs / btl_vfx.cs (s133's scripted START and DescribeCommandVfx) -- so the default diag checks them too
    "Assembly-CSharp/Global/btl_cmd.cs",
    "Assembly-CSharp/Global/btlseq.cs",
    "Assembly-CSharp/Global/btl_vfx.cs",
    # [ff9mapkit netsync s134] the guest action replay: its new file (NetSyncDiorama.Replay.cs, a created file -- the replay starts it
    # from /dev/null) and the csproj that compiles it, plus its stock hook sites -- btl_util.cs (the busy / command-motion hooks),
    # UnifiedBattleSequencer.cs (the guarded loop, the camera parity, the song note, SetVariable's command), BattleActionCode.cs
    # (SetVariable's replay filter), SBattleCalculator.cs (the tripwire) and SFXData.cs (an aborted replay's dropped SFX:
    # LoadLoop's guard, DropForReplay)
    "Assembly-CSharp/Memoria/Netsync/NetSyncDiorama.Replay.cs",
    "Assembly-CSharp/Assembly-CSharp.csproj",
    "Assembly-CSharp/FF9/btl_util.cs",
    "Assembly-CSharp/Memoria/Battle/SFX/UnifiedBattleSequencer.cs",
    "Assembly-CSharp/Memoria/Battle/SFX/BattleActionCode.cs",
    "Assembly-CSharp/Memoria/Battle/Calculator/SBattleCalculator.cs",
    "Assembly-CSharp/Memoria/Battle/SFX/SFXData.cs",
    # [ff9mapkit netsync s140] the guest dresses itself: its new file (NetSyncSelfDress.cs, created from /dev/null) and its stock hook
    # sites -- DoEventCode.cs (DefinePlayerCharacter, SetModel, the loco setters, RunAnimation), PosObj.cs (netSelfDress / netDressSrc
    # and PosObj.copy), updateModelsToBeAdded.cs (the warm-return re-attach) and DoCalcOperationExt.cs (the B_FRAME law) -- so a stale
    # or mixed hunk in any of them cannot pass diag
    "Assembly-CSharp/Global/Event/Engine/EventEngine.DoEventCode.cs",
    "Assembly-CSharp/Global/PosObj.cs",
    "Assembly-CSharp/Global/Event/Engine/EventEngine.updateModelsToBeAdded.cs",
    "Assembly-CSharp/Global/Event/Engine/EventEngine.DoCalcOperationExt.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncSelfDress.cs",
    # [ff9mapkit netsync s141] the dress polish's stock hook sites not yet listed -- fldmcf.cs (the dressed body's mapconfig row: the
    # FIRST netsync patch to touch it), FF9Snd.cs (the footstep witness in ff9fieldSoundCharService's match branch) and
    # HonoluluFieldMain.cs (the per-load reset beside the stock footstep-table reset) -- so a stale or mixed hunk cannot pass diag
    # (DoEventCode.cs, NetSyncSelfDress.cs, NetSyncClient.cs and HarnessAgent.cs are listed above; fldchar.cs / geo.cs are untouched)
    "Assembly-CSharp/Global/fldmcf.cs",
    "Assembly-CSharp/Global/ff9/Snd/FF9Snd.cs",
    "Assembly-CSharp/Global/Honolulu/HonoluluFieldMain.cs",
    # [ff9mapkit netsync s144] world-map co-op's sites not yet listed -- NetSyncDialog.cs (section 7's b6 / b7), ff9.cs (the world
    # freeze at the one movement-input dispatcher), WorldHUD.cs (the full map and its autopilot refused) and WMScriptDirector.cs (the
    # world battle verb's one-shot and the world-scene Ensure: the FIRST netsync patch to touch it) -- so a stale or mixed hunk in
    # any of them cannot pass diag
    "Assembly-CSharp/Memoria/Netsync/NetSyncDialog.cs",
    "Assembly-CSharp/Global/ff9/ff9.cs",
    "Assembly-CSharp/Global/World/WorldHUD.cs",
    "Assembly-CSharp/Global/WM/WMScriptDirector.cs",
    # [ff9mapkit netsync s145] battles from the world map's stock site not yet listed -- AllSoundDispatchPlayer.cs (the harness's music
    # INSTANCE witness, NetSyncMusicSoundId: the FIRST netsync patch to touch it; s65's fork gate touched it before) -- so a stale or
    # mixed hunk in it cannot pass diag
    "Assembly-CSharp/Global/AllSoundDispatchPlayer.cs",
    # [ff9mapkit netsync s156] guest traversal: its three new files (created from /dev/null; the table is the kit's generator output)
    # and its stock hook sites not yet listed -- EBin.cs (the op and GLOB trip wires) and ProcessEvents.cs (the flight's Tick)
    "Assembly-CSharp/Memoria/Netsync/NetSyncGuestLocal.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncGuestLocal.SelfTest.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncGuestLocalTable.cs",
    "Assembly-CSharp/Global/EBin.cs",
    "Assembly-CSharp/Global/Event/Engine/EventEngine.ProcessEvents.cs",
    # [ff9mapkit netsync s158] the party-scene step-out: its new file (created from /dev/null); every stock hook site it touches
    # (ProcessEvents.cs's SetRenderer, PosObj.cs, NetSyncSelfDress.cs, NetSyncClient.cs, NetSyncBattle.cs, HarnessAgent.cs, the
    # csproj) is listed above
    "Assembly-CSharp/Memoria/Netsync/NetSyncStepOut.cs",
    # [ff9mapkit netsync s161] the ATE relay: its new file (created from /dev/null) and its one stock hook site not yet listed -- ETb.cs
    # (NewMesWin's window hook: the first netsync patch to touch it; s65's fork gate touched it before); NetSyncClient.cs, NetSyncField.cs, NetSyncDialog.cs,
    # NetSyncStepOut.cs, NetSyncBattle.cs, HarnessAgent.cs and the csproj are listed above
    "Assembly-CSharp/Memoria/Netsync/NetSyncAte.cs",
    "Assembly-CSharp/Global/ETb/ETb.cs",
    # [ff9mapkit netsync s163] the speed mirror: its new file (created from /dev/null) and its one stock hook site not yet listed --
    # SettingsState.cs (the FastForwardFactor getter's mirror term + the speedmode seam; s37 and s40 touched it before, unlisted);
    # NetSyncState.cs, NetSyncAte.cs, NetSyncStepOut.cs, NetSyncBattle.cs, NetSyncClient.cs, HarnessAgent.cs and the csproj are listed above
    "Assembly-CSharp/Memoria/Netsync/NetSyncSpeed.cs",
    "Assembly-CSharp/Global/SettingsState.cs",
    # [ff9mapkit netsync s164] the field-swap timing round: its two new files (created from /dev/null) and its one stock hook site
    # not yet listed -- SceneDirector.cs (the follow fade's NetSyncReadFade read); NetSyncClient.cs, NetSyncDialog.cs, NetSyncAte.cs,
    # NetSyncSocket.cs, NetSyncRelay.cs, NetSyncState.cs, NetSyncBattle.cs, HarnessAgent.cs, Ff9mkDebugMenu.cs and the csproj are listed above;
    # so is NetSyncStepOut.cs (s158's entry: the arrival guard's one StartRule hunk and its header paragraph)
    "Assembly-CSharp/Memoria/Netsync/NetSyncSwap.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncFollowFade.cs",
    "Assembly-CSharp/Assets/Scripts/Common/SceneDirector.cs",
    # [ff9mapkit netsync s165] the world-map guest follow-out: its two new files (created from /dev/null) and its one stock hook site
    # not yet listed -- SaveLoadUI.cs (R4, the save guard at both Save sites: the FIRST netsync patch to touch it); NetSyncClient.cs,
    # NetSyncField.cs, NetSyncFollowFade.cs, NetSyncState.cs, NetSyncBattle.cs, HarnessAgent.cs, UIKeyTrigger.cs, ff9.cs (the world
    # seam), WorldHUD.cs (the dot's hook), WMScriptDirector.cs (the dot's HonoAwake hide), EventEngine.DoEventCode.cs (the host's
    # WMAPJUMP line) and the csproj are listed above
    "Assembly-CSharp/Memoria/Netsync/NetSyncWorldFollow.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncWorldDot.cs",
    "Assembly-CSharp/Global/SaveLoadUI.cs",
    # [ff9mapkit netsync s166] world-map co-op round A: its two new files (created from /dev/null); every stock hook site it touches
    # (WMScriptDirector.cs's world-load backstops: the world ghost's HideNow and the kit-cell close's re-arm; Ff9mkDebugMenu.cs,
    # HarnessAgent.cs, NetSyncClient.cs, NetSyncSocket.cs, NetSyncRelay.cs, NetSyncField.cs, NetSyncBattle.cs, NetSyncWorldFollow.cs,
    # NetSyncWorldDot.cs and the csproj) is listed above
    "Assembly-CSharp/Memoria/Netsync/NetSyncWorldWalk.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncWorldGhost.cs",
    # [ff9mapkit netsync s167] world-map co-op round B (the guest's free walk): no new file; the two stock world-mesh readers its
    # fingerprint's c2 hooks (the CRC over the bytes the engine itself read: s34 + s74's WorldMeshOverride.cs, s92's
    # CustomFormCells.cs) were never in this set; every other site it touches (WorldHUD.cs, ff9.cs, WMScriptDirector.cs,
    # SceneDirector.cs, Ff9mkDebugMenu.cs, HarnessAgent.cs, NetSyncClient.cs, NetSyncField.cs, NetSyncSocket.cs, NetSyncRelay.cs,
    # NetSyncState.cs, NetSyncWorldDot.cs, NetSyncWorldWalk.cs) is listed above
    "Assembly-CSharp/Memoria/World/WorldMeshOverride.cs",
    "Assembly-CSharp/Memoria/World/CustomFormCells.cs",
    # [ff9mapkit netsync s168] the guest's main menu, rung 0 (studies/field-coop/S168-DESIGN.md): its two new files (created
    # from /dev/null: the menu's pure core + proof, and the seat bracket extracted from the diorama, W1a) and its eight stock
    # hook sites never in this set -- UIManager.cs (the one door, the scene-load end), MainMenuUI.cs (SetMasterSkill skipped while
    # seated), EquipUI.cs / AbilityUI.cs / ItemUI.cs (the view-only census refusals), EventEngine.cs (the autosave term),
    # JsonParser.cs (the load epoch) and AchievementManager.cs (the achievement hold); no patch touched JsonParser.cs, EquipUI.cs
    # or AbilityUI.cs before. Every other site it touches (NetSyncClient.cs, NetSyncField.cs, NetSyncDiorama.cs,
    # NetSyncWorldWalk.cs, NetSyncParty.cs, NetSyncState.cs, NetSyncVisitor.cs, NetSyncAte.cs, NetSyncBattle.cs, HarnessAgent.cs,
    # UIKeyTrigger.cs, SceneDirector.cs and the csproj) is listed above
    "Assembly-CSharp/Memoria/Netsync/NetSyncGuestMenu.cs",
    "Assembly-CSharp/Memoria/Netsync/NetSyncSeatBracket.cs",
    "Assembly-CSharp/Global/UI/UIManager.cs",
    "Assembly-CSharp/Global/MainMenuUI.cs",
    "Assembly-CSharp/Global/EquipUI.cs",
    "Assembly-CSharp/Global/AbilityUI.cs",
    "Assembly-CSharp/Global/ItemUI.cs",
    "Assembly-CSharp/Global/Event/Engine/EventEngine.cs",
    "Assembly-CSharp/Global/JsonParser.cs",
    "Assembly-CSharp/Assets/SiliconSocial/AchievementManager.cs",
]

# [ff9mapkit netsync s157] GENERATED files are only ever replaced WHOLE (the kit renders them from a JSON twin; their pins
# catch a hand edit or a stale render): `emit` writes a created one from /dev/null as before, and a changed one as ONE hunk
# that removes every old line and adds every new one, no context line -- so the newest patch carrying it holds the whole file
# (test_guest_traversal_table.py's whole-lineage pin reads exactly that shape).
WHOLE_FILES = {"Assembly-CSharp/Memoria/Netsync/NetSyncGuestLocalTable.cs"}

# Same-number ties, pinned explicitly.
TIE_ORDER = {
    "s48-debug-vehicle-rows.patch": 0, "s48-sfx-output-capture.patch": 1,
    "s83-debug-flag-batch-keyitem.patch": 0, "s83-harness-agent.patch": 1,
}
# Numbering is CAPTURE order; stack position can differ. s84 (F3, built 2026-07-23 night, captured
# 2026-09-04) replays right after s57 -- before s58 -- because s83's DebugMenu/UIKeyTrigger hunks were
# captured from a tree that already carried F3.
POSITION_AFTER = {"s84-netsync-dialogue-lockstep.patch": "s57-netsync-transition-intent.patch"}


def base_commit():
    p = PATCHES / "BASE_COMMIT"
    if p.exists():
        m = re.search(r"(?m)^\s*([0-9a-f]{7,40})\s*$", p.read_text(encoding="utf-8", errors="replace"))
        if m:
            return m.group(1)
    return "6b8bb2d5"


def stack():
    names = [p.name for p in PATCHES.glob("s*.patch")]
    def key(n):
        m = re.match(r"s(\d+)", n)
        return (int(m.group(1)), TIE_ORDER.get(n, 0), n)
    ordered = sorted(names, key=key)
    for moved, anchor in POSITION_AFTER.items():
        if moved in ordered and anchor in ordered:
            ordered.remove(moved)
            ordered.insert(ordered.index(anchor) + 1, moved)
    return ordered


SECTION_RE = re.compile(rb"(?m)^diff --git ")


def sections(patch_bytes):
    starts = [m.start() for m in SECTION_RE.finditer(patch_bytes)]
    if not starts:
        starts = [m.start() for m in re.finditer(rb"(?m)^--- (?:a/|/dev/null)", patch_bytes)]
    out = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(patch_bytes)
        sec = patch_bytes[s:e]
        m = re.search(rb"(?m)^\+\+\+ (?:b/)?(\S+)", sec)
        path = m.group(1).decode("utf-8", "replace") if m else None
        out.append((path, sec))
    return out


def normalise_eol(sec, target_crlf):
    has_crlf = b"\r\n" in sec
    if target_crlf and not has_crlf:
        return sec.replace(b"\n", b"\r\n")
    if not target_crlf and has_crlf:
        return sec.replace(b"\r\n", b"\n")
    return sec


def git(*args, cwd, check=True, input=None):
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, input=input)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed:\n{r.stderr.decode('utf-8', 'replace')}")
    return r


class Replay:
    def __init__(self, clone, files, out):
        self.clone = clone
        self.files = files
        self.out = out
        self.base = base_commit()
        self.work = out / "tree"

    def base_blob(self, path):
        r = git("show", f"{self.base}:{path}", cwd=self.clone, check=False)
        if r.returncode != 0:
            return None
        b = r.stdout
        if b"\r\n" not in b:
            b = b.replace(b"\n", b"\r\n")
        return b

    def materialise(self):
        if self.work.exists():
            shutil.rmtree(self.work)
        self.work.mkdir(parents=True)
        git("init", "-q", cwd=self.work)
        git("config", "core.autocrlf", "false", cwd=self.work)
        git("config", "core.safecrlf", "false", cwd=self.work)
        present = 0
        for f in self.files:
            b = self.base_blob(f)
            if b is None:
                continue
            p = self.work / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
            present += 1
        return present

    def apply(self, name, raw):
        secs = [(p, s) for p, s in sections(raw) if p in self.files]
        if not secs:
            return None
        filtered = b""
        for p, s in secs:
            tgt = self.work / p
            target_crlf = (b"\r\n" in tgt.read_bytes()) if tgt.exists() else (b"\r\n" in s)
            filtered += normalise_eol(s, target_crlf)
        touched = ", ".join(Path(p).name for p, _ in secs)
        r = git("apply", "--binary", "--whitespace=nowarn", "-p1", "-", cwd=self.work, check=False, input=filtered)
        if r.returncode == 0:
            return f"ok    {name}: {touched}"
        pf = self.out / "current.patch"
        pf.write_bytes(filtered)
        r2 = subprocess.run(["patch", "-p1", "--binary", "-F3", "-s", "-f", "--no-backup-if-mismatch",
                             "-i", str(pf)], cwd=str(self.work), capture_output=True)
        if r2.returncode != 0:
            print(f"FAIL  {name}: {touched}\n  git apply: {r.stderr.decode('utf-8', 'replace').strip()}\n"
                  f"  patch -F3: {(r2.stdout + r2.stderr).decode('utf-8', 'replace').strip()}")
            sys.exit(2)
        return f"FUZZ  {name}: {touched}  (git apply refused; GNU patch -F3 landed it)"

    def live(self, f, strip):
        lb = (self.clone / f).read_bytes()
        for old, new in strip.get(f, []):
            eol = b"\r\n" if b"\r\n" in lb else b"\n"
            o = old.replace("\n", "\r\n").encode() if eol == b"\r\n" else old.encode()
            n = new.replace("\n", "\r\n").encode() if eol == b"\r\n" else new.encode()
            if lb.count(o) != 1:
                sys.exit(f"strip anchor occurs {lb.count(o)}x in {f}")
            lb = lb.replace(o, n)
        return lb


def bom_match(tree_bytes, live_bytes):
    if live_bytes.startswith(BOM) and not tree_bytes.startswith(BOM):
        return BOM + tree_bytes
    return tree_bytes


def eol_match(tree_bytes, live_bytes):
    """diag only: an ALL-LF live file (BGSCENE_DEF.cs, a text-mode write -- README b18 note) against
    the all-CRLF replay compares EOL-matched, like the BOM. Mixed endings are not matched: still a DIFF."""
    if (live_bytes.count(b"\r") == 0 and b"\r\n" in tree_bytes
            and tree_bytes.count(b"\r") == tree_bytes.count(b"\r\n") == tree_bytes.count(b"\n")):
        return tree_bytes.replace(b"\r\n", b"\n"), True
    return tree_bytes, False


def emit_section(out, lhs_dir, rhs_dir, f, tree_bytes, live_bytes, created):
    for d, data in ((lhs_dir, tree_bytes), (rhs_dir, live_bytes)):
        q = d / f
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(data)
    r = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false",
                        "diff", "--no-index", "--binary", str(lhs_dir / f), str(rhs_dir / f)],
                       capture_output=True, cwd=str(out))
    d = r.stdout
    if not d:
        return b""
    lines = d.split(b"\n")
    seen_minus = seen_plus = False
    for i, ln in enumerate(lines):
        if ln.startswith(b"diff --git "):
            lines[i] = b"diff --git a/" + f.encode() + b" b/" + f.encode()
            if created:
                lines.insert(i + 1, b"new file mode 100644")
        elif not seen_minus and ln.startswith(b"--- "):
            lines[i] = (b"--- /dev/null" if created else b"--- a/" + f.encode()); seen_minus = True
        elif not seen_plus and ln.startswith(b"+++ "):
            lines[i] = b"+++ b/" + f.encode(); seen_plus = True
        if seen_minus and seen_plus:
            break
    return b"\n".join(lines)


def whole_section(f, tree_bytes, live_bytes):
    """[ff9mapkit netsync s157] One section replacing ``f`` WHOLE (WHOLE_FILES): every old line removed, every new line added,
    ONE hunk, no context. Each line keeps its own ending (a CRLF file's lines end CR LF in the patch, as git emits them under
    core.autocrlf=false); a side with no final newline gets git's marker after its last line. b"" when nothing changed."""
    if tree_bytes == live_bytes:
        return b""
    old = re.findall(rb"[^\n]*\n|[^\n]+$", tree_bytes)   # LF-terminated lines: a bare CR stays inside its line, as git keeps it
    new = re.findall(rb"[^\n]*\n|[^\n]+$", live_bytes)

    def side(sign, lines):
        out = b"".join(sign + ln for ln in lines)
        if lines and not lines[-1].endswith(b"\n"):
            out += b"\n\\ No newline at end of file\n"
        return out

    def rng(lines):
        return b"%d,%d" % (1 if lines else 0, len(lines))

    fb = f.encode()
    head = (b"diff --git a/" + fb + b" b/" + fb + b"\n--- a/" + fb + b"\n+++ b/" + fb
            + b"\n@@ -" + rng(old) + b" +" + rng(new) + b" @@\n")
    return head + side(b"-", old) + side(b"+", new)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["diag", "snapshot", "emit"])
    ap.add_argument("--stop-after", default=None)
    ap.add_argument("--skip", default="")
    ap.add_argument("--insert-after", action="append", default=[])
    ap.add_argument("--replace", action="append", default=[])
    ap.add_argument("--files", default=None)
    ap.add_argument("--clone", default=os.environ.get("MEMORIA_CLONE", r"C:\gd\FFIX\Memoria"))
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "memoria-stack-replay"))
    ap.add_argument("--strip", default=None)
    ap.add_argument("--emit-to", default=None)
    ap.add_argument("--label", default="snap")
    args = ap.parse_args()

    files = [f for f in args.files.split(",") if f] if args.files else list(DEFAULT_FILES)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rp = Replay(Path(args.clone), files, out)
    skip = set(DEAD) | {s for s in args.skip.split(",") if s}
    inserts = dict(kv.split("=", 1) for kv in args.insert_after)
    replaces = dict(kv.split("=", 1) for kv in args.replace)

    present = rp.materialise()
    print(f"base {rp.base}: {present} tracked files materialised, {len(files) - present} start from /dev/null; "
          f"skipping {sorted(skip)}")
    for name in stack():
        if name in skip:
            continue
        src = Path(replaces[name]) if name in replaces else (PATCHES / name)
        line = rp.apply(name + (f" (REPLACED by {src.name})" if name in replaces else ""), src.read_bytes())
        if line:
            print(line)
        if name in inserts:
            ins = Path(inserts[name])
            line = rp.apply(f"{ins.name} (inserted after {name})", ins.read_bytes())
            print(line or f"skip  {ins.name}: touches none of the file set")
        if args.stop_after and name == args.stop_after:
            break

    strip = {}
    if args.strip:
        ns = {"__file__": str(Path(args.strip).resolve())}
        exec(Path(args.strip).read_text(encoding="utf-8"), ns)
        strip = ns["STRIP"]

    if args.mode == "snapshot":
        snap = out / f"snap-{args.label}"
        if snap.exists():
            shutil.rmtree(snap)
        for f in files:
            p = rp.work / f
            if p.exists():
                q = snap / f
                q.parent.mkdir(parents=True, exist_ok=True)
                q.write_bytes(p.read_bytes())
        print(f"snapshot written: {snap}")
        return

    if args.mode == "emit":
        if not args.emit_to:
            sys.exit("emit needs --emit-to")
        lhs, rhs = out / "emit-a", out / "emit-b"
        for d in (lhs, rhs):
            if d.exists():
                shutil.rmtree(d)
        patch = b""
        for f in files:
            created = not (rp.work / f).exists()
            tb = b"" if created else (rp.work / f).read_bytes()
            lb = rp.live(f, strip)
            if f in WHOLE_FILES and not created:                 # [ff9mapkit netsync s157] a generated file: WHOLE
                sec = whole_section(f, bom_match(tb, lb), lb)
            else:
                sec = emit_section(out, lhs, rhs, f, bom_match(tb, lb), lb, created)
            if not sec:
                print(f"  (no delta) {f}")
            patch += sec
        Path(args.emit_to).write_bytes(patch)
        print(f"emitted {args.emit_to}: {len(patch)} bytes, {patch.count(b'diff --git')} file(s), "
              f"{patch.count(b'No newline')} no-newline marker(s)")
        return

    print("\nresidual vs LIVE" + (" (after stripping the known insertions)" if strip else "") + ":")
    exact = eol_matched = 0
    for f in files:
        p = rp.work / f
        if not (rp.clone / f).exists():
            print(f"  {f}: not in the live tree")
            continue
        lb = rp.live(f, strip)
        rb, eol = eol_match(bom_match(p.read_bytes() if p.exists() else b"", lb), lb)
        if rb == lb:
            exact += 1
            eol_matched += eol
            print(f"  ==   {f}" + ("  (live copy is all-LF; compared EOL-matched)" if eol else ""))
        else:
            (out / "live").mkdir(exist_ok=True)
            (out / "live" / Path(f).name).write_bytes(lb)
            r = subprocess.run(["git", "diff", "--no-index", "--stat", str(p), str(out / "live" / Path(f).name)],
                               capture_output=True)
            stat = r.stdout.decode("utf-8", "replace").strip().splitlines()[-1] if r.stdout else "?"
            print(f"  DIFF {f}: {stat}")
    print(f"{exact} of {len(files)} files byte-exact" + (f" ({eol_matched} EOL-matched)" if eol_matched else ""))
    sys.exit(0 if exact == len(files) else 1)


if __name__ == "__main__":
    main()
