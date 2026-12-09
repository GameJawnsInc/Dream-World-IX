"""Fences for what the Cutscene tab says is WRONG: each problem as a row that knows its scene and
step, in the author's words, with the build's own sentence kept behind it.

The verdicts are the build's (``cutscenescan.scene_problems`` / ``dispatch_problems``, parity-fenced
in test_cutscenescan). This layer only finds the step in each sentence and says it plainly, by
matching the sentences the build writes -- so every pattern here is held against a REAL sentence,
made by running the build's own checks over a doc that has that problem. A reworded build turns
one of these red; it does not quietly fall back to the build's words.
"""
from __future__ import annotations

import inspect
import os

import pytest

from ff9mapkit.workspace import cutscenescan as cs

# one scene per family of sentence, so a row's step is known from where it was put
_ROOM = {"player": {"spawn": [0, 0]},
         "npc": [{"name": "Cid", "pos": [10, 10]}, {"name": "Mira", "pos": [50, 50]}],
         "marker": [{"name": "altar", "pos": [100, 100]}]}


def _doc(*scenes):
    return {**_ROOM, "cutscene": [dict(s) for s in scenes]}


def _cast(steps, actors=("Cid", "Mira"), beat=100):
    return {"actors": list(actors), "requires_scenario": beat, "steps": steps}


# (the problem's short words, the doc that has it, the step it is on) -- every family _plain_step knows
_STEP_FAMILIES = [
    (cs.SHORT_NO_PLACE, _doc(_cast([{"actor": "Cid", "walk": "far_door"}])), 0),
    (cs.SHORT_NO_PLACE, _doc({"steps": [{"say": "a"}, {"walk": "nowhere"}]}), 1),
    (cs.SHORT_NO_PLACE, _doc({"steps": [{"path": ["altar", "zz"]}]}), 0),
    (cs.SHORT_WHO, _doc(_cast([{"walk": "altar"}])), 0),
    (cs.SHORT_NOT_HERE, _doc(_cast([{"actor": "Tam", "turn": 64}])), 0),
    (cs.SHORT_NOBODY, _doc({"steps": [{"walk": "altar"}]}), 0),
    ("does nothing yet", _doc(_cast([{"say": "a"}, {}])), 1),
    ("does two things", _doc(_cast([{"say": "x", "wait": 3}])), 0),
    (cs.SHORT_TOGETHER, _doc(_cast([{"actor": "Cid", "walk": "altar", "with_prev": True}])), 0),
    (cs.SHORT_TOGETHER, _doc({"steps": [{"say": "a", "with_prev": True}]}), 0),
    (cs.SHORT_TOGETHER, _doc(_cast([{"say": "a"}, {"actor": "Cid", "walk": "altar", "with_prev": True}])), 0),
    (cs.SHORT_TOGETHER, _doc(_cast([{"actor": "Cid", "walk": "altar"}, {"say": "a", "with_prev": True}])), 1),
    (cs.SHORT_TOGETHER, _doc({"steps": [{"say": "a"}, {"say": "b", "with_prev": True}]}), 1),
    ("busy in this moment", _doc(_cast([{"actor": "Cid", "walk": "altar"},
                                        {"actor": "Cid", "turn": 3, "with_prev": True}])), 1),
    ("unknown window tail", _doc(_cast([{"actor": "Cid", "say": "hi", "tail": "ZZ"}])), 0),
    ("unknown window style", _doc(_cast([{"actor": "Cid", "say": "hi", "style": "nope"}])), 0),
    ("no route yet", _doc(_cast([{"actor": "Mira", "path": []}])), 0),
]


@pytest.mark.parametrize("short, raw, step", _STEP_FAMILIES,
                         ids=[f"{i}-{s[0]}" for i, s in enumerate(_STEP_FAMILIES)])
def test_each_sentence_the_build_writes_about_a_step_is_said_plainly(short, raw, step):
    rows = [r for r in cs.problem_rows(raw) if r["step"] == step and r["short"] == short]
    assert rows, [(r["step"], r["short"], r["text"]) for r in cs.problem_rows(raw)]
    r = rows[0]
    assert r["scenes"] == (0,) and r["text"] in cs.scene_problems(raw), "the build's own sentence is kept"
    for jargon in ("[[", "with_prev", "actor =", "[x, z]", "walkmesh", "marker/NPC"):
        assert jargon not in r["plain"], (jargon, r["plain"])


def test_no_sentence_about_these_steps_falls_back_to_the_builds_words():
    """The premise of the fence above, said once for the lot: nothing here reads "has a problem"."""
    for _short, raw, _step in _STEP_FAMILIES:
        left = [r["text"] for r in cs.problem_rows(raw) if r["short"] == cs.SHORT_OTHER]
        assert not left, left


def test_a_missing_place_says_where_the_step_can_go():
    raw = _doc(_cast([{"actor": "Cid", "walk": "far_door"}]))
    r = cs.problem_rows(raw)[0]
    assert r["plain"].startswith('"far_door" is not a place in this room.')
    assert "It can go to: Cid, Mira, altar, player, spawn." in r["plain"]
    assert r["what"] == '"far_door" is not a place in this room.', "the column's line: what is wrong, alone"
    assert "movement target 'far_door'" in r["text"]


def test_a_problem_about_a_whole_scene_names_the_scene_and_no_step():
    raw = _doc(_cast([{"actor": "Cid", "say": "a"}], actors=("Cid", "Ghost")),
               {"actors": ["Cid"], "requires_scenario": 300, "steps": []})
    by = {r["short"]: r for r in cs.problem_rows(raw)}
    assert by["not a character here"]["scenes"] == (0,) and by["not a character here"]["step"] is None
    assert by["not a character here"]["plain"].startswith("Ghost is in this scene but is not a character")
    assert by["no steps yet"]["scenes"] == (1,) and by["no steps yet"]["step"] is None
    assert cs.problem_lead(by["no steps yet"], 2) == "Scene #1"


def test_two_scenes_that_would_both_play_are_one_row_about_both():
    same = _doc(_cast([{"actor": "Cid", "say": "a"}]), {"requires_scenario": 100, "steps": [{"say": "b"}]})
    r = next(r for r in cs.problem_rows(same) if len(r["scenes"]) == 2)
    assert r["scenes"] == (0, 1) and r["step"] is None
    assert r["plain"].startswith("Scenes #0 and #1 would both play on the same visit")
    assert "Settings" in r["plain"] and cs.problem_lead(r, 2) == "", "its sentence names both scenes"
    none = _doc({"steps": [{"say": "a"}]}, {"steps": [{"say": "b"}]})
    r = next(r for r in cs.problem_rows(none) if len(r["scenes"]) == 2)
    assert "neither says when it plays" in r["plain"]


def test_a_field_with_one_scene_leaves_the_scene_out_of_the_lead():
    raw = _doc(_cast([{"actor": "Cid", "walk": "far_door"}]))
    r = cs.problem_rows(raw)[0]
    assert r["scenes"] == (0,) and cs.problem_lead(r, 1) == "Step 0"
    two = _doc(_cast([{"actor": "Cid", "say": "a"}]),
               _cast([{"actor": "Cid", "say": "a"}, {"actor": "Cid", "walk": "far_door"}], beat=300))
    r = cs.problem_rows(two)[0]
    assert r["scenes"] == (1,) and r["step"] == 1 and cs.problem_lead(r, 2) == "Scene #1, step 1"


def test_a_sentence_this_layer_does_not_know_keeps_the_builds_words(monkeypatch):
    monkeypatch.setattr(cs, "scene_problems", lambda raw, flag_names=None: [
        "scene #1: step 2: a thing the build learned to say last week. And how to mend it",
        "scene #1: a new thing about the whole scene"])
    monkeypatch.setattr(cs, "dispatch_problems", lambda raw: [])
    a, b = cs.problem_rows(_doc({"steps": []}, {"steps": []}))
    assert (a["scenes"], a["step"], a["short"]) == ((1,), 2, cs.SHORT_OTHER)
    assert a["plain"] == a["what"] == "a thing the build learned to say last week. And how to mend it"
    assert (b["scenes"], b["step"], b["plain"]) == ((1,), None, "a new thing about the whole scene")


def test_a_step_the_build_names_says_so_on_its_row_and_its_own_who_problem_wins():
    raw = _doc(_cast([{"actor": "Cid", "say": "ok"}, {"actor": "Cid", "walk": "far_door"},
                      {"actor": "Tam", "walk": "nowhere"}]))
    bare = cs.ladder_rows(raw, 0)
    assert [r["problem_short"] for r in bare] == ["", "", cs.SHORT_NOT_HERE], "without the list: who, only"
    rows = cs.ladder_rows(raw, 0, cs.problem_rows(raw))
    assert [r["problem_short"] for r in rows] == ["", cs.SHORT_NO_PLACE, cs.SHORT_NOT_HERE]
    assert rows[1]["problem"].startswith('"far_door" is not a place in this room.')
    assert rows[2]["problem"] == "Tam is not in this scene.", "the row's own sentence: it carries the mend"
    other = _doc(_cast([{"actor": "Cid", "say": "ok"}]),
                 _cast([{"actor": "Cid", "walk": "far_door"}], beat=300))
    assert not cs.ladder_rows(other, 0, cs.problem_rows(other))[0]["problem"], "another scene's step 0"


def test_the_stage_names_the_steps_it_could_not_draw():
    raw = _doc(_cast([{"actor": "Cid", "walk": "altar"}, {"actor": "Cid", "walk": "far_door"},
                      {"actor": "Mira", "path": ["altar", "old_well"]}, {"actor": "Tam", "walk": "altar"}]))
    m = cs.stage_model(raw, 0)
    assert m["unresolved"] == 3 and m["undrawn"] == {"place": [1, 2], "who": [3]}
    assert cs.undrawn_words([3, 4], []) == \
        "Steps 3 and 4 are not drawn: they go to a place this room does not have"
    assert cs.undrawn_words([1], []) == "Step 1 is not drawn: it goes to a place this room does not have"
    assert cs.undrawn_words([], [2]) == "Step 2 is not drawn: whoever does it has no spot in this room"
    assert cs.undrawn_words([1, 2], [3]).startswith("Steps 1, 2 and 3 are not drawn: a place or a person")
    assert cs.undrawn_words([], []) == ""


def test_a_stall_is_said_in_the_words_of_what_goes_wrong():
    """Held against the build's own four sentences: each phrase stall_short keys on is still in
    the checker that writes them."""
    from ff9mapkit import build
    src = inspect.getsource(build._check_walk_leg)
    said = {"is off the walkmesh": "ends off the floor", "passes through": "something is in the way",
            "crosses off the walkmesh": "walks into a wall"}
    for phrase, short in said.items():
        assert phrase in src, f"the build no longer writes {phrase!r}"
        assert cs.stall_short(f"[cutscene] step 0: the walk {phrase} -- and stalls") == short
    assert "is inside" in src and "collision box" in src
    assert cs.stall_short("[cutscene] step 0: walk target (1, 2) is inside chest #0's collision box -- "
                          "the actor presses into it") == "ends inside something"
    assert cs.stall_short("[cutscene] step 0: something else entirely") == "can't get there"


def test_who_does_a_step_reads_the_same_in_the_list_as_on_its_row():
    """The build calls a step given to somebody outside a scene with no cast 'nobody is in this
    scene'; the step's row says 'Tam is not in this scene' (and offers to add Tam). One step, two
    sentences, in two columns of the same tab (snap-caught): the list says the row's."""
    raw = _doc({"steps": [{"say": "a"}, {"walk": "altar"}, {"actor": "Mira", "turn": 64},
                          {"actor": "player", "animation": "nod"}]})
    listed = {r["step"]: r for r in cs.problem_rows(raw)}
    rows = cs.ladder_rows(raw, 0, cs.problem_rows(raw))
    for i in (1, 2, 3):
        assert listed[i]["what"] == rows[i]["problem"], (i, listed[i]["what"], rows[i]["problem"])
        assert listed[i]["short"] == rows[i]["problem_short"]
    assert listed[1]["what"] == "Nobody is in this scene to do this."
    assert listed[2]["what"] == "Mira is not in this scene."
    assert listed[2]["plain"].endswith("Add them to the scene, or give the step to someone who is.")
    assert listed[3]["what"] == "The player is not in this scene."
    assert "needs someone to do it" in listed[2]["text"], "the build's own sentence is still kept"


# ------------------------------------------------------------------ the list that is as tall as its rows
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_a_wrapping_lists_rows_are_measured_wrapped_not_as_one_line(qt_drain):
    """sizeHintForRow asks with a rectangle of no size, so every wrapped row measures as one line;
    a list sized from it opened two lines tall over two long rows (snap-caught). The measure a
    content-sized list uses is the height the view really lays its rows out at."""
    pytest.importorskip("PySide6")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QListWidget, QVBoxLayout, QWidget

    from ff9mapkit.workspace import widgets
    app = QApplication.instance() or QApplication([])
    host = QWidget()
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    lay = QVBoxLayout(host)
    lst = QListWidget()
    widgets.wrap_rows(lst)
    lay.addWidget(lst)
    lst.addItem('Scene #0, step 3: "far_door" is not a place in this room, and this sentence goes on.')
    lst.addItem("Step 4: short.")
    host.resize(170, 600)
    host.show()
    for _ in range(4):
        app.processEvents()
    laid = sum(lst.visualItemRect(lst.item(i)).height() for i in range(lst.count()))
    one_line = sum(lst.sizeHintForRow(i) for i in range(lst.count()))
    assert laid > one_line, "the premise: the first row wraps"
    assert widgets.wrapped_rows_height(lst) == laid
    host.hide()
    host.deleteLater()
    qt_drain()
