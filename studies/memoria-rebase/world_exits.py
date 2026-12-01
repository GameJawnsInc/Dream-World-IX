"""Which stock fields have a WALK-IN exit to the world map, and where is it?  py world_exits.py [--all]

A region entry (SetRegion) whose functions hold a WorldMap op. Prints the field, the world location id, the region's
corners and its centre, simplest first (one region, one world exit, few entries), for world_probe.py to walk to.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "ff9mapkit"))

from ff9mapkit import eventscan  # noqa: E402
from ff9mapkit.eb import EbScript  # noqa: E402
from ff9mapkit.extract import EventBundle  # noqa: E402


def exits(data) -> list:
    eb = EbScript.from_bytes(data)
    out = []
    for e in eb.entries:
        if e.empty:
            continue
        pts, locs = None, []
        for f in e.funcs:
            for ins in eb.instrs(f):
                if ins.op == eventscan.SETREGION_OP and pts is None:
                    p = eventscan._region_points(ins)
                    if len(p) >= 3:
                        pts = [list(map(int, q)) for q in p]
                elif ins.op == eventscan.WORLDMAP_OP:
                    loc = ins.imm(0)
                    if loc is not None:
                        locs.append(int(loc))
        if pts and locs:
            cx = sum(q[0] for q in pts) / len(pts)
            cz = sum(q[1] for q in pts) / len(pts)
            out.append({"entry": e.index, "world": sorted(set(locs)), "region": pts, "centre": [round(cx), round(cz)]})
    return out, sum(1 for e in eb.entries if not e.empty)


def main() -> int:
    bundle = EventBundle(None, lang="us")
    manifest = REPO / "reference" / "field-manifest.tsv"
    ids = {}
    for line in manifest.read_text(encoding="utf-8").splitlines()[1:]:
        cols = line.split("\t")
        try:
            ids[int(cols[1])] = cols[2] if len(cols) > 2 else ""
        except (ValueError, IndexError):
            continue
    rows = []
    for fid in sorted(ids):
        try:
            data = bundle.eb_for_id(fid)
            if not data:
                continue
            ex, n = exits(data)
        except Exception as err:  # noqa: BLE001
            print(f"skip {fid}: {type(err).__name__} {err}", file=sys.stderr)
            continue
        if ex:
            rows.append({"field": fid, "name": ids[fid], "entries": n, "exits": ex})
    rows.sort(key=lambda r: (len(r["exits"]), r["entries"]))
    print(f"{len(rows)} stock fields have a walk-in world exit")
    for r in rows[: None if "--all" in sys.argv else 25]:
        for x in r["exits"]:
            print(f"  {r['field']:5} {r['name'][:34]:34} entries={r['entries']:3} world={x['world']} centre={x['centre']} region={x['region']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
