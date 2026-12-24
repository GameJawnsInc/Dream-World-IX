"""What a room says in its field.toml about the journeys of a hub, turned into what the room compiler knows already.

``[journey_menu]`` is the hub's menu. Any room that is in no story can have one, or several (``[[journey_menu]]``)::

    [journey_menu]
    npc      = "Narrator"                 # or zone = [...]; both as on a [[choice]], and so are its window keys
    prompt   = "Kupo! Which journey will you take?"
    stay     = "Stay here, kupo..."       # the last row
    journeys = ["highgale", "village"]    # only these, in this order; without it, every row of the journeys.toml

It becomes a ``[[choice]]``. An author who wants other rows among them writes that ``[[choice]]`` by hand, where a row
``journey = "highgale"`` stands for the story: its text is the story's name unless the row has another, and the pick
begins it, continues it or starts it over (:func:`ff9mapkit.home.pick_body`).

A story's row is written as TWO, of which the game shows one: its name, and its name with the finished mark. That takes
the menu's mask, which has 16 bits; a longer menu goes without the marks.

:func:`desugar` runs when a field.toml is loaded, before its flag names are resolved. What is wrong is not raised there:
it is kept for ``build.validate`` (:data:`ERRORS`) and the lint (:data:`NOTES`), which say everything at once. Pure.
"""

from __future__ import annotations

import re

from . import home as _home
from .content import choice as _choice

MENU = "journey_menu"
ROW = "journey"                      # on a [[choice]] option: the id of a journey
STORY = "_story"                     # ... and what the build reads in its place: the story's number
ERRORS, NOTES = "_home_error", "_home_note"
SOURCE = "_written_as"               # on a [[choice]] that was something else in the file: what the author calls it

#: What a menu hands on to the ``[[choice]]`` it becomes.
_CHOICE_KEYS = ("npc", "zone", "trigger", "bubble", "once", "flag", "requires_flag", "requires_flag_clear", "speaker",
                "tail", "style", "window", "window_pos", "box", "actor", "instant")
#: What a journey's row can have besides: how the story starts is on its card.
_GATE_KEYS = ("requires_flag", "requires_flag_clear", "disabled")


def menus(raw: dict) -> list:
    """The ``[journey_menu]`` tables of a room, written with one bracket or two."""
    found = raw.get(MENU)
    return [found] if isinstance(found, dict) else [m for m in found or [] if isinstance(m, dict)]


def _options(ch) -> list:
    rows = ch.get("options") if isinstance(ch, dict) else None
    return [o for o in rows if isinstance(o, dict)] if isinstance(rows, list) else []


def _choices(raw: dict) -> list:
    found = raw.get("choice")
    return found if isinstance(found, list) else []


def asks(raw: dict) -> bool:
    """Whether a room's file says something about journeys, as it is written: before :func:`desugar`."""
    return bool(menus(raw)) or any(ROW in o for ch in _choices(raw) for o in _options(ch))


def offers_stories(raw: dict) -> bool:
    """Whether a menu of this (loaded) room has a story on it."""
    return any(STORY in o for ch in _choices(raw) for o in _options(ch))


def as_written(raw: dict, message: str) -> str:
    """A message about a ``[[choice]]`` that is something else in the file, with that name in it."""
    for c, ch in enumerate(_choices(raw)):
        if isinstance(ch, dict) and SOURCE in ch:
            message = re.sub(rf"\[\[choice\]\] #{c}\b", ch[SOURCE], message)
            message = re.sub(rf"\bchoice #{c}\b", ch[SOURCE], message)
    return message


def desugar(raw: dict, ask) -> None:
    """Rewrite ``raw`` in place. ``ask()`` gives the room's :class:`ff9mapkit.home.Place` or None; that reads other
    files, so it is only asked by a room that says something about journeys."""
    written, bad, notes = menus(raw), [], []
    if any(ROW in o for o in _options(raw.get("ate"))):
        bad.append("[ate]: a row can't have `journey`. The journeys are picked from a [journey_menu] or a [[choice]].")
    if asks(raw):
        _write_menus(raw, written, ask, bad, notes)
    for key, found in ((ERRORS, bad), (NOTES, notes)):
        if found:
            raw[key] = found


def _write_menus(raw: dict, written: list, ask, bad: list, notes: list) -> None:
    try:
        place, wrong = ask(), ""
    except ValueError as e:                              # the journeys.toml says something that can't be
        place, wrong = None, str(e)
    wrong = wrong or _wrong_room(place)
    if wrong:
        bad.append(f"{'[journey_menu]' if written else 'a [[choice]] row with `journey`'}: {wrong}")
        place = None
    for m in written if place else ():
        who = _name(m, written)
        rows = _listed(m, place, who, bad, notes)
        if not rows:                                     # it has said why
            continue
        ch = {k: m[k] for k in _CHOICE_KEYS if k in m}
        ch.update(prompt=m.get("prompt", place.texts["prompt"]),
                  options=[*rows, {"text": m.get("stay", place.texts["stay"])}], **{SOURCE: who})
        if ch.get("trigger") == "walk":                  # it opens again at the next visit, or nobody could come back
            ch.setdefault("once", False)
        raw.setdefault("choice", []).append(ch)
    for c, ch in enumerate(_choices(raw)):
        if any(ROW in o for o in _options(ch)):
            _expand(ch, place, ch.get(SOURCE) or f"[[choice]] #{c}", bad, notes)


def _name(menu: dict, written: list) -> str:
    return "[journey_menu]" if len(written) == 1 else f"[[journey_menu]] #{next(i for i, m in enumerate(written) if m is menu)}"


def _wrong_room(place) -> str:
    """Why this room can not offer journeys, or ``""``."""
    if place is not None and place.wrong:
        return place.wrong
    if place is None or not (place.stories or place.others or place.absent):
        return ("there is no journeys.toml that lists a journey beside this room, or one or two folders up. That file "
                "says which journeys there are.")
    if place.story is not None:
        return (f"this room is in the story {place.story.id!r}. The journeys are picked at home: leave them out here, and "
                f"write [hub] room = \"<this file>\" into the journeys.toml if this is meant to be the hub.")
    if place.stories and place.hub is None:
        return "the journeys.toml has no [hub] with an id, so its stories have no home to come back to."
    return ""


def _listed(menu: dict, place, who: str, bad: list, notes: list) -> list:
    """The rows a menu asks for, as ``journey = "<id>"``; none when that is wrong, which is then said."""
    ids = menu.get("journeys")
    if ids is None:
        every = sorted([(s.number, s.id) for s in place.stories] + [(n, i) for n, i, _row in place.others])
        missing = ", ".join(map(repr, place.absent))
        if missing and every:
            notes.append(f"{who}: without {missing}, whose campaign is not made yet, or has a campaign.toml that can't be read.")
        elif missing:
            bad.append(f"{who}: no journey can be offered yet. The campaigns of {missing} are not made yet, or have a "
                       f"campaign.toml that can't be read.")
        return [{ROW: i} for _n, i in every]
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        bad.append(f"{who}: journeys must be a list of ids from the journeys.toml, e.g. [\"highgale\"]")
        return []
    return [{ROW: i} for i in ids]


def _expand(ch: dict, place, who: str, bad: list, notes: list) -> None:
    """Put what the build reads in the place of every ``journey`` row of one ``[[choice]]``."""
    options = ch["options"]
    pairs = len(options) + sum(1 for o in _options(ch) if place and place.story_named(o.get(ROW))) <= _choice.MASK_ROWS
    rows, at = [], []                                    # at[i] = where the author's row i went
    for i, o in enumerate(options):
        at.append(len(rows))
        rows += _rows_of(o, i, place, who, pairs, bad) if isinstance(o, dict) and ROW in o else [o]
    if isinstance(ch.get("cancel"), int) and 0 <= ch["cancel"] < len(at):
        ch["cancel"] = at[ch["cancel"]]
    if ch.get("default"):
        bad.append(f"{who}: default = {ch['default']!r} can't be kept in a menu with journeys, where a row can be missing "
                   f"above it. The cursor starts on the first row.")
    if not pairs:
        notes.append(f"{who}: with more than {_choice.MASK_ROWS} rows a menu can't leave any out, and the finished mark is "
                     f"a second row of each story. So this one doesn't show which stories are finished. Split it: two "
                     f"[[journey_menu]] with a `journeys` list each.")
    ch["options"] = rows


def _rows_of(o: dict, i: int, place, who: str, pairs: bool, bad: list) -> list:
    """The row, or the two, that stand for ``journey = "<id>"``. A wrong one is left as a row that does nothing, so that
    the rest of the menu is still checked as it will be."""
    extra = sorted(k for k in o if k not in (ROW, "text", *_GATE_KEYS))
    if extra:
        bad.append(f"{who} option {i}: a row with `journey` can't also have {', '.join(extra)}. How the story starts is in "
                   f"the [journey] table of its campaign.")
    gate = {k: o[k] for k in _GATE_KEYS if k in o}
    sid = o[ROW]
    story = place.story_named(sid) if place else None
    if story is None:
        other = next((row for _n, j, row in (place.others if place else ()) if j == sid), None)
        if other is not None:
            return [{**other, **({"text": o["text"]} if "text" in o else {}), **gate}]
        if place is not None:
            bad.append(f"{who} option {i}: " + _no_such(sid, place))
        return [{"text": o.get("text") or str(sid), **gate}]
    if not story.entry:
        bad.append(f"{who} option {i}: journey {sid!r} has no first room: the entry_field of its campaign names none of "
                   f"the rooms there.")
    text = str(o.get("text") or story.name)
    row = {"text": text, STORY: story.number, **gate}
    if not pairs:
        return [row]
    done = story.record.finished
    return [{**row, _choice.WHEN_KEY: (done, 0)},
            {**row, "text": text + place.texts["finished"], _choice.WHEN_KEY: (done, 1)}]


def _no_such(sid, place) -> str:
    if sid in place.absent:
        return f"journey {sid!r} is in the journeys.toml, but its campaign is not made yet, or its campaign.toml can't be read."
    known = [s.id for s in place.stories] + [i for _n, i, _row in place.others]
    return f"there is no journey {sid!r} in the journeys.toml. It has {', '.join(map(repr, known))}."
