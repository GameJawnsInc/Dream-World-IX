"""How eighteen real FF9 places are put together, room by room, measured from your own installed game.

    py studies/zone-planning/stock/stock_zones.py --out studies/zone-planning/stock/rooms.tsv
    py studies/zone-planning/stock/stock_zones.py --table studies/zone-planning/stock/rooms.tsv
    py studies/zone-planning/stock/stock_zones.py --cameras

The first measures all the rooms (10 to 30 seconds, six processes), writes them down and prints a table by place. The
second prints that table again from the file, without the game. The third measures the camera of every background
there is. All of it is read from the install through the kit (UnityPy needed), and only the file you name is written:
numbers and field ids, none of the game's words, names, art or bytes. (On an install the kit has not read before, the
kit also leaves its two small index files in the game's StreamingAssets folder.) To measure another place, add its
line to PLACES. While this script stands outside the repository, say where the repository is with ``--kit``.

One line a room. Two field ids of a place are one room at two story moments if their first cameras stand on one spot,
look one way and take in pictures of one size (the lens may differ, as in 1004 and 1005). They get one line, with the
second id under ``also``: doors, scripts, people, boxes, finds and fights of both put together, the larger of every
other count, and the picture and floor of the first. What stands in a script but is never placed (no InitObject or
InitRegion names it) is not counted. The ids are those of the first visit. Where a later visit uses them again, its
people, finds and shops are in the counts too. The columns:

    place, kind     kind: settlement or trail (a road, a cave, a dungeon)
    field, also     the field id to open, and the other ids of the same room
    width, height   the picture in game pixels. The original window shows 320 by 224 of it at a time, a wide screen
                    398 by 224 (what our tools reckon with)
    cameras         how many cameras the room has. Everything seen here is seen by the first
    pitch, yaw      degrees. Pitch 0 looks level, above 0 down, below 0 up
    doors           fields that a door zone leads to, in the place or out of it. Two doors to one field are one. A
                    zone that only starts a scene is none: its room has no door back, and its script carries him back
    scripts         rooms of the place that a script moves the player to: ladders, rides, falls, scenes. A script that
                    names more than three rooms is a menu, or the way back from one, and is left out
    rides           those of them that he sets out for himself, by a press or a step onto a zone
    world           1 = the script can leave for the world map
    people          different characters that the player can talk to, moogles too, told apart by the name over their
                    words (US text): a name counts once a room, and everybody without a name counts. A keeper who
                    answers when his counter is pressed is one of them; the party (Eiko too), the save moogle and
                    whoever only speaks in a scene are not. Every story moment is counted, so fewer stand there at
                    one time
    new_people      those of them that no earlier room of the place had. Their sum is the people of the place
    looks           spots where a press shows words and nothing else happens: nobody answers, no gift, price,
                    question, door, climb, fight or fade, nothing in the picture moves, the story counter stays
    save, shop      1 = a save moogle; a shop, also one that a save moogle keeps
    boxes           treasure boxes, also those that hold a fight
    finds           spots to search that count for the treasure hunter's rank, key items too (coins, coffee). What
                    does not count for it is left out, as the Mountain Path's four stones
    random          the script's number for how often random fights come (255 the most), 0 = none
    battles         how many different scripted fights the room can start
    ladders, jumps  the player's functions that climb a ladder, and that hop (hops inside scenes are counted too)
    floor_range     from the lowest to the highest floor in the picture, in world units
    person_rows     how tall a person of 530 units is drawn, in game rows, at the middle of the floor's area
"""
import argparse
import csv
import functools
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACES = [                              # the ids of the first visit; one that does not exist is passed over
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
COLUMNS = ("place kind field also width height cameras pitch yaw doors scripts rides world people new_people looks "
           "save shop boxes finds random battles ladders jumps floor_range person_rows").split()
LISTS = ("also", "doors", "scripts", "rides")           # the columns that hold several ids, with a space between
PERSON = 530.0                          # measured in the game: studies/aerie-campaign/artpass/people.py
WINDOW = 320 * 224
TREASURE = range(896 * 8, 976 * 8)      # the save's treasure flags: TH_POINT_RANGES in ff9mapkit/flags.py and its gap
PRESS, WALK_ON = 3, 2                   # the tags of the functions that a press runs, and a step onto a zone
BUBBLE = 128                            # the window flag of a speech bubble; the game's own notices do without
QUOTE = "\u201c"                        # opens the words of everybody who has a name over them
TAG = re.compile(r"\[(?!TEXT=)[^]]*]")  # every mark in a text but the one that fetches a word from a list
MORE_THAN_WORDS = set("Field WorldMap SetupJump AddCharacterAttribute AddItem RemoveItem AddGi RemoveGi Menu Battle "
                      "BattleEx FadeFilter RunSPSCode RunSPSCodeSimple".split())     # and all that moves a tile


def use_kit(repo):
    """Load the kit of this repository, and no other one that is installed. Runs once in every process."""
    global extract, DL, ES, FR, MODELS, OP_NAMES, FuncFlow, parse_set, instr_expr_tokens, EbScript, bgs, cam
    package = Path(repo).resolve() / "ff9mapkit"
    if not (package / "ff9mapkit" / "extract.py").is_file():
        raise SystemExit(f"no kit in {package}: give --kit <the repository>")
    sys.path.insert(0, str(package))
    from ff9mapkit import dialogue as DL, eventscan as ES, extract, forkreport as FR
    from ff9mapkit._modeldb import MODELS
    from ff9mapkit.eb._optables import OP_NAMES
    from ff9mapkit.eb.cfg import FuncFlow, parse_set
    from ff9mapkit.eb.disasm import instr_expr_tokens
    from ff9mapkit.eb.model import EbScript
    from ff9mapkit.scene import bgs, cam
    if not Path(extract.__file__).resolve().is_relative_to(package):
        raise SystemExit(f"another kit got in the way: {extract.__file__}")


# ---- one field: its picture and floor ------------------------------------------------------------------------------
@functools.lru_cache
def scripts():
    return extract.EventBundle()


def cameras_of(field):
    _path, _folder, roles, env = extract.find_field(str(field))
    return bgs.parse_cameras(extract._raw_bytes(env.container[roles["bgs"]].read()))


def camera_key(c):
    """The lens, the turn, the spot, the picture's size and its middle."""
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


# ---- one field: its script -----------------------------------------------------------------------------------------
class Script:
    """A field's script. A function of it is (entry, tag)."""

    def __init__(self, field):
        self.eb = EbScript.from_bytes(scripts().eb_for_id(field))
        self.players = ES.resolve_player_entries(self.eb)
        self.functions = {}
        for e in self.eb.entries:
            for fn in () if e.empty else e.funcs:
                self.functions.setdefault((e.index, fn.tag), list(self.eb.instrs(fn)))
        beside = {i.imm(0) for code in self.functions.values() for i in code if i.op == ES.RUN_SHARED_SCRIPT}
        self.placed = {0, *ES.scan_armed_entries(self.eb), *beside}

    def runs(self, *first):
        """These functions and every one that they start: by a call, or as a script that runs beside them."""
        out = [fn for fn in first if fn in self.functions]
        for entry, tag in out:                          # grows while it is walked
            for i in self.functions[entry, tag]:
                more = []
                if i.op in ES.DISPATCH_OPS and i.imm(1) is not None:
                    _kind, reached = ES.resolve_uid(i.imm(1), entry, self.players, self.eb.entry_count)
                    more = [(e, i.imm(2)) for e in reached]
                elif i.op == ES.RUN_SHARED_SCRIPT:
                    more = [(i.imm(0), 0)]
                out += [fn for fn in more if fn in self.functions and fn not in out]
        return out

    def assigned(self, code):
        """The variables that these instructions set."""
        some = [parse_set(self.eb.data, i) for i in code if i.op == ES.SETVAR_EXPR_OP]
        return [s for s in some if s.kind == "assign"]


def speakers(windows, words):
    """The names over the words of these windows: the first line, if the second opens a quotation. The party's names
    are marks in the text and drop out. If the game takes the name from a list as it runs, the whole list counts."""
    names = set()
    for i in windows:
        entry = words.get(i.imm(len(i.args) - 1))
        lines = [part.strip() for part in TAG.sub("", entry.text if entry else "").split("\n")]
        lines = [line for line in lines if line]
        if len(lines) > 1 and lines[1].startswith(QUOTE) and not lines[0].startswith(QUOTE):
            fetched = re.match(r"\[TEXT=(\d+)", lines[0])
            names |= set(TAG.sub("", words[int(fetched[1])].text).split("\n")) if fetched else {lines[0]}
    return names


def only_words(script, code):
    """True if this code shows words and nothing else happens."""
    names = {OP_NAMES.get(i.op, "") for i in code}
    tests = [i for i in code if i.op == ES.SETVAR_EXPR_OP]
    asks = any((ES._T_SYSVAR, 9) in instr_expr_tokens(script.eb.data, i)[0] for i in tests)     # reads the answer
    moves_on = any((s.source, s.index) == (0, 0) and s.vtype in (6, 7) for s in script.assigned(code))
    return not (names & MORE_THAN_WORDS or any("Tile" in name for name in names) or asks or moves_on)


def own_moves(script, moves):
    """The rooms he sets out for himself. moves is {function: the rooms it leads to}. One counts if a press or a step
    onto a zone runs its function, or gives a variable the value which that function waits for."""
    his = script.runs(*(fn for fn in script.functions if fn[0] in script.placed and (
        fn[1] == PRESS or fn[1] == WALK_ON and ES._entry_has_region(script.eb, script.eb.entry(fn[0])))))
    given = {(s.source, s.vtype, s.index, s.value) for fn in his for s in script.assigned(script.functions[fn])}
    out = set()
    for entry, tag in moves:
        if (entry, tag) in his:
            out |= moves[entry, tag]
            continue
        whole = script.eb.entry(entry).func_by_tag(tag)
        flow = FuncFlow.build(script.eb.data, whole.abs_start, whole.abs_end)
        for i in script.functions[entry, tag]:
            if i.op == ES.FIELD_OP:                     # the tests that every way to this instruction has passed
                tests = [c for _block, some in flow._raw_guards(flow.block_at(i.off)) for c in some]
                if any(c.cmp == "==" and (c.source, c.vtype, c.index, c.value) in given for c in tests):
                    out.add(i.imm(0))
    return out


def script_facts(field):
    """What the field's script holds, as (counts, sets): ways out, people, treasure, fights."""
    script = Script(field)
    eb, data = script.eb, script.eb.data
    words = DL.parse_mes(DL.extract_field_mes(field))   # the US text: only counts of it leave this process
    if not words:
        raise RuntimeError(f"field {field}: its text cannot be read, so its people cannot be told apart")
    warps, often = ES.scan_all_warps(data), ES.scan_encounter(data)
    moves = defaultdict(set)
    for w in warps["scripted"]:
        if w["host_entry"] in script.placed:
            moves[w["host_entry"], w["host_tag"]].add(w["to"])
    moves = {fn: to for fn, to in moves.items() if len(to) <= 3}
    f = Counter(world=bool(warps["overworld_exits"]), random=often["freq"] if often else 0)
    names, fights = set(), set()
    boxed, given, found = set(), set(), set()           # treasure flags, by what sets them
    for e in eb.entries:
        if e.empty or e.index not in script.placed:
            continue
        code = [i for fn in e.funcs for i in eb.instrs(fn)]
        press = [i for fn in script.runs((e.index, PRESS)) for i in script.functions[fn]]
        windows = [i for i in press if i.op in ES.TEXT_OPS]
        model = next((i.imm(0) for i in code if i.op == ES.SET_MODEL_OP and i.imm(0) is not None), None)
        name = str(MODELS.get(model, ""))
        saves = any(i.op == FR.MENU_OP and i.imm(0) == FR.SAVE_MENU_ID for i in code)
        sets = script.assigned(code)
        flags = {s.index for s in sets if (s.source, s.vtype) == (0, 1) and s.value != 0 and s.index in TREASURE}
        f["save"] |= saves
        f["shop"] |= any(i.op == FR.MENU_OP and i.imm(0) == FR.SHOP_MENU_ID and i.imm(1) is not None for i in code)
        # a save moogle sells if the number of its shop, its own byte 1, is set to more than 0
        f["shop"] |= saves and any((s.source, s.index) == (2, 1) and (s.value or 0) > 0 for s in sets)
        fights |= {i.imm(1 if i.op == ES.BATTLE_OP else 2) for i in code if i.op in (ES.BATTLE_OP, ES.BATTLE_EX_OP)}
        person = name.startswith(("GEO_NPC", "GEO_SUB")) and e.func_by_tag(PRESS) is not None
        if e.index in script.players and not person:    # (1451 and 1502: people whom one scene walks about)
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
            speaks = any((i.imm(len(i.args) - 2) or 0) & BUBBLE for i in windows)
            if speaks and not saves and not name.startswith("GEO_MAIN"):
                who = speakers(windows, words) or speakers([i for i in code if i.op in ES.TEXT_OPS], words)
                names |= who
                f["nameless"] += not who
        elif e.index:
            found |= flags
            who = speakers(windows, words)              # a keeper answers when his counter is pressed
            names |= who
            f["looks"] += bool(windows) and not who and ES._entry_has_region(eb, e) and only_words(script, press)
    return f, {"doors": {d["to"] for d in warps["walk_in"] if d["entry"] in script.placed}, "names": names,
               "scripts": set().union(*moves.values()), "rides": own_moves(script, moves), "boxed": boxed,
               "finds": found - boxed - given, "battles": {b & ES.BATTLE_SCENE_MASK for b in fights - {None}}}


# ---- one place -----------------------------------------------------------------------------------------------------
def measure_place(place):
    name, kind, first, last = place
    first_id, room_of, cameras, facts = {}, {}, {}, defaultdict(list)
    for field in (i for i in range(first, last + 1) if i in extract.ID_TO_FBG):
        cams = cameras_of(field)
        room = room_of[field] = first_id.setdefault(camera_key(cams[0])[1:], field)     # [0] is the lens
        cameras.setdefault(room, cams)
        facts[room].append(script_facts(field))
    rows, met = [], set()
    for room, cams in cameras.items():
        c = cams[0]
        row = {k: max(int(counts[k]) for counts, _ids in facts[room]) for k in (*COLUMNS, "nameless")}
        ids = {k: set().union(*(s[k] for _counts, s in facts[room])) for k in facts[room][0][1]}
        for k in ("doors", "scripts", "rides"):
            ids[k] = sorted({room_of.get(i, i) for i in ids[k]} - {room})
        row.update(place=name, kind=kind, field=room, also=[i for i in room_of if room_of[i] == room != i],
                   width=c.range[0], height=c.range[1], cameras=len(cams), pitch=round(cam.pitch_deg(c), 1),
                   yaw=round(cam.yaw_deg(c), 1), doors=ids["doors"], finds=len(ids["finds"]),
                   scripts=[i for i in ids["scripts"] if i in cameras],
                   rides=[i for i in ids["rides"] if i in cameras],
                   battles=len(ids["battles"]), boxes=max(row["boxes"], len(ids["boxed"])),
                   people=len(ids["names"]) + row["nameless"], new_people=len(ids["names"] - met) + row["nameless"])
        row["floor_range"], row["person_rows"] = floor_facts(room, c)
        met |= ids["names"]
        rows.append(row)
    at = {row["field"]: row for row in rows}
    for row in rows:        # a room that has no door back, and whose own script carries him back, only plays a scene
        row["doors"] = [i for i in row["doors"] if i not in at or row["field"] in at[i]["doors"] + at[i]["rides"]
                        or row["field"] not in at[i]["scripts"]]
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
    """rings: ways round, by doors alone. across: the most doors between two rooms by the shortest way. apart: rooms
    not joined to these, where only a scene or a ride with no way back leads. A ladder or a ride is a door if he sets
    out on it himself at both ends; it may pass through a room, whose script then carries him on."""
    ids = {r["field"] for r in rows}
    doors = {(r["field"], to) for r in rows for to in r["doors"] if to in ids}
    own = {(r["field"], to) for r in rows for to in r["rides"]}
    carried = {(r["field"], to) for r in rows for to in r["scripts"]} - own
    rides = {(a, b) for a, b in own if (b, a) in own or
             (b, a) in carried and any((b, c) in carried and (c, b) in own for c in ids - {a})}

    def largest(links):
        near = defaultdict(set)
        for a, b in links:
            near[a].add(b)
            near[b].add(a)
        return max(({*distances(i, near)} for i in ids), key=len), near
    main, near = largest(doors)
    rings = sum(len(near[i]) for i in main) // 2 - len(main) + 1
    whole, near = largest(doors | rides)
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
        line |= {k: int(sum(r[k] for r in rs)) for k in ("new_people", "looks", "boxes", "finds")}
        line |= {k: sum(r[k] > 0 for r in rs) for k in ("save", "shop", "random", "battles", "ladders", "jumps")}
        table.append(line | {"climb": sum((r["floor_range"] or 0) >= PERSON for r in rs)})
    return table


def print_table(rows):
    table = by_place(rows)
    for kind in ("settlement", "trail"):
        some = [r for r in table if r["kind"] == kind]
        table.append({"place": f"median of {len(some)}", "kind": kind}
                     | {k: statistics.median(r[k] for r in some) for k in table[0] if k not in ("place", "kind")})
    cells = [[k.replace("new_people", "people") for k in table[0]]]
    cells += [[v if isinstance(v, str) else f"{v:g}" for v in r.values()] for r in table]
    wide = [max(map(len, column)) for column in zip(*cells)]
    for line in cells:
        print("  ".join(v.ljust(w) if n < 2 else v.rjust(w) for n, (v, w) in enumerate(zip(line, wide))))
    floors = [r["floor_range"] for r in rows if r["floor_range"] is not None]
    print(f"\nways, most: how many rooms a room's doors lead to, the median of the rooms with a door and the most."
          f"\npeople: different ones. save to jumps: the number of rooms with one. climb: rooms whose floor rises by "
          f"a person's height or more.\n{len(rows)} rooms. The floor of {len(floors)} is in the picture: it rises by "
          f"a person's height or more in {sum(h >= PERSON for h in floors)}, by 50 or less in "
          f"{sum(h <= 50 for h in floors)}, by {statistics.median(floors):g} in the median room. Pitch 25 to 37 in "
          f"{sum(25 <= r['pitch'] <= 37 for r in rows)}.")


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
    print(f"{len(keys)} backgrounds, {len(set(keys))} different first cameras, {sum(n > 1 for n in counts)} with "
          f"more than one\npitch: quartiles {quarters(pitch)}, from {min(pitch):.1f} to {max(pitch):.1f}; under -1 "
          f"{share(lambda p: p < -1)}; 10 or less {share(lambda p: p <= 10)}; 25 to 37 "
          f"{share(lambda p: 25 <= p <= 37)}; over 50 {share(lambda p: p > 50)}; outside 0 to 50 "
          f"{share(lambda p: not 0 <= p <= 50)}\npicture, in windows of 320 x 224: quartiles "
          f"{quarters([w * h / WINDOW for w, h in sizes])}; the window's own size {sizes.count((320, 224))}; "
          f"480 wide or more {len(wide)}, of those under 336 high {sum(h < 336 for h in wide)}; as large as "
          f"768 x 448 {sum(w * h >= 768 * 448 for w, h in sizes)}")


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
