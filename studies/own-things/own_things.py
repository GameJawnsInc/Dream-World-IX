"""Can each story of a hub keep its own levels, gear, items and gil on the engine as it is? The script of the test room.

    py studies/own-things/own_things.py             builds the room and puts it into the game, as field 31070

README.md says what to do there, and check.py plays the room without the game. The room itself, its people and its texts are
own_things.field.toml. This file writes what the first three rows of its menu do, and install() puts that in front of each
row's reply.

PUT AWAY writes what everybody has into one saved list, the engine's gScriptVector, which `persist = true` tables use too.
TAKE OUT gives out what another list says, and touches only what differs. Home is one such list, and each story is another.
The numbers in the replies come from COMPARE, which reads everything again on arrival.

What the engine does with each command, and where that stands in its source, is in README.md under "What was read".
"""
from __future__ import annotations

import itertools
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "ff9mapkit"))

from ff9mapkit.config import LANGS, ModLayout, find_game_path                                       # noqa: E402
from ff9mapkit.content.behavior import _stmt                                                        # noqa: E402
from ff9mapkit.eb import EbScript, disasm as D, edit, exprasm, opcodes                              # noqa: E402
from ff9mapkit.eb.labelasm import JMP, JMP_IFNOT, asm, label                                        # noqa: E402
from ff9mapkit.fsutil import atomic_write_bytes                                                     # noqa: E402

TOML = HERE / "own_things.field.toml"
FIELD, NAME, FOLDER = 31070, "OWNTHINGS", "FF9CustomMap"
IN_THE_STORY = "Global.Bit[13300]"                      # the flag `in_the_story` of the room

# ---- a list: the gil, then nine numbers a person, then how many of each item
PEOPLE, SLOTS, ITEMS = 12, 5, 512                       # the eight and Beatrix, Cinna, Marcus, Blank; 256 items, 256 key items
LEVEL, EXP, HP, MP, GEAR = range(5)                     # GEAR and the four after it: weapon, head, wrist, body, the last
FIELDS = GEAR + SLOTS
BAG = 1 + PEOPLE * FIELDS
SIZE = BAG + ITEMS
STAYS, FIRST = 8500001, 8500002                         # far from the numbers that the kit gives to its own tables
HOME, STORY, ONE, TWO = range(4)                        # ONE and TWO: the stories that the sixty trips go to
ROUNDS = 30

# ---- the room's own variables; the replies show 50 to 64
WHO, ITEM, PIECE, AT, ROUND = (f"Map.Int16[{n}]" for n in (40, 42, 44, 46, 48))
FOUND = [f"Map.Int16[{n}]" for n in range(50, 60, 2)]   # what is wrong on arrival: gil, levels, gear, items, HP or MP
BEFORE, NOW, FAULTS = (f"Map.Int16[{n}]" for n in (60, 62, 64))
SEEN = [f"Map.Int16[{n}]" for n in range(66, 76, 2)]    # the same five, for the faults that are made on purpose

HOLD, DROP, PAY, TAKE_GIL = 0x48, 0x49, 0xCE, 0xCF      # AddItem, RemoveItem, AddGi, RemoveGi
SET_HP, SET_MP, WEAR, SET_LEVEL, SET_EXP = 0xF1, 0xF2, 0x112, 0x113, 0x114

# A Steam achievement hangs on getting these: Hammer, The Tower, Ultima Weapon, Excalibur and II, Kain's Lance, Rune Claws,
# Tiger Racket, Whale Whisker, Angel Flute, Gastro Fork, Mace of Zeus, the three Genji pieces, the fourth Moonstone. A trip
# leaves them where they are, so that the test can give away none of them. Of the sixteen, only the Moonstone has to stay in
# the real thing: the engine counts one more at every AddItem, and never one less.
ACHIEVEMENTS = (0, 14, 15, 28, 30, 39, 50, 56, 63, 69, 78, 84, 109, 146, 189, 229)

# How the story starts: what Freya and Steiner have when Highgale begins (studies/aerie-campaign). Nobody else changes.
START_GIL, START_LEVEL = 2500, 22
START_BAG = {236: 10, 237: 4, 240: 3, 253: 1}           # Potions, Hi-Potions, Phoenix Downs, a Tent
START_GEAR = {4: (33, 139, 103, 178, 255), 3: (18, 139, 103, 178, 255)}
ALL = {HP: 9999, MP: 999}                               # to these two the engine says: all of it


# ---------------------------------------------------------------- small pieces of script
_count = itertools.count()


def command(op: int, *args) -> bytes:
    """A command whose operands are all computed when it runs."""
    return opcodes.encode(op, *(exprasm.assemble(f"{a} B_EXPR_END") for a in args), arg_flags=(1 << len(args)) - 1)


def let(var: str, value) -> bytes:
    return _stmt(f"{var} {value} B_LET")


def one_more(var: str) -> bytes:
    return let(var, f"{var} const(1) B_PLUS")


def when(condition: str, then, otherwise=()) -> list:
    n = next(_count)
    end = [(JMP, f"end{n}"), label(f"else{n}"), *otherwise, label(f"end{n}")] if otherwise else [label(f"else{n}")]
    return [_stmt(condition), (JMP_IFNOT, f"else{n}"), *then, *end]


def every(var: str, times: int, body) -> list:
    n = next(_count)
    return [let(var, "const(0)"), label(f"again{n}"), _stmt(f"{var} const({times}) B_LT"), (JMP_IFNOT, f"done{n}"),
            *body, one_more(var), (JMP, f"again{n}"), label(f"done{n}")]


def chance(n: int) -> str:
    """0 up to n - 1. The engine's random number is one byte."""
    return f"B_SYSVAR[0] const({n}) B_REM"


# ---------------------------------------------------------------- what the lists and the player have
LIST = f"const4({FIRST}) {AT} B_PLUS"                   # the list of AT
LENGTH = f"{LIST} B_VECTOR_SIZE"
WHOLE = f"{LENGTH} const({SIZE}) B_EQ"


def cell(index: str) -> str:
    return f"{LIST} {index} B_VECTOR"


def person(k: int, who: str = WHO) -> str:
    return cell(f"{who} const({FIELDS}) B_MULT const({1 + k}) B_PLUS")


def worn(slot: int) -> str:
    return f"{WHO} const({slot}) flex(12,2)"


LISTED_GIL, GIL = cell("const(0)"), "B_SYSVAR[6]"
LISTED, IN_BAG = cell(f"{ITEM} const({BAG}) B_PLUS"), f"{ITEM} B_HAVE_ITEM"
HAS = {LEVEL: f"{WHO} flex(13,1)", EXP: f"{WHO} flex(14,1)", HP: f"{WHO} B_CURHP", MP: f"{WHO} B_CURMP",
       **{GEAR + s: worn(s) for s in range(SLOTS)}}
MOST = {HP: f"{WHO} B_MAXHP", MP: f"{WHO} B_MAXMP"}


def stays(item: str) -> str:
    return f"const4({STAYS}) {item} B_VECTOR"


def differs(k: int) -> str:
    return f"{person(k)} {HAS[k]} B_NE"


def to_change(piece: str, slot: int) -> str:
    return f"{piece} {worn(slot)} B_NE {stays(piece)} {stays(worn(slot))} B_OROR B_NOT B_ANDAND"


MOVES = f"{LISTED} {IN_BAG} B_NE {stays(ITEM)} B_NOT B_ANDAND"          # this item is not as listed, and may move


# ---------------------------------------------------------------- the trip
def remember_what_stays() -> list:
    return [let(f"const4({STAYS}) B_VECTOR_SIZE", "const(256)"), *(let(stays(f"const({i})"), "const(1)") for i in ACHIEVEMENTS)]


def put_away() -> list:
    """Write what everybody has into the list of AT. It changes nothing else."""
    return [let(LENGTH, f"const({SIZE})"), let(LISTED_GIL, GIL),
            *every(WHO, PEOPLE, [let(person(k), HAS[k]) for k in range(FIELDS)]),
            *every(ITEM, ITEMS, [let(LISTED, IN_BAG)])]


def wear(slot: int, piece: str) -> list:
    return when(to_change(piece, slot), [command(WEAR, WHO, f"const({slot})", piece)])


def take_out(broken: str = "") -> list:
    """Give out what the list of AT says, and nothing at all if that list is not whole. The order matters three times:

    * gear before the bag, for the piece that comes off goes into it;
    * the level before the experience, which can raise a level but not lower one;
    * the people in the order of their numbers, for healing Beatrix (8) heals Cinna, Marcus and Blank (9 to 11), and the
      HP of Quina, Eiko and Amarant (5 to 7) are written to those three as well until the first three have joined."""
    level, exp = when(differs(LEVEL), [command(SET_LEVEL, WHO, person(LEVEL))]), when(differs(EXP), [command(SET_EXP, WHO, person(EXP))])
    people = {"gear": [x for s in range(SLOTS) for x in wear(s, person(GEAR + s))],
              "level": exp + level if broken == "order" else level + exp,
              "hp": [*when(differs(HP), [command(SET_HP, WHO, person(HP))]), *when(differs(MP), [command(SET_MP, WHO, person(MP))])]}
    parts = {"people": every(WHO, PEOPLE, [x for name, part in people.items() if name != broken for x in part]),
             "items": every(ITEM, ITEMS, when(MOVES, when(f"{LISTED} {IN_BAG} B_GT",
                                                          [command(HOLD, ITEM, f"{LISTED} {IN_BAG} B_MINUS")],
                                                          [command(DROP, ITEM, f"{IN_BAG} {LISTED} B_MINUS")]))),
             "gil": when(f"{LISTED_GIL} {GIL} B_GT", [command(PAY, f"{LISTED_GIL} {GIL} B_MINUS")],
                         [command(TAKE_GIL, f"{GIL} {LISTED_GIL} B_MINUS")])}
    return when(WHOLE, [x for name, part in parts.items() if name != broken for x in part])


def compare(into: list) -> list:
    """Read everything again and count what is not as the list of AT says. HP and MP count as right when they are full and
    the list says more: an ability that raises them can go off on the way."""
    def short(k: int) -> str:
        full = f"{HAS[k]} {MOST[k]} B_EQ {person(k)} {MOST[k]} B_GT B_ANDAND"
        return f"{differs(k)} {full} B_NOT B_ANDAND"

    return [*when(f"{LISTED_GIL} {GIL} B_NE", [one_more(into[0])]),
            *every(WHO, PEOPLE, [*when(f"{differs(LEVEL)} {differs(EXP)} B_OROR", [one_more(into[1])]),
                                 *(x for s in range(SLOTS) for x in when(to_change(person(GEAR + s), s), [one_more(into[2])])),
                                 *when(f"{short(HP)} {short(MP)} B_OROR", [one_more(into[4])])]),
            *every(ITEM, ITEMS, when(MOVES, [one_more(into[3])]))]


def begin() -> list:
    """The first visit to the story. Its list starts as a copy of what the player has, and Highgale's start is written over it."""
    who = [let(person(k, f"const({w})"), value) for w, gear in START_GEAR.items()
           for k, value in {LEVEL: f"const({START_LEVEL})", EXP: f"const({START_LEVEL}) flex(15,1)", HP: f"const({ALL[HP]})",
                            MP: f"const({ALL[MP]})", **{GEAR + s: f"const({item})" for s, item in enumerate(gear)}}.items()]
    return when(f"{WHOLE} B_NOT", [
        *put_away(), let(LISTED_GIL, f"const({START_GIL})"), *every(ITEM, ITEMS, [let(LISTED, "const(0)")]),
        *(let(cell(f"const({BAG + item})"), f"const({n})") for item, n in START_BAG.items()), *who])


def abilities(into: str) -> list:
    """How many support abilities are switched on, over everybody. No command can switch one on."""
    return [let(into, "const(0)"),
            *every(WHO, PEOPLE, every(ITEM, 64, when(f"{WHO} {ITEM} flex(17,2)", [one_more(into)])))]


# ---------------------------------------------------------------- the three rows
def nothing_found(*counts) -> list:
    return [let(c, "const(0)") for c in counts]


def go(to: int, broken: str = "") -> list:
    """One trip, from home into the story or back. The room's own menu turns the flag."""
    return [*remember_what_stays(), *nothing_found(*FOUND), *abilities(BEFORE),
            let(AT, IN_THE_STORY), *put_away(), let(AT, f"const({to})"), *(begin() if to == STORY else []), *take_out(broken),
            *compare(FOUND), *abilities(NOW)]


def shake() -> list:
    """Anything may happen in a story: other levels, up to 90, other gear, things found and used up, gil."""
    pieces = [(1, 112, 34), (2, 88, 21), (3, 148, 41), (4, 192, 32)]     # slot, the first piece for it, how many follow
    return [*every(WHO, PEOPLE, [
                command(SET_LEVEL, WHO, f"{chance(90)} const(1) B_PLUS"),
                command(SET_EXP, WHO, f"{HAS[LEVEL]} flex(15,1) {chance(10)} B_PLUS"),
                command(SET_HP, WHO, "B_SYSVAR[0] const(4) B_MULT"), command(SET_MP, WHO, "B_SYSVAR[0]"),
                *(x for slot, first, n in pieces for x in [let(PIECE, f"{chance(n)} const({first}) B_PLUS"), *wear(slot, PIECE)])]),
            *every(WHO, 40, [let(ITEM, chance(255)), *when(f"{stays(ITEM)} B_NOT", [command(HOLD, ITEM, f"{chance(99)} const(1) B_PLUS")]),
                             let(ITEM, chance(255)), *when(f"{stays(ITEM)} B_NOT", [command(DROP, ITEM, chance(99))])]),
            *every(WHO, 10, [command(HOLD, f"{chance(80)} const(256) B_PLUS", "const(1)"),
                             command(DROP, f"{chance(80)} const(256) B_PLUS", "const(1)")]),
            command(TAKE_GIL, "B_SYSVAR[0] B_SYSVAR[0] B_MULT const(9) B_MULT"),
            command(PAY, "B_SYSVAR[0] B_SYSVAR[0] B_MULT const(90) B_MULT")]


def spoil() -> list:
    """One fault of each kind, for Zidane, the purse and the Potions. A check that does not find all five is blind."""
    potion, down = "const(236)", "{0} const(1) B_MINUS {0} const({1}) B_EQ const(2) B_MULT B_PLUS"      # one less, or one more
    return [let(WHO, "const(0)"), *wear(1, f"const(112) {worn(1)} const(112) B_EQ B_PLUS"),
            command(SET_LEVEL, WHO, down.format(HAS[LEVEL], 1)), command(SET_HP, WHO, down.format(HAS[HP], 0)),
            *when(f"{potion} B_HAVE_ITEM", [command(DROP, potion, "const(1)")], [command(HOLD, potion, "const(1)")]),
            *when(GIL, [command(TAKE_GIL, "const(1)")], [command(PAY, "const(1)")])]


def sixty_trips(broken: str = "") -> list:
    """From where the player is into one of two other stories and back, thirty times, one trip a tick. Then the check of the check."""
    here, there, tick = let(AT, IN_THE_STORY), let(AT, f"{ROUND} const(2) B_REM const({ONE}) B_PLUS"), opcodes.wait(1)
    return [*remember_what_stays(), *nothing_found(*FOUND, *SEEN), *abilities(BEFORE),
            *every(ROUND, ROUNDS, [
                here, *put_away(), there, *when(f"{WHOLE} B_NOT", put_away()), *take_out(broken), *compare(FOUND), tick,
                *shake(), *put_away(), here, *take_out(broken), *compare(FOUND), tick]),
            *spoil(), *compare(SEEN), let(FAULTS, "const(0)"), *(x for s in SEEN for x in when(s, [one_more(FAULTS)])),
            *take_out(broken), *compare(FOUND),
            *(x for story in (ONE, TWO) for x in [let(AT, f"const({story})"), let(LENGTH, "const(0)")]), *abilities(NOW)]


def rows(broken: str = "") -> list:
    return [asm(go(STORY, broken)), asm(go(HOME, broken)), asm(sixty_trips(broken))]


# ---------------------------------------------------------------- into the room
def the_menu(script) -> "tuple[int, dict]":
    """The entry of whoever has the menu, and where in their talk each row's part begins."""
    for number, entry in enumerate(script.entries):
        talk = None if entry.empty else entry.func_by_tag(3)
        body = script.data[talk.abs_start:talk.abs_end] if talk else b""
        code, starts = list(D.iter_code(body, 0, len(body))), {}
        for asks, jumps in zip(code, code[1:]):
            text = D.pretty_expr(body, asks.off + 1)[0].strip("{} ").split() if asks.op == 0x05 else []
            if text[:1] == ["B_SYSVAR[9]"] and jumps.op == JMP_IFNOT:
                starts[int(text[1][len("const("):-1])] = jumps.end
        if starts:
            return number, starts
    raise SystemExit("the room has no menu")


def install(data: bytes, broken: str = "") -> bytes:
    """The room's script with the trips in front of the replies."""
    if exprasm.assemble_token(f"const4({FIRST})") in data:
        raise SystemExit("the trips are in this script already")
    entry, starts = the_menu(EbScript.from_bytes(data))
    for row, piece in reversed(list(enumerate(rows(broken)))):          # from the last one, so that the others stay where they are
        data = edit.insert_in_function(data, entry, 3, starts[row], piece)
    return data


def deploy() -> None:
    done = subprocess.run([sys.executable, str(REPO / "tools" / "deploy_field.py"), str(TOML), "--id", str(FIELD), "--name", NAME,
                           "--text-block", str(FIELD), "--mod-folder", FOLDER])
    if done.returncode:
        raise SystemExit("deploy_field.py did not go through, so nothing was added")
    folder = ModLayout(find_game_path() / FOLDER)
    scripts = [p for p in (folder.eb_path(lang, f"EVT_{NAME}.eb.bytes") for lang in LANGS) if p.exists()]
    if not scripts:
        raise SystemExit(f"no script of {NAME} in {folder.root}")
    new = {p: install(p.read_bytes()) for p in scripts}
    for p, data in new.items():
        atomic_write_bytes(p, data)
    print(f"The trips are in the room's script, in {len(new)} languages. It is field {FIELD}.")
    print(f"To take the room out again: py tools/scroll_out/revert_deploy_{FIELD}.py")


if __name__ == "__main__":
    deploy()
