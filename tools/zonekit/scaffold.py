"""A new zone's files, in two steps that match the two times they are needed.

``new_zone``    the plan: zone.toml (every key explained) and README.md, with free ids and flags already looked up
``make_rooms``  once the plan is agreed: the room tools, campaign.toml with its doors, and for each room a ground plan, a
                blockout scene and a logic file that already pass their checks, with the plan's doors, arrivals and leader in them

Nothing that exists is ever written over, except campaign.toml while it still carries the line that says it is generated.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import borrow
from . import checks as C
from . import registry as R
from .sizes import LEADERS

HERE = Path(__file__).resolve().parent / "templates"
GENERATED = "# Written by tools/zone.py rooms from zone.toml. Change the plan, not this file."
FLAGS_FROM, FLAGS_TO = 8712, 14664              # the campaign lane (ff9mapkit/ff9mapkit/flags.py)
SUN = (0.55, 0.30, -0.78)                       # Highgale's, until the zone has one of its own


def _template(name, **words):
    text = (HERE / name).read_text(encoding="utf-8")
    for k, v in words.items():
        text = text.replace(f"@{k}@", str(v))
    return text


def _write(path, text, done):
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    done.append(path)
    return True


# --------------------------------------------------------------------------- step one: the plan
def used_ids(repo, live):
    """Every field and battle id that somebody has: in the game, in a zone's plan, in a campaign."""
    ids = set(live or ())
    for z in R.zones(repo)[0].values():
        ids |= {r["id"] for r in z.rooms.values()} | {b["id"] for b in z.battles if isinstance(b.get("id"), int)}
    for _name, _a, _b, rows in C.campaigns(repo):
        ids |= set(rows)
    return ids


def free_ids(repo, live, size=100):
    """The first block of ``size`` scratch ids with nobody in it: from 31000 up, where the zones are, and only then from 30000,
    where single test rooms come and go."""
    ids = used_ids(repo, live)
    for lo in [*range(31000, C.SCRATCH.stop - size, size), *range(C.SCRATCH.start, 31000, size)]:
        if not any(i in ids for i in range(lo, lo + size)):
            return lo
    raise R.ZoneError("no free block of ids is left in 30000-32767")


def free_flags(repo, size=400):
    """Where a new zone's flags can start: past every campaign's blocks, the 200 above them it may keep for its shared story
    flags, and every flag a zone's room names."""
    top = max([b + 200 for _n, _a, b, _r in C.campaigns(repo) if b is not None and b < FLAGS_TO], default=FLAGS_FROM - 1)
    for z in R.zones(repo)[0].values():
        for key in z.rooms:
            for f in C._toml(z.file(key, "toml")).get("flag", []):
                if isinstance(f.get("index"), int) and f["index"] < FLAGS_TO:
                    top = max(top, f["index"])
    lo = -(-(top + 1) // 100) * 100
    if lo + size > FLAGS_TO:
        raise R.ZoneError(f"no {size} flags in a row are left under {FLAGS_TO}")
    return lo


def new_zone(slug, title, prefix, repo=None, live=None):
    """The planning files of a new zone. Returns (its folder, the files written)."""
    repo = Path(repo or R.REPO)
    prefix = prefix.rstrip("_").upper()
    if not re.fullmatch(r"[a-z][a-z0-9-]+", slug):
        raise R.ZoneError(f"{slug!r}: call the folder with small letters, numbers and dashes")
    if not re.fullmatch(r"[A-Z][A-Z0-9]{1,4}", prefix):
        raise R.ZoneError(f"{prefix!r}: a prefix is two to five letters (HG, HM)")
    folder = repo / "studies" / slug
    if folder.exists():
        raise R.ZoneError(f"{folder} is already there")
    for z in R.zones(repo)[0].values():
        if z.prefix == prefix:
            raise R.ZoneError(f"the prefix {prefix} is {z.slug}'s: two rooms of one name load each other's files")
    first, flags = free_ids(repo, live), free_flags(repo)
    words = dict(TITLE=title, SLUG=slug, PREFIX=prefix, ID=first, ID2=first + 30, ID3=first + 50, FLAGS=flags, STORY=flags + 200)
    done = []
    for name in ("zone.toml", "README.md"):
        _write(folder / name, _template(name, **words), done)
    return folder, done


# --------------------------------------------------------------------------- step two: the rooms
def _doors(zone, key):
    """The room's doorways: [(the exits through it, the entrances that arrive by it, where it leads)]. The doors to a room and to
    its later states are one doorway, cut in strips one behind the other: of two doors on one spot the engine asks only the first."""
    ways = {}
    for ex, (dst, _ent) in sorted(zone.rooms[key]["exits"].items(), key=lambda e: e[1][0] in zone.states):         # the room as it was first
        ways.setdefault(zone.base(dst), ([], []))[0].append(ex)
    for ent, (src, _ex) in sorted(R.incoming(zone, key).items()):
        ways.setdefault(zone.base(src), ([], []))[1].append(ent)
    return [(exits, ents, dst) for dst, (exits, ents) in ways.items()]


def plan_py(zone, key):
    """A ground plan that passes its own checks: one plain floor, a door on each side in turn, somewhere to arrive by each."""
    r, half = zone.rooms[key], 1600 if zone.wide(key) else 800
    south, north = {"high": (-1400, 700), "cave": (-1500, 400)}.get(r["camera"], (-1500, 300))
    mid = south + 1000
    sides = [("west", mid, -half, (-half + 450, mid), "east"), ("east", mid, half, (half - 450, mid), "west"),
             ("north", -350, north, (-350, north - 450), "south"), ("south", 350, south, (350, south + 450), "north"),
             ("north", 350, north, (350, north - 450), "south")]
    if len(_doors(zone, key)) > len(sides):
        raise R.ZoneError(f"{key} has more doors than a starting plan can place: draw plans/{key}.py by hand")
    out = [f'"""{r["name"]} ({r["id"]}): {r["title"]}. The ground plan.', "", f"What the picture must show: {r.get('subject') or '...'}", "",
           "A STARTING FLOOR written by tools/zone.py: right doors, right arrivals, no thought. Draw the room's own.",
           '(east, north) world units; north is into the picture. The library is planlib.py; its docstring lists the shapes."""',
           "import sys", "from pathlib import Path", "", "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))", "import hm  # noqa: E402", "",
           "hm.use_our_rooms()", "import planlib as L  # noqa: E402", "", f'P = L.Plan("{key}")', f'P.notes = ["{(r.get("subject") or "...")}"]'.replace("\\", "/"),
           "", "# ---- the walkable floor", f"P.walk.poly(L.rect({-half}, {south}, {half}, {north}))", "", "# ---- doors and arrivals",
           f'P.arrival(0, (0, {mid}), L.FACE["north"])             # New Game and a debug warp']
    for (exits, ents, dst), (side, centre, edge, at, face) in zip(_doors(zone, key), sides):
        # the door to the room as it was is the strip a walker comes to first, so that nothing opens early while the flag is missing
        deep, inward = 250 // len(exits), 1 if side in ("west", "south") else -1
        out += [f'P.exit("{ex}", L.door_zone("{side}", {centre}, 150, {deep})({edge + inward * deep * (len(exits) - 1 - i)}))' for i, ex in enumerate(exits)]
        out += [f'P.arrival({ent}, {at}, L.FACE["{face}"])             # from {dst}' for ent in ents]
    out += ["", 'if __name__ == "__main__":', "    v, t, loops = P.walkmesh()", '    print(f"{P.key}: {len(v)} verts, {len(t)} tris")',
            "    for w in P.check(loops, v, t):", '        print("WARNING", w)', ""]
    return "\n".join(out)


def scene_py(zone, key):
    r = zone.rooms[key]
    sun = f"S.sun(direction={tuple(zone.sun or SUN)}, energy=7.0, colour=(1.0, 0.92, 0.82), sky=\"#b7c3cb\", sky_strength=0.7)"
    sun += "   # the zone's one sun (zone.toml)" if zone.sun else "   # Highgale's: zone.toml has no sun yet"
    return f'''"""{r["name"]} ({r["id"]}): {r["title"]}, blocked out in Blender on the field's exact camera.

What the picture must show: {r.get("subject") or "..."}

A STARTING SCENE written by tools/zone.py: bare ground and the zone's sun. How a blockout is built: studies/aerie-campaign/
blockout/BUILDING.md; two to read beside it: that folder's scenes/shrine.py and scenes/rainhall.py (but not its sun: every room of a
zone has the same one, and three of Highgale's were blocked out under suns that the art pass could not use).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hm  # noqa: E402

hm.use_our_rooms()
import bl_block as B  # noqa: E402

S = B.Stage("{key}")
S.ground(extent=(-6000, -4000, 6000, 9000))
{sun}
S.render()
'''


def _door_gates(zone, key):
    """The rows that shut a door to a room once its later state is there, and open the one behind it. Placement is the scene.toml's;
    these rows join it by the door's name."""
    number, out, named = {f.get("name"): f.get("index") for f in zone.flags}, [], []
    for exits, _ents, base in _doors(zone, key):
        states = [ex for ex in exits if zone.rooms[key]["exits"][ex][0] != base]
        if not states or len(exits) == 1:
            continue
        out += ["", f"# Behind the door to {base} stands a second one, to what {base} has become. One flag shuts the first and opens the second. (Built so",
                "# and read in the engine, not yet walked in the game: try it on a scratch room first.)"]
        if len(states) > 1:
            out += [f"# {base} comes back in {len(states)} later states. A door takes one flag: give this first one a flag that is set at the first change and",
                    "# stays set, and each later one a flag of its own that the next change clears."]
        first = zone.rooms[key]["exits"][states[0]][0]                      # the change that shuts the door to the room as it was
        for ex in exits:
            dst = zone.rooms[key]["exits"][ex][0]
            flag = zone.rooms[first if dst == base else dst].get("from") or "..."
            sure = len(states) == 1 and isinstance(number.get(flag), int)
            if sure and flag not in named:
                named.append(flag)
            mark = "" if sure else "# "
            out += [f"{mark}[[gateway]]", f'{mark}name = "{ex}"', f'{mark}{"requires_flag_clear" if dst == base else "requires_flag"} = "{flag}"']
        if len(states) == 1 and not isinstance(number.get(flag), int):
            out += [f"# (switched off until the flag has a number: a [[flag]] row for {flag} in zone.toml, and one here)"]
    head = [line for f in named for line in ("", "[[flag]]", f'name = "{f}"', f"index = {number[f]}            # one of the zone's shared flags (zone.toml)")]
    return head + out


def field_toml(zone, key):
    r, who = zone.rooms[key], str(zone.rooms[key].get("leader") or "").lower()
    win = zone.flag_window(key)
    head = [f"# {r['name']}: {r['title']}. LOGIC ONLY (hand-written).", "#",
            f"# Placement (camera, walkmesh, layers, spawn, arrivals, doors, zones, markers) is {r['name'].lower()}.scene.toml, written by",
            f"# ../blockout/hm.py wire from ../blockout/plans/{key}.py; the build joins the two by name."]
    if win:
        head += ["#", f"# This room's own flags are {win[0]}-{win[1]}; none used yet. Give every scene and choice an explicit one: rooms deployed one at",
                 "# a time share the automatic ones."]
    body = ["", "[field]", f"id = {r['id']}", f'name = "{r["name"]}"', "area = 11", f'title = "{r["title"]}"', ""]
    if who in LEADERS:
        body += ["[player]", f'model = "GEO_MAIN_F0_{LEADERS[who]}"        # {who} leads here, on every visit (zone.toml)', ""]
    elif who:
        body += [f"# [player] model = ...      {who} leads here (zone.toml): name the model, or the game draws Zidane", ""]
    gates = _door_gates(zone, key)
    return "\n".join(head + body + (gates[1:] + [""] if gates else []))


def campaign_toml(zone):
    """The kit's own commands read a campaign.toml. The doors are in it as [[edge]] rows: without them lint-campaign calls
    every room but the first unreachable."""
    made = [k for k in zone.rooms if zone.file(k, "toml").is_file()]
    entry = zone.rooms[zone.entry]["name"]
    out = [GENERATED, "#", "# A folder of its own on purpose: deploy-campaign replaces the whole mod folder it is given. While the zone is being made,",
           "# deploy one room at a time: py tools/deploy_field.py <room>.field.toml --id <id> --name <NAME>", "", "[campaign]", f'name = "{zone.title}"',
           f'mod_folder = "FF9CustomMap-{zone.slug}"', f"id_base = {min(r['id'] for r in zone.rooms.values())}", f"flag_base = {zone.flag_base}",
           f"flags_per_field = {zone.flags_per_room}", f'entry_field = "{entry}"', "entry_entrance = 0"]
    for k in made:
        name = zone.rooms[k]["name"]
        out += ["", "[[field]]", f'name = "{name}"', "source = 0", f"id = {zone.rooms[k]['id']}", 'mode = "editable"', f'toml = "{name}/{name.lower()}.field.toml"']
    for k in made:
        for dst, ent in zone.rooms[k]["exits"].values():
            if dst in made:
                out += ["", "[[edge]]", f'from = "{zone.rooms[k]["name"]}"', f'to = "{zone.rooms[dst]["name"]}"', f"entrance = {ent}"]
    return "\n".join(out) + "\n"


def make_rooms(zone, keys=None):
    """The files the rooms start from. Returns the paths written. The zone's plan must have no errors (``checks.run``)."""
    if (zone.dir / "blockout" / "rooms.py").is_file() and zone.source != "zone.toml":
        raise R.ZoneError(f"{zone.slug} keeps its rooms in {zone.source}: add the room there")
    for k in keys or zone.order:
        if k not in zone.rooms:
            raise R.ZoneError(f"no room is called {k}: one of {', '.join(zone.order)}")
    done = []
    _write(zone.dir / "blockout" / "rooms.py", _template("rooms.py"), done)
    for rel in borrow.TOOLS:
        name = Path(rel).name
        _write(zone.dir / rel, _template("walk_room.py", SLUG=zone.slug) if name == "walk_room.py" else _template("tool.py", TOOL=name), done)
    _write(zone.dir / "artpass" / "kit.py", _template("kit.py", TITLE=zone.title, SUN=tuple(zone.sun or SUN), PERSON=zone.person), done)
    for k in keys or zone.order:
        _write(zone.file(k, "plan"), plan_py(zone, k), done)
        _write(zone.file(k, "scene"), scene_py(zone, k), done)
        _write(zone.file(k, "toml"), field_toml(zone, k), done)
    camp = zone.dir / "campaign.toml"
    text = campaign_toml(zone)
    if not camp.exists() or (camp.read_text(encoding="utf-8").startswith(GENERATED) and camp.read_text(encoding="utf-8") != text):
        camp.write_text(text, encoding="utf-8", newline="\n")
        done.append(camp)
    return done
