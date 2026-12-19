"""W1k's neutrality proof: BuildSeatMember is BuildSeatMembers' loop body moved out verbatim.

    py studies/field-coop/s179/proof/w1k_neutral.py <s178 base Assembly-CSharp dir>

Compares the clone's NetSyncDiorama.cs against the s178 snapshot, from `BuildSeatMembers(` to the COUNTER FAMILIES banner:
(1) a whitespace-insensitive unified diff, which must show ONLY the expected edits (the new loop + method header, the dropped
`Slot s = seat[i]` line, the two outer `continue` -> `return false`, `seated++` -> `return true`, the catch's `return false`);
(2) every other moved line must equal the old line dedented by exactly four spaces. Exits 1 on any other difference.
"""
import difflib
import os
import sys

CLONE = r"C:\gd\FFIX\Memoria\Assembly-CSharp"
REL = os.path.join("Memoria", "Netsync", "NetSyncDiorama.cs")
TAG = "[ff9mapkit netsync s179]"


def lines(path):
    b = open(path, "rb").read()
    assert b.count(b"\n") == b.count(b"\r\n"), path + " is not all CRLF"
    return b.decode("ascii").split("\r\n")


def span(L, start_sig, end_marker):
    s = next(i for i, l in enumerate(L) if start_sig in l)
    e = next(i for i in range(s, len(L)) if end_marker in L[i])
    return L[s:e]


def main(base_dir):
    old_all = lines(os.path.join(base_dir, REL))
    new_all = lines(os.path.join(CLONE, REL))
    old = span(old_all, "internal static Int32 BuildSeatMembers(", "THE COUNTER FAMILIES")
    new = span(new_all, "internal static Int32 BuildSeatMembers(", "THE COUNTER FAMILIES")
    d = [x for x in difflib.unified_diff([l.strip() for l in old], [l.strip() for l in new], n=0, lineterm="")
         if x[:1] in "+-" and x[:3] not in ("+++", "---")]
    removed = sorted(x[1:] for x in d if x[0] == "-")
    expect_removed = sorted(["NetSyncParty.Slot s = seat[i];         // [ff9mapkit netsync s154] THE SEAT (was the story mirror's Slots[i])",
                             "continue;", "continue;", "seated++;", "}", "return seated;"])
    added = [x[1:] for x in d if x[0] == "+"]
    ok = True
    if removed != expect_removed:
        ok = False
        print("UNEXPECTED removals:", removed)
    if added.count("return false;") != 2 or added.count("return true;") != 1 or not any(TAG in a for a in added):
        ok = False
        print("UNEXPECTED additions:", added)
    # (2) the verbatim body: old loop body (inside for {...}) vs the new method body, dedented by four
    s0 = next(i for i, l in enumerate(old) if l.strip() == "{" and i > 3) + 1   # the for's opening brace
    ob = old[s0 + 0:len(old)]
    ob = ob[:next(i for i in range(len(ob) - 1, -1, -1) if ob[i].strip() == "return seated;") - 1]   # drop the for's "}" and the tail
    s1 = next(i for i, l in enumerate(new) if "internal static Boolean BuildSeatMember(" in l) + 3
    nb = new[s1:]
    j = 0
    mism = 0
    for l in ob:
        if "NetSyncParty.Slot s = seat[i];" in l:
            continue
        while TAG in nb[j] and nb[j].strip().startswith("return false;"):
            j += 1
        a = l[4:] if l else l
        b = nb[j]
        if a != b:
            if (a.strip(), b.strip()) in (("continue;", "return false;"), ("seated++;", "return true;")) and a.replace(a.strip(), "") == b.replace(b.strip(), ""):
                pass
            else:
                mism += 1
                print("MISMATCH old %r new %r" % (a, b))
        j += 1
    print("w1k neutral: %d old lines, %d new lines; %d whitespace-insensitive diff lines; %d moved-line mismatches -> %s"
          % (len(old), len(new), len(d), mism, "OK" if ok and mism == 0 else "FAIL"))
    return 0 if ok and mism == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
