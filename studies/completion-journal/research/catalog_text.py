"""catalog_text.py -- edit ``journal_catalog.toml`` in place, keeping everything you did not change.

The journal editor (``journal_editor.py``) saves through this module. The catalog is hand-written
TOML full of comments that carry the evidence for its numbers, so a save may never re-serialise the
file: every edit here touches only the lines it must -- one string literal, one beat block, one entry
block -- and leaves comments, alignment, blank lines and line endings exactly as they were.

No ``tomlkit`` dependency: the catalog uses a small, fixed grammar (``[[section]]``,
``[[section.beat]]``, ``[[entry]]``, ``[[deferred]]`` blocks of ``key = value`` lines with trailing
and indented continuation comments), and :class:`CatalogText` refuses anything outside it rather
than guess.

A save is only written after :func:`verify` re-reads the result and finds exactly the requested
changes and nothing else (``journal_editor.save``) -- the writer is checked by the reader the game
pipeline uses, never trusted.

The change set (JSON from the editor page)::

    {"sections": {"<id>": {"title": str, "objective": str,
                           "beats": {"<enter>": "<objective>", ...}}},   # beats: the WHOLE set
     "entries":  {"<id>": {"title": str, "detail": str,
                           "missable": null | {"close_sc": int, "confidence": str}}},
     "add":      [{"bit": int, "section": str, "title": str, "detail": str, "missable": ...}],
     "remove":   ["<entry id>", ...],
     "defer":    [{"bit": int, "why": str}, ...],     # add a deferral, or change its reason
     "undefer":  [int, ...]}

Every key is optional; a field left out is left alone. An empty beat objective deletes the beat.
Adding a row for a deferred bit drops the deferral (the lint refuses a stale one).
"""
from __future__ import annotations

import json
import re
import unicodedata

_HDR = re.compile(r"^\[\[([A-Za-z_][\w.]*)\]\]\s*(#.*)?$")
_CONT = re.compile(r"^\s+#")                       # an indented continuation comment
_STR = re.compile(r'^("(?:[^"\\\n]|\\.)*"|\'[^\'\n]*\')(.*)$')
_TABLE = re.compile(r"^(\{[^}\n]*\})(.*)$")
_INT = re.compile(r"^(-?\d+)\b")

KNOWN_TABLES = ("section", "section.beat", "entry", "deferred")
ENTRY_KEY_WIDTH = 9                                 # `id       = ` -- the seeded rows' alignment


class CatalogFormatError(ValueError):
    """The text uses TOML this writer does not understand; it refuses rather than guess."""


def clean(value) -> str:
    """One display line: no tabs or newlines (the JournalPatch grammar is TAB-separated), no
    control characters, no leading or trailing spaces."""
    s = str(value or "").replace("\t", " ").replace("\r", " ").replace("\n", " ")
    s = "".join(ch for ch in s if unicodedata.category(ch)[0] != "C")
    return s.strip()


def toml_str(value: str) -> str:
    """A TOML basic string. JSON's escapes are a subset of TOML's, and :func:`clean` has already
    removed every character JSON would leave unescaped that TOML forbids (DEL and the C1 range)."""
    return json.dumps(clean(value), ensure_ascii=False)


def toml_missable(m: dict) -> str:
    return f'{{ close_sc = {int(m["close_sc"])}, confidence = {toml_str(m["confidence"])} }}'


class Chunk:
    """A header block (``kind='block'``: its header line plus its key lines and their indented
    continuation comments) or the trivia between blocks (blank lines and column-0 comments)."""
    __slots__ = ("kind", "table", "lines")

    def __init__(self, kind: str, table, lines: list):
        self.kind, self.table, self.lines = kind, table, lines

    # ---- reading
    def key_index(self, key: str):
        pat = re.compile(rf"^\s*{re.escape(key)}\s*=")
        for i, ln in enumerate(self.lines[1:], 1):
            if pat.match(ln):
                return i
        return None

    def raw_value(self, key: str):
        i = self.key_index(key)
        if i is None:
            return None
        return self.lines[i].split("=", 1)[1].strip()

    def string(self, key: str):
        raw = self.raw_value(key)
        if raw is None:
            return None
        m = _STR.match(raw)
        return json.loads(m.group(1)) if m and m.group(1).startswith('"') else (
            m.group(1)[1:-1] if m else None)

    def integer(self, key: str):
        raw = self.raw_value(key)
        m = _INT.match(raw or "")
        return int(m.group(1)) if m else None

    @property
    def ident(self):
        return self.string("id")

    # ---- writing
    def _span_end(self, i: int) -> int:
        """Index one past line ``i`` and its indented continuation comments."""
        j = i + 1
        while j < len(self.lines) and _CONT.match(self.lines[j]):
            j += 1
        return j

    def _key_prefix(self, key: str) -> str:
        if self.table == "entry":
            return f"{key:<{ENTRY_KEY_WIDTH - 1}} = "
        return f"{key} = "

    def set_value(self, key: str, literal: str, *, kind: str, after: tuple) -> None:
        """Replace ``key``'s value literal (keeping its trailing comment), or insert the key after
        the last present key of ``after`` (or at the end of the block)."""
        i = self.key_index(key)
        if i is not None:
            head, rest = self.lines[i].split("=", 1)
            lead = rest[:len(rest) - len(rest.lstrip())]
            body = rest.lstrip()
            m = (_TABLE if kind == "table" else _STR).match(body)
            if not m:
                raise CatalogFormatError(f"[[{self.table}]] {self.ident or ''}: cannot read the "
                                         f"value of {key!r}: {self.lines[i]!r}")
            tail = m.group(2)
            c = re.match(r"^(\s+)(#.*)$", tail)
            if c:       # keep a trailing comment in its column, so its continuation lines still align
                start = len(head) + 1 + len(lead)
                col = start + len(m.group(1)) + len(c.group(1))
                tail = " " * max(1, col - start - len(literal)) + c.group(2)
            self.lines[i] = f"{head}={lead}{literal}{tail}"
            return
        at = len(self.lines)
        for k in after:
            ki = self.key_index(k)
            if ki is not None:
                at = self._span_end(ki)
                break
        self.lines.insert(at, self._key_prefix(key) + literal)

    def delete_key(self, key: str) -> None:
        i = self.key_index(key)
        if i is not None:
            del self.lines[i:self._span_end(i)]


def _parse(lines: list) -> list:
    chunks, cur = [], Chunk("trivia", None, [])

    def close(c):
        if c.kind == "block":
            k = len(c.lines)
            while k > 1 and (not c.lines[k - 1].strip() or c.lines[k - 1].startswith("#")):
                k -= 1
            tail, c.lines = c.lines[k:], c.lines[:k]
            chunks.append(c)
            if tail:
                chunks.append(Chunk("trivia", None, tail))
        elif c.lines:
            chunks.append(c)

    for n, ln in enumerate(lines, 1):
        if ln.startswith("["):
            m = _HDR.match(ln)
            if not m or m.group(1) not in KNOWN_TABLES:
                raise CatalogFormatError(f"line {n}: unsupported table header {ln!r}")
            close(cur)
            cur = Chunk("block", m.group(1), [ln])
        else:
            cur.lines.append(ln)
    close(cur)
    return chunks


class CatalogText:
    """The catalog as a list of :class:`Chunk` -- ``render()`` of an unedited one is the input,
    byte for byte (line endings included)."""

    def __init__(self, text: str):
        self.eol = "\r\n" if "\r\n" in text else "\n"
        body = text.replace("\r\n", "\n")
        self.final_newline = body.endswith("\n")
        lines = body.split("\n")
        if self.final_newline:
            lines = lines[:-1]
        self.chunks = _parse(lines)

    def render(self) -> str:
        lines = [ln for c in self.chunks for ln in c.lines]
        return self.eol.join(lines) + (self.eol if self.final_newline else "")

    # ---- finding
    def blocks(self, table: str):
        return [(i, c) for i, c in enumerate(self.chunks) if c.kind == "block" and c.table == table]

    def section_order(self) -> list:
        return [c.ident for _i, c in self.blocks("section")]

    def find(self, table: str, ident: str):
        hits = [(i, c) for i, c in self.blocks(table) if c.ident == ident]
        if len(hits) != 1:
            raise CatalogFormatError(f"[[{table}]] id {ident!r}: found {len(hits)} blocks")
        return hits[0]

    def find_deferred(self, bit: int):
        hits = [(i, c) for i, c in self.blocks("deferred") if c.integer("bit") == int(bit)]
        return hits[0] if hits else (None, None)

    def beats_of(self, section_id: str) -> list:
        """``[(chunk index, enter)]`` of the beat blocks that belong to ``section_id`` (a beat
        belongs to the nearest ``[[section]]`` above it)."""
        out, cur = [], None
        for i, c in enumerate(self.chunks):
            if c.kind != "block":
                continue
            if c.table == "section":
                cur = c.ident
            elif c.table == "section.beat" and cur == section_id:
                out.append((i, c.integer("enter")))
        return out

    # ---- structural edits
    def _remove_chunk(self, i: int) -> None:
        del self.chunks[i]
        prev = self.chunks[i - 1] if i > 0 else None
        nxt = self.chunks[i] if i < len(self.chunks) else None
        # keep the blank-line rhythm: an entry/deferred block sits between blank lines -- drop one
        if (prev is not None and prev.kind == "trivia" and prev.lines and not prev.lines[-1].strip()
                and (nxt is None or (nxt.kind == "trivia" and nxt.lines and not nxt.lines[0].strip()))):
            prev.lines.pop()
            if not prev.lines:
                del self.chunks[i - 1]

    def _insert_spaced(self, at: int, chunk: Chunk) -> None:
        """Insert ``chunk`` at ``at`` with one blank line before it."""
        self.chunks[at:at] = [Chunk("trivia", None, [""]), chunk]

    # ---- the edits
    def set_section(self, sid: str, *, title=None, objective=None) -> None:
        _i, c = self.find("section", sid)
        if title is not None:
            if not clean(title):
                raise CatalogFormatError(f"section {sid}: a section title cannot be empty")
            c.set_value("title", toml_str(title), kind="str", after=("disc", "id"))
        if objective is not None:
            if clean(objective):
                c.set_value("objective", toml_str(objective), kind="str",
                            after=("sc", "side", "title", "disc", "id"))
            else:
                c.delete_key("objective")

    def set_beats(self, sid: str, beats: dict) -> None:
        """Make ``sid``'s beat blocks exactly ``{enter: objective}`` (an empty objective = none)."""
        want = {int(k): clean(v) for k, v in beats.items() if clean(v)}
        for i, enter in reversed(self.beats_of(sid)):
            if enter in want:
                self.chunks[i].set_value("objective", toml_str(want[enter]), kind="str",
                                         after=("enter",))
            else:
                self._remove_chunk(i)
        have = {e for _i, e in self.beats_of(sid)}
        for enter in sorted(want):
            if enter in have:
                continue
            beats_now = self.beats_of(sid)
            later = [i for i, e in beats_now if e is not None and e > enter]
            if later:
                at = later[0]
            elif beats_now:
                at = beats_now[-1][0] + 1
            else:
                at = self.find("section", sid)[0] + 1
            self.chunks.insert(at, Chunk("block", "section.beat", [
                "[[section.beat]]", f"enter = {enter}", f"objective = {toml_str(want[enter])}"]))

    def set_entry(self, eid: str, *, title=None, detail=None, missable=...) -> None:
        _i, c = self.find("entry", eid)
        if title is not None:
            c.set_value("title", toml_str(title), kind="str", after=("category", "section", "id"))
        if detail is not None:
            c.set_value("detail", toml_str(detail), kind="str",
                        after=("title", "category", "section", "id"))
        if missable is not ...:
            if missable:
                c.set_value("missable", toml_missable(missable), kind="table",
                            after=("source", "th", "gil", "item", "latch"))
            else:
                c.delete_key("missable")

    def add_entry(self, row_text: str, section_id: str, *, title="", detail="", missable=None) -> str:
        """Insert a seeded ``[[entry]]`` block (``seed_section.emit`` output) after the last row of
        its section -- or of the nearest earlier section -- and fill its prose. Returns its id."""
        new = _parse(row_text.replace("\r\n", "\n").strip("\n").split("\n"))
        if len(new) != 1 or new[0].kind != "block" or new[0].table != "entry":
            raise CatalogFormatError("a new row must be exactly one [[entry]] block")
        chunk = new[0]
        eid = chunk.ident
        if any(c.ident == eid for _i, c in self.blocks("entry")):
            raise CatalogFormatError(f"entry {eid}: already in the catalog")
        chunk.set_value("title", toml_str(title), kind="str", after=("category",))
        chunk.set_value("detail", toml_str(detail), kind="str", after=("title",))
        if missable:
            chunk.set_value("missable", toml_missable(missable), kind="table", after=("source",))
        order = {s: n for n, s in enumerate(self.section_order())}
        rank = order.get(section_id, len(order))
        entries = self.blocks("entry")
        before = [i for i, c in entries if order.get(c.string("section"), len(order)) <= rank]
        if before:
            self._insert_spaced(before[-1] + 1, chunk)
        elif entries:
            at = entries[0][0]
            self.chunks[at:at] = [chunk, Chunk("trivia", None, [""])]
        else:
            self._insert_spaced(len(self.chunks), chunk)
        return eid

    def remove_entry(self, eid: str) -> None:
        i, _c = self.find("entry", eid)
        self._remove_chunk(i)

    def set_deferred(self, bit: int, why: str) -> None:
        i, c = self.find_deferred(bit)
        if not clean(why):
            raise CatalogFormatError(f"deferred bit {bit}: a deferral must say why")
        if c is not None:
            c.set_value("why", toml_str(why), kind="str", after=("bit",))
            return
        block = Chunk("block", "deferred", ["[[deferred]]", f"bit = {int(bit)}",
                                            f"why = {toml_str(why)}"])
        existing = self.blocks("deferred")
        self._insert_spaced(existing[-1][0] + 1 if existing else len(self.chunks), block)

    def remove_deferred(self, bit: int) -> None:
        i, c = self.find_deferred(bit)
        if c is not None:
            self._remove_chunk(i)


def apply_changes(text: str, changes: dict, emit_row) -> str:
    """The catalog text with ``changes`` applied. ``emit_row(bit, section) -> str`` seeds a new
    row (``seed_section.emit`` over the atlas event)."""
    doc = CatalogText(text)
    for sid, ch in (changes.get("sections") or {}).items():
        doc.set_section(sid, title=ch.get("title"), objective=ch.get("objective"))
        if "beats" in ch:
            doc.set_beats(sid, ch["beats"])
    for eid, ch in (changes.get("entries") or {}).items():
        doc.set_entry(eid, title=ch.get("title"), detail=ch.get("detail"),
                      missable=ch["missable"] if "missable" in ch else ...)
    for eid in changes.get("remove") or ():
        doc.remove_entry(eid)
    for row in changes.get("add") or ():
        doc.add_entry(emit_row(int(row["bit"]), row["section"]), row["section"],
                      title=row.get("title", ""), detail=row.get("detail", ""),
                      missable=row.get("missable"))
        doc.remove_deferred(int(row["bit"]))
    for d in changes.get("defer") or ():
        doc.set_deferred(int(d["bit"]), d.get("why", ""))
    for bit in changes.get("undefer") or ():
        doc.remove_deferred(int(bit))
    return doc.render()


def verify(before: tuple, after: tuple, changes: dict) -> list:
    """Problems if ``after`` (the re-read catalog) is not exactly ``before`` with ``changes``
    applied. Both are ``journalcatalog.load_catalog`` triples. [] = the save did what was asked."""
    import dataclasses
    probs = []
    b_secs, b_ents, b_def = before
    a_secs, a_ents, a_def = after

    # sections: same ids, same order, each equal to the expected one
    exp_secs = []
    for s in b_secs:
        ch = (changes.get("sections") or {}).get(s.id, {})
        kw = {}
        if ch.get("title") is not None:
            kw["title"] = clean(ch["title"])
        if ch.get("objective") is not None:
            kw["objective"] = clean(ch["objective"])
        if "beats" in ch:
            kw["beats"] = tuple(sorted((int(k), clean(v)) for k, v in ch["beats"].items() if clean(v)))
        exp_secs.append(dataclasses.replace(s, **kw))
    if [s.id for s in a_secs] != [s.id for s in exp_secs]:
        probs.append("the section list changed")
    for e, a in zip(exp_secs, a_secs):
        if e != a:
            probs.append(f"section {e.id}: expected {e!r}, re-read {a!r}")

    # entries: the old ones minus removals, in their old order, each as edited; then the additions
    removed = set(changes.get("remove") or ())
    exp_ents = []
    for e in b_ents:
        if e.id in removed:
            continue
        ch = (changes.get("entries") or {}).get(e.id, {})
        kw = {}
        for key in ("title", "detail"):
            if ch.get(key) is not None:
                kw[key] = clean(ch[key])
        if "missable" in ch:
            m = ch["missable"]
            kw["missable"] = ({"close_sc": int(m["close_sc"]), "confidence": clean(m["confidence"])}
                              if m else None)
        exp_ents.append(dataclasses.replace(e, **kw))
    added = {f"treasure.b{int(r['bit'])}": r for r in changes.get("add") or ()}
    kept = [a for a in a_ents if a.id not in added]
    if [e.id for e in kept] != [e.id for e in exp_ents]:
        probs.append("the existing rows changed order or membership")
    for e, a in zip(exp_ents, kept):
        if e != a:
            probs.append(f"entry {e.id}: expected {e!r}, re-read {a!r}")
    by_id = {a.id: a for a in a_ents}
    for eid, r in added.items():
        a = by_id.get(eid)
        if a is None:
            probs.append(f"entry {eid}: was not added")
            continue
        m = r.get("missable")
        want_m = {"close_sc": int(m["close_sc"]), "confidence": clean(m["confidence"])} if m else None
        if (a.section, a.latch, a.title, a.detail, a.missable) != (
                r["section"], int(r["bit"]), clean(r.get("title", "")), clean(r.get("detail", "")), want_m):
            probs.append(f"entry {eid}: re-read as {a!r}")
    order = [a.id for a in a_ents]
    for eid, r in added.items():                  # an added row sits with its section's rows
        if eid in order:
            i = order.index(eid)
            neigh = [a_ents[j].section for j in (i - 1, i + 1) if 0 <= j < len(a_ents)]
            same = [a for a in a_ents if a.section == r["section"] and a.id != eid]
            if same and r["section"] not in neigh:
                probs.append(f"entry {eid}: added away from the other {r['section']} rows")

    # deferrals: before, minus undefers and minus bits that gained a row, plus/changed defers
    exp_def = {d.bit: d.why for d in b_def}
    for bit in changes.get("undefer") or ():
        exp_def.pop(int(bit), None)
    for r in changes.get("add") or ():
        exp_def.pop(int(r["bit"]), None)
    for d in changes.get("defer") or ():
        exp_def[int(d["bit"])] = clean(d["why"])
    got_def = {d.bit: d.why for d in a_def}
    if got_def != exp_def:
        probs.append(f"deferrals: expected {sorted(exp_def.items())}, re-read {sorted(got_def.items())}")
    return probs
