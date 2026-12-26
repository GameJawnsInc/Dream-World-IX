"""Plays the test room without the game, as it is deployed.

    python studies/own-things/check.py

The kit builds the room, own_things.install() adds the trips, and the person's menu is played on random saves. What a command
does to a save goes by the engine's rules as they were read (README.md, "What was read"). Every arrival is compared twice: by
the script, which says it in its window, and here, from outside. Then the trips are broken on purpose in eight ways, one at a
time, and the script has to notice each of them by itself. The exit code is 0 if everything is as it should be.

The trips are those of the kit (ff9mapkit/things.py), so this checks what a hub with `own_things = true` does too.

It needs neither the game nor its files. What it cannot show: that the engine does what was read, how long a trip takes in the
game, and how the windows look.
"""
from __future__ import annotations

import random
import re
import sys
import tempfile
import tomllib
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))

import own_things as room                                                                           # noqa: E402
from ff9mapkit import build, dialogue, items, things                                                # noqa: E402
from ff9mapkit.eb import EbScript, disasm as D                                                      # noqa: E402
from tests._ebengine import _ctrunc_div, _ctrunc_rem, _wrap26                                       # noqa: E402
from tests._playthrough import _function, _window_text, stand_in                                    # noqa: E402

NOTHING, MOST_GIL, INTO, BACK, SIXTY = 255, 9999999, 0, 1, 2
KINDS = "gil", "levels", "gear", "items", "HP or MP"
SAYS = re.compile(r"gil (\d+), levels (\d+), gear (\d+),\s+items (\d+), HP or MP (\d+)\.\s+Abilities on: (\d+), now (\d+)\."
                  r"(?:\s+Of 5 mistakes made on purpose,\s+(\d+) were found\.)?")

# ---------------------------------------------------------------- the engine: the numbers are made up, the rules are not
_dice = random.Random(1)
TABLE = [0, *(int(16 * n ** 2.6) for n in range(1, 99))]        # the experience that a level needs
COST = [_dice.randint(1, 20) for _ in range(64)]                # the magic stones that a support ability needs
TEACHES = {i: {_dice.randrange(64) for _ in range(_dice.randint(0, 2))} for i in range(NOTHING)}
HP_UP, MP_UP = {5: 10, 6: 20}, {7: 10, 8: 20}                   # the abilities that raise the maximum, in percent


class Person:
    def __init__(self, dice: random.Random):
        self.level, self.exp, self.hp, self.mp, self.gear = 1, 0, 0, 0, [NOTHING] * 5
        self.build, self.replaced, self.on = dice.randint(0, 60), True, []      # on: in the order they were switched on
        self.knows = {a for a in range(64) if dice.random() < 0.7}

    def stones(self) -> int:
        return 8 + self.build // 6 + self.level * 4 // 10

    def update(self) -> None:
        """FF9Play_Update."""
        self.most_hp = min(9999, (90 + self.build + self.level ** 2) * (100 + sum(HP_UP.get(a, 0) for a in self.on)) // 100)
        self.most_mp = min(999, (20 + self.build + 8 * self.level) * (100 + sum(MP_UP.get(a, 0) for a in self.on)) // 100)
        self.hp, self.mp = min(self.hp, self.most_hp), min(self.mp, self.most_mp)

    def become(self, level: int, grown: bool = False) -> None:
        """FF9Play_Build. The experience changes with the level, unless it is the experience that raised it. Then what the
        stones no longer pay goes off (FF9Play_UpdateSA)."""
        if level != self.level and not grown:
            self.exp = TABLE[level - 1]
        self.level = level
        self.update()
        left = self.stones()
        if sum(COST[a] for a in self.on) > left:
            for a in list(self.on):
                if left >= COST[a]:
                    left -= COST[a]
                else:
                    self.on.remove(a)


class World:
    """One save, and the person's menu."""

    def __init__(self, dice: random.Random, talk: bytes):
        self.dice, self.menu, self.lists, self.vars = dice, talk, {}, defaultdict(int)
        self.gil, self.bag, self.people = 0, [0] * 512, [Person(dice) for _ in range(room.PEOPLE)]
        self.earned, self.lines, self.pick, self.numbers, self.window = [], 0, 0, {}, ""

    # -- what the commands do
    def hold(self, item, n):
        if item > NOTHING:
            self.bag[item] = 1
        elif item != NOTHING:
            self.bag[item] += min(n, 99 - self.bag[item])
            if item in room.ACHIEVEMENTS:
                self.earned.append(f"item {item}")

    def drop(self, item, n):
        self.bag[item] = 0 if item > NOTHING else max(0, self.bag[item] - n)

    def wear(self, who, slot, item):
        p = self.people[who]
        if p.gear[slot] != item:
            self.hold(p.gear[slot], 1)
            self.drop(item, 1)
            p.gear[slot] = item
        taught = set().union(*(TEACHES.get(i, ()) for i in p.gear))
        p.on = [a for a in p.on if a in p.knows or a in taught]
        p.update()

    def set_exp(self, who, exp):
        p = self.people[who]
        p.exp = min(exp, MOST_GIL)
        while p.level < 99 and p.exp >= TABLE[p.level]:
            p.become(p.level + 1, grown=True)
            self.earned.append(f"person {who} grew to level {p.level}")

    def set_points(self, who, n, now, most, everything):
        """SetHP and SetMP: also for whoever has the place that Quina, Eiko or Amarant takes later; Beatrix heals three more."""
        p = self.people[who]
        have, top = getattr(p, now), getattr(p, most)
        share = -1 if n <= have else 1 if n == everything else (n - have) / top
        n = 10 ** 9 if n == everything else n
        setattr(p, now, min(top, n))
        if not p.replaced:
            other = self.people[who + 4]
            setattr(other, now, min(getattr(other, most), n))
        if who == 8 and share >= 0:
            for q in self.people[9:12]:
                setattr(q, now, int(min(getattr(q, most), getattr(q, now) + share * getattr(q, most))))

    def command(self, op, a):
        if op == room.HOLD:
            self.hold(*a)
        elif op == room.DROP:
            self.drop(*a)
        elif op == room.PAY:
            self.gil = min(MOST_GIL, self.gil + a[0])
        elif op == room.TAKE_GIL:
            self.gil = max(0, self.gil - a[0])
        elif op == room.WEAR:
            self.wear(*a)
        elif op == room.SET_LEVEL:
            self.people[a[0]].become(max(1, min(99, a[1])))
        elif op == room.SET_EXP:
            self.set_exp(*a)
        elif op == room.SET_HP:
            self.set_points(*a, "hp", "most_hp", 9999)
        elif op == room.SET_MP:
            self.set_points(*a, "mp", "most_mp", 999)
        elif op == 0x66:                                        # SetTextVariable
            self.numbers[a[0]] = a[1]
        elif op == 0x7C:                                        # EnableDialogChoices: this row has to be there
            assert a[0] >> self.pick & 1, f"row {self.pick} is not on show"
        elif op == 0x1F:                                        # WindowSync
            self.window = re.sub(r"\[NUMB=(\d)\]", lambda m: str(self.numbers[int(m[1])]), TEXTS[a[2]])
        else:
            assert op in (0x22, 0x2D, 0x2E), f"no rule for command {op:#x}"      # Wait, DisableMove, EnableMove

    # -- the variables and the lists
    def var(self, name):
        return self.vars[name]

    def let_var(self, name, new):
        half = 2 ** 23 if ".Int24" in name else 2 ** 15 if ".Int16" in name else 0
        self.vars[name] = int(bool(new)) if "Bit" in name else (new + half) % (2 * half) - half if half else new % 2 ** 16
        return new

    def cell(self, number, at):
        cells = self.lists.get(number, ())
        return cells[at] if 0 <= at < len(cells) else 0

    def let_cell(self, number, at, new):
        cells = self.lists.get(number)
        if cells is not None and 0 <= at < len(cells):
            cells[at] = new
        elif at == (0 if cells is None else len(cells)):        # one past the end adds a number, anywhere else is dropped
            self.lists.setdefault(number, []).append(new)
        return new

    def size(self, number):
        return len(self.lists.get(number, ()))

    def let_size(self, number, new):
        cells = self.lists.setdefault(number, [])
        cells[:] = (cells + [0] * (new - len(cells)))[:new]
        return new

    # -- the script
    def talk(self, row) -> dict:
        """Pick a row -> what the reply says."""
        self.pick, self.lines, at, last, code = row, 0, 0, 0, decoded(self.menu)
        while True:
            op, end, jump, args = code[at]
            self.lines, at = self.lines + 1, end
            if op == 0x05:
                last = args(self)
            elif op == 0x01 or op == 0x02 and not last:
                at = jump
            elif op == 0x04:
                break
            elif op != 0x02:
                self.command(op, [a if isinstance(a, int) else a(self) for a in args])
        found = SAYS.search(self.window)
        assert found, f"the window does not say it: {self.window!r}"
        said = [int(n or -1) for n in found.groups()]
        return {**dict(zip(KINDS, said)), "abilities": tuple(said[5:7]), "found": said[7]}

    # -- from outside
    def things(self) -> dict:
        return {"gil": self.gil, "levels": [(p.level, p.exp) for p in self.people], "gear": [list(p.gear) for p in self.people],
                "items": list(self.bag), "HP or MP": [(p.hp, p.mp) for p in self.people]}

    def abilities(self) -> int:
        return sum(len(p.on) for p in self.people)

    def wrong(self, wanted: dict) -> dict:
        """What is not as it was, by kind. Full HP or MP is right if there was more: the maximum can have become lower."""
        now, may_be = self.things(), room.ACHIEVEMENTS
        full = [tuple(have if have == top < want else want for have, top, want in ((p.hp, p.most_hp, hp), (p.mp, p.most_mp, mp)))
                for p, (hp, mp) in zip(self.people, wanted["HP or MP"])]
        return {"gil": int(now["gil"] != wanted["gil"]), "levels": sum(a != b for a, b in zip(now["levels"], wanted["levels"])),
                "gear": sum(a != b and a not in may_be and b not in may_be
                            for x, y in zip(now["gear"], wanted["gear"]) for a, b in zip(x, y)),
                "items": sum(a != b for i, (a, b) in enumerate(zip(now["items"], wanted["items"])) if i not in may_be),
                "HP or MP": sum(a != b for a, b in zip(now["HP or MP"], full))}


# ---------------------------------------------------------------- the script's expressions as Python
READS = {"B_HAVE_ITEM": "w.bag[{}]", "B_CURHP": "w.people[{}].hp", "B_CURMP": "w.people[{}].mp", "B_MAXHP": "w.people[{}].most_hp",
         "B_MAXMP": "w.people[{}].most_mp", "flex(13,1)": "w.people[{}].level", "flex(14,1)": "w.people[{}].exp",
         "flex(15,1)": "TABLE[{} - 1]", "B_NOT": "int(not {})"}
PAIRS = {"B_PLUS": "wrap({} + {})", "B_MINUS": "wrap({} - {})", "B_MULT": "wrap({} * {})", "B_DIV": "wrap(div({}, {}))",
         "B_REM": "wrap(rem({}, {}))", "B_LT": "int({} < {})", "B_GT": "int({} > {})", "B_EQ": "int({} == {})",
         "B_NE": "int({} != {})", "B_ANDAND": "int(bool({}) and bool({}))", "B_OROR": "int(bool({}) or bool({}))",
         "flex(12,2)": "w.people[{}].gear[{}]", "flex(17,2)": "int({1} in w.people[{0}].on)"}
SYSTEM = {0: "w.dice.randrange(256)", 6: "w.gil", 9: "w.pick"}


def value(x) -> str:
    return x if isinstance(x, str) else f"w.{x[0]}({', '.join(x[1:])})"


@lru_cache(None)
def meaning(text: str):
    """An expression as a function of the world: the same rules as in tests/_ebengine.py, only faster."""
    st: list = []
    for t in text.strip("{} ").split():
        number, system = re.fullmatch(r"const(4?)\((-?\d+)\)", t), re.fullmatch(r"B_SYSVAR\[(\d+)\]", t)
        if number:
            n = int(number[2])
            st.append(str(_wrap26(n) if number[1] else (n + 2 ** 15) % 2 ** 16 - 2 ** 15))
        elif system:
            st.append(SYSTEM[int(system[1])])
        elif t.startswith(("Map.", "Global.")):
            st.append(("var", repr(t)))
        elif t == "B_VECTOR_SIZE":
            st.append(("size", value(st.pop())))
        elif t in READS:
            st.append(READS[t].format(value(st.pop())))
        elif t != "B_EXPR_END":
            b, a = value(st.pop()), st.pop()
            if t == "B_VECTOR":
                st.append(("cell", value(a), b))
            elif t in ("B_LET", "B_OR_LET"):
                st.append(f"w.let_{a[0]}({', '.join(a[1:])}, {b if t == 'B_LET' else value(a) + ' | ' + b})")
            else:
                st.append(PAIRS[t].format(value(a), b))
    return eval(f"lambda w: {value(st[-1])}", {"TABLE": TABLE, "wrap": _wrap26, "div": _ctrunc_div, "rem": _ctrunc_rem})


@lru_cache(None)
def decoded(body: bytes) -> dict:
    out = {}
    for ins in D.iter_code(body, 0, len(body)):
        pos, args = ins.off + (3 if ins.op >= 0x100 else 2), []
        if ins.op == 0x05:
            args = meaning(D.pretty_expr(body, ins.off + 1)[0])
        elif ins.op not in (0x01, 0x02):
            for i, (arg, computed) in enumerate(zip(ins.args, ins.arg_is_expr)):
                text, after = D.pretty_expr(body, pos) if computed else ("", pos + D.argsize(ins.op, i))
                args.append(meaning(text) if computed else arg)
                pos = after
        out[ins.off] = ins.op, ins.end, D.jump_target(ins), args
    return out


# ---------------------------------------------------------------- the room, as the kit builds it
def built() -> "tuple[bytes, dict]":
    """The room's script before the trips are in it, and its windows."""
    stand_in(SimpleNamespace(setattr=setattr))                  # for what a build takes out of the game's own files
    with tempfile.TemporaryDirectory() as d:
        build.build_mod([build.FieldProject.load(room.TOML)], Path(d), mod_name="own-things")
        script = next(Path(d).rglob(f"us/EVT_{room.NAME}.eb.bytes")).read_bytes()
        texts = dialogue.parse_mes(next(Path(d).rglob(f"us/field/{room.FIELD}.mes")).read_text(encoding="utf-8"))
    return script, {n: e.text for n, e in texts.items()}


def the_talk(script: bytes) -> bytes:
    parsed = EbScript.from_bytes(script)
    return _function(parsed, room.the_menu(parsed)[0], 3)


def bytes_used_elsewhere() -> list:
    """The room's variables from byte 40 on belong to the trips: the kit's own part may only show them."""
    parsed, out = EbScript.from_bytes(SCRIPT), []
    menu = room.the_menu(parsed)[0]
    for number, entry in enumerate(parsed.entries):
        for f in ([] if entry.empty else entry.funcs):
            body = _function(parsed, number, f.tag)
            if (number, f.tag) != (menu, 3):
                text = " ".join(D.pretty_expr(body, i.off + 1)[0] for i in D.iter_code(body, 0, len(body)) if i.op == 0x05)
                out += [n for n in map(int, re.findall(r"Map\.(?:Byte|SByte|U?Int16|U?Int24)\[(\d+)\]", text)) if n >= 38]
    return out


SCRIPT, TEXTS = built()


# ---------------------------------------------------------------- saves, and what a player does
MAY_MOVE = [i for i in range(NOTHING) if i not in room.ACHIEVEMENTS]
PLACES = (1, 88), (112, 148), (88, 112), (148, 192), (192, 236)         # the pieces for each slot


def a_save(seed: int, talk: bytes) -> World:
    """Somebody far into the game: everybody at some level, dressed, with abilities on, and a full bag."""
    dice = random.Random(seed)
    w = World(dice, talk)
    for i in dice.sample(range(NOTHING), 120):
        w.bag[i] = dice.choice([1, 7, 98, 99])
    for i in dice.sample(range(256, 512), 40):
        w.bag[i] = 1
    w.gil = dice.choice([0, 1, 48210, MOST_GIL])
    for k, p in enumerate(w.people):
        p.gear = [dice.choice([NOTHING, dice.randrange(*place), dice.randrange(*place)]) for place in PLACES]
        p.become(dice.randint(1, 99))
        w.set_exp(k, min(TABLE[p.level - 1] + dice.randint(0, 15), MOST_GIL))
        p.replaced = k not in (5, 6, 7) or dice.random() < 0.5
        for a in (dice.sample(range(64), 64) if k < 8 else ()):         # as many as the stones pay, and the rest stays off
            if (a in p.knows or any(a in TEACHES.get(i, ()) for i in p.gear)) and COST[a] <= p.stones() - sum(COST[b] for b in p.on):
                p.on.append(a)
        p.update()
        p.hp, p.mp = dice.choice([p.most_hp, dice.randint(0, p.most_hp)]), dice.choice([p.most_mp, dice.randint(0, p.most_mp)])
    w.earned.clear()
    return w


def play(w: World) -> None:
    """Some of what can happen in a story: fights, finds, shops, other gear. Never one of the sixteen."""
    dice = w.dice
    for k, p in enumerate(w.people):
        if dice.random() < 0.5:
            p.exp = min(MOST_GIL, p.exp + dice.randint(0, 40000))
            while p.level < 99 and p.exp >= TABLE[p.level]:
                p.become(p.level + 1, grown=True)
            p.hp, p.mp = dice.randint(0, p.most_hp), dice.randint(0, p.most_mp)
        slot = dice.randrange(5)
        piece = dice.choice([i for i in range(*PLACES[slot]) if i in MAY_MOVE])
        if p.gear[slot] not in room.ACHIEVEMENTS:
            w.wear(k, slot, piece)
    for item in dice.sample(MAY_MOVE, 30):
        w.hold(item, dice.randint(1, 99))
        w.drop(dice.choice(MAY_MOVE), dice.randint(1, 99))
    for item in dice.sample(range(256, 512), 5):
        w.hold(item, 1)
    w.gil = min(MOST_GIL, max(0, w.gil + dice.randint(-20000, 60000)))


# ---------------------------------------------------------------- the checks
FAILED = []


def say(ok: bool, text: str) -> None:
    print(("ok    " if ok else "WRONG ") + text)
    FAILED.extend([] if ok else [text])


def arrived(w: World, said: dict, wanted: dict, before: int) -> bool:
    """Everything is as it was, the window says so, and what it says about the abilities is true."""
    return (not any(w.wrong(wanted).values()) and not any(said[k] for k in KINDS) and said["abilities"] == (before, w.abilities())
            and not w.earned)


def highgales_start() -> dict:
    """What Highgale's first room gives, by its own file."""
    card = tomllib.loads((room.HERE.parent / "aerie-campaign/HG_LIFT/hg_lift.field.toml").read_text(encoding="utf-8"))["on_entry"][0]
    slots = ("weapon", "head", "wrist", "body")
    return {"gil": card["gil"], "levels": card["levels"], "items": {items.resolve(n): c for n, c in card["items"]},
            "gear": {who: [items.resolve(card["equip"][who][s]) for s in slots] for who in ("freya", "steiner")}}


def the_storys_start(w: World, home: dict) -> bool:
    """Highgale's cast, purse and bag, and everything else as at home."""
    now, card = w.things(), highgales_start()
    moved = {i: n for i, n in enumerate(now["items"]) if n and i not in room.ACHIEVEMENTS}
    cast = all((p.level, p.exp) == (card["levels"][name], TABLE[card["levels"][name] - 1]) and (p.hp, p.mp) == (p.most_hp, p.most_mp)
               and all(a == b or a in room.ACHIEVEMENTS for a, b in zip(p.gear, [*card["gear"][name], NOTHING]))
               for name, p in (("freya", w.people[4]), ("steiner", w.people[3])))
    rest = all(now[k][who] == home[k][who] for k in ("levels", "gear") for who in range(room.PEOPLE) if who not in (3, 4))
    return cast and rest and now["gil"] == card["gil"] and moved == card["items"]


def by_hand(saves: int) -> None:
    """In, play, home, play, in again: the four trips that the owner makes with the first two rows."""
    good = start = lines = 0
    for seed in range(saves):
        w = a_save(seed, TALK)
        home, on = w.things(), w.abilities()
        said = w.talk(INTO)
        start += the_storys_start(w, home) and not any(said[k] for k in KINDS) and said["abilities"] == (on, w.abilities())
        play(w)
        left, on = w.things(), w.abilities()
        good += arrived(w, w.talk(BACK), home, on)
        lines = max(lines, w.lines)
        play(w)
        home, on = w.things(), w.abilities()
        good += arrived(w, w.talk(INTO), left, on)
        play(w)
        on = w.abilities()
        good += arrived(w, w.talk(BACK), home, on)
    say(start == saves, f"the story starts with what Highgale's first room gives, on {start} of {saves} saves")
    say(good == 3 * saves, f"{good} of {3 * saves} trips by hand arrive with the right things; {lines} lines of script at the most")


def by_itself(saves: int) -> None:
    good = lines = lost = 0
    for seed in range(100, 100 + saves):
        w = a_save(seed, TALK)
        home, on = w.things(), w.abilities()
        said = w.talk(SIXTY)
        good += arrived(w, said, home, on) and said["found"] == 5 - (home["gear"][0][1] in room.ACHIEVEMENTS)
        lost, lines = lost + on - w.abilities(), max(lines, w.lines)
    say(good == saves, f"sixty trips at once on {saves} saves: nothing wrong afterwards on {good}, all five mistakes found; "
                       f"{lost // saves} support abilities went off per save; {lines // 60} lines of script a trip")


def lists_lost() -> None:
    """The lists are only in Memoria's own save file. Without them the player keeps what they carry."""
    w = a_save(7, TALK)
    w.talk(INTO)
    play(w)
    left = w.things()
    w.lists.clear()
    w.talk(BACK)
    say(w.things() == left, "a save whose lists are gone: going home changes nothing")


def backwards(var, times, body, forwards=things.every) -> list:
    """The people from the last to the first."""
    if var != room.WHO:
        return forwards(var, times, body)
    n = next(things._count)
    return [room.let(var, f"const({times - 1})"), things.label(f"again{n}"), things._stmt(f"{var} const(0) B_LT B_NOT"),
            (things.JMP_IFNOT, f"done{n}"), *body, room.let(var, f"{var} const(1) B_MINUS"), (things.JMP, f"again{n}"),
            things.label(f"done{n}")]


def breaks() -> None:
    """Each piece of the trip left out or turned round: the script itself has to say what is wrong now."""
    rounds, every = room.ROUNDS, things.every
    for broken, kind, how in (("gear", "gear", "nobody puts any gear on"), ("level", "levels", "the levels stay"),
                              ("hp", "HP or MP", "HP and MP stay"), ("items", "items", "nothing comes into the bag"),
                              ("drop", "items", "nothing goes out of the bag"), ("gil", "gil", "the gil stays"),
                              ("order", "levels", "the experience comes before the level"),
                              ("backwards", "HP or MP", "the people come in the other order")):
        room.ROUNDS, things.every = 3, backwards if broken == "backwards" else every
        try:
            talk = the_talk(room.install(SCRIPT, broken))
        finally:
            room.ROUNDS, things.every = rounds, every
        heard = Counter()
        for seed in range(200, 204):
            heard.update({k: n for k, n in a_save(seed, talk).talk(SIXTY).items() if k in KINDS})
        say(heard[kind] > 0, f"broken on purpose, {how}: the script finds {heard[kind]} wrong {kind}")


def twice() -> None:
    try:
        room.install(room.install(SCRIPT))
        said = False
    except SystemExit:
        said = True
    say(said, "the trips are never put into a script that has them already")


TALK = the_talk(room.install(SCRIPT))


def main() -> int:
    say(not bytes_used_elsewhere(), "no other script of the room uses the variables of the trips")
    by_hand(40)
    by_itself(3)
    lists_lost()
    breaks()
    twice()
    w = a_save(1, TALK)
    w.talk(SIXTY)
    print(f"\nwhat the third row says, on a random save:\n{_window_text(w.window)[0]}")
    return int(bool(FAILED))


if __name__ == "__main__":
    sys.exit(main())
