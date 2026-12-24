"""Can each story of a hub keep its own levels, gear, items and gil without an engine patch? A sketch of the script.

    python studies/journey-hub-review/probes/own_things_probe.py

NOT kit code, and nobody has run it in the game. PUT AWAY writes what everybody has into one saved list per story (the
engine's vectors, which `persist = true` tables use too). TAKE OUT takes everything away and gives out what the list of
the next story says; without a whole list it changes nothing. An interpreter with the engine's rules, as they are read
in Memoria v2026.11.09 (EBin.cs, EventEngine.DoEventCode.cs, ff9item.2.cs, CharacterEquipment.cs), plays both on random
saves, over trips between home and three stories. Then three broken versions show that the comparison would notice.

Not kept: which abilities are learned and switched on, the hidden stat growth from gear, the order of the bag, trance,
cards. Left out of the sketch: the characters and items that the kit adds (character ids from 12, item ids from 1000).
The exit code is 0 when every list came back whole and all three breaks were noticed.
"""
from __future__ import annotations

import random
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ff9mapkit"))

from ff9mapkit import home                                                                           # noqa: E402
from ff9mapkit.content.behavior import _stmt, asm, label                                             # noqa: E402
from ff9mapkit.eb import disasm as D, exprasm, opcodes                                               # noqa: E402
from tests._ebengine import _ARITH, _wrap26                                                          # noqa: E402

PEOPLE = 12                                  # the eight, and Cinna, Marcus, Blank, Beatrix
ITEMS = 512                                  # items 0-255, key items 256-511
FIELDS = 9                                   # of a person: level, experience, HP, MP, five pieces of gear
SIZE = 1 + PEOPLE * FIELDS + ITEMS           # a list: the gil, the people, the bag
FIRST_LIST = 27000                           # made up here: the kit would have to reserve numbers for these lists
WHO, ITEM = "Map.Int16[42]", "Map.Int16[40]"
LIST = f"const({FIRST_LIST}) Global.Byte[{home.CURRENT_BYTE}] const({home.AWAY - 1}) B_AND B_PLUS"   # the story we are in
JMP, JMP_IFNOT = 0x01, 0x02
GEAR, LEVEL, EXP, HP, MP, ADD, REMOVE, ADD_GIL, REMOVE_GIL = 0x112, 0x113, 0x114, 0xF1, 0xF2, 0x48, 0x49, 0xCE, 0xCF
NOTHING, ALL_GIL = 255, 9999999


# ---------------------------------------------------------------- the script
def cell(index: str) -> str:
    return f"{LIST} {index} B_VECTOR"


def person(k: int) -> str:
    return cell(f"{WHO} const({FIELDS}) B_MULT const({1 + k}) B_PLUS")


COUNT = cell(f"{ITEM} const({1 + PEOPLE * FIELDS}) B_PLUS")


def command(op: int, *args: str) -> bytes:
    return opcodes.encode(op, *(exprasm.assemble(a + " B_EXPR_END") for a in args), arg_flags=(1 << len(args)) - 1)


def loop(name: str, var: str, n: int, *body) -> list:
    return [_stmt(f"{var} const(0) B_LET"), label(name), _stmt(f"{var} const({n}) B_LT"), (JMP_IFNOT, name + "_end"),
            *body, _stmt(f"{var} {var} const(1) B_PLUS B_LET"), (JMP, name), label(name + "_end")]


def put_away() -> bytes:
    """Write down what everybody has. It changes nothing else."""
    has = [f"{WHO} flex(13,1)", f"{WHO} flex(14,1)", f"{WHO} B_CURHP", f"{WHO} B_CURMP",
           *(f"{WHO} const({slot}) flex(12,2)" for slot in range(5))]
    return asm([_stmt(f"{LIST} B_VECTOR_SIZE const(0) B_LET"), _stmt(f"{LIST} B_VECTOR_SIZE const({SIZE}) B_LET"),
                _stmt(f"{cell('const(0)')} B_SYSVAR[6] B_LET"),
                *loop("people", WHO, PEOPLE, *(_stmt(f"{person(k)} {what} B_LET") for k, what in enumerate(has))),
                *loop("bag", ITEM, ITEMS, _stmt(f"{COUNT} {ITEM} B_HAVE_ITEM B_LET"))])


def take_out(broken: str = "") -> bytes:
    """All gear off, the bag and the purse empty, then what the list says. The order matters twice: gear that is taken off
    goes into the bag, so it comes off before the bag is emptied; and setting a level sets the experience."""
    undress = loop("undress", WHO, PEOPLE, *(command(GEAR, WHO, f"const({s})", f"const({NOTHING})") for s in range(5)))
    empty = loop("empty", ITEM, ITEMS, _stmt(f"{ITEM} B_HAVE_ITEM"), (JMP_IFNOT, "none"),
                 command(REMOVE, ITEM, "const(99)"), label("none"))
    grow = [command(LEVEL, WHO, person(0)), command(EXP, WHO, person(1))]
    return asm([_stmt(f"{LIST} B_VECTOR_SIZE const({SIZE}) B_EQ"), (JMP_IFNOT, "lost"),
                *([] if broken == "the gear stays on" else undress),
                *([] if broken == "the bag is not emptied" else empty),
                opcodes.encode(REMOVE_GIL, ALL_GIL),
                *loop("dress", WHO, PEOPLE, *(command(GEAR, WHO, f"const({s})", person(4 + s)) for s in range(5)),
                      *(reversed(grow) if broken == "the experience comes before the level" else grow),
                      command(HP, WHO, person(2)), command(MP, WHO, person(3))),
                *loop("fill", ITEM, ITEMS, _stmt(COUNT), (JMP_IFNOT, "no"), command(ADD, ITEM, COUNT), label("no")),
                command(ADD_GIL, cell("const(0)")), label("lost")])


# ---------------------------------------------------------------- the engine
TABLE = [0, *(int(16 * n ** 2.6) for n in range(1, 99))]     # experience for each level: only that it rises matters


@lru_cache(None)
def decoded(body: bytes) -> dict:
    """``{offset: (opcode, end, jump target, operands)}``; an operand is a number, or the tokens of its expression."""
    out = {}
    for ins in D.iter_code(body, 0, len(body)):
        pos, args = ins.off + (3 if ins.op >= 0x100 else 2), []
        if ins.op == 0x05:
            args = [D.pretty_expr(body, ins.off + 1)[0].strip("{} ").split()]
        elif ins.op not in (JMP, JMP_IFNOT):
            for i, (arg, computed) in enumerate(zip(ins.args, ins.arg_is_expr)):
                text, after = D.pretty_expr(body, pos) if computed else ("", pos + D.argsize(ins.op, i))
                args.append(text.strip("{} ").split() if computed else arg)
                pos = after
        out[ins.off] = ins.op, ins.end, D.jump_target(ins), args
    return out


@lru_cache(None)
def number(token: str) -> "int | None":
    m = re.fullmatch(r"const4?\((-?\d+)\)", token)
    return int(m[1]) if m else None


class Save:
    def __init__(self):
        self.lists, self.map, self.at, self.lines, self.grew = {}, {}, 0, 0, False
        self.gil, self.bag, self.who = 0, {}, {}

    def things(self):
        return self.gil, {i: n for i, n in self.bag.items() if n}, {w: dict(p, gear=[*p["gear"]]) for w, p in self.who.items()}

    # -- the commands
    def add(self, item, n):
        have = self.bag.get(item, 0)
        if item != NOTHING and n > 0:                                      # 99 of a thing, and one of a key item
            self.bag[item] = 1 if item > NOTHING else have + min(n, 99 - have)

    def remove(self, item, n):
        self.bag[item] = 0 if item > NOTHING else max(0, self.bag.get(item, 0) - n)

    def wear(self, who, slot, item):
        gear = self.who[who]["gear"]
        if gear[slot] != item:                                             # the old piece goes into the bag
            self.add(gear[slot], 1)
            self.remove(item, 1)
            gear[slot] = item

    def set_exp(self, who, n):
        p = self.who[who]
        p["exp"] = n
        while p["level"] < 99 and n >= TABLE[p["level"]]:                  # it can raise a level, never lower one
            p["level"], self.grew = p["level"] + 1, True

    def do(self, op, a):
        if op == GEAR:
            self.wear(*a)
        elif op == LEVEL:
            self.who[a[0]].update(level=a[1], exp=TABLE[a[1] - 1])
        elif op == EXP:
            self.set_exp(*a)
        elif op in (HP, MP):
            self.who[a[0]]["hp" if op == HP else "mp"] = a[1]
        elif op in (ADD, REMOVE):
            (self.add if op == ADD else self.remove)(*a)
        else:
            self.gil = min(ALL_GIL, self.gil + a[0]) if op == ADD_GIL else max(0, self.gil - a[0])

    # -- the variables and the lists
    def read(self, x):
        if isinstance(x, int):
            return x
        kind, name, *at = x
        if kind == "var":
            return self.at if name.startswith("Global") else self.map.get(name, 0)
        cells = self.lists.get(name, [])
        return len(cells) if kind == "size" else cells[at[0]] if 0 <= at[0] < len(cells) else 0

    def write(self, x, value):
        kind, name, *at = x
        if kind == "var":
            self.map[name] = value
        elif kind == "size":
            cells = self.lists.setdefault(name, [])
            cells[:] = (cells + [0] * value)[:value]
        elif 0 <= at[0] < len(self.lists.get(name, [])):                   # anywhere else the engine drops it
            self.lists[name][at[0]] = value

    def value(self, tokens):
        st = []
        for t in tokens:
            if t == "B_EXPR_END":
                break
            if number(t) is not None:
                st.append(number(t))
            elif t.startswith(("Global.", "Map.")):
                st.append(("var", t))
            elif t == "B_SYSVAR[6]":
                st.append(self.gil)
            elif t == "B_VECTOR_SIZE":
                st.append(("size", self.read(st.pop())))
            elif t in ("B_HAVE_ITEM", "B_CURHP", "B_CURMP", "flex(13,1)", "flex(14,1)"):
                x = self.read(st.pop())
                st.append(self.bag.get(x, 0) if t == "B_HAVE_ITEM" else _wrap26(self.who[x][
                    {"B_CURHP": "hp", "B_CURMP": "mp", "flex(13,1)": "level", "flex(14,1)": "exp"}[t]]))
            else:
                b, a = self.read(st.pop()), st.pop()
                if t == "B_LET":
                    self.write(a, b)
                    st.append(b)
                elif t == "B_VECTOR":
                    st.append(("cell", self.read(a), b))
                elif t == "flex(12,2)":
                    st.append(self.who[self.read(a)]["gear"][b])
                else:
                    a = self.read(a)
                    st.append({"B_LT": a < b, "B_EQ": a == b, "B_AND": a & b}[t] if t in ("B_LT", "B_EQ", "B_AND")
                              else _wrap26(_ARITH[t](a, b)))
        return self.read(st[-1])

    def run(self, body):
        code, pc, last = decoded(body), 0, 0
        while pc < len(body):
            op, end, target, args = code[pc]
            self.lines, pc = self.lines + 1, end
            if op == 0x05:
                last = self.value(args[0])
            elif op in (JMP, JMP_IFNOT):
                pc = target if op == JMP or not last else end
            else:
                self.do(op, [self.value(a) if isinstance(a, list) else a for a in args])

    def go(self, story: int, take: bytes):
        """From where the player is into ``story``, 0 = home."""
        self.run(PUT_AWAY)
        self.at = home.AWAY | story if story else 0
        self.run(take)


PUT_AWAY = put_away()


def play_on(save: Save, rnd: random.Random):
    """Anything may have happened when the player goes home."""
    save.gil = rnd.choice([0, 1, 2500, ALL_GIL])
    save.bag = {**{i: rnd.choice([1, 7, 98, 99]) for i in rnd.sample(range(NOTHING), 60)},
                **{i: 1 for i in rnd.sample(range(256, ITEMS), 12)}}
    for w in range(PEOPLE):
        level = rnd.randint(1, 99)
        top = TABLE[level] - 1 if level < 99 else ALL_GIL
        save.who[w] = {"level": level, "exp": rnd.randint(TABLE[level - 1], top), "hp": rnd.randint(0, 9999),
                       "mp": rnd.randint(0, 999), "gear": [rnd.choice([NOTHING, rnd.randrange(NOTHING)]) for _ in range(5)]}


def trips(n: int, broken: str = "") -> "tuple[int, int]":
    """``n`` trips -> (how many arrived somewhere with other things than were left there, the most lines a trip runs)."""
    rnd, save, left, wrong, most, take = random.Random(9), Save(), {}, 0, 0, take_out(broken)
    play_on(save, rnd)
    for _ in range(n):
        here = save.at & (home.AWAY - 1)
        to = rnd.choice([s for s in range(4) if s != here])
        left[here], save.lines, save.grew = save.things(), 0, False
        save.go(to, take)
        most = max(most, save.lines)
        wrong += to in left and (save.things() != left[to] or save.grew)
        if rnd.random() < 0.7:
            play_on(save, rnd)
    return wrong, most


def lost_list() -> bool:
    """A save whose lists are gone (they are only in Memoria's own save file): the player keeps what they have on them."""
    save, take = Save(), take_out()
    play_on(save, random.Random(5))
    save.go(1, take)
    before = save.things()
    save.lists.clear()
    save.go(0, take)
    return save.things() == before


def main() -> int:
    n, few = 200, 40
    wrong, most = trips(n)
    print(f"put away {len(PUT_AWAY)} bytes of script, take out {len(take_out())}; a list has {SIZE} numbers, one list a story")
    print(f"{n} trips between home and three stories: {wrong} arrived with other things; at most {most} script lines a trip")
    whole = lost_list()
    print(f"a list that is lost: {'nothing changes' if whole else 'things are LOST'}")
    noticed = 0
    for broken in ("the gear stays on", "the bag is not emptied", "the experience comes before the level"):
        bad, _most = trips(few, broken)
        noticed += bad > 0
        print(f"broken on purpose, {broken}: {bad} of {few} trips arrived with other things")
    return int(wrong > 0 or not whole or noticed < 3)


if __name__ == "__main__":
    sys.exit(main())
