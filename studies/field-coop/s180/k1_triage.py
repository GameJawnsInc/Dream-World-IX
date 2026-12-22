"""K1 (S180-DESIGN.md 10.4): a read-only triage of this install's item tables for the GMEQUIP seeder.

    py studies/field-coop/s180/k1_triage.py "<FINAL FANTASY IX install>"

Reads <install>/StreamingAssets/Data/{Items/Items.csv, Characters/DefaultEquipment.csv,
Characters/Abilities/*.csv} and prints, for the bench party (Zidane, Vivi, Garnet, Steiner wearing
DefaultEquipment), every item the K1 table names: its slots, which of the four can wear it, the
abilities it teaches, its eq_lv (Items.csv Quality, the value EquipStrongest/EquipAbility compare),
and the gem cost of each SA it teaches. Writes nothing.
"""
import csv
import re
import sys
from pathlib import Path

TYPES = ["weapon", "wrist", "head", "body", "accessory", "item", "gem", "usable"]
CHARS = ["Zidane", "Vivi", "Garnet", "Steiner", "Freya", "Quina", "Eiko", "Amarant",
         "Cinna", "Marcus", "Blank", "Beatrix"]
PARTY = ["Zidane", "Vivi", "Garnet", "Steiner"]
SLOTS = ["weapon", "head", "wrist", "body", "accessory"]     # the engine's equip slot order
# EquipUI partMask order is weapon, head, wrist, body, accessory; Items.csv TypeMask order is
# Weapon, Armlet, Helmet, Armor, Accessory (wrist before head).

WATCH = [1, 70, 57, 16, 112, 88, 149, 150, 137, 177,      # what the party wears at New Game
         192, 251,                                          # GMBAG's boots and greens
         113, 114, 89, 90, 17, 18, 151, 138, 102, 103, 104, 178,
         229, 205, 206, 207, 208, 194, 193, 195, 196, 197, 214, 215]


def rows(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.rstrip("\r\n")
            if not s or s.startswith("#"):
                continue
            body, _, comment = s.partition(";#")
            yield body.split(";"), comment.strip()


def load(install):
    data = Path(install) / "StreamingAssets" / "Data"
    items = {}
    for f, comment in rows(data / "Items" / "Items.csv"):
        iid = int(f[0])
        m = re.match(r"\d+\s*-\s*(.*)", comment)
        items[iid] = {
            "name": m.group(1) if m else comment,
            "quality": float(f[8]),
            "abilities": [t.strip() for t in f[10].split(",") if t.strip() and t.strip() != "0"],
            "types": [TYPES[k] for k in range(8) if f[11 + k] == "1"],
            "chars": [CHARS[k] for k in range(12) if f[20 + k] == "1"],
        }
    gems = {}                                      # SA id -> (name, stones); the name is column 0, not a comment
    with open(data / "Characters" / "Abilities" / "AbilityGems.csv", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("#") or not line.strip():
                continue
            p = line.rstrip("\r\n").split(";")
            gems[int(p[1])] = (p[0], int(p[2]))
    learn = {}
    for who in PARTY:
        lst = {}
        for f, comment in rows(data / "Characters" / "Abilities" / f"{who}.csv"):
            lst[f[0].strip()] = (int(f[1]), comment)
        learn[who] = lst
    default = {}
    for f, comment in rows(data / "Characters" / "DefaultEquipment.csv"):
        if f[0] in PARTY:
            default[f[0]] = [int(x) for x in f[2:7]]
    return items, gems, learn, default


def main(install):
    items, gems, learn, default = load(install)
    print("== New-Game gear (DefaultEquipment.csv) ==")
    for who in PARTY:
        print(f"  {who}: " + ", ".join(f"{s}={items[i]['name'] if i >= 0 else '-'}({i})"
                                       for s, i in zip(SLOTS, default[who])))
    print("\n== watched items ==")
    for iid in WATCH:
        it = items[iid]
        who = [c for c in it["chars"] if c in PARTY]
        ab = []
        for t in it["abilities"]:
            if t.startswith("SA:"):
                n = int(t[3:])
                nm, cost = gems.get(n, ("?", "?"))
                lrn = [w for w in PARTY if t in learn[w]]
                ab.append(f"{t} {nm} ({cost} st; learnable by {'/'.join(lrn) or 'none of the four'})")
            else:
                lrn = [w for w in PARTY if t in learn[w]]
                ab.append(f"{t} ({'/'.join(lrn) or 'none of the four'})")
        print(f"  {iid:3d} {it['name']:<18} {'+'.join(it['types']):<22} eq_lv {it['quality']:>4g}  "
              f"party: {'/'.join(who) or '-'}  teaches: {'; '.join(ab) or '-'}")
    print("\n== Optimize candidates per member and slot (wearable, eq_lv above the New-Game piece) ==")
    for who in PARTY:
        for s, worn in zip(SLOTS, default[who]):
            cur = items[worn]["quality"] if worn >= 0 else float("-inf")
            better = sorted((it["quality"], i) for i, it in items.items()
                            if s in it["types"] and who in it["chars"] and it["quality"] > cur)
            print(f"  {who:<8} {s:<9} worn eq_lv {cur:g}: "
                  + ", ".join(f"{items[i]['name']}({i},{q:g})" for q, i in better[:6]))
    print("\n== SA 46 holders ==")
    for i, it in items.items():
        if "SA:46" in it["abilities"]:
            print(f"  {i} {it['name']} {it['types']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
