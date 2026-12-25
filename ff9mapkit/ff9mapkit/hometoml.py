"""What a room says in its field.toml about the journeys of a hub, turned into what the room compiler knows already.

``[journey_menu]`` is the hub's menu. Any room that is in no story can have one, or several (``[[journey_menu]]``)::

    [journey_menu]
    npc      = "Narrator"                 # or zone = [...]; both as on a [[choice]], and so are its window keys
    prompt   = "Kupo! Which journey will you take?"
    stay     = "Stay here, kupo..."       # the last row
    journeys = ["highgale", "village"]    # only these, in this order; without it, every row of the journeys.toml
    original_game = true                  # and a row that starts the original game (:func:`ff9mapkit.home.original_body`)

It becomes a ``[[choice]]``. An author who wants other rows among them writes that ``[[choice]]`` by hand, where a row
``journey = "highgale"`` stands for the story: its text is the story's name unless the row has another, and the pick
begins it, continues it or starts it over (:func:`ff9mapkit.home.pick_body`).

A story's row is written as TWO, of which the game shows one: its name, and its name with the finished mark. That takes
the menu's mask, which has 16 bits; a longer menu goes without the marks.

And the way back: in a room of a story, an exit can say ``"hub"`` or ``"end"`` where a field id goes::

    [[gateway]]     to = "hub"                                    # a door home. It is shut while there is no hub
    [[gateway]]     later = [{ to = "hub" }]                      # ... or only leads there while there is one
    [[choice]]      options = [{ text = "Go home", warp = "hub" }]   # the row is not there without one
    [cutscene]      then_warp = "end"                             # the same, and the story is finished

Every one of them asks the save whether the story was started at the hub (:data:`ff9mapkit.home.AWAY_FLAG`), so a room is
built once, and is right with its hub and without it.

:func:`desugar` runs when a field.toml is loaded, before its flag names are resolved. What is wrong is not raised there:
it is kept for ``build.validate`` (:data:`ERRORS`) and the lint (:data:`NOTES`), which say everything at once. Pure.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from . import home as _home, idsites as _idsites
from .content import choice as _choice, cutscene as _cutscene

MENU = "journey_menu"
ROW = "journey"                      # on a [[choice]] option: the id of a journey
STORY = "_story"                     # ... and what the build reads in its place: the story's number
ORIGINAL = "original_game"           # on an option and on a menu: true = a row for the original game. The build reads STORY = 0
ERRORS, NOTES = "_home_error", "_home_note"
SOURCE = "_written_as"               # on a [[choice]] that was something else in the file: what the author calls it
HUB, END = "hub", "end"              # what an exit's destination can be instead of a field id
WORLDMAP = "worldmap"                # ... and what a door's `to` could be all along
WAY = "_way_home"                    # ... and which of them it was: the hub's id stands in its place then
NO_HUB = "_no_hub"                   # on a door that leads home while there is no hub: it stays shut

#: What a menu hands on to the ``[[choice]]`` it becomes.
_CHOICE_KEYS = ("npc", "zone", "trigger", "bubble", "once", "flag", "requires_flag", "requires_flag_clear", "speaker",
                "tail", "style", "window", "window_pos", "box", "actor", "instant")
#: What a journey's row can have besides: how the story starts is on its card.
_GATE_KEYS = ("requires_flag", "requires_flag_clear", "disabled")


def menus(raw: dict) -> list:
    """The ``[journey_menu]`` tables of a room, written with one bracket or two."""
    found = raw.get(MENU)
    return [found] if isinstance(found, dict) else [m for m in found or [] if isinstance(m, dict)]


def _rows(table, key: str) -> list:
    rows = table.get(key) if isinstance(table, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def _options(ch) -> list:
    return _rows(ch, "options")


def _choices(raw: dict) -> list:
    found = raw.get("choice")
    return found if isinstance(found, list) else []


def offers(raw: dict) -> bool:
    """Whether a room's file offers journeys, as it is written: before :func:`desugar`."""
    return bool(menus(raw)) or any(ROW in o for ch in _choices(raw) for o in _options(ch))


def named(raw: dict) -> list:
    """The ids of the journeys that the menus of a room name one by one, as its file is written."""
    listed = [i for m in menus(raw) if isinstance(m.get("journeys"), list) for i in m["journeys"]]
    return listed + [o[ROW] for ch in _choices(raw) for o in _options(ch) if ROW in o]


def _original(raw: dict) -> bool:
    """Whether a ``[[choice]]`` of a room says ``original_game``, as its file is written."""
    return any(ORIGINAL in o for ch in _choices(raw) for o in _options(ch))


def offers_stories(raw: dict) -> bool:
    """Whether a menu of this (loaded) room has a story on it, or the original game."""
    return any(STORY in o for ch in _choices(raw) for o in _options(ch))


def story_of(option: dict, project):
    """The :class:`ff9mapkit.home.Story` that a row of a (loaded) menu begins, or None."""
    place = project.home if STORY in option else None
    return next((s for s in place.stories if s.number == option[STORY]), None) if place else None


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
    written, exits, bad, notes = menus(raw), ways_home(raw), [], []
    for key in (ROW, ORIGINAL):
        if any(key in o for o in _options(raw.get("ate"))):
            bad.append(f"[ate]: a row can't have `{key}`. The journeys are picked from a [journey_menu] or a [[choice]].")
    if exits or offers(raw) or _original(raw):
        try:
            place, unread = ask(), ""
        except ValueError as e:                          # the journeys.toml says something that can't be
            place, unread = None, str(e)
        if offers(raw) or _original(raw):
            _write_menus(raw, written, place, unread, bad, notes)
        if exits:
            _lead_home(raw, exits, place, unread, bad, notes)
    for key, found in ((ERRORS, bad), (NOTES, notes)):
        if found:
            raw[key] = found


def _write_menus(raw: dict, written: list, place, unread: str, bad: list, notes: list) -> None:
    wrong = (unread or _wrong_room(place)) if offers(raw) else ""
    if wrong:
        bad.append(f"{'[journey_menu]' if written else 'a [[choice]] row with `journey`'}: {wrong}")
        place = None
    elif place is not None and place.story is not None:
        bad.append(f"a [[choice]] row with `{ORIGINAL}`: this room is in the story {place.story.id!r}, and the original game "
                   f"would run as a part of it. Offer it in the hub.")
    for m in written if place else ():
        who = _name(m, written)
        rows = _listed(m, place, who, bad, notes)
        if not rows:                                     # it has said why
            continue
        ch = {k: m[k] for k in _CHOICE_KEYS if k in m}
        if ORIGINAL in m:
            rows.append({ORIGINAL: m[ORIGINAL]})
        ch.update(prompt=m.get("prompt", place.texts["prompt"]),
                  options=[*rows, {"text": m.get("stay", place.texts["stay"])}], **{SOURCE: who})
        if ch.get("trigger") == "walk":                  # it opens again at the next visit, or nobody could come back
            ch.setdefault("once", False)
        raw.setdefault("choice", []).append(ch)
    for c, ch in enumerate(_choices(raw)):
        if any(ROW in o or ORIGINAL in o for o in _options(ch)):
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
        there = {s.id for s in place.stories} | {i for i, _row in place.others}
        every = [i for i in place.menu if i in there]
        missing = ", ".join(map(repr, place.absent))
        if missing and every:
            notes.append(f"{who}: without {missing}, whose campaign is not made yet, or has a campaign.toml that can't be read.")
        elif missing:
            bad.append(f"{who}: no journey can be offered yet. The campaigns of {missing} are not made yet, or have a "
                       f"campaign.toml that can't be read.")
        return [{ROW: i} for i in every]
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
        rows += (_rows_of(o, i, place, who, pairs, bad) if isinstance(o, dict) and ROW in o else
                 _original_row(o, i, place, who, bad) if isinstance(o, dict) and ORIGINAL in o else [o])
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


def _original_row(o: dict, i: int, place, who: str, bad: list) -> list:
    """The row that stands for ``original_game = true``; none in a ``[journey_menu]`` that says false."""
    if not isinstance(o[ORIGINAL], bool):
        bad.append(f"{who}: {ORIGINAL} must be true or false (got {o[ORIGINAL]!r}). What the row says is its `text`, or "
                   f"{ORIGINAL} in the [hub] words of the journeys.toml.")
    extra = sorted(k for k in o if k not in (ORIGINAL, "text", *_GATE_KEYS))
    if extra:
        bad.append(f"{who} option {i}: a row with `{ORIGINAL}` can't also have {', '.join(extra)}. It asks the player, and "
                   f"starts the original game.")
    if o[ORIGINAL] is False:
        return [{k: v for k, v in o.items() if k != ORIGINAL}] if len(o) > 1 else []
    text = o.get("text") or words(place)[ORIGINAL]
    return [{"text": str(text), STORY: 0, **{k: o[k] for k in _GATE_KEYS if k in o}}]


def words(place) -> dict:
    """What the player reads that no author wrote: the hub's (:data:`ff9mapkit.home.WORDS`), in a room without one the kit's."""
    return {**_home.WORDS, **(place.texts if place is not None else {})}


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
        other = next((row for j, row in (place.others if place else ()) if j == sid), None)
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
    rec = story.record
    return [{**row, _choice.WHEN_KEY: _home.says(rec, rec.finished, False)},
            {**row, "text": text + place.texts["finished"], _choice.WHEN_KEY: _home.says(rec, rec.finished)}]


def _no_such(sid, place) -> str:
    if sid in place.absent:
        return f"journey {sid!r} is in the journeys.toml, but its campaign is not made yet, or its campaign.toml can't be read."
    if sid in place.removed:
        return f"journey {sid!r} was taken out of the journeys.toml. Take it out here too, or put it back there."
    known = [s.id for s in place.stories] + [i for i, _row in place.others]
    return f"there is no journey {sid!r} in the journeys.toml. It has {', '.join(map(repr, known))}."


# ---------------------------------------------------------------- the ways home
class Exit(NamedTuple):
    """An exit that leads home, as the file says it."""
    who: str                         # what the author calls it, with what it says
    word: str                        # HUB or END
    kind: str                        # "door", "later", "row", "scene": they can. "ladder", "lift": they can't
    row: dict                        # its table ...
    key: str                         # ... and the keys there: the destination,
    entrance: str                    # and the entrance


def way_home(value) -> str:
    """:data:`HUB` or :data:`END` when that is what the destination of an exit says, in any capitals; else ``""``."""
    word = value.strip().lower() if isinstance(value, str) else ""
    return word if word in (HUB, END) else ""


_PLACES = {HUB: "the hub", END: "the hub, with the story finished", WORLDMAP: "the world map"}


def place_said(value) -> str:
    """The place that the destination of an exit says with a word, for people to read. ``""`` for a field id, and for a
    word that is none of them."""
    return _PLACES.get(value.strip().lower(), "") if isinstance(value, str) else ""


def places_out(raw: dict) -> list:
    """``[(what, place)]``: the ways out of a room that lead to a place without a field id, as its file is written.
    ``what`` is "door", "menu", "scene" or "ladder" as in :class:`ff9mapkit.idsites.Way`, ``place`` as people read it."""
    kinds = {"later": "door", "row": "menu"}
    out = [(kinds.get(e.kind, e.kind), _PLACES[e.word]) for e in ways_home(raw) if e.kind not in _CANT]
    world = {"door": [gw for gw in _rows(raw, "gateway") if place_said(gw.get("to")) == _PLACES[WORLDMAP]],
             "menu": [o for ch in _choices(raw) for o in _options(ch) if WORLDMAP in o] + _rows(raw, "ferry"),
             "ladder": [la for la in _rows(raw, "ladder") if la.get("top_action") == WORLDMAP]}
    out += [(what, _PLACES[WORLDMAP]) for what, rows in world.items() if rows]
    if any(row.get(ORIGINAL) is True for row in (*menus(raw), *(o for ch in _choices(raw) for o in _options(ch)))):
        out.append(("menu", "the original game"))
    return list(dict.fromkeys(out))


def ways_home(raw: dict) -> list:
    """Every :class:`Exit` that leads home, as a room's file is written: before :func:`desugar`."""
    out = []

    def look(who, row, key, kind, entrance="entrance"):
        word = way_home(row.get(key))
        if word:
            out.append(Exit(f'{who} {key} = "{word}"', word, kind, row, key, entrance))

    for i, gw in enumerate(_rows(raw, "gateway")):
        who = f"[[gateway]] {gw['name']!r}" if gw.get("name") else f"[[gateway]] #{i}"
        look(who, gw, "to", "door")
        for j, r in enumerate(_rows(gw, "later")):
            look(f"{who} later #{j}", r, "to", "later")
    for c, ch in enumerate(_choices(raw)):
        for i, o in enumerate(_options(ch)):
            look(f"[[choice]] #{c} option {i}", o, "warp", "row")
    for i, o in enumerate(_options(raw.get("ate"))):
        look(f"[ate] option {i}", o, "warp", "row")
    scenes = [raw["cutscene"]] if isinstance(raw.get("cutscene"), dict) else _rows(raw, "cutscene")
    for k, cs in enumerate(scenes):
        look("[cutscene]" if len(scenes) == 1 else f"[cutscene] #{k}", cs, "then_warp", "scene", "then_entrance")
    for i, la in enumerate(_rows(raw, "ladder")):
        look(f"[[ladder]] #{i}", la, "top_field", "ladder")
    for i, pf in enumerate(_rows(raw, "platform")):
        look(f"[[platform]] #{i}", pf, "warp_to", "lift")
    return out


#: What an exit does while there is nowhere for it to lead.
_UNTIL_THEN = {"door": "the door stays shut", "later": "the door leads where it does without this row",
               "row": "the row is left out of its menu", "scene": "the scene ends in this room"}
_CANT = {"ladder": "a ladder can't be shut, and there may be no hub to go to. Let it end at the top, with a [[gateway]] there.",
         "lift": "a lift can't be shut, and there may be no hub to go to. Let it stop at a floor, with a [[gateway]] there."}


def _lead_home(raw: dict, exits: list, place, unread: str, bad: list, notes: list) -> None:
    """Put the hub's id where the words are, and beside it what the build needs to know. Without a hub to go to, the
    exits do what they do in a story that is installed without its hub."""
    own = raw["field"].get("id") if isinstance(raw.get("field"), dict) else None
    wrong, missing = _no_home(place, unread, own)
    hub = None if wrong or missing else place.hub
    can = [e for e in exits if e.kind not in _CANT]
    if wrong:                                            # it is about the room, so once will do
        bad.append(f"{exits[0].who}: {wrong}")
    elif missing and can:
        until = dict.fromkeys(_UNTIL_THEN[e.kind] for e in can)
        notes.append(f"{', '.join(e.who for e in can)}: {missing} Until then {' and '.join(until)}.")
    for e in exits:
        if e.kind in _CANT:
            bad.append(f"{e.who}: {_CANT[e.kind]}")
            e.row[e.key] = hub or 1                      # nothing is built past that; the other checks need a number
            continue
        at = e.row.get(e.entrance, 0)
        if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at < _home.END_ENTRANCE:
            bad.append(f"{e.who}: {e.entrance} = {at!r} must be 0..{_home.END_ENTRANCE - 1}, the entrance of a "
                       f"[[player.arrival]] row of the hub.")
            at = 0
        if e.kind == "door":
            if e.row.get("ate"):
                bad.append(f"{e.who}: a forced-ATE exit (ate = true) leads to one scene, and can't lead home. Drop one of the two.")
            for r in _rows(e.row, "later"):              # a row that names no entrance takes the door's, as it was
                r.setdefault("entrance", at)
        if hub is None and e.kind == "scene":
            e.row.pop(e.key)
            e.row.pop(e.entrance, None)
            continue
        if hub is None and e.kind == "row":              # its place stays taken: `default` and `cancel` count the rows
            e.row.pop(e.key)
            e.row.pop(e.entrance, None)
            e.row["disabled"] = True
            continue
        e.row[e.key] = hub if hub is not None else own if isinstance(own, int) else 1
        e.row[e.entrance] = at + (_home.END_ENTRANCE if e.word == END else 0)
        if e.kind == "row":
            e.row[_choice.WHEN_KEY] = (_home.AWAY_FLAG, 1)
            continue
        e.row[WAY] = e.word
        if hub is None:
            e.row[NO_HUB] = True
    home_rows = [e.row for e in exits if e.kind == "row"]
    for who, menu in [(f"[[choice]] #{c}", ch) for c, ch in enumerate(_choices(raw))] + [("[ate]", raw.get("ate"))]:
        rows = _options(menu)
        if rows and all(any(o is r for r in home_rows) for o in rows):
            bad.append(f"{who}: every row leads home, so without the hub the menu would be empty. Add a row that stays here.")


def _no_home(place, unread: str, own) -> tuple:
    """Why nothing can lead home from this room (field ``own``): ``(what is wrong, what is not there yet)``, both empty
    when it can."""
    if unread or (place is not None and place.wrong):
        return unread or place.wrong, ""
    if place is not None and place.hub is not None and place.hub == own:
        return "this room is the hub. Whoever is in it is home already.", ""
    if place is not None and place.at_home:
        return (f"this room is one of the hub's, and whoever is in it is home already. For a way to the room that the stories "
                f"lead back to, write its field id: {place.hub}."), ""
    if place is not None and place.plain:
        return (f"journey {place.plain!r} says in the journeys.toml how it starts (`entry`), and the hub keeps no place of "
                f"such a journey. Give its first campaign a [journey] table and take `entry` out of the row. Or write the "
                f"hub's field id here."), ""
    if place is None or place.story is None:
        return "", ("there is no hub to go to yet. No journeys.toml beside this room's campaign, or one or two folders up, "
                    "lists that campaign, or another campaign of its story is not made yet.")
    if place.hub is None:
        return "", "there is no hub to go to yet: the journeys.toml has no [hub] with an id."
    return "", ""


def save_leads_home(sp: dict, place) -> bool:
    """Whether the menu of a ``[[savepoint]]`` has the row that leads home: in every room of a story that has a hub, unless
    the save point (``home = false``) or the file (``[hub] savepoints = false``) says no. It is hidden while the story is
    played without the hub, like every way home."""
    return bool(place is not None and place.story is not None and place.hub is not None and place.savepoints
                and sp.get("home", True) and sp.get("dialogue", True))


def ending_room(raw: dict, place) -> bool:
    """Whether nothing leads out of this (loaded) room but its scenes, and one of them goes home: a room that was made
    for the last scene. Whoever got back in there after it has played would be shut in. So Continue does not lead there
    (:func:`ff9mapkit.home.room_body`), and whoever gets in when none of its scenes can play any more is sent home at
    once (:func:`ff9mapkit.home.shut_in_body`)."""
    if "verbatim_eb" in raw or not any(cs.get(WAY) for cs in _cutscene.blocks(raw.get("cutscene"))):
        return False
    others = (_rows(raw, "gateway_carry") or [gw for gw in _rows(raw, "gateway") if not _never_opens(gw)]
              or [w for w in _idsites.ways(raw) if w.what not in ("scene", "door")]
              or [o for ch in _choices(raw) for o in _options(ch) if WORLDMAP in o]
              or [la for la in _rows(raw, "ladder") if la.get("top_action") == WORLDMAP]
              or [sp for sp in _rows(raw, "savepoint") if save_leads_home(sp, place)])
    return not others


def _never_opens(gw: dict) -> bool:
    """Whether a ``[[gateway]]`` is only there to say that it is closed: ``blocked = true``, and no story state opens it."""
    return gw.get("blocked") is True and not any(
        k in gw for k in ("requires_flag", "requires_flag_clear", "blocked_scenario_min", "blocked_scenario_max", WAY))


def words_home(raw: dict, place) -> set:
    """:data:`HUB`, :data:`END`, both or neither: how the player can get home from a room, as its file is written."""
    return ({e.word for e in ways_home(raw)}
            | {HUB for sp in _rows(raw, "savepoint") if save_leads_home(sp, place)})
