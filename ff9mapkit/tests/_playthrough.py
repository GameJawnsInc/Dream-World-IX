"""Play emitted scripts through several rooms, for tests of what a SAVE holds when the player walks on.

:class:`Game` is one save and the rooms it is played in. Unlike :class:`_ebengine.Engine` its variables are BYTES, as the
engine keeps them (``EBin.GetVariableValueInternal`` / ``SetVariableValueInternal``): a word, a byte and a bit of the same
place see each other. The party has four places in order (``EventEngine.partyadd``, ``PARTYDELETE``). A window with rows
stops for the player: the next label of ``picks``, which has to be one of the rows on show. ``Field()`` ends the script
and runs the Main_Init of the room it leads to. An opcode that touches none of this does nothing."""
import re
from pathlib import Path

from ._ebengine import _ARITH, _wrap26
from ff9mapkit import dialogue
from ff9mapkit.eb import EbScript, disasm as D

NOBODY = 65535                                      # what PARTY_MEMBER says of an empty place
_SIZE = {"Byte": 1, "SByte": 1, "Int16": 2, "UInt16": 2, "Int24": 3, "UInt24": 3}
_COMPARE = {"B_LT": lambda a, b: a < b, "B_GT": lambda a, b: a > b, "B_LE": lambda a, b: a <= b,
            "B_GE": lambda a, b: a >= b, "B_EQ": lambda a, b: a == b, "B_NE": lambda a, b: a != b,
            "B_ANDAND": lambda a, b: bool(a) and bool(b), "B_OROR": lambda a, b: bool(a) or bool(b)}


class Game:
    """``rooms`` = {field id: its Main_Init}, ``texts`` = {text id: (what the window says, its rows)}."""

    def __init__(self, rooms=None, texts=None, party=(0,)):
        self.rooms, self.texts = dict(rooms or {}), dict(texts or {})
        self.save, self.map = bytearray(2048), bytearray(80)
        self.places = [*party, None, None, None, None][:4]
        self.at, self.trail = None, []
        self.picks, self.shown = [], []
        self._mask, self._picked = -1, 0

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
        return self[x] if isinstance(x, str) else x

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
                assert sysvar.group(1) in ("2", "9"), f"no rule for {tok}"
                st.append(1 if sysvar.group(1) == "2" else self._picked)     # 2 = the player can walk
            elif tok == "flex(10,1)":                # PARTY_MEMBER
                who = self.places[self._value(st.pop())]
                st.append(NOBODY if who is None else who)
            elif tok == "B_NOT":
                st.append(int(not self._value(st.pop())))
            elif tok in ("B_LET", "B_OR_LET"):
                value, ref = self._value(st.pop()), st.pop()
                self[ref] = value | self[ref] if tok == "B_OR_LET" else value
                st.append(value)
            elif tok == "B_PARTYADD":
                st.append(int(self._join(self._value(st.pop()))))
            else:
                b, a = self._value(st.pop()), self._value(st.pop())
                rule = _ARITH.get(tok) or _COMPARE.get(tok)
                assert rule, f"no rule for {tok!r} in {text!r}"
                st.append(_wrap26(int(rule(a, b))))
        return self._value(st[-1])

    def _join(self, who: int) -> bool:
        """``partyadd``: True = it failed."""
        if who in self.places:
            return False
        if who >= NOBODY or None not in self.places:
            return True
        self.places[self.places.index(None)] = who
        return False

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
        ins_at = {i.off: i for i in D.iter_code(body, 0, len(body))}
        pc, last, steps = 0, 0, 0
        while pc < len(body):
            steps += 1
            assert steps < 100000, "runaway body"
            ins = ins_at[pc]
            pc = ins.end
            if ins.op == 0x05:
                last = self._eval(D.pretty_expr(body, ins.off + 1)[0])
            elif ins.op in (0x01, 0x02, 0x03):
                if ins.op == 0x01 or bool(last) == (ins.op == 0x03):
                    pc = D.jump_target(ins)
            elif ins.op == 0x04:
                break
            elif ins.op == 0x0B:
                edges = ins.switch().edges
                pc = next((e.target for e in edges if e.value == last), edges[-1].target)
            elif ins.op == 0x7C:                     # EnableDialogChoices
                self._mask = self._operand(body, ins)
            elif ins.op in (0x1F, 0x95):             # WindowSync, WindowSyncEx: the text id comes last
                self._window(ins.args[-1])
            elif ins.op == 0xDD:                     # RemoveParty
                who = self._operand(body, ins)
                self.places = [None if p == who else p for p in self.places]
            elif ins.op == 0x2B:                     # Field
                return self.enter(self._operand(body, ins))
        return self

    def _operand(self, body: bytes, ins) -> int:
        """The first operand: a number, or what its expression comes to."""
        return self._eval(D.pretty_expr(body, ins.off + 2)[0]) if ins.arg_is_expr[0] else ins.args[0]

    # -- the player -----------------------------------------------------------------------------
    def enter(self, room: int, entrance: "int | None" = None) -> "Game":
        """Arrive in ``room``. A door says by which entrance; a warp of the debug menu says nothing."""
        if entrance is not None:
            self["Global.Int16[2]"] = entrance
        assert room in self.rooms, f"field {room} is not there: a black screen"
        self.at, self.map = room, bytearray(80)
        self.trail.append(room)
        return self.run(self.rooms[room])

    def flags(self, *indices) -> list:
        return [self[f"Global.Bit[{i}]"] for i in indices]


class Built(Game):
    """The same with the rooms of built mods: their scripts, and their windows as the English text file has them."""

    def __init__(self, *dists, party=(0,)):
        super().__init__(party=party)
        self.texts_of, self.menus, self.zones = {}, {}, {}
        for dist in dists:
            self.install(dist)

    def install(self, dist) -> "Built":
        for line in (Path(dist) / "DictionaryPatch.txt").read_text(encoding="utf-8").splitlines():
            if not line.startswith("FieldScene"):
                continue
            _word, room, *_borrowed, name, block = line.split()
            script = EbScript.from_bytes(next(Path(dist).rglob(f"us/EVT_{name}.eb.bytes")).read_bytes())
            self.rooms[int(room)] = _function(script, 0, 0)
            # what a talk (tag 3), a press or a step into a zone (3, 2) runs, where that opens a window
            self.menus[int(room)] = [body for e in range(1, len(script.entries)) for tag in (3, 2)
                                     for body in [_function(script, e, tag)]
                                     if any(i.op in (0x1F, 0x95) for i in D.iter_code(body, 0, len(body)))]
            self.zones[int(room)] = [_function(script, e, 0) for e in range(1, len(script.entries))
                                     if _function(script, e, 2)]
            mes = next(Path(dist).rglob(f"us/field/{block}.mes"), None)
            self.texts_of[int(room)] = {n: _window_text(e.text) for n, e in
                                        dialogue.parse_mes(mes.read_text(encoding="utf-8") if mes else "").items()}
        return self

    def enter(self, room, entrance=None):
        self.texts = self.texts_of.get(room, {})
        for start in self.zones.get(room, []):       # what a zone does when the room loads
            self.run(start)
        return super().enter(room, entrance)

    def talk(self, *rows, who=0) -> "Built":
        """Open the ``who``-th menu of the room, and answer. An answer that is never asked for is an error."""
        self.picks = list(rows)
        self.run(self.menus[self.at][who])
        assert self.picks == [], f"never asked for {self.picks}"
        return self


def _function(script, entry: int, tag: int) -> bytes:
    e = script.entry(entry)
    func = None if e.empty else e.func_by_tag(tag)
    return script.data[func.abs_start:func.abs_end] if func else b""


def _window_text(text: str) -> tuple:
    says, _, rows = text.partition("[CHOO]")
    return (dialogue.strip_tags(says).strip("\n"), [dialogue.strip_tags(r) for r in rows.split("\n")] if rows else [])
