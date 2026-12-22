"""s179 offline proof: VERBATIM member extraction from the live clone into stubs/gen_*.cs, to a compile fixpoint.

The proof compiles the three selftest files (src/) whole, a few small leaf files whole (real/), and -- for every other class
they touch -- only the members the compiler asks for, copied byte-for-byte from the clone (stubs/gen_*.cs). Members that
must not be pulled (they reach Unity / live state) get a hand stub in stubs/manual_*.cs listed in MANUAL below.

  py gen_stubs.py            regenerate + compile to a fixpoint (writes stubs/gen_*.cs, wanted.json, build.log)
"""
import json
import os
import re
import subprocess
import sys

import csmembers as C
NotSupportedException = None

HERE = os.path.dirname(os.path.abspath(__file__))
A = "C:/gd/FFIX/Memoria/Assembly-CSharp/"
N = A + "Memoria/Netsync/"

# class -> (source file, namespace or None, declared header, extra usings)
SPEC = {
    "NetSyncWorldFollow": (N + "NetSyncWorldFollow.cs", "Memoria.Netsync", "internal static class NetSyncWorldFollow"),
    "NetSyncField": (N + "NetSyncField.cs", "Memoria.Netsync", "public static class NetSyncField"),
    "NetSyncDialog": (N + "NetSyncDialog.cs", "Memoria.Netsync", "internal sealed class NetSyncDialog"),
    "NetSyncVisitor": (N + "NetSyncVisitor.cs", "Memoria.Netsync", "public static class NetSyncVisitor"),
    "NetSyncSwap": (N + "NetSyncSwap.cs", "Memoria.Netsync", "public static class NetSyncSwap"),
    "NetSyncClient": (N + "NetSyncClient.cs", "Memoria.Netsync", "public sealed partial class NetSyncClient"),
    "NetSyncBattle": (N + "NetSyncBattle.cs", "Memoria.Netsync", "internal static partial class NetSyncBattle"),
    "NetSyncDiorama": (N + "NetSyncDiorama.cs", "Memoria.Netsync", "internal static partial class NetSyncDiorama"),
    "NetSyncWorldDot": (N + "NetSyncWorldDot.cs", "Memoria.Netsync", "internal static class NetSyncWorldDot"),
    "NetSyncWorldGhost": (N + "NetSyncWorldGhost.cs", "Memoria.Netsync", "internal static class NetSyncWorldGhost"),
    "NetSyncStepOut": (N + "NetSyncStepOut.cs", "Memoria.Netsync", "internal static class NetSyncStepOut"),
    "NetSyncAte": (N + "NetSyncAte.cs", "Memoria.Netsync", "internal static class NetSyncAte"),
    "NetSyncSpeed": (N + "NetSyncSpeed.cs", "Memoria.Netsync", "internal static class NetSyncSpeed"),
    "NetSyncFollowFade": (N + "NetSyncFollowFade.cs", "Memoria.Netsync", "internal static class NetSyncFollowFade"),
    "NetSyncEnd": (N + "NetSyncEnd.cs", "Memoria.Netsync", "internal static class NetSyncEnd"),
    "NetSyncSelfDress": (N + "NetSyncSelfDress.cs", "Memoria.Netsync", "internal static class NetSyncSelfDress"),
    "NetSyncRelay": (N + "NetSyncRelay.cs", "Memoria.Netsync", "internal static class NetSyncRelay"),
    "PLAYER": (A + "Global/PLAYER.cs", None, ""),
    "FF9StateGlobal": (A + "Global/ff9/State/FF9StateGlobal.cs", None, ""),
    "UIManager": (A + "Global/UI/UIManager.cs", None, ""),
    "QuadMistCard": (A + "Global/Quad/Mist/Card/QuadMistCard.cs", None, ""),
    "NetSyncState": (N + "NetSyncState.cs", "Memoria.Netsync", ""),
    "NetSyncParty": (N + "NetSyncParty.cs", "Memoria.Netsync", ""),
    "NetSyncWire": (N + "NetSyncSocket.cs", "Memoria.Netsync", ""),
    "NetSyncWirePeer": (N + "NetSyncSocket.cs", "Memoria.Netsync", ""),
    "NetSyncFrames": (N + "NetSyncSocket.cs", "Memoria.Netsync", ""),
    "NetSyncSocket": (N + "NetSyncSocket.cs", "Memoria.Netsync", ""),
    "RemoteState": (N + "NetSyncSocket.cs", "Memoria.Netsync", ""),
    "StateProbe": (N + "NetSyncSocket.cs", "Memoria.Netsync", ""),
    "ff9play": (A + "Global/ff9play.cs", None, ""),
    "ff9abil": (A + "Memoria/Data/ff9abil.cs", "FF9", ""),
    "BTL_DATA": (A + "Global/BTL_DATA.cs", None, ""),
    "BTL_INFO": ("/c/gd/FFIX/Memoria/Assembly-CSharp/Global/BTL_INFO.cs".replace("/c/", "C:/"), None, ""),
    "FF9ITEM_DATA": (A + "Global/ff9/FF9ITEM_DATA.cs", None, ""),
    "ItemStats": (A + "Memoria/Data/Items/ItemStats.cs", "FF9", ""),
    "ff9equip": (A + "FF9/ff9equip.cs", "FF9", ""),
    "CharacterAbilityGems": (A + "Memoria/Data/Characters/CharacterAbilityGems.cs", "Memoria.Data", ""),
    "CharacterAbility": (A + "Memoria/Data/Characters/CharacterAbility.cs", "Memoria.Data", ""),
    "CharacterParameter": (A + "Memoria/Data/Characters/CharacterParameter.cs", "Memoria.Data", ""),   # s180 W1c the serial twin's lookup
    "ff9item": (A + "Memoria/Data/ff9item.2.cs", None, ""),
    "ff9feqp": (A + "Global/ff9feqp.cs", None, ""),   # s180 W1e the apply's FF9FEqp_UpdateSA, gate 9's character mask
    "ff9armor": (A + "FF9/ff9armor.cs", "FF9", ""),
    "FF9TextTool": (A + "Assets/Sources/Scripts/UI/Common/FF9TextTool.cs", "Assets.Sources.Scripts.UI.Common", ""),
    "StoryTrace": (A + "Memoria/Harness/StoryTrace.cs", "Memoria.Harness", ""),
    "AchievementState": (A + "Global/Achievement/AchievementState.cs", None, ""),
    "MiniGameState": (A + "Global/MiniGameState.cs", None, ""),
    "ISharedDataSerializer": (A + "Global/IShared/ISharedDataSerializer.cs", None, ""),
}
# members never extracted (hand stubs in stubs/manual_*.cs declare them in a partial of the same class)
MANUAL = json.load(open(os.path.join(HERE, "manual.json"))) if os.path.exists(os.path.join(HERE, "manual.json")) else {}


KEEP_BASE = {"NetSyncSocket"}   # its interface is part of the contract (INetTransport is a TYPES copy)


def real_header(cls):
    path = SPEC[cls][0]
    t = open(path, encoding="utf-8-sig").read()
    m = C.code_mask(t)
    ls, o, c = C.find_class_body(t, m, cls)
    return t[ls:o].strip()


def usings_of(path):
    t = open(path, encoding="utf-8-sig").read()
    return [l.split("//")[0].strip() for l in t.splitlines() if re.match(r"\s*using\s+[A-Za-z0-9_.= ]+;", l)]


# whole types copied verbatim (file, type name): for files whose other types reach too far
TYPES = json.load(open(os.path.join(HERE, "types.json"))) if os.path.exists(os.path.join(HERE, "types.json")) else []


def emit_types():
    for path, name in TYPES:
        t = open(path, encoding="utf-8-sig").read()
        m = C.code_mask(t)
        ls, o, c = C.find_class_body(t, m, name)
        # leading comment/attribute lines directly above the declaration
        nsm = re.search(r"^namespace\s+([A-Za-z_.]+)", t, re.M)
        src = "// GENERATED by gen_stubs.py: type " + name + " copied VERBATIM from " + path + "\n" + "\n".join(usings_of(path)) + "\n#pragma warning disable\n"
        body = t[ls:c + 1]
        src += ("namespace " + nsm.group(1) + "\n{\n" + body + "\n}\n") if nsm else body + "\n"
        open(os.path.join(HERE, "stubs", "gen_T_" + name + ".cs"), "w", encoding="utf-8").write(src)


# SHELL classes: every wanted member is emitted as its SIGNATURE only (bodies throw, initializers dropped), except the names listed,
# which are verbatim. Signature drift still fails the compile; the live bodies (sockets, Unity, bench state) never come in.
SHELL = json.load(open(os.path.join(HERE, "shell.json"))) if os.path.exists(os.path.join(HERE, "shell.json")) else {}
THROW = "{ throw new NotSupportedException(\"s179 offline stub\"); }"


def shell_of(mem):
    code, text = mem.code, mem.text
    if mem.kind in ("const", "class", "struct", "enum", "interface", "delegate"):
        return text
    if mem.kind == "method" or mem.kind == "operator":
        # signature = everything before the body '{' or '=>' at paren depth 0
        d = 0
        for k, ch in enumerate(code):
            if ch == "(":
                d += 1
            elif ch == ")":
                d -= 1
            elif d == 0 and (ch == "{" or code.startswith("=>", k)):
                sig = text[:k].rstrip()
                if re.search(r"\b(extern|abstract)\b", code[:k]):
                    return text
                return sig + " " + THROW + "\n"
            elif d == 0 and ch == ";":
                return text
        return text
    if mem.kind == "field":
        eq = C._top_eq(code)
        if eq < 0:
            return text
        decl = text[:eq].rstrip()
        decl = re.sub(r"\breadonly\b", "", decl)
        return decl + ";\n"
    if mem.kind == "property":
        o = code.find("{")
        arrow = code.find("=>")
        if arrow >= 0 and (o < 0 or arrow < o):
            return text[:arrow].rstrip() + " { get " + THROW + " }\n"
        body = code[o:]
        if re.fullmatch(r"\{\s*(?:(?:public|private|internal|protected)\s+)?get;\s*(?:(?:public|private|internal|protected)\s+)?(?:set;)?\s*\}[\s\S]*", body.strip()):
            eqp = body.find("=")
            return text[:o + (eqp if eqp >= 0 else len(body))].rstrip().rstrip("=") + ("\n" if eqp < 0 else ";\n") if False else text[:o] + body[:body.find("}") + 1] + "\n"
        acc = []
        if re.search(r"\bget\b", body):
            acc.append("get " + THROW)
        sm = re.search(r"((?:private|internal|protected)\s+)?\bset\b", body)
        if sm:
            acc.append((sm.group(1) or "") + "set " + THROW)
        return text[:o].rstrip() + " { " + " ".join(acc) + " }\n"
    return text


def emit(wanted):
    os.makedirs(os.path.join(HERE, "stubs"), exist_ok=True)
    for f in os.listdir(os.path.join(HERE, "stubs")):
        if f.startswith("gen_"):
            os.remove(os.path.join(HERE, "stubs", f))
    emit_types()
    missing = {}
    for cls, names in wanted.items():
        path, ns, header = SPEC[cls]
        t, h, ms = C.class_members(path, cls)
        out = []
        got = set()
        for mem in ms:
            if any(n in names for n in mem.names) and not any(n in MANUAL.get(cls, []) for n in mem.names):
                shell = cls in SHELL and not any(n in SHELL[cls] for n in mem.names)
                out.append(shell_of(mem) if shell else mem.text)
                got.update(mem.names)
        missing[cls] = sorted(set(names) - got - set(MANUAL.get(cls, [])))
        us = usings_of(path)
        body = "".join(out)
        src = "// GENERATED by gen_stubs.py: members copied VERBATIM from " + path + "\n" + "\n".join(us) + "\n"
        src += "#pragma warning disable\n"
        hdr = " ".join(real_header(cls).split())
        if cls not in KEEP_BASE:
            hdr = re.sub(r"\s*:\s*[A-Za-z_.<>, ]+$", "", hdr)
        hdr = re.sub(r"^(\[[^\]]*\]\s*)+", "", hdr)
        partial = hdr if re.search(r"\bpartial\b", hdr) else re.sub(r"\b(class|struct)\b", r"partial \1", hdr, count=1)
        if ns:
            src += "namespace " + ns + "\n{\n    " + partial + "\n    {" + body + "\n    }\n}\n"
        else:
            src += partial + "\n{" + body + "\n}\n"
        open(os.path.join(HERE, "stubs", "gen_" + cls + ".cs"), "w", encoding="utf-8").write(src)
    return missing


ERR = re.compile(r": error (CS\d+): (.*)")
ERRF = re.compile(r"^(.*?)\(\d+,\d+\): error (CS\d+): (.*)$", re.M)


CSC = r"C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\MSBuild\Current\Bin\Roslyn\csc.exe"
# Memoria.Prime.dll: the clone's own build output first (read only); the install's copy only as a read-only fallback
PRIME = next((p for p in (r"C:\gd\FFIX\Memoria\Output\Memoria.Prime.dll",
                          r"C:\gd\FFIX\Memoria\Memoria.Prime\obj\Release\Memoria.Prime.dll",
                          r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX\x64\FF9_Data\Managed\Memoria.Prime.dll")
              if os.path.exists(p)), None)
NOWARN = "0436,0162,0168,0219,0414,0649,0169,0067,0108,0114,8632,0675,0618,0612"


def sources():
    out = [os.path.join(HERE, "main.cs")] + [os.path.join(HERE, b) for b in ("gm1bench.cs", "gm2bench.cs") if os.path.exists(os.path.join(HERE, b))]   # s180 W1e + gm2
    for d in ("src", "real", "stubs"):
        out += sorted(os.path.join(HERE, d, f) for f in os.listdir(os.path.join(HERE, d)) if f.endswith(".cs"))
    return out


def compile_once(log="build.log", out="proof.exe"):
    args = [CSC, "-nologo", "-langversion:latest", "-unsafe", "-nowarn:" + NOWARN, "-out:" + os.path.join(HERE, out),
            "-r:" + PRIME] + sources()
    r = subprocess.run(args, capture_output=True, text=True, cwd=HERE)
    txt = r.stdout + r.stderr
    open(os.path.join(HERE, log), "w", encoding="utf-8").write(txt)
    n_err = len(ERR.findall(txt))
    n_warn = txt.count(": warning ")
    return f"rc={r.returncode} errors={n_err} warnings={n_warn}", txt


def asks(txt):
    """members the compiler asks of SPEC classes."""
    want = {}
    for m in ERRF.finditer(txt):
        fname, code, msg = m.groups()
        q0 = re.findall(r"'([^']*)'", msg)
        fm = re.search(r"gen_([A-Za-z0-9_]+)\.cs$", fname)
        if fm and fm.group(1) in SPEC and code in ("CS0103", "CS0246") and q0 and q0[0] not in SPEC:
            want.setdefault(fm.group(1), set()).add(q0[0])
            continue
        q = re.findall(r"'([^']*)'", msg)
        if code in ("CS0117", "CS1061") and len(q) >= 2:
            cls = q[0].split(".")[-1]
            if cls in SPEC:
                want.setdefault(cls, set()).add(q[1])
        elif code in ("CS0103", "CS0246") and q and q[0] in SPEC:
            want.setdefault(q[0], set())
        elif code == "CS0426" and len(q) >= 2:   # type name does not exist in type
            cls = q[1].split(".")[-1]
            if cls in SPEC:
                want.setdefault(cls, set()).add(q[0])
    return want


# members no compile error asks for but the proof's behaviour needs (constructors: a missing one silently becomes the empty default)
FORCE = {"PLAYER": ["PLAYER", "GetActiveSupportAbilityPoint", "ValidateSupportAbility", "saForced", "saBanish", "saHidden", "PresetId"],
         "ff9play": ["FF9Play_Update", "FF9Play_SAFeature_Update"],
         "ff9abil": ["FF9Abil_SetEnableSA", "CalculateGemsPlayer", "GetSAGemCostFromPlayer", "GetHierarchyFromAnySA", "FF9Abil_GetIndex",
                     "_FF9Abil_SaData", "_FF9Abil_PaData", "_FF9Abil_SaFeature", "GetEnabledSA", "GetEnabledGlobalSA"],
         "CharacterAbilityGems": ["Id", "GemsCount", "Boosted"],
         "CharacterAbility": ["Id", "Ap"],
         "ff9feqp": ["FF9FEqp_UpdateSA", "GetCharacterEquipMask", "GetCharacterEquipMaskFromId"]}   # s180 W1d/W1e (named through global::, CS0400)


def main():
    wpath = os.path.join(HERE, "wanted.json")
    wanted = {k: set(v) for k, v in json.load(open(wpath)).items()} if os.path.exists(wpath) else {}
    for k, v in FORCE.items():
        wanted.setdefault(k, set()).update(v)
    for rnd in range(60):
        missing = emit(wanted)
        status, txt = compile_once()
        new = asks(txt)
        grew = False
        for cls, names in new.items():
            if cls not in wanted:
                grew = True
            cur = wanted.setdefault(cls, set())
            if not names <= cur:
                grew = True
            cur |= names
        if any(names - set(MANUAL.get(cls, [])) - (wanted.get(cls, set())) for cls, names in new.items()):
            grew = True
        json.dump({k: sorted(v) for k, v in wanted.items()}, open(wpath, "w"), indent=1)
        print(f"round {rnd}: {status}; classes={len(wanted)} members={sum(len(v) for v in wanted.values())}")
        unresolved = {k: v for k, v in missing.items() if v}
        if unresolved:
            print("  not found in source:", unresolved)
        if not grew:
            # a type named only in a SHELL signature: an empty placeholder class (recorded in placeholders.json, never a behaviour)
            ph_path = os.path.join(HERE, "placeholders.json")
            ph = json.load(open(ph_path)) if os.path.exists(ph_path) else []
            add = []
            for mm in ERRF.finditer(txt):
                fname, code, msg = mm.groups()
                q0 = re.findall(r"'([^']*)'", msg)
                if code == "CS0246" and q0 and q0[0] not in SPEC and q0[0] not in ph and re.search(r"gen_", fname):
                    add.append(q0[0])
            if add:
                ph = sorted(set(ph) | set(add))
                json.dump(ph, open(ph_path, "w"), indent=1)
                open(os.path.join(HERE, "stubs", "auto_placeholders.cs"), "w").write(
                    "// placeholder types named only by SHELL signatures (gen_stubs.py)\n" + "".join("public class " + n + " { }\n" for n in ph))
                print("  placeholders +", add)
                grew = True
                for cls in wanted:
                    wanted[cls] -= set(add)
                continue
            break
    print("fixpoint" if not grew else "STOPPED (round cap)")


if __name__ == "__main__":
    main()
