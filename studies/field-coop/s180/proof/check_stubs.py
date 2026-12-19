"""s179 offline proof: the stubs may not drift from the clone.
  1. src/*.cs and real/*.cs byte-identical to the clone files they were copied from
  2. stubs/gen_*.cs regenerate byte-identically (gen_stubs.py's extraction over the clone as it is NOW)
  3. every hand constant in stubs/manual_game.cs equals the clone's (EventInput, AbilityUI.AbilityType, FF9Define)
Exit 0 = green.
"""
import filecmp
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
A = "C:/gd/FFIX/Memoria/Assembly-CSharp/"
fails = []

# 1. whole-file copies
index = {}
for root, _, files in os.walk(A):
    for f in files:
        if f.endswith(".cs"):
            index.setdefault(f, []).append(os.path.join(root, f))
for d in ("src", "real"):
    for f in sorted(os.listdir(os.path.join(HERE, d))):
        cands = index.get(f, [])
        if len(cands) != 1:
            fails.append(f"{d}/{f}: {len(cands)} clone files of that name")
        elif not filecmp.cmp(os.path.join(HERE, d, f), cands[0], shallow=False):
            fails.append(f"{d}/{f}: differs from {cands[0]}")

# 2. regeneration
sys.path.insert(0, HERE)
import gen_stubs as G  # noqa: E402
import json  # noqa: E402
before = {f: open(os.path.join(HERE, "stubs", f), encoding="utf-8").read() for f in os.listdir(os.path.join(HERE, "stubs")) if f.startswith("gen_")}
wanted = {k: set(v) for k, v in json.load(open(os.path.join(HERE, "wanted.json"))).items()}
G.emit(wanted)
after = {f: open(os.path.join(HERE, "stubs", f), encoding="utf-8").read() for f in os.listdir(os.path.join(HERE, "stubs")) if f.startswith("gen_")}
for f in sorted(set(before) | set(after)):
    if before.get(f) != after.get(f):
        fails.append(f"stubs/{f}: regenerates differently (the clone moved under it)")

# 3. hand constants
man = open(os.path.join(HERE, "stubs", "manual_game.cs"), encoding="utf-8").read()
ev = open(A + "Global/Event/EventInput.cs", encoding="utf-8-sig").read()
for name, val in re.findall(r"\b([A-Z][A-Za-z0-9]*) = (0x[0-9a-fA-F]+u|\d+u)", man.split("class EventInput", 1)[1].split("}", 1)[0]):
    m = re.search(r"public const UInt32 " + name + r" = (0x[0-9a-fA-F]+u|\d+u);", ev)
    if not m or int(m.group(1).rstrip("u"), 0) != int(val.rstrip("u"), 0):
        fails.append(f"EventInput.{name}: stub {val}, clone {m.group(1) if m else 'absent'}")
ab = open(A + "Global/AbilityUI.cs", encoding="utf-8-sig").read()
real_at = re.search(r"enum AbilityType\s*\{([^}]*)\}", ab).group(1)
stub_at = re.search(r"enum AbilityType\s*\{([^}]*)\}", man).group(1)
norm = lambda s: [x.strip() for x in re.sub(r"//[^\n]*", "", s).split(",") if x.strip()]
if norm(real_at) != norm(stub_at):
    fails.append(f"AbilityUI.AbilityType: stub {norm(stub_at)} clone {norm(real_at)}")
dfn = open(A + "Global/ff9/FF9Define.cs", encoding="utf-8-sig").read()
if not re.search(r"FLDSCRPT_EVTNO_ENDING = 16000;", dfn):
    fails.append("FF9Define.FLDSCRPT_EVTNO_ENDING moved off 16000")

# 4. [s180 W1c] the hand FF9Item_Achievement stub throws for exactly the clone's switch cases (every other id is a no-op in both)
it = open(A + "Memoria/Data/ff9item.2.cs", encoding="utf-8-sig").read()
real_cases = re.findall(r"case RegularItem\.(\w+):", it.split("private static void FF9Item_Achievement", 1)[1].split("public static Int32 IncreaseMoonStoneCount", 1)[0])
stub_cases = re.findall(r"case RegularItem\.(\w+):", open(os.path.join(HERE, "stubs", "manual_eq.cs"), encoding="utf-8").read())
if real_cases != stub_cases:
    fails.append(f"ff9item.FF9Item_Achievement cases: stub {stub_cases} clone {real_cases}")

# 5. [s180 W1d] NetSyncGuestMenu.EqPartMask (gate 9's static twin) is EquipUI.partMask, slot for slot
eq = open(A + "Global/EquipUI.cs", encoding="utf-8-sig").read()
gm = open(A + "Memoria/Netsync/NetSyncGuestMenu.cs", encoding="utf-8-sig").read()
pm_eq = re.search(r"ItemType\[\] partMask = \{([^}]*)\}", eq)
pm_gm = re.search(r"ItemType\[\] EqPartMask = \{([^}]*)\}", gm)
if not pm_eq or not pm_gm or norm(pm_eq.group(1)) != norm(pm_gm.group(1)):
    fails.append(f"EqPartMask: GM {pm_gm and norm(pm_gm.group(1))} EquipUI {pm_eq and norm(pm_eq.group(1))}")

print("check_stubs: " + ("OK" if not fails else "FAIL") + f" ({len(fails)} problems)")
for f in fails:
    print("  " + f)
sys.exit(1 if fails else 0)
