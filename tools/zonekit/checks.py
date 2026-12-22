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

from . import registry as R
from .registry import _whole
from .sizes import LEADERS

SCRATCH = range(30000, 32768)               # dev-scratch ids; the engine's field number stops at 32767
CONTENT = range(4000, 9900)                 # shipped custom ids, but for the hole below
RESERVED = range(9000, 9013)                # the engine's own world-map locations
SAFE_FLAGS = range(8712, 14664)             # the story flags a campaign may use (FIRST_SAFE_FLAG, KIT_STANDING_FLOOR in the kit's flags.py)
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
    """The rows of a table that somebody may have half written; one table alone is one row, as the kit reads it."""
    return [v] if isinstance(v, dict) else [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def _norm(name):
    """A flag's name as the kit compares it (``flags._norm``)."""
    return "".join(c for c in str(name).lower() if c.isalnum() or c == "_")


class Doors:
    """What a room's file makes of its doors: which are shut, and where the others lead, while some of the story's flags are set."""

    def __init__(self, zone, key):
        self.zone, self.key, self.path = zone, key, zone.file(key, "toml")
        raw = self.raw = _toml(self.path)
        self.there = bool(raw)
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

    def set(self, v, flags):
        """Whether the flag is set; None for one that the story does not tell of (a lever's, a chest's)."""
        name = self.flag(v)
        return True if name in flags else False if name in self.zone.when else None

    def gate(self, ex, flags):
        """True when the door is shut, False when it is open, None when nobody can tell from the story."""
        g = self.rows.get(ex, {})
        said = [(self.set(g[col], flags), want) for col, want in (("requires_flag", True), ("requires_flag_clear", False)) if g.get(col) is not None]
        if not said:
            return bool(g.get("blocked")) and g.get("blocked_scenario_min") is None and g.get("blocked_scenario_max") is None
        return True if any(is_ is not None and is_ != want for is_, want in said) else None if any(is_ is None for is_, _want in said) else False

    def leads(self, ex, dst, flags):
        """The room the open door leads to: the last row whose flag is set, else the one it names. Rows to other places are ``check_turns``'s to report."""
        to = dst
        for row in self.later(ex):
            k = self.room(row)
            if k and self.zone.base(k) == self.zone.base(dst) and self.flag(row.get("requires_flag"), k) in flags:
                to = k
        return to

    def left(self, new):
        """The rooms in which the party may be once these flags are set here: where the scene or the menu row that sets one of them ends, or this one."""
        return {self.by_id.get(to, self.key) if _whole(to) else self.key for *_who, to, _ent, _waits, _clear, sets in _warps(self.raw) if new & {self.flag(f) for f in sets}} or {self.key}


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
    """(folder name, first flag, last flag of the rooms' blocks, {id: room name}) of every campaign.toml in the repo."""
    repo, out = Path(repo or R.REPO), []
    for f in sorted([*repo.glob("studies/*/campaign.toml"), *repo.glob("studies/*/*/campaign.toml"),
                     *repo.glob("examples/**/campaign.toml")]):
        if f.parent.resolve() in skip or "out" in f.parts:
            continue
        raw = _toml(f)
        c, rows = raw.get("campaign") or {}, raw.get("field") or []
        base, k = c.get("flag_base"), int(c.get("flags_per_field", 64))
        ids = {m["id"]: m.get("name", "?") for m in rows if isinstance(m.get("id"), int)}
        out.append((f.parent.name, base, None if base is None else base + k * max(len(rows), 1) - 1, ids))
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
        for cname, _lo, _hi, ids in camps:
            if fid in ids and not any(z.slug == cname for z in others):
                yield Finding("error", key, f"id {fid} is {ids[fid]} in the campaign {cname}")
    if live is None:
        yield Finding("note", "ids", "no game install to read, so nobody has looked whether these ids are free: check every "
                                     "FF9*/DictionaryPatch.txt before the first deploy")


def check_doors(zone):
    for text in R.door_problems(zone):
        yield Finding("error", "doors", text)
    for src, ex, to, _flags in R.later_dead_ends(zone):
        yield Finding("warning", "doors", f"{src}.{ex}: {to}, where it leads {_once(zone, to)}, has no door back to {src}. (Right if that is meant, or if nobody can be in {src} by "
                                          f"then: one_way = [\"{ex}\"] in its row says so)")


def check_flags(zone, camps=(), others=()):
    for a, b, what in zone.flag_claims():
        if a not in SAFE_FLAGS or b not in SAFE_FLAGS:
            yield Finding("error", "flags", f"{what} ({a}-{b}) leave the flags a campaign may use, {SAFE_FLAGS.start} to {SAFE_FLAGS.stop - 1}: the game keeps "
                                            "its moogles' letters below them and the kit its own above, and a save is damaged")
        for z in others:
            for c, d, theirs in z.flag_claims():
                if a <= d and c <= b:
                    yield Finding("warning", "flags", f"{what} ({a}-{b}) run into {z.slug}'s, {theirs} ({c}-{d}): on one save each zone finds the other's set")
    if zone.flag_base is None:
        yield Finding("warning", "flags", "no flag_base: every room needs its own block of story flags, clear of other campaigns'")
        return
    if zone.flag_span is None:                                  # every room lives on the shared flags
        return
    lo, hi = zone.flag_span
    if zone.story_flags is not None and lo <= zone.story_flags <= hi:
        yield Finding("error", "flags", f"story_flags starts at {zone.story_flags}, inside the rooms' own blocks ({lo}-{hi})")
    for name, a, b, _ids in camps:
        if a is not None and a <= hi and lo <= b and not any(z.slug == name for z in others):
            yield Finding("note", "flags", f"the rooms' blocks {lo}-{hi} run into {name}'s ({a}-{b}): fine while the two never share a "
                                           "save")


def check_shared_flags(zone):
    """The flags the whole zone shares have one number each, here and in every room that names them."""
    number, taken = {}, {}
    lo, hi = zone.flag_span or (None, None)
    for f in zone.flags:
        name, n = f.get("name"), f.get("index")
        if not _said(name) or not isinstance(n, int):
            yield Finding("error", f"flag {name or n or '?'}", "needs a name and an index (a whole number)")
            continue
        if _norm(name) in number:
            yield Finding("error", f"flag {name}", "is written twice")
        if n in taken:
            yield Finding("error", f"flag {name}", f"index {n} is already {taken[n]}'s")
        if lo is not None and lo <= n <= hi:
            yield Finding("error", f"flag {name}", f"index {n} lies in the rooms' own blocks ({lo}-{hi})")
        number[_norm(name)], taken[n] = n, name
    seen, at = {}, {}
    for key in zone.rooms:
        win = zone.flag_window(key)
        for f in _rows(_toml(zone.file(key, "toml")).get("flag")):
            name, n, low = f.get("name"), f.get("index"), _norm(f.get("name"))              # the kit reads Flood and flood as one name
            if name is None or not _whole(n):
                continue
            if low in number and number[low] != n:
                yield Finding("error", key, f"calls {n} the flag {name}, and the plan has {name} at {number[low]}")
            elif n not in taken and n in at and _norm(at[n][0]) != low:
                yield Finding("error", key, f"calls {n} the flag {name}, and {at[n][1]} calls it {at[n][0]}: one number is one flag")
            elif low not in number and not (win and win[0] <= n <= win[1]) and low in seen and seen[low][0] != n:
                yield Finding("error", key, f"calls {n} the flag {name}, and {seen[low][1]} has it at {seen[low][0]}")
            elif n in taken and _norm(taken[n]) != low:
                yield Finding("error", key, f"calls {n} the flag {name}, and the plan has {taken[n]} there")
            at.setdefault(n, (name, key))
            if not (win and win[0] <= n <= win[1]):             # a room's own flag may have the name of another room's
                seen.setdefault(low, (n, key))


def check_campaign(zone):
    """campaign.toml repeats some of the plan, for the kit's own commands: it must say the same."""
    from . import scaffold                                      # it imports this file
    path = zone.dir / "campaign.toml"
    if scaffold.written_here(zone):
        if not any(zone.file(k, "toml").is_file() for k in zone.rooms) or path.read_text(encoding="utf-8") != scaffold.campaign_toml(zone):
            yield Finding("warning", "campaign.toml", f"is older than the plan: py tools/zone.py rooms studies/{zone.slug} writes it again")
        return
    if not path.is_file():
        return
    try:
        raw = R.read_toml(path)
    except R.ZoneError as e:
        yield Finding("error", "campaign.toml", f"cannot be read: {str(e).removeprefix(f'{path}: ')}")
        return
    c, rows = raw.get("campaign") or {}, raw.get("field") or []
    ids, listed = {r["name"]: r["id"] for r in zone.rooms.values()}, {m.get("name") for m in rows}
    for m in rows:
        if m.get("name") not in ids:
            yield Finding("error", "campaign.toml", f"lists {m.get('name')}, which the plan does not have")
        elif m.get("id") is not None and m["id"] != ids[m["name"]]:
            yield Finding("error", "campaign.toml", f"has {m['name']} at id {m['id']}, and the plan at {ids[m['name']]}")
    first = zone.rooms.get(zone.entry, {}).get("name")
    if first in listed and c.get("entry_field") != first:
        yield Finding("error", "campaign.toml", f"entry_field is {c.get('entry_field')}, and the plan starts in {first}")
    for want, got, what in ((zone.flag_base, c.get("flag_base"), "flag_base"),
                            (None if zone.flag_base is None else zone.flags_per_room, c.get("flags_per_field", 64), "flags_per_field")):
        if want is not None and want != got:
            yield Finding("error", "campaign.toml", f"{what} is {got}, and the plan has {want}")
    if c.get("mod_folder") == "FF9CustomMap":
        yield Finding("note", "campaign.toml", 'mod_folder is the shared "FF9CustomMap": deploy-campaign replaces that whole folder, every '
                                               "other session's work with it. Deploy the rooms one at a time (tools/deploy_field.py --id)")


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


def check_files(zone):
    """What each room's logic file repeats of the plan. ``zone.py rooms`` writes it once and never again, so a change of the plan does
    not reach it."""
    if zone.planned:                                            # what a room that was taken out, or got another key, leaves behind
        names = {r["name"] for r in zone.rooms.values()} | {b.get("name") for b in zone.battles}
        left = [f for sub in ("plans", "scenes") for f in sorted((zone.dir / "blockout" / sub).glob("*.py")) if f.stem not in zone.rooms]
        left += [d for d in sorted(zone.dir.iterdir()) if d.is_dir() and d.name not in names and (d.name.startswith(f"{zone.prefix}_") or (d / f"{d.name.lower()}.field.toml").is_file())]
        left += [f for sub in ("brief", "rooms") for f in sorted((zone.dir / sub).glob("*.md")) if f.stem not in zone.rooms and not f.stem.isupper()]
        if left:
            yield Finding("warning", "files", f"no room or battle of the plan owns {', '.join(f.relative_to(zone.dir).as_posix() for f in left)}: left from one that is gone?")
    for key, r in zone.rooms.items():
        path = zone.file(key, "toml")
        if not path.is_file():
            continue
        try:
            got = R.read_toml(path).get("field") or {}
        except R.ZoneError as e:
            yield Finding("error", key, f"{path.name} cannot be read: {str(e).removeprefix(f'{path}: ')}")
            continue
        for col in ("id", "name", "title"):
            if got.get(col) is not None and got[col] != r[col]:
                yield Finding("warning" if col == "title" else "error", key, f"{path.name} has the {col} {got[col]!r}, and the plan {r[col]!r}")
        raw, win = _toml(path), zone.flag_window(key)
        own = {b.get("id"): b.get("name") for b in zone.battles}
        for n in sorted({n for n in _started(raw) if n >= 4000 and n not in own}) if zone.planned else ():        # below that they are the game's
            yield Finding("error", key, f"{path.name} starts the battle {n}, and the plan has {', '.join(f'{i} {name}' for i, name in own.items()) or 'none'} ([[battle]])")
        for f in _rows(raw.get("flag")):
            if not isinstance(f.get("name"), str) or not _whole(f.get("index")):
                yield Finding("error", key, f"{path.name} has a [[flag]] row without a name or a whole number as its index ({f}): the kit cannot load the file")
        for g in _rows(raw.get("gateway")):
            if g.get("name") and g.get("to") is None and g["name"] not in r["exits"]:
                yield Finding("error", key, f"{path.name} has a [[gateway]] {g['name']} that is no door of this room: it shuts and turns nothing, and the build refuses the row")
        said = re.search(r"own flags are (\d+)-(\d+)", path.read_text(encoding="utf-8", errors="replace"))
        if zone.planned and said and (int(said[1]), int(said[2])) != win:
            yield Finding("warning", key, f"{path.name} says that this room's own flags are {said[1]}-{said[2]}, and the plan gives it "
                                          + (f"{win[0]}-{win[1]}" if win else "none") + ": change that line, and every flag the room took from the old block")
        shared = {f.get("index") for f in zone.flags}
        mine = {f.get("index"): f.get("name") for f in _rows(raw.get("flag")) if _whole(f.get("index"))}
        for n, name in [*mine.items(), *((n, None) for n in sorted({*_bare_flags(raw)} - {*mine}))]:
            holds = next((k for k in zone.rooms for w in [zone.flag_window(k)] if w and isinstance(n, int) and w[0] <= n <= w[1]), key)
            theirs = _toml(zone.file(holds, "toml")) if holds != key else {}
            if zone.planned and win and holds == key and n in SAFE_FLAGS and not win[0] <= n <= win[1] and n not in shared:
                yield Finding("error", key, f"{path.name} uses the flag {n}{f' ({name})' if name else ''}, which lies in no room's block and is none of the zone's shared flags "
                                            f"([[flag]]); this room's own: {win[0]}-{win[1]}")
            known = {(f.get("name"), f.get("index")) for f in _rows(theirs.get("flag"))} if name else {*(f.get("index") for f in _rows(theirs.get("flag"))), *_bare_flags(theirs)}
            if zone.planned and holds != key and ((name, n) if name else n) not in known:
                yield Finding("error", key, f"{path.name} uses the flag {n}{f' ({name})' if name else ''}, which lies in the block of {holds}, and that room does not know it"
                                            + (f" (this room's own: {win[0]}-{win[1]})" if win else "") + ". A room put in or taken out moves the block of every later one")


def _once(zone, key):
    """When a room is there, in words."""
    flag = zone.rooms[key].get("from")
    return f"once {flag} is set" if flag else "later on"


def _row(zone, key):
    return f'{{ requires_flag = "{zone.rooms[key].get("from")}", to = {zone.rooms[key]["id"]} }}'


def check_turns(zone, walked):
    """Walk the story and look at every door the player can use: is it open too early, does it lead to what its room is by then? The rows that turn a door
    (``later``) stand in its own room's file. ``zone.py rooms`` writes them; in a room that was built before they are written by hand, and to ``lint`` a
    room without them is clean: the door leads to the room as it was for ever, and nobody sees the other."""
    lacking, ahead = {}, {}
    for key, r in zone.rooms.items():
        doors = Doors(zone, key)
        for ex, (dst, ent) in r["exits"].items() if doors.there else ():
            g, rows, file = doors.rows.get(ex, {}), doors.later(ex), doors.path.name
            if dst not in zone.rooms:
                continue
            for flag in [g.get("requires_flag"), g.get("requires_flag_clear"), *(row.get("requires_flag") for row in rows)]:
                if flag is not None and not _whole(flag) and not (isinstance(flag, str) and (flag.strip().isdigit() or _norm(flag) in doors.own)):
                    yield Finding("error", key, f"the door {ex} waits for {flag!r}, and {file} has no [[flag]] row of that name: the kit cannot load the file")
            turns = R.turns(zone, dst)
            for row in rows:
                to = doors.room(row)
                if to is None or zone.base(to) != zone.base(dst):
                    yield Finding("warning", key, f"the door {ex} turns to {row.get('to')} by {row.get('requires_flag')} in {file}, and the plan does not know of it"
                                                  + (": no room of the plan has that id" if to is None else "") + ". So nobody checks that there is a place to arrive and a way back")
                elif row.get("entrance", ent) != ent:
                    yield Finding("error", key, f"the door {ex} leads to {to} by entrance {row['entrance']} in {file}, and to {dst} by {ent}: a changed room is entered as the old one was. "
                                                "Leave `entrance` out of the row, or move the arrival in the changed room's ground plan")
                elif to in turns and not zone.file(to, "toml").is_file():
                    ahead.setdefault(to, []).append(f"{key}.{ex}")
            wrong = {}
            for flags, here in walked:
                gate = doors.gate(ex, flags) if key in here else True
                if gate:
                    continue
                plan, built = R.leads(zone, dst, flags), doors.leads(ex, dst, flags)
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
            if "wrong" in wrong:
                plan, built, flags = wrong["wrong"]
                yield Finding("error", key, f"the door {ex} leads to {built} in {file} when the plan has it lead to {plan} ({', '.join(sorted(flags & _turning(zone))) or 'no flag'} set). "
                              + (f"It takes later = [{', '.join(_row(zone, k) for k in turns)}]" + (", in this order: of the rows whose flag is set the last wins" if len(turns) > 1 else "") if turns else
                                 "Take its `later` rows out: in the plan it leads there for good"))
    for k, doors in lacking.items():
        turns, built = zone.later.get(zone.base(k), []), zone.file(k, "toml").is_file()
        yield Finding("error" if built else "note", k, (f"these doors do not lead here yet {_once(zone, k)}" if built else "when it is built, these doors must turn to it")
                      + f": {', '.join(doors)}. Each takes, in its own room's field.toml, " + (f"a [[gateway]] row with its name and later = [{_row(zone, k)}]" if len(turns) == 1 else
                      f"{_row(zone, k)} in the `later` list of the [[gateway]] row with its name") + f", and a [[flag]] row for {zone.rooms[k].get('from')}"
                      + ("" if len(turns) == 1 else f". One list a door, in the order {', '.join(turns)}: of the rows whose flag is set the last wins"))
    for k, doors in ahead.items():
        yield Finding("note", k, f"these doors turn to it {_once(zone, k)}, and it has no files yet: {', '.join(doors)}. Make it before anybody can set that flag in the game: until then they lead to nothing")


def _turning(zone):
    return {zone.rooms[k].get("from") for k in zone.states}


def _entrances(zone, key):
    """The entrances somebody may arrive by in the room: New Game's, its doors', and those that only a scene or a menu uses."""
    return {0, *(zone.rooms[key].get("scene_entrances") or ()), *(ent for _src, _ex, ent in R.ways_in(zone, key))}


def _named(*columns):
    """The flags that these columns of a row set or wait for: a name or a number, a list of rows ``{ flag = ..., value = 1 }``, or ``[flag, 1]``. Not one that
    is cleared."""
    out = []
    for v in columns:
        if isinstance(v, list) and v and not isinstance(v[0], dict):
            v = v[0] if len(v) == 1 or v[1] else None
        out += [f.get("flag") for f in v if isinstance(f, dict) and f.get("value", 1)] if isinstance(v, list) else [v]
    return [f for f in out if _whole(f) or isinstance(f, str)]


def _warps(raw):
    """[(what, its name, the column that names the arrival, the room's id, the entrance, the flags it waits for, those it waits to be clear, those it sets)] of a
    file's scenes, menu rows, ladders and lifts."""
    for cs in _rows(raw.get("cutscene")):
        yield ("scene", cs.get("name"), "then_entrance", cs.get("then_warp"), cs.get("then_entrance"), _named(cs.get("requires_flag")), _named(cs.get("requires_flag_clear")),
               _named(cs.get("flag"), cs.get("set_flags"), *(step.get("set_flag") for step in _rows(cs.get("steps")))))
    for menu in [*_rows(raw.get("choice")), *_rows(raw.get("ate"))]:
        for row in _rows(menu.get("options")):
            yield ("menu row", row.get("text"), "entrance", row.get("warp"), row.get("entrance"), _named(menu.get("requires_flag"), row.get("requires_flag")),
                   _named(menu.get("requires_flag_clear"), row.get("requires_flag_clear")), _named(row.get("flag"), row.get("set_flags"), row.get("set_flag")))
    for row in _rows(raw.get("ladder")):
        yield "ladder", row.get("name"), "top_entrance", row.get("top_field"), row.get("top_entrance", 0), [], [], []
    for row in _rows(raw.get("platform")):
        yield "lift", row.get("name"), "warp_entrance", row.get("warp_to"), row.get("warp_entrance", 0), [], [], []


def _meets(zone, what, to, wrong, always):
    """What somebody finds at the end of a way to ``to`` when that is another room by then (``wrong``: the rooms, with the flags that are set), and what to do."""
    flag, there = zone.rooms[to].get("from"), list(dict.fromkeys(k for k, _flags in wrong))
    ids, early = " or ".join(str(zone.rooms[k]["id"]) for k in there), bool(flag) and all(flag not in flags for _k, flags in wrong)
    if what in ("ladder", "lift"):
        return (f"not there before {flag} is set" if early else f"{' or '.join(there)} later on") + f". A {what} has no story flag: let it end on a floor of this room, and put a door there"
    if early:
        return f"not there before {flag} is set. " + (f'Show the row from then on (requires_flag = "{flag}")' if what == "menu row" else f"Let the scene set it (set_flags), or write {ids}")
    if always:
        return f"{' or '.join(there)} by then: write {ids}. A {what} does not turn as a door does"
    return f"{' or '.join(there)} for part of the time. Give the menu a row for each, and let the story's flags show the right one (requires_flag, requires_flag_clear)"


def check_warps(zone, walked, others=(), camps=()):
    """A scene that ends in another room (``then_warp``), a menu row, a ladder or a lift that leads there. None of these is a door: they do not turn when the
    room does. A scene plays once, and nobody knows when, so it is named when it is wrong at every moment it could play; the others can be used the
    whole time, so one wrong moment is enough. And unless an entrance names the arrival, the number that the last door wrote still stands."""
    by_id = {r["id"]: k for k, r in zone.rooms.items()}
    elsewhere = {r["id"] for z in others for r in z.rooms.values()} | {n for _name, _lo, _hi, ids in camps for n in ids}
    for key in zone.rooms:
        doors = Doors(zone, key)
        for what, name, col, to_id, ent, waits, clear, sets in _warps(doors.raw):
            to, said = by_id.get(to_id) if _whole(to_id) else None, f"the {what} {name!r} of {doors.path.name} leads to" if name else f"a {what} of {doors.path.name} leads to"
            if to is None:
                if _whole(to_id) and to_id >= 4000 and to_id not in elsewhere:                  # below that they are the game's own
                    yield Finding("error", key, f"{said} {to_id}, and no room has that id: whoever takes it lands in nothing")
                continue
            sets = {doors.flag(f) for f in sets} & zone.when.keys()                    # what sets a flag comes before that is set
            moments = [flags | sets for flags, here in walked if key in here and not (sets and sets <= flags)
                       and all(doors.set(f, flags) is not False for f in waits) and all(doors.set(f, flags) is not True for f in clear)]
            here_then = [R.now(zone, zone.base(to), flags) for flags in moments]
            wrong = [(k, flags) for k, flags in zip(here_then, moments) if k != to and (not zone.rooms[to].get("by_scene") or zone.rooms[to].get("from") not in flags)]
            if wrong and (len(wrong) == len(moments) or what != "scene"):
                yield Finding("warning", key, f"{said} {to}, which is {_meets(zone, what, to, wrong, len(wrong) == len(moments))}")
            if ent is None:
                if zone.base(to) != zone.base(key) or not _entrances(zone, key) <= _entrances(zone, to):              # a reload comes in where the party came in
                    yield Finding("warning", key, f"{said} {to} and does not say where: the party comes in by the entrance number that the last door wrote, which is another door's spot "
                                                  f"there, or the default one. Name an arrival of that room ({col} = ...)")
            elif not _whole(ent) or ent not in _entrances(zone, to):
                yield Finding("warning", key, f"{said} {to} by entrance {ent}, which no door uses and the plan does not know: put scene_entrances = [{ent}] into {to}'s row, and an arrival "
                                              f"{ent} into its ground plan")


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
    by_name, told, set_by_story = {r["name"]: k for k, r in zone.rooms.items()}, set(), flags_set(story) or set()
    set_by_story -= {f for b in zone.beats for f in _list(b.get("sets"))}       # those have their place in the beats' own order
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
        order = _flags_before(zone.beats, i)
        before = {*order} | set_by_story
        for flag in _list(b.get("needs")):
            if flag not in before:
                yield Finding("error", where, f"needs {flag}, and no beat before it sets that" + (
                    ", for good: one clears it again" if any(flag in _list(x.get("sets")) for x in zone.beats[:i]) else ""))
        flag = place.get("from")
        if place.get("state_of") and _said(flag) and flag not in before and any(x.get("sets") for x in zone.beats):
            yield Finding("warning", where, f"plays in {room}, which is there only after {flag}, and no beat before it sets that")
        since = [(order.index(f), k, f) for k in zone.states for f in [zone.rooms[k].get("from")]
                 if k != room and zone.base(k) == zone.base(room) and not zone.rooms[k].get("by_scene") and f in order and (flag not in order or order.index(f) > order.index(flag))]
        if since:
            yield Finding("warning", where, f"plays in {room}, which has been {max(since)[1]} since an earlier beat set {max(since)[2]}")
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


def _flags_before(beats, i):
    """The flags that are set when beat ``i`` begins, in the order they were set."""
    out = []
    for b in beats[:i]:
        out = [f for f in out if f not in _list(b.get("clears"))]
        out += [f for f in _list(b.get("sets")) if f not in out]
    return out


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


def check_pairs(zone):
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
                if flag not in after[by] and flag not in _list(s.get("unseen")):
                    yield Finding("warning", where, f"{seen} comes back as {later} after {flag}, and {by} shows it and does not change: give {by} a later "
                                                    "state too, or shut its doors from then on")


def check_states(zone, story_flags_set=None):
    """The rooms that are another room later on."""
    numbered, seen = {f.get("name") for f in zone.flags}, {k for _flags, here in zone.walked for k in here}
    for key in zone.states:
        r, of = zone.rooms[key], zone.rooms[key]["state_of"]
        if not _said(r.get("changes")):
            yield Finding("warning", key, f"say what changes in the picture (changes = ...): those pieces have to come apart in {of}'s scene, and "
                                          "that is decided when it is first built")
        flag = r.get("from")
        if not _said(flag):
            yield Finding("warning", key, "say which story flag turns the room into this (from = ...)")
        elif story_flags_set is not None and flag not in story_flags_set:
            yield Finding("warning", key, f"nothing in story.toml sets the flag {flag}")
        elif story_flags_set is None and any(b.get("sets") for b in zone.beats) and not any(flag in _list(b.get("sets")) for b in zone.beats):
            yield Finding("warning", key, f"no beat sets the flag {flag}")
        if _said(flag) and flag not in numbered and not r.get("by_scene"):
            yield Finding("warning", key, f"the flag {flag} has no number yet ([[flag]]): `zone.py rooms` would write the doors that turn by it switched off, and a door that names it by "
                                          "a number alone is not checked")
        if key not in seen and _said(flag):
            yield Finding("warning", key, "nobody gets into this room: no door that the player can use leads here once it is there. Give a neighbor its door, or say by_scene = true if a scene "
                                          "brings the party")
        early = [(src, ex) for src, room in zone.rooms.items() if not zone.file(src, "toml").is_file() for ex, (dst, ent) in room["exits"].items()
                 if dst == key and ((of, ent) not in room["exits"].values() or r.get("by_scene")) and any(src in here and flag not in flags for flags, here in zone.walked)]
        for src, ex in early if _said(flag) else ():             # in a room that has its file, ``check_turns`` looks at the door itself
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
        if len(by) > 1 and not any(sets for rooms, sets, _clears in zone.told if rooms):
            yield Finding("warning", of, f"comes back as {', then '.join(states)}, and nobody says which flag is set first: this is the order of the rows here, and the doors turn by it. Say it in "
                                         "the beats (sets = ...)")


def check_kept_gates(zone, walked):
    """A later state has its base room's doors, but the file that shuts one of them is the base room's own."""
    for key in zone.states:
        mine, base = Doors(zone, key), Doors(zone, zone.rooms[key]["state_of"])
        for ex, (dst, _ent) in zone.rooms[key]["exits"].items() if mine.there else ():
            g, was, used = mine.rows.get(ex, {}), base.rows.get(ex, {}), [flags for flags, here in walked if key in here]
            waits = [(col, was[col]) for col in ("requires_flag", "requires_flag_clear") if was.get(col) is not None]
            if any(g.get(col) is not None for col in ("requires_flag", "requires_flag_clear", "blocked")) or dst in zone.rooms and any(R.leads(zone, dst, flags) is None for flags in used):
                continue                                        # a gate of its own, or ``check_turns`` asks for one
            if waits and any(base.gate(ex, flags) is not False for flags in used):
                yield Finding("warning", key, f"the door {ex} stands open here, and {base.path.name} shuts it ({', '.join(f'{col} = {v!r}' for col, v in waits)}): a later room has the old "
                                              f"room's doors and not their gates. Put the gate into {mine.path.name} as well, unless it is open here on purpose")


def check_rests(zone):
    """A save close to every boss, from the plan's own columns (save, fights) or the rooms' files."""
    every = [k for k, r in zone.rooms.items() if r.get("save") or _toml(zone.file(k, "toml")).get("savepoint")]
    for b in [k for k, r in zone.rooms.items() if "boss" in fights(r)]:
        saves = [s for s in every if b not in zone.plays or any(R.there(zone, s, flags) for flags in zone.plays[b])]
        ways = sorted((far[b], s) for s in saves for far in [R.doors_from(zone, s)] if b in far)        # from the save to the boss: a door may lead one way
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
        elif b in R.doors_from(zone, zone.entry) and not any(s == b or s in before for d, s in ways if d <= 1):
            yield Finding("note", b, f"a boss, and the nearest save ({ways[0][1]}) lies behind it for whoever comes from {zone.entry}: right only if the party "
                                     "comes to this fight from the other side")
    for k in every:
        if zone.rooms[k].get("save") and zone.file(k, "toml").is_file() and not _toml(zone.file(k, "toml")).get("savepoint"):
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
def check_leaders(zone):
    """Every room that has a logic file says who the player is. One that did and thirteen that did not is how Highgale walked
    its first days as Zidane."""
    made = {k: raw for k in zone.rooms for raw in [_toml(zone.file(k, "toml"))] if raw}
    drawn = {k: (raw.get("player") or {}).get("model") for k, raw in made.items()}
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
        yield Finding("error", key, f"nobody has a place to arrive by entrance {ent}")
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
    beats = {b.get("id"): b.get("room") for b in zone.beats}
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
    files = {k: Doors(zone, k) for k in zone.rooms}
    walked = R.stretches(zone, shut=lambda room, door, flags: files[room].gate(door, flags) is True, left=lambda room, new: files[room].left(new))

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
    for check, *args in ((check_columns, zone), (check_ids, zone, live, others, camps), (check_doors, zone), (check_flags, zone, camps, others),
                         (check_shared_flags, zone), (check_campaign, zone), (check_files, zone),
                         *(((check_turns, zone, walked), (check_kept_gates, zone, walked)) if turns else ()), (check_warps, zone, walked, others, camps),
                         (check_rooms, zone), (check_beats, zone, story),
                         (check_gaps, zone), (check_pairs, zone), (check_states, zone, flags_set(story)), (check_rests, zone), (check_leaders, zone),
                         (check_story, zone, story), (check_shows, zone, plan_of, plans)):
        ask(check, *args)
    for key in (only or zone.order) if plans else ():
        P = plan_of(key)
        if P is not None:
            ask(check_plan, zone, key, P, where=key)
            if _has_floor(P):
                ask(check_placement, zone, key, P, where=key)
    rank = {"error": 0, "warning": 1, "note": 2}
    return sorted(out, key=lambda f: rank[f.level])
