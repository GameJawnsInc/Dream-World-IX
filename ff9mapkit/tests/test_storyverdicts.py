"""storyverdicts: the review file (story.review.toml) and the review page's notes text. Rung 6 of
studies/story-editor/PLAN.md."""

from __future__ import annotations

import pytest

from ff9mapkit import storyverdicts as sv
from ff9mapkit.editor import model

TEXT = '''[[verdict]]
id = "S13"
verdict = "rework"
note = "Hilde's answer needs one more beat."

[[verdict]]
id = "B5"
note = "check against the study"

[[verdict]]
id = "Room HG_LIFT"
verdict = "keep"
'''


def test_read_and_write_back_the_same_text():
    v, probs = sv.parse(TEXT)
    assert probs == []
    assert v == {"S13": {"verdict": "rework", "note": "Hilde's answer needs one more beat."},
                 "B5": {"verdict": None, "note": "check against the study"},
                 "Room HG_LIFT": {"verdict": "keep", "note": ""}}
    assert sv.dumps(v) == TEXT
    v["S13"]["note"] = "Two lines.\nAnd a quote: \"\"\" here."
    back, probs = sv.parse(sv.dumps(v))
    assert probs == [] and back == v


def test_problems_are_said_and_the_rest_read():
    v, probs = sv.parse('[review]\nby = "me"\n\n[[verdict]]\nverdict = "keep"\n\n[[verdict]]\nid = "S01"\n'
                        'verdict = "maybe"\nmood = "?"\n\n[[verdict]]\nid = "S01"\nverdict = "cut"\n')
    texts = [p.text for p in probs]
    assert any("[review] is not part" in t for t in texts)
    assert any("names nothing" in t for t in texts)
    assert any("verdict is one of keep, rework, cut" in t for t in texts)
    assert any("mood is not part" in t for t in texts)
    assert any("two verdicts" in t for t in texts)
    assert v == {"S01": {"verdict": "cut", "note": ""}}
    assert sv.parse("not toml [")[1][0].level == "error"


def test_set_an_entry_and_an_empty_one_goes():
    v = {}
    sv.set_entry(v, "S01", verdict="keep")
    sv.set_entry(v, "S01", note="tight")
    assert v == {"S01": {"verdict": "keep", "note": "tight"}}
    sv.set_entry(v, "S01", verdict=None)
    assert v == {"S01": {"verdict": None, "note": "tight"}}
    sv.set_entry(v, "S01", note="")
    assert v == {} and sv.dumps(v) == ""
    with pytest.raises(ValueError):
        sv.set_entry(v, "S01", verdict="maybe")


def test_save_and_load_and_keep_a_commented_file(tmp_path):
    p = tmp_path / sv.FILE_NAME
    assert sv.load(p) == ({}, [])
    v = {"S01": sv.entry("keep", "")}
    assert sv.save(p, v) is None and sv.load(p) == (v, [])
    p.write_text("# my own note\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
    note = sv.save(p, {"S01": sv.entry("cut", "")})
    assert note and ".bak" in note and (tmp_path / (sv.FILE_NAME + ".bak")).is_file()
    assert sv.load(p)[0] == {"S01": {"verdict": "cut", "note": ""}}


def test_save_refuses_what_would_not_read_back(tmp_path, monkeypatch):
    p = tmp_path / sv.FILE_NAME
    monkeypatch.setattr(sv, "dumps", lambda v: "")
    with pytest.raises(model.SaveRefused):
        sv.save(p, {"S01": sv.entry("keep", "")})
    assert not p.exists()


def test_a_note_of_blanks_is_no_note(tmp_path):
    p = tmp_path / sv.FILE_NAME
    sv.save(p, {"S01": sv.entry("keep", "  "), "S02": sv.entry(None, " \n")})   # a space typed first in the field
    assert sv.load(p) == ({"S01": sv.entry("keep", "")}, [])


# --------------------------------------------------------------------------- the file has other writers
def test_two_entries_on_one_scene_are_read_as_one():
    """A remark added as an entry of its own, under a scene already marked: neither may hide the other."""
    marked = '[[verdict]]\nid = "S05"\nverdict = "keep"\nnote = "tight"\n'
    v, probs = sv.parse(marked + '[[verdict]]\nid = "S05"\nnote = "- r"\n')
    assert v == {"S05": sv.entry("keep", "tight\n- r")} and [p.level for p in probs] == ["warning"]
    v, probs = sv.parse(marked + '[[verdict]]\nid = "S05"\nverdict = "cut"\nnote = "tight"\n')
    assert v == {"S05": sv.entry("cut", "tight")} and "the later one, cut, stands" in probs[0].text


def test_a_file_that_is_no_review_is_told_from_an_empty_one(tmp_path):
    p = tmp_path / sv.FILE_NAME
    for text in ("not toml [", '[verdict]\nid = "S01"\n', '[[verdicts]]\nid = "S01"\n', 'verdict = ["S01"]\n'):
        assert sv.unread(sv.parse(text)[1]), text
    for text in ("", "# nothing left to say\n", '[review]\nby = "me"\n\n[[verdict]]\nid = "S01"\nverdict = "maybe"\n'):
        assert not sv.unread(sv.parse(text)[1]), text
    p.write_bytes('[[verdict]]\nid = "S01"\nnote = "d\u00e9j\u00e0"\n'.encode("latin-1"))
    assert "could not be read" in sv.unread(sv.load(p)[1])
    p.write_text('[[verdict]]\nid = "S01"\nnote = "d\u00e9j\u00e0"\n', encoding="utf-8-sig")   # Notepad's BOM
    assert sv.load(p) == ({"S01": sv.entry(None, "d\u00e9j\u00e0")}, [])


def test_nothing_writes_over_a_file_it_cannot_read(tmp_path):
    p = tmp_path / sv.FILE_NAME
    p.write_text('[[verdict]]\nid = "S01"\nnote = "a "quoted" word"\n', encoding="utf-8")
    before = p.read_bytes()
    with pytest.raises(model.SaveRefused, match="not valid TOML"):
        sv.save(p, {"S01": sv.entry("keep", "")})
    seen, ours = {"S02": sv.entry("cut", "")}, {"S01": sv.entry("keep", ""), "S02": sv.entry("cut", "")}
    got = sv.update(p, seen, ours)
    assert got.refused.startswith("story.review.toml is not valid TOML") and got.problems == sv.load(p)[1]
    assert (got.review, got.seen, got.taken) == (ours, seen, [])        # unread is not emptied: S02 is still marked
    assert p.read_bytes() == before and list(tmp_path.iterdir()) == [p]


def test_what_a_rewrite_would_drop_is_kept_beside_it(tmp_path):
    p = tmp_path / sv.FILE_NAME
    text = '[[verdict]]\nnote = "a remark that forgot its scene"\n'
    p.write_text(text, encoding="utf-8")
    kept = sv.update(p, {}, {"S01": sv.entry("keep", "")}).kept
    assert "story.review.toml.bak" in kept and sv.load(p) == ({"S01": sv.entry("keep", "")}, [])
    assert (tmp_path / "story.review.toml.bak").read_text(encoding="utf-8") == text
    p.write_text('[[verdict]]\nid = "S01"\nverdict = "keep"\n[[verdict]]\nid = "S01"\nnote = "- r"\n', encoding="utf-8")
    assert sv.update(p, {}, {"S02": sv.entry("cut", "")}).kept == ""    # read as one, nothing dropped: no copy
    assert len(list(tmp_path.iterdir())) == 2


K, R, C = sv.entry("keep", ""), sv.entry("rework", ""), sv.entry("cut", "")
A, B, AB = sv.entry(None, "- a"), sv.entry(None, "- b"), sv.entry(None, "- a\n- b")


@pytest.mark.parametrize("seen, ours, theirs, one, taken, both", [
    ({}, {"S1": K}, {}, {"S1": K}, [], {}),                                # only the tab: added,
    ({"S1": K}, {"S1": C}, {"S1": K}, {"S1": C}, [], {}),                  # ...changed,
    ({"S1": K, "S2": A}, {"S2": A}, {"S1": K, "S2": A}, {"S2": A}, [], {}),   # ...cleared
    ({}, {}, {"S1": A}, {"S1": A}, ["S1"], {}),                            # only the file: added,
    ({"S1": A}, {"S1": A}, {"S1": AB}, {"S1": AB}, ["S1"], {}),            # ...changed,
    ({"S1": A, "S2": K}, {"S1": A, "S2": K}, {"S2": K}, {"S2": K}, ["S1"], {}),   # ...taken out
    ({"S1": K}, {"S1": C}, {"S1": C}, {"S1": C}, [], {}),                  # both, alike
    ({}, {"S1": K}, {"S1": A}, {"S1": sv.entry("keep", "- a")}, [], {"S1": None}),   # both: a verdict, a remark
    ({"S1": A}, {"S1": sv.entry("keep", "- a")}, {}, {"S1": K}, [], {"S1": None}),   # marked here, dealt with there
    ({}, {"S1": B}, {"S1": A}, {"S1": sv.entry(None, "- b\n- a")}, [], {"S1": None}),   # two notes: the tab's first
    ({"S1": K}, {"S1": R}, {"S1": C}, {"S1": R}, [], {"S1": "cut"}),       # two verdicts: the tab's, the other named
    ({"S1": K}, {}, {"S1": sv.entry("keep", "- a")}, {"S1": A}, [], {"S1": None}),   # cleared here, a remark there
])
def test_merge3(seen, ours, theirs, one, taken, both):
    assert sv.merge3(seen, ours, theirs) == (one, taken, both)


@pytest.mark.parametrize("seen, ours, theirs, one", [
    ("- a\n- b", "- a yes\n- b", "- a\n- b\n- c", "- a yes\n- b\n- c"),   # an answer here, a remark there
    ("- a\n- b", "- a\n- b yes", "- b", "- b yes"),                         # ...and one dealt with there
    ("- a", "- a yes", "- a, and more", "- a yes\n- a, and more"),          # one line reworded by both: both
    ("- a", "- a yes", "", "- a yes"),                                      # answered here, taken out there
    ("- a", "", "- a\n- b", "- b"),                                         # cleared here, one more there
    ("", "mine", "- a\n\n- b", "mine\n- a\n\n- b"),                         # the file's blank lines are its own
])
def test_notes_changed_on_both_sides_are_joined_line_by_line(seen, ours, theirs, one):
    assert sv._join_notes(seen, ours, theirs) == one


def test_update_writes_the_two_as_one(tmp_path):
    p = tmp_path / sv.FILE_NAME
    seen = {"S01": K, "S02": A}
    sv.save(p, {"S03": B, "S01": K, "S02": A})                          # somebody put S03 first
    got = sv.update(p, seen, {**seen, "S00": C})
    assert got.review == got.seen == sv.load(p)[0] == {"S03": B, "S01": K, "S02": A, "S00": C}
    assert list(sv.load(p)[0]) == ["S03", "S01", "S02", "S00"]          # the file's order, then what is new
    assert (got.taken, got.both, got.gone, got.kept, got.refused, got.problems) == (["S03"], {}, False, "", "", [])
    p.write_text("# by hand\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
    before = p.read_bytes()
    assert sv.update(p, got.seen, got.review).review == got.review
    assert p.read_bytes() == before                                     # nothing new to write: not touched
    assert list(tmp_path.iterdir()) == [p]


def test_a_file_that_is_gone_is_written_again_and_an_emptied_one_is_an_empty_review(tmp_path):
    p, seen = tmp_path / sv.FILE_NAME, {"S01": K, "S02": A}
    got = sv.update(p, seen, {**seen, "S03": C})
    assert got.gone and sv.load(p)[0] == got.review == {**seen, "S03": C}
    p.write_text("", encoding="utf-8")
    got = sv.update(p, got.seen, {**got.review, "S03": R})
    assert got.review == sv.load(p)[0] == {"S03": R} and got.taken == ["S01", "S02"] and not got.gone
    p.unlink()
    assert not sv.update(p, {}, {"S01": K}).gone                        # there never was one: a first save


def test_a_write_that_fails_leaves_the_marks_to_be_saved(tmp_path, monkeypatch):
    from ff9mapkit import fsutil
    p = tmp_path / sv.FILE_NAME
    sv.save(p, {"S01": A})

    def locked(*a, **k):
        raise PermissionError(13, "held by another program")
    with monkeypatch.context() as m:
        m.setattr(fsutil, "atomic_write_text", locked)
        got = sv.update(p, {}, {"S02": K})
    assert "held by another program" in got.refused and got.taken == ["S01"]
    assert got.review == {"S01": A, "S02": K} and got.seen == sv.load(p)[0] == {"S01": A}
    assert sv.update(p, got.seen, got.review).refused == "" and sv.load(p)[0] == {"S01": A, "S02": K}


def test_the_notes_text_is_the_review_pages():
    v = {"B5": sv.entry(None, "check\n  against the study"), "S13": sv.entry("rework", "one more beat"),
         "S01": sv.entry("keep", "")}
    text = sv.notes_text("Highgale Heights", v, order=["S01", "S13", "B5"])
    assert text == ("Highgale Heights script review notes\n- S01: keep\n- S13: rework -- one more beat\n"
                    "- B5: note -- check against the study")
    assert sv.notes_text("X", {}) == "No notes yet."


def test_the_pages_notes_text_reads_back():
    page = ("Highgale Heights script review notes\n- S01: keep\n- S13: rework -- one more beat -- and a dash\n"
            "- B5: note -- check it\n- Room HG_LIFT: cut (from an earlier page)\nsomething else\n")
    assert sv.parse_notes(page) == {"S01": sv.entry("keep", ""), "S13": sv.entry("rework", "one more beat -- and a dash"),
                                    "B5": sv.entry(None, "check it"), "Room HG_LIFT": sv.entry("cut", "")}
    v = {"S13": sv.entry("rework", "one more beat"), "S01": sv.entry("keep", "")}
    assert sv.parse_notes(sv.notes_text("T", v)) == v


def test_merge_takes_what_is_new_and_keeps_what_differs():
    ours = {"S01": sv.entry("keep", ""), "S13": sv.entry("cut", "")}
    taken, kept = sv.merge(ours, {"S01": sv.entry("keep", ""), "S13": sv.entry("rework", "x"),
                                  "B5": sv.entry(None, "new"), "S02": sv.entry()})
    assert taken == ["B5"] and kept == ["S13"]
    assert ours == {"S01": sv.entry("keep", ""), "S13": sv.entry("cut", ""), "B5": sv.entry(None, "new")}


def test_tally():
    v = {"S01": sv.entry("keep", ""), "S02": sv.entry(None, "n"), "S03": sv.entry("cut", "")}
    assert sv.tally(v, ["S01", "S02", "S03", "S04"]) == {"keep": 1, "rework": 0, "cut": 1, None: 2}
