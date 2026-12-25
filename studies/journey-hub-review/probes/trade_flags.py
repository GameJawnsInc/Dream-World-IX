"""A sketch for ../ARCHITECTURE.md: a hub that TRADES story flags. Coming home puts the flags of the story into a saved list,
*Continue* takes them out again, so every story has the whole range to itself.

    python studies/journey-hub-review/probes/trade_flags.py           # about 40 seconds
    python studies/journey-hub-review/probes/trade_flags.py 120       # two minutes of random visits

Nothing of this is in the kit. The sketch replaces four functions of ff9mapkit.home in memory, builds a hub of fourteen
stories with the kit's own code and plays random visits with tests/_playthrough.py (no FF9 install), against a model that
has a separate set of flags for each story. Then it breaks the sketch on purpose, three ways, and each has to be noticed.

The lists are Memoria's gScriptVector, which the kit's `persist` tables use. Their rules are the engine's
(studies/persistent-tables/PLAN.md): a write one past the end grows a list, one further out is dropped, and a list that
is not there reads 0.
"""
from __future__ import annotations

import random
import re
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import hub_growth as H                                          # beside this file; puts the kit on the path
import pytest

from ff9mapkit import flags, home, journey
from ff9mapkit.content import behavior, event, region
from ff9mapkit.eb import EbScript, disasm as D, edit, opcodes
from tests import _playthrough
from tests.test_home_hub import HUB_ID

LISTS = 6_500_000                                               # the list of home; + 1 = of the first story, and so on
AT = "Map.Int24[40]"                                            # which list the hub is trading with
PUT, TAKE, EMPTY = 200, 201, 202                                # functions of the player in the hub's room
_CELL = rf"{re.escape(AT)} const\((\d+)\) B_VECTOR"


class Player(_playthrough.Built):
    """The stand-in player, with the engine's saved lists."""

    def __init__(self, *rooms, **kw):
        self.lists, self.ran = {}, 0
        super().__init__(*rooms, **kw)

    def _eval(self, text):
        self.ran += 1
        if "B_VECTOR" not in text:
            return super()._eval(text)
        text, cells = text.strip("{} "), self.lists.get(self[AT])
        if m := re.fullmatch(rf"{re.escape(AT)} B_VECTOR_SIZE const\((\d+)\) B_LET B_EXPR_END", text):
            n, cells = int(m[1]), self.lists.setdefault(self[AT], [])
            cells[:] = (cells + [0] * n)[:n]
        elif m := re.fullmatch(rf"{_CELL} (Global\.UInt16\[\d+\]) B_LET B_EXPR_END", text):
            if cells is not None and int(m[1]) < len(cells):
                cells[int(m[1])] = self[m[2]]
        elif m := re.fullmatch(rf"(Global\.UInt16\[\d+\]) {_CELL} B_LET B_EXPR_END", text):
            self[m[1]] = cells[int(m[2])] if cells is not None and int(m[2]) < len(cells) else 0
        else:
            raise AssertionError(f"no rule for {text!r}")
        return 0


# ---------------------------------------------------------------- the sketch
def pieces(words, broken=""):
    """What puts the flags at ``words`` (two bytes each) into the list ``AT`` names, takes them out, and clears them."""
    put = home._set(f"{AT} B_VECTOR_SIZE", f"const({len(words)})") + b"".join(
        home._set(f"{AT} const({i}) B_VECTOR", f"Global.UInt16[{b}]")
        for i, b in enumerate(words) if not (broken == "forgets two flags in the middle" and i == len(words) // 2))
    take = b"".join(home._set(f"Global.UInt16[{b}]", f"{AT} const({i}) B_VECTOR") for i, b in enumerate(words))
    empty = b"" if broken == "a start clears nothing" else b"".join(region.set_var(region.GLOB_UINT16, b, 0) for b in words)
    return put, take, empty


@contextmanager
def sketch(words, broken=""):
    """The kit with a hub that trades. Every story then has the same flags, from the first one on."""
    patch = pytest.MonkeyPatch()
    keep, give = home.keep_body, home.give_back_body
    put, take, _empty = pieces(words, broken)

    def at(rpn):                                                # home is list 0
        return home._set(AT, behavior._cnum(LISTS), rpn, "B_PLUS")

    def do(tag):
        return opcodes.run_script_sync(2, 250, tag)

    def arrival(stories):
        ended = region.cond_cmp(region.GLOB_INT16, region.FIELD_ENTRANCE_IDX, home.END_ENTRANCE, ">=")
        entrance = f"Global.Int16[{region.FIELD_ENTRANCE_IDX}]"
        story = b"".join(region.if_block(home._in(s.record), keep(s.record) + region.if_block(
            ended, region.set_var(region.GLOB_BOOL, s.record.finished, 1))) for s in stories)
        trade = (at(f"Global.Byte[{home.CURRENT_BYTE}] const({home.AWAY}) B_MINUS") + put + at("const(0)") + take
                 + give(home.HOME) + region.set_var(region.GLOB_BYTE, home.CURRENT_BYTE, 0))
        return (story + region.if_block(ended, home._set(entrance, entrance, f"const({home.END_ENTRANCE})", "B_MINUS"))
                + region.if_block(region.cond_truthy(region.GLOB_BOOL, home.AWAY_FLAG), trade)
                + region.set_var(region.GLOB_BOOL, flags.JOURNEY_START_FLAG, 1))

    def begin(story, before=b""):
        return (before + keep(home.HOME) + at("const(0)") + do(PUT) + do(EMPTY)
                + region.set_var(region.GLOB_BOOL, story.record.under_way, 0)
                + region.set_var(region.GLOB_BYTE, home.CURRENT_BYTE, story.record.here)
                + event.warp(story.entry, story.entrance, fade=True))

    def go_on(story, before=b""):
        rec = story.record
        return (before + keep(home.HOME) + at("const(0)") + do(PUT)
                + at(f"const({rec.number if broken != 'Continue takes the wrong list' else 1})") + do(TAKE)
                + give(rec) + region.set_var(region.GLOB_BYTE, home.CURRENT_BYTE, rec.here)
                + home._set(f"Global.Int16[{region.FIELD_ENTRANCE_IDX}]", f"Global.Int16[{rec.entrance}]")
                + region.field_to_var(region.GLOB_UINT16, rec.room))

    def windows(_journeys, plans):
        return {f: (flags.FIRST_SAFE_FLAG, flags.FIRST_SAFE_FLAG + len(p.rows) * p.flags_per_field - 1, p.flags_per_field)
                for f, (p, _dir) in plans.items()}

    lint = journey.lint_manifest                                # which still counts on divided flags

    def checked(*a, **k):
        errors, warnings = lint(*a, **k)
        return [e for e in errors if "story flags run out" not in e], warnings

    for name, new in (("arrival_body", arrival), ("begin_body", begin), ("continue_body", go_on),
                      ("clear_body", lambda _clears: b"")):     # a start finds every flag at 0 already
        patch.setattr(home, name, new)
    patch.setattr(journey, "_flag_windows", windows)
    patch.setattr(journey, "lint_manifest", checked)
    try:
        yield
    finally:
        patch.undo()


def built(root: Path, stories: int, rooms: int, words, broken=""):
    """The hub of the sketch, installed -> (the player in it, the size of the hub's script)."""
    names = [f"s{k:02}" for k in range(stories)]
    menu = "".join(f'\n[[npc]]\nname = "k{k}"\nmodel = 220\npos = [{k * 60 - 300}, -400]\n\n[[journey_menu]]\nnpc = "k{k}"\n'
                   f'journeys = {names[k:k + 7]}\n'.replace("'", '"') for k in range(0, stories, 7))    # seven to a menu
    with sketch(words, broken):
        dists, _windows = H.release(root, [(n, rooms) for n in names], menu=menu)
    for p in dists[-1].rglob("*.eb.bytes"):
        data = p.read_bytes()
        script = EbScript.from_bytes(data)
        player = next(i for i, e in enumerate(script.entries) if not e.empty and any(
            ins.op == 0x2C for f in e.funcs for ins in D.iter_code(script.data[f.abs_start:f.abs_end], 0,
                                                                   f.abs_end - f.abs_start)))          # DefinePlayerCharacter
        for tag, body in zip((PUT, TAKE, EMPTY), pieces(words, broken)):
            data = edit.add_function(data, player, tag, body + opcodes.RETURN)
        p.write_bytes(data)
    return Player(*dists).enter(HUB_ID, 0), len(data)


# ---------------------------------------------------------------- playing it
def visits(game, stories: int, rooms: int, words, seconds: float, seed=7) -> int:
    """Random visits: begin, go on, start over; every flag gets a random value; come home. Raises at the first wrong one."""
    dice, until, count = random.Random(seed), time.time() + seconds, 0
    left: dict = {}                                             # {story: the flags that the player left it with}

    def now() -> bytes:
        return b"".join(game.save[w:w + 2] for w in words)

    def play():
        for w in words:
            game.save[w:w + 2] = dice.randbytes(2)

    while time.time() < until:
        s, at_home = dice.randrange(stories), now()
        again = s in left and dice.random() < .15
        rows = () if s not in left else ("Start over", "Yes, start over") if again else ("Continue",)
        game.talk(f"S{s:02}", *rows, who=s // 7)
        assert now() == (bytes(2 * len(words)) if again or s not in left else left[s]), f"visit {count}: wrong flags in story {s}"
        play()
        left[s] = now()
        game.enter(6000 + 40 * s + dice.randrange(rooms), dice.randint(0, 9)).enter(HUB_ID, 0)
        assert now() == at_home, f"visit {count}: home has other flags than before"
        play()
        count += 1
    return count


def main() -> int:
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 25
    patch = pytest.MonkeyPatch()
    _playthrough.stand_in(patch)
    first, kit = flags.FIRST_SAFE_FLAG // 8, flags.JOURNEY_START_FLAG // 8
    everything = [b for b in range(4, home.Record(14).base, 2) if b != kit]        # up to the records; one is the kit's own
    ok = True
    try:
        with tempfile.TemporaryDirectory(prefix="trade-flags-") as d:
            root = Path(d)
            for rooms, words, what in ((4, everything, "every flag of the game and the kit"),
                                       (16, list(range(first, first + 16 * 8, 2)), "the flags of a story of 16 rooms")):
                bare = built(root / f"bare{rooms}", 14, rooms, [])[1]
                game, size = built(root / f"{rooms}", 14, rooms, words)
                before = game.ran
                game.talk("S01")
                print(f"14 stories of {rooms} rooms, trading {what} ({len(words) * 16}): the hub's script has {size} bytes, "
                      f"{size - bare} of them the trade (a script can have about {edit.EB_FILE_BUDGET}); a pick runs "
                      f"{game.ran - before} statements")
            game, _size = built(root / "play", 14, 4, everything)
            print(f"{visits(game, 14, 4, everything, seconds)} random visits: every story had its own flags, and so had home")
            for broken in ("Continue takes the wrong list", "forgets two flags in the middle", "a start clears nothing"):
                game, _size = built(root / broken.replace(" ", ""), 4, 2, everything, broken)
                try:
                    n = visits(game, 4, 2, everything, 5)
                    ok = False
                    print(f"broken on purpose, {broken}: NOT noticed in {n} visits")
                except AssertionError as e:
                    print(f"broken on purpose, {broken}: noticed ({e})")
    finally:
        patch.undo()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
