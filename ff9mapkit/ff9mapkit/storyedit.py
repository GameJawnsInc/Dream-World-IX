"""Edits to a story (``storyfile.normalize``'s shape): every change the Screenplay tab's editor makes goes through one
of these (studies/story-editor/PLAN.md, rung 5).

Each edit is small, names its target, and changes the story in place. It refuses (:class:`EditError`) only what
could not be written or is not there: an unknown key, a required value left empty, a line or beat that does not
exist. Everything else -- a speaker outside the cast, an act nobody declared, an empty line -- is the lint's to say,
so an edit never blocks the author half-way through a change. Every edit leaves a story that ``storyfile.dumps``
writes and ``storyfile.parse`` reads back unchanged (``tests/test_storyedit.py`` round-trips each one).

A beat's ``id`` is not editable here: it is the scene's name in every file that points at it (an ``after_scene``,
and later a wired room's ``[[cutscene]]``), so a rename is a change of its own, not a field edit.

Pure: no I/O, no Qt.
"""

from __future__ import annotations

from . import storyfile


class EditError(ValueError):
    """An edit that names something the story does not have, or would leave it unwritable."""


# What the editor may set on each beat, and on each part of a scene or ATE.
BEAT_KEYS = {
    "scene": ("title", "act", "starts", "talk_to", "zone", "after_scene", "requires", "requires_clear", "sets",
              "ambient", "note", "staging", "ending"),
    "ate": ("title", "act", "requires", "requires_clear", "note"),
    "talk": ("act", "room", "where", "requires", "requires_clear", "sets", "note"),
}
PART_KEYS = {"scene": ("label", "room", "cast", "player", "staging"),
             "ate": ("label", "room", "requires", "requires_clear")}
ACT_KEYS = ("title", "note")
# A value these keys cannot be without (storyfile._REQUIRED); the act's id is its name, as a beat's is.
_REQUIRED = {("scene", "title"), ("ate", "title"), ("talk", "room"), ("part", "room"), ("act", "title")}
LIST_KEYS = frozenset({"requires", "requires_clear", "sets", "cast"})
BOOL_KEYS = frozenset({"ambient"})
# The key each way of starting needs (storyfile._check_start): a new start drops the keys of the others.
START_KEY = {"talk": "talk_to", "step": "zone", "press": "zone", "after": "after_scene"}
_START_KEYS = ("talk_to", "zone", "after_scene")

# A line's kinds as the editor offers them: "action" is a ``do`` with no ``say`` (a speaker's move, no words).
LINE_KINDS = ("say", "action", "narration", "blackout", "caption", "direction", "wait")
DEFAULT_WAIT = 30


# --------------------------------------------------------------------------- finding things
def find_beat(story: dict, kind: str, bid) -> dict:
    if kind not in BEAT_KEYS:
        raise EditError(f"{kind} is not a scene, an ATE or a path talk")
    for b in story.get(kind, []):
        if b.get("id") == bid:
            return b
    raise EditError(f"the story has no {_name(kind)} {bid}")


def find_act(story: dict, act_id) -> dict:
    for a in story.get("act", []):
        if a.get("id") == act_id:
            return a
    raise EditError(f"the story has no act {act_id}")


def lines_of(story: dict, kind: str, bid, part=None) -> list:
    """The list a beat's lines live in: a talk's own, or one part's of a scene or ATE (read; never created)."""
    return list(_holder(story, kind, bid, part).get("lines", []))


def _holder(story, kind, bid, part):
    b = find_beat(story, kind, bid)
    if kind == "talk":
        return b
    parts = b.get("part", [])
    if not isinstance(part, int) or not 0 <= part < len(parts):
        raise EditError(f"{_name(kind)} {bid} has no part {part if part is None else part + 1}")
    return parts[part]


def _name(kind) -> str:
    return {"scene": "scene", "ate": "ATE", "talk": "path talk"}.get(kind, kind)


# --------------------------------------------------------------------------- values
def _value(key, value):
    """The value as the file holds it, or None for "take the key away"."""
    if key in LIST_KEYS:
        if isinstance(value, str):
            value = value.split(",")
        items = [str(v).strip() for v in (value or [])]
        return [v for v in items if v] or None
    if key in BOOL_KEYS:
        return True if value else None             # false is the default: no key
    if value is None:
        return None
    text = str(value)
    return text if text.strip() else None


def _set(table, key, value, *, owner) -> None:
    v = _value(key, value)
    if v is None:
        if (owner, key) in _REQUIRED:
            raise EditError(f"a {owner if owner != 'part' else 'part'} needs a {key}")
        table.pop(key, None)
    else:
        table[key] = v


def set_beat(story: dict, kind: str, bid, key: str, value) -> None:
    """Set one of a beat's own keys (``BEAT_KEYS``); an empty value takes the key away. Setting ``starts`` drops
    the start keys that go with the other starts, so the scene never holds two ways in."""
    if key not in BEAT_KEYS.get(kind, ()):
        raise EditError(f"a {_name(kind)} has no {key} the editor sets")
    b = find_beat(story, kind, bid)
    if key == "starts":
        v = _value(key, value)
        if v is not None and v not in storyfile.STARTS:
            raise EditError(f"starts is one of {', '.join(storyfile.STARTS)}")
        for k in _START_KEYS:
            if k != START_KEY.get(v or "entry"):
                b.pop(k, None)
    _set(b, key, value, owner=kind)


def set_part(story: dict, kind: str, bid, part: int, key: str, value) -> None:
    """Set one of a scene's or ATE's part keys (``PART_KEYS``)."""
    if key not in PART_KEYS.get(kind, ()):
        raise EditError(f"a part of a {_name(kind)} has no {key} the editor sets")
    _set(_holder(story, kind, bid, part), key, value, owner="part")


def set_act(story: dict, act_id, key: str, value) -> None:
    if key not in ACT_KEYS:
        raise EditError(f"an act has no {key} the editor sets")
    _set(find_act(story, act_id), key, value, owner="act")


# --------------------------------------------------------------------------- lines
def line_kind(line: dict) -> str:
    """The editor's kind of ``line`` (``LINE_KINDS``)."""
    if "wait" in line:
        return "wait"
    for k in storyfile.TEXT_KINDS:
        if k in line:
            return k
    if "say" not in line and "do" in line:
        return "action"
    return "say"


def line_text(line: dict) -> str:
    """The words a line carries: what is said, the action of an action line, the narration...; a wait's frames."""
    kind = line_kind(line)
    if kind == "wait":
        return str(line.get("wait", ""))
    key = {"say": "say", "action": "do"}.get(kind, kind)
    v = line.get(key)
    return v if isinstance(v, str) else ""


def make_line(kind: str, *, who: str = "", text: str = "", do: str = "", note: str = "") -> dict:
    """A new line of ``kind``. A said line keeps ``do`` (an action with the words); an action line's text IS its
    ``do``. A wait's text is its frames (a whole number; ``DEFAULT_WAIT`` when it is not one)."""
    if kind not in LINE_KINDS:
        raise EditError(f"a line is one of {', '.join(LINE_KINDS)}")
    if kind == "say":
        line = {"who": who}
        if do.strip():
            line["do"] = do
        line["say"] = text
    elif kind == "action":
        line = {"who": who, "do": text or do}
    elif kind == "wait":
        try:
            n = int(str(text).strip())
        except ValueError:
            n = DEFAULT_WAIT
        line = {"wait": n if n > 0 else DEFAULT_WAIT}
    else:
        line = {kind: text}
    if note.strip():
        line["note"] = note
    return line


def convert_line(line: dict, kind: str) -> dict:
    """``line`` as another kind, keeping its words, its speaker where the new kind has one, and its note."""
    old = line_kind(line)
    text = line_text(line)
    do = line.get("do", "") if old == "say" else ""
    if old == "action" and kind == "say":              # the action stays the action; the words start empty
        text, do = "", line_text(line)
    return make_line(kind, who=line.get("who", "") if isinstance(line.get("who"), str) else "",
                     text=text, do=do if isinstance(do, str) else "",
                     note=line.get("note", "") if isinstance(line.get("note"), str) else "")


_UNSET = object()


def edit_line(line: dict, *, who=_UNSET, text=_UNSET, do=_UNSET, note=_UNSET) -> dict:
    """``line`` with one or more of its fields changed and its kind kept: ``text`` is what is said, an action
    line's action, the narration..., or a wait's frames; ``do`` is a said line's action (empty takes it away);
    ``who`` a speaker's name; ``note`` the author's note (empty takes it away). Keys the editor does not know
    stay as they were. Refused: a speaker or action on a line that has neither, a wait that is not a number."""
    kind = line_kind(line)
    new = dict(line)
    if who is not _UNSET:
        if kind not in ("say", "action"):
            raise EditError(f"a {kind} line has no speaker")
        new["who"] = str(who or "")
    if do is not _UNSET:
        if kind != "say":
            raise EditError(f"a {kind} line has no separate action")
        if str(do or "").strip():
            new["do"] = str(do)
        else:
            new.pop("do", None)
    if text is not _UNSET:
        if kind == "wait":
            try:
                n = int(str(text).strip())
            except ValueError:
                raise EditError("a wait is a whole number of frames") from None
            if n <= 0:
                raise EditError("a wait is more than 0 frames")
            new["wait"] = n
        else:
            new[{"say": "say", "action": "do"}.get(kind, kind)] = str(text or "")
    if note is not _UNSET:
        if str(note or "").strip():
            new["note"] = str(note)
        else:
            new.pop("note", None)
    return new


def insert_line(story: dict, kind: str, bid, part, index: int, line: dict) -> int:
    """Put ``line`` in at ``index`` (clamped to the list); returns where it went."""
    h = _holder(story, kind, bid, part)
    lines = h.setdefault("lines", [])
    i = max(0, min(int(index), len(lines)))
    lines.insert(i, dict(line))
    return i


def remove_line(story: dict, kind: str, bid, part, index: int) -> dict:
    lines = _holder(story, kind, bid, part).get("lines", [])
    if not 0 <= index < len(lines):
        raise EditError(f"there is no line {index + 1} there")
    return lines.pop(index)


def replace_line(story: dict, kind: str, bid, part, index: int, line: dict) -> None:
    lines = _holder(story, kind, bid, part).get("lines", [])
    if not 0 <= index < len(lines):
        raise EditError(f"there is no line {index + 1} there")
    lines[index] = dict(line)


def move_line(story: dict, kind: str, bid, part, index: int, to: int) -> int:
    """Move the line at ``index`` to ``to`` (clamped); returns where it went."""
    lines = _holder(story, kind, bid, part).get("lines", [])
    if not 0 <= index < len(lines):
        raise EditError(f"there is no line {index + 1} there")
    j = max(0, min(int(to), len(lines) - 1))
    lines.insert(j, lines.pop(index))
    return j


# --------------------------------------------------------------------------- order
def _group(story, kind, beat):
    """The outline group a beat sits in: a scene's act (None when it names no act the story has); for ATEs and
    talks, their kind. Moving a beat swaps it with its neighbour IN THIS GROUP, which is what the outline shows."""
    if kind != "scene":
        return kind
    acts = {a.get("id") for a in story.get("act", [])}
    return beat.get("act") if beat.get("act") in acts else None


def can_move_beat(story: dict, kind: str, bid, step: int) -> bool:
    b = find_beat(story, kind, bid)
    g = _group(story, kind, b)
    peers = [x for x in story[kind] if _group(story, kind, x) == g]
    j = peers.index(b) + step
    return 0 <= j < len(peers)


def move_beat(story: dict, kind: str, bid, step: int) -> bool:
    """Move a beat past the one ``step`` places along in its outline group (a scene stays in its act; its act
    is a field of its own). It goes just before (or after) that neighbour and every other beat keeps its place
    in the file -- a swap would have carried the neighbour across whatever lay between them. False, and nothing
    moved, at the end of the group."""
    if not can_move_beat(story, kind, bid, step):
        return False
    b = find_beat(story, kind, bid)
    g = _group(story, kind, b)
    peers = [x for x in story[kind] if _group(story, kind, x) == g]
    other = peers[peers.index(b) + step]
    lst = story[kind]
    lst.remove(b)
    j = lst.index(other)
    lst.insert(j if step < 0 else j + 1, b)
    return True


def can_move_act(story: dict, act_id, step: int) -> bool:
    acts = story.get("act", [])
    i = acts.index(find_act(story, act_id)) + step
    return 0 <= i < len(acts)


def move_act(story: dict, act_id, step: int) -> bool:
    """Swap an act with the one ``step`` places along. Its scenes go with it: the outline and the route show
    them under their act, in act order."""
    if not can_move_act(story, act_id, step):
        return False
    acts = story["act"]
    i = acts.index(find_act(story, act_id))
    acts[i], acts[i + step] = acts[i + step], acts[i]
    return True
