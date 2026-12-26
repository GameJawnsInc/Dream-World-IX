"""Play emitted scripts through several rooms, for tests of what a SAVE holds when the player walks on.

:class:`Game` is one save and the rooms it is played in. Unlike :class:`_ebengine.Engine` its variables are BYTES, as the
engine keeps them (``EBin.GetVariableValueInternal`` / ``SetVariableValueInternal``): a word, a byte and a bit of the same
place see each other. The party has four places in order (``EventEngine.partyadd``, ``PARTYDELETE``). A window with rows
stops for the player: the next label of ``picks``, which has to be one of the rows on show. ``free`` = the player can
walk (``DisableMove``, ``EnableMove``). ``bag``, ``gil``, ``levels``, ``gear`` (five slots a character) and ``knows`` go
by the engine's own rules (``ff9item``, ``CharacterEquipment.Change``), and so do ``exp``, ``hp`` and ``mp``, whose numbers
are made up. ``lists`` are the engine's saved ones (``gScriptVector``). ``Field()`` ends the script
and runs the Main_Init of the room it leads to; a room that does it in its first tick, before any Wait, is an error, for
the engine drops that one (``EventEngine.StartEvents``). An opcode that touches none of this does nothing."""
import re
from functools import lru_cache
from pathlib import Path

from ._ebengine import _ARITH, _wrap26
from ff9mapkit import build, dialogue, things
from ff9mapkit.content import gateway, region
from ff9mapkit.eb import EbScript, disasm as D, opcodes
from ff9mapkit.eb.model import pack_entry

NOBODY = 65535                                      # what PARTY_MEMBER says of an empty place
NOTHING = 255                                       # the item id of an empty slot
_SIZE = {"Byte": 1, "SByte": 1, "Int16": 2, "UInt16": 2, "Int24": 3, "UInt24": 3}
_COMPARE = {"B_LT": lambda a, b: a < b, "B_GT": lambda a, b: a > b, "B_LE": lambda a, b: a <= b,
            "B_GE": lambda a, b: a >= b, "B_EQ": lambda a, b: a == b, "B_NE": lambda a, b: a != b,
            "B_ANDAND": lambda a, b: bool(a) and bool(b), "B_OROR": lambda a, b: bool(a) or bool(b)}


def stand_in(monkeypatch) -> None:
    """What a build takes out of the game's own scripts, made of the kit's opcodes: for a checkout that has none of it."""
    from .test_tile_animation import _blank
    monkeypatch.setattr(build._data, "blank_field_bytes", _blank)
    monkeypatch.setattr(build._data, "region_template", exit_template)
    monkeypatch.setattr(build._ambient, "restore_clear", bytes)


def exit_template() -> bytes:
    """Stands in for the piece of the game's script that every door is made from (``ff9mapkit.data.region_template``): the
    same layout, idle where the game walks the player out and fades."""
    init = region.set_region([(0, 0)] * 5) + opcodes.RETURN
    end = region.set_field_entrance(0) + opcodes.field(0) + opcodes.RETURN
    n = gateway.REL_FIELD + 3 - gateway.REL_RANGE - len(region.MOVEMENT_GATE) - len(end)
    idle = opcodes.wait(1) * (n // 3) + opcodes.ENABLE_MOVE * (n % 3)
    return pack_entry(region.REGION_ENTRY_TYPE, [(0, init), (region.RANGE_TAG, region.MOVEMENT_GATE + idle + end)])


class Game:
    """``rooms`` = {field id: its Main_Init}, ``texts`` = {text id: (what the window says, its rows)}."""

    def __init__(self, rooms=None, texts=None, party=(0,)):
        self.rooms, self.texts = dict(rooms or {}), dict(texts or {})
        self.save, self.map = bytearray(2048), bytearray(80)
        self.places = [*party, None, None, None, None][:4]
        self.bag, self.gil, self.levels, self.gear, self.knows = {}, 0, {}, {}, set()
        self.exp, self.hp, self.mp, self.lists = {}, {}, {}, {}
        self.shared = {}                             # {field id: {entry: the trade of a hub (ff9mapkit.things)}}
        self.at, self.trail = None, []
        self.picks, self.shown = [], []
        self._mask, self._picked = -1, 0
        self._first_tick, self.free = False, True
        self.steps = {}                              # {field id: {tag: what the player does}}

    @property
    def party(self) -> list:
        return [who for who in self.places if who is not None]

    # -- the save -------------------------------------------------------------------------------
    def _where(self, ref: str):
        source, kind, idx = re.fullmatch(r"(Global|Map)\.(\w+)\[(\d+)\]", ref).groups()
        return (self.save if source == "Global" else self.map), kind, int(idx)

    def __getitem__(self, ref: str) -> int:
        heap, kind, i = self._where(ref)
        if kind in ("Bit", "SBit"):
            return heap[i >> 3] >> (i & 7) & 1
        return int.from_bytes(heap[i:i + _SIZE[kind]], "little", signed=kind.startswith(("S", "I")))

    def __setitem__(self, ref: str, value: int) -> None:
        heap, kind, i = self._where(ref)
        if kind in ("Bit", "SBit"):
            heap[i >> 3] = heap[i >> 3] & ~(1 << (i & 7)) & 0xFF | ((1 << (i & 7)) if value else 0)
        else:
            n = _SIZE[kind]
            heap[i:i + n] = (value % (1 << 8 * n)).to_bytes(n, "little")

    # -- the script -----------------------------------------------------------------------------
    def _value(self, x):
        if isinstance(x, tuple):                     # a saved list: how long it is, or one of its numbers
            cells = self.lists.get(x[0], [])
            return len(cells) if len(x) == 1 else cells[x[1]] if 0 <= x[1] < len(cells) else 0
        return self[x] if isinstance(x, str) else x

    def _store(self, ref, value: int) -> None:
        """``SetVariableValue``: one past its end a list grows by one, and anything further is dropped."""
        if isinstance(ref, str):
            self[ref] = value
        elif len(ref) == 1:
            cells = self.lists.setdefault(ref[0], [])
            cells[:] = (cells + [0] * (value - len(cells)))[:value]
        else:
            cells = self.lists.setdefault(ref[0], []) if ref[1] == 0 else self.lists.get(ref[0], [])
            if 0 <= ref[1] <= len(cells):
                cells[ref[1]:ref[1] + 1] = [value]

    def level(self, who: int) -> int:
        return self.levels.get(who, 1)

    def most(self, who: int) -> tuple:
        """The most HP and MP that somebody can have."""
        return 90 + 60 * self.level(who), 20 + 8 * self.level(who)

    def points(self, who: int) -> tuple:
        """HP and MP: full until something takes from them."""
        most = self.most(who)
        return min(self.hp.get(who, most[0]), most[0]), min(self.mp.get(who, most[1]), most[1])

    def _eval(self, text: str) -> int:
        st: list = []
        for tok in text.strip("{} ").split():
            const = re.fullmatch(r"const4?\((-?\d+)\)", tok)
            sysvar = re.fullmatch(r"B_SYSVAR\[(\d+)\]", tok)
            if tok == "B_EXPR_END":
                break
            if const:
                st.append(_wrap26(int(const.group(1))) if tok.startswith("const4")
                          else (int(const.group(1)) + 0x8000) % 0x10000 - 0x8000)
            elif re.fullmatch(r"(Global|Map)\.\w+\[\d+\]", tok):
                st.append(tok)
            elif sysvar:
                known = {"2": 1, "6": self.gil, "9": self._picked}           # 2 = the player can walk
                assert sysvar.group(1) in known, f"no rule for {tok}"
                st.append(known[sysvar.group(1)])
            elif tok == "B_HAVE_ITEM":
                st.append(self.bag.get(self._value(st.pop()), 0))
            elif tok == "flex(10,1)":                # PARTY_MEMBER
                who = self.places[self._value(st.pop())]
                st.append(NOBODY if who is None else who)
            elif tok in ("B_VECTOR", "B_VECTOR_SIZE"):
                last = [self._value(st.pop()) for _ in range(1 + (tok == "B_VECTOR"))]
                st.append(tuple(reversed(last)))
            elif tok in _PERSON:
                args = [self._value(st.pop()) for _ in range(1 + (tok == "flex(12,2)"))]
                st.append(_PERSON[tok](self, *reversed(args)))
            elif tok == "B_AND":
                st.append(self._value(st.pop()) & self._value(st.pop()))
            elif tok == "B_KEYON":                   # the button is only asked for while the player presses it
                st[-1] = 1
            elif tok == "B_NOT":
                st.append(int(not self._value(st.pop())))
            elif tok in ("B_LET", "B_OR_LET"):
                value, ref = self._value(st.pop()), st.pop()
                self._store(ref, value | self[ref] if tok == "B_OR_LET" else value)
                st.append(value)
            elif tok == "B_PARTYADD":
                st.append(int(self._join(self._value(st.pop()))))
            else:
                b, a = self._value(st.pop()), self._value(st.pop())
                rule = _ARITH.get(tok) or _COMPARE.get(tok)
                assert rule, f"no rule for {tok!r} in {text!r}"
                st.append(_wrap26(int(rule(a, b))))
        return self._value(st[-1])

    def _set_level(self, who: int, level: int) -> None:
        """``FF9Play_Build``: another level brings its own experience, and HP and MP are no more than it allows."""
        if level != self.level(who):
            self.exp[who] = _experience(level)
        have = self.points(who)
        self.levels[who] = level
        self.hp[who], self.mp[who] = map(min, have, self.most(who))

    def _join(self, who: int) -> bool:
        """``partyadd``: True = it failed."""
        if who in self.places:
            return False
        if who >= NOBODY or None not in self.places:
            return True
        self.places[self.places.index(None)] = who
        return False

    def _add_item(self, item: int, n: int) -> None:
        """``FF9Item_Add``: 99 of a thing at the most, and the count is a byte."""
        if item != NOTHING:
            have = self.bag.get(item, 0)
            self.bag[item] = (have + min(min(99, n), 99 - have)) % 256
            self.bag = {i: c for i, c in self.bag.items() if c}

    def _take_item(self, item: int, n: int) -> None:
        """``FF9Item_Remove``: what is there, and no more."""
        self.bag[item] = self.bag.get(item, 0) - min(self.bag.get(item, 0), n)
        self.bag = {i: c for i, c in self.bag.items() if c}

    def _wear(self, who: int, slot: int, item: int) -> None:
        """``CharacterEquipment.Change``: the old piece goes into the bag, the new one comes out of it if it is there."""
        gear = self.gear.setdefault(who, [NOTHING] * 5)
        if gear[slot] != item:
            self._add_item(gear[slot], 1)
            self._take_item(item, 1)
            gear[slot] = item

    def _window(self, text_id: int) -> None:
        says, rows = self.texts.get(text_id, ("", []))
        there = [r for i, r in enumerate(rows) if self._mask < 0 or self._mask >> i & 1]
        self.shown.append((says, there))
        self._mask = -1
        if rows:
            pick = self.picks.pop(0) if self.picks else there[-1]        # nothing said = Cancel
            assert pick in there, f"{pick!r} is not on show: {there}"
            self._picked = rows.index(pick)

    def run(self, body: bytes) -> "Game":
        ins_at = _decoded(bytes(body))
        pc, last, steps = 0, 0, 0
        while pc < len(body):
            steps += 1
            assert steps < 100000, "runaway body"
            ins = ins_at[pc]
            pc = ins.end
            if ins.op == 0x05:
                last = self._eval(_expression(bytes(body), ins.off))
            elif ins.op in (0x01, 0x02, 0x03):
                if ins.op == 0x01 or bool(last) == (ins.op == 0x03):
                    pc = D.jump_target(ins)
            elif ins.op == 0x04:
                break
            elif ins.op == 0x22:                     # Wait
                self._first_tick = False
            elif ins.op in (0x2D, 0x2E):             # DisableMove, EnableMove
                self.free = ins.op == 0x2E
            elif ins.op == 0x0B:
                edges = ins.switch().edges
                pc = next((e.target for e in edges if e.value == last), edges[-1].target)
            elif ins.op == 0x7C:                     # EnableDialogChoices
                self._mask = self._operand(body, ins)
            elif ins.op in (0x1F, 0x20, 0x95, 0x96):     # WindowSync, WindowAsync and with a speaker: the text id is last
                self._window(ins.args[-1])
            elif ins.op == 0x14 and ins.args[1] == 250:  # RunScriptSync on the player
                self.run(self.steps[self.at][ins.args[2]])
            elif ins.op == 0x14 and ins.args[1] in self.shared.get(self.at, ()):
                self.run(self.shared[self.at][ins.args[1]])
            elif ins.op == 0xDD:                     # RemoveParty
                who = self._operand(body, ins)
                self.places = [None if p == who else p for p in self.places]
            elif ins.op == 0x48:                     # AddItem
                self._add_item(*self._operands(body, ins))
            elif ins.op == 0x49:                     # RemoveItem
                self._take_item(*self._operands(body, ins))
            elif ins.op in (0xCE, 0xCF):             # AddGil, RemoveGil
                n = self._operand(body, ins)
                self.gil = min(9999999, self.gil + n % 2**32) if ins.op == 0xCE else max(0, self.gil - n)
            elif ins.op == 0xF4:                     # LearnAbility
                self.knows.add(tuple(self._operands(body, ins)))
            elif ins.op == 0x112:                    # SetCharacterEquipment
                self._wear(*self._operands(body, ins))
            elif ins.op == 0x113:                    # SetCharacterLevel
                self._set_level(*self._operands(body, ins))
            elif ins.op == 0x114:                    # SetCharacterExp: it can raise the level, and never lowers it
                who, self.exp[who] = self._operands(body, ins)
                while self.exp[who] >= _experience(self.level(who) + 1):
                    self.levels[who] = self.level(who) + 1
            elif ins.op in (0xF1, 0xF2):             # SetHP, SetMP: 9999 and 999 are all of it
                who, n = self._operands(body, ins)
                (self.hp if ins.op == 0xF1 else self.mp)[who] = min(n, self.most(who)[ins.op - 0xF1])
            elif ins.op == 0x2B:                     # Field
                assert not self._first_tick, "a warp in the first tick of a room: the engine drops it"
                return self.enter(self._operand(body, ins))
        return self

    def _operand(self, body: bytes, ins) -> int:
        """The first operand: a number, or what its expression comes to."""
        return self._operands(body, ins)[0]

    def _operands(self, body: bytes, ins) -> list:
        """Every operand: a number, or what its expression comes to."""
        pos, out = ins.off + (3 if ins.op >= 0x100 else 2), []           # past the opcode and the byte that says which
        for i, (arg, computed) in enumerate(zip(ins.args, ins.arg_is_expr)):
            if computed:
                text, pos = D.pretty_expr(body, pos)
                out.append(self._eval(text))
            else:
                pos += D.argsize(ins.op, i)
                out.append(arg)
        return out

    # -- the player -----------------------------------------------------------------------------
    def enter(self, room: int, entrance: "int | None" = None) -> "Game":
        """Arrive in ``room``. A door says by which entrance; a warp of the debug menu says nothing."""
        if entrance is not None:
            self["Global.Int16[2]"] = entrance
        assert room in self.rooms, f"field {room} is not there: a black screen"
        self.at, self.map, self._first_tick, self.free = room, bytearray(80), True, True
        self.trail.append(room)
        self.run(self.rooms[room])
        self._first_tick = False
        return self

    def flags(self, *indices) -> list:
        return [self[f"Global.Bit[{i}]"] for i in indices]


class Built(Game):
    """The same with the rooms of built mods: their scripts, and their windows as the English text file has them."""

    def __init__(self, *dists, party=(0,)):
        super().__init__(party=party)
        self.texts_of, self.menus, self.zones, self.doors, self.scenes, self.ates = {}, {}, {}, {}, {}, {}
        self.beats = {}
        for dist in dists:
            self.install(dist)

    def install(self, dist) -> "Built":
        for line in (Path(dist) / "DictionaryPatch.txt").read_text(encoding="utf-8").splitlines():
            if not line.startswith("FieldScene"):
                continue
            _word, room, *_borrowed, name, block = line.split()
            script = EbScript.from_bytes(next(Path(dist).rglob(f"us/EVT_{name}.eb.bytes")).read_bytes())
            self.rooms[int(room)] = _function(script, 0, 0)
            entries = [{f.tag: _function(script, e, f.tag) for f in script.entry(e).funcs}
                       for e in range(1, len(script.entries)) if not script.entry(e).empty]
            # what a talk (tag 3), a press or a step into a zone (3, 2) runs, where that opens a window
            self.menus[int(room)] = [e[tag] for e in entries for tag in (3, 2) if tag in e and _does(e[tag], 0x1F, 0x95)]
            self.zones[int(room)] = [e[0] for e in entries if 2 in e]
            self.doors[int(room)] = [e[2] for e in entries if 2 in e and _does(e[2], 0x2B)]
            # an entry that opens a window by itself: once is a scene, in a loop is the menu behind Press SELECT
            self.scenes[int(room)] = [e[0] for e in entries if list(e) == [0] and _does(e[0], 0x1F, 0x95)]
            self.ates[int(room)] = [e[1] for e in entries if list(e) == [0, 1] and _does(e[1], 0x1F, 0x95)]
            # what the room starts beside its Main_Init and is over in the same tick: an [[on_entry]] without a message
            # -- in the order in which Main_Init starts them, for that is the order in which the engine runs them
            started = [i.args[0] for i in D.iter_code(self.rooms[int(room)], 0, len(self.rooms[int(room)])) if i.op == 0x07]
            beats = {e: _function(script, e, 0) for e in range(1, len(script.entries))
                     if not script.entry(e).empty and [f.tag for f in script.entry(e).funcs] == [0]}
            order = sorted(beats, key=lambda e: started.index(e) if e in started else len(started))
            self.beats[int(room)] = [beats[e] for e in order if _at_once(beats[e])]
            self.shared[int(room)] = {e: _function(script, e, things.TAG) for e in range(1, len(script.entries))
                                      if _does(_function(script, e, things.TAG), things.SET_EXP)}
            self.steps[int(room)] = {tag: body for e in entries for tag, body in e.items() if tag > 3}
            mes = next(Path(dist).rglob(f"us/field/{block}.mes"), None)
            self.texts_of[int(room)] = {n: _window_text(e.text) for n, e in
                                        dialogue.parse_mes(mes.read_text(encoding="utf-8") if mes else "").items()}
        return self

    def enter(self, room, entrance=None):
        self.texts = self.texts_of.get(room, {})
        for start in self.zones.get(room, []):       # what a zone does when the room loads
            self.run(start)
        super().enter(room, entrance)
        if self.at == room:
            for beat in self.beats.get(room, []):
                self.run(beat)
        return self

    def talk(self, *rows, who=0) -> "Built":
        """Open the ``who``-th menu of the room, and answer. An answer that is never asked for is an error."""
        self.picks = list(rows)
        self.run(self.menus[self.at][who])
        assert self.picks == [], f"never asked for {self.picks}"
        return self

    def walk_out(self, door=0) -> "Built":
        """Walk into the ``door``-th exit of the room."""
        return self.run(self.doors[self.at][door])

    def watch(self, scene=0) -> "Built":
        """Let the ``scene``-th scene of the room play, if its story point has come."""
        return self.run(self.scenes[self.at][scene])

    def press_select(self, *rows) -> "Built":
        """Open the menu behind Press SELECT, and answer. It is one round of its loop: up to the jump back."""
        self.picks = list(rows)
        self.run(self.ates[self.at][0][:-3])
        assert self.picks == [], f"never asked for {self.picks}"
        return self


def _experience(level: int) -> int:
    return 16 * (level - 1) ** 2


#: What a script can ask about somebody.
_PERSON = {"flex(12,2)": lambda g, who, slot: g.gear.get(who, [NOTHING] * 5)[slot], "flex(13,1)": Game.level,
           "flex(14,1)": lambda g, who: g.exp.get(who, _experience(g.level(who))), "flex(15,1)": lambda g, n: _experience(n),
           "B_CURHP": lambda g, who: g.points(who)[0], "B_CURMP": lambda g, who: g.points(who)[1]}


@lru_cache(64)
def _decoded(body: bytes) -> dict:
    return {i.off: i for i in D.iter_code(body, 0, len(body))}


@lru_cache(4096)
def _expression(body: bytes, off: int) -> str:
    return D.pretty_expr(body, off + 1)[0]


def _does(body: bytes, *ops) -> bool:
    return any(i.op in ops for i in D.iter_code(body, 0, len(body)))


def _at_once(body: bytes) -> bool:
    """It opens no window, waits for nothing, leads nowhere and never goes back in its own code."""
    code = list(D.iter_code(body, 0, len(body)))
    return (not _does(body, 0x1F, 0x20, 0x95, 0x96, 0x22, 0x2B)
            and all((D.jump_target(i) or 0) >= i.end for i in code if i.op in (0x01, 0x02, 0x03)))


def _function(script, entry: int, tag: int) -> bytes:
    e = script.entry(entry)
    func = None if e.empty else e.func_by_tag(tag)
    return script.data[func.abs_start:func.abs_end] if func else b""


def _window_text(text: str) -> tuple:
    says, _, rows = text.partition("[CHOO]")
    return (dialogue.strip_tags(says).strip("\n"), [dialogue.strip_tags(r) for r in rows.split("\n")] if rows else [])
