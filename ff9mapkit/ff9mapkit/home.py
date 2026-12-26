"""The hub as a HOME: one save holds every story of a hub, and the player can go home and come back.

A story is a ``[[journey]]`` row of ``journeys.toml`` that names its campaigns and no ``entry`` (:class:`ff9mapkit.journey.Home`):
how it starts is written in its campaign (:class:`Card`). Leaving one story for another needs a memory of each, so every
story has a RECORD of :data:`RECORD_SIZE` bytes in the save:

====== ============================ ==========================================================================
offset what                         written by
====== ============================ ==========================================================================
0      bit 0 under way, 1 finished  the first room (a start), the hub (an ending)
0      bit 2: finished, for others  the hub, at every visit (:attr:`Record.done`)
1      whose record it is           the first room (a start)
2      the room the player is in    every room of the story, on every entry
4      the entrance they came by    the same
6-9    the party, 255 = nobody      the hub, when the player comes home
10     the ScenarioCounter          the same
12     the last outpost             the same
====== ============================ ==========================================================================

Which record is whose is a number in the story's row of ``journeys.toml`` (``save = 1``), or in a file without such numbers
the place of the row. One byte (:data:`CURRENT_BYTE`) says which story the player is in: its number with bit 7 set, or 0 at
home. ONLY THE HUB SETS IT, and every room of a story looks at it before it does anything. So the same built room is right in
a campaign that is installed without its hub: the byte is 0 there, nothing is recorded, and no door leads to a hub that is not
there.

Another hub counts its stories from 1 as well, and a save may have been in both: they stand in one game, or one took the
place of the other. So a record says whose it is (:func:`mark_of`). A hub reads another one's as a story that nobody has begun,
and leaves it as it is until its own story of that number starts.

Home has a record as well (:data:`HOME`): the party, the beat and the outpost the player set out with, which they get
back when they come home. So a hub may stand anywhere, also in the middle of another game.

Stories never share their flags (:func:`ff9mapkit.journey._flag_windows`), so those stay where they are. What does not
come apart is what the game keeps once per save: levels, items, gil, and who has ever joined. A hub that says so
(``[hub] own_things``) trades levels, gear, items and gil at its menu (:mod:`ff9mapkit.things`). A slice of the real game
runs on the GAME's flags, and those are one set for all: such a story starts from the beginning at every pick
(``resume = false``), with the game's flags as a New Game has them (:data:`GAME_FLAGS`). Nothing else ever clears those.
Somebody who came to the hub out of a normal game would lose it, so there the hub asks first (:func:`pick_body`).

The records lie at the top of the campaign lane, below :data:`ff9mapkit.flags.KIT_STANDING_FLOOR`, home's highest and number
1's next. They are taken only by a file that has such stories; one without any may fill the lane to the top, and one long
real-game campaign does. Where the rows of a file say their numbers, a further story gets any whose record nothing lies in
(:func:`free_numbers`), and moves nobody's. In an older file it takes the place below the others (:func:`floor`).

This module is the record and the script pieces that read and write it. Pure: ids and numbers in, bytes out.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field

from . import flags as _flags, things as _things
from .battle.deathrules import OUTPOST_BYTE
from .content import behavior as _behavior, choice as _choice, event as _event, party as _party, region as _region
from .content import startup as _startup
from .eb import exprasm as _exprasm, opcodes

CURRENT_BYTE = _flags.HOME_CURRENT_BYTE          # which story the player is in: its number + AWAY, or 0 at home
AWAY = 0x80
AWAY_FLAG = CURRENT_BYTE * 8 + 7                 # the same bit as a story flag: "this story was started at the hub"
RECORD_SIZE = _flags.HOME_RECORD_SIZE
MAX_STORIES = (CURRENT_BYTE - _flags.FIRST_SAFE_FLAG // 8) // RECORD_SIZE - 1
ROOM_FOR_STORIES = 12                            # a new room gets no flags where the records of this many stories go, while
#                                                  there are others: a hub that has fewer now can grow that far
NOBODY = 255                                     # an empty place in the party, as a byte

# The way home of a story that has ENDED is an arrival by entrance `this + the author's own`: one number that every kind
# of exit already writes. The hub marks the story finished and puts the author's entrance back before anything reads it.
END_ENTRANCE = 1000

ZIDANE = 0                                       # who a New Game starts with, and a story that names nobody

#: The game's own story flags, all but the two words a start sets itself (the ScenarioCounter and the entrance). They end
#: where the letters between moogles begin: those belong to every moogle of the save, whichever story he stands in.
GAME_FLAGS = (32, _flags.MOGNET_LOCK_LO - 1)


def mark_of(story_id: str) -> int:
    """What a story's record says about whose it is, from the story's ``id`` in ``journeys.toml``: that stays when the story gets
    another name. 1-255; 0 = a record from before there were marks, which counts as its reader's own."""
    return zlib.crc32(str(story_id).encode("utf-8")) % 255 + 1


@dataclass(frozen=True)
class Record:
    """Where one story's record lies in the save. ``number`` = :attr:`ff9mapkit.journey.Journey.number`, from 1; 0 is home's.
    ``mark`` = what it says while it is this story's (:func:`mark_of`)."""
    number: int
    mark: int = 0

    @property
    def base(self) -> int:
        return CURRENT_BYTE - RECORD_SIZE * (self.number + 1)

    @property
    def flags(self) -> range:
        """The story flags that it takes."""
        return range(self.base * 8, (self.base + RECORD_SIZE) * 8)

    @property
    def under_way(self) -> int:
        """Story flag: the story has been started, so there is a place to go back to."""
        return self.base * 8

    @property
    def finished(self) -> int:
        """Story flag: the player has seen its ending. Starting over leaves it set."""
        return self.base * 8 + 1

    @property
    def done(self) -> int:
        """Story flag: ``finished``, as the hub that the player was in last reads it. The flag above may be about another
        hub's story of this number, and whoever reads it has to ask that too (:func:`says`). This one is the answer, so a
        room can wait for it like for any story flag: ``requires_flag = "<id>.finished"``."""
        return self.base * 8 + 2

    @property
    def whose(self) -> int:
        """The byte with the mark of the story that was started last under this number."""
        return self.base + 1

    @property
    def room(self) -> int:
        return self.base + 2

    @property
    def entrance(self) -> int:
        return self.base + 4

    @property
    def party(self) -> int:
        return self.base + 6

    @property
    def beat(self) -> int:
        return self.base + 10

    @property
    def outpost(self) -> int:
        return self.base + 12

    @property
    def here(self) -> int:
        """What :data:`CURRENT_BYTE` holds while the player is in this story."""
        return AWAY | self.number


HOME = Record(0)                                 # who walks through the hub, and the beat and the outpost there


def free_numbers(used) -> list:
    """The numbers of the stories whose record has none of the story flags ``used`` (a set), the lowest first."""
    return [n for n in range(1, MAX_STORIES + 1) if used.isdisjoint(Record(n).flags)]


def floor(stories: int) -> int:
    """The first story flag that the records of the numbers up to ``stories`` take: where the flags end that the campaigns of
    a file get from it."""
    if not stories:
        return _flags.KIT_STANDING_FLOOR
    if stories > MAX_STORIES:
        raise ValueError(f"a hub can keep the place of {MAX_STORIES} stories, and this one has {stories}")
    return Record(stories).base * 8


@dataclass(frozen=True)
class Card:
    """How a story starts, with every name resolved to its number. ``party`` is the WHOLE party, in order."""
    party: tuple = (ZIDANE,)
    scenario: int = 0
    flags: tuple = ()                # ((flag, 0 | 1), ...)
    words: tuple = ()                # ((byte, value), ...)
    used: int = _flags.JOURNEY_START_FLAG        # the story flag that says "this has happened", where no hub starts the
    #                                  story. Without one of its own a card has the one that a visit to a hub sets


@dataclass(frozen=True)
class Story:
    """One story of the hub, as its rooms and the hub's menu need it."""
    number: int
    id: str
    name: str
    entry: int                       # its first room's field id
    entrance: int = 0
    blurb: str = ""
    resume: bool = True              # False: every pick starts it from the beginning
    start_over: bool = True          # the menu offers to begin again
    slice: bool = False              # its rooms are the real game's, whole, and run on the game's own story flags
    rooms: tuple = ()                # its rooms' field ids, as ranges: ((first, last), ...)
    card: Card = Card()
    clears: "Clears | None" = None   # what a start puts back to 0, so that a second one runs like the first
    things: "_things.Things | None" = None       # None = the hub has one set of levels, gear, items and gil for all

    @property
    def record(self) -> Record:
        return Record(self.number, mark_of(self.id))

    def has_room(self, room_id: int) -> bool:
        return any(lo <= room_id <= hi for lo, hi in self.rooms)


@dataclass(frozen=True)
class Clears:
    """What a start puts back: whole ``spans`` of story flags (``(first, last)``, the campaigns' windows), single
    ``bits`` (numbers a room names itself), and the saved ``tables`` its rooms keep (``[[behavior.table]] persist``, by
    id), which fill themselves with their first values again. ``keep`` = numbers in the spans that somebody else owns."""
    spans: tuple = ()
    bits: tuple = ()
    tables: tuple = ()
    keep: tuple = ()

    def all_bits(self) -> list:
        return sorted(({b for lo, hi in self.spans for b in range(lo, hi + 1)} | set(self.bits)) - set(self.keep))


@dataclass(frozen=True)
class Place:
    """What one room's build knows of its story and of the home hub. ``None`` in its stead = there is neither."""
    hub: "int | None"                # the hub's field id; None = there is none
    stories: tuple = ()              # every Story of the hub, as it lists them
    story: "Story | None" = None     # the one this room is in; None for the hub room itself, and for a room of none
    first: bool = False              # the room the story starts in: it applies the card
    alone: "Card | None" = None      # the card of a story that no hub starts, for its first room to apply
    adopt: bool = False              # New Game goes straight into this room, with the hub installed beside it: the story
    #                                  counts as picked there, so the player can go home from it like from any other
    texts: dict = field(default_factory=dict, compare=False)   # the words of the menu and the way home (:data:`WORDS`)
    others: tuple = ()               # the rows of the file that are no stories, for a menu that lists all of them:
    #                                  ((id, the [[choice]] option), ...)
    menu: tuple = ()                 # the ids of all of these, as a menu that lists all of them has them
    absent: tuple = ()               # the ids of the stories whose campaign is not there yet
    removed: tuple = ()              # the ids of the rows that were taken out of the file
    wrong: str = ""                  # why the hub of the file can't be read, so that nothing can be offered here
    plain: str = ""                  # the journey this room is in, when that is no story: the hub's menu sets its whole
    #                                  start, and keeps no place of it
    savepoints: bool = True          # the save points of a story have a row that leads home
    at_home: bool = False            # the room is one of the hub's own, where that is a campaign: whoever gets in is home
    own_things: bool = False         # every story has its own levels, gear, items and gil
    inside: tuple = ()               # the field ids of the hub's rooms and the stories', as ranges: a door from the hub to
    #                                  any other room leads out, and the player's own things have to come along

    def story_named(self, sid) -> "Story | None":
        return next((s for s in self.stories if s.id == sid), None)


# ---------------------------------------------------------------- the pieces
def _set(target: str, *value: str) -> bytes:
    """``target = value`` as one statement; both are tokens of the expression assembler."""
    return bytes([_region.EXPR_OP]) + _exprasm.assemble(" ".join((target, *value, "B_LET", "B_EXPR_END")))


def _member(place: int) -> str:
    """Who is in this place of the party (0-3), as the party commands number people; 65535 = nobody. Memoria's own
    function PARTY_MEMBER (``EBin.cs:377``), in the call form the kit's saved tables use."""
    return f"const({int(place)}) flex(10,1)"


def empty_party() -> bytes:
    """Everybody leaves. Asks each place who is in it, so it needs no list of people and takes the kit's own
    characters too; for an empty place the command finds nobody and does nothing."""
    return b"".join(opcodes.encode(_party.REMOVE_PARTY, _exprasm.assemble(_member(i) + " B_EXPR_END"), arg_flags=1)
                    for i in range(4))


def whole_party(ids) -> bytes:
    """The party is exactly ``ids``, in that order."""
    return empty_party() + b"".join(_party.add_member(i) for i in ids)


def keep_body(rec: Record) -> bytes:
    """Put into the record what the game has only one of: the party, the story beat and the last outpost."""
    return (b"".join(_set(f"Global.Byte[{rec.party + i}]", _member(i)) for i in range(4))
            + _set(f"Global.UInt16[{rec.beat}]", f"Global.UInt16[{_startup.SCENARIO_BYTE}]")
            + _set(f"Global.UInt16[{rec.outpost}]", f"Global.UInt16[{OUTPOST_BYTE}]"))


def give_back_body(rec: Record) -> bytes:
    """The reverse of :func:`keep_body`."""
    out = empty_party()
    for i in range(4):
        who = f"Global.Byte[{rec.party + i}]"
        there = bytes([_region.EXPR_OP]) + _exprasm.assemble(f"{who} const({NOBODY}) B_NE B_EXPR_END")
        out += _region.if_block(there, _set(f"Map.Bit[{_party.PARTY_SCRATCH}]", who, "B_PARTYADD"))
    return (out + _set(f"Global.UInt16[{_startup.SCENARIO_BYTE}]", f"Global.UInt16[{rec.beat}]")
            + _set(f"Global.UInt16[{OUTPOST_BYTE}]", f"Global.UInt16[{rec.outpost}]"))


def clear_body(clears: "Clears | None") -> bytes:
    """Put those back. The story flags two bytes at a time, then one, and bit by bit only where a byte is shared with a
    flag that is not to be touched."""
    bits = set(clears.all_bits()) if clears else set()
    whole = [b for b in sorted({b >> 3 for b in bits}) if all(b * 8 + k in bits for k in range(8))]
    out = b"".join(_behavior.persist_forget(t) for t in (clears.tables if clears else ()))
    taken = set()
    for b in whole:
        if b in taken:
            continue
        if b + 1 in whole:
            out += _region.set_var(_region.GLOB_UINT16, b, 0)
            taken |= {b, b + 1}
        else:
            out += _region.set_var(_region.GLOB_BYTE, b, 0)
            taken.add(b)
    return out + b"".join(_region.set_var(_region.GLOB_BOOL, f, 0) for f in sorted(bits) if f >> 3 not in taken)


def card_body(card: Card) -> bytes:
    return whole_party(card.party) + _startup.startup_body(card.flags, card.scenario, card.words)


def start_body(story: Story) -> bytes:
    """The story from its beginning: what a run before this one left is cleared, then the card. No outpost yet."""
    return (clear_body(story.clears) + _region.set_var(_region.GLOB_UINT16, OUTPOST_BYTE, 0) + card_body(story.card))


def id_ranges(ids) -> tuple:
    """``{5, 6, 7, 9}`` -> ``((5, 7), (9, 9))``."""
    out: list = []
    for i in sorted(set(ids)):
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return tuple((lo, hi) for lo, hi in out)


def _in(rec: Record) -> bytes:
    return _region.cond_cmp(_region.GLOB_BYTE, CURRENT_BYTE, rec.here)


def _says(rec: Record, flag: int) -> str:
    whose = f"Global.Byte[{rec.whose}]"
    return f"Global.Bit[{flag}] {whose} const({rec.mark}) B_EQ {whose} const(0) B_EQ B_OROR B_ANDAND"


def says(rec: Record, flag: int, on: bool = True) -> bytes:
    """The condition: the record is this story's, and ``flag`` of it is set. ``on`` False = the reverse."""
    return bytes([_region.EXPR_OP]) + _exprasm.assemble(_says(rec, flag) + ("" if on else " B_NOT") + " B_EXPR_END")


def _begun(rec: Record) -> bytes:
    """The story has started: its record is its own from here on. One of another hub's story may have been finished."""
    whose = f"Global.Byte[{rec.whose}]"
    other = bytes([_region.EXPR_OP]) + _exprasm.assemble(
        f"{whose} const({rec.mark}) B_NE {whose} const(0) B_NE B_ANDAND B_EXPR_END")
    return (_region.if_block(other, _region.set_var(_region.GLOB_BOOL, rec.finished, 0))
            + _region.set_var(_region.GLOB_BYTE, rec.whose, rec.mark) + _region.set_var(_region.GLOB_BOOL, rec.under_way, 1))


# ---------------------------------------------------------------- a room of a story
def alone_body(place: Place) -> bytes:
    """The very top of Main_Init, in the first room of a story that no hub starts: its card, once per save."""
    return _startup.once_body(card_body(place.alone), place.alone.used) if place.alone is not None else b""


def room_body(place: Place, room_id: int, *, ending: bool = False) -> bytes:
    """The very top of Main_Init, in every room of a hub's story: remember that the player is here. In the first room it
    also starts the story when the hub asks for that, and once per save when the player gets there without the hub: a New
    Game straight into it, so there is nothing yet to clear. A room built at an id that is not the story's (a test slot)
    gets nothing: it would be recorded as the place to come back to.

    ``ending`` = nobody can walk out of this room (:func:`ff9mapkit.hometoml.ending_room`), so it is no place to come back
    to either: the one before it stays. The first room always counts, or a story that is started over would still hold
    the place of the run before."""
    story = place.story
    if story is None or place.hub is None or not story.has_room(room_id):
        return b""
    rec, out = story.record, b""
    if place.first:
        alone, own = card_body(story.card), story.card.used != _flags.JOURNEY_START_FLAG
        if place.adopt:                              # the hub is there, New Game only went past it
            alone = keep_body(HOME) + alone + _region.set_var(_region.GLOB_BYTE, CURRENT_BYTE, rec.here) + _begun(rec)
            if story.things is not None:             # a New Game's are what a start gives anyway
                alone += _things.carry_body(story.things.shelf)
            if own:
                alone += _region.set_var(_region.GLOB_BOOL, _flags.JOURNEY_START_FLAG, 1)
        alone = _startup.once_body(alone, story.card.used)
        out += _region.if_block(_region.cond_not(_region.GLOB_BOOL, _flags.JOURNEY_START_FLAG), alone) if own else alone
    here = b""
    if place.first:
        here += _region.if_block(_region.cond_not(_region.GLOB_BOOL, rec.under_way), start_body(story) + _begun(rec))
    if place.first or not ending:
        here += (_region.set_var(_region.GLOB_UINT16, rec.room, int(room_id))
                 + _set(f"Global.Int16[{rec.entrance}]", f"Global.Int16[{_region.FIELD_ENTRANCE_IDX}]"))
    return out + (_region.if_block(_in(rec), here) if here else b"")


def shut_in_body(place: Place, ways) -> bytes:
    """For a room that nobody can walk out of (:func:`ff9mapkit.hometoml.ending_room`): home at once, when none of its
    scenes can take the player out any more. ``ways`` = for each of those scenes the conditions under which it still can.
    The warp waits a frame, because the engine drops one in a room's first tick (``EventEngine.StartEvents`` doesn't look
    at what ``ProcessEvents`` says)."""
    if not all(ways):                                # one of them plays at every visit
        return b""
    out = opcodes.wait(1) + _event.warp(place.hub, 0)
    for conds in ways:
        out = _region.if_not_block(_region.cond_all(conds), out)
    return _region.if_block(_region.cond_truthy(_region.GLOB_BOOL, AWAY_FLAG), out)


# ---------------------------------------------------------------- the hub
def arrival_body(stories) -> bytes:
    """The very top of the hub's Main_Init: put away the story the player comes from, whichever way they came (a door, a
    save point, its ending, a warp of the debug menu), and be who they were at home. The same goes into every room that
    offers the stories. A save that has been here starts its stories here, so a first room it reaches in another way
    applies no card any more (:func:`room_body`): that way has said how it starts.

    Last, which stories are finished, for everything here and in the stories that waits for that (:attr:`Record.done`). It
    can't change before the next visit: a story ends by coming here."""
    ended = _region.cond_cmp(_region.GLOB_INT16, _region.FIELD_ENTRANCE_IDX, END_ENTRANCE, ">=")
    out = b""
    for s in stories:
        out += _region.if_block(_in(s.record), keep_body(s.record) + _region.if_block(
            ended, _region.set_var(_region.GLOB_BOOL, s.record.finished, 1)))
    entrance = f"Global.Int16[{_region.FIELD_ENTRANCE_IDX}]"
    return (out + _region.if_block(ended, _set(entrance, entrance, f"const({END_ENTRANCE})", "B_MINUS"))
            + _region.if_block(_region.cond_truthy(_region.GLOB_BOOL, AWAY_FLAG),
                               give_back_body(HOME) + _region.set_var(_region.GLOB_BYTE, CURRENT_BYTE, 0))
            + _region.set_var(_region.GLOB_BOOL, _flags.JOURNEY_START_FLAG, 1)
            + b"".join(_set(f"Global.Bit[{s.record.done}]", _says(s.record, s.record.finished)) for s in stories))


def _fade_out() -> bytes:
    return opcodes.fade_filter(*_event.WARP_FADE) + opcodes.wait(25)


def begin_body(story: Story, before: bytes = b"") -> bytes:
    """Go to the story's first room and let it start: the first time, and again. ``before`` = what this room has to do
    whenever the player leaves it."""
    own = story.things
    first = _fade_out() + _things.call(own.shelf, own.cast) if own is not None else b""      # out of sight
    return (before + first + keep_body(HOME) + _region.set_var(_region.GLOB_BOOL, story.record.under_way, 0)
            + _region.set_var(_region.GLOB_BYTE, CURRENT_BYTE, story.record.here)
            + _event.warp(story.entry, story.entrance, fade=own is None))


def _gone(story: Story) -> bytes:
    """The condition: the room in the record is none of the story's (it was taken out, or the ids moved)."""
    room = f"Global.UInt16[{story.record.room}]"
    inside = " ".join(f"{room} const({lo}) B_GE {room} const({hi}) B_LE B_ANDAND" + (" B_OROR" if k else "")
                      for k, (lo, hi) in enumerate(story.rooms))
    return bytes([_region.EXPR_OP]) + _exprasm.assemble(f"{inside} B_NOT B_EXPR_END")


def continue_body(story: Story, before: bytes = b"") -> bytes:
    """Go back to the room the player left, by the entrance they came in by, with the party and the beat of then. A
    room that is not there any more leads to the story's first one: ``Field()`` to it would be a black screen."""
    rec = story.record
    back = _region.if_block(_gone(story), _region.set_var(_region.GLOB_UINT16, rec.room, story.entry)
                            + _region.set_var(_region.GLOB_INT16, rec.entrance, story.entrance)) if story.rooms else b""
    things = _things.call(story.things.shelf) if story.things is not None else b""
    return (before + _fade_out() + things + back + keep_body(HOME) + give_back_body(rec)
            + _region.set_var(_region.GLOB_BYTE, CURRENT_BYTE, rec.here)
            + _set(f"Global.Int16[{_region.FIELD_ENTRANCE_IDX}]", f"Global.Int16[{rec.entrance}]")
            + opcodes.run_sound_code(*_event.WARP_SOUND) + _region.field_to_var(_region.GLOB_UINT16, rec.room))


def ask_body(win: dict, text_id: int, bodies, *, window: int = 1, flags: int = 128, actor=None) -> bytes:
    """A window with rows and what each row does. ``win`` is written like a ``[[choice]]``; its last row does nothing,
    and Cancel picks it."""
    return (_choice.pre_choose(win)[0] + _choice._prompt_window(text_id, window, flags, actor)
            + _choice.switch_on_choice(bodies))


def pick_body(story: Story, windows: dict, text_ids: dict, *, window: int = 1, flags: int = 128, actor=None,
              before: bytes = b"") -> bytes:
    """What the hub's menu does when the player picks ``story``. ``windows`` = :func:`pick_windows` for it, ``text_ids``
    = where each of them landed in the room's text, ``before`` as in :func:`begin_body`. It opens windows of its own, so
    a menu has to dispatch it with :func:`ff9mapkit.content.choice.switch_on_choice`.

    A slice of the real game asks once more in a save that has a normal game in it. The ScenarioCounter tells: it is 0 for
    a New Game that leads to the hub, and whoever comes home from a story has their own again."""
    def ask(name, bodies):
        return ask_body(windows[name], text_ids[name], bodies, window=window, flags=flags, actor=actor)
    begin = begin_body(story, before)
    if "own_game" in windows:
        begin = _region.if_else(_region.cond_truthy(_region.GLOB_UINT16, _startup.SCENARIO_BYTE),
                                ask("own_game", [begin, b""]), begin)
    first_time = ask("begin", [begin, b""]) if "begin" in windows else begin
    if not story.resume:
        return first_time
    again = [ask("again", [begin, b""])] if story.start_over else []
    return _region.if_else(says(story.record, story.record.under_way),
                           ask("continue", [continue_body(story, before), *again, b""]), first_time)


# ---------------------------------------------------------------- the original game
#: Where the original game begins, once its opening film has played: a New Game goes to field 70, which shows the film and
#: leads here by entrance 0. A New Game that leads to a hub has shown it already.
ORIGINAL_ROOM = 50


def original_body(windows: dict, text_ids: dict, *, window: int = 1, flags: int = 128, actor=None, before: bytes = b"",
                  own_things: bool = False) -> bytes:
    """What the hub's menu does when the player picks the original game: ask, for nothing there leads back here, and start it
    as a New Game does: with its story flags clear, at story 0, with Zidane alone. The stories keep their places in the save.
    ``windows`` = :func:`original_windows`, the rest as in :func:`pick_body`. With ``own_things`` everybody also has the levels
    and the gear of a New Game, and the player its bag and its gil. Without them they keep what they have."""
    go = f"Map.Bit[{_party.PARTY_SCRATCH}]"

    def ask(name):
        return ask_body(windows[name], text_ids[name], [_set(go, "const(1)"), b""], window=window, flags=flags, actor=actor)
    things = _things.call(_things.HOME, _things.EVERYBODY) if own_things else b""
    start = (before + _fade_out() + things + clear_body(Clears((GAME_FLAGS,))) + _region.set_var(_region.GLOB_UINT16, OUTPOST_BYTE, 0)
             + _region.set_var(_region.GLOB_BYTE, CURRENT_BYTE, 0) + card_body(Card()) + _event.warp(ORIGINAL_ROOM, 0))
    return (_set(go, "const(0)")
            + _region.if_else(_region.cond_truthy(_region.GLOB_UINT16, _startup.SCENARIO_BYTE), ask("again"), ask("begin"))
            + _region.if_block(_region.cond_truthy(_region.MAP_BOOL, _party.PARTY_SCRATCH), start))


def original_windows(words: dict) -> dict:
    """The windows :func:`original_body` opens, by name: one of the two, the second in a save that has a normal game in it."""
    return {"begin": _window(words["original"], words["begin"], words["not_now"]),
            "again": _window(words["original_again"], words["begin_anyway"], words["not_now"], default=1)}


# ---------------------------------------------------------------- the way home from a save point
def leave_body(place: Place, windows: dict, text_ids: dict, *, before: bytes = b"", **ask) -> bytes:
    """The save point's row: ask, then go home. The hub puts the story away. ``before`` as in :func:`begin_body`."""
    return ask_body(windows["leave"], text_ids["leave"], [before + _event.warp(place.hub, 0, fade=True), b""], **ask)


# ---------------------------------------------------------------- the words
#: Everything the player reads that the author did not write. ``[hub] words`` can replace each one.
WORDS = {
    "prompt": "Kupo! Which journey will you take?",
    "stay": "Stay here, kupo...",
    "begin": "Begin",
    "continue": "Continue",
    "start_over": "Start over",
    "not_now": "Not now",
    "again": "Begin it again from the start?\nYour place in it is lost.\nItems and gil stay with you.",
    "yes": "Yes, start over",
    "no": "No",
    "own_game": "This story is a part of the original game. If you play it in this save, your progress in the original game "
                "is lost.",
    "begin_anyway": "Begin anyway",
    "finished": " (finished)",
    "original_game": "The original game",
    "original": "This starts the original game.\nNothing there leads back here.",
    "original_again": "This starts the original game anew.\nYour progress in it is lost,\nand nothing there leads back here.",
    "home": "Go home",
    "leave": "Go home now? You can come back to this place.",
    "leave_fresh": "Go home now? This story starts from the beginning next time.",
    "leave_yes": "Go home",
    "leave_no": "Stay here",
}
#: ... and what they are instead where every story has its own things.
OWN_WORDS = {"again": "Begin it again from the start?\nYour place in it is lost,\nand everything you have in it."}


def _window(prompt: str, *rows: str, default: int = 0) -> dict:
    return {"prompt": prompt, "options": [{"text": r} for r in rows], **({"default": default} if default else {})}


def pick_windows(story: Story, words: dict) -> dict:
    """The windows :func:`pick_body` opens for ``story``, by name, each written like a ``[[choice]]``."""
    out = {}
    if story.blurb:
        out["begin"] = _window(story.blurb, words["begin"], words["not_now"])
    if story.resume:
        again = [words["start_over"]] if story.start_over else []
        out["continue"] = _window(story.name, words["continue"], *again, words["not_now"])
        if again:
            out["again"] = _window(words["again"], words["yes"], words["no"], default=1)
    if story.slice:
        out["own_game"] = _window(words["own_game"], words["begin_anyway"], words["not_now"], default=1)
    return out


def leave_windows(story: Story, words: dict) -> dict:
    """The window :func:`leave_body` opens."""
    return {"leave": _window(words["leave" if story.resume else "leave_fresh"], words["leave_yes"], words["leave_no"])}
