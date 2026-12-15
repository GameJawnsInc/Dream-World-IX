"""A campaign's script as data: ``story.toml`` beside its ``campaign.toml`` (docs/FORMAT.md, *Story files*).

The Workspace's Script tab reads and edits this file; ``ff9mapkit story lint`` checks it. It holds what a script
document holds -- acts, scenes and their lines, optional ATEs, conversations along the path, NPC lines and examine
text that change with the story, and the flags the story reads -- as data, so a speaker missing from a scene's cast
or a flag nothing sets is caught before anything is built (studies/story-editor/PLAN.md).

Three entry points, all pure (no Qt, no game install):

- :func:`load` / :func:`parse` -- read the file into the NORMALIZED story dict and the shape problems found on the
  way. Normalized means every array is present (empty when absent) and every scene and ATE holds its lines in a
  ``part`` list, even when the file writes a one-room beat in the short form (``room`` / ``cast`` / ``lines`` on
  the beat itself). Keys the format does not know are kept, so a save never drops what an author typed.
- :func:`lint` -- the cross-reference checks over a normalized story, against a campaign's members when given.
- :func:`dumps` / :func:`save` -- the canonical text: fixed table and key order, one line per script line, the
  short form wherever a beat has one plain part. ``save`` refuses a text that would not read back as the story,
  and keeps a commented original beside itself first (the kit's writers do not keep comments).

A problem is a :class:`Problem`: its level (``error`` / ``warning``), a ``ref`` the tab selects by (``("scene",
"S01", part, line)``, indices 0-based, ``None`` when it is the beat itself), and the sentence the CLI prints, which
counts parts and lines from 1 the way a reader does.
"""

from __future__ import annotations

import difflib
import re
import tomllib
from pathlib import Path
from typing import NamedTuple

FILE_NAME = "story.toml"

# How a scene starts. The kit's cutscene triggers, in a script's words: entry = the room's entry scene; talk =
# talking to a cast member (``talk_to``); step / press = walking onto, or pressing at, a zone (``zone``); after =
# straight after another scene (``after_scene``: its then_warp, or the battle it ends in).
STARTS = ("entry", "talk", "step", "press", "after")
EXAMINE_MODES = ("replace", "add")

# A script line is one table with exactly ONE of these kinds. ``say`` and ``do`` need a ``who`` and may share a
# line (the action first, then the words); the rest stand alone.
SPEAKER_KINDS = ("say", "do")
TEXT_KINDS = ("narration", "blackout", "caption", "direction")
LINE_KINDS = SPEAKER_KINDS + TEXT_KINDS + ("wait",)

# Root tables, in the order the writer emits them.
ROOT_ORDER = ("story", "side", "character", "room", "act", "scene", "ate", "talk", "line_change",
              "examine_change", "flag")
ARRAYS = ROOT_ORDER[1:]

# Each table's keys, in the order the writer emits them.
_KEYS = {
    "story": ("title", "when", "about"),
    "side": ("name", "color", "note"),
    "character": ("name", "side", "npc", "note"),
    "room": ("name", "short", "planned", "note"),
    "act": ("id", "title", "note"),
    "scene": ("id", "act", "title", "starts", "talk_to", "zone", "after_scene", "requires", "requires_clear",
              "sets", "ambient", "note", "staging", "ending", "part"),
    "scene.part": ("label", "room", "cast", "player", "staging", "lines"),
    "ate": ("id", "act", "title", "requires", "requires_clear", "note", "part"),
    "ate.part": ("label", "room", "requires", "requires_clear", "lines"),
    "talk": ("id", "act", "room", "where", "requires", "requires_clear", "sets", "note", "lines"),
    "line_change": ("room", "npc", "after", "say", "absent", "new", "note"),
    "examine_change": ("room", "event", "after", "mode", "text", "note"),
    "flag": ("name", "set_by", "note"),
    "line": ("who", "do", "say", "narration", "blackout", "caption", "direction", "wait", "note"),
}
# The short form: these keys on a scene or ATE stand for its one part.
_SHORT = {"scene": ("room", "cast", "player", "lines"), "ate": ("room", "lines")}

_STR, _BOOL, _INT, _STRS, _TABLES = "text", "true or false", "a whole number", "a list of names", "a list"
_TYPE = {
    "planned": _BOOL, "ambient": _BOOL, "absent": _BOOL, "new": _BOOL,
    "wait": _INT,
    "requires": _STRS, "requires_clear": _STRS, "sets": _STRS, "cast": _STRS,
    "lines": _TABLES, "part": _TABLES,
}
_REQUIRED = {
    "story": ("title",), "side": ("name", "color"), "character": ("name",), "room": ("name",),
    "act": ("id", "title"), "scene": ("id", "title"), "scene.part": ("room",), "ate": ("id", "title"),
    "ate.part": ("room",), "talk": ("id", "room"), "line_change": ("room", "npc", "after"),
    "examine_change": ("room", "event", "after", "text"), "flag": ("name",),
}
_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}")


class Problem(NamedTuple):
    level: str            # "error" | "warning"
    ref: tuple            # ("scene", "S01", part, line) / ("act", "I") / ("story",) -- what the tab selects
    text: str             # the whole sentence, place first

    def __str__(self) -> str:
        return self.text


class StoryError(ValueError):
    """The file cannot be read at all (not TOML, not found)."""


# --------------------------------------------------------------------------- reading
def story_path(path) -> Path:
    """The story file a path means: a ``story.toml`` itself, a ``campaign.toml`` (the story beside it), or a
    campaign folder."""
    p = Path(path)
    if p.is_dir():
        return p / FILE_NAME
    if p.name == "campaign.toml":
        return p.with_name(FILE_NAME)
    return p


def load(path) -> tuple:
    """Read a story file: ``(story, problems)``, the story normalized (see the module note). Raises
    :class:`StoryError` when the file is missing or is not TOML."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise StoryError(f"{p}: no story file here") from None
    except (OSError, UnicodeDecodeError) as e:
        raise StoryError(f"{p}: cannot read it ({e})") from None
    return parse(text, name=p.name)


def parse(text: str, *, name: str = FILE_NAME) -> tuple:
    """:func:`load` on text already read."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise StoryError(f"{name} is not valid TOML: {e}") from None
    from .fileformat import upgrade
    upgrade(raw, "story", where=name, error=StoryError)
    return normalize(raw)


def normalize(raw: dict) -> tuple:
    """The parsed TOML as a normalized story, and every problem of SHAPE: an unknown key, a wrong type, a key a
    table must have, a line that is not one kind of line. Best effort: a bad value is kept, so a save writes back
    what was read."""
    probs: list = []
    story: dict = {}
    for key, val in raw.items():
        if key == "format":                                  # the file-format line (fileformat.py)
            story[key] = val
        elif key not in ROOT_ORDER:
            probs.append(_unknown(("story",), "the file", key, ROOT_ORDER))
            story[key] = val
    top = raw.get("story", {})
    if not isinstance(top, dict):
        probs.append(Problem("error", ("story",), "[story] must be a table (title = \"...\")"))
        top = {}
    story["story"] = dict(top)
    _check_table(story["story"], "story", ("story",), "[story]", probs)
    for arr in ARRAYS:
        val = raw.get(arr, [])
        if not isinstance(val, list) or not all(isinstance(t, dict) for t in val):
            probs.append(Problem("error", (arr,), f"[[{arr}]] must be a list of tables, each started by "
                                                  f"[[{arr}]]"))
            val = [t for t in val if isinstance(t, dict)] if isinstance(val, list) else []
        story[arr] = [dict(t) for t in val]
    for i, t in enumerate(story["side"]):
        _check_table(t, "side", ("side", t.get("name", i)), f"side {_label(t, 'name', i)}", probs)
    for i, t in enumerate(story["character"]):
        _check_table(t, "character", ("character", t.get("name", i)), f"character {_label(t, 'name', i)}", probs)
    for i, t in enumerate(story["room"]):
        _check_table(t, "room", ("room", t.get("name", i)), f"room {_label(t, 'name', i)}", probs)
    for i, t in enumerate(story["act"]):
        _check_table(t, "act", ("act", t.get("id", i)), f"act {_label(t, 'id', i)}", probs)
    for i, t in enumerate(story["flag"]):
        _check_table(t, "flag", ("flag", t.get("name", i)), f"flag {_label(t, 'name', i)}", probs)
    for kind in ("scene", "ate"):
        for i, beat in enumerate(story[kind]):
            _normalize_beat(beat, kind, i, probs)
    for i, t in enumerate(story["talk"]):
        where = f"talk {_label(t, 'id', i)}"
        _check_table(t, "talk", ("talk", t.get("id", i)), where, probs)
        _check_lines(t, ("talk", t.get("id", i), None), where, probs)
    for kind in ("line_change", "examine_change"):
        for i, t in enumerate(story[kind]):
            _check_table(t, kind, (kind, i), _change_where(kind, t, i), probs)
    return story, probs


def _normalize_beat(beat, kind, i, probs) -> None:
    """A scene or ATE: the short form folded into its one part; each part and line checked."""
    bid = beat.get("id", i)
    where = f"{'scene' if kind == 'scene' else 'ATE'} {_label(beat, 'id', i)}"
    short = [k for k in _SHORT[kind] if k in beat]
    parts = beat.get("part")
    if short and parts is not None:
        probs.append(Problem("error", (kind, bid, None, None),
                             f"{where}: write {', '.join(short)} either on the {kind} itself or in its parts, "
                             f"not both"))
    if parts is None:
        part = {k: beat.pop(k) for k in short}
        parts = [part] if short else []
    elif not isinstance(parts, list) or not all(isinstance(p, dict) for p in parts):
        probs.append(Problem("error", (kind, bid, None, None),
                             f"{where}: its parts must each be started by [[{kind}.part]]"))
        parts = [p for p in parts if isinstance(p, dict)] if isinstance(parts, list) else []
    beat["part"] = [dict(p) for p in parts]
    _check_table(beat, kind, (kind, bid, None, None), where, probs, skip=("part",))
    many = len(beat["part"]) > 1
    for j, part in enumerate(beat["part"]):
        pwhere = f"{where}, part {j + 1}" if many else where
        _check_table(part, f"{kind}.part", (kind, bid, j, None), pwhere, probs, skip=("lines",))
        _check_lines(part, (kind, bid, j), pwhere, probs)


def _check_lines(holder, ref, where, probs) -> None:
    lines = holder.get("lines", [])
    if not isinstance(lines, list) or not all(isinstance(ln, dict) for ln in lines):
        probs.append(Problem("error", ref + (None,) if len(ref) == 3 else ref,
                             f"{where}: lines must be a list of {{ who = ..., say = ... }} tables"))
        lines = [ln for ln in lines if isinstance(ln, dict)] if isinstance(lines, list) else []
    holder["lines"] = [dict(ln) for ln in lines]
    for k, ln in enumerate(holder["lines"]):
        lref = (ref[0], ref[1], ref[2], k)
        lwhere = f"{where}, line {k + 1}"
        _check_table(ln, "line", lref, lwhere, probs, required=False)
        kinds = [c for c in LINE_KINDS if c in ln]
        if not kinds:
            probs.append(Problem("error", lref, f"{lwhere}: says nothing -- give it one of "
                                                f"{', '.join(LINE_KINDS)}"))
        elif any(c not in SPEAKER_KINDS for c in kinds) and len(kinds) > 1:
            probs.append(Problem("error", lref, f"{lwhere}: is {' and '.join(kinds)} at once -- one kind per "
                                                f"line (only say and do share one)"))
        elif kinds[0] in SPEAKER_KINDS and "who" not in ln:
            probs.append(Problem("error", lref, f"{lwhere}: {kinds[0]} needs a who"))
        if "who" in ln and kinds and kinds[0] not in SPEAKER_KINDS:
            probs.append(Problem("error", lref, f"{lwhere}: a {kinds[0]} line has no who (it is nobody's line)"))
        if "wait" in ln and isinstance(ln["wait"], int) and not isinstance(ln["wait"], bool) and ln["wait"] <= 0:
            probs.append(Problem("error", lref, f"{lwhere}: wait is in frames and must be more than 0"))
        for c in kinds:
            if c != "wait" and isinstance(ln.get(c), str) and not ln[c].strip():
                probs.append(Problem("error", lref, f"{lwhere}: its {c} is empty"))


def _check_table(t, kind, ref, where, probs, *, skip=(), required=True) -> None:
    known = _KEYS[kind]
    for key, val in t.items():
        if key in skip:
            continue
        if key not in known:
            probs.append(_unknown(ref, where, key, known))
            continue
        want = _TYPE.get(key, _STR)
        if not _is_type(val, want):
            probs.append(Problem("error", ref, f"{where}: {key} must be {want}"))
    if required:
        for key in _REQUIRED.get(kind, ()):
            if key not in t or (isinstance(t[key], str) and not t[key].strip()):
                probs.append(Problem("error", ref, f"{where}: needs a {key}"))


def _is_type(val, want) -> bool:
    if want == _STR:
        return isinstance(val, str)
    if want == _BOOL:
        return isinstance(val, bool)
    if want == _INT:
        return isinstance(val, int) and not isinstance(val, bool)
    if want == _STRS:
        return isinstance(val, list) and all(isinstance(x, str) for x in val)
    return isinstance(val, list)


def _unknown(ref, where, key, known) -> Problem:
    near = difflib.get_close_matches(str(key), list(known), n=1)
    hint = f" -- did you mean {near[0]}?" if near else f" (it knows: {', '.join(known)})"
    return Problem("error", ref, f"{where}: unknown key {key}{hint}")


def _label(t, key, i) -> str:
    v = t.get(key)
    return str(v) if isinstance(v, str) and v else f"#{i + 1}"


def _change_where(kind, t, i) -> str:
    if kind == "line_change":
        return f"line change #{i + 1} ({t.get('room', '?')} {t.get('npc', '?')})"
    return f"examine change #{i + 1} ({t.get('room', '?')} {t.get('event', '?')})"


# --------------------------------------------------------------------------- lint
def beats(story: dict):
    """Every beat in file order: ``(kind, beat)`` for scenes, then ATEs, then talks."""
    for kind in ("scene", "ate", "talk"):
        for b in story.get(kind, []):
            yield kind, b


def beat_rooms(kind, beat) -> list:
    """The rooms a beat plays in (a talk's one room; a scene's or ATE's part rooms, in order)."""
    if kind == "talk":
        return [beat["room"]] if isinstance(beat.get("room"), str) else []
    return [p["room"] for p in beat.get("part", []) if isinstance(p.get("room"), str)]


def all_lines(story: dict):
    """Every script line: ``(kind, beat, part_index, line_index, line)``; a talk's part index is None."""
    for kind, b in beats(story):
        if kind == "talk":
            for k, ln in enumerate(b.get("lines", [])):
                yield kind, b, None, k, ln
        else:
            for j, p in enumerate(b.get("part", [])):
                for k, ln in enumerate(p.get("lines", [])):
                    yield kind, b, j, k, ln


def flags_set(story: dict) -> dict:
    """Flag name -> what sets it: the beats whose ``sets`` name it, and a ``[[flag]]`` row's ``set_by``."""
    out: dict = {}
    for kind, b in beats(story):
        for f in b.get("sets", []) if isinstance(b.get("sets"), list) else []:
            out.setdefault(f, []).append(str(b.get("id", "?")))
    for row in story.get("flag", []):
        if isinstance(row.get("set_by"), str) and row["set_by"].strip():
            out.setdefault(row.get("name"), []).append(row["set_by"])
    return out


def flags_read(story: dict) -> list:
    """``(flag, ref, where)`` for every flag the story reads: beat and part gates, and a change's ``after``."""
    out = []
    for kind, b in beats(story):
        bid = b.get("id", "?")
        name = _beat_name(kind, bid)
        for key in ("requires", "requires_clear"):
            for f in _strs(b.get(key)):
                out.append((f, (kind, bid, None, None), name))
        for j, p in enumerate(b.get("part", []) if kind != "talk" else []):
            for key in ("requires", "requires_clear"):
                for f in _strs(p.get(key)):
                    out.append((f, (kind, bid, j, None), f"{name}, part {j + 1}"))
    for kind in ("line_change", "examine_change"):
        for i, t in enumerate(story.get(kind, [])):
            if isinstance(t.get("after"), str):
                out.append((t["after"], (kind, i), _change_where(kind, t, i)))
    return out


def lint(story: dict, *, members=None, wrap_width=None) -> list:
    """The cross-reference problems of a normalized story. ``members``: the campaign's member names, to check
    every room against (``None`` = no campaign, rooms unchecked, one warning says so). ``wrap_width``: the
    dialogue window's wrap budget (default the kit's, ``content.text.DEFAULT_WRAP_WIDTH``)."""
    probs: list = []
    E = lambda ref, text: probs.append(Problem("error", ref, text))       # noqa: E731
    W = lambda ref, text: probs.append(Problem("warning", ref, text))     # noqa: E731

    def dups(rows, key, what):
        seen = set()
        for r in rows:
            v = r.get(key)
            if isinstance(v, str) and v in seen:
                E((what, v), f"{what} {v} is defined twice")
            seen.add(v)

    dups(story["side"], "name", "side")
    dups(story["character"], "name", "character")
    dups(story["room"], "name", "room")
    dups(story["act"], "id", "act")
    dups(story["flag"], "name", "flag")
    seen_ids: dict = {}
    for kind, b in beats(story):
        bid = b.get("id")
        if isinstance(bid, str) and bid in seen_ids:
            E((kind, bid, None, None), f"{_beat_name(kind, bid)}: the id {bid} is already {seen_ids[bid]}'s -- "
                                       f"scenes, ATEs and talks share one set of ids")
        seen_ids.setdefault(bid, _beat_name(kind, bid))

    sides = {s.get("name") for s in story["side"]}
    for s in story["side"]:
        if isinstance(s.get("color"), str) and not _COLOR_RE.fullmatch(s["color"]):
            E(("side", s.get("name")), f"side {s.get('name')}: color must be #rrggbb, like #2f5f8f")
    chars = {c.get("name") for c in story["character"]}
    for c in story["character"]:
        if isinstance(c.get("side"), str) and c["side"] not in sides:
            E(("character", c.get("name")), f"character {c.get('name')}: no side is called {c['side']}"
                                            + _near(c["side"], sides))

    # rooms
    planned = {r.get("name") for r in story["room"] if r.get("planned") is True}
    member_set = set(members) if members is not None else None
    if member_set is None:
        W(("story",), "no campaign.toml beside the story, so its rooms are not checked")
    else:
        for r in story["room"]:
            nm = r.get("name")
            if not isinstance(nm, str):
                continue
            if r.get("planned") is True and nm in member_set:
                W(("room", nm), f"room {nm} is a campaign member now: drop planned = true")
            elif r.get("planned") is not True and nm not in member_set:
                E(("room", nm), f"room {nm} is not a campaign member" + _near(nm, member_set)
                                + " (a room not built yet takes planned = true)")

    def room_ok(room, ref, where):
        if member_set is None or not isinstance(room, str) or room in member_set or room in planned:
            return
        E(ref, f"{where}: {room} is not a campaign member" + _near(room, member_set | planned)
               + " (a room not built yet needs a [[room]] row with planned = true)")

    acts = {a.get("id") for a in story["act"]}
    used_acts: set = set()
    for kind, b in beats(story):
        bid = b.get("id", "?")
        ref = (kind, bid, None, None)
        name = _beat_name(kind, bid)
        act = b.get("act")
        if isinstance(act, str):
            used_acts.add(act)
            if act not in acts:
                E(ref, f"{name}: no act is called {act}" + _near(act, acts))
        elif kind == "scene" and acts:
            E(ref, f"{name}: needs an act (one of {', '.join(sorted(a for a in acts if isinstance(a, str)))})")
        if kind == "talk":
            room_ok(b.get("room"), ref, name)
            _check_speakers(b.get("lines", []), None, chars, (kind, bid, None), name, E)
            continue
        many = len(b.get("part", [])) > 1
        if not b.get("part"):
            E(ref, f"{name}: needs a room and its lines (room = ..., or [[{kind}.part]] rows)")
        for j, p in enumerate(b.get("part", [])):
            pref = (kind, bid, j, None)
            pname = f"{name}, part {j + 1}" if many else name
            room_ok(p.get("room"), pref, pname)
            if kind == "scene":
                cast = _strs(p.get("cast"))
                for who in cast + ([p["player"]] if isinstance(p.get("player"), str) else []):
                    if who not in chars:
                        E(pref, f"{pname}: {who} is in the cast but not a [[character]]" + _near(who, chars))
                # A part with no cast is a NARRATION scene (the kit's other mode): its say lines carry a speaker's
                # name and stage nobody, so who speaks there is not checked against a cast.
                allowed = (set(cast) | ({p["player"]} if isinstance(p.get("player"), str) else set())
                           if "cast" in p else None)
                _check_speakers(p.get("lines", []), allowed, chars, (kind, bid, j), pname, E)
            else:
                _check_speakers(p.get("lines", []), None, chars, (kind, bid, j), pname, E)
            if not p.get("lines"):
                W(pref, f"{pname}: no lines yet")
        if kind == "scene":
            _check_start(b, story, ref, name, E)

    for a in story["act"]:
        if isinstance(a.get("id"), str) and a["id"] not in used_acts:
            W(("act", a["id"]), f"act {a['id']} has no scenes yet")

    # changes
    for kind in ("line_change", "examine_change"):
        for i, t in enumerate(story[kind]):
            room_ok(t.get("room"), (kind, i), _change_where(kind, t, i))
    for i, t in enumerate(story["line_change"]):
        where = _change_where("line_change", t, i)
        if t.get("absent") is True and "say" in t:
            E(("line_change", i), f"{where}: absent and say at once -- an absent NPC says nothing")
        elif t.get("absent") is not True and "say" not in t:
            E(("line_change", i), f"{where}: needs a say (or absent = true when the NPC is gone)")
    for i, t in enumerate(story["examine_change"]):
        if isinstance(t.get("mode"), str) and t["mode"] not in EXAMINE_MODES:
            E(("examine_change", i), f"{_change_where('examine_change', t, i)}: mode is replace or add")

    # flags
    setters = flags_set(story)
    for f, ref, where in flags_read(story):
        if f not in setters:
            E(ref, f"{where}: reads the flag {f}, but nothing in the story sets it -- add it to a scene's sets, "
                   f"or a [[flag]] row whose set_by says what does" + _near(f, setters))
    read = {f for f, _r, _w in flags_read(story)}
    for row in story["flag"]:
        nm = row.get("name")
        if isinstance(nm, str) and nm not in read:
            W(("flag", nm), f"flag {nm}: nothing in the story reads it, so its row says nothing")

    # text that will not fit the window
    from . import dialogue
    width = wrap_width
    for kind, b, j, k, ln in all_lines(story):
        for c in ("say",) + TEXT_KINDS[:3]:
            if isinstance(ln.get(c), str):
                bad = dialogue.overflow(ln[c], width)
                if bad:
                    many = kind != "talk" and len(b.get("part", [])) > 1
                    where = _beat_name(kind, b.get("id", "?")) + (f", part {j + 1}" if many else "")
                    W((kind, b.get("id"), j, k), f"{where}, line {k + 1}: too wide for the window even wrapped "
                                                 f"({', '.join(repr(x) for x in bad)})")
    for kind, key in (("line_change", "say"), ("examine_change", "text")):
        for i, t in enumerate(story[kind]):
            if isinstance(t.get(key), str) and dialogue.overflow(t[key], width):
                W((kind, i), f"{_change_where(kind, t, i)}: too wide for the window even wrapped")
    return probs


def _check_speakers(lines, allowed, chars, ref3, where, E) -> None:
    for k, ln in enumerate(lines):
        who = ln.get("who")
        if not isinstance(who, str):
            continue
        lref = ref3 + (k,)
        if who not in chars:
            E(lref, f"{where}, line {k + 1}: {who} is not a [[character]]" + _near(who, chars))
        elif allowed is not None and who not in allowed:
            E(lref, f"{where}, line {k + 1}: {who} speaks but is not in this scene's cast")


def _check_start(b, story, ref, name, E) -> None:
    starts = b.get("starts", "entry")
    if not isinstance(starts, str):
        return
    if starts not in STARTS:
        E(ref, f"{name}: starts is one of {', '.join(STARTS)}" + _near(starts, STARTS))
        return
    need = {"talk": "talk_to", "step": "zone", "press": "zone", "after": "after_scene"}.get(starts)
    goes_with = {"talk_to": 'starts = "talk"', "zone": 'starts = "step" or "press"',
                 "after_scene": 'starts = "after"'}
    for key in ("talk_to", "zone", "after_scene"):
        if key == need and key not in b:
            E(ref, f'{name}: starts = "{starts}" needs {key}')
        elif key != need and key in b:
            E(ref, f"{name}: {key} goes with {goes_with[key]}")
    if starts == "talk" and isinstance(b.get("talk_to"), str):
        cast = {c for p in b.get("part", []) for c in _strs(p.get("cast"))}
        if b["talk_to"] not in cast:
            E(ref, f"{name}: starts by talking to {b['talk_to']}, who is not in its cast")
    if starts == "after" and isinstance(b.get("after_scene"), str):
        target = b["after_scene"]
        ids = {s.get("id") for s in story["scene"]}
        if target == b.get("id"):
            E(ref, f"{name}: cannot start after itself")
        elif target not in ids:
            E(ref, f"{name}: no scene is called {target}" + _near(target, ids))


def _strs(v) -> list:
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


def _near(word, pool) -> str:
    near = difflib.get_close_matches(str(word), [p for p in pool if isinstance(p, str)], n=1)
    return f" (did you mean {near[0]}?)" if near else ""


def _beat_name(kind, bid) -> str:
    return f"{'ATE' if kind == 'ate' else kind} {bid}"


def check(path, *, members=None, wrap_width=None) -> tuple:
    """Load and lint a story file in one call: ``(story, problems)``, shape problems first. When ``members``
    is None, the campaign.toml beside the story (if any) supplies them."""
    p = story_path(path)
    story, probs = load(p)
    if members is None:
        cpath = p.with_name("campaign.toml")
        if cpath.is_file():
            from . import campaign
            members = [m.name for m in campaign.load_campaign(cpath).members]
    return story, probs + lint(story, members=members, wrap_width=wrap_width)


# --------------------------------------------------------------------------- writing
def dumps(story: dict) -> str:
    """The canonical text of a normalized story (see the module note)."""
    from .editor.model import _fmt_key, _fmt_value
    out: list = []

    def scalar(key, val):
        if isinstance(val, str) and "\n" in val:
            return f"{_fmt_key(key)} = {_multiline(val)}"
        return f"{_fmt_key(key)} = {_fmt_value(val)}"

    def emit(header, kind, t, *, skip=()):
        out.append(header)
        for key in _order(t, _KEYS[kind]):
            if key in skip:
                continue
            val = t[key]
            if key == "lines":
                out.append(_fmt_lines(val))
            elif isinstance(val, list) and val and all(isinstance(x, dict) for x in val):
                out.append(_fmt_key(key) + " = [")              # an unknown key holding tables: kept inline
                out.extend(f"  {_fmt_value(x)}," for x in val)
                out.append("]")
            else:
                out.append(scalar(key, val))
        out.append("")

    for key in _order(story, ROOT_ORDER):
        val = story[key]
        if key == "story":
            if val:
                emit("[story]", "story", val)
        elif key in ("scene", "ate"):
            for beat in val:
                parts = beat.get("part", [])
                if _short_ok(key, parts):
                    flat = {k: v for k, v in beat.items() if k != "part"}
                    flat.update(parts[0] if parts else {})
                    keys = list(_KEYS[key])
                    at = keys.index("part")
                    emit(f"[[{key}]]", key, _reorder(flat, keys[:at] + list(_SHORT[key]) + keys[at + 1:]),
                         skip=("part",))
                else:
                    emit(f"[[{key}]]", key, beat, skip=("part",))
                    for p in parts:
                        emit(f"[[{key}.part]]", f"{key}.part", p)
        elif key in ARRAYS:
            for t in val:
                emit(f"[[{key}]]", key, t)
        else:                                                  # an unknown root key: kept, written as-is
            if isinstance(val, dict):
                out.append(f"[{_fmt_key(key)}]")
                out.extend(scalar(k, v) for k, v in val.items())
                out.append("")
            else:
                out.insert(0, scalar(key, val))
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"


def _short_ok(kind, parts) -> bool:
    """A beat is written in the short form when it has no parts, or one part holding only short-form keys."""
    return not parts or (len(parts) == 1 and set(parts[0]) <= set(_SHORT[kind]))


def _reorder(t, keys) -> dict:
    return {k: t[k] for k in _order(t, keys)}


def _order(t, keys) -> list:
    return [k for k in keys if k in t] + [k for k in t if k not in keys]


def _fmt_lines(lines) -> str:
    from .editor.model import _fmt_key, _fmt_value
    if not lines:
        return "lines = []"
    rows = []
    for ln in lines:
        if isinstance(ln, dict):
            rows.append("  {" + ", ".join(f"{_fmt_key(k)} = {_fmt_value(ln[k])}"
                                          for k in _order(ln, _KEYS["line"])) + "},")
        else:
            rows.append(f"  {_fmt_value(ln)},")
    return "lines = [\n" + "\n".join(rows) + "\n]"


_CTRL_RE = re.compile("[\x00-\x08\x0b-\x1f\x7f]")


def _multiline(s: str) -> str:
    """A TOML multi-line basic string holding exactly ``s`` (the newline after the opening quotes is dropped
    by TOML, so the text starts on its own line)."""
    body = s.replace("\\", "\\\\").replace("\r", "\\r")
    body = _CTRL_RE.sub(lambda m: f"\\u{ord(m.group()):04x}", body)
    body = body.replace('"""', '""\\"')
    if body.endswith('"'):
        body = body[:-1] + '\\"'
    return '"""\n' + body + '"""'


def save(path, story: dict) -> "str | None":
    """Write ``story`` to ``path`` in the canonical text. Refuses (``editor.model.SaveRefused``, the file
    untouched) when the text would not read back as ``story``. When the file on disk holds comments, keeps it
    first as ``<name>.bak``; returns the sentence saying so, else None."""
    from . import fsutil
    from .editor import model
    try:
        text = dumps(story)
    except TypeError as e:
        raise model.SaveRefused(f"{Path(path).name} was not saved, and the file on disk is unchanged: {e}") from None
    try:
        back, _ = normalize(tomllib.loads(text))
    except tomllib.TOMLDecodeError as e:
        why = f"the text it would write is not valid TOML ({e})"
    else:
        why = model._first_difference(story, back)
    if why is not None:
        raise model.SaveRefused(f"{Path(path).name} was not saved, and the file on disk is unchanged: written "
                                f"out, it would not read back as the story -- {why}.")
    kept = model.keep_commented_original(path)
    try:
        fsutil.atomic_write_text(path, text, encoding="utf-8", newline="\n")
    except OSError:
        model.drop_unneeded_copy(kept, path)
        raise
    return model.comments_kept_note(path, kept) if kept else None


def empty(title: str) -> dict:
    """A new, empty story (normalized)."""
    story = {"story": {"title": title}}
    story.update({k: [] for k in ARRAYS})
    return story
