"""A new zone's files, in two steps that match the two times they are needed.

``new_zone``    the plan: zone.toml (every key explained) and README.md, with free ids and flags already looked up
``make_rooms``  once the plan is agreed: the room tools, campaign.toml with its doors, and for each room a ground plan, a
                blockout scene and a logic file that already pass their checks, with the plan's doors, arrivals and leader in them

Nothing that exists is ever written over, except campaign.toml while it still carries the line that says it is generated.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import borrow
from . import checks as C
from . import registry as R
from . import views as V
from .sizes import LEADERS

HERE = Path(__file__).resolve().parent / "templates"
GENERATED = "# Written by tools/zone.py rooms from zone.toml. Change the plan, not this file."
SUN = (0.55, 0.30, -0.78)                       # Highgale's, until the zone has one of its own
SIDES = {"west": ("east", 1), "east": ("west", -1), "north": ("south", -1), "south": ("north", 1)}      # a door's side: who comes in faces, and the way in


def _line(text):
    """Somebody's words for a comment or a docstring: one line, and nothing in it that would end the string."""
    return " ".join(str(text or "...").split()).replace("\\", "/").replace('"""', "''")


def _quoted(text):
    """Somebody's words as a string, for TOML and Python alike."""
    return json.dumps(str(text), ensure_ascii=False)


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
    """Where a new zone's flags can start: past every campaign's and zone's blocks, the 200 from the start of its shared story flags (or above its
    blocks, where it has none yet), and every flag a zone or a room of one names."""
    tops = [b + 200 for _n, _a, b, _r in C.campaigns(repo) if b is not None]
    for z in R.zones(repo)[0].values():
        tops += [b for _a, b, _what in z.flag_claims()] + ([z.story_flags + 199] if z.story_flags is not None else [])
        tops += [f["index"] for key in z.rooms for f in C._toml(z.file(key, "toml")).get("flag", []) if isinstance(f.get("index"), int)]
    top = max([t for t in tops if t < C.SAFE_FLAGS.stop], default=C.SAFE_FLAGS.start - 1)
    lo = -(-(top + 1) // 100) * 100
    if lo + size > C.SAFE_FLAGS.stop:
        raise R.ZoneError(f"no {size} flags in a row are left under {C.SAFE_FLAGS.stop}")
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
    zones, broken = R.zones(repo)
    if broken:
        raise R.ZoneError("; ".join(f"the zone {s} cannot be read ({why})" for s, why in broken.items()) + ": mend it first, or its ids and flags could be given out twice")
    for z in zones.values():
        if z.prefix == prefix:
            raise R.ZoneError(f"the prefix {prefix} is {z.slug}'s: two rooms of one name load each other's files")
    first, flags = free_ids(repo, live), free_flags(repo)
    words = dict(QUOTED_TITLE=_quoted(title), TITLE=_line(title), SLUG=slug, PREFIX=prefix, ID=first, ID2=first + 30, ID3=first + 50, FLAGS=flags, STORY=flags + 200)
    done = []
    for name in ("zone.toml", "README.md"):
        _write(folder / name, _template(name, **words), done)
    return folder, done


# --------------------------------------------------------------------------- step two: the rooms
def _doors(zone, key):
    """The room's doorways: [(the exits through it, the entrances that arrive by it, where it leads)]. The doors to a room and to
    its later states are one doorway, cut in strips one behind the other: of two doors on one spot the engine asks only the first."""
    ways = {}
    for ex, (dst, ent) in sorted(zone.rooms[key]["exits"].items(), key=lambda e: e[1][0] in zone.states):         # the room as it was first
        ways.setdefault((zone.base(dst), ent), ([], []))[0].append(ex)
    for ent, (src, _ex) in sorted(R.incoming(zone, key).items()):
        back = [w for w in ways if w[0] == zone.base(src)]                                      # two doorways to one room: an arrival each
        ways.setdefault(min(back, key=lambda w: len(ways[w][1]), default=(zone.base(src), None)), ([], []))[1].append(ent)
    return [(exits, ents, dst) for (dst, _ent), (exits, ents) in ways.items()]


HEAD = ["import sys", "from pathlib import Path", "", "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))", "import hm  # noqa: E402", "",
        "hm.use_our_rooms()"]
TAIL = ["", 'if __name__ == "__main__":', "    v, t, loops = P.walkmesh()", '    print(f"{P.key}: {len(v)} verts, {len(t)} tris")',
        "    for w in P.check(loops, v, t):", '        print("WARNING", w)', ""]


def start_floor(zone, key):
    """(half, south, north, middle, up) of the plain floor a room starts with, and the sketch draws while there is no ground plan: what a camera of its kind
    shows, narrower and shorter where this one cannot hold that, at the height most of the room's [[show]] rows are looked at from."""
    r = zone.rooms[key]
    half, (south, north) = 1600 if zone.wide(key) else 800, {"high": (-1400, 700), "cave": (-1500, 400)}.get(r["camera"], (-1500, 300))
    ups = [p[2] for s in zone.shows if s.get("room") == key for p in C._places(s.get("from")) if not isinstance(p, str) and len(p) > 2]
    up, eye = max(set(ups), key=ups.count) if ups else 0, V.Eye(zone.cameras[r["camera"]])

    def held(e, n):
        at = eye.at((e, n, up))
        return at is not None and 0 <= at[0] <= eye.range[0] and 0 <= at[1] <= eye.range[1]
    while not held(-half, south) and (half > 500 or south < north - 1000):
        half, south = (half - 50, south) if half > 500 else (half, south + 50)
    return half, south, north, int(max(south + min(1000, (north - south) / 2), south + 400)), up


def plan_py(zone, key):
    """A ground plan that passes its own checks: one plain floor, a door on each side in turn, somewhere to arrive by each. A later state gets its
    base room's floor instead."""
    if zone.rooms[key].get("state_of"):
        return _state_plan_py(zone, key)
    r, ways, (half, south, north, mid, up) = zone.rooms[key], _doors(zone, key), start_floor(zone, key)
    places = [("west", mid, -half), ("east", mid, half), ("north", -350, north), ("south", 350, south), ("north", 350, north)]
    out = [f'"""{r["name"]} ({r["id"]}): {_line(r["title"])}. The ground plan.', "", f"What the picture must show: {_line(r.get('subject'))}", "",
           "A STARTING FLOOR written by tools/zone.py: right doors, right arrivals, no thought. Draw the room's own.",
           '(east, north) world units; north is into the picture. The library is planlib.py; its docstring lists the shapes."""',
           *HEAD, "import planlib as L  # noqa: E402", "", f'P = L.Plan("{key}")', f"P.notes = [{_quoted(_line(r.get('subject')))}]",
           "", "# ---- the walkable floor", f"P.terrace(L.rect({-half}, {south}, {half}, {north}), {up:g})" if up else f"P.walk.poly(L.rect({-half}, {south}, {half}, {north}))",
           "", "# ---- doors and arrivals",
           f'P.arrival(0, (0, {mid}), L.FACE["north"])             # New Game and a debug warp']
    for (exits, ents, dst), (side, centre, edge) in zip(ways, places):
        # Several doors in one doorway stand one behind the other. The one to the room as it was is the first a walker comes to, so that nothing opens
        # early while the flag is missing; the last, along the floor's edge, is deeper by the 80 that his middle keeps from an edge.
        face, inward = SIDES[side]
        rows, at = [], edge
        for n, ex in enumerate(reversed(exits)):
            deep = 250 if len(exits) == 1 else 205 if n == 0 else 125
            rows.append(f'P.exit("{ex}", L.door_zone("{side}", {centre}, 150, {deep})({at}))')
            at += inward * deep
        at += inward * 200
        out += rows[::-1] + [f'P.arrival({ent}, {(at, centre) if side in ("west", "east") else (centre, at)}, L.FACE["{face}"])             # from {dst}'
                             for ent in ents]
    for n, ent in enumerate(r.get("scene_entrances", []), 1):
        out.append(f'P.arrival({ent}, ({150 * n}, {mid}), L.FACE["north"])             # no door leads here: put it where the party comes in')
    for exits, ents, dst in ways[len(places):]:
        out.append(f"# STILL TO PLACE, for a starting floor has {len(places)} doorways: P.exit for {', '.join(exits) or 'nothing'}, P.arrival for "
                   f"{', '.join(map(str, ents)) or 'nothing'} ({dst})")
    return "\n".join(out + TAIL)


def _state_plan_py(zone, key):
    r, of = zone.rooms[key], zone.rooms[key]["state_of"]
    new = [ex for ex in r["exits"] if ex not in zone.rooms[of]["exits"]]
    ents = {k: {*R.incoming(zone, k), *zone.rooms[k].get("scene_entrances", [])} for k in (key, of)}
    more = sorted(ents[key] - ents[of])
    out = [f'"""{r["name"]} ({r["id"]}): {_line(r["title"])}. The floor of {zone.rooms[of]["name"]}, which this room is a later state of.', "",
           f"What has changed: {_line(r.get('changes'))}", "",
           f"plans/{of}.py's floor, doors, arrivals, markers and front pieces are taken over as they stand, so the two rooms stay one place. Below goes only",
           'what the change moves. The people and the look-ats are this room\'s own."""',
           *HEAD, "import planlib as L  # noqa: E402,F401", "import rooms  # noqa: E402", "", f'BASE = rooms.Room("{of}").plan()',
           "globals().update({k: v for k, v in vars(BASE).items() if k not in globals()})          # P, and the shapes its scene reads", f'P.key = "{key}"',
           f"P.notes = [{_quoted(_line(r.get('changes')))}]", "P.npcs.clear()", "P.events.clear()",
           f'P.exits = {{ex: q for ex, q in P.exits.items() if ex in rooms.ROOMS["{key}"]["exits"]}}',
           f'P.arrivals = {{ent: a for ent, a in P.arrivals.items() if ent in {{0, *rooms.incoming("{key}"), *rooms.ROOMS["{key}"].get("scene_entrances", [])}}}}']
    if new or more:
        out.append(f"# STILL TO PLACE: P.exit for {', '.join(new) or 'nothing'}, P.arrival for {', '.join(map(str, more)) or 'nothing'}")
    return "\n".join(out + TAIL)


def scene_py(zone, key):
    r, of = zone.rooms[key], zone.rooms[key].get("state_of")
    later = f"\nIt is {zone.rooms[of]['name']} later on: begin with a copy of scenes/{of}.py once that is built, so that the two show one place.\n" if of else ""
    return f'''"""{r["name"]} ({r["id"]}): {_line(r["title"])}, blocked out in Blender on the field's exact camera.

What the picture must show: {_line(r.get("changes") if of else r.get("subject"))}
{later}
A STARTING SCENE written by tools/zone.py: bare ground and the zone's sun. How a blockout is built: studies/aerie-campaign/
blockout/BUILDING.md; two to read beside it: that folder's scenes/shrine.py and scenes/rainhall.py (but not its sun: every room of a
zone has the same one, and three of Highgale's were blocked out under suns that the art pass could not use).
"""
{chr(10).join(HEAD)}
import bl_block as B  # noqa: E402
import rooms  # noqa: E402

S = B.Stage("{key}")
S.ground(extent=(-6000, -4000, 6000, 9000))
# the zone's one sun, from zone.toml ({SUN} is Highgale's, until there is one)
S.sun(direction=rooms.ZONE.sun or {SUN}, energy=7.0, colour=(1.0, 0.92, 0.82), sky="#b7c3cb", sky_strength=0.7)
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
        if len(states) == 1:
            out.append("# (Lint will say that nothing here sets the flag: another room does. Leave the rows as they are.)")
        else:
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
    head = [f"# {r['name']}: {_line(r['title'])}. LOGIC ONLY (hand-written).", "#",
            f"# Placement (camera, walkmesh, layers, spawn, arrivals, doors, zones, markers) is {r['name'].lower()}.scene.toml, written by",
            f"# ../blockout/hm.py wire from ../blockout/plans/{key}.py; the build joins the two by name."]
    if win:
        head += ["#", f"# This room's own flags are {win[0]}-{win[1]}; none used yet. Give every scene and choice an explicit one: rooms deployed one at",
                 "# a time share the automatic ones."]
    body = ["", "[field]", f"id = {r['id']}", f'name = "{r["name"]}"', "area = 11", f"title = {_quoted(r['title'])}", ""]
    if who in LEADERS:
        body += ["[player]", f'model = "GEO_MAIN_F0_{LEADERS[who]}"        # {who} leads here, on every visit (zone.toml)', ""]
    elif who:
        body += [f"# [player] model = ...      {who} leads here (zone.toml): name the model, or the game draws Zidane", ""]
    gates = _door_gates(zone, key)
    return "\n".join(head + body + (gates[1:] + [""] if gates else []))


def written_here(zone):
    """Whether the zone's campaign.toml is this program's own: then it is written again, and may be behind the plan until it is."""
    f = zone.dir / "campaign.toml"
    return f.is_file() and f.read_text(encoding="utf-8").startswith(GENERATED)


def campaign_toml(zone):
    """The kit's own commands read a campaign.toml. The doors are in it as [[edge]] rows: without them lint-campaign calls
    every room but the first unreachable."""
    made = [k for k in zone.rooms if zone.file(k, "toml").is_file()]
    first = zone.entry if zone.entry in made else made[0]
    out = [GENERATED, "#", "# A folder of its own on purpose: deploy-campaign replaces the whole mod folder it is given. While the zone is being made,",
           "# deploy one room at a time: py tools/deploy_field.py <room>.field.toml --id <id> --name <NAME> --mod-folder FF9CustomMap (the walk in the game",
           "# reads the room from that folder)."] + ([] if first == zone.entry else [f"# The zone starts in {zone.rooms[zone.entry]['name']}, which has no files yet."])
    out += ["", "[campaign]", f"name = {_quoted(zone.title)}", f'mod_folder = "FF9CustomMap-{zone.slug}"', f"id_base = {min(r['id'] for r in zone.rooms.values())}"]
    out += [] if zone.flag_base is None else [f"flag_base = {zone.flag_base}", f"flags_per_field = {zone.flags_per_room}"]
    out += [f'entry_field = "{zone.rooms[first]["name"]}"', "entry_entrance = 0"]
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
    if zone.dir.parent.name != "studies":
        raise R.ZoneError(f"{zone.dir} does not stand right under studies/, and the room tools work nowhere else: copy it to studies/{zone.slug} first")
    keys = list(keys or zone.order)
    for k in keys:
        if k not in zone.rooms:
            raise R.ZoneError(f"no room is called {k}: one of {', '.join(zone.order)}")
        of = zone.rooms[k].get("state_of")
        if of and of not in keys and not zone.file(of, "plan").is_file():
            raise R.ZoneError(f"{k} takes its floor from {of}, which has no plan yet: name both")
    bare = [k for k in keys if not zone.file(k, "toml").is_file() and not (C._said(zone.rooms[k]["title"]) and C._said(zone.rooms[k].get("leader")))]
    if bare:
        raise R.ZoneError(f"fill in title and leader of {', '.join(bare)} first: they go into the rooms' files, and those are written once")
    done = []
    _write(zone.dir / "blockout" / "rooms.py", _template("rooms.py"), done)
    for rel in borrow.TOOLS:
        name = Path(rel).name
        _write(zone.dir / rel, _template("walk_room.py", SLUG=zone.slug) if name == "walk_room.py" else _template("tool.py", TOOL=name), done)
    _write(zone.dir / "artpass" / "kit.py", _template("kit.py", TITLE=_line(zone.title), SUN=SUN), done)
    for k in keys:
        _write(zone.file(k, "plan"), plan_py(zone, k), done)
        _write(zone.file(k, "scene"), scene_py(zone, k), done)
        _write(zone.file(k, "toml"), field_toml(zone, k), done)
    camp = zone.dir / "campaign.toml"
    text = campaign_toml(zone)
    if not camp.exists() or (camp.read_text(encoding="utf-8").startswith(GENERATED) and camp.read_text(encoding="utf-8") != text):
        camp.write_text(text, encoding="utf-8", newline="\n")
        done.append(camp)
    return done
