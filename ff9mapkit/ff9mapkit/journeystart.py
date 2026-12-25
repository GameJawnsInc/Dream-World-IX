"""What picking a journey STAMPS into the save before its warp: the one reader and checker of that starting state.

A ``[[journey]]`` in ``journeys.toml`` can say it in two places, and both mean "when this journey is picked, the save
looks like this"::

    [[journey]]
    set_scenario = 2600                               # the row's own keys (what `story-seed --hub` writes)
    set_flags    = [{ flag = 2647, value = 1 }]
    set_words    = [{ byte = 297, value = 1 }]
    party_add    = ["vivi", "steiner"]
    party_remove = ["garnet"]
    [journey.seed]                                    # the table the Workspace writes
    scenario = 2600
    flags    = [{ flag = "met_vivi", value = 1 }]     # a [[flag]] name or an index, as in a field's [startup]
    party    = ["Zidane", "Vivi"]

WHY ONE MODULE. Two readers parsed this file. gen-hub's kept the row's keys and dropped the table; the assembler's kept
the table and dropped four of the row's keys. So the same file gave a different hub depending on the command, and the
state that was lost was lost without a word. Both routes now read here, and a key nothing reads is reported.

A campaign can say it ITSELF, in its campaign.toml, and then the row only names the campaigns (:class:`Card`)::

    [journey]                                         # the story that starts in this campaign's entry_field
    name     = "Highgale Heights"                     # its row in the hub's menu (default: the campaign's name)
    blurb    = "Two knights and a very old lift."     # shown before it begins
    party    = ["freya", "steiner"]                   # the WHOLE party (default: Zidane alone)
    scenario = 0
    flags    = [{ flag = "lift_down", value = 1 }]
    words    = [{ byte = 1200, value = 5 }]
    resume     = true                                 # the hub remembers where the player left it
    start_over = true                                 # ... and offers to begin it again
    start_flag = 8775                                 # without a hub: remembers that it has started

Pure: no game install, no file access. :mod:`ff9mapkit.hub` and :mod:`ff9mapkit.journey` both import it, so it imports
neither.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from . import flags as _flags
from . import home as _home
from .content import party as _party
from .content import startup as _startup

FLAG_BITS = 2048 * 8                 # gEventGlobal is 2048 bytes: a flag index past it is written nowhere

#: What each value is CALLED where the author wrote it, so a message names a key they can find.
ROW = {"scenario": "set_scenario", "flags": "set_flags", "words": "set_words",
       "party_add": "party_add", "party_remove": "party_remove"}
SEED = {"scenario": "[journey.seed] scenario", "flags": "[journey.seed] flags", "words": "[journey.seed] words",
        "party_add": "[journey.seed] party", "party_remove": "[journey.seed] party"}

CARD = {"scenario": "scenario", "flags": "flags", "words": "words", "party_add": "party", "party_remove": "party"}

#: Every key something reads. A key outside these is a typo or a guess, and it used to vanish.
ROW_KEYS = ("id", "name", "entry", "campaigns", "link", "seed", "tuning", "exits", "entrance", "removed", *ROW.values())
SEED_KEYS = ("scenario", "party", "flags", "inventory", "start_inventory", "equipment")
CARD_KEYS = ("name", "blurb", "party", "scenario", "flags", "words", "resume", "start_over", "start_flag")
#: ... and those of a row with no ``entry``, whose story starts as its campaign's card says.
STORY_KEYS = ("id", "campaigns", "save", "link", "seed", "tuning", "exits", "removed")


@dataclass
class Start:
    """One starting state. ``flags`` = ``[{flag, value}]`` and ``words`` = ``[{byte, value}]``, in write order."""
    scenario: "int | None" = None
    flags: list = field(default_factory=list)
    words: list = field(default_factory=list)
    party_add: list = field(default_factory=list)
    party_remove: list = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return self.scenario is None and not (self.flags or self.words or self.party_add or self.party_remove)


@dataclass
class Card:
    """The ``[journey]`` table of a campaign.toml, as written: how the story that starts there begins. ``start`` has its
    WHOLE party in ``party_add``. ``None`` for ``resume`` = the table does not say."""
    name: str = ""
    blurb: str = ""
    start: Start = field(default_factory=Start)
    resume: "bool | None" = None
    start_over: bool = True
    start_flag: "int | None" = None                  # None = the one that all cards without it share
    unread: list = field(default_factory=list)       # a sentence per key of the table nothing reads


def option(start: Start) -> dict:
    """``start`` (resolved) as the keys of a ``[[choice]]`` option: what the hub room's menu row holds beside its warp.
    A room that applies it with no menu (:func:`ff9mapkit.build._apply_journey_start`) compiles these same keys, so the
    two ways in leave the same save."""
    keys = {"set_scenario": start.scenario, "set_flags": start.flags, "set_words": start.words,
            "party_add": start.party_add, "party_remove": start.party_remove}
    return {k: v for k, v in keys.items() if v not in (None, [])}


# ---------------------------------------------------------------- reading (the types; a wrong one raises ``error``)
def whole(value, what: str, error=ValueError) -> "int | None":
    """``value`` as a whole number, ``None`` staying ``None``. A quoted number is taken, as it always was; a bool, a
    fraction or a word is refused by name (``int()`` takes the first two and crashes on the third)."""
    if value is None or (isinstance(value, int) and not isinstance(value, bool)):
        return value
    if isinstance(value, str) and re.fullmatch(r"\s*[-+]?\d+\s*", value):
        return int(value)
    raise error(f"{what} must be a whole number (got {value!r})")


def _tables(value, what: str, shape: str, error) -> list:
    """A list of tables; one table on its own counts as a list of one."""
    rows = [] if value is None else [value] if isinstance(value, dict) else value
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise error(f"{what} must be a list of {shape} (got {value!r})")
    return [dict(r) for r in rows]


def _names(value, what: str, error) -> list:
    """A list of characters, each a name or an id; one on its own counts as a list of one. An id stays a number."""
    names = [] if value is None else value if isinstance(value, list) else [value]
    for n in names:
        if isinstance(n, bool) or not isinstance(n, (str, int)) or not str(n).strip():
            raise error(f"{what} must be a list of character names or ids (got {n!r})")
    return list(names)


def from_row(row: dict, what: str, error=ValueError) -> Start:
    """The starting state in a ``[[journey]]`` row's own keys."""
    return Start(
        scenario=whole(row.get("set_scenario"), f"{what}: set_scenario", error),
        flags=_tables(row.get("set_flags"), f"{what}: set_flags", "{flag = <index or name>, value = 0|1}", error),
        words=_tables(row.get("set_words"), f"{what}: set_words", "{byte = <0-2046>, value = <0-65535>}", error),
        party_add=_names(row.get("party_add"), f"{what}: party_add", error),
        party_remove=_names(row.get("party_remove"), f"{what}: party_remove", error))


def from_seed(seed: dict, what: str, error=ValueError) -> Start:
    """The starting state in a ``[journey.seed]`` table. Its inventory and equipment are not part of it: those go into
    the mod-wide New Game files, not into a pick (:func:`ff9mapkit.journey.seed_to_field_blocks`)."""
    return Start(
        scenario=whole(seed.get("scenario"), f"{what}: [journey.seed] scenario", error),
        flags=_tables(seed.get("flags"), f"{what}: [journey.seed] flags", "{flag = <index or name>, value = 0|1}",
                      error),
        party_add=_names(seed.get("party"), f"{what}: [journey.seed] party", error))


def read_card(table: dict, what: str, error=ValueError) -> Card:
    """The ``[journey]`` table of a campaign.toml. ``what`` = where it is, for a message."""
    def one(key, kind, called):
        value = table.get(key)
        if value is not None and not isinstance(value, kind):
            raise error(f"{what}: {key} must be {called} (got {value!r})")
        return value
    beat = table.get("scenario")
    try:
        beat = _flags.resolve_scenario(beat) if isinstance(beat, str) else whole(beat, "scenario")
    except ValueError as e:
        raise error(f"{what}: {e}") from None
    again = one("start_over", bool, "true or false")
    return Card(
        name=one("name", str, "text") or "", blurb=one("blurb", str, "text") or "",
        start=Start(scenario=beat,
                    flags=_tables(table.get("flags"), f"{what}: flags", "{flag = <index or name>, value = 0|1}", error),
                    words=_tables(table.get("words"), f"{what}: words", "{byte = <0-2046>, value = <0-65535>}", error),
                    party_add=_names(table.get("party"), f"{what}: party", error)),
        resume=one("resume", bool, "true or false"), start_over=True if again is None else again,
        start_flag=whole(table.get("start_flag"), f"{what}: start_flag", error),
        unread=unread(table, CARD_KEYS, what, other=ROW_KEYS, other_what="on a [[journey]] row"))


def join(row: Start, seed: Start) -> Start:
    """The two as one state. Where both speak, the table wins: its scenario replaces the row's, and its flags are
    written after the row's."""
    add = list(row.party_add)
    add += [n for n in seed.party_add if str(n).strip().lower() not in {str(a).strip().lower() for a in add}]
    return Start(scenario=seed.scenario if seed.scenario is not None else row.scenario,
                 flags=[*row.flags, *seed.flags], words=[*row.words, *seed.words],
                 party_add=add, party_remove=[*row.party_remove, *seed.party_remove])


def unread(table: dict, known, what: str, *, other=(), other_what: str = "") -> list:
    """A sentence for each key of ``table`` that nothing reads, with the key it was probably meant to be.
    ``other`` = the keys of the place next door, for a key written in the wrong one of the two."""
    out = []
    for k in table:
        if k in known:
            continue
        near = difflib.get_close_matches(str(k), known, 1, 0.6)
        over = [] if near else difflib.get_close_matches(str(k), other, 1, 0.6)
        hint = (f" -- did you mean {near[0]!r}?" if near else
                f" -- did you mean {over[0]!r} {other_what}?" if over else "")
        out.append(f"{what}: nothing reads {str(k)!r}, so it has no effect{hint}")
    return out


# ---------------------------------------------------------------- checking (the values; every problem at once)
def resolve(start: Start, *, called=ROW, flag_names=None, custom=None) -> "tuple[Start, list]":
    """``start`` with each flag NAME turned into its index and each custom character's name into its id (the hub room
    has neither table), and a sentence for every value the hub room's own build would refuse. ``called`` = what the
    keys are named where the author wrote them (:data:`ROW` / :data:`SEED`). ``custom`` = a function giving
    ``{lowercased name: id}`` of the ``[[playable]]`` characters in reach; asked only when a name is not a stock one."""
    bad: list = []
    if start.scenario is not None and not (0 <= start.scenario <= _startup.SCENARIO_MAX):
        bad.append(f"{called['scenario']} {start.scenario} out of range (0-{_startup.SCENARIO_MAX})")
    flags = []
    for row in start.flags:
        if "flag" not in row:
            bad.append(f"{called['flags']}: each row is {{flag = <index or name>, value = 0|1}} (got {row!r})")
            continue
        try:
            idx = _flags.resolve(row["flag"], flag_names or {}, sets=True)
        except ValueError as e:
            bad.append(f"{called['flags']}: {e}")
            continue
        value = row.get("value", 1)
        if not 0 <= idx < FLAG_BITS:
            bad.append(f"{called['flags']}: flag {idx} is outside the save's story flags (0-{FLAG_BITS - 1})")
        elif value not in (0, 1):
            bad.append(f"{called['flags']}: flag {row['flag']!r} value must be 0 or 1 (got {value!r})")
        else:
            flags.append({"flag": idx, "value": int(value)})
    words = []
    for row in start.words:
        byte, value = row.get("byte"), row.get("value")
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (byte, value)) \
                or not (0 <= byte <= _startup.WORD_BYTE_MAX and 0 <= value <= _startup.WORD_VALUE_MAX):
            bad.append(f"{called['words']}: each row is {{byte = 0-{_startup.WORD_BYTE_MAX}, "
                       f"value = 0-{_startup.WORD_VALUE_MAX}}} (got {row!r})")
        else:
            words.append({"byte": byte, "value": value})
    party = {"party_add": [], "party_remove": []}
    for key, out in party.items():
        for who in getattr(start, key):
            try:
                _party.resolve_member(who)
            except ValueError as e:
                cid = (custom() if custom else {}).get(str(who).strip().lower())
                if cid is None:
                    bad.append(f"{called[key]}: {e}")
                else:
                    out.append(int(cid))                 # the hub room has no [[playable]] table to look a name up in
            else:
                out.append(who)
    return Start(start.scenario, flags, words, party["party_add"], party["party_remove"]), bad


def resolve_card(card: Card, *, flag_names=None, custom=None) -> "tuple[_home.Card, list]":
    """``card`` as its first room and the hub compile it, and a sentence for every value in it that is wrong."""
    st, bad = resolve(card.start, called=CARD, flag_names=flag_names, custom=custom)
    who = [_party.resolve_member(n) for n in st.party_add]
    if len(who) > 4:
        bad.append(f"party: four people walk together at most (got {len(who)})")
    if len(set(who)) < len(who):
        bad.append("party: it names somebody twice")
    used, lo, end = card.start_flag, _flags.FIRST_SAFE_FLAG, _flags.KIT_STANDING_FLOOR
    if used not in (None, _flags.JOURNEY_START_FLAG) and not lo <= used < end:
        bad.append(f"start_flag: {used} is no story flag of yours. Those are {lo}-{end - 1}")
        used = None
    return _home.Card(party=tuple(who) or (_home.ZIDANE,), scenario=st.scenario or 0,
                      flags=tuple((r["flag"], r["value"]) for r in st.flags),
                      words=tuple((r["byte"], r["value"]) for r in st.words),
                      used=_flags.JOURNEY_START_FLAG if used is None else used), bad


def _people(custom=None) -> dict:
    """``{id: name}`` of everybody. ``custom`` = ``{lowercased name: id}`` of the ``[[playable]]`` characters."""
    return _party.CHAR_OLD_INDEX | {i: n.title() for n, i in (custom or {}).items()}


def people(who, custom=None) -> str:
    """The characters ``who``, names or ids, in a sentence: ``Freya, Steiner and Vivi``."""
    names = _people(custom)
    said = [names.get(i, str(i)) for i in map(_party.resolve_member, who)]
    return " and ".join(filter(None, (", ".join(said[:-1]), *said[-1:])))


def party_after(*parts: Start, custom=None) -> list:
    """Who walks along once each of ``parts`` (RESOLVED) has changed the party in turn, by name for a card (lowercase).
    Zidane at first, as a New Game has it, and four at most, as the game's own command has it."""
    who = [_home.ZIDANE]
    for part in parts:
        out = {_party.resolve_member(n) for n in part.party_remove}
        who = [i for i in who if i not in out]
        for i in (_party.resolve_member(n) for n in part.party_add):
            if i not in who and len(who) < 4:
                who.append(i)
    names = _people(custom)
    return [names[i].lower() if i in names else i for i in who]


def replaced(start: Start, room: Start) -> list:
    """What of ``start`` does not survive the first room: ``room`` is what that room's own ``[startup]`` / ``[party]``
    writes when it loads, which is after the pick. One phrase per value that ends up different (both RESOLVED)."""
    out = []
    if None not in (start.scenario, room.scenario) and start.scenario != room.scenario:
        out.append(f"story {room.scenario}, not {start.scenario}")
    for key, index, what in (("flags", "flag", "flag"), ("words", "byte", "word")):
        theirs = {r[index]: r["value"] for r in getattr(room, key)}
        for at, value in {r[index]: r["value"] for r in getattr(start, key)}.items():
            if theirs.get(at, value) != value:
                out.append(f"{what} {at} = {theirs[at]}, not {value}")
    in_start, in_room = ({k: {_party.resolve_member(n) for n in getattr(x, k)} for k in ("party_add", "party_remove")}
                         for x in (start, room))
    name = _party.CHAR_OLD_INDEX.get
    out += [f"no {name(i, i)} in the party" for i in sorted(in_start["party_add"] & in_room["party_remove"])]
    out += [f"{name(i, i)} in the party" for i in sorted(in_start["party_remove"] & in_room["party_add"])]
    return out


def describe_card(card: Card) -> str:
    """The same line for a card: its party is everybody, so nobody is added or removed."""
    who = "party " + ", ".join(str(n) for n in card.start.party_add) if card.start.party_add else ""
    rest = describe(Start(card.start.scenario, card.start.flags, card.start.words))
    return ", ".join(b for b in (who, rest) if b)


def describe(start: Start) -> str:
    """One line for a person: ``story 2600, 2 flags, 1 word, party +Vivi +Steiner -Garnet``. ``""`` when nothing is
    stamped."""
    def some(n, what):
        return f"{n} {what}{'' if n == 1 else 's'}"
    who = [f"+{n}" for n in start.party_add] + [f"-{n}" for n in start.party_remove]
    bits = [f"story {start.scenario}" if start.scenario is not None else "",
            some(len(start.flags), "flag") if start.flags else "",
            some(len(start.words), "word") if start.words else "",
            "party " + " ".join(who) if who else ""]
    return ", ".join(b for b in bits if b)
