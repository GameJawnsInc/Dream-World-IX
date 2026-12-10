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
