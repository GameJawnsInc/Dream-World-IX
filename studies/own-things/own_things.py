"""Can each story of a hub keep its own levels, gear, items and gil on the engine as it is? The script of the test room.

    py studies/own-things/own_things.py             builds the room and puts it into the game, as field 31070

README.md says what to do there, and check.py plays the room without the game. The room itself, its people and its texts are
own_things.field.toml. This file writes what the first three rows of its menu do, and install() puts that in front of each
row's reply.

PUT AWAY, GIVE OUT and COMPARE are the kit's own (ff9mapkit/things.py), the same that a hub with `own_things = true` runs. So
what this room shows in the game holds for the hub. Home is one shelf here, and each story is another. They are none that a
hub uses: a save that has been in this room is not changed for a hub.

What the engine does with each command, and where that stands in its source, is in README.md under "What was read".
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "ff9mapkit"))

from ff9mapkit.config import LANGS, ModLayout, find_game_path                                       # noqa: E402
from ff9mapkit.eb import EbScript, disasm as D, edit, exprasm, opcodes                              # noqa: E402
from ff9mapkit.eb.labelasm import JMP_IFNOT, asm                                                    # noqa: E402
from ff9mapkit.fsutil import atomic_write_bytes                                                     # noqa: E402
from ff9mapkit.things import (AT, BAG_AT, DROP, EXP, FULL, GEAR, HAS, HAS_GIL, HOLD, HP, ITEM, ITEMS,  # noqa: E402
                              LENGTH, LEVEL, LISTED, LISTED_GIL, MP, PAY, PEOPLE, SET_EXP, SET_HP, SET_LEVEL, SET_MP,
                              SHELVES, TAKE_GIL, WEAR, WHO, WHOLE, cell, command, compare, every, give_out, let,
                              person, put_away, when, worn)

TOML = HERE / "own_things.field.toml"
FIELD, NAME, FOLDER = 31070, "OWNTHINGS", "FF9CustomMap"
IN_THE_STORY = "Global.Bit[13300]"                      # the flag `in_the_story` of the room

# ---- the shelves of this room: far behind those that a hub's stories can have
FIRST, STAYS = 8_100_000, 8_100_004                     # and a list of what stays where it is
HOME, STORY, ONE, TWO = range(4)                        # ONE and TWO: the stories that the sixty trips go to
ROUNDS = 30

# ---- the room's own variables; the replies show 50 to 64. WHO, ITEM and AT are the kit's
PIECE, ROUND = "Map.Int16[44]", "Map.Int16[48]"
FOUND = [f"Map.Int16[{n}]" for n in range(50, 60, 2)]   # what is wrong on arrival: gil, levels, gear, items, HP or MP
BEFORE, NOW, FAULTS = (f"Map.Int16[{n}]" for n in (60, 62, 64))
SEEN = [f"Map.Int16[{n}]" for n in range(66, 76, 2)]    # the same five, for the faults that are made on purpose

# A Steam achievement hangs on getting these: Hammer, The Tower, Ultima Weapon, Excalibur and II, Kain's Lance, Rune Claws,
# Tiger Racket, Whale Whisker, Angel Flute, Gastro Fork, Mace of Zeus, the three Genji pieces, the fourth Moonstone. A trip
# leaves them where they are, so that the test can give away none of them. A hub only leaves the Moonstone (things.MOONSTONE).
ACHIEVEMENTS = (0, 14, 15, 28, 30, 39, 50, 56, 63, 69, 78, 84, 109, 146, 189, 229)

# How the story starts: what Freya and Steiner have when Highgale begins (studies/aerie-campaign). Nobody else changes.
START_GIL, START_LEVEL = 2500, 22
START_BAG = {236: 10, 237: 4, 240: 3, 253: 1}           # Potions, Hi-Potions, Phoenix Downs, a Tent
START_GEAR = {4: (33, 139, 103, 178, 255), 3: (18, 139, 103, 178, 255)}


# ---------------------------------------------------------------- small pieces of script
def one_more(var: str) -> bytes:
    return let(var, f"{var} const(1) B_PLUS")


def chance(n: int) -> str:
    """0 up to n - 1. The engine's random number is one byte."""
    return f"B_SYSVAR[0] const({n}) B_REM"


def at(shelf) -> bytes:
    """Whose things the next piece of script is about: the number of a shelf, or a variable with it."""
    return let(AT, f"const4({FIRST}) {f'const({shelf})' if isinstance(shelf, int) else shelf} B_PLUS")


def moves(item: str) -> str:
    """The condition: this item is none of the sixteen."""
    return f"const4({SHELVES + STAYS}) {item} B_VECTOR B_NOT"


def remember_what_stays() -> list:
    return [let(f"const4({SHELVES + STAYS}) B_VECTOR_SIZE", "const(256)"),
            *(let(f"const4({SHELVES + STAYS}) const({i}) B_VECTOR", "const(1)") for i in ACHIEVEMENTS)]


def wear(slot: int, piece: str) -> list:
    """Put this on, unless one of the sixteen would move."""
    return when(f"{moves(piece)} {moves(worn(slot))} B_ANDAND", [command(WEAR, WHO, f"const({slot})", piece)])


def some_item(op: int, how_many: str) -> list:
    """Add or take away some of a random item, but for the sixteen."""
    return [let(ITEM, chance(255)), *when(moves(ITEM), [command(op, ITEM, how_many)])]


# ---------------------------------------------------------------- the trip
def begin() -> list:
    """The first visit to the story. Its shelf starts as a copy of what the player has, with Highgale's start over it."""
    who = [let(person(k, f"const({w})"), value) for w, gear in START_GEAR.items()
           for k, value in {LEVEL: f"const({START_LEVEL})", EXP: f"const({START_LEVEL}) flex(15,1)", HP: f"const({FULL[HP]})",
                            MP: f"const({FULL[MP]})", **{GEAR + s: f"const({item})" for s, item in enumerate(gear)}}.items()]
    return when(f"{WHOLE} B_NOT", [
        *put_away(), let(LISTED_GIL, f"const({START_GIL})"), *every(ITEM, ITEMS, [let(LISTED, "const(0)")]),
        *(let(cell(f"const({BAG_AT + item})"), f"const({n})") for item, n in START_BAG.items()), *who])


def abilities(into: str) -> list:
    """How many support abilities are switched on, over everybody. No command can switch one on."""
    return [let(into, "const(0)"),
            *every(WHO, PEOPLE, every(ITEM, 64, when(f"{WHO} {ITEM} flex(17,2)", [one_more(into)])))]


# ---------------------------------------------------------------- the three rows
def nothing_found(*counts) -> list:
    return [let(c, "const(0)") for c in counts]


def go(to: int, broken: str = "") -> list:
    """One trip, from home into the story or back. The room's own menu turns the flag."""
    return [*remember_what_stays(), *nothing_found(*FOUND), *abilities(BEFORE), at(IN_THE_STORY), *put_away(), at(to),
            *(begin() if to == STORY else []), *give_out(moves=moves, wears=moves, broken=broken),
            *compare(FOUND, moves=moves, wears=moves), *abilities(NOW)]


def shake() -> list:
    """Anything may happen in a story: other levels, up to 90, other gear, things found and used up, gil."""
    pieces = [(1, 112, 34), (2, 88, 21), (3, 148, 41), (4, 192, 32)]     # slot, the first piece for it, how many follow
    return [*every(WHO, PEOPLE, [
                command(SET_LEVEL, WHO, f"{chance(90)} const(1) B_PLUS"),
                command(SET_EXP, WHO, f"{HAS[LEVEL]} flex(15,1) {chance(10)} B_PLUS"),
                command(SET_HP, WHO, "B_SYSVAR[0] const(4) B_MULT"), command(SET_MP, WHO, "B_SYSVAR[0]"),
                *(x for slot, first, n in pieces
                  for x in [let(PIECE, f"{chance(n)} const({first}) B_PLUS"), *wear(slot, PIECE)])]),
            *every(WHO, 40, [*some_item(HOLD, f"{chance(99)} const(1) B_PLUS"), *some_item(DROP, chance(99))]),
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
            *when(HAS_GIL, [command(TAKE_GIL, "const(1)")], [command(PAY, "const(1)")])]


def sixty_trips(broken: str = "") -> list:
    """From where the player is into one of two other stories and back, thirty times, one trip a tick. Then the check of the check."""
    here, there, tick = at(IN_THE_STORY), at(f"{ROUND} const(2) B_REM const({ONE}) B_PLUS"), opcodes.wait(1)

    def arrive() -> list:
        return [*give_out(moves=moves, wears=moves, broken=broken), *compare(FOUND, moves=moves, wears=moves)]
    return [*remember_what_stays(), *nothing_found(*FOUND, *SEEN), *abilities(BEFORE),
            *every(ROUND, ROUNDS, [here, *put_away(), there, *when(f"{WHOLE} B_NOT", put_away()), *arrive(), tick,
                                   *shake(), *put_away(), here, *arrive(), tick]),
            *spoil(), *compare(SEEN, moves=moves, wears=moves), let(FAULTS, "const(0)"),
            *(x for s in SEEN for x in when(s, [one_more(FAULTS)])), *arrive(),
            *(x for story in (ONE, TWO) for x in [at(story), let(LENGTH, "const(0)")]), *abilities(NOW)]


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
    if exprasm.assemble_token(f"const4({SHELVES})") in data:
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
