"""A zone's plan as data: ``zone.toml`` in, the ``rooms`` module the shared room tools expect out.

A ZONE is a place of connected rooms made from scratch (Black Lantern Village, Highgale Heights), kept in one folder
right under ``studies/``. Its plan has one owner, ``studies/<zone>/zone.toml``: the rooms with their ids and cameras,
the doors, who the player walks as in each room, the story's beats, what each picture must show, which rooms show each
other, which gaps may be crossed, which rooms come back in a later state. A plan written that way can be checked by a
program before anything is built (``checks.py``). Every key is explained in ``templates/zone.toml``.

The blockout and art-pass tools (studies/village-cave-campaign, studies/aerie-campaign) know a zone only through
``import rooms``: a module with ROOMS, CAMERAS, ORDER, Room and a few functions. ``expose`` builds that module from the
zone.toml, so a new zone's ``blockout/rooms.py`` is a few lines and the two cannot disagree.

A room that comes back changed (the bridge rebuilt, an airship on the yard) is a room of its own, because its picture is:
a [[room]] row with ``state_of``. It takes its base room's kind, camera and doors, and every door that leads to the base
leads to it from the flag in ``from`` on (``leads``). The plan says no more about that: in the game it is one [[gateway]]
with a ``later`` row. Never two doors on one spot: the engine asks only the first zone that holds the player
(EventEngine.TreadQuad), open or shut, and the other is dead. A ``from`` on any other room says that nobody comes in before
that flag is set. Whether a door is right depends on when the player comes to it: ``Zone.told`` is the story in its order, and
``stretches`` says where one can stand in it. The checks of the built doors, the ways in and the later ways back go by that.

The two zones that came first keep their rooms in ``blockout/rooms.py`` and ``campaign.toml``. ``load`` reads those as
well, and such a zone may still have a zone.toml: with ``rooms_from = "blockout/rooms.py"`` its [[room]] rows add the
planning columns to the rooms there, which stay the one owner of ids, cameras and doors, and the later states that are
planned and not in rooms.py yet.

Runs in Blender's Python as well as ours: standard library only, nothing imported from the kit at import time.
"""
from __future__ import annotations

import difflib
import importlib.util
import itertools
import os
import re
import sys
import tomllib
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KIT = REPO / "ff9mapkit"

# The six cameras the two zones used, all of them walked in the game. A zone may add its own in [camera.<name>]: walk
# that one on a scratch room first, as Highgale did with ``high`` and ``low`` (its README, *Checks before the blockout*).
CAMERAS = {
    "ext": {"pitch": 28.0, "distance": 5700, "fov": 34.0},
    "ext_wide": {"pitch": 28.0, "distance": 5700, "fov": 34.0, "range": [768, 448], "window_width": 384,
                 "scroll": {"enabled": True}},
    "int": {"pitch": 27.0, "distance": 4500, "fov": 34.0},
    "cave": {"pitch": 36.0, "distance": 5000, "fov": 36.0},
    "high": {"pitch": 48.0, "distance": 5700, "fov": 34.0},
    # far back with a long lens: nearer, the engine clips the player at the front of the floor
    "low": {"pitch": 6.0, "distance": 9000, "fov": 22.0},
}
KINDS = ("exterior", "interior", "cave")
PERSON = 530.0          # a person to the hat's tip, measured in the game (studies/aerie-campaign/artpass/people.py)
OWNED = ("id", "name", "title", "kind", "camera", "mood", "exits", "scene_entrances")     # what a rooms.py owns when a zone has one
# every table of a zone.toml and the keys that something reads (``note`` is free in all of them): a misspelled one would
# otherwise switch its check off without a word
COLUMNS = {
    "zone": "title prefix entry flag_base flags_per_room story_flags sun person rooms_from",
    "room": "key id name title kind camera mood exits subject leader light save fights wide_because one_way state_of from changes by_scene no_flags "
            "scene_entrances flags",
    "beat": "id room leader light what does needs sets clears needed",
    "show": "room what at high from faces sunlit",
    "gap": "room what width cross",
    "pair": "rooms what first one_way unseen",
    "battle": "id name room",
    "flag": "name index what",
    "camera": "pitch distance fov yaw range window_width scroll proj depth_offset viewport center_offset borrow control_direction entry_settle",    # the kit's own
}


def _whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _words(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def _point(v):
    return isinstance(v, list) and len(v) in (2, 3) and all(_number(x) for x in v)


def starts_of(row):
    """The numbers of a row's ``flags``: one, or a list of them. [] where it says none."""
    v = row.get("flags")
    return [v] if _whole(v) else [n for n in v if _whole(n)] if isinstance(v, list) else []


def joined(spans):
    """Pairs of first and last number in order, those that touch joined into one."""
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


# what a column holds. A slip in the shape (a word where a number goes) would stop a check half-way, so it is refused here with the row's name;
# the columns that are not listed have a check of their own that says more (a room's id and exits, a gap's width, a flag's index)
HOLDS = {
    "a whole number": (_whole, "zone.flag_base zone.flags_per_room zone.story_flags"),
    "a number": (_number, "zone.person show.high"),
    "true or false": (lambda v: isinstance(v, bool), "room.save room.by_scene room.no_flags beat.needed show.sunlit pair.one_way"),
    "words in quotes": (lambda v: isinstance(v, str),
                        "zone.title zone.prefix zone.entry zone.rooms_from room.name room.title room.kind room.camera room.subject room.leader room.light "
                        "room.wide_because room.state_of room.from room.changes beat.id beat.room beat.leader beat.light beat.what beat.does show.room show.what "
                        "show.faces gap.room gap.what gap.cross pair.what pair.first battle.name battle.room flag.name flag.what"),
    "a list of names": (_words, "room.one_way pair.rooms"),
    "a whole number or a list of them": (lambda v: _whole(v) or isinstance(v, list) and bool(v) and all(_whole(x) for x in v), "room.flags"),
    "a list of entrance numbers": (lambda v: isinstance(v, list) and all(_whole(x) for x in v), "room.scene_entrances"),
    "a name or a list of names": (lambda v: isinstance(v, str) or _words(v), "room.fights beat.needs beat.sets beat.clears pair.unseen"),
    "a list of the game's room numbers": (lambda v: isinstance(v, list) and all(_whole(x) for x in v), "room.mood"),
    "a place, [east, north, up]": (_point, "show.at"),
    'a place ([east, north] or "arrival 1") or a list of them': (
        lambda v: isinstance(v, str) or _point(v) or isinstance(v, list) and bool(v) and all(isinstance(x, str) or _point(x) for x in v), "show.from"),
}
# an art scene is artpass/<key>.py, beside the tools of these names
TOOL_NAMES = ("art", "dryrun", "kit", "lib", "people", "with_kit")


class ZoneError(ValueError):
    """The zone folder or its zone.toml cannot be read as a zone."""


@dataclass(eq=False)
class Step:
    """One step of the story: a beat of the plan with what story.toml's scene of the same id adds, or a scene that has no beat."""
    beat: int | None                                # its place among the plan's beats
    id: str
    rooms: set                                      # where it plays
    sets: list                                      # the flags it sets
    clears: list
    scene: str = ""                                 # the id of its scene in story.toml


@dataclass
class Zone:
    dir: Path
    source: str                                     # the file the rooms were read from
    title: str
    prefix: str
    entry: str
    rooms: dict                                     # key -> its row (id, name, title, kind, camera, mood, exits, ...)
    cameras: dict
    flag_base: int | None = None
    flags_per_room: int = 8
    story_flags: int | None = None                  # the first of the zone's shared story flags
    person: float = PERSON
    sun: tuple | None = None                        # the way sunlight travels: (east, north, up)
    beats: list = field(default_factory=list)       # the story, one row a beat
    shows: list = field(default_factory=list)       # what a picture must show, and from where
    pairs: list = field(default_factory=list)       # rooms that show each other
    gaps: list = field(default_factory=list)        # every drop or chasm, and whether anyone may cross it
    battles: list = field(default_factory=list)     # the ids its battles have or will have: one list with the rooms'
    flags: list = field(default_factory=list)       # the numbers of the flags the whole zone shares
    odd: list = field(default_factory=list)         # (table, key, the key it may have meant): written and read by nobody
    planned: bool = False                           # read from a zone.toml, so its planning columns are expected

    @property
    def order(self):
        return list(self.rooms)

    @property
    def states(self):
        """The rooms that are a later state of another."""
        return [k for k, r in self.rooms.items() if r.get("state_of")]

    def base(self, key):
        """The room itself, or the room it is a later state of."""
        return self.rooms.get(key, {}).get("state_of") or key

    @cached_property
    def turning(self):
        """The flags that a room waits for: those that turn a room into another, and those before which nobody comes into one."""
        return list(dict.fromkeys(r["from"] for r in self.rooms.values() if r.get("from")))

    @cached_property
    def script(self):
        """The scenes of story.toml, act by act (``_scenes``)."""
        return _scenes(self)

    def scene_of(self, beat):
        """The scene that a beat's id names. A scene in two rooms may have a beat for each of them: S27, and "S27, second half"."""
        beat = str(beat or "")
        return beat if any(beat == sid for sid, _rooms, _sets in self.script) else beat.partition(",")[0].strip()

    @cached_property
    def _steps(self):
        """A ``Step`` for every beat of the plan, and between them the scenes of story.toml that have no beat. A scene belongs to the beat of its id, or else to
        the next one that sets the same turning flag; what it sets beyond the beats counts there. One without a beat stands where the script has it: behind
        the scene before it, and before the next that has a beat. Between those two the ids say which of the plan's other beats come first (``unsaid``)."""
        out = [Step(n, str(b.get("id") or ""), {b.get("room")} & self.rooms.keys(), _listed(b.get("sets")), _listed(b.get("clears"))) for n, b in enumerate(self.beats)]
        first, last = ({self.scene_of(s.id): s for s in steps if s.id} for steps in (out[::-1], out[:]))
        setter, at = {f: s for s in reversed(out) for f in s.sets}, 0

        def beat(sid, sets, named):
            return named.get(sid) or next((setter[f] for f in sets if f in self.turning and f in setter and out.index(setter[f]) >= at), None)
        for n, (sid, rooms, sets) in enumerate(self.script):
            step = beat(sid, sets, last)
            if step is None:
                stop = next((s for i, _rooms, flags in self.script[n + 1:] for s in [beat(i, flags, first)] if s), None)
                while at < len(out) and out[at] is not stop and _ranked(out[at].id) < _ranked(sid):
                    at += 1
                step = Step(None, sid, set(), [], [])
                out.insert(at, step)
            step.scene = first.get(sid, step).scene = sid
            step.rooms.update(rooms)
            step.sets.extend(f for f in sets if f not in setter or step.beat is None)
            at = out.index(step) + 1
        return out

    @cached_property
    def unsaid(self):
        """{the id of a scene without a beat: [the beats without a scene beside it]}, where nothing says which of them comes first. Between two steps that both
        files have, the ids say it, if they are of one kind and stand in their order."""
        out, steps = {}, self._steps
        both = [-1, *(n for n, s in enumerate(steps) if s.beat is not None and s.scene), len(steps)]
        for a, b in zip(both, both[1:]):
            beats = [s for s in steps[a + 1:b] if s.beat is not None]
            if beats and not _in_order([s.id for s in steps[max(a, 0):b + 1]]):
                out.update({s.id: beats for s in steps[a + 1:b] if s.beat is None})
        return out

    @cached_property
    def placed(self):
        """The flags that have a place in the story: a beat or a scene sets them."""
        return {f for step in self._steps for f in step.sets}

    @cached_property
    def unplaced(self):
        """The turning flags of which nobody says when they are set."""
        return [f for f in self.turning if f not in self.placed]

    @cached_property
    def told(self):
        """The story in its order, as far as rooms and flags go: the steps that somebody says, and last, in the order of the rows and in no particular room,
        the turning flags that nobody places."""
        return self._steps + [Step(None, "", set(), [f], []) for f in self.unplaced]

    @cached_property
    def begins(self):
        """For each step of ``told``, the flags that are set as it begins."""
        out, flags = [], frozenset()
        for step in self.told:
            out.append(flags)
            flags = (flags | set(step.sets)) - set(step.clears)
        return out

    @cached_property
    def when(self):
        """flag -> its place in the order in which the story first sets them. Two in one step: as they are written there."""
        return {f: n for n, f in enumerate(dict.fromkeys(f for step in self.told for f in step.sets))}

    @cached_property
    def plays(self):
        """room -> [the flags that are set as each of its beats and scenes begins]."""
        out = {}
        for step, flags in zip(self.told, self.begins):
            for k in step.rooms:
                out.setdefault(k, []).append(flags)
        return out

    @cached_property
    def later(self):
        """room -> its later states that doors lead to (not one that only a scene enters), in the order of the story."""
        out = {}
        for k in sorted((k for k in self.states if not self.rooms[k].get("by_scene")), key=lambda k: self.when.get(self.rooms[k].get("from"), len(self.when))):
            out.setdefault(self.rooms[k]["state_of"], []).append(k)
        return out

    @cached_property
    def walked(self):
        """``stretches`` as the plan alone has them, whatever the rooms' files shut."""
        return stretches(self)

    @property
    def slug(self):
        return self.dir.name

    @cached_property
    def flag_starts(self):
        """{room: the first of its story flags, once for each block of them}: as its row says (``flags = N``, or a list), and for the others, in the order of
        the rooms, the next that are free from the zone's first on. {} where neither the zone nor a row says a number."""
        said, k = {key: starts_of(r) for key, r in self.rooms.items() if r.get("flags") is not None}, max(1, self.flags_per_room)
        base = min((n for starts in said.values() for n in starts), default=None) if self.flag_base is None else self.flag_base
        if base is None:
            return {}
        taken = [n for starts in said.values() for n in starts]
        free = (n for n in itertools.count(base, k) if all(abs(n - m) >= k for m in taken))
        return {key: said[key] if key in said else [next(free)] for key in self.rooms}

    def flag_windows(self, key):
        """The room's own blocks of flags: [(first, last)]."""
        starts = [] if self.rooms[key].get("no_flags") else self.flag_starts.get(key, [])
        return [(n, n + self.flags_per_room - 1) for n in starts]

    @property
    def flag_spans(self):
        """[(first, last)] of all the rooms' own blocks, those that touch joined into one."""
        return joined(w for key in self.rooms for w in self.flag_windows(key))

    def flag_claims(self):
        """[(first, last, what)]: the flags this zone holds: its rooms' blocks, and its shared ones from the first to the last."""
        shared = [n for n in (self.story_flags, *(f.get("index") for f in self.flags)) if _whole(n)]
        return [(a, b, "the rooms' blocks") for a, b in self.flag_spans] + ([(min(shared), max(shared), "the shared flags")] if shared else [])

    def wide(self, key):
        """Whether the room's canvas is wider than one screenful."""
        return self.cameras.get(self.rooms[key]["camera"], {}).get("range", [384, 448])[0] > 384

    def file(self, key, what):
        """Where a room's file lives: 'plan', 'scene', 'art_scene', 'brief', 'record', 'toml', 'scene_toml', 'art'."""
        name = self.rooms[key]["name"]
        at = {"plan": f"blockout/plans/{key}.py", "scene": f"blockout/scenes/{key}.py",
              "art_scene": f"artpass/{key}.py", "brief": f"brief/{key}.md", "record": f"rooms/{key}.md",
              "toml": f"{name}/{name.lower()}.field.toml", "scene_toml": f"{name}/{name.lower()}.scene.toml",
              "art": f"{name}/art"}
        return self.dir / at[what]


# --------------------------------------------------------------------------- reading a zone
def _ranked(name):
    """An id as something to sort by: S2 before S10, and S02 before S02b."""
    return [(0, int(p)) if p.isdecimal() else (1, p) for p in re.findall(r"\d+|\D+", str(name))]


def _in_order(ids):
    """Whether these ids are of one kind and stand in their order: S02, S02b, S10. Names have no order."""
    ranks = [_ranked(i) for i in ids]
    return all(a[:1] == b[:1] and a < b for a, b in zip(ranks, ranks[1:]))


def _listed(v):
    """A name, or a list of names, as a list."""
    return [v] if isinstance(v, str) else [f for f in v if isinstance(f, str)] if isinstance(v, (list, tuple)) else []


def _scenes(zone):
    """[(id, the rooms it plays in, the flags it sets)] of the scenes in the zone's story.toml, act by act as the script is read. Nothing, when it cannot be
    read: ``checks.run`` says why."""
    try:
        raw, key = read_toml(zone.dir / "story.toml"), {r["name"]: k for k, r in zone.rooms.items()}
    except (OSError, ZoneError):
        return []
    rows, acts = ([row for row in raw[t] if isinstance(row, dict)] if isinstance(raw.get(t), list) else [] for t in ("scene", "act"))
    acts = [a.get("id") for a in acts]
    rows.sort(key=lambda s: acts.index(s.get("act")) if s.get("act") in acts else len(acts))
    parts = [[p for p in s.get("part", ()) if isinstance(p, dict)] if isinstance(s.get("part"), list) else [] for s in rows]
    return [(str(s.get("id") or ""), {key[n] for n in (s.get("room"), *(p.get("room") for p in more)) if isinstance(n, str) and n in key}, _listed(s.get("sets"))) for s, more in zip(rows, parts)]


def read_toml(path):
    try:
        return tomllib.loads(Path(path).read_text(encoding="utf-8-sig"))
    except ValueError as e:                                     # no TOML, or no UTF-8
        raise ZoneError(f"{path}: {e}") from None


def _name_of(row):
    return row.get("key") or row.get("id") or row.get("name") or row.get("what") or row.get("room") or ""


def _shapes(raw, path):
    """Refuse a table or a column of the wrong shape, by the row's name."""
    kinds = {col: (kind, test) for kind, (test, cols) in HOLDS.items() for col in cols.split()}
    for table, rows in raw.items():
        if table not in COLUMNS:
            continue                                            # ``_odd`` lists it
        one = table in ("zone", "camera")
        if one != isinstance(rows, dict):
            raise ZoneError(f"{path}: write [{table}{'.<name>' if table == 'camera' else ''}], one bracket: there is one" if one else
                            f"{path}: write [[{table}]], two brackets: there can be several")
        for r in [rows] if one else rows:
            for col, v in r.items():
                kind, test = kinds.get(f"{table}.{col}", (None, None))
                if test and not test(v):
                    raise ZoneError(f"{path}: {f'{table} {_name_of(r) if not one else str()}'.strip()}: {col} holds {kind}, got {v!r}")
    for name, cam in (raw.get("camera") or {}).items():
        if not (isinstance(cam, dict) and _number(cam.get("pitch"))):
            raise ZoneError(f"{path}: [camera.{name}] needs a pitch, in degrees down from level")


def _odd(raw):
    """The tables and keys of a zone.toml that nothing reads."""
    out, near = [], lambda key, all_: next(iter(difflib.get_close_matches(key, all_, 1, 0.6)), None)
    for table, rows in raw.items():
        if table not in COLUMNS:
            out.append(("zone.toml", table, near(table, list(COLUMNS))))
            continue
        known = (COLUMNS[table] or "").split()
        named = [(f"camera.{n}", r) for n, r in rows.items()] if table == "camera" else [(f"{table} {_name_of(r)}".strip(), r) for r in (rows if isinstance(rows, list) else [rows])]
        out += [(where, k, near(k, known)) for where, r in named for k in r if k not in known and k != "note"]
    return out


def _exits(raw, key):
    """``{ to_lane = ["lane", 1] }`` -> {exit: (room key, the entrance it arrives by)}."""
    if not isinstance(raw or {}, dict):
        raise ZoneError(f'room {key}: exits are written {{ to_lane = ["lane", 1] }}, got {raw!r}')
    out = {}
    for name, to in (raw or {}).items():
        if not (isinstance(to, (list, tuple)) and len(to) == 2 and isinstance(to[0], str) and isinstance(to[1], int)):
            raise ZoneError(f'room {key}, exit {name}: write it as {name} = ["<room key>", <entrance number>], got {to!r}')
        out[name] = (to[0], int(to[1]))
    return out


def _row(r, prefix, path, taken):
    """One [[room]] row with its defaults filled in."""
    key = r.get("key")
    if not isinstance(key, str) or not key.isidentifier():
        raise ZoneError(f"{path}: every [[room]] needs a key that is one plain word, got {key!r}")
    if key in taken:
        raise ZoneError(f"{path}: two rooms are called {key}")
    if key.lower() in TOOL_NAMES:
        raise ZoneError(f"{path}: a room cannot have the key {key}: artpass/{key}.py is a tool")
    if not _whole(r.get("id")):
        raise ZoneError(f"{path}: room {key} needs an id (a whole number)")
    row = dict(r)
    row["name"] = r.get("name") or f"{prefix}_{key.upper()}"
    row["exits"] = None if r.get("state_of") and "exits" not in r else _exits(r.get("exits"), key)      # None: the base room's, ``_settle``
    return row


def _settle(rooms, path):
    """The defaults of every row: a later state's come from the room it is a state of, its doors too, word for word (``leads`` says where they lead by then)."""
    for key, r in rooms.items():
        of = r.get("state_of")
        if of and (of not in rooms or rooms[of].get("state_of")):
            raise ZoneError(f"{path}: room {key} is a later state of {of!r}, which is not a room" if of not in rooms
                            else f"{path}: room {key}: {of} is a later state itself; name the room both are states of")
        like = rooms[of] if of else {}
        r["kind"], r["camera"] = r.get("kind") or like.get("kind", "exterior"), r.get("camera") or like.get("camera", "ext")
        r["mood"], r["title"] = list(r.get("mood") or like.get("mood", [])), r.get("title") or like.get("title") or key
        if r.get("exits") is None:
            r["exits"] = dict(like.get("exits", {}))
            r.setdefault("one_way", like.get("one_way", []))
    return rooms


def _import_rooms(path):
    """A zone's own rooms.py, under a private name (two zones' modules must not meet in ``sys.modules``)."""
    spec = importlib.util.spec_from_file_location(f"_zone_rooms_{path.parents[1].name.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def from_rooms_py(folder, rel="blockout/rooms.py"):
    """Black Lantern Village and Highgale Heights: the registry is Python, the rest is in campaign.toml."""
    mod = _import_rooms(folder / rel)
    camp = folder / "campaign.toml"
    raw = read_toml(camp) if camp.is_file() else {}
    c, said = raw.get("campaign") or {}, {m.get("name"): m["flags"] for m in raw.get("field") or [] if starts_of(m)}
    rooms = {k: {**r, **({"flags": said[r["name"]]} if r["name"] in said else {})} for k, r in mod.ROOMS.items()}
    names = [r["name"] for r in rooms.values()]
    prefix = os.path.commonprefix(names).split("_")[0] or names[0].split("_")[0]
    entry = next((k for k, r in rooms.items() if r["name"] == c.get("entry_field")), next(iter(rooms)))
    return Zone(dir=folder, source=rel, title=c.get("name") or folder.name, prefix=prefix, entry=entry, rooms=rooms,
                cameras={k: dict(v) for k, v in mod.CAMERAS.items()}, flag_base=None if said else c.get("flag_base"),
                flags_per_room=int(c.get("flags_per_field", 8)))


def from_toml(path):
    raw = read_toml(path)
    _shapes(raw, path)
    z, own_cameras = raw.get("zone") or {}, {k: dict(v) for k, v in (raw.get("camera") or {}).items()}
    if z.get("rooms_from"):
        zone = from_rooms_py(path.parent, z["rooms_from"])
        zone.cameras.update(own_cameras)                        # for the later states that are listed here only
        made = set(zone.rooms)
        for r in raw.get("room", []):
            if r.get("key") in made:
                both = [k for k in OWNED if k in r]
                if both:
                    raise ZoneError(f"{path}: room {r['key']} states {', '.join(both)}, which {z['rooms_from']} owns: take them out here")
                zone.rooms[r["key"]].update({k: v for k, v in r.items() if k != "key"})
            elif r.get("state_of"):
                zone.rooms[r["key"]] = _row(r, zone.prefix, path, zone.rooms)
            else:
                raise ZoneError(f"{path}: {z['rooms_from']} has no room {r.get('key')!r} (only a later state may be listed here first)")
        _settle(zone.rooms, path)
        zone.title = z.get("title") or zone.title
    else:
        for need in ("title", "prefix", "entry"):
            if not z.get(need):
                raise ZoneError(f"{path}: [zone] needs {need}")
        cams = {**{k: dict(v) for k, v in CAMERAS.items()}, **own_cameras}
        prefix, rooms = str(z["prefix"]).rstrip("_").upper(), {}
        for r in raw.get("room", []):
            rooms[r.get("key")] = _row(r, prefix, path, rooms)
        if not rooms:
            raise ZoneError(f"{path}: no [[room]] rows")
        zone = Zone(dir=path.parent, source=path.name, title=z["title"], prefix=prefix, entry=z["entry"], rooms=_settle(rooms, path),
                    cameras=cams, flag_base=z.get("flag_base"), flags_per_room=int(z.get("flags_per_room", 8)))
    sun = z.get("sun")
    if sun is not None and not (_point(sun) and len(sun) == 3 and sun[2] < 0):
        raise ZoneError(f"{path}: sun = [east, north, up] is the way sunlight travels, so its last number is below 0")
    zone.story_flags, zone.person = z.get("story_flags"), float(z.get("person", PERSON))
    zone.sun = tuple(float(v) for v in sun) if sun else None
    zone.beats, zone.shows, zone.pairs, zone.gaps, zone.battles, zone.flags = (
        list(raw.get(k, [])) for k in ("beat", "show", "pair", "gap", "battle", "flag"))
    zone.odd, zone.planned = _odd(raw), True
    return zone


def load(folder):
    """The zone in ``folder`` (a study folder, or its zone.toml)."""
    folder = Path(folder).resolve()
    if folder.is_file():
        folder = folder.parent
    if (folder / "zone.toml").is_file():
        return from_toml(folder / "zone.toml")
    if (folder / "blockout" / "rooms.py").is_file():
        return from_rooms_py(folder)
    raise ZoneError(f"{folder}: no zone here (looked for zone.toml, then blockout/rooms.py)")


def zones(repo=None):
    """({folder name: zone}, {folder name: why it could not be read}) for every zone under studies/."""
    out, bad = {}, {}
    for d in sorted((Path(repo or REPO) / "studies").glob("*")):
        if (d / "zone.toml").is_file() or (d / "blockout" / "rooms.py").is_file():
            try:
                out[d.name] = load(d)
            except Exception as e:                      # noqa: BLE001 -- another zone's broken file must not hide this one's checks
                bad[d.name] = f"{type(e).__name__}: {e}"
    return out, bad


def shape(zone):
    """How the rooms hang together, counted from the plan as studies/zone-planning/stock/stock_zones.py counts the game's own places (a room and its
    later states are one): how many other rooms a room's doors lead to (the median, the most), ways round, and the most doors between two rooms."""
    import statistics
    links = {frozenset((zone.base(a), zone.base(b))) for a, r in zone.rooms.items() for b, _ent in r["exits"].values() if b in zone.rooms}
    near = {k: set() for k in zone.rooms if zone.base(k) == k}
    for pair in links:
        if len(pair) == 2:
            a, b = pair
            near[a].add(b)
            near[b].add(a)
    ways, across, whole = [len(v) for v in near.values() if v], 0, []
    for start in near:
        far = {start: 0}
        for room in (queue := [start]):
            for other in near[room] - far.keys():
                far[other] = far[room] + 1
                queue.append(other)
        whole = max(whole, list(far), key=len)
        across = max(across, *far.values())
    return {"rooms": len(near), "ways": statistics.median(ways) if ways else 0, "most": max(ways, default=0),
            "rings": sum(len(near[k]) for k in whole) // 2 - len(whole) + 1, "across": across}


# --------------------------------------------------------------------------- the ``rooms`` module of a zone.toml
def expose(rooms_file, ns):
    """Fill ``ns`` (a zone's ``blockout/rooms.py``, its ``globals()``) with what the shared tools read: ROOMS, CAMERAS,
    ORDER, Room, room, by_id, from_argv, incoming, check_graph, and the folders HERE, CAMPAIGN and OUT."""
    here = Path(rooms_file).resolve().parent
    campaign = here.parent
    zone = from_toml(campaign / "zone.toml")
    rooms, out = zone.rooms, campaign / "out"

    class Room:
        """One room: its row plus the paths of its files."""

        def __init__(self, key):
            if key not in rooms:
                raise SystemExit(f"no room is called {key}: --room one of {', '.join(rooms)}")
            r = rooms[key]
            self.key = key
            self.id, self.name, self.title, self.kind = r["id"], r["name"], r["title"], r["kind"]
            if r["camera"] not in zone.cameras:
                raise ZoneError(f"room {key}: no camera is called {r['camera']} (one of {', '.join(zone.cameras)})")
            self.camera = dict(zone.cameras[r["camera"]])
            self.camera_preset = r["camera"]
            self.mood = list(r["mood"])
            self.exits = dict(r["exits"])
            self.dir = campaign / self.name
            self.toml = self.dir / f"{self.name.lower()}.field.toml"
            self.scene_toml = self.dir / f"{self.name.lower()}.scene.toml"
            self.art = self.dir / "art"
            self.out = out / key
            self.plan_py = here / "plans" / f"{key}.py"
            self.scene_py = here / "scenes" / f"{key}.py"

        @property
        def range(self):
            return tuple(self.camera.get("range", (384, 448)))

        def kit_camera(self):
            """The engine camera this room's [camera] table builds (the kit's own resolver)."""
            if str(KIT) not in sys.path:
                sys.path.insert(0, str(KIT))
            from ff9mapkit import build
            return build._resolve_one_camera(None, self.camera, bool(self.camera.get("scroll", {}).get("enabled")))

        def plan(self):
            """This room's ground plan module (plans/<key>.py)."""
            spec = importlib.util.spec_from_file_location(f"plan_{self.key}", self.plan_py)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod

    def by_id(fid):
        return next(Room(k) for k, r in rooms.items() if r["id"] == fid)

    def from_argv(argv, default=None):
        """The room named by ``--room <key>`` in an argument list."""
        if "--room" in argv:
            return Room(argv[argv.index("--room") + 1])
        if default is None:
            raise SystemExit("--room <key> is required: one of " + ", ".join(rooms))
        return Room(default)

    ns.update(HERE=here, CAMPAIGN=campaign, OUT=out, ZONE=zone, ROOMS=rooms, CAMERAS=zone.cameras, ORDER=list(rooms),
              Room=Room, room=Room, by_id=by_id, from_argv=from_argv, incoming=lambda key: incoming(zone, key),
              check_graph=lambda: door_problems(zone))


# --------------------------------------------------------------------------- the doors
def now(zone, place, flags):
    """What the room ``place`` is while these flags are set: the last of its later states whose flag is among them, else the room as it was. None while
    nobody can come in: its own ``from`` is not set."""
    if zone.rooms[place].get("from") and zone.rooms[place]["from"] not in flags:
        return None
    return next((k for k in reversed(zone.later.get(place, [])) if zone.rooms[k].get("from") in flags), place)


def there(zone, key, flags):
    """Whether this is what its place is while these flags are set. A later state that only a scene enters can be there from its flag on, until another comes."""
    r = zone.rooms[key]
    if not (r.get("by_scene") and r.get("state_of")):
        return now(zone, zone.base(key), flags) == key
    since = [zone.when.get(zone.rooms[k].get("from"), 0) for k in zone.later.get(r["state_of"], []) if zone.rooms[k].get("from") in flags]
    return r.get("from") in flags and max(since, default=-1) <= zone.when.get(r["from"], 0)


def leads(zone, dst, flags):
    """Where a door to ``dst`` leads while these flags are set: to what that room is by then, for a door follows its room and nothing in the plan has to
    say so. None while the room it names is not there."""
    r, of = zone.rooms[dst], zone.base(dst)
    if r.get("from") and r["from"] not in flags:
        return None
    return dst if dst != of and r.get("by_scene") else now(zone, of, flags)


def turns(zone, dst):
    """Every room that a door to ``dst`` may lead to later on, in the order of the story."""
    of, states = zone.base(dst), zone.later.get(zone.base(dst), [])
    return states[states.index(dst) + 1:] if dst in states else states if dst == of else []


def reach(zone, here, flags, aside=(), shut=lambda room, door, flags: False, rides=lambda room, flags: ()):
    """The rooms the player can come to from ``here`` while these flags are set. A room that a scene or a menu enters (``aside``) counts for as long as it can be
    there. The rooms' files know more: ``shut`` says which doors they keep shut, and ``rides`` where their menu rows, ladders and lifts lead."""
    todo = list({*here, *(now(zone, k, flags) if k == zone.base(k) else k for k in aside if k == zone.base(k) or there(zone, k, flags))} - {None})
    for src in todo:
        doors = [leads(zone, dst, flags) for ex, (dst, _ent) in zone.rooms[src]["exits"].items() if dst in zone.rooms and not shut(src, ex, flags)]
        todo += [to for to in dict.fromkeys([*doors, *rides(src, flags)]) if to and to not in todo]
    return set(todo)


def stretches(zone, left=lambda room, rose, fell: {room}, **files):
    """The story cut wherever a flag changes: [(the flags that are set, the rooms the player can stand in meanwhile)]. Each stretch begins in the room of
    the beat that changed the flags and goes on by the doors (``reach``), and a beat that plays meanwhile brings the party to its room. ``left`` knows from the
    room's file where the scene that sets the flags ``rose``, or clears ``fell``, leaves the party."""
    aside = [k for k, r in zone.rooms.items() if r.get("by_scene") and k not in zone.plays]
    out, flags, here = [], frozenset(), {zone.entry} & zone.rooms.keys()
    for step in zone.told:
        here |= step.rooms
        after = (flags | set(step.sets)) - set(step.clears)
        if after != flags:
            out.append((flags, reach(zone, here, flags, aside, **files)))
            here = {to for k in step.rooms for to in left(k, after - flags, flags - after)} or {now(zone, k, after) for k in zone.rooms if not zone.rooms[k].get("state_of")} - {None}
            flags = after
    return [*out, (flags, reach(zone, here, flags, aside, **files))]


def ways_in(zone, key):
    """[(room, exit, entrance)] of every door by which somebody comes into ``key``: those that name it, and those that have turned to it by the time
    the player uses them."""
    used = {(src, ex) for flags, here in zone.walked for src in here for ex, (dst, _ent) in zone.rooms[src]["exits"].items()
            if dst in zone.rooms and leads(zone, dst, flags) == key} if zone.rooms[key].get("state_of") else ()
    return [(src, ex, ent) for src, r in zone.rooms.items() for ex, (dst, ent) in r["exits"].items() if dst == key or (src, ex) in used]


def incoming(zone, key):
    """entrance -> (source room, exit name) for ``ways_in``. A room and its later states may use one entrance between them (a player only ever comes from
    the one that is there); two doors of one room may not."""
    got = {}
    for src, ex, ent in ways_in(zone, key):
        if ent in got and got[ent][0] == src and (zone.rooms[src]["exits"][got[ent][1]][0] == key) != (zone.rooms[src]["exits"][ex][0] == key):
            turned, extra = (got[ent][1], ex) if zone.rooms[src]["exits"][ex][0] == key else (ex, got[ent][1])
            raise ValueError(f"{src}.{extra}: is one door too many. {src}.{turned} leads to {key} by itself once {zone.rooms[key].get('from') or 'its flag'} is set: "
                             "take the other out of the plan")
        if ent in got and (got[ent][0] == src or zone.base(got[ent][0]) != zone.base(src)):
            raise ValueError(f"{key}: entrance {ent} is written by both {'.'.join(got[ent])} and {src}.{ex}")
        got.setdefault(ent, (src, ex))
    return got


def doors_from(zone, start, without=None):
    """room -> how many doors away from ``start`` (never passing through the room ``without``, as it was or as it has become)."""
    shut = zone.base(without)
    if start not in zone.rooms or start == without or zone.base(start) == without:
        return {}
    dist, todo = {start: 0}, [start]
    while todo:
        k = todo.pop(0)
        for dst in [to for d, _ent in zone.rooms[k]["exits"].values() for to in (d, *turns(zone, d))]:
            if dst in zone.rooms and dst not in dist and zone.base(dst) != shut:
                dist[dst] = dist[k] + 1
                todo.append(dst)
    return dist


def way_back(zone, src, dst):
    return any(zone.base(d) == zone.base(src) for d, _ent in zone.rooms[dst]["exits"].values())


def later_dead_ends(zone, walked=None, shut=lambda room, door, flags: False):
    """[(room, exit, where it leads by then, the flags)] of the doors that lead to a changed room with no way back, while the player can use them. ``walked``
    and ``shut`` as the rooms' files have it, when somebody has asked them (``stretches``)."""
    out = {}
    for flags, here in walked or zone.walked:
        for src in sorted(here):
            for ex, (dst, _ent) in zone.rooms[src]["exits"].items():
                to = leads(zone, dst, flags) if dst in zone.rooms and ex not in (zone.rooms[src].get("one_way") or ()) else None
                if to and to != dst and not way_back(zone, src, to) and not shut(src, ex, flags):
                    out.setdefault((src, ex, to), flags)
    return [(*door, flags) for door, flags in out.items()]


def door_problems(zone):
    """Every door leads to a room that exists and has a way back, no two doors into a room share an entrance, and every room can be reached from the
    entry. A door with no way back on purpose is named in the room's ``one_way``. (What a door leads to later on is ``later_dead_ends``.)"""
    out = []
    for key, r in zone.rooms.items():
        try:
            if 0 in incoming(zone, key):
                out.append(f"{key}: entrance 0 is the default spawn (New Game, a debug warp); no door may write it")
        except ValueError as e:
            out.append(str(e))
        for ex, (dst, _ent) in r["exits"].items():
            if dst not in zone.rooms:
                out.append(f"{key}.{ex}: leads to an unknown room {dst!r}")
            elif ex not in (r.get("one_way") or ()) and not way_back(zone, key, dst):
                out.append(f"{key}.{ex}: {dst} has no door back to {key}")
    if zone.entry not in zone.rooms:
        return out + [f"the entry room {zone.entry!r} is not one of the rooms"]
    near = {k for start in (zone.entry, *(k for k, r in zone.rooms.items() if r.get("by_scene"))) for k in doors_from(zone, start)}
    lost = [k for k in zone.rooms if k not in near and not zone.rooms[k].get("state_of")]
    if lost:
        out.append(f"no way from the entry ({zone.entry}) to: {', '.join(lost)}")
    return out
