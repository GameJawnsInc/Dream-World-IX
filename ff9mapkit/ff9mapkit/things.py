"""THINGS OF ITS OWN: every story of a hub keeps the levels, gear, items and gil that the player had in it.

A save has one set of those, so the hub trades them (``[hub] own_things = true``). Each story has a SHELF, a saved list of
the engine's (``gScriptVector``, which ``persist = true`` tables use too), and so has what the player had before the first
story. One more list says whose things the player carries. When a pick in the hub's menu leads to a story whose they are not,
the hub puts away what the player has on the shelf that it belongs to, and gives out what lies on the other one.

ONLY THEN. Coming home trades nothing, for a trade costs something: at a lower level the magic stones no longer pay for every
support ability that is on, the engine switches the rest off, and no script command can switch one on again. So the player
has with them in the hub what they had in the story, and nothing is lost by going home and back. A door out of the hub to a
room that is none of its own and in none of the stories gives the player's own things back first (:func:`guard_exits`).

A story STARTS with what a New Game has: :data:`GIL`, :data:`BAG`, and its cast at level 1 in the gear of :data:`GEAR_OF`.
Then its first room gives what the author wrote (``[[on_entry]]``), as it does in a New Game that starts in that room. The
cast is who is in the party then and whoever its rooms name (:func:`ff9mapkit.journey.cast_of`). Everybody else stays as they
are, so that they lose no abilities.

What a save still has one of: learned abilities, the hidden growth from gear at a level-up, trance, status, cards, the
Moonstones in the bag, and the characters (from 12) and items (from 1000) that a mod adds.

HOW IT RUNS. The trade is one function (:func:`trade`) in an entry of its own, which every pick calls: the same shape as the
kit's ``[[numeric_input]]``. The caller says what it wants in :data:`TO` and :data:`CAST`. An entry without a model also keeps
out of Stiltzkin's way: the engine counts certain amounts of gil as sales of his when the script that takes them runs on his
model (``EMinigame.StiltzkinAchievement``).

What the engine does with each command was read in Memoria v2026.11.09 (``studies/own-things/README.md`` says where), and that
folder has the room which tries it in the game. It was right there on 2026-12-25 with what a New Game has, and
on 2026-12-26 with a save from the middle of the game. Pure: numbers in, bytes out.
"""

from __future__ import annotations

import itertools
import zlib
from dataclasses import dataclass, field

from . import flags as _flags
from .content.behavior import _stmt
from .eb import EbScript, edit, exprasm as _exprasm, opcodes
from .eb.labelasm import JMP, JMP_IFNOT, asm, label
from .eb.model import pack_entry

# ---- a shelf: the gil, then nine numbers a person, then how many of each item. SAVES HOLD THIS: never another order.
PEOPLE, SLOTS, ITEMS = 12, 5, 512                       # the eight and Beatrix, Cinna, Marcus, Blank; items and key items
LEVEL, EXP, HP, MP, GEAR = range(5)                     # GEAR and the four after it: weapon, head, wrist, body, the last
FIELDS = GEAR + SLOTS
BAG_AT = 1 + PEOPLE * FIELDS
SIZE = BAG_AT + ITEMS

OWNER = 8_600_000                                       # the list with one number: the shelf of what the player carries
SHELVES = OWNER + 1                                     # home's shelf is this list, a story's the one shelf_of() further on
HOME = 0
MOST_SHELVES = 8_000_000                                # so that a shelf fits into three bytes with a sign
LAST = SHELVES + MOST_SHELVES                           # no table of an author may have a number from OWNER to this one

# ---- the script's own variables: the bytes that a [[qte]] works in while it plays, for the two can't happen at once
_AT, _TO, _CAST, _ITEM, _WHO = (_flags.QTE_SCRATCH_FLOOR // 8 + n for n in (0, 3, 6, 8, 10))
AT, TO = f"Global.Int24[{_AT}]", f"Global.Int24[{_TO}]"         # whose shelf is read and written; whose things are wanted
CAST = f"Global.Int16[{_CAST}]"                                 # not 0: start anew, with these people at level 1 (one bit each)
ITEM, WHO = f"Global.Int16[{_ITEM}]", f"Global.Int16[{_WHO}]"

HOLD, DROP, PAY, TAKE_GIL = 0x48, 0x49, 0xCE, 0xCF      # AddItem, RemoveItem, AddGi, RemoveGi
SET_HP, SET_MP, WEAR, SET_LEVEL, SET_EXP = 0xF1, 0xF2, 0x112, 0x113, 0x114
NOTHING = 255                                           # an empty slot
FULL = {HP: 9999, MP: 999}                              # to these two the engine says: all of it
EVERYBODY = (1 << PEOPLE) - 1

#: Those in the bag stay there: four make a Steam achievement, and AddItem counts one more every time, also for one that only
#: comes back. Taking one off and putting it on counts nothing in the end (``CharacterEquipment.Change``).
MOONSTONE = 229

# ---- what a New Game has: Memoria's own tables (InitialItems.csv, DefaultEquipment.csv; FF9PLAY_DEF_GIL)
GIL = 500
BAG = {236: 7, 237: 2, 238: 2, 240: 2, 247: 2, 249: 1, 253: 1}
GEAR_OF = {0: (1, 112, 88, 149, NOTHING), 1: (70, 112, NOTHING, 149, NOTHING), 2: (57, NOTHING, NOTHING, 150, NOTHING),
           3: (16, 137, NOTHING, 177, NOTHING), 4: (31, 136, 102, 178, NOTHING), 5: (79, *[NOTHING] * 4),
           6: (64, 114, 90, 150, 232), 7: (41, NOTHING, 89, 155, 194), 8: (26, 138, 104, 179, 192),
           9: (0, 112, NOTHING, NOTHING, NOTHING), 10: (16, 112, 88, 149, NOTHING), 11: (16, NOTHING, NOTHING, 150, NOTHING)}

# ---- the entry with the trade, and how it is called
TAG, CALL_LEVEL = 3, 4                                  # as [[numeric_input]] has them
UNSEATED = 249                                          # stands for its place until that is known: no entry is that high


@dataclass(frozen=True)
class Things:
    """What the hub needs to know about the things of one story. ``bag`` and ``gear`` = what its files say in the place of a
    New Game's (:func:`ff9mapkit.journey._things_of`)."""
    shelf: int
    cast: int = EVERYBODY
    bag: "dict | None" = None                           # {item: how many}
    gear: dict = field(default_factory=dict)            # {who: the five pieces}


def shelf_of(story_id: str) -> int:
    """Where the things of the story with this ``id`` lie, 1 or more. By the id and not by its number in the save: a save that
    has been in another hub has that one's things too, and the two must not meet."""
    return zlib.crc32(b"ff9mapkit.things\0" + str(story_id).encode("utf-8")) % MOST_SHELVES + 1


def cast_bits(people) -> int:
    """``{0, 4}`` -> the number that :data:`CAST` holds. A mod's own characters have no place on a shelf."""
    return sum(1 << p for p in {int(p) for p in people} if 0 <= p < PEOPLE)


# ---------------------------------------------------------------- small pieces of script
_count = itertools.count()


def command(op: int, *args) -> bytes:
    """A command whose operands are all computed when it runs."""
    return opcodes.encode(op, *(_exprasm.assemble(f"{a} B_EXPR_END") for a in args), arg_flags=(1 << len(args)) - 1)


def let(var: str, value) -> bytes:
    return _stmt(f"{var} {value} B_LET")


def number(n: int) -> str:
    return f"const({n})" if -0x8000 <= n <= 0x7FFF else f"const4({n})"


def when(condition: str, then, otherwise=()) -> list:
    n = next(_count)
    end = [(JMP, f"end{n}"), label(f"else{n}"), *otherwise, label(f"end{n}")] if otherwise else [label(f"else{n}")]
    return [_stmt(condition), (JMP_IFNOT, f"else{n}"), *then, *end]


def every(var: str, times: int, body) -> list:
    n = next(_count)
    return [let(var, "const(0)"), label(f"again{n}"), _stmt(f"{var} const({times}) B_LT"), (JMP_IFNOT, f"done{n}"),
            *body, let(var, f"{var} const(1) B_PLUS"), (JMP, f"again{n}"), label(f"done{n}")]


# ---------------------------------------------------------------- what the shelves and the player have
SHELF = f"const4({SHELVES}) {AT} B_PLUS"                # the list of AT
LENGTH = f"{SHELF} B_VECTOR_SIZE"
WHOLE = f"{LENGTH} const({SIZE}) B_EQ"                  # a save whose extra file got lost has none
CARRIED = f"const4({OWNER}) const(0) B_VECTOR"          # HOME where nobody has traded yet


def cell(index: str) -> str:
    return f"{SHELF} {index} B_VECTOR"


def person(k: int, who: str = WHO) -> str:
    return cell(f"{who} const({FIELDS}) B_MULT const({1 + k}) B_PLUS")


def worn(slot: int) -> str:
    return f"{WHO} const({slot}) flex(12,2)"


LISTED_GIL, HAS_GIL = cell("const(0)"), "B_SYSVAR[6]"
LISTED, IN_BAG = cell(f"{ITEM} const({BAG_AT}) B_PLUS"), f"{ITEM} B_HAVE_ITEM"
HAS = {LEVEL: f"{WHO} flex(13,1)", EXP: f"{WHO} flex(14,1)", HP: f"{WHO} B_CURHP", MP: f"{WHO} B_CURMP",
       **{GEAR + s: worn(s) for s in range(SLOTS)}}


def moves(item: str) -> str:
    """The condition: this item of the bag is none of those that stay in it."""
    return f"{item} const({MOONSTONE}) B_NE"


def differs(k: int) -> str:
    return f"{person(k)} {HAS[k]} B_NE"


def _slot_differs(slot: int, wears, then) -> list:
    """If what is worn there is not as listed. ``wears`` = a condition that both pieces have to meet."""
    listed = person(GEAR + slot)
    both = when(f"{wears(listed)} {wears(worn(slot))} B_ANDAND", then) if wears else then
    return when(f"{listed} {worn(slot)} B_NE", both)


# ---------------------------------------------------------------- the trade
def put_away() -> list:
    """Write what the player has onto the shelf of AT. It changes nothing else."""
    return [let(LENGTH, f"const({SIZE})"), let(LISTED_GIL, HAS_GIL),
            *every(WHO, PEOPLE, [let(person(k), HAS[k]) for k in range(FIELDS)]),
            *every(ITEM, ITEMS, [let(LISTED, IN_BAG)])]


def give_out(*, moves=moves, wears=None, broken: str = "") -> list:
    """Give the player what lies on the shelf of AT, and nothing at all if that is not whole. It touches only what differs.

    FIRST EVERYTHING GOES THAT IS NOT WANTED, then the rest comes. So the player never has more at a time than one of the two
    sets: two Genji pieces of one story and the third of another would be the whole set to the engine, and an achievement.
    The order matters three times more:

    * a piece of gear goes on before the bag is filled, for it comes out of the bag if there is one;
    * the level before the experience, which can raise a level but not lower one, and HP after both and the gear;
    * the people in the order of their numbers, for healing Beatrix (8) heals Cinna, Marcus and Blank (9 to 11), and the
      HP of Quina, Eiko and Amarant (5 to 7) are written to those three as well until the first three have joined.

    For the test room: ``moves`` = another :func:`moves`, ``wears`` = the same question about a piece of gear, and ``broken``
    leaves one part out."""
    def change(slot: int, piece: str) -> list:
        return _slot_differs(slot, wears, [command(WEAR, WHO, f"const({slot})", piece)])

    def points(k: int, op: int) -> list:
        return when(differs(k), [command(op, WHO, person(k))])
    level, exp = points(LEVEL, SET_LEVEL), points(EXP, SET_EXP)
    parts = {
        "strip": every(WHO, PEOPLE, [x for s in range(SLOTS) for x in change(s, f"const({NOTHING})")]),
        "drop": every(ITEM, ITEMS, when(f"{IN_BAG} {LISTED} B_GT", when(moves(ITEM), [
            command(DROP, ITEM, f"{IN_BAG} {LISTED} B_MINUS")]))),
        "people": every(WHO, PEOPLE, [x for name, part in {
            "gear": [x for s in range(SLOTS) for x in change(s, person(GEAR + s))],
            "level": exp + level if broken == "order" else level + exp,
            "hp": points(HP, SET_HP) + points(MP, SET_MP)}.items() if name != broken for x in part]),
        "items": every(ITEM, ITEMS, when(f"{LISTED} {IN_BAG} B_GT", when(moves(ITEM), [
            command(HOLD, ITEM, f"{LISTED} {IN_BAG} B_MINUS")]))),
        "gil": when(f"{LISTED_GIL} {HAS_GIL} B_GT", [command(PAY, f"{LISTED_GIL} {HAS_GIL} B_MINUS")],
                    when(f"{HAS_GIL} {LISTED_GIL} B_GT", [command(TAKE_GIL, f"{HAS_GIL} {LISTED_GIL} B_MINUS")]))}
    return when(WHOLE, [x for name, part in parts.items() if name != broken for x in part])


def start(stories=()) -> list:
    """Write onto the shelf of AT what a story starts with: a New Game's things for the people of CAST, and everybody else as
    they are. ``stories`` = the :class:`Things` of the hub's stories: some may start with another bag or other gear."""
    def dress(who: int, gear) -> list:
        return [let(person(GEAR + s, f"const({who})"), f"const({piece})") for s, piece in enumerate(gear)]

    def fill(bag: dict) -> list:
        return [let(cell(f"const({BAG_AT + item})"), f"const({n})") for item, n in sorted(bag.items())]
    fresh = {LEVEL: 1, EXP: 0, **FULL}
    own = [x for t in stories if t.bag is not None or t.gear for x in when(f"{AT} {number(t.shelf)} B_EQ", [
        *([] if t.bag is None else fill({**dict.fromkeys(BAG, 0), **t.bag})),
        *(x for who, gear in sorted(t.gear.items()) for x in when(f"{CAST} const({1 << who}) B_AND", dress(who, gear)))])]
    return [*put_away(), let(LISTED_GIL, f"const({GIL})"), *every(ITEM, ITEMS, [let(LISTED, "const(0)")]), *fill(BAG),
            *(x for who, gear in GEAR_OF.items() for x in when(f"{CAST} const({1 << who}) B_AND", [
                *(let(person(k, f"const({who})"), f"const({n})") for k, n in fresh.items()), *dress(who, gear)])), *own]


def trade(stories=()) -> bytes:
    """The one function: from here on the player has the things of TO. With CAST not 0 they start anew. Whoever has them
    already and does not start anew keeps what they have: what lies on the shelf is from the last time they left."""
    return asm([let(AT, CARRIED), *when(f"{AT} {TO} B_NE {CAST} B_OROR", [
        *when(f"{AT} {TO} B_NE", put_away()), let(AT, TO), *when(CAST, start(stories)), *give_out(), *_now(TO)]),
        opcodes.RETURN])


def _now(shelf: str) -> list:
    return [let(f"const4({OWNER}) B_VECTOR_SIZE", "const(1)"), let(CARRIED, shelf)]


def carry_body(shelf: int) -> bytes:
    """What the player has IS this story's: for a New Game that goes straight into it."""
    return b"".join(_now(number(shelf)))


# ---------------------------------------------------------------- the calls
def call(shelf: int, cast: int = 0) -> bytes:
    """Ask for the things of ``shelf``. ``cast`` = :func:`cast_bits` when they start anew. It takes a frame or two."""
    return let(TO, number(shelf)) + let(CAST, f"const({cast})") + opcodes.run_script_sync(CALL_LEVEL, UNSEATED, TAG)


def leave_body() -> bytes:
    """In front of a door out of the hub: the player's own things again, unless they have them."""
    return asm(when(CARRIED, [call(HOME)]))


def _functions(script) -> list:
    return [(e, f) for e, entry in enumerate(script.entries) if not entry.empty for f in entry.funcs]


def guard_exits(data: bytes, inside) -> bytes:
    """:func:`leave_body` in front of every ``Field()`` whose number is not ``inside`` (ranges of field ids: the hub's own
    rooms and those of the stories), and of every ``WorldMap()``. A warp whose number is worked out when it runs is left
    alone: in a hub that is *Continue*, which has traded."""
    def out(ins) -> bool:
        return ins.op == 0xB6 or (ins.op == 0x2B and not ins.arg_is_expr[0]
                                  and not any(lo <= ins.args[0] <= hi for lo, hi in inside))
    piece = leave_body()
    script = EbScript.from_bytes(data)
    for e, f in _functions(script):
        nth = script.entry(e).funcs.index(f)
        for off in reversed([i.off - f.abs_start for i in script.instrs(f) if out(i)]):
            data = edit.insert_in_function(data, e, f.tag, off, piece, func_index=nth)
    return data


def _calls(data: bytes) -> list:
    """Where the place of the trade's entry stands in the script: the third byte behind the opcode of each call."""
    script = EbScript.from_bytes(data)
    return [i.off + 3 for _e, f in _functions(script) for i in script.instrs(f)
            if i.op == 0x14 and list(i.args) == [CALL_LEVEL, UNSEATED, TAG]]


def seat(data: bytes, stories=(), *, reserve_party_band: bool = False) -> bytes:
    """The room's script with the trade in it, and every call aimed at it. Without a call it stays as it is."""
    from .content import object as _object
    if not _calls(data):
        return data
    entry = pack_entry(0, [(0, opcodes.RETURN), (TAG, trade(stories))])
    data, slot = _object.seat_entry(data, entry, reserve_party_band=reserve_party_band)
    out = bytearray(edit.activate_block(data, opcodes.init_code(slot, 0)))
    for at in _calls(bytes(out)):
        out[at] = slot
    return bytes(out)


# ---------------------------------------------------------------- the check, for the test room
def compare(into, *, moves=moves, wears=None) -> list:
    """Read everything again and count in the five variables ``into`` what is not as the shelf of AT says: gil, levels, gear,
    items, HP or MP. Those two count as right when they are full and the shelf says more: an ability that raises them can go
    off on the way."""
    def one_more(var: str) -> bytes:
        return let(var, f"{var} const(1) B_PLUS")

    def short(k: int) -> str:
        most = f"{WHO} {'B_MAXHP' if k == HP else 'B_MAXMP'}"
        return f"{differs(k)} {HAS[k]} {most} B_EQ {person(k)} {most} B_GT B_ANDAND B_NOT B_ANDAND"
    gear = [x for s in range(SLOTS) for x in _slot_differs(s, wears, [one_more(into[2])])]
    return [*when(f"{LISTED_GIL} {HAS_GIL} B_NE", [one_more(into[0])]),
            *every(WHO, PEOPLE, [*when(f"{differs(LEVEL)} {differs(EXP)} B_OROR", [one_more(into[1])]), *gear,
                                 *when(f"{short(HP)} {short(MP)} B_OROR", [one_more(into[4])])]),
            *every(ITEM, ITEMS, when(f"{LISTED} {IN_BAG} B_NE", when(moves(ITEM), [one_more(into[3])])))]
