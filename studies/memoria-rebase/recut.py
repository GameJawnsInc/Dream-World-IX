"""Re-cut the dwix patch stack onto a new upstream base, ONE COMMIT PER PATCH.

In the spike clone: `dwix-stack` holds the live stack as one commit per patch on the OLD base. This cherry-picks each of
those commits, in order, onto the NEW base (branch `rebased`), resolving every conflict region with a named rule (a rule
asserts its own assumptions and refuses anything it does not recognise), then folds each compile fix into the patch that
last touched the fixed lines (git blame on the old stack). It stops at the first region no rule accepts.

usage: python recut.py <new-base-ref> [--stop-after NAME]
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import conf  # noqa: E402  (parse/load: the conflict-region reader)

SPIKE = conf.SPIKE
OLD_BASE, OLD_TIP, NEW = "6b8bb2d5", "dwix-stack", sys.argv[1]
STOP = sys.argv[sys.argv.index("--stop-after") + 1] if "--stop-after" in sys.argv else None

A = "Assembly-CSharp/"
N = A + "Memoria/Netsync/"
EFF = "Memoria.DataPatchers.EffectiveFieldId(FF9StateSystem.Common.FF9.fldMapNo)"
RAW = "FF9StateSystem.Common.FF9.fldMapNo"
MAPNO = re.compile(r"(?<![A-Za-z])mapNo ==")


def git(*a, check=True, input=None):
    r = subprocess.run(["git", "-c", "core.safecrlf=false", *a], cwd=str(SPIKE), capture_output=True, input=input)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.decode('utf-8', 'replace')}")
    return r


# ---------------------------------------------------------------------------------------------------------------------
# RULES: f(o, b, t) -> resolved text.  o = the PATCH's side, b = the old pre-patch text, t = the NEW LANE's side
# (upstream's text plus every earlier patch as already ported). Each asserts what it relies on.
# ---------------------------------------------------------------------------------------------------------------------
def r_csproj_list(o, b, t):
    assert "<Compile Include=" in o and "AfterBuild" not in o and "AfterBuild" not in t
    return (t + "\n" + o) if t else o          # upstream's lines FIRST, so later appends to our block stay clean


def r_afterbuild_gone(o, b, t):
    assert "DWIXNoDeploy" in o and "AfterBuild" in b and "AfterBuild" not in t
    return t                                    # upstream removed the per-project Deploy: the gate has nothing to gate


def r_bundle(o, b, t):
    assert "ArmFileExists" in o and "SteamAPIRestartAppIfNecessary" in t
    comment = [l for l in o.split("\n") if l.strip().startswith("//")]
    out = t.replace("if (SteamSdkWrapper.SteamAPIRestartAppIfNecessary(",
                    "if (!Memoria.Harness.HarnessAgent.ArmFileExists() && SteamSdkWrapper.SteamAPIRestartAppIfNecessary(")
    assert out != t
    return "\n".join(comment + [out])


def r_bundle_try(o, b, t):
    assert "ArmFileExists" in o and t.strip() == "try"
    return "\n".join([l for l in o.split("\n") if l.strip().startswith("//")] + [t])


def r_ebin_loop(o, b, t):
    O, T = o.split("\n"), t.split("\n")
    assert "PPRINTF" in T[-1] and "s1.sid == 1" in O[-1]
    lead, body = [], O[:-1]
    if body and "getByteIP" in body[0]:         # the region reaches the opcode read: upstream's line replaces ours
        assert "getByteIP" in T[0]
        lead, body = [T[0]], body[1:]
    mid = [l.replace("LatchOp(s1)", "LatchOp(currentObject)").replace("OnOp(s1, a0)", "OnOp(currentObject, (Int32)opcode)")
           for l in body]
    assert not any(re.search(r"\b(s1|a0)\b", l.split("//")[0]) for l in mid), mid
    return "\n".join(lead + mid + [T[-1]])


def r_eff_wrap(o, b, t):
    assert o.replace(EFF, RAW) == b and o != b and t.count(RAW + " ==") == 1
    return t.replace(RAW + " ==", EFF + " ==")


def r_calc_value(o, b, t):
    assert "_calcValue" in t and "_v0" in o
    return o.replace("_v0", "_calcValue")


def r_calc_stack(o, b, t):
    assert "_calcStack.push(varCode);" in t and o.count("_s7.push(varCode);") == 1
    return o.replace("_s7.push(varCode);", "_calcStack.push(varCode);")


def r_doevent_jump(o, b, t):
    assert "netsync" in o
    if "return 4;" in o:
        assert "FLOW_STATE_JUMP_FIELD" in t
        return o.replace("return 4;", "return EventEngine.FLOW_STATE_JUMP_FIELD;")
    assert "return 5;" in o and "FLOW_STATE_JUMP_WORLD_MAP" in t
    return o.replace("return 5;", "return EventEngine.FLOW_STATE_JUMP_WORLD_MAP;")


def r_doevent_gate(o, b, t):
    assert o.replace("effMapNo ==", "mapNo ==") == b and o != b and MAPNO.search(t)
    return MAPNO.sub("effMapNo ==", t)


def r_start_events_sig(o, b, t):
    O = o.split("\n")
    assert O[-1].strip() == "public void StartEvents(Byte[] ebFileData)" and t.strip() == "public void StartEvents()"
    return "\n".join(O[:-1] + [t])


def r_start_events_body(o, b, t):
    assert "FF9TextTool.LocationName(this._ff9.fldMapNo);" in t and "FieldLocationName" in o
    return t.replace("FF9TextTool.LocationName(this._ff9.fldMapNo);",
                     "FF9TextTool.FieldLocationName(this._ff9.fldMapNo); // [ff9mapkit] own-id title (authored/override) else donor's (loc_name.mes is field-id-keyed)")


def r_collision(o, b, t):
    unwrapped = o.replace("(Int16)" + EFF, RAW).replace("Memoria.DataPatchers.EffectiveFieldId((Int32)" + RAW + ")", "(Int32)" + RAW).replace(EFF, RAW)
    assert unwrapped == b and o != b and t.count(RAW) == 1
    if "Int16 fldMapNo = " + RAW in t:
        return t.replace("Int16 fldMapNo = " + RAW, "Int16 fldMapNo = (Int16)" + EFF)
    return t.replace(RAW, EFF)


def r_fieldmap(o, b, t):
    assert "PlayerWindow.UpdateTitle();" in t and "EffectiveFieldId" in o
    return o.split("\n")[0] + "\n" + t.split("\n")[1]


def r_both_new(o, b, t):
    assert b == "" and o and t
    return o + "\n" + t


def r_honolulu_load(o, b, t):
    O, T = o.split("\n"), t.split("\n")
    assert "loadEventData" in O[0] and "loadEventData" in T[0] and "assetKeyName" in o
    return "\n".join([T[0]] + O[1:])


def r_honolulu_start(o, b, t):
    assert o.count("this.ee.StartEvents(map.evtPtr);") == 1 and "this.ee.StartEvents();" in t
    return o.replace("this.ee.StartEvents(map.evtPtr);", "this.ee.StartEvents();")


def r_posobj(o, b, t):
    assert "attatchTargetUid" in o and "attachTargetUid" in t and "net" in o
    return o.replace("attatchTargetUid", "attachTargetUid")


def r_sps_gate_gone(o, b, t):
    assert t == "" and "EffectiveFieldId" in o and "zOffset = 700" in o
    return ""


def r_wmscript(o, b, t):
    assert o.count("flag = true;") == 1 and "validateBattle = true;" in t
    return o.replace("flag = true;", "validateBattle = true;")


def r_battlehud(o, b, t):
    assert "unit.PlayerIndex" in t and "player.PlayerIndex" in o
    return o.replace("player.PlayerIndex", "unit.PlayerIndex").replace(
        "SelectViviMagicInsteadOfAttack_AutoAttack(player, enemy)", "SelectViviMagicInsteadOfAttack_AutoAttack(unit, enemy)")


FF9_CHOCOBO = """\
                        // [ff9mapkit s51] same law as the index-8 block below: the names cover the
                        // bundled prefab + a loose override at the REAL id only -- generalize the
                        // fallback to the actor's own model id and null-guard (a minted chocobo
                        // would NRE the world constructor otherwise).
                        GameObject go = ((Actor)posObj).wmActor?.gameObject;
                        if (go == null)
                            continue;
                        String looseRoot = posObj.model.ToString() + "(Clone)";
                        Transform mesh0 = go.transform.Find("GEO_SUB_W0_003(Clone)/mesh0");
                        if (mesh0 == null)
                            mesh0 = go.transform.Find("308(Clone)/mesh0") ?? go.transform.Find(looseRoot + "/mesh0");
                        Transform mesh1 = go.transform.Find("GEO_SUB_W0_003(Clone)/mesh1");
                        if (mesh1 == null)
                            mesh1 = go.transform.Find("308(Clone)/mesh1") ?? go.transform.Find(looseRoot + "/mesh1");
                        Transform mesh2 = go.transform.Find("GEO_SUB_W0_003(Clone)/mesh2");
                        if (mesh2 == null)
                            mesh2 = go.transform.Find("308(Clone)/mesh2") ?? go.transform.Find(looseRoot + "/mesh2");
                        if (mesh0 == null || mesh1 == null || mesh2 == null)
                            continue;
                        mesh0.GetComponent<Renderer>().material.mainTexture = ff9.world.CurrentChocoboTextures[1];
                        mesh1.GetComponent<Renderer>().material.mainTexture = ff9.world.CurrentChocoboTextures[0];
                        mesh2.GetComponent<Renderer>().material.mainTexture = ff9.world.CurrentChocoboTextures[2];"""

FF9_VEHICLE = """\
                    // [ff9mapkit s51] the two hardcoded names cover the bundled prefab and a loose
                    // override AT THE REAL id only -- a MINTED index-8 vehicle instantiates as
                    // "<mintId>(Clone)", both Finds miss, and the unguarded localPosition deref
                    // NRE'd EVERY FRAME (black screen; custom-vehicle rung 2, 2026-07-22).
                    // Generalize the fallback to the actor's OWN model id (the exact rule behind
                    // the "321(Clone)" special case) and null-guard the nudge.
                    WMActor wmActor8 = ((Actor)posObj).wmActor;
                    if (wmActor8 != null)
                    {
                        GameObject go = wmActor8.gameObject;
                        Transform transf = go.transform.Find("GEO_SUB_W0_008(Clone)");
                        if (transf == null)
                            transf = go.transform.Find("321(Clone)");
                        if (transf == null)
                            transf = go.transform.Find(posObj.model.ToString() + "(Clone)");
                        if (transf != null)
                            transf.localPosition = transf.localPosition.SetZ(1f);
                    }"""


def r_ff9_chocobo(o, b, t):
    assert "CurrentChocoboTextures" in t and "GEO_SUB_W0_003" in o and "looseRoot" in o
    return FF9_CHOCOBO


def r_ff9_vehicle(o, b, t):
    assert "GEO_SUB_W0_008" in t and "wmActor8" in o
    return FF9_VEHICLE


def r_ff9_events(o, b, t):
    O, T = o.split("\n"), t.split("\n")
    assert "StartEvents(map.evtPtr)" in O[-1] and T[-1].strip() == "eventEngine.StartEvents();"
    lead, body = [], O[:-1]
    if body and "loadEventData" in body[0]:     # the region reaches the load line: upstream's line replaces ours
        assert "loadEventData" in T[0]
        lead, body = [T[0]], body[1:]
    assert not any("loadEventData" in l or "StartEvents" in l for l in body), body
    return "\n".join(lead + body + [T[-1]])


def r_fldmcf(o, b, t):
    assert "DressedCharRow" in o and "ff9fieldMCFGetCharByID" in b
    return t                                    # upstream rewrote the service: the s141 hook is re-seated by POST below


def r_sbattle(o, b, t):
    if o == "":                                 # the patch re-indented this stretch (it matched as context): only upstream changed it
        assert "BattleStatus.Death" in t and "BattleStatus.Death" not in b
        return ""                               # ...its two new lines are re-seated in the indented body by POST below
    assert "netsync" in o or "emitDmgMot" in o or o.startswith(" " * 16), o[:200]
    if "BattleStatus.Death" in t and "BattleStatus.Death" not in o:
        O = o.split("\n")
        k = [i for i, l in enumerate(O) if l.strip() == "target.fig.info |= (UInt16)v.Target.Flags;"]
        assert len(k) == 1, k
        ind = O[k[0]][:len(O[k[0]]) - len(O[k[0]].lstrip())]
        O[k[0]:k[0]] = [ind + "if ((v.Context.AddedStatuses & BattleStatus.Death) != 0)", ind + "    v.Target.Flags &= ~CalcFlag.HpDamageOrHeal;"]
        return "\n".join(O)
    return o                                    # the try/finally wrap re-indents the body: upstream's brace-only change is dropped


RULES = {
    A + "Assembly-CSharp.csproj": [r_afterbuild_gone, r_csproj_list],
    "Memoria.Prime/Memoria.Prime.csproj": [r_afterbuild_gone],
    "UnityEngine.UI/UnityEngine.UI.csproj": [r_afterbuild_gone],
    A + "Global/Bundle/BundleSceneSelector.cs": [r_bundle_try, r_bundle],
    A + "Global/EBin.cs": [r_ebin_loop, r_eff_wrap, r_calc_stack, r_calc_value],
    A + "Global/Event/Engine/EventEngine.DoEventCode.cs": [r_doevent_gate, r_doevent_jump],
    A + "Global/Event/Engine/EventEngine.cs": [r_start_events_sig, r_start_events_body],
    A + "Global/Event/EventCollision.cs": [r_collision],
    A + "Global/Field/Map/FieldMap.cs": [r_fieldmap],
    A + "Global/Hono/HonoInputManager.cs": [r_both_new],
    A + "Global/Honolulu/HonoluluFieldMain.cs": [r_honolulu_load, r_honolulu_start],
    A + "Global/PosObj.cs": [r_posobj],
    A + "Global/SPS/SPSEffect.cs": [r_sps_gate_gone],
    A + "Global/TitleUI.cs": [r_both_new],
    A + "Global/WM/WMScriptDirector.cs": [r_wmscript],
    A + "Global/battle/BattleHUD/BattleHUD.Unity.cs": [r_battlehud],
    A + "Global/ff9/ff9.cs": [r_ff9_chocobo, r_ff9_vehicle, r_ff9_events],
    A + "Global/fldmcf.cs": [r_fldmcf],
    A + "Memoria/Battle/Calculator/SBattleCalculator.cs": [r_sbattle],
}
# a path the patch modifies but upstream DELETED: the hunk has nowhere to land
DROP_IF_DELETED = {A + "Global/Field/Map/FieldMapSPSExtraOffset.cs"}

# hunks whose anchor sits OUTSIDE the conflict region, re-seated right after the named patch: (relpath, old, new)
POST = {
    "s83-harness-agent.patch": [
        (A + "Global/Bundle/BundleSceneSelector.cs",
         "if (SteamSdkWrapper.SteamAPIRestartAppIfNecessary(SteamSdkWrapper.ApplicationSteamId))",
         "if (!Memoria.Harness.HarnessAgent.ArmFileExists() && SteamSdkWrapper.SteamAPIRestartAppIfNecessary(SteamSdkWrapper.ApplicationSteamId))")],
    "s40-netsync-diorama.patch": [
        (A + "Memoria/Battle/Calculator/SBattleCalculator.cs",
         "                    target.fig.info |= (UInt16)v.Target.Flags;\n",
         "                    if ((v.Context.AddedStatuses & BattleStatus.Death) != 0)\n"
         "                        v.Target.Flags &= ~CalcFlag.HpDamageOrHeal;\n"
         "                    target.fig.info |= (UInt16)v.Target.Flags;\n")],
    "s141-netsync-dress-polish.patch": [
        (A + "Global/fldmcf.cs",
         "                DMSMapChar charLight = fldmcf.GetCharLightByModelID(lightConfig, charActor.model);\n",
         "                DMSMapChar charLight = fldmcf.GetCharLightByModelID(lightConfig, charActor.model);\n"
         "                if (charActor.netDressSrc != 0) // [ff9mapkit netsync s141] a DRESSED body's own (rig) model has no row here: its SOURCE row before the default row\n"
         "                    charLight = Memoria.Netsync.NetSyncSelfDress.DressedCharRow(lightConfig, charActor, charLight);\n")],
}

# ---------------------------------------------------------------------------------------------------------------------
old = [l.split(" ", 1) for l in git("log", "--reverse", "--format=%H %s", f"{OLD_BASE}..{OLD_TIP}").stdout.decode().splitlines()]
order = {subj: i for i, (_, subj) in enumerate(old)}

# compile fixes: ONE final commit after the stack (folding them into early patches cascades conflicts into later ones)
fx = {}
exec((Path(__file__).parent / "fix1.py").read_text(encoding="utf-8"), fx)
PORT = "rebase-port-v2026.11.09"
print(f"{len(old)} patches; {len(fx['FIXES'])} compile fixes land in one final commit ({PORT})")


def edit(rel, o, n, want, why):
    text, crlf = conf.load(rel)
    if text.count(o) != want:
        sys.exit(f"STOP {why}: {rel}: want {want}, found {text.count(o)}: {o[:110]!r}")
    text = text.replace(o, n)
    (SPIKE / rel).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


git("checkout", "-q", "-f", "-B", "rebased", NEW)
git("clean", "-q", "-fd")
stats = {"clean": 0, "resolved": 0, "regions": 0, "dropped": [], "empty": [], "by_rule": {}, "touched": []}
for sha, subj in old:
    r = git("cherry-pick", "--no-commit", "--allow-empty", sha, check=False)
    st = git("status", "--porcelain").stdout.decode().splitlines()
    unmerged = [l for l in st if l[:2] in ("UU", "AA", "DU", "UD", "AU", "UA", "DD")]
    if r.returncode != 0 and not unmerged:
        sys.exit(f"STOP {subj}: cherry-pick failed with no unmerged path:\n{r.stderr.decode('utf-8', 'replace')[:800]}")
    n_here = 0
    for l in unmerged:
        code, rel = l[:2], l[3:]
        if code in ("DU", "UD") and rel in DROP_IF_DELETED:
            git("rm", "-q", "-f", "--", rel)
            stats["dropped"].append((subj, rel))
            continue
        if code != "UU" or rel not in RULES:
            sys.exit(f"STOP {subj}: no rule set for {code} {rel}")
        text, crlf = conf.load(rel)
        out, k = [], 0
        for p in conf.parse(text):
            if p[0] == "text":
                out.extend(p[1])
                continue
            t, b, o = "\n".join(p[1]), "\n".join(p[2]), "\n".join(p[3])
            res = None
            for rule in RULES[rel]:
                try:
                    res = rule(o, b, t)
                except (AssertionError, IndexError):
                    continue
                stats["by_rule"][rule.__name__] = stats["by_rule"].get(rule.__name__, 0) + 1
                break
            if res is None:
                print(f"STOP {subj}: no rule accepts region {k} of {rel}")
                for tag, side in (("PATCH", o), ("BASE", b), ("LANE", t)):
                    for ln in side.split("\n")[:40]:
                        print(f" {tag:5}| {ln[:210]}")
                sys.exit(3)
            if res != "":
                out.extend(res.split("\n"))
            k += 1
        res = "\n".join(out)
        (SPIKE / rel).write_bytes((res.replace("\n", "\r\n") if crlf else res).encode("utf-8"))
        n_here += k
    for rel, o, n in POST.get(subj, []):
        text, _ = conf.load(rel)
        if text.count(n) == 0:                                          # not already seated by a rule
            edit(rel, o, n, 1, f"{subj} POST")
    git("add", "-A")
    if n_here or unmerged:
        stats["resolved"] += 1
        stats["regions"] += n_here
        stats["touched"].append(f"{subj.split('-')[0]}:{n_here}")
    else:
        stats["clean"] += 1
    if git("diff", "--cached", "--quiet", check=False).returncode == 0:
        stats["empty"].append(subj)
    git("commit", "-q", "--allow-empty", "-m", subj)
    git("cherry-pick", "--quit", check=False)
    if STOP and subj == STOP:
        break

if not STOP:
    for rel, o, n, want in fx["FIXES"]:
        edit(rel, o, n, want, "PORT")
    git("add", "-A")
    git("commit", "-q", "-m", PORT)

print(f"clean {stats['clean']}, with conflicts {stats['resolved']} ({stats['regions']} regions)")
print("per patch:", " ".join(stats["touched"]))
print("rules used:", stats["by_rule"])
print("dropped (upstream deleted the file):", stats["dropped"])
print("EMPTY on the new base:", stats["empty"])
