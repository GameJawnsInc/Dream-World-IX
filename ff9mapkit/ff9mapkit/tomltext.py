"""Change a TOML file as TEXT: what a change does not touch keeps its bytes, its order and its comments.

Python reads TOML and writes none, and a writer of the whole file loses what its author wrote around the values. A
:class:`Doc` knows the file statement by statement. It can take statements out, give them another value and put lines in.
:func:`edited` then reads the result back: it has to say exactly what the same change to the parsed file says, or there is
no result at all. So an edit that a file's layout defeats is refused instead of guessed at.

Nothing here writes a file. Where a change is worked out on the result of another one, :func:`as_if` lets the kit read the
files as they will be.
"""
from __future__ import annotations

import os
import re
import tomllib
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

_NAME = r"""(?:[A-Za-z0-9_-]+|"[^"\n]*"|'[^'\n]*')"""
_PATH = rf"({_NAME}(?:[ \t]*\.[ \t]*{_NAME})*)"
_KEY = re.compile(rf"\s*{_PATH}\s*=")
_HEAD = re.compile(rf"\s*\[\[?\s*{_PATH}\s*\]\]?\s*(?:#.*)?$")


@dataclass(frozen=True)
class Item:
    """One statement: the header of a table, or a key with its whole value. ``path`` = what it is about, ``("journey",
    "seed", "party")``; ``nth`` = the how-manieth ``[[row]]`` of its topmost table. It stands in the lines ``start`` to
    ``code``, and a comment behind it that goes on below runs to ``end``."""
    head: bool
    path: tuple
    nth: int
    start: int
    code: int
    end: int


class Doc:
    """A TOML file that can lose statements and gain lines, while everything else keeps its bytes."""

    def __init__(self, text: str):
        self.text, self.eol = text, "\r\n" if "\r\n" in text else "\n"
        self.lines = re.findall(r"[^\n]*\n|[^\n]+", text)
        self.items: list = []
        self.gone: set = set()                       # line numbers
        self.put: dict = {}                          # line number -> lines to write in front of it
        table, rows, i = (), Counter(), 0
        while i < len(self.lines):
            line = self.lines[i].rstrip("\r\n")
            head = _HEAD.match(line)
            key = None if head else _KEY.match(line)
            if not head and not key:
                i += 1
                continue
            parts, code = tuple(p.strip("\"'") for p in re.findall(_NAME, (head or key)[1])), i + 1
            if head:
                table = parts
                rows[table] += 1
            else:
                code = self._value_end(i)
            self.items.append(Item(bool(head), table if head else table + parts, max(0, rows[table[:1]] - 1), i, code,
                                   self._hanging(i, code)))
            i = self.items[-1].end
        self._floor = {b.start: a.end for a, b in zip(self.items, self.items[1:])}   # what is said of the one before

    def _value_end(self, i: int) -> int:
        for k in range(i + 1, len(self.lines) + 1):
            try:
                tomllib.loads("".join(self.lines[i:k]))
                return k
            except tomllib.TOMLDecodeError:
                continue
        return i + 1

    def _comment_at(self, i: int, code: int) -> int:
        """The column where the comment behind the statement in these lines begins, or 0."""
        text = "".join(self.lines[i:code])
        for m in re.finditer("#", text):
            try:
                if tomllib.loads(text[:m.start()]) == tomllib.loads(text):
                    return m.start() - (text.rfind("\n", 0, m.start()) + 1)
            except tomllib.TOMLDecodeError:
                continue
        return 0

    def _hanging(self, i: int, code: int) -> int:
        """Where the comment behind a statement ends: lines below go on with it when they begin in the same column."""
        at, end = self._comment_at(i, code), code
        while at and end < len(self.lines) and re.match(rf"\s{{{at}}}#", self.lines[end]):
            end += 1
        return end

    def about(self, *path, nth: int = 0) -> list:
        """Every statement about ``path`` that is still there: its header, its keys, the tables in it."""
        return [t for t in self.items if t.path[:len(path)] == path and t.nth == nth and t.start not in self.gone]

    def above(self, item: Item) -> int:
        """The line where the comment right above a statement begins, or the statement itself."""
        k, floor = item.start, self._floor.get(item.start, 0)
        while k > floor and k - 1 not in self.gone and self.lines[k - 1].lstrip().startswith("#"):
            k -= 1
        return k

    def lines_about(self, *path, nth: int = 0, above: bool = True) -> set:
        """The lines where the file speaks of ``path``: its statements, the comments above them (above the first one only
        with ``above``), and a block of comments below, unless that stands right above something else."""
        mine, out = self.about(*path, nth=nth), set()
        starts = {t.start for t in mine}
        for a, b in zip(self.items, [*self.items[1:], None]):
            if a.start not in starts:
                continue
            stop = len(self.lines) if b is None else b.start if b.start in starts else self.above(b)
            end = max([k + 1 for k in range(a.end, stop) if self.lines[k].strip()], default=a.end)
            bare = a.start in out or (a is mine[0] and not above)
            out |= set(range(a.start if bare else self.above(a), end))
        return out

    def drop(self, item: Item) -> list:
        """Take a statement out, and return what was said about it: the comments above, behind and below it."""
        first, at = self.above(item), self._comment_at(item.start, item.code)
        behind = [self.lines[item.code - 1][at:]] if at else []
        self.gone |= set(range(first, item.end))
        return [ln.strip() for ln in (*self.lines[first:item.start], *behind, *self.lines[item.code:item.end])]

    def replace(self, item: Item, value) -> None:
        """Give a key another value. Its spacing and the comment behind it stay."""
        at = self._comment_at(item.start, item.code)
        self.gone |= set(range(item.start, item.code))
        self.insert(item.start, [re.match(rf"\s*{_PATH}\s*=[ \t]*", self.lines[item.start])[0] + fmt(value)
                                 + (f"   {self.lines[item.code - 1][at:].rstrip()}" if at else "")])

    def set(self, table: tuple, key: str, value, *, nth: int = 0) -> None:
        """Give ``key`` of a table that has a header another value. None takes it out, and a new one goes below the table's
        other keys."""
        have = self.about(*table, key, nth=nth)
        if value is not None and len(have) == 1 and not have[0].head:
            return self.replace(have[0], value)
        for t in have:
            self.drop(t)
        if value is not None:
            self.insert(self.own_end(table, nth=nth), [f"{key} = {fmt(value)}"])

    def set_top(self, key: str, value) -> None:
        """Give a key that stands above every table a value. A new one goes below the others there, or else in front of the
        first table and of what is said about that."""
        top = self.items[:next((i for i, t in enumerate(self.items) if t.head), len(self.items))]
        have = next((t for t in top if t.path == (key,)), None)
        if have is not None:
            return self.replace(have, value)
        line = f"{key} = {fmt(value)}"
        if top:
            return self.insert(top[-1].end, [line])
        at = self.above(self.items[0]) if self.items else len(self.lines)
        self.insert_table(at, [line], above=at > 0 and bool(self.lines[at - 1].strip()))

    def tell(self, want: dict) -> None:
        """Give every key the value that it has in ``want``: the parsed file with other values under the same keys, in the
        same rows. What says so already keeps its bytes."""
        have, rows, table = tomllib.loads(self.text), {}, ()

        def at(node, path):
            for i, part in enumerate(path):
                node = node[part]
                if isinstance(node, list) and path[:i + 1] in rows:
                    node = node[rows[path[:i + 1]]]
            return node

        for t in self.items:
            if t.head:
                table = t.path
                if self.lines[t.start].lstrip().startswith("[["):
                    rows[table] = rows.get(table, -1) + 1
                    for deeper in [p for p in rows if len(p) > len(table) and p[:len(table)] == table]:
                        del rows[deeper]                 # they begin again in a new row
                continue
            try:
                now, then = at(have, t.path), at(want, t.path)
            except (KeyError, IndexError, TypeError):
                raise _refused(f"{'.'.join(t.path)} is not where it was") from None
            if now != then and not self._in_place(t, now, then):
                self.replace(t, then)

    def _in_place(self, item: Item, now, then) -> bool:
        """Give a key another value by changing only the texts and the whole numbers in it, so that a list keeps its lines
        and the comments between them. False = that is not all that differs."""
        said = "".join(self.lines[item.start:item.code])
        for a, b in {(a, b) for a, b in zip(_all(now, str), _all(then, str)) if a != b}:
            said = said.replace(fmt(a), fmt(b))
        said = _other_numbers(said, _all(now, int), _all(then, int))
        if tomllib.loads(said) != tomllib.loads(f"{_KEY.match(said)[0]} {fmt(then)}"):
            return False
        self.gone |= set(range(item.start, item.code))
        self.insert(item.start, said.splitlines())
        return True

    def own_end(self, table: tuple, *, nth: int = 0) -> int:
        """The line below the last key that stands under the table's own header, before any table in it."""
        at = next((i for i, t in enumerate(self.items) if t.head and t.path == table and t.nth == nth), None)
        if at is None:
            raise _refused(f"[{'.'.join(table)}] has no header of its own")
        while at + 1 < len(self.items) and not self.items[at + 1].head:
            at += 1
        return self.items[at].end

    def insert(self, at: int, lines: list) -> None:
        self.put.setdefault(at, []).extend(ln + self.eol for ln in lines)

    def insert_table(self, at: int, lines: list, *, above: bool = True) -> None:
        """Lines that stand by themselves, with an empty one below and, unless what is ``above`` is about them, above."""
        behind = next((ln for i, ln in enumerate(self.lines) if i >= at and i not in self.gone), "")
        self.insert(at, [*([""] if above else []), *lines, *([""] if behind.strip() else [])])

    def result(self) -> str:
        out: list = []
        for i in range(len(self.lines) + 1):
            if i in self.put:
                if out and not out[-1].endswith("\n"):
                    out[-1] += self.eol
                out += self.put[i]
            if i < len(self.lines) and i not in self.gone:
                if not self.lines[i].strip() and i - 1 in self.gone and not (out and out[-1].strip()):
                    continue                         # what was taken out stood between two blank lines: one is enough
                out.append(self.lines[i])
        text = "".join(out)
        return text if len(self.lines) - 1 not in self.gone else text.rstrip("\r\n") + self.eol


_AS_IF: ContextVar = ContextVar("as_if", default={})     # {a file's real path: the text it is to have}


@contextmanager
def as_if(edits):
    """Read files as if ``edits``, ``[(path, its text now, its text then)]``, had been made. For this thread only, and only by
    :func:`read` and :func:`ff9mapkit.tomlcache.load_toml`."""
    token = _AS_IF.set({**_AS_IF.get(), **{os.path.realpath(path): then for path, _now, then in edits}})
    try:
        yield
    finally:
        _AS_IF.reset(token)


def then(path) -> "str | None":
    """What a file is to say by :func:`as_if`. None = what it says."""
    edits = _AS_IF.get()
    return edits.get(os.path.realpath(path)) if edits else None


def read(path) -> str:
    """A file as it is, its line ends too."""
    if (text := then(path)) is not None:
        return text
    with open(Path(path), encoding="utf-8", newline="") as fh:
        return fh.read()


def _refused(why: str) -> ValueError:
    return ValueError(f"this file is written in a way that can't be edited safely here ({why}). Nothing was written.")


def _all(value, kind) -> list:
    """Every text (``str``) or whole number (``int``) in a value, in the order it is written."""
    if isinstance(value, (dict, list)):
        return [t for v in (value.values() if isinstance(value, dict) else value) for t in _all(v, kind)]
    return [value] if type(value) is kind else []


_NUMBER = re.compile(r'''"""(?:\\.|[^\\])*?"""|\'{3}.*?\'{3}|"(?:\\.|[^"\\\n])*"|'[^'\n]*'|#[^\n]*|'''     # (texts, comments)
                     r'(?<![\w.+-])(?P<n>[+-]?(?:0x[\da-fA-F_]+|0o[0-7_]+|0b[01_]+|\d[\d_]*))(?![\w.:-]|[ \t]*=)', re.S)


def _other_numbers(said: str, now: list, then: list) -> str:
    """The text of a key and its value with other whole numbers in it, one for one; as it is where the two don't pair up."""
    at = [m for m in _NUMBER.finditer(said) if m["n"]]
    if len(now) != len(then) or [int(m["n"], 0) for m in at] != now:
        return said
    for m, a, b in reversed(list(zip(at, now, then))):
        if a != b:
            said = f"{said[:m.start()]}{b}{said[m.end():]}"
    return said


def fmt(value) -> str:
    """``value`` as it is written in a TOML file."""
    from .editor.model import _fmt_value
    return _fmt_value(value)


def changed_lines(edits, root) -> str:
    """Every line that changes, file by file. ``edits`` = ``[(path, its text now, its text then)]``, None now for a new one."""
    import difflib
    from .hub import _relpath
    L: list = []
    for path, before, after in edits:
        name = _relpath(path, root)
        L += ["", *difflib.unified_diff((before or "").splitlines(), after.splitlines(), name if before is not None else "(new)",
                                        name, lineterm="", n=2)]
    return "\n".join(L)


def edited(doc: Doc, want: dict) -> str:
    """The text of ``doc`` once it says ``want``, which is the parsed file with the same change made to it. The text as it
    was when it says that already. Raises :class:`ValueError` when the edit came out as something else."""
    if want == tomllib.loads(doc.text):
        return doc.text
    after = doc.result()
    try:
        ok, why = tomllib.loads(after) == want, "the result would say something else"
    except tomllib.TOMLDecodeError as e:
        ok, why = False, str(e)
    if not ok:
        raise _refused(why)
    return after
