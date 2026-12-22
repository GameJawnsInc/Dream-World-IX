"""How eighteen real FF9 places are put together, room by room, measured from your own installed game.

    py studies/zone-planning/stock/stock_zones.py --out studies/zone-planning/stock/rooms.tsv
    py studies/zone-planning/stock/stock_zones.py --table studies/zone-planning/stock/rooms.tsv
    py studies/zone-planning/stock/stock_zones.py --cameras

The first measures all the rooms (half a minute, six processes), writes them down and prints a table by place. The
second prints that table again from the file, without the game. The third measures the camera of every background there
is. All of it is read from the install through the kit (UnityPy needed), and only the file you name is written: numbers
and field ids, none of the game's words, art or bytes. To measure another place, add its line to PLACES. While this
script stands outside the repository, say where the repository is with ``--kit``.

One line a room. Two field ids of a place whose first cameras agree number for number are one room at two story moments:
one line, with the second id under ``also`` and what both hold put together. The columns:

    place, kind     kind: settlement or trail (a road, a cave, a dungeon)
    field, also     the field id to open, and the other ids of the same room
    width, height   the picture in game pixels; the game's window shows 320 by 224 of it at a time
    cameras         how many cameras the room has. Everything seen here is seen by the first
    pitch, yaw      degrees. Pitch 0 looks level, above 0 down, below 0 up
    doors           fields that a door zone leads to, in the place or out of it
    scripts         rooms of the place that a script moves the player to: ladders, rides, falls, scenes. A script that
                    names more than three rooms is a menu, or the way back from one, and is left out
    world           1 = the script can leave for the world map
    people          characters, moogles too, who have something to say; the save moogle is left out. Every story moment
                    of the visit is counted, so fewer stand there at one time
    looks           spots where a press shows words and gives nothing, opens no door and climbs nothing
    save, shop      1 = a save moogle; a shop
    boxes           treasure boxes, also those that hold a fight
    finds           one-time treasures from neither a box nor a character: spots to search
    random          the script's number for how often random fights come (255 the most), 0 = none
    battles         how many different scripted fights the room can start
    ladders, jumps  the player's functions that climb a ladder, and that hop (hops inside scenes are counted too)
    floor_range     from the lowest to the highest floor in the picture, in world units
    person_rows     how tall a person of 530 units is drawn, in game rows, at the middle of the floor's area
"""
import argparse
import csv
import functools
import statistics
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACES = [                              # the first visit to each; an id that does not exist is passed over
    ("Dali, the village", "settlement", 350, 359),
    ("Cleyra, the settlement", "settlement", 1050, 1060),
    ("Black Mage Village", "settlement", 1450, 1462),
    ("Conde Petie", "settlement", 1500, 1509),
    ("Madain Sari", "settlement", 1600, 1610),
    ("Esto Gaza", "settlement", 2300, 2305),
    ("Daguerreo", "settlement", 2800, 2803),
    ("Evil Forest", "trail", 250, 262),
    ("Ice Cavern", "trail", 300, 312),
    ("Dali, the underground", "trail", 400, 408),
    ("Gizamaluke's Grotto", "trail", 701, 707),
    ("Burmecia", "trail", 750, 769),
    ("Cleyra, the trunk", "trail", 1000, 1018),
    ("Fossil Roo", "trail", 1400, 1425),
    ("Mountain Path", "trail", 1550, 1557),
    ("Oeilvert", "trail", 2250, 2260),
    ("Mount Gulug", "trail", 2350, 2365),
    ("Ipsen's Castle", "trail", 2500, 2513),
]
COLUMNS = ("place kind field also width height cameras pitch yaw doors scripts world people looks save shop boxes "
           "finds random battles ladders jumps floor_range person_rows").split()
LISTS = ("also", "doors", "scripts")    # the columns that hold several ids, with a space between
PERSON = 530.0                          # measured in the game: studies/aerie-campaign/artpass/people.py
WINDOW = 320 * 224
TREASURE = range(896 * 8, 976 * 8)      # the save's treasure flags (TH_POINT_RANGES in ff9mapkit/flags.py, and its gap)


def use_kit(repo):
    """Load the kit of this repository, and no other one that is installed. Runs once in every process."""
    global extract, ES, FR, MODELS, parse_set, EbScript, bgs, cam
    package = Path(repo).resolve() / "ff9mapkit"
    if not (package / "ff9mapkit" / "extract.py").is_file():
        raise SystemExit(f"no kit in {package}: give --kit <the repository>")
    sys.path.insert(0, str(package))
    from ff9mapkit import eventscan as ES, extract, forkreport as FR
    from ff9mapkit._modeldb import MODELS
    from ff9mapkit.eb.cfg import parse_set
    from ff9mapkit.eb.model import EbScript
    from ff9mapkit.scene import bgs, cam
    if not Path(extract.__file__).resolve().is_relative_to(package):
        raise SystemExit(f"another kit got in the way: {extract.__file__}")


# ---- one field -----------------------------------------------------------------------------------------------------
@functools.lru_cache
def scripts():
    return extract.EventBundle()


def cameras_of(field):
    _path, _folder, roles, env = extract.find_field(str(field))
    return bgs.parse_cameras(extract._raw_bytes(env.container[roles["bgs"]].read()))


def camera_key(c):
    return c.proj, tuple(map(tuple, c.r)), tuple(c.t), tuple(c.range), tuple(c.centerOffset)


def floor_facts(field, c):
    """(floor_range, person_rows), over the floor triangles whose middle lies inside the picture."""
    mesh = extract.stock_walkmesh(field)
    # heights are stored negated: the engine turns them over before it draws (WalkMesh.cs; extract.compose_background)
    verts = [(x, -y, z) for x, y, z in mesh.world_verts()]
    project = cam.canvas_projector(c, depth=True)
    heights, sizes = [], []
    for tri in mesh.tris:
        p = [verts[i] for i in tri.vtx]
        x, y, z = (sum(v[k] for v in p) / 3 for k in range(3))
        column, row, depth = project(x, y, z)
        if depth > 0 and 0 <= column <= c.range[0] and 0 <= row <= c.range[1]:
            heights += [v[1] for v in p]
            (x0, _, z0), (x1, _, z1), (x2, _, z2) = p
            area = abs((x1 - x0) * (z2 - z0) - (x2 - x0) * (z1 - z0)) / 2
            sizes.append((abs(row - project(x, y + PERSON, z)[1]), area))
    seen, whole = 0.0, sum(area for _size, area in sizes)
    for size, area in sorted(sizes):
        seen += area
        if seen >= whole / 2 > 0:
            return round(max(heights) - min(heights)), round(size, 1)
    return None, None


def pressed(eb, players):
    """{entry: every opcode a press on it can run}: its talk function (tag 3) and all the functions that one starts."""
    runs, starts, out = {}, defaultdict(set), {}
    for e in eb.entries:
        for fn in () if e.empty else e.funcs:
            here = e.index, fn.tag
            runs[here] = {i.op for i in eb.instrs(fn)}
            for i in eb.instrs(fn):
                if i.op in ES.DISPATCH_OPS and i.imm(1) is not None:
                    _kind, reached = ES.resolve_uid(i.imm(1), e.index, players, eb.entry_count)
                    starts[here] |= {(entry, i.imm(2)) for entry in reached}
    for entry, tag in runs:
        if tag == 3:
            chain = [(entry, tag)]
            for f in chain:                             # grows while it is walked
                chain += [t for t in starts[f] if t in runs and t not in chain]
            out[entry] = set().union(*(runs[f] for f in chain))
    return out


def script_facts(data):
    """What the field's script holds, as (counts, sets of ids): ways out, people, treasure, fights."""
    eb = EbScript.from_bytes(data)
    warps, fights = ES.scan_all_warps(data), ES.scan_encounter(data)
    moves = defaultdict(set)
    for w in warps["scripted"]:
        moves[w["host_entry"], w["host_tag"]].add(w["to"])
    f = Counter(world=bool(warps["overworld_exits"]), shop=bool(FR.scan_item_ops(data)["shops"]),
                random=fights["freq"] if fights else 0)
    players = ES.resolve_player_entries(eb)
    press = pressed(eb, players)
    more_than_words = {ES.FIELD_OP, ES.WORLDMAP_OP, FR.ADD_ITEM_OP, FR.ADD_GIL_OP, FR.MENU_OP, ES.SETUP_JUMP,
                       ES.ADD_CHAR_ATTR}
    boxed, given, found = set(), set(), set()           # treasure flags, by what sets them
    for e in eb.entries:
        if e.empty:
            continue
        code = [i for fn in e.funcs for i in eb.instrs(fn)]
        model = next((i.imm(0) for i in code if i.op == ES.SET_MODEL_OP and i.imm(0) is not None), None)
        name = str(MODELS.get(model, ""))
        saves = any(i.op == FR.MENU_OP and i.imm(0) == FR.SAVE_MENU_ID for i in code)
        words = bool(press.get(e.index, set()) & ES.TEXT_OPS)
        sets = [parse_set(eb.data, i) for i in code if i.op == ES.SETVAR_EXPR_OP]
        flags = {s.index for s in sets if s.kind == "assign" and (s.source, s.vtype) == (0, 1) and s.value != 0
                 and s.index in TREASURE}
        f["save"] |= saves
        if e.index in players:
            found |= flags                              # a spot he searches with a function of his own
            for fn in e.funcs:
                ops, ladder = ES._func_ops(eb, e.index, fn.tag)
                f["ladders"] += ladder
                f["jumps"] += not ladder and {ES.SETUP_JUMP, ES.JUMP_OP} <= ops
        elif "_TBX" in name:
            f["boxes"] += 1
            boxed |= flags
        elif name.startswith(("GEO_NPC", "GEO_SUB", "GEO_MAIN")):
            given |= flags
            f["people"] += words and not saves and not name.startswith("GEO_MAIN")
        elif e.index:
            found |= flags
            f["looks"] += words and ES._entry_has_region(eb, e) and not press[e.index] & more_than_words
    return f, {"doors": {d["to"] for d in warps["walk_in"]}, "finds": found - boxed - given,
               "scripts": {to for some in moves.values() if len(some) <= 3 for to in some},
               "battles": set(ES.scan_battle_scenes(data))}


# ---- one place -----------------------------------------------------------------------------------------------------
def measure_place(place):
    name, kind, first, last = place
    first_id, room_of, cameras, facts = {}, {}, {}, defaultdict(list)
    for field in (i for i in range(first, last + 1) if i in extract.ID_TO_FBG):
        cams = cameras_of(field)
        room = room_of[field] = first_id.setdefault(camera_key(cams[0]), field)
        cameras.setdefault(room, cams)
        facts[room].append(script_facts(scripts().eb_for_id(field)))
    rows = []
    for room, cams in cameras.items():
        c = cams[0]
        row = {k: max(int(counts[k]) for counts, _ids in facts[room]) for k in COLUMNS}
        ids = {k: set().union(*(s[k] for _counts, s in facts[room])) for k in ("doors", "scripts", "finds", "battles")}
        for k in ("doors", "scripts"):
            ids[k] = sorted({room_of.get(i, i) for i in ids[k]} - {room})
        row.update(place=name, kind=kind, field=room, also=[i for i in room_of if room_of[i] == room != i],
                   width=c.range[0], height=c.range[1], cameras=len(cams), pitch=round(cam.pitch_deg(c), 1),
                   yaw=round(cam.yaw_deg(c), 1), doors=ids["doors"], finds=len(ids["finds"]),
                   scripts=[i for i in ids["scripts"] if i in cameras], battles=len(ids["battles"]))
        row["floor_range"], row["person_rows"] = floor_facts(room, c)
        rows.append(row)
    return rows


def write_rows(path, rows):
    def cell(v):
        return " ".join(map(str, v)) if isinstance(v, list) else "" if v is None else str(v)
    lines = ["\t".join(COLUMNS)] + ["\t".join(cell(r[k]) for k in COLUMNS) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    for r in rows:
        for k in COLUMNS[2:]:
            r[k] = [int(i) for i in r[k].split()] if k in LISTS else float(r[k]) if r[k] else None
    return rows


# ---- the table by place --------------------------------------------------------------------------------------------
def distances(start, near):
    """How many doors every room is from this one."""
    far = {start: 0}
    for room in (queue := [start]):
        for other in near[room] - far.keys():
            far[other] = far[room] + 1
            queue.append(other)
    return far


def joined(rows):
    """rings: ways round, by doors alone. across: the most doors between two rooms by the shortest way; a script counts
    as a door if one leads back. apart: rooms with no such way in, that only the story opens."""
    ids = {r["field"] for r in rows}
    doors = {(r["field"], to) for r in rows for to in r["doors"] if to in ids}
    moves = doors | {(r["field"], to) for r in rows for to in r["scripts"]}

    def largest(links):
        near = defaultdict(set)
        for a, b in links:
            near[a].add(b)
            near[b].add(a)
        return max(({*distances(i, near)} for i in ids), key=len), near
    main, near = largest(doors)
    rings = sum(len(near[i]) for i in main) // 2 - len(main) + 1
    whole, near = largest(doors | {(a, b) for a, b in moves if (b, a) in moves})
    return {"rings": rings, "across": max(max(distances(i, near).values()) for i in whole), "apart": len(ids - whole)}


def by_place(rows):
    places, table, median = defaultdict(list), [], statistics.median
    for r in rows:
        places[r["place"], r["kind"]].append(r)
    for (place, kind), rs in places.items():
        ways = [len(r["doors"]) for r in rs if r["doors"]]
        line = {"place": place, "kind": kind, "rooms": len(rs), "ways": median(ways), "most": max(ways), **joined(rs),
                "windows": round(median(r["width"] * r["height"] / WINDOW for r in rs), 1)}
        for k, name in (("pitch", "pitch"), ("person_rows", "person")):
            v = [r[k] for r in rs if r[k] is not None]
            line |= {f"{name}_low": round(min(v)), f"{name}_mid": round(median(v)), f"{name}_high": round(max(v))}
        line |= {k: int(sum(r[k] for r in rs)) for k in ("people", "looks", "boxes", "finds")}
        line |= {k: sum(r[k] > 0 for r in rs) for k in ("save", "shop", "random", "battles", "ladders", "jumps")}
        table.append(line | {"climb": sum((r["floor_range"] or 0) >= PERSON for r in rs)})
    return table


def print_table(rows):
    table = by_place(rows)
    for kind in ("settlement", "trail"):
        some = [r for r in table if r["kind"] == kind]
        table.append({"place": f"median of {len(some)}", "kind": kind}
                     | {k: statistics.median(r[k] for r in some) for k in table[0] if k not in ("place", "kind")})
    cells = [list(table[0])] + [[v if isinstance(v, str) else f"{v:g}" for v in r.values()] for r in table]
    wide = [max(map(len, column)) for column in zip(*cells)]
    for line in cells:
        print("  ".join(v.ljust(w) if n < 2 else v.rjust(w) for n, (v, w) in enumerate(zip(line, wide))))
    floors = [r["floor_range"] for r in rows if r["floor_range"] is not None]
    print(f"\nsave to jumps: the number of rooms with one. climb: rooms whose floor rises by a person's height or more."
          f"\n{len(rows)} rooms. The floor of {len(floors)} is in the picture: it rises by a person's height or more in "
          f"{sum(h >= PERSON for h in floors)}, by 50 or less in {sum(h <= 50 for h in floors)}, by "
          f"{statistics.median(floors):g} in the median room. Pitch 25 to 37 in {sum(25 <= r['pitch'] <= 37 for r in rows)}.")


# ---- every background ----------------------------------------------------------------------------------------------
def first_cameras(folders):
    ids = {folder: field for field, folder in extract.ID_TO_FBG.items()}
    return [(camera_key(cams[0]), len(cams), tuple(cams[0].range), cam.pitch_deg(cams[0]))
            for cams in (cameras_of(ids[folder]) for folder in folders)]


def print_cameras(pool):
    bundles = defaultdict(list)                         # one job a bundle: opening one is what takes the time
    for folder, bundle in extract.build_field_index(verbose=False).items():
        bundles[bundle].append(folder)
    keys, counts, sizes, pitch = zip(*(r for some in pool.map(first_cameras, bundles.values()) for r in some))

    def share(test):
        n = sum(map(test, pitch))
        return f"{n} ({100 * n / len(pitch):.0f}%)"

    def quarters(v):
        return " / ".join(f"{q:.1f}" for q in statistics.quantiles(v, n=4))
    wide = [h for w, h in sizes if w >= 480]
    print(f"{len(keys)} backgrounds, {len(set(keys))} different first cameras, {sum(n > 1 for n in counts)} with more "
          f"than one\npitch: quartiles {quarters(pitch)}, from {min(pitch):.1f} to {max(pitch):.1f}; under -1 "
          f"{share(lambda p: p < -1)}; 10 or less {share(lambda p: p <= 10)}; 25 to 37 "
          f"{share(lambda p: 25 <= p <= 37)}; over 50 {share(lambda p: p > 50)}; outside 0 to 50 "
          f"{share(lambda p: not 0 <= p <= 50)}\npicture, in windows of 320 x 224: quartiles "
          f"{quarters([w * h / WINDOW for w, h in sizes])}; the window's own size {sizes.count((320, 224))}; "
          f"480 wide or more {len(wide)}, of those under 336 high {sum(h < 336 for h in wide)}; as large as 768 x 448 "
          f"{sum(w * h >= 768 * 448 for w, h in sizes)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, help="measure the eighteen places and write this file")
    ap.add_argument("--table", type=Path, help="print the table by place from a file written before")
    ap.add_argument("--cameras", action="store_true", help="measure the first camera of every background in the game")
    ap.add_argument("--kit", type=Path, default=HERE.parents[min(2, len(HERE.parents) - 1)],
                    help="the repository whose kit to use (default: the one this script stands in)")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    if a.table:
        return print_table(read_rows(a.table))
    if not (a.out or a.cameras):
        ap.error("give --out FILE, --table FILE or --cameras")
    start = time.time()
    use_kit(a.kit)
    with ProcessPoolExecutor(a.jobs, initializer=use_kit, initargs=(a.kit,)) as pool:
        if a.out:
            write_rows(a.out, [row for rows in pool.map(measure_place, PLACES) for row in rows])
            print_table(read_rows(a.out))
        if a.cameras:
            print_cameras(pool)
    print(f"{time.time() - start:.0f} seconds")


if __name__ == "__main__":
    main()
