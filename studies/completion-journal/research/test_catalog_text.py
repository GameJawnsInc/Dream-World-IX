"""Tests for catalog_text.py -- the journal editor's in-place catalog writer.

Run: py -m pytest studies/completion-journal/research/test_catalog_text.py   (from the repo root)

Every edit is judged the way a save is: the kit's own loader re-reads the result and
``catalog_text.verify`` must find exactly the requested change. The real catalog is the fixture,
read from this checkout and never written.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
_PKG_ROOT = _HERE.parent.parent.parent / "ff9mapkit"
for _p in (str(_PKG_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import catalog_text as CT                                   # noqa: E402
from ff9mapkit import journalcatalog as JC                  # noqa: E402

CATALOG = _PKG_ROOT / "ff9mapkit" / "data" / "journal_catalog.toml"


def _raw() -> str:
    return CATALOG.read_bytes().decode("utf-8")


def _load(text: str):
    fd, tmp = tempfile.mkstemp(suffix=".toml")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        return JC.load_catalog(tmp)
    finally:
        os.unlink(tmp)


def _emit(bit: int, section: str) -> str:
    """A stand-in for seed_section.emit (the atlas is install-derived and may be absent)."""
    return "\n".join(["[[entry]]", f'id       = "treasure.b{bit}"', f'section  = "{section}"',
                      'category = "treasure"', 'title    = ""', 'detail   = ""', f"latch    = {bit}",
                      "item     = 236            # an item (runtime-resolved in-game)", "th       = 1",
                      f'source   = "test row {bit}"']) + "\n"


def _apply(changes: dict, raw: str | None = None):
    raw = raw if raw is not None else _raw()
    new = CT.apply_changes(raw, changes, _emit)
    before, after = _load(raw), _load(new)
    return raw, new, CT.verify(before, after, changes), after


def _free_bits(n: int) -> list:
    _s, entries, deferred = _load(_raw())
    used = {e.latch for e in entries} | {d.bit for d in deferred}
    return [b for b in range(9000, 9400) if b not in used and b not in JC.CATCHUP_BITS][:n]


def test_an_unedited_catalog_renders_byte_for_byte():
    raw = _raw()
    assert CT.CatalogText(raw).render() == raw
    lf = raw.replace("\r\n", "\n")
    assert CT.CatalogText(lf).render() == lf


def test_no_changes_is_no_diff():
    raw, new, probs, _ = _apply({})
    assert new == raw and probs == []


def test_section_objective_set_replace_and_clear():
    sections, _e, _d = _load(_raw())
    with_obj = next(s for s in sections if s.objective and not s.side)
    without = next(s for s in sections if not s.objective and not s.side)
    _raw0, new, probs, after = _apply({"sections": {
        with_obj.id: {"objective": "Go somewhere else"},
        without.id: {"objective": "A brand new line"}}})
    assert probs == []
    got = {s.id: s.objective for s in after[0]}
    assert got[with_obj.id] == "Go somewhere else" and got[without.id] == "A brand new line"
    _raw1, _new, probs, after = _apply({"sections": {with_obj.id: {"objective": ""}}})
    assert probs == [] and next(s for s in after[0] if s.id == with_obj.id).objective == ""


def test_beats_insert_in_order_update_and_delete():
    sections, _e, _d = _load(_raw())
    s = next(s for s in sections if len(s.beats) >= 3)
    beats = {str(e): o for e, o in s.beats}
    first, second = s.beats[0][0], s.beats[1][0]
    beats[str(first)] = "Changed words"
    beats[str(second)] = ""                                  # deleted
    mid = next(v for v in range(first + 1, s.sc_leave) if str(v) not in beats)
    beats[str(mid)] = "Inserted between"
    _raw0, new, probs, after = _apply({"sections": {s.id: {"beats": beats}}})
    assert probs == []
    got = next(x for x in after[0] if x.id == s.id).beats
    assert [e for e, _o in got] == sorted(e for e, _o in got)      # still ascending in the file
    assert dict(got)[first] == "Changed words" and second not in dict(got) and dict(got)[mid] == "Inserted between"


def test_beats_on_a_section_that_has_none():
    sections, _e, _d = _load(_raw())
    s = next(s for s in sections if not s.beats and not s.side and s.sc_leave - s.sc_enter > 2)
    _raw0, new, probs, after = _apply({"sections": {s.id: {"beats": {str(s.sc_enter + 1): "Step one"}}}})
    assert probs == []
    assert next(x for x in after[0] if x.id == s.id).beats == ((s.sc_enter + 1, "Step one"),)


def test_a_trailing_comment_keeps_its_column():
    raw = _raw()
    sections, _e, _d = _load(raw)
    s = next(s for s in sections if s.beats)
    doc = CT.CatalogText(raw)
    i, _enter = doc.beats_of(s.id)[0]
    line = doc.chunks[i].lines[doc.chunks[i].key_index("objective")]
    if "#" not in line:
        pytest.skip("the first beat has no trailing comment in this catalog")
    col = line.index("#")
    _raw0, new, probs, _after = _apply({"sections": {s.id: {"beats": {
        **{str(e): o for e, o in s.beats}, str(s.beats[0][0]): "Short"}}}})
    doc2 = CT.CatalogText(new)
    i2, _ = doc2.beats_of(s.id)[0]
    assert doc2.chunks[i2].lines[doc2.chunks[i2].key_index("objective")].index("#") == col
    assert probs == []


def test_entry_prose_and_missable_edits():
    _s, entries, _d = _load(_raw())
    e = next(e for e in entries if e.missable)
    plain = next(x for x in entries if not x.missable and x.id != e.id)
    _raw0, new, probs, after = _apply({"entries": {
        e.id: {"detail": 'Says "hi", then leaves', "missable": None},
        plain.id: {"title": "A title", "missable": {"close_sc": 4000, "confidence": "owner"}}}})
    assert probs == []
    got = {x.id: x for x in after[1]}
    assert got[e.id].detail == 'Says "hi", then leaves' and got[e.id].missable is None
    assert got[plain.id].missable == {"close_sc": 4000, "confidence": "owner"}


def test_added_rows_sit_with_their_section_and_lift_a_deferral():
    sections, entries, deferred = _load(_raw())
    authored = entries[0].section
    order = [s.id for s in sections]
    later = next(s.id for s in sections[order.index(authored) + 1:]
                 if not any(e.section == s.id for e in entries))
    b1, b2 = _free_bits(2)
    raw = CT.apply_changes(_raw(), {"defer": [{"bit": b2, "why": "a test deferral"}]}, _emit)
    _raw0, new, probs, after = _apply({"add": [
        {"bit": b1, "section": authored, "detail": "With the others"},
        {"bit": b2, "section": later, "detail": "First of its section",
         "missable": {"close_sc": 5000, "confidence": "derived"}}]}, raw=raw)
    assert probs == []
    ids = [e.id for e in after[1]]
    last_authored = max(i for i, e in enumerate(after[1]) if e.section == authored and e.id != f"treasure.b{b1}")
    assert ids.index(f"treasure.b{b1}") == last_authored + 1
    assert b2 not in {d.bit for d in after[2]}                 # the deferral went with the new row
    assert "\n\n\n" not in new.replace("\r\n", "\n")


def test_remove_row_and_deferrals_keep_the_blank_line_rhythm():
    raw = _raw()
    _s, entries, deferred = _load(raw)
    victim = entries[len(entries) // 2]
    b = _free_bits(1)[0]
    _r, new, probs, after = _apply({"remove": [victim.id], "defer": [{"bit": b, "why": "later"}],
                                    "undefer": [deferred[-1].bit] if deferred else []})
    assert probs == []
    assert victim.id not in {e.id for e in after[1]}
    assert "\n\n\n" not in new.replace("\r\n", "\n")
    assert new.endswith("\r\n" if "\r\n" in raw else "\n")


def test_verify_catches_a_writer_that_touches_something_else():
    """The save's safety net must be able to fail: a result with one extra, unrequested change is
    refused."""
    raw = _raw()
    _s, entries, _d = _load(raw)
    target, bystander = entries[0], entries[1]
    changes = {"entries": {target.id: {"detail": "Requested"}}}
    new = CT.apply_changes(raw, changes, _emit)
    doc = CT.CatalogText(new)
    _i, c = doc.find("entry", bystander.id)
    c.set_value("detail", CT.toml_str("NOT requested"), kind="str", after=("title",))
    probs = CT.verify(_load(raw), _load(doc.render()), changes)
    assert probs and any(bystander.id in p for p in probs)


def test_clean_strips_what_the_patch_grammar_cannot_carry():
    assert CT.clean("  a\tb\nc\x07d  ") == "a b cd"
    assert CT.toml_str('say "x" \\ y') == '"say \\"x\\" \\\\ y"'


def test_unknown_toml_is_refused_not_guessed():
    with pytest.raises(CT.CatalogFormatError):
        CT.CatalogText("[[section]]\nid = \"a\"\n[weird]\nx = 1\n")
    with pytest.raises(CT.CatalogFormatError):
        CT.apply_changes(_raw(), {"entries": {"no.such.row": {"detail": "x"}}}, _emit)
