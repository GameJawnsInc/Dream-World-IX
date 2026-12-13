"""Two verbatim-fork limits the tutorials' own room hit, now said where the author looks (tutorial S5 walk).

* A narration scene (nobody in it) never plays on a verbatim fork, and only the first scene with people in it
  does. The build said so only as lint advisories; the Cutscene tab's PROBLEMS column read "No problems".
* ``[music] file`` replaces the donor's BGM exactly like ``song`` -- lint passed it, then the build refused it on
  a donor with no replaceable track.
"""
from __future__ import annotations

from types import SimpleNamespace

from ff9mapkit import build as B
from ff9mapkit.workspace import cutscenescan as CS


def _verbatim(**extra):
    return {"field": {"id": 4201, "name": "R"}, "verbatim_eb": {"bin": "x.bin", "donor": 310}, **extra}


def test_a_narration_scene_on_a_verbatim_fork_is_a_problem_row():
    raw = _verbatim(cutscene={"steps": [{"say": "hello"}]})
    rows = [r for r in CS.problem_rows(raw) if r["short"] == CS.SHORT_VERBATIM]
    assert len(rows) == 1 and rows[0]["scenes"] == (0,)
    assert "Add someone" in rows[0]["plain"]


def test_only_the_first_cast_scene_plays_on_a_verbatim_fork():
    raw = _verbatim(cutscene=[{"actors": ["player"], "steps": [{"say": "a"}]},
                              {"actors": ["player"], "steps": [{"say": "b"}], "requires_flag": 8712}])
    rows = [r for r in CS.problem_rows(raw) if r["short"] == CS.SHORT_VERBATIM]
    assert [r["scenes"] for r in rows] == [(1,)]


def test_a_cast_scene_on_a_verbatim_fork_and_any_scene_elsewhere_are_fine():
    assert not [r for r in CS.problem_rows(_verbatim(cutscene={"actors": ["player"], "steps": [{"say": "a"}]}))
                if r["short"] == CS.SHORT_VERBATIM]
    novel = {"field": {"id": 4201, "name": "R"}, "cutscene": {"steps": [{"say": "a"}]}}
    assert not [r for r in CS.problem_rows(novel) if r["short"] == CS.SHORT_VERBATIM]


def _lint_music(monkeypatch, music):
    from ff9mapkit.content import music as M
    monkeypatch.setattr(B, "compose_verbatim_eb", lambda p: (b"eb", None))
    monkeypatch.setattr(M, "replace_field_music", lambda eb, song: (eb, 0, None))   # a donor with no BGM
    problems = []
    B._validate_music(SimpleNamespace(raw=_verbatim(music=music)), problems)
    return problems


def test_a_custom_track_on_a_donor_with_no_bgm_is_caught_by_lint(monkeypatch):
    probs = _lint_music(monkeypatch, {"file": "theme.wav"})
    assert len(probs) == 1 and probs[0].startswith("[music] file:")


def test_a_song_id_is_still_caught(monkeypatch):
    probs = _lint_music(monkeypatch, {"song": 9})
    assert len(probs) == 1 and probs[0].startswith("[music] song:")
