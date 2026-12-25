"""The mistakes in a zone's plan that a program can see, before anything is built on them.

Every check here stands for something that was built, walked or painted first and put right afterwards, on Black Lantern
Village or Highgale Heights (the skill ``planning-ff9-zones``, references/what-was-done-twice.md, says what each one
cost). They need no game running, no Blender and no render: the plan's own numbers are enough.

    error     the zone cannot work as written (a door to nowhere, an id somebody else has)
    warning   it will probably have to be done again (a gap that can be jumped, a thing the game never shows)
    note      worth knowing while the plan is still cheap to change

A clean run is not a good plan. Whether the story holds, whether a room says anything and whether it is good to look at
are for people; the skill has those questions.
"""
from __future__ import annotations

import copy
import importlib.util
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from . import registry as R
from .registry import _whole
from .sizes import LEADERS

SCRATCH = range(30000, 32768)               # dev-scratch ids; the engine's field number stops at 32767
CONTENT = range(4000, 9900)                 # shipped custom ids, but for the hole below
RESERVED = range(9000, 9013)                # the engine's own world-map locations
SAFE_FLAGS = range(8712, 14664)             # the story flags a campaign may use (FIRST_SAFE_FLAG, KIT_STANDING_FLOOR in the kit's flags.py)
HUB_FLAGS = 13200                           # from here up a hub of 12 stories keeps the player's place in each (floor(ROOM_FOR_STORIES) in the kit's home.py)
TURN = 200.0                                # a way this wide lets a walker turn round
SQUEEZE = 100.0                             # ... and he can push into one this wide (the narrowest that has trapped the test walk: 102, the Shrine's posts)
POCKET = 140.0                              # how far past the last turning spot counts as a pocket (the real traps: 143, 153, 267)
TALK = 400.0                                # a person answers a press from about this far (Bell Loft: 396 yes, 402 no)
TALK_SHARE = 0.10                           # ... which matters from this share of a look-at's floor up
GAP_PERSONS = 2.0                           # a drop the story calls uncrossable is at least this many persons wide
WATCHED = 3                                 # this many beats in a row in which the player only watches are a film


@dataclass(frozen=True)
class Finding:
    level: str
    where: str
    text: str

    def __str__(self):
        return f"{self.level}: {self.where}: {self.text}"


def _toml(path):
    """A file that is there and can be read, else nothing: ``check_files`` says what is wrong with a room's."""
    try:
        return R.read_toml(path)
    except (OSError, R.ZoneError):
        return {}


def _rows(v):
    """The rows of a table that somebody may have half written. One table alone is looked at as one row; where the kit does not read it that way,
    ``check_files`` says so."""
    return [v] if isinstance(v, dict) else [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def _one(raw, table):
    """A table that a file has once, or nothing when somebody wrote it otherwise."""
    return raw[table] if isinstance(raw.get(table), dict) else {}


def _norm(name):
    """A flag's name as the kit compares it (``flags._norm``)."""
    return "".join(c for c in str(name).lower() if c.isalnum() or c == "_")


class Way(NamedTuple):
    """A way out of a room that is no door: the end of a scene, a menu row, an [ate] row, a ladder, a lift."""
    what: str
    name: object
    col: str                                                    # the column that names the arrival
    to: object                                                  # the room's id
    ent: object
    waits: list = ()                                            # the flags it waits for,
    clear: list = ()                                            # those that have to be clear,
    sets: list = ()                                             # those it sets,
    off: list = ()                                              # and those it clears


def _named(*columns, on=True):
    """The flags that these columns of a row name: those it sets or waits for, or with ``on=False`` those it clears. A column holds a name or a number,
    ``[flag, 1]``, or a list of rows ``{ flag = ..., value = 1 }``."""
    out = []
    for v in columns:
        if isinstance(v, list) and v and not isinstance(v[0], dict):
            v = [{"flag": v[0], "value": v[1] if len(v) > 1 else 1}]
        out += [f.get("flag") for f in v if isinstance(f, dict) and bool(f.get("value", 1)) == on] if isinstance(v, list) else [v] if on else []
    return [f for f in out if _whole(f) or isinstance(f, str)]


def _pulled(raw, rows):
    """The flags of the [[mechanism]] rows that these rows pull: a scene's step or a menu row names one, and its pull sets its flag."""
    names = [r["mechanism"] for r in rows if isinstance(r.get("mechanism"), str)]
    return [m.get("flag") for m in _rows(raw.get("mechanism")) if m.get("name") in names]


def _ways(raw):
    """Every ``Way`` out of a room, from its file."""
    for cs in _rows(raw.get("cutscene")):
        steps = _rows(cs.get("steps"))
        writes = cs.get("flag"), cs.get("set_flags"), *(step.get("set_flag") for step in steps), *_pulled(raw, steps)
        yield Way("scene", cs.get("name"), "then_entrance", cs.get("then_warp"), cs.get("then_entrance"), _named(cs.get("requires_flag")), _named(cs.get("requires_flag_clear")),
                  _named(*writes), _named(*writes, on=False))
    for what, menu in [*(("menu row", m) for m in _rows(raw.get("choice"))), *(("[ate] row", m) for m in _rows(raw.get("ate")))]:
        for row in _rows(menu.get("options")):
            writes = row.get("flag"), row.get("set_flags"), row.get("set_flag"), *_pulled(raw, [row])
            yield Way(what, row.get("text"), "entrance", row.get("warp"), row.get("entrance"), _named(menu.get("requires_flag"), row.get("requires_flag")),
                      _named(menu.get("requires_flag_clear"), row.get("requires_flag_clear")), _named(*writes), _named(*writes, on=False))
    for row in _rows(raw.get("ladder")):
        yield Way("ladder", row.get("name"), "top_entrance", row.get("top_field"), row.get("top_entrance", 0))
    for row in _rows(raw.get("platform")):
        yield Way("lift", row.get("name"), "warp_entrance", row.get("warp_to"), row.get("warp_entrance", 0))


def _tables(table):
    """A table, and every table in it however deep."""
    out = [table]
    for row in out:
        out += [w for v in row.values() for w in (v if isinstance(v, list) else [v]) if isinstance(w, dict)]
    return out


def _writes(raw, on=True):
    """The flags that a room's file sets, or with ``on=False`` those it clears, wherever it does. A [[mechanism]] does it when something pulls it: a scene, a
    menu row, or a spot of its own (``zone``); with nothing to pull it, it only shows what another row has set. A behavior's own flags are none of the story's."""
    every, own = _tables(raw), _tables({k: v for k, v in raw.items() if k not in ("flag", "mechanism", "behavior")})
    levers = [*_pulled(raw, every), *(m.get("flag") for m in _rows(raw.get("mechanism")) if m.get("zone"))] if on else [
        m.get("flag") for m in _rows(raw.get("mechanism")) if m.get("mode") == "toggle"]
    return [*_named(*(row.get(col) for row in every for col in ("set_flag", "set_flags")), *([row] for row in own if "flag" in row), on=on), *_named(*levers)]


class RoomFile:
    """A room's logic file, and what it makes of the ways out of the room: which doors are shut, and where the others lead, while some of the story's
    flags are set."""

    def __init__(self, zone, key):
        self.zone, self.key, self.path, self.raw, self.error = zone, key, zone.file(key, "toml"), {}, None
        try:
            self.raw = R.read_toml(self.path)
        except OSError:                                         # no file yet
            pass
        except R.ZoneError as e:
            self.error = str(e).removeprefix(f"{self.path}: ")
        raw = self.raw
        self.there, self.ways = bool(raw), [*_ways(raw)]
        self.own = {_norm(f["name"]): f["index"] for f in _rows(raw.get("flag")) if isinstance(f.get("name"), str) and _whole(f.get("index"))}
        self.rows = {g["name"]: g for g in _rows(raw.get("gateway")) if isinstance(g.get("name"), str)}
        self.by_id = {r["id"]: k for k, r in zone.rooms.items()}
        self.numbers = {f["index"]: f["name"] for f in zone.flags if _whole(f.get("index")) and isinstance(f.get("name"), str)}
        self.names = {_norm(f): f for f in [*zone.when, *self.numbers.values()]}

    def later(self, ex):
        rows = self.rows.get(ex, {}).get("later")
        return _rows(rows) if isinstance(rows, list) else []

    def room(self, row):
        """The plan's room that a ``later`` row leads to, or None."""
        return self.by_id.get(row["to"]) if _whole(row.get("to")) else None

    def flag(self, v, to=None):
        """The plan's name of the flag that a row names or numbers, else what the row says. A bare number that the plan cannot place is taken on trust in a
        row to a room (``to``) whose flag has no number in the plan yet."""
        if not (_whole(v) or isinstance(v, str)):
            return repr(v)
        n = v if _whole(v) else int(v) if v.strip().isdigit() else self.own.get(_norm(v))
        if n in self.numbers:
            return self.numbers[n]
        want = self.zone.rooms[to].get("from") if to and _whole(v) else None
        return want if want and want not in self.numbers.values() else self.names.get(_norm(v), v)

    def number(self, v):
        """The flag's number, however a row writes it, or what the row says when nobody has given it one: two files may write one flag in two ways."""
        n = v if _whole(v) else int(v) if v.strip().isdigit() else self.own.get(_norm(v))
        return n if n is not None else next((i for i, name in self.numbers.items() if _norm(name) == _norm(v)), _norm(v))

    def set(self, v, flags):
        """Whether the flag is set; None for one that the story does not tell of (a lever's, a chest's)."""
        name = self.flag(v)
        return True if name in flags else False if name in self.zone.when else None

    def gate(self, ex, flags):
        """True when the door is shut, False when it is open, None when nobody can tell from the story."""
        g = self.rows.get(ex, {})
        said = [(self.set(g[col], flags), want) for col, want in (("requires_flag", True), ("requires_flag_clear", False)) if g.get(col) is not None]
        if g.get("blocked") and (g.get("blocked_scenario_min") is not None or g.get("blocked_scenario_max") is not None):
            said.append((None, True))                           # by the game's story counter, which the plan does not know
        if not said:
            return bool(g.get("blocked"))
        return True if any(is_ is not None and is_ != want for is_, want in said) else None if any(is_ is None for is_, _want in said) else False

    def leads(self, ex, dst, flags):
        """The room the open door leads to: the last row whose flag is set, else the one it names. Rows to other places are ``check_turns``'s to report."""
        to = dst
        for row in self.later(ex):
            k = self.room(row)
            if k and self.zone.base(k) == self.zone.base(dst) and self.flag(row.get("requires_flag"), k) in flags:
                to = k
        return to

    def usable(self, way, flags):
        """Whether the player can take this way, as far as the story tells."""
        return all(self.set(f, flags) is not False for f in way.waits) and all(self.set(f, flags) is not True for f in way.clear)

    def rides(self, flags, scenes=False):
        """The rooms that a menu row, a ladder or a lift takes the player to while these flags are set, if they are there, and with ``scenes`` those where its
        scenes end. What an [ate] row shows is only watched."""
        ways = [w for w in self.ways if w.what != "[ate] row" and (scenes or w.what != "scene") and _whole(w.to) and w.to in self.by_id and self.usable(w, flags)]
        return {self.by_id[w.to] for w in ways if R.there(self.zone, self.by_id[w.to], flags)}

    def left(self, rose, fell):
        """The rooms in which the party may be once the flags ``rose`` are set here and ``fell`` cleared: where the scene or the menu row that does one of it
        ends, or this one."""
        ends = [w for w in self.ways if rose & {self.flag(f) for f in w.sets} or fell & {self.flag(f) for f in w.off}]
        return {self.by_id.get(w.to, self.key) if _whole(w.to) else self.key for w in ends} or {self.key}


def room_files(zone):
    """room -> its ``RoomFile``. ``run`` reads them once for all the checks."""
    return {k: RoomFile(zone, k) for k in zone.rooms}


# --------------------------------------------------------------------------- ids, doors, flags
def live_ids(game=None):
    """id -> [(mod folder, registered name), ...] of every field and battle in the installed mod folders. None when there is no
    game here to ask (the check then says so; it does not pass quietly)."""
    if game is None:
        try:
            if str(R.KIT) not in sys.path:
                sys.path.insert(0, str(R.KIT))
            from ff9mapkit import config
            game = config.find_game_path()
        except Exception:                                       # noqa: BLE001 -- no install, or none that can be read
            return None
    out = {}
    for f in sorted(Path(game).glob("FF9*/DictionaryPatch.txt")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\s*FieldScene\s+(\d+)\s+\d+\s+(\S+)", line) or re.match(r"\s*BattleScene\s+(\d+)\s+(\S+)", line)
            if m:
                out.setdefault(int(m.group(1)), []).append((f.parent.name, m.group(2)))
    return out


def campaigns(repo=None, skip=()):
    """(folder name, [(first flag, last flag)] of the rooms' blocks, {id: room name}) of every campaign.toml in the repo."""
    repo, out = Path(repo or R.REPO), []
    for f in sorted([*repo.glob("studies/*/campaign.toml"), *repo.glob("studies/*/*/campaign.toml"),
                     *repo.glob("examples/**/campaign.toml")]):
        if f.parent.resolve() in skip or "out" in f.parts:
            continue
        raw = _toml(f)
        c, rows = raw.get("campaign") or {}, raw.get("field") or []
        base, k = c.get("flag_base"), int(c.get("flags_per_field", 64))
        ids = {m["id"]: m.get("name", "?") for m in rows if isinstance(m.get("id"), int)}
        spans = [(n, n + k - 1) for m in rows for n in R.starts_of(m)] or ([] if base is None else [(base, base + k * max(len(rows), 1) - 1)])
        out.append((f.parent.name, R.joined(spans), ids))
    return out


def check_ids(zone, live=None, others=(), camps=()):
    seen, names, mine = {}, {}, [(k, r["id"], r["name"]) for k, r in zone.rooms.items()]
    for key, _fid, name in mine:
        if name.lower() in names:
            yield Finding("error", key, f"is called {name}, and so is {names[name.lower()]}: they would share one folder and one set of files")
        names.setdefault(name.lower(), key)
        for z in others:
            for k2 in [k2 for k2, r2 in z.rooms.items() if r2["name"].lower() == name.lower()]:
                yield Finding("error", key, f"is called {name}, and so is {z.slug}'s {k2}: two rooms of one name load each other's files")
    for b in zone.battles:
        if not isinstance(b.get("id"), int) or not _said(b.get("name")):
            yield Finding("error", f"battle {b.get('name') or b.get('id') or '?'}", 'needs an id (a whole number) and a name ("HG_STORMROC")')
        else:
            mine.append((f"battle {b['name']}", b["id"], b["name"]))
        if b.get("room") is not None and b["room"] not in zone.rooms:
            yield Finding("error", f"battle {b.get('name') or b.get('id') or '?'}", f"no room is called {b['room']!r}")
    for key, fid, name in mine:
        if fid in seen:
            yield Finding("error", key, f"id {fid} is already {seen[fid]}'s")
        seen.setdefault(fid, key)
        if fid in RESERVED or not (fid in SCRATCH or fid in CONTENT):
            yield Finding("error", key, f"id {fid} is outside the bands a custom field may use (4000-9899 without 9000-9012, or "
                                        "30000-32767 while it is being made)")
        for folder, theirs in (live or {}).get(fid, ()):
            if theirs.upper() != name.upper():
                yield Finding("error", key, f"id {fid} is registered in {folder} as {theirs}: field and battle ids are one list across every mod "
                                            "folder, and a second owner black-screens")
        for z in others:
            for what, theirs in [(f"room {k2}", r2["id"]) for k2, r2 in z.rooms.items()] + [(f"battle {b.get('name')}", b.get("id")) for b in z.battles]:
                if theirs == fid:
                    yield Finding("error", key, f"id {fid} is {z.slug}'s {what}")
        for cname, _spans, ids in camps:
            if fid in ids and not any(z.slug == cname for z in others):
                yield Finding("error", key, f"id {fid} is {ids[fid]} in the campaign {cname}")
    if live is None:
        yield Finding("note", "ids", "no game install to read, so nobody has looked whether these ids are free: check every "
                                     "FF9*/DictionaryPatch.txt before the first deploy")


def check_doors(zone, *files):
    for text in R.door_problems(zone):
        yield Finding("error", "doors", text)
    for src, ex, to, _flags in R.later_dead_ends(zone, *files):
        yield Finding("warning", "doors", f"{src}.{ex}: {to}, where it leads {_once(zone, to)}, has no door back to {src}. (Right if that is meant, or if nobody can be in {src} by "
                                          f"then: one_way = [\"{ex}\"] in {src}'s row says so)")


def check_flags(zone, camps=(), others=()):
    for a, b, what in zone.flag_claims():
        if a not in SAFE_FLAGS or b not in SAFE_FLAGS:
            yield Finding("error", "flags", f"{what} ({a}-{b}) leave the flags a campaign may use, {SAFE_FLAGS.start} to {SAFE_FLAGS.stop - 1}: the game keeps "
                                            "its moogles' letters below them and the kit its own above, and a save is damaged")
        for z in others:
            for c, d, theirs in z.flag_claims():
                if a <= d and c <= b:
                    yield Finding("warning", "flags", f"{what} ({a}-{b}) run into {z.slug}'s, {theirs} ({c}-{d}): on one save each zone finds the other's set")
    if not zone.flag_starts:
        yield Finding("warning", "flags", "no flag_base: every room needs its own block of story flags, clear of other campaigns'")
        return
    had = []
    for key in zone.rooms:
        for a, b in zone.flag_windows(key):
            whose = next((k for c, d, k in had if a <= d and c <= b), None)
            if whose:
                yield Finding("error", key, f"has the flags {a}-{b}, and some of them are {'its own already' if whose == key else f'also of {whose}'}: what is done in one "
                                            "room is then done in the other. Change `flags` in one of the rows")
            had.append((a, b, key))
    for lo, hi in zone.flag_spans:
        if zone.story_flags is not None and lo <= zone.story_flags <= hi:
            yield Finding("error", "flags", f"story_flags starts at {zone.story_flags}, inside the rooms' own blocks ({lo}-{hi})")
        for name, a, b in [(name, a, b) for name, spans, _ids in camps for a, b in spans]:
            if a <= hi and lo <= b and not any(z.slug == name for z in others):
                yield Finding("note", "flags", f"the rooms' blocks {lo}-{hi} run into {name}'s ({a}-{b}): fine while the two never share a "
                                               "save")


def check_shared_flags(zone, files):
    """The flags the whole zone shares have one number each, here and in every room that names them. So has a flag that a room and its later state both
    have: a chest is one chest in both."""
    number, taken = {}, {}
    for f in zone.flags:
        name, n = f.get("name"), f.get("index")
        if not _said(name) or not isinstance(n, int):
            yield Finding("error", f"flag {name or n or '?'}", "needs a name and an index (a whole number)")
            continue
        if _norm(name) in number:
            yield Finding("error", f"flag {name}", "is written twice")
        if n in taken:
            yield Finding("error", f"flag {name}", f"index {n} is already {taken[n]}'s")
        for lo, hi in ((a, b) for a, b in zone.flag_spans if a <= n <= b):
            yield Finding("error", f"flag {name}", f"index {n} lies in the rooms' own blocks ({lo}-{hi})")
        number[_norm(name)], taken[n] = n, name
    seen, at, here = {}, {}, {}
    for key in zone.rooms:
        blocks = [w for k in zone.rooms if zone.base(k) == zone.base(key) for w in zone.flag_windows(k)]
        for f in _rows(files[key].raw.get("flag")):
            name, n, low = f.get("name"), f.get("index"), _norm(f.get("name"))              # the kit reads Flood and flood as one name
            if name is None or not _whole(n):
                continue
            own, first = any(a <= n <= b for a, b in blocks), here.setdefault((zone.base(key), low), (n, key))
            if low in number and number[low] != n:
                yield Finding("error", key, f"calls {n} the flag {name}, and the plan has {name} at {number[low]}")
            elif n not in taken and n in at and _norm(at[n][0]) != low:
                yield Finding("error", key, f"calls {n} the flag {name}, and {at[n][1]} calls it {at[n][0]}: one number is one flag")
            elif low not in number and first[0] != n:
                yield Finding("warning", key, f"calls {n} the flag {name}, and {first[1]} has it at {first[0]}: a chest, a scene or a gate that a room and its later state both have is one "
                                              "thing and keeps its number, or it is as new again. A flag for something else takes another name")
            elif low not in number and not own and low in seen and seen[low][0] != n:
                yield Finding("error", key, f"calls {n} the flag {name}, and {seen[low][1]} has it at {seen[low][0]}")
            elif n in taken and _norm(taken[n]) != low:
                yield Finding("error", key, f"calls {n} the flag {name}, and the plan has {taken[n]} there")
            at.setdefault(n, (name, key))
            if not own:                                         # a room's own flag may have the name of another room's
                seen.setdefault(low, (n, key))


def check_spellings(zone):
    """One flag, one spelling, in the plan and in its script. The kit reads Flood and flood as one name; the questions asked here take them for two."""
    ways = {}
    for name in (*(f.get("name") for f in zone.flags), *zone.turning, *zone.when, *(f for b in zone.beats for col in ("needs", "clears") for f in _list(b.get(col)))):
        if isinstance(name, str):
            ways.setdefault(_norm(name), {})[name] = None
    for first, *others in filter(lambda names: len(names) > 1, ways.values()):
        yield Finding("error", f"flag {first}", f"is also written {' and '.join(others)}: write it one way everywhere, or it is taken for two flags here and for one in the game")


def check_campaign(zone):
    """campaign.toml repeats some of the plan, for the kit's own commands: it must say the same."""
    from . import scaffold                                      # it imports this file
    path = zone.dir / "campaign.toml"
    if scaffold.written_here(zone):
        made = next((k for k in zone.rooms if zone.file(k, "toml").is_file()), None)         # named in the command, or that makes every room that is not there yet
        if not made or path.read_text(encoding="utf-8") != scaffold.campaign_toml(zone):
            yield Finding("warning", "campaign.toml", f"is older than the plan: py tools/zone.py rooms studies/{zone.slug}{f' {made}' if made else ''} writes it again")
        return
    if not path.is_file():
        return
    try:
        raw = R.read_toml(path)
    except R.ZoneError as e:
        yield Finding("error", "campaign.toml", f"cannot be read: {str(e).removeprefix(f'{path}: ')}")
        return
    c, rows = raw.get("campaign") or {}, [m for m in raw.get("field") or [] if not m.get("removed")]     # a room taken out keeps its row
    ids, listed = {r["name"]: r["id"] for r in zone.rooms.values()}, {m.get("name") for m in rows}
    for m in rows:
        if m.get("name") not in ids:
            yield Finding("error", "campaign.toml", f"lists {m.get('name')}, which the plan does not have")
        elif m.get("id") is not None and m["id"] != ids[m["name"]]:
            yield Finding("error", "campaign.toml", f"has {m['name']} at id {m['id']}, and the plan at {ids[m['name']]}")
    first = zone.rooms.get(zone.entry, {}).get("name")
    if first in listed and c.get("entry_field") != first:
        yield Finding("error", "campaign.toml", f"entry_field is {c.get('entry_field')}, and the plan starts in {first}")
    said, key_of = {m["name"]: R.starts_of(m) for m in rows if R.starts_of(m)}, {r["name"]: k for k, r in zone.rooms.items()}
    for name, theirs in said.items():
        mine = zone.flag_starts.get(key_of.get(name))
        if mine and mine != theirs:
            yield Finding("error", "campaign.toml", f"has {name}'s story flags from {_and(theirs)} on, and the plan from {_and(mine)}. Write flags = "
                                                    f"{theirs[0] if len(theirs) == 1 else theirs} into the room's row of the plan: a save holds those")
    for want, got, what in ((None if said else zone.flag_base, c.get("flag_base"), "flag_base"),
                            (zone.flags_per_room if zone.flag_starts else None, c.get("flags_per_field", 64), "flags_per_field")):
        if want is not None and want != got:
            yield Finding("error", "campaign.toml", f"{what} is {got}, and the plan has {want}")
    if c.get("mod_folder") == "FF9CustomMap":
        yield Finding("note", "campaign.toml", 'mod_folder is the shared "FF9CustomMap": deploy-campaign replaces that whole folder, every '
                                               "other session's work with it. Deploy the rooms one at a time (tools/deploy_field.py --id)")


def _and(numbers):
    return " and ".join(map(str, numbers))


def _blocks(spans):
    return _and(f"{a}-{b}" for a, b in spans)


def _started(raw):
    """The numbers of the battles a room's file starts, wherever they stand: a scene's step, an enemy's touch, random fights."""
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k in ("battle", "scene") and isinstance(v, int):
                yield v
            if k == "scenes" and isinstance(v, list):               # random fights out of four
                yield from (n for n in v if isinstance(n, int))
            yield from _started(v)
    elif isinstance(raw, list):
        for v in raw:
            yield from _started(v)


def _bare_flags(raw):
    """The flags a room's file names by their number alone."""
    if isinstance(raw, dict):
        for k, v in raw.items():
            n = v[0] if k == "set_flag" and isinstance(v, list) and v else v
            if k in ("flag", "requires_flag", "requires_flag_clear", "set_flag") and isinstance(n, int):
                yield n
            else:
                yield from _bare_flags(v)
    elif isinstance(raw, list):
        for v in raw:
            yield from _bare_flags(v)


def _named_above(zone):
    """The flags that the ``journeys.toml`` over the zone names for all of its stories: no zone's block holds them, on purpose."""
    if str(R.KIT) not in sys.path:
        sys.path.insert(0, str(R.KIT))
    from ff9mapkit import journey
    joined = journey.joined_beside(zone.dir)
    return set(joined.flag_names.values()) if joined else set()


def _refused(path):
    """Why the kit cannot load a room's file, in the kit's own words, or nothing."""
    if str(R.KIT) not in sys.path:
        sys.path.insert(0, str(R.KIT))
    from ff9mapkit.build import FieldProject
    try:
        FieldProject.load(path)
    except Exception as e:                                      # noqa: BLE001 -- whatever stops it here stops the build
        return str(e) if isinstance(e, ValueError) else f"{type(e).__name__}: {e}"


def check_files(zone, files):
    """What each room's logic file repeats of the plan. ``zone.py rooms`` writes it once and never again, so a change of the plan does
    not reach it."""
    if zone.planned:                                            # what a room that was taken out, or got another key, leaves behind
        names = {r["name"] for r in zone.rooms.values()} | {b.get("name") for b in zone.battles}
        left = [f for sub in ("plans", "scenes") for f in sorted((zone.dir / "blockout" / sub).glob("*.py")) if f.stem not in zone.rooms]
        left += [d for d in sorted(zone.dir.iterdir()) if d.is_dir() and d.name not in names and (d.name.startswith(f"{zone.prefix}_") or (d / f"{d.name.lower()}.field.toml").is_file())]
        left += [f for sub in ("brief", "rooms") for f in sorted((zone.dir / sub).glob("*.md")) if f.stem not in zone.rooms and not f.stem.isupper()]
        if left:
            yield Finding("warning", "files", f"no room or battle of the plan owns {', '.join(f.relative_to(zone.dir).as_posix() for f in left)}: left from one that is gone?")
    shared = {f.get("index") for f in zone.flags} | _named_above(zone)
    for key, r in zone.rooms.items():
        path = zone.file(key, "toml")
        if not path.is_file():
            continue
        raw = files[key].raw
        if files[key].error:
            yield Finding("error", key, f"{path.name} cannot be read: {files[key].error}")
            continue
        got, odd = _one(raw, "field"), [f"[[{t}]] for [{t}]" for t in ("field", "player") if not isinstance(raw.get(t, {}), dict)]
        odd += [f"[{t}] for [[{t}]]" for t in ("flag", "gateway", "npc", "event", "marker") if isinstance(raw.get(t), dict)]
        why = None if odd else _refused(path)
        if odd:
            yield Finding("error", key, f"{path.name} writes {', '.join(odd)}: the kit cannot use a file like that")
        elif why:
            yield Finding("error", key, f"the kit cannot load {path.name}: {why}")
        for col in ("id", "name", "title"):
            if got.get(col) is not None and got[col] != r[col]:
                yield Finding("warning" if col == "title" else "error", key, f"{path.name} has the {col} {got[col]!r}, and the plan {r[col]!r}")
        win = zone.flag_windows(key)
        own = {b.get("id"): b.get("name") for b in zone.battles}
        for n in sorted({n for n in _started(raw) if n >= 4000 and n not in own}) if zone.planned else ():        # below that they are the game's
            yield Finding("error", key, f"{path.name} starts the battle {n}, and the plan has {', '.join(f'{i} {name}' for i, name in own.items()) or 'none'} ([[battle]])")
        for g in _rows(raw.get("gateway")):
            if isinstance(g.get("name"), str) and g.get("to") is None and g["name"] not in r["exits"]:
                yield Finding("error", key, f"{path.name} has a [[gateway]] {g['name']} that is no door of this room: it shuts and turns nothing, and the build refuses the row")
        said = re.search(r"own flags are (\d+-\d+(?:(?:, | and )\d+-\d+)*)", path.read_text(encoding="utf-8", errors="replace"))
        said = [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", said[1])] if said else []
        if zone.planned and not {*said} <= {*win}:
            of = r.get("state_of")
            copied = of and {*said} <= {*zone.flag_windows(of)}
            yield Finding("warning", key, f"{path.name} says that this room's own flags are {_blocks(said)}, and the plan gives it {_blocks(win) or 'none'}" + (
                f": it is a copy of {of}'s. Change that line. A chest, a find or a scene that both rooms have keeps its flag, or the player has it twice; what is new here takes one of its own"
                if copied else ": change that line, and every flag the room took from the old block"))
        mine = {f.get("index"): f.get("name") for f in _rows(raw.get("flag")) if _whole(f.get("index"))}
        for n, name in [*mine.items(), *((n, None) for n in sorted({*_bare_flags(raw)} - {*mine}))]:
            holds = next((k for k in zone.rooms if isinstance(n, int) and any(a <= n <= b for a, b in zone.flag_windows(k))), key)
            theirs = files[holds].raw if holds != key else {}
            if zone.planned and win and holds == key and n in SAFE_FLAGS and not any(a <= n <= b for a, b in win) and n not in shared:
                yield Finding("error", key, f"{path.name} uses the flag {n}{f' ({name})' if name else ''}, which lies in no room's block and is none of the zone's shared flags "
                                            f"([[flag]]), nor one that a journeys.toml over the zone names; this room's own: {_blocks(win)}")
            known = {(f.get("name"), f.get("index")) for f in _rows(theirs.get("flag"))} if name else {*(f.get("index") for f in _rows(theirs.get("flag"))), *_bare_flags(theirs)}
            if zone.planned and holds != key and ((name, n) if name else n) not in known:
                yield Finding("error", key, f"{path.name} uses the flag {n}{f' ({name})' if name else ''}, which lies in the block of {holds}, and that room does not know it"
                                            + (f" (this room's own: {_blocks(win)})" if win else "") + ". A room put in or taken out moves the block of every later one "
                                            "whose row says no `flags`")


def _once(zone, key):
    """When a room is there, in words."""
    flag = zone.rooms[key].get("from")
    return f"once {flag} is set" if flag else "later on"


def _row(zone, key):
    return f'{{ requires_flag = "{zone.rooms[key].get("from")}", to = {zone.rooms[key]["id"]} }}'


def _elsewhere(others, camps):
    """The ids of the rooms that other zones and campaigns have."""
    return {r["id"] for z in others for r in z.rooms.values()} | {n for _name, _spans, ids in camps for n in ids}


def check_turns(zone, files, walked, others=(), camps=()):
    """Walk the story and look at every door the player can use: is it open too early, does it lead to what its room is by then? The rows that turn a door
    (``later``) stand in its own room's file. ``zone.py rooms`` writes them; in a room that was built before they are written by hand, and to ``lint`` a
    room without them is clean: the door leads to the room as it was for ever, and nobody sees the other."""
    lacking, ahead, elsewhere = {}, {}, _elsewhere(others, camps)
    for key, r in zone.rooms.items():
        doors = files[key]
        for ex, (dst, ent) in r["exits"].items() if doors.there else ():
            g, rows, file = doors.rows.get(ex, {}), doors.later(ex), doors.path.name
            if dst not in zone.rooms:
                continue
            turns = R.turns(zone, dst)
            for row in rows:
                to, n, flag = doors.room(row), row.get("to"), row.get("requires_flag")
                if to is None and _whole(n) and n >= 4000 and n not in elsewhere:
                    yield Finding("error", key, f"the door {ex} turns to {n} by {flag} in {file}, and no room has that id: whoever takes it by then lands in nothing. Take the row out, or "
                                                "give the plan that room")
                elif to is None or zone.base(to) != zone.base(dst):
                    yield Finding("warning", key, f"the door {ex} turns to {n} by {flag} in {file}, and the plan does not know of it. So nobody checks that there is a place to arrive and a "
                                                  "way back")
                elif row.get("entrance", ent) != ent:
                    yield Finding("error", key, f"the door {ex} leads to {to} by entrance {row['entrance']} in {file}, and to {dst} by {ent}: a changed room is entered as the old one was. "
                                                f"Leave `entrance` out of the row. If the party must stand elsewhere there, move arrival {ent} in {to}'s ground plan")
                elif _norm(zone.rooms[to].get("from") or "") not in ("", _norm(doors.flag(flag, to))) and doors.set(flag, ()) is None:
                    yield Finding("warning", key, f"the door {ex} turns to {to} by {flag} in {file}, and in the plan that room is there by {zone.rooms[to]['from']}. The story does not tell of "
                                                  f"{flag}, so nobody knows which comes first")
                elif to in turns and not zone.file(to, "toml").is_file():
                    ahead.setdefault(to, []).append(f"{key}.{ex}")
            wrong = {}
            for flags, here in walked:
                gate = doors.gate(ex, flags) if key in here else True
                if gate:
                    continue
                plan, built = R.leads(zone, dst, flags), doors.leads(ex, dst, flags)
                then = R.leads(zone, dst, (flags | {doors.flag(f) for f in _named(g.get("set_flags"))}) - {doors.flag(f) for f in _named(g.get("set_flags"), on=False)})
                if plan == built and then not in (built, None):
                    wrong.setdefault("itself", (then, built))
                if plan is None:
                    if gate is False:                               # one that waits for a lever or a chest may wait long enough
                        wrong.setdefault("early", (dst, built, flags))
                elif built != plan and plan != dst and plan not in [doors.room(row) for row in rows]:
                    lacking.setdefault(plan, {})[f"{key}.{ex}"] = None
                elif built != plan:
                    wrong.setdefault("wrong", (plan, built, flags))
            if "early" in wrong:
                yield Finding("error", key, f"the door {ex} is open while {zone.rooms[dst].get('from')} is not set, and leads to {dst}, which is not there then. Put requires_flag = "
                                            f"\"{zone.rooms[dst].get('from')}\" under its name in {file}")
            if "itself" in wrong:
                yield Finding("error", key, f"the door {ex} changes the story's flags in {file} (set_flags), and a door does that after it has chosen its way: whoever takes it comes into "
                                            f"{wrong['itself'][1]}, which is {wrong['itself'][0]} by then. Set the flag before that, in a scene or an [[on_entry]] row")
            if "wrong" in wrong:
                plan, built, flags = wrong["wrong"]
                yield Finding("error", key, f"the door {ex} leads to {built} in {file} when the plan has it lead to {plan} ({', '.join(sorted(flags & _turning(zone))) or 'no flag'} set). "
                              + (f"It takes later = [{', '.join(_row(zone, k) for k in turns)}]" + (", in this order: of the rows whose flag is set the last wins" if len(turns) > 1 else "") if turns else
                                 "Take its `later` rows out: in the plan it leads there for good"))
    for k, doors in lacking.items():
        turns, built = zone.later.get(zone.base(k), []), zone.file(k, "toml").is_file()
        yield Finding("error" if built else "note", k, (f"these doors do not lead here yet {_once(zone, k)}" if built else "when it is built, these doors must turn to it")
                      + f": {', '.join(doors)}. Each takes, in the field.toml of the room it stands in, " + (f"a [[gateway]] row with its name and later = [{_row(zone, k)}]" if len(turns) == 1 else
                      f"{_row(zone, k)} in the `later` list of the [[gateway]] row with its name") + f", and a [[flag]] row for {zone.rooms[k].get('from')}"
                      + ("" if len(turns) == 1 else f". One list a door, in the order {', '.join(turns)}: of the rows whose flag is set the last wins"))
    for k, doors in ahead.items():
        yield Finding("note", k, f"these doors turn to it {_once(zone, k)}, and it has no files yet: {', '.join(doors)}. Make it before anybody can set that flag in the game: with the flag set "
                                 "and no room there, they lead to nothing")


def _turning(zone):
    return {zone.rooms[k].get("from") for k in zone.states}


def _entrances(zone, key):
    """The entrances somebody may arrive by in the room: New Game's, its doors', and those that only a scene or a menu uses."""
    return {0, *(zone.rooms[key].get("scene_entrances") or ()), *(ent for _src, _ex, ent in R.ways_in(zone, key))}


ONE_FLAG = "A row takes one flag: the time between two changes needs one of its own, which the beats set with the first and clear with the next"


def _meets(zone, what, to, wrong, always, off):
    """What somebody finds at the end of a way to ``to`` when that is another room by then, or none (``wrong``: the rooms, with the flags that are set), and
    what to do about it. ``off``: the flags that the way itself clears."""
    flag, there = zone.rooms[to].get("from"), [k for k in dict.fromkeys(k for k, _flags in wrong) if k]
    early, instead = bool(flag) and flag not in off and all(flag not in flags for _k, flags in wrong), " or ".join(str(zone.rooms[k]["id"]) for k in there)
    if what in ("ladder", "lift"):
        return (f"not there before {flag} is set" if early else f"{' or '.join(there)} later on") + f". A {what} has no story flag: let it end on a floor of this room, and put a door there"
    if early:
        return f"not there before {flag} is set. " + (f'Show the row from then on (requires_flag = "{flag}")' if what != "scene" else "Let the scene set it (set_flags)" + (
            f", or write {instead}" if there else ""))
    if not there:
        return f"shut by then: this {what} itself clears {flag}, and without that flag nobody comes in"
    if always:
        return f"{' or '.join(there)} by then: write {instead}. A {what} does not turn as a door does"
    return f"{' or '.join(there)} for part of the time. Give the menu a row for each, and let the story's flags show the right one (requires_flag, requires_flag_clear)" + (
        f". {ONE_FLAG}" if len(zone.later.get(zone.base(to), [])) > 1 else "")


def check_warps(zone, files, walked, others=(), camps=()):
    """A scene that ends in another room (``then_warp``), a menu row, a ladder or a lift that leads there. None of these is a door: they do not turn when the
    room does. A scene plays once, and nobody knows when, so it is named when it is wrong at every moment it could play; the others can be used the
    whole time, so one wrong moment is enough. And unless an entrance names the arrival, the number that the last door wrote still stands."""
    elsewhere = _elsewhere(others, camps)
    for key, doors in files.items():
        for g in _rows(doors.raw.get("gateway")):               # a whole door written into the logic file: the plan's doors stand in the scene.toml
            n, name = g.get("to"), g.get("name")
            if g.get("ate") and n in doors.by_id:               # a scene that is watched in another room, and comes back by itself
                continue
            if _whole(n) and n >= 4000 and n not in elsewhere and not (isinstance(name, str) and name in zone.rooms[key]["exits"]):
                yield Finding("warning" if n in doors.by_id else "error", key, f"{doors.path.name} has a door of its own{f' ({name})' if name else ''} to {n}, " + (
                    f"which is {doors.by_id[n]}: the plan does not have it, so nobody checks when it leads there and whether there is a way back. Write it into exits" if n in doors.by_id else
                    "and no room has that id: whoever takes it lands in nothing"))
        for way in doors.ways:
            to = doors.by_id.get(way.to) if _whole(way.to) else None
            said = f"the {way.what} {way.name!r} of {doors.path.name} leads to" if way.name else f"a {way.what} of {doors.path.name} leads to"
            if to is None:
                if _whole(way.to) and way.to >= 4000 and way.to not in elsewhere:               # below that they are the game's own
                    yield Finding("error", key, f"{said} {way.to}, and no room has that id: whoever takes it lands in nothing")
                continue
            sets, off = {doors.flag(f) for f in way.sets} & zone.when.keys(), {doors.flag(f) for f in way.off}
            off |= {f for step in zone.told if key in step.rooms and sets & {*step.sets} for f in step.clears}          # its beat ends those: ``check_setters`` asks whether a file does
            moments = [(flags | sets) - off for flags, here in walked if key in here and doors.usable(way, flags) and not (sets and sets <= flags)]      # what sets a flag comes before that is set
            wrong = [(k, flags) for flags in moments for k in [R.now(zone, zone.base(to), flags)]
                     if k != to and (not zone.rooms[to].get("by_scene") or zone.rooms[to].get("from") not in flags) and not (way.what == "[ate] row" and k is None)]
            if wrong and (len(wrong) == len(moments) or way.what != "scene"):
                yield Finding("warning", key, f"{said} {to}, which is {_meets(zone, way.what, to, wrong, len(wrong) == len(moments), off)}")
            if way.ent is None:
                if zone.base(to) != zone.base(key) or not _entrances(zone, key) <= _entrances(zone, to):              # a reload comes in where the party came in
                    yield Finding("warning", key, f"{said} {to} and does not say where: the party comes in by the entrance number that the last door wrote, which is another door's spot "
                                                  f"there, or the default one. Name an arrival of that room ({way.col} = ...)")
            elif not _whole(way.ent) or way.ent not in _entrances(zone, to):
                yield Finding("warning", key, f"{said} {to} by entrance {way.ent}, which no door uses and the plan does not know: put scene_entrances = [{way.ent}] into {to}'s row, and an "
                                              f"arrival {way.ent} into its ground plan")


def _finished(zone, files):
    """Whether every room has its file. Before that, what is missing in one may be meant for another that is to come."""
    return zone.planned and all(doors.there for doors in files.values())


def check_setters(zone, files):
    """Who sets the flags, and who clears them. The walk takes the story's word for it (``Zone.told``); the script's scenes and the rooms' files say it again,
    and a change may have reached only one of them."""
    sets = {k: {doors.flag(f) for f in _writes(doors.raw)} for k, doors in files.items()}
    rises, falls = ({doors.number(f) for doors in files.values() for f in _writes(doors.raw, on)} for on in (True, False))
    told = {doors.number(f) for doors in files.values() for f in zone.when}
    for k, doors in files.items() if _finished(zone, files) else ():
        for ex, flag in ((ex, f) for ex, g in doors.rows.items() for f in _named(g.get("requires_flag"))):
            if doors.number(flag) not in rises | told:
                yield Finding("warning", k, f"the door {ex} waits for {flag}, and no beat, no scene and no room's file sets that: it never opens")
    for b in (b for b in zone.beats if b.get("room") in files):
        k, played = b["room"], sets[b["room"]] & {*_list(b.get("sets"))}                          # the file does its part of the beat; or every room has its file, and one sets the flag
        for flag in _list(b.get("clears")):
            numbers = {doors.number(flag) for doors in files.values()}                             # one file may give the name, and another write the bare number
            if not numbers & falls and (played or _finished(zone, files) and numbers & rises):
                yield Finding("warning", f"flag {flag}", f"the beat {b.get('id')} ({k}) clears it, says the plan, and no room's file does: it stays set for good. Clear it where that beat plays "
                                                         f"(set_flags = [{{ flag = \"{flag}\", value = 0 }}])")
    for flag in zone.when:
        rooms = {k for step in zone.told if flag in step.sets for k in step.rooms}
        left = [files[k].path.name for k in files if flag in sets[k] and k not in rooms and zone.base(k) in {zone.base(r) for r in rooms}]
        if left and all(files[k].there and flag not in sets[k] for k in rooms):
            yield Finding("warning", f"flag {flag}", f"is set in {' and '.join(sorted(rooms))}, says the plan, and {' and '.join(left)} {'sets' if len(left) == 1 else 'set'} it instead. A scene does "
                                                     "not move with its beat: put it into the file of the room it plays in")
    for flag in (f for f in zone.when if f in zone.turning):
        beats = {str(b.get("id")): b.get("room") for b in zone.beats if flag in _list(b.get("sets"))}
        places = {zone.base(k) for step in zone.told if flag in step.sets for k in step.rooms}
        others = {zone.scene_of(b.get("id")) for b in zone.beats} - {zone.scene_of(b) for b in beats}
        more = [f"the scene {sid} of story.toml" for sid, _rooms, flags in zone.script if beats and flag in flags and sid in others]
        more += [files[k].path.name for k in files if places and flag in sets[k] and zone.base(k) not in places]
        if more:
            who = " and ".join(f"the beat {b} ({k})" for b, k in beats.items()) or f"a scene in {' and '.join(sorted(places))}"
            yield Finding("warning", f"flag {flag}", f"is set by {who}, says the plan, and {' and '.join(more)} {'sets' if len(more) == 1 else 'set'} it too. The doors are judged by the plan: "
                                                     "make them say the same")


# --------------------------------------------------------------------------- the planning rows of a zone.toml
def _who(name):
    """One name for one person: Garnet and Dagger are the same model."""
    return LEADERS.get(str(name).lower(), str(name).lower())


def _said(v):
    """Whether a column has been filled in ("..." is how the starting plan leaves it)."""
    return bool(v) and str(v).strip(" .") != ""


def fights(row):
    """The kinds of fight a room is planned to have: ``fights = "boss"``, or ``["set", "boss"]``."""
    return {str(v) for v in _list(row.get("fights"))}


def check_columns(zone):
    """A key that nothing reads switches its check off in silence, so say it."""
    for where, key, near in zone.odd:
        yield Finding("warning", where, f"nothing reads {key!r}" + (f": is it {near!r}?" if near else " (a remark of your own can go in note)"))


def check_rooms(zone):
    lit = [k for k in zone.rooms if zone.planned and zone.sun is None and zone.file(k, "scene").is_file()]
    if lit:
        yield Finding("warning", "zone", f"no sun = [east, north, up], and rooms are being built ({', '.join(lit)}): until it has one the light is Highgale's")
    for key, r in zone.rooms.items():
        for kind in sorted(fights(r) - {"set", "boss"}):
            yield Finding("error", key, f'fights = {kind!r} is not "set" or "boss" (random fights are the room file\'s [encounter])')
        if r["camera"] not in zone.cameras:
            yield Finding("error", key, f"no camera is called {r['camera']} (one of {', '.join(zone.cameras)}, or add [camera.{r['camera']}])")
            continue
        if r["kind"] not in R.KINDS:
            yield Finding("error", key, f"kind {r['kind']!r} is not one of {', '.join(R.KINDS)}")
        if not zone.planned:
            continue
        if not _said(r.get("title")) or r["title"] == key:
            yield Finding("warning", key, "no title: what does the game call the place?")
        later = bool(r.get("state_of"))                         # what it must show is what changes; check_states asks for that
        if not later and not _said(r.get("subject")) and not zone.file(key, "brief").is_file():
            yield Finding("warning", key, "no subject: say in one line what this room's picture must show")
        if not _said(r.get("leader")):
            yield Finding("warning", key, "no leader: who does the player walk as here? The model is set per room, and a room that does "
                                          "not set it draws Zidane")
        if zone.wide(key) and not later and not _said(r.get("wide_because")):
            yield Finding("warning", key, "a wide canvas with no wide_because: it is two screenfuls to draw, each with a subject of its own, "
                                          "so say what the second one is for")


def check_beats(zone, story=None):
    """The story's rows against the rooms they play in. Once there is a story.toml, a scene in a room counts as a beat there."""
    by_name, told, set_by_story = {r["name"]: k for k, r in zone.rooms.items()}, set(), (flags_set(story) or set()) - zone.placed         # those have their place in the story
    begins = {step.beat: flags for step, flags in zip(zone.told, zone.begins) if step.beat is not None}
    unsaid = {f for step in zone.told if step.id in zone.unsaid for f in step.sets}                # nobody says whether they come before a beat, so nobody can say that they come too late

    def misplaced(where, room, flags, before):
        """A beat or a scene in a room that is something else by then, or that is not there yet."""
        flag, now = zone.rooms[room].get("from"), R.now(zone, zone.base(room), flags)              # what the doors lead to by then
        if _said(flag) and flag not in flags:
            if flag not in before:
                yield Finding("warning", where, f"plays in {room}, which is there only after {flag}, and nothing before it sets that")
        elif now not in (room, None) and not R.there(zone, room, flags):
            yield Finding("warning", where, f"plays in {room}, which has been {now} since {zone.rooms[now].get('from')} was set")
    for step, flags in zip(zone.told, zone.begins):
        for room in sorted(step.rooms) if step.beat is None and step.id not in zone.unsaid else ():              # it may play in what it makes of its room itself
            if not R.there(zone, room, (flags | {*step.sets}) - {*step.clears}):
                yield from misplaced(f"scene {step.id}", room, flags, flags | set_by_story | unsaid)
    got = {by_name.get(part.get("room")) for scene in (story or {}).get("scene", []) for part in scene.get("part", [])}
    for i, b in enumerate(zone.beats):
        where, room = f"beat {b.get('id', i + 1)}", b.get("room")
        if b.get("id") in told:
            yield Finding("error", where, "two beats have this id")
        told.add(b.get("id"))
        place = zone.rooms.get(room)
        if place is None:
            yield Finding("error", where, f"no room is called {room!r}")
            continue
        got.add(room)
        for col, why in (("leader", "a room has one leader, whoever walked in"),
                         ("light", "one picture has one hour: change the beat's, or give the room a later state")):
            if b.get(col) and place.get(col) and _who(b[col]) != _who(place[col]):
                yield Finding("error" if col == "leader" else "warning", where, f"has {col} {b[col]}, and {room} is {place[col]}: {why}")
        before = begins[i] | set_by_story | unsaid
        for flag in _list(b.get("needs")):
            if flag not in before:
                yield Finding("error", where, f"needs {flag}, and no beat before it sets that" + (
                    ", for good: one clears it again" if any(flag in _list(x.get("sets")) for x in zone.beats[:i]) else ""))
        yield from misplaced(where, room, begins[i], before if any(x.get("sets") for x in zone.beats) else {place.get("from")})
    if story is None or any(_said(b.get("does")) for b in zone.beats):      # once the scenes are written, only a plan that uses the column is asked
        idle = []
        for b in [*zone.beats, {"does": "the end"}]:
            if not _said(b.get("does")):
                idle.append(str(b.get("id", "?")))
                continue
            if len(idle) >= WATCHED:
                yield Finding("note", f"beats {idle[0]} to {idle[-1]}", "nobody says what the player does in them (does = ...): do they only watch?")
            idle = []
    if zone.beats:
        for key, r in zone.rooms.items():
            if key not in got and not fights(r) and not r.get("save"):
                yield Finding("note", key, "no beat, no fight and no save here: what is the room for?")


def _list(v):
    return [] if v is None else list(v) if isinstance(v, (list, tuple)) else [v]


def check_gaps(zone):
    jumps = [float(g["width"]) for g in zone.gaps if g.get("cross") == "jump" and isinstance(g.get("width"), (int, float))]
    longest = max(jumps, default=0.0)
    for g in zone.gaps:
        where = f"{g.get('room', '?')}, {g.get('what', 'a gap')}"
        if g.get("room") not in zone.rooms:
            yield Finding("error", where, f"no room is called {g.get('room')!r}")
        if g.get("cross") not in ("no", "jump", "bridge"):
            yield Finding("error", where, 'say how it is crossed: cross = "no", "jump" or "bridge"')
        if not isinstance(g.get("width"), (int, float)):
            yield Finding("error", where, "needs a width in world units, measured between the two walkable edges")
            continue
        w = float(g["width"])
        if g.get("cross") in ("no", "bridge"):
            if w / zone.person < GAP_PERSONS:
                yield Finding("warning", where, f"{w:.0f} wide is {w / zone.person:.1f} persons: it reads as a gap somebody could jump. A "
                                                f"drop the story calls uncrossable wants {GAP_PERSONS * zone.person:.0f} and more")
            if w <= longest:
                yield Finding("warning", where, f"{w:.0f} wide, and elsewhere in this zone the party jumps {longest:.0f}")


def check_pairs(zone, walked):
    for s in zone.pairs:
        rooms = s.get("rooms", [])
        where = " / ".join(str(r) for r in rooms) or "pair"
        if len(rooms) != 2 or any(r not in zone.rooms for r in rooms):
            yield Finding("error", where, "rooms = [a, b] must name two of this zone's rooms")
            continue
        if not s.get("what"):
            yield Finding("warning", where, "say what is seen of one from the other: it has to stand in the same place in both pictures")
        if s.get("first") not in rooms:
            yield Finding("warning", where, "first = which of the two is drawn first: the other takes its numbers from it")
        after = {r: {zone.rooms[k].get("from"): k for k in zone.states if zone.rooms[k]["state_of"] == r} for r in rooms}
        for seen, by in (rooms,) if s.get("one_way") else (rooms, rooms[::-1]):
            for flag, later in after[seen].items():
                if flag not in after[by] and flag not in _list(s.get("unseen")) and any(zone.base(k) == by for flags, here in walked if flag in flags for k in here):
                    yield Finding("warning", where, f"{seen} comes back as {later} after {flag}, and {by} shows it and does not change: give {by} a later "
                                                    f"state too, or shut the doors into it from then on (or unseen = [\"{flag}\"] here, if nobody can see the change from there)")


def check_states(zone, walked, story_flags_set=None):
    """The rooms that are another room later on, and those that nobody comes into before a flag is set."""
    numbered, seen = {_norm(f.get("name")) for f in zone.flags}, {k for _flags, here in walked for k in here}
    for flag in filter(_said, zone.turning):
        rooms = [k for k, r in zone.rooms.items() if r.get("from") == flag]
        wait = f"{' and '.join(rooms)} {'waits' if len(rooms) == 1 else 'wait'} for it"
        if flag in zone.unplaced:
            yield Finding("warning", f"flag {flag}", f"nobody says when it is set: no beat does{', and no scene of story.toml' if story_flags_set is not None else ''}, and {wait}. So it is taken to come "
                                                     f"last of all, and the doors of the room where that happens are not looked at. Write a [[beat]] with its room and sets = [\"{flag}\"]")
        elif story_flags_set is not None and flag not in story_flags_set:
            yield Finding("warning", f"flag {flag}", f"nothing in story.toml sets it, and {wait}")
        if _norm(flag) not in numbered and not all(zone.rooms[k].get("by_scene") for k in rooms):
            yield Finding("warning", f"flag {flag}", f"has no number yet ([[flag]]), and {wait}: `zone.py rooms` would write the rows of those doors switched off, so a door goes on leading to the "
                                                     "old room and a doorway to a room that is not there yet stands open. And a door that names the flag by a number alone is not checked")
    for key in (k for k, r in zone.rooms.items() if r.get("state_of") or r.get("from")):
        r, of, flag = zone.rooms[key], zone.base(key), zone.rooms[key].get("from")
        if of != key and not _said(r.get("changes")):
            yield Finding("warning", key, f"say what changes in the picture (changes = ...): those pieces have to come apart in {of}'s scene, and "
                                          "that is decided when it is first built")
        if not _said(flag):
            yield Finding("warning", key, "say which story flag turns the room into this (from = ...)" if of != key else "say which story flag opens the room (from = ...), or leave from out")
            continue
        if key == zone.entry:
            yield Finding("error", key, f"the story begins here, so it cannot wait for the flag {flag}: take from out of its row")
        if key not in seen:
            yield Finding("warning", key, "nobody gets into this room: no door that the player can use leads here once it is there. Give a neighbor its door, or say by_scene = true if a scene "
                                          "brings the party")
        early = [(src, ex) for src, room in zone.rooms.items() if not zone.file(src, "toml").is_file() for ex, (dst, ent) in room["exits"].items()
                 if dst == key and of != key and ((of, ent) not in room["exits"].values() or r.get("by_scene")) and any(src in here and flag not in flags for flags, here in walked)]
        for src, ex in early:                                    # in a room that has its file, ``check_turns`` looks at the door itself
            yield Finding("note", src, f"the door {ex} leads to {key}, which is there only once {flag} is set: `zone.py rooms` writes it shut until then"
                                       + (f". If a door to {of} stands there from the start, name {of}, and it turns to {key} by itself" if R.way_back(zone, src, of) and not r.get("by_scene")
                                          and zone.base(src) != of else ""))
    for of, states in zone.later.items():
        by = {}
        for k in states:
            by.setdefault(zone.rooms[k].get("from"), []).append(k)
        for flag, both in by.items():
            if _said(flag) and len(both) > 1:
                yield Finding("error", of, f"{' and '.join(both)} are both what it is once {flag} is set, and a door can lead to one of them: give the later one a flag of its own")


def check_scene_rooms(zone, files, walked):
    """No door turns to a later state that only a scene enters. If the player can walk out of it, the doors of the other rooms lead back into the room as it was."""
    for key in (k for k in zone.states if zone.rooms[k].get("by_scene") and zone.rooms[k]["exits"]):
        of, old = zone.base(key), {}
        for flags, here in walked:
            for src in [k for k in zone.rooms if k in here and zone.base(k) != of]:
                for ex, (dst, _ent) in zone.rooms[src]["exits"].items():
                    to, door = R.leads(zone, dst, flags) if dst in zone.rooms else None, f"{src}.{ex}"
                    if to == of and R.there(zone, key, flags) and files[src].gate(ex, flags) is not True:
                        old.setdefault(door, "")
                    elif to not in (None, of) and old.get(door) == "":
                        old[door] = f" (until {zone.rooms[to].get('from')} is set)"
        only = [ex for ex, (dst, _ent) in zone.rooms[key]["exits"].items() if dst in zone.rooms and {zone.base(d) for d, _e in zone.rooms[dst]["exits"].values()} == {of}]
        if old:
            yield Finding("note", key, f"the player can walk out of it, and while it is there these doors lead back into {of} as it was: {', '.join(door + until for door, until in old.items())}. "
                                       "Shut them for that time" + (f" (not the only way out of a room, or the party is locked in: shut {key}'s own door into it instead, {', '.join(only)})" if only else "")
                                       + ", or take by_scene out and they turn to it" + (f". {ONE_FLAG}" if any(old.values()) else ""))


def check_hours(zone, files, walked):
    """From a room that has come back in another light, an open door leads into one that still has the light from before."""
    for key in zone.states:
        was, light, old, then = zone.rooms[zone.base(key)].get("light"), zone.rooms[key].get("light"), {}, {}
        if not (_said(was) and _said(light)) or was == light:
            continue
        for flags, here in walked:
            for ex, (dst, _ent) in zone.rooms[key]["exits"].items() if key in here and R.there(zone, key, flags) else ():
                to = R.leads(zone, dst, flags) if dst in zone.rooms and files[key].gate(ex, flags) is not True else None
                if to and zone.rooms[to].get("light") == was:
                    old.setdefault(ex, to)
                elif to and ex in old:
                    then.setdefault(ex, f", until {zone.rooms[to].get('from')} is set")
        if old:
            yield Finding("note", key, f"its light is {light}, and its open doors lead into rooms that still have the {was} from before: "
                                       f"{', '.join(f'{ex} ({to}{then.get(ex, str())})' for ex, to in old.items())}. Shut them for that time, with a line that says why (not the one by which the "
                                       "story goes on), or give those rooms a later state in the new light" + (". Until a flag: name the later room in this room's exits, and the door's row waits for that flag" if then else ""))


def check_way_on(zone, files):
    """Can the party get from where one beat leaves it to the room of the next? The walk through the story puts it there and does not ask. Nobody knows before
    every room has its file: these say which doors are shut, and where the scenes end."""
    here, aside = {zone.entry}, [k for k, r in zone.rooms.items() if r.get("by_scene")]
    for step, flags in zip(zone.told, zone.begins) if _finished(zone, files) else ():
        near = R.reach(zone, here, flags, aside, shut=lambda room, door, flags: files[room].gate(door, flags) is True, rides=lambda room, flags: files[room].rides(flags, scenes=True))
        if not step.rooms & near and any(R.there(zone, k, flags) for k in step.rooms):              # else ``check_beats`` has said so
            yield Finding("warning", f"{'scene' if step.beat is None else 'beat'} {step.id or step.beat}", f"plays in {' and '.join(sorted(step.rooms))}, and nobody can get there from where the story "
                          f"is before it ({', '.join(sorted(near - {*aside}))}): every door on the way is shut by then, or opens only later, and no scene ends there (then_warp)")
        after = (flags | {*step.sets}) - {*step.clears}
        here = {to for k in step.rooms for to in files[k].left(after - flags, flags - after)} | (near if not step.rooms or step.rooms & {*aside} else set())      # a scene brings it back


def check_kept_gates(zone, files, walked):
    """A later state has its base room's doors, but the file that shuts one of them is the base room's own."""
    for key in zone.states:
        mine, base = files[key], files[zone.base(key)]
        for ex, (dst, _ent) in zone.rooms[key]["exits"].items() if mine.there else ():
            g, was, used = mine.rows.get(ex, {}), base.rows.get(ex, {}), [flags for flags, here in walked if key in here]
            waits = [(col, was[col]) for col in ("requires_flag", "requires_flag_clear") if was.get(col) is not None]
            if any(g.get(col) is not None for col in ("requires_flag", "requires_flag_clear", "blocked")) or dst in zone.rooms and any(R.leads(zone, dst, flags) is None for flags in used):
                continue                                        # a gate of its own, or ``check_turns`` asks for one
            if waits and any(base.gate(ex, flags) is not False for flags in used):
                yield Finding("warning", key, f"the door {ex} stands open here, and {base.path.name} shuts it ({', '.join(f'{col} = {v!r}' for col, v in waits)}): a later room has the old "
                                              f"room's doors and not their gates. Put the gate into {mine.path.name} as well"
                                              + "".join(f", with its [[flag]] row ({v} = {base.own[_norm(v)]}, the same number)" for _col, v in waits if isinstance(v, str) and _norm(v) in base.own)
                                              + ", unless it is open here on purpose")


def check_rests(zone, files):
    """A save close to every boss, from the plan's own columns (save, fights) or the rooms' files."""
    every = [k for k, r in zone.rooms.items() if r.get("save") or files[k].raw.get("savepoint")]
    away = {s: R.doors_from(zone, s) for s in every}
    for b in [k for k, r in zone.rooms.items() if "boss" in fights(r)]:
        moments = zone.plays.get(b) or [None]                   # when the party is in his room; the plan does not say which of these is the fight
        there = [[s for s in every if flags is None or R.there(zone, s, flags)] for flags in moments]
        near = [min(((away[s][b], s) for s in saves if b in away[s]), default=None) for saves in there]       # from the save to the boss: a door may lead one way
        saves = list(dict.fromkeys(s for some in there for s in some))
        ways = sorted((away[s][b], s) for s in saves if b in away[s])
        before = R.doors_from(zone, zone.entry, without=b)
        if every and not saves:
            yield Finding("warning", b, f"a boss, and no save is there by then: {', '.join(every)} {'comes' if len(every) == 1 else 'come'} later or {'has' if len(every) == 1 else 'have'} "
                                        "changed before (a later state has a `save` of its own)")
        elif not saves:
            yield Finding("warning", b, "a boss, and no save anywhere in the zone")
        elif not ways:
            yield Finding("warning", b, f"a boss, and no save leads to it ({', '.join(saves)})")
        elif ways[0][0] > 1:
            yield Finding("warning", b, f"a boss, and the nearest save is {ways[0][0]} doors away ({ways[0][1]}): a lost fight costs the walk back. "
                                        "Put one next door while the pictures can still make room for it")
        else:
            far = [(n, flags) for n, flags in zip(near, moments) if not n or n[0] > 1]
            if far:
                n, flags = far[-1]
                yield Finding("note", b, f"a boss, and at one of the beats here ({' and '.join(f for f in zone.when if f in flags and f in zone.turning) or 'no flag'} set) "
                                         + (f"the nearest save is {n[0]} doors away ({n[1]})" if n else "no save is there") + ": right only if the fight is another beat")
            if b in R.doors_from(zone, zone.entry) and not any(s == b or s in before for d, s in ways if d <= 1):
                yield Finding("note", b, f"a boss, and the nearest save ({ways[0][1]}) lies behind it for whoever comes from {zone.entry}: right only if the party "
                                         "comes to this fight from the other side")
    for k in every:
        if zone.rooms[k].get("save") and files[k].path.is_file() and not files[k].raw.get("savepoint"):
            yield Finding("note", k, "the plan has a save here, and the room's file has none yet")


# --------------------------------------------------------------------------- what the pictures must show
def _spot(plan, room, spot):
    """The (east, north, up) of a place to stand: written as numbers, or named after a row of the room's plan."""
    if isinstance(spot, (list, tuple)):
        x, n = float(spot[0]), float(spot[1])
        up = float(spot[2]) if len(spot) > 2 else (float(plan.floor_height(x, n)[0]) if plan is not None else 0.0)
        return x, n, up
    if plan is None:
        raise ValueError(f"{spot!r} has no place until {room} has a plan: write [east, north]")
    kind, _, name = str(spot).partition(" ")
    rows = {"arrival": {str(k): v[0] for k, v in plan.arrivals.items()}, "person": {k: v[0] for k, v in plan.npcs.items()},
            "event": {k: _mid(q) for k, q in plan.events.items()}, "door": {k: _mid(q) for k, q in plan.exits.items()},
            "marker": dict(plan.markers)}
    if name not in rows.get(kind, {}):
        raise ValueError(f"the plan of {room} has no {spot!r} (say arrival 1, person Name, event name, door name, marker name, or [east, north])")
    return _spot(plan, room, rows[kind][name][:2])


def _on_floor(plan, x, n):
    import numpy as np
    return bool(plan._walkable(np.array([x]), np.array([n]))[0])


def _places(spots):
    """The ``from`` of a [[show]] row as a list: one place or several, each a name or a list of numbers."""
    if not spots:
        return ["arrival 0"]
    return [spots] if isinstance(spots, str) or not isinstance(spots[0], (str, list)) else list(spots)


def _unseen(eye, foot, top, feet):
    """Why the game does not show the span from ``foot`` to ``top`` whole while the walker stands at ``feet``, or None."""
    from . import views as V
    if eye.at(feet) is not None and eye.shows(foot, feet) and eye.shows(top, feet):
        return None
    a, b = eye.at(top), eye.at(foot)
    if a is None or b is None:
        return "it is behind the camera"
    if eye.at(feet) is None:
        return "whoever stands there is behind the camera"
    left, row = eye.window(feet)
    right = left + min(V.WINDOW[0], eye.range[0]) - 1
    said = []
    if min(a[1], b[1]) < row + V.MARGIN or max(a[1], b[1]) > row + V.WINDOW[1] - 1 - V.MARGIN:
        said.append(f"it stands at rows {min(a[1], b[1]):.0f} to {max(a[1], b[1]):.0f} of the canvas, and the game shows rows {row:.0f} to "
                    f"{row + V.WINDOW[1] - 1:.0f} from there")
    if min(a[0], b[0]) < left + V.MARGIN or max(a[0], b[0]) > right - V.MARGIN:
        said.append(f"it stands at column {(a[0] + b[0]) / 2:.0f}, and the game shows columns {left:.0f} to {right:.0f} from there")
    return "; ".join(said) + f" ({V.MARGIN:.0f} to spare at each edge are wanted)"


def check_shows(zone, plan_of=lambda key: None, floors=True):
    """Each [[show]] row through its room's camera: is the thing in the game's window from there, big enough to read, on a face
    this camera sees, in light the sun gives. ``floors=False``: the plans were not read, so named spots have no place."""
    from . import views as V
    eyes, passed, hung = {}, 0, {}
    for s in zone.shows:
        room, where, face = s.get("room"), f"{s.get('room', '?')}, {s.get('what', 'a thing')}", s.get("faces")
        if room not in zone.rooms:
            yield Finding("error", where, f"no room is called {room!r}")
            continue
        name = zone.rooms[room]["camera"]
        if name not in zone.cameras:
            continue                                            # check_rooms has said so
        if name not in eyes:
            eyes[name] = V.Eye(zone.cameras[name])
        eye, high = eyes[name], float(s.get("high", 0))
        if s.get("at") is None:
            yield Finding("note", where, "no at = [east, north, up], so nobody has looked whether the game shows it")
        else:
            foot = tuple(float(v) for v in (*s["at"], 0.0)[:3])
            top, drawn = (foot[0], foot[1], foot[2] + high), plan_of(room)
            if drawn is not None and _on_floor(drawn, *foot[:2]) and foot[2] < (ground := float(drawn.floor_height(*foot[:2])[0])) - 25.0:
                yield Finding("warning", where, f"its foot stands at {foot[2]:.0f}, and the floor of {room} lies at {ground:.0f} there: it is sunk in the floor")
            for spot in _places(s.get("from")):
                plan = plan_of(room)
                if isinstance(spot, str) and plan is None and not floors:
                    passed += 1
                    continue
                try:
                    feet = _spot(plan, room, spot)
                except ValueError as e:
                    yield Finding("note", where, str(e))
                    continue
                if plan is not None and not isinstance(spot, str) and not _on_floor(plan, *feet[:2]):
                    yield Finding("warning", where, f"is looked at from {tuple(spot)}, which is off the floor of {room}: nobody stands there")
                elif plan is not None and not isinstance(spot, str) and len(spot) > 2:
                    floor = float(plan.floor_height(*feet[:2])[0])
                    if abs(floor - feet[2]) > 25.0:
                        hung.setdefault(room, []).append((tuple(spot), floor))
                why = _unseen(eye, foot, top, feet)
                if why:
                    yield Finding("warning", where, f"not shown whole from {spot if isinstance(spot, str) else tuple(spot)}: {why}")
            if high and eye.rows(foot, high) < V.READS:
                yield Finding("warning", where, f"about {eye.rows(foot, high):.1f} game pixels high: under about {V.READS:.0f} it will not read as "
                                                "itself. Enlarge it, or let the text say it")
        if face is None:
            continue
        if face not in V.FACES:
            yield Finding("error", where, f"faces = {face!r} is not one of {', '.join(V.FACES)}")
            continue
        square = eye.turned(face, None if s.get("at") is None else foot)
        if square < V.EDGE_ON:
            yield Finding("warning", where, f"faces {face}: this camera sees that side "
                                            f"{'edge-on, as a line' if square > -V.EDGE_ON else 'from behind'}. Turn it, or put it on a "
                                            "face that looks south")
        if s.get("sunlit") and zone.sun is None:
            yield Finding("note", where, "is promised sun, and the zone has no sun = [east, north, up] yet: nobody has looked whether it falls there")
        elif s.get("sunlit") and V.sun_on(zone.sun, face) < V.LIT:
            yield Finding("warning", where, f"is promised sun and faces {face}: the zone's sun gives that side {V.sun_on(zone.sun, face):.0%} of its "
                                            "light (Highgale's south walls had 30% and needed an extra light)")
    for room, spots in hung.items():
        yield Finding("warning", room, f"{len(spots)} places its [[show]] rows are looked at from do not lie on its floor: {spots[0][0]}, and the floor stands at {spots[0][1]:.0f} "
                                       "there. So those rows are not proved: draw the floor at that height, or write [east, north] and the plan's own is taken")
    if passed:
        yield Finding("note", "show", f"{passed} {'place that is' if passed == 1 else 'places that are'} named after a spot of a plan (\"arrival 1\") were not "
                                      "looked up: that needs a run without --no-floors")


# --------------------------------------------------------------------------- the rooms' own files
def check_leaders(zone, files):
    """Every room that has a logic file says who the player is. One that did and thirteen that did not is how Highgale walked
    its first days as Zidane."""
    made = {k: f.raw for k, f in files.items() if f.there}
    drawn = {k: _one(raw, "player").get("model") for k, raw in made.items()}
    if any(isinstance(m, int) for m in drawn.values()):         # the kit takes a model's number as well as its name
        if str(R.KIT) not in sys.path:
            sys.path.insert(0, str(R.KIT))
        from ff9mapkit import catalog
        drawn = {k: getattr(catalog.model(m), "name", m) if isinstance(m, int) else m for k, m in drawn.items()}
    unset = [k for k, model in drawn.items() if model is None]
    for k, model in drawn.items():
        who, model = str(zone.rooms[k].get("leader") or "").lower(), str(model or "").upper()
        if who in LEADERS and model.startswith("GEO_MAIN_") and model.rsplit("_", 1)[-1] != LEADERS[who]:
            yield Finding("error", k, f"the plan has {who} lead here, and {zone.file(k, 'toml').name} makes the player {model}")
    if zone.planned:
        for k in unset:
            who = str(zone.rooms[k].get("leader") or "").lower()
            if who and who != "zidane":
                yield Finding("error", k, f"the plan has {who} lead here, and {zone.file(k, 'toml').name} has no [player] model: the game "
                                          "draws Zidane")
    elif unset and len(unset) < len(made):
        yield Finding("error", ", ".join(unset), "no [player] model, while other rooms of the zone set one: the game draws Zidane here")


def planlib():
    """The shared plan library (numpy and scipy)."""
    p = str(R.REPO / "studies" / "village-cave-campaign" / "blockout")
    if p not in sys.path:
        sys.path.append(p)
    import planlib as L
    return L


def load_plan(zone, key):
    """The room's ``Plan``, or None when it has not been drawn. A plan imports ``hm``, which each zone has its own of, so the
    module of the zone before is dropped first."""
    path = zone.file(key, "plan")
    if not path.is_file():
        return None
    planlib()
    here = str(zone.dir / "blockout")
    for name in ("hm", "rooms"):
        if name in sys.modules and not str(getattr(sys.modules[name], "__file__", "")).startswith(here):
            del sys.modules[name]
    if here in sys.path:
        sys.path.remove(here)
    sys.path.insert(0, here)
    spec = importlib.util.spec_from_file_location(f"zone_plan_{zone.slug.replace('-', '_')}_{key}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return _asked_once(mod.P)


def _asked_once(plan):
    """The plan with its raster and its mesh kept after the first time: a dozen questions need them, and each takes most of a second."""
    kept = {}

    def once(fn):
        def ask(*a, **kw):
            key = (fn.__name__, a, tuple(sorted(kw.items())))
            if key not in kept:
                kept[key] = fn(*a, **kw)
            return copy.deepcopy(kept[key])                     # whoever asks may write into what they get
        return ask
    plan.rasterize, plan.walkmesh = once(plan.rasterize), once(plan.walkmesh)
    return plan


def _raster(plan):
    """The floor as a grid of cells, (mask[north, east], x0, z0), with 200 of nothing round it. It is cut from the grid the mesh is made on, so that a
    floor is laid out once for all the questions about it."""
    cell = planlib().CELL
    mask, x0, z0 = plan.rasterize()
    if not mask.any():
        return mask, x0, z0
    (kz, kx), rim = mask.nonzero(), int(200 / cell)
    a, b = max(int(kz.min()) - rim, 0), max(int(kx.min()) - rim, 0)
    return mask[a:kz.max() + rim + 1, b:kx.max() + rim + 1].copy(), x0 + b * cell, z0 + a * cell


def narrow_ways(plan, turn=TURN, squeeze=SQUEEZE, pocket=POCKET):
    """Places a walker can push into and cannot turn round in: floor at least ``squeeze`` wide that reaches more than
    ``pocket`` past the last spot with room for a disc ``turn`` across.

    Highgale's Offering Shrine had two after its scale pass, about 125 and 160 wide; the test walk went in and never came
    out (commit 9d99a3915). The controller's radius (80) does not keep a walker out of them, so width alone is no guard."""
    import numpy as np
    from scipy import ndimage
    L = planlib()
    mask, x0, z0 = _raster(plan)
    d = ndimage.distance_transform_edt(mask) * L.CELL
    into, room = d >= squeeze / 2, d > turn / 2 - L.CELL        # a raster cell of slack: a way of 200 is wide enough
    if not room.any():
        kz, kx = np.unravel_index(int(np.argmax(d)), d.shape)
        return [dict(x=float(x0 + (kx + 0.5) * L.CELL), z=float(z0 + (kz + 0.5) * L.CELL), width=float(2 * d.max()), past=math.inf)]
    lab, _n = ndimage.label(mask, np.ones((3, 3)))
    main = lab == np.argmax(np.bincount(lab[room]))             # a shopkeeper's island is meant to be cut off
    far = ndimage.distance_transform_edt(~(room & main)) * L.CELL
    lab, n = ndimage.label(into & main & (far > turn / 2), np.ones((3, 3)))
    out = []
    for i in range(1, n + 1):
        m = lab == i
        past = float(far[m].max())
        if past < pocket:
            continue
        kz, kx = np.unravel_index(int(np.argmax(np.where(m, far, -1.0))), m.shape)
        out.append(dict(x=float(x0 + (kx + 0.5) * L.CELL), z=float(z0 + (kz + 0.5) * L.CELL), width=float(2 * np.quantile(d[m], 0.9)), past=past))
    one = []                                                    # two ends of one place are one finding
    for g in sorted(out, key=lambda g: -g["past"]):
        if all(math.dist((g["x"], g["z"]), (o["x"], o["z"])) > 2 * TURN for o in one):
            one.append(g)
    return one


def wide_parts(plan, turn=TURN):
    """The middles of the parts a floor falls into when only the places with room for a disc ``turn`` across count: more than one, and somewhere
    the only way between two of them is narrower than that."""
    import numpy as np
    from scipy import ndimage
    L = planlib()
    mask, x0, z0 = _raster(plan)
    room = ndimage.distance_transform_edt(mask) * L.CELL > turn / 2 - L.CELL
    if not room.any():
        return []
    lab, _n = ndimage.label(mask, np.ones((3, 3)))
    parts, k = ndimage.label(room & (lab == np.argmax(np.bincount(lab[room]))), np.ones((3, 3)))
    out = []
    for i in range(1, k + 1):
        kz, kx = np.nonzero(parts == i)
        if len(kz) * L.CELL ** 2 > turn * turn / 4:
            out.append((float(x0 + (kx.mean() + 0.5) * L.CELL), float(z0 + (kz.mean() + 0.5) * L.CELL)))
    return out


def talk_share(plan, quad, at, reach=TALK):
    """The share of a look-at's floor that lies within a person's reach: pressed there, the button may go to the person instead."""
    import numpy as np
    L = planlib()
    mask, x0, z0 = _raster(plan)
    kz, kx = np.nonzero(mask)
    x, z = x0 + (kx + 0.5) * L.CELL, z0 + (kz + 0.5) * L.CELL
    inside = L._inside_poly(x, z, quad)
    return float((np.hypot(x[inside] - at[0], z[inside] - at[1]) < reach).mean()) if inside.any() else 0.0


def _mid(quad):
    return sum(p[0] for p in quad) / len(quad), sum(p[1] for p in quad) / len(quad)


def _meet(a, b, slack=1.0):
    """Whether two convex zones share ground (an edge in common is no share): no side of either keeps them apart."""
    for quad in (a, b):
        for (x0, z0), (x1, z1) in zip(quad, [*quad[1:], quad[0]]):
            nx, nz = z1 - z0, x0 - x1
            size = math.hypot(nx, nz)
            if size < 1e-6:
                continue
            pa, pb = ([(p[0] * nx + p[1] * nz) / size for p in q] for q in (a, b))
            if max(pa) - min(pb) <= slack or max(pb) - min(pa) <= slack:
                return False
    return True


def _has_floor(P):
    return bool(P.walk.ops) and bool(P.rasterize()[0].any())


def check_plan(zone, key, P):
    """One room's ground plan against the zone, and its floor against a walker."""
    if not _has_floor(P):
        yield Finding("error", key, "the plan has no floor yet")
        return
    want = set(zone.rooms[key]["exits"])
    for ex in sorted(want - set(P.exits)):
        yield Finding("error", key, f"the plan draws no door zone for the exit {ex}")
    for ex in sorted(set(P.exits) - want):
        yield Finding("error", key, f"the plan draws a door {ex} that the zone does not have")
    for ent in sorted(_entrances(zone, key) - set(P.arrivals)):
        by = [f"{src}.{ex}" for src, ex, n in R.ways_in(zone, key) if n == ent]
        yield Finding("error", key, f"nobody has a place to arrive by entrance {ent}" + (f", which {' and '.join(by)} {'uses' if len(by) == 1 else 'use'}" if by else ""))
    names = sorted(P.exits)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if _meet(P.exits[a], P.exits[b]):
                yield Finding("error", key, f"the doors {a} and {b} lie on one spot: the engine asks only the first zone the player stands in, open or "
                                            "shut, and the other is dead. Move one. (A door that leads elsewhere later is one door with a `later` row)")
    v, t, loops = P.walkmesh()
    for text in P.check(loops, v, t):                           # what hm.py wire prints: spots off the floor, doors nobody can reach, a floor in pieces
        if not text.startswith("no entrance-0"):
            yield Finding("warning", key, text)
    from . import views as V
    eye, up = V.Eye(zone.cameras[zone.rooms[key]["camera"]]), P.floor_height(v[:, 0], v[:, 1])
    seen = [eye.at((x, n, h)) for (x, n), h in zip(v, up)]
    if any(p is None or not (0 <= p[0] <= eye.range[0] and 0 <= p[1] <= eye.range[1]) for p in seen):
        yield Finding("warning", key, "the floor leaves the painted canvas: the player would walk off the picture")
    L = planlib()
    mask, x0, z0 = _raster(P)
    kz, kx = mask.nonzero()
    fx, fz = x0 + (kx + 0.5) * L.CELL, z0 + (kz + 0.5) * L.CELL
    from scipy import ndimage
    deep = ndimage.distance_transform_edt(mask)[kz, kx] * L.CELL > L.WALK_RADIUS
    for n, quad in P.events.items():
        there = L._inside_poly(fx, fz, quad)
        if not (there & deep).any():
            yield Finding("warning", key, f"the look-at {n} lies " + (f"within {L.WALK_RADIUS:.0f} of the floor's edge, where a walker's middle does not come" if there.any()
                                                                     else "off the floor") + ": nobody can stand in it")
    logic, name = _toml(zone.file(key, "toml")), zone.file(key, "toml").name
    for what, table, col, mine, how in (("person", "npc", "pos", P.npcs, "the game draws a copy of the player there"), ("look-at", "event", "zone", P.events, "the build refuses the room")
                                        ) if logic else ():
        rows = {r.get("name"): r for r in logic.get(table, [])}
        for n in sorted(set(mine) - set(rows)):
            yield Finding("error", key, f"the plan places the {what} {n}, and {name} has no [[{table}]] of that name: {how}")
        for n in sorted(str(n) for n, r in rows.items() if n not in mine and not r.get(col)):
            yield Finding("error", key, f"{name} has a [[{table}]] {n} that the plan does not place: the build refuses the row")
    for g in narrow_ways(P):
        if math.isinf(g["past"]):
            yield Finding("warning", key, f"the floor is nowhere wide enough to turn round in: about {g['width']:.0f} at its widest, near ({g['x']:.0f}, {g['z']:.0f})")
            continue
        yield Finding("warning", key, f"about {g['width']:.0f} wide near ({g['x']:.0f}, {g['z']:.0f}): a walker can push in {g['past']:.0f} past "
                                      f"the last place with room to turn. Widen it to {TURN:.0f} or cut it out of the floor")
    parts = wide_parts(P)
    if len(parts) > 1:
        yield Finding("warning", key, f"between the parts of the floor round {' and '.join(f'({x:.0f}, {z:.0f})' for x, z in parts)} the only way is narrower than {TURN:.0f}")
    for ev, quad in P.events.items():
        for who, (at, _face) in P.npcs.items():
            if any(math.dist(at, c) <= r for c, r, _why in P.islands):
                continue
            share = talk_share(P, quad, at)
            if share >= TALK_SHARE:
                yield Finding("note", key, f"{who} is within reach (about {TALK:.0f}) on {share:.0%} of the floor of the look-at {ev}: there the press can "
                                           "go to the person")


def check_placement(zone, key, P):
    """The room's scene.toml is written from the plan by ``hm.py wire``: does it still say what the plan says, of every arrival, door,
    person, look-at and marker?"""
    path = zone.file(key, "scene_toml")
    if not path.is_file():
        return
    try:
        raw = R.read_toml(path)
    except R.ZoneError as e:
        yield Finding("error", key, f"{path.name} cannot be read: {str(e).removeprefix(f'{path}: ')}")
        return

    def moved(a, b):
        """Two places, or two zones corner by corner."""
        a, b = ([v] if v and not isinstance(v[0], (list, tuple)) else list(v or ()) for v in (a, b))
        return len(a) != len(b) or any(math.dist(p[:2], q[:2]) > 2.0 for p, q in zip(a, b))
    pl, stale, exits = raw.get("player") or {}, [], zone.rooms[key]["exits"]
    at = {0: (pl.get("spawn"), pl.get("face")), **{r.get("entrance"): (r.get("pos"), r.get("face")) for r in pl.get("arrival", [])}}
    for ent in sorted({*at, *P.arrivals}):
        mine, there = P.arrivals.get(ent, (None, None)), at.get(ent, (None, None))
        if moved(mine[0], there[0]) or there[1] not in (None, mine[1]):
            stale.append(f"arrival {ent}")
    doors = {g.get("name"): g for g in _rows(raw.get("gateway"))}
    for ex, (dst, ent) in exits.items():
        g = doors.get(ex)
        if ex in P.exits and (g is None or g.get("entrance") != ent or (dst in zone.rooms and g.get("to") != zone.rooms[dst]["id"]) or moved(g.get("zone"), P.exits[ex])):
            stale.append(f"door {ex}")
    stale += [f"door {ex}" for ex in sorted(set(doors) - set(exits))]                  # one that was taken out still opens in the game
    for what, table, col, mine in (("person", "npc", "pos", P.npcs), ("marker", "marker", "pos", {n: (p, None) for n, p in P.markers.items()}),
                                   ("look-at", "event", "zone", {n: (q, None) for n, q in P.events.items()})):
        there = {row.get("name"): (row.get(col), row.get("face")) for row in raw.get(table, [])}
        for n in sorted({*mine, *there}):
            m, w = mine.get(n, (None, None)), there.get(n, (None, None))
            if moved(m[0], w[0]) or w[1] not in (None, m[1]):
                stale.append(f"{what} {n}")
    want = zone.cameras.get(zone.rooms[key]["camera"])
    if want is not None and want != (raw.get("camera") or {}):
        stale.append("the camera, so run cams as well")
    obj = zone.file(key, "scene_toml").with_name("walkmesh.obj")
    if obj.is_file():
        there = [tuple(float(v) for v in line.split()[1:4]) for line in obj.read_text(encoding="utf-8").splitlines() if line.startswith("v ")]
        v, _t, _loops = P.walkmesh()
        mine = [(x, -h, z) for (x, z), h in zip(v, P.floor_height(v[:, 0], v[:, 1]))]
        if len(there) != len(mine) or any(math.dist(a, b) > 1.0 for a, b in zip(there, mine)):
            stale.append("the floor")
    if stale:
        yield Finding("warning", key, f"{zone.file(key, 'scene_toml').name} is older than the plan ({', '.join(stale)}): run blockout/hm.py wire "
                                      f"--room {key}")


# --------------------------------------------------------------------------- the story
def story_of(zone):
    """The zone's story.toml, normalized by the kit, or None. A ``ZoneError`` says why it cannot be read."""
    path = zone.dir / "story.toml"
    if not path.is_file():
        return None
    if str(R.KIT) not in sys.path:
        sys.path.insert(0, str(R.KIT))
    from ff9mapkit import storyfile
    try:
        return storyfile.load(path)[0]
    except (storyfile.StoryError, OSError) as e:
        raise R.ZoneError(str(e)) from None


def flags_set(story):
    if story is None:
        return None
    from ff9mapkit import storyfile
    return set(storyfile.flags_set(story))


def check_story(zone, story):
    """What the kit's ``story lint`` does not ask: does the scene's player lead the room it plays in, and does a beat's scene
    play where the plan put it."""
    if story is None:
        return
    by_name = {r["name"]: (k, r.get("leader")) for k, r in zone.rooms.items()}
    beats, place = {b.get("id"): b.get("room") for b in zone.beats}, {zone.scene_of(b.get("id")): n for n, b in reversed(list(enumerate(zone.beats)))}
    both = [sid for sid, _rooms, _sets in zone.script if sid in place]
    turning, changing = {*zone.turning}, {zone.base(k) for k, r in zone.rooms.items() if r.get("from")}
    pairs = [(step.id, b.id or f"the one in {' and '.join(sorted(b.rooms))}") for step in zone.told for b in zone.unsaid.get(step.id, ()) if turning & {*b.sets, *b.clears}
             and (turning & {*step.sets} or changing & {zone.base(k) for k in step.rooms})]
    if pairs:
        scenes, them = (list(dict.fromkeys(names)) for names in zip(*pairs))
        yield Finding("warning", "story.toml", f"nothing says whether the scene{'s' * (len(scenes) > 1)} {', '.join(scenes[:4])}{', ...' * (len(scenes) > 4)} {'come' if len(scenes) > 1 else 'comes'} before "
                                               f"or after {', '.join(them[:4])}{', ...' * (len(them) > 4)} of the plan's beats, and rooms change there: the order is a guess, in the doors' rows too. Give "
                                               "a scene and its beat one id, or write a [[beat]] for a scene that has none")
    for one, two in [(one, two) for one, two in zip(both, both[1:]) if place[two] < place[one]][:1]:
        yield Finding("warning", "story.toml", f"has the scene {one} before {two}, and the plan has those beats the other way round. The doors are judged by the plan: make them say the same")
    for scene in story["scene"]:
        rooms = []
        for part in scene.get("part", []):
            who, room = part.get("player"), part.get("room")
            key, lead = by_name.get(room, (None, None))
            rooms.append(key)
            if room and key is None:
                yield Finding("error" if zone.planned else "note", f"scene {scene.get('id', '?')}", f"plays in {room}, which the plan does not have")
            if isinstance(who, str) and lead and _who(who) != _who(lead):
                yield Finding("error", f"scene {scene.get('id', '?')}", f"has {who} as the player in {room}, and the plan has {lead} lead there: a "
                                                                       "room has one leader, whoever walked in")
        if scene.get("starts") in ("press", "talk") and any(b.get("needed") and b.get("id") == scene.get("id") for b in zone.beats):
            yield Finding("warning", f"scene {scene.get('id')}", f"the plot needs it, and it starts only when the player chooses to {scene['starts']}: they can "
                                                                 "walk past it")
        want = beats.get(scene.get("id"))
        if want and rooms and want not in rooms:
            yield Finding("error", f"scene {scene.get('id')}", f"plays in {', '.join(str(k) for k in rooms)}, and the plan's beat is in {want}")
    for table, col, rows in (("line_change", "npc", "npc"), ("examine_change", "event", "event")):
        for t in story.get(table, []):
            key = by_name.get(t.get("room"), (None, None))[0]
            if not key or not zone.file(key, "toml").is_file():
                continue
            have = {r.get("name") for r in _toml(zone.file(key, "toml")).get(rows, [])}
            if not t.get("new") and t.get(col) not in have:
                yield Finding("warning", f"{t['room']}, {t.get(col)}", f"story.toml changes this {col}'s text after {t.get('after')}, and the room has no "
                                                                      f"[[{rows}]] of that name")


# --------------------------------------------------------------------------- all of it
def run(zone, *, live=None, others=None, plans=True, only=None, repo=None, turns=True):
    """Every check, worst first. ``live`` is ``live_ids()`` (None: say that nobody looked), ``others`` the other zones (read from
    the repo when left out), ``plans=False`` leaves the ground plans alone, ``only`` keeps them to some rooms, ``turns=False``
    leaves out what the finished rooms' doors do not know of a new one."""
    out, drawn, story, broken = [], {}, None, {}
    if others is None:
        got, broken = R.zones(repo)
        others = [z for z in got.values() if z.dir != zone.dir]
    for slug, why in broken.items():
        if slug != zone.slug:
            out.append(Finding("warning", "ids", f"the zone {slug} cannot be read, so nobody has compared its ids and flags with these: {why}"))
    try:
        story = story_of(zone)
    except R.ZoneError as e:
        out.append(Finding("error", "story.toml", f"cannot be read: {e}"))
    camps = campaigns(repo, skip=(zone.dir,))
    files = room_files(zone)

    def shut(room, door, flags):
        return files[room].gate(door, flags) is True
    walked = R.stretches(zone, shut=shut, left=lambda room, rose, fell: files[room].left(rose, fell), rides=lambda room, flags: files[room].rides(flags))

    def plan_of(key):
        if key not in drawn:
            drawn[key] = None
            if key in zone.rooms and plans and zone.rooms[key]["camera"] in zone.cameras:       # else check_rooms has said so
                try:
                    drawn[key] = load_plan(zone, key)
                except (Exception, SystemExit) as e:            # noqa: BLE001 -- a plan being written may not run yet, and Room() leaves by SystemExit
                    out.append(Finding("error", key, f"its plan does not run: {type(e).__name__}: {e}"))
        return drawn[key]

    def ask(check, *args, where=None):
        """All that one check says. A slip it was not made for stops that check alone, and is said."""
        try:
            for f in check(*args):
                out.append(f)
        except Exception as e:                                  # noqa: BLE001 -- the other findings must not be lost with it
            out.append(Finding("error", where or check.__name__.removeprefix("check_"), f"this check stopped ({type(e).__name__}: {e}): is a row written as "
                                                                                        "tools/zonekit/templates/zone.toml has it?"))
    for check, *args in ((check_columns, zone), (check_ids, zone, live, others, camps), (check_doors, zone, walked, shut), (check_flags, zone, camps, others),
                         (check_shared_flags, zone, files), (check_spellings, zone), (check_campaign, zone), (check_files, zone, files),
                         *(((check_turns, zone, files, walked, others, camps), (check_kept_gates, zone, files, walked)) if turns else ()),
                         (check_warps, zone, files, walked, others, camps), (check_setters, zone, files), (check_rooms, zone), (check_beats, zone, story),
                         (check_gaps, zone), (check_pairs, zone, walked), (check_states, zone, walked, flags_set(story)), (check_scene_rooms, zone, files, walked),
                         (check_hours, zone, files, walked), (check_way_on, zone, files), (check_rests, zone, files), (check_leaders, zone, files), (check_story, zone, story),
                         (check_shows, zone, plan_of, plans)):
        ask(check, *args)
    for key in (only or zone.order) if plans else ():
        P = plan_of(key)
        if P is not None:
            ask(check_plan, zone, key, P, where=key)
            if _has_floor(P):
                ask(check_placement, zone, key, P, where=key)
    rank = {"error": 0, "warning": 1, "note": 2}
    return sorted(out, key=lambda f: rank[f.level])
