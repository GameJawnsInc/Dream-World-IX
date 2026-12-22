"""storyedit: every edit the Screenplay tab makes, each round-tripped through the file (storyfile.dumps, then parse:
the story read back is the story edited). Rung 5 of studies/story-editor/PLAN.md."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from ff9mapkit import storyedit as ed
from ff9mapkit import storyfile

from .test_storyfile import GOOD, MEMBERS

HIGHGALE = Path(__file__).resolve().parents[2] / "studies" / "aerie-campaign" / "story.toml"


def story():
    s, probs = storyfile.parse(GOOD)
    assert probs == []
    return s


def round_trip(s):
    """The edited story, written and read back: it must be the same story (and the canonical text stable)."""
    text = storyfile.dumps(s)
    back, probs = storyfile.parse(text)
    assert probs == [], probs
    assert back == s
    assert storyfile.dumps(back) == text
    return back


def lines(s, kind, bid, part=0):
    return ed.lines_of(s, kind, bid, None if kind == "talk" else part)


# --------------------------------------------------------------------------- lines
def test_insert_a_line_of_every_kind():
    s = story()
    for i, kind in enumerate(ed.LINE_KINDS):
        ed.insert_line(s, "scene", "S01", 0, 99, ed.make_line(kind, who="Pell", text=f"{kind} {i}", do="nods"))
    added = lines(round_trip(s), "scene", "S01")[5:]
    assert [ed.line_kind(ln) for ln in added] == list(ed.LINE_KINDS)
    assert added[0] == {"who": "Pell", "do": "nods", "say": "say 0"}
    assert added[1] == {"who": "Pell", "do": "action 1"}
    assert added[2] == {"narration": "narration 2"}
    assert added[6] == {"wait": ed.DEFAULT_WAIT}             # "wait 6" is no number of frames


def test_a_wait_takes_its_frames_from_its_text():
    assert ed.make_line("wait", text=" 45 ") == {"wait": 45}
    assert ed.make_line("wait", text="0") == {"wait": ed.DEFAULT_WAIT}


def test_insert_clamps_and_says_where_it_went():
    s = story()
    assert ed.insert_line(s, "scene", "S01", 0, -3, ed.make_line("narration", text="first")) == 0
    assert ed.insert_line(s, "talk", "B1", None, 1, ed.make_line("say", who="Freya", text="And?")) == 1
    s = round_trip(s)
    assert lines(s, "scene", "S01")[0] == {"narration": "first"}
    assert lines(s, "talk", "B1")[1] == {"who": "Freya", "say": "And?"}


def test_remove_replace_and_move_a_line():
    s = story()
    gone = ed.remove_line(s, "scene", "S02", 1, 0)
    assert gone == {"direction": "the knights' spears come up"}
    ed.replace_line(s, "scene", "S01", 0, 2, {"who": "Freya", "say": "He is WITH me."})
    assert ed.move_line(s, "scene", "S01", 0, 0, 99) == 4      # clamped to the last place
    s = round_trip(s)
    assert [ed.line_text(ln) for ln in lines(s, "scene", "S02", 1)] == [
        "And for nine days after, nobody did anything but build."]
    texts = [ed.line_text(ln) for ln in lines(s, "scene", "S01")]
    assert texts == ["salute", "He is WITH me.", "The basket swings and settles.", "30",
                     "Last turn... and... there."]


def test_a_line_that_is_not_there_is_refused():
    s = story()
    for call in (lambda: ed.remove_line(s, "scene", "S01", 0, 9),
                 lambda: ed.replace_line(s, "scene", "S01", 0, -1, {"narration": "x"}),
                 lambda: ed.move_line(s, "scene", "S01", 0, 5, 0),
                 lambda: ed.insert_line(s, "scene", "S01", 3, 0, {"narration": "x"}),
                 lambda: ed.insert_line(s, "scene", "S09", 0, 0, {"narration": "x"}),
                 lambda: ed.make_line("song")):
        with pytest.raises(ed.EditError):
            call()
    assert s == story()


def test_converting_a_line_keeps_its_words_speaker_and_note():
    said = {"who": "Pell", "do": "cranks", "say": "Up you come.", "note": "slow"}
    assert ed.convert_line(said, "narration") == {"narration": "Up you come.", "note": "slow"}
    assert ed.convert_line(said, "action") == {"who": "Pell", "do": "Up you come.", "note": "slow"}
    acted = {"who": "Steiner", "do": "salute"}
    assert ed.convert_line(acted, "say") == {"who": "Steiner", "do": "salute", "say": ""}
    told = {"caption": "The Bells."}
    assert ed.convert_line(told, "say") == {"who": "", "say": "The Bells."}
    assert ed.convert_line({"wait": 12}, "direction") == {"direction": "12"}
    for ln in (said, acted, told, {"wait": 12}):
        assert ed.line_kind(ed.convert_line(ln, ed.line_kind(ln))) == ed.line_kind(ln)


def test_edit_one_field_of_a_line_and_keep_the_rest():
    said = {"who": "Pell", "do": "cranks", "say": "Up.", "note": "slow", "mood": "kept"}   # "mood": unknown, kept
    assert ed.edit_line(said, text="Up you come.") == {**said, "say": "Up you come."}
    assert ed.edit_line(said, do="") == {"who": "Pell", "say": "Up.", "note": "slow", "mood": "kept"}
    assert ed.edit_line(said, who="Steiner", note="") == {"who": "Steiner", "do": "cranks", "say": "Up.",
                                                           "mood": "kept"}
    assert ed.edit_line({"who": "Steiner", "do": "salute"}, text="bows") == {"who": "Steiner", "do": "bows"}
    assert ed.edit_line({"caption": "The Bells."}, text="The Spur.") == {"caption": "The Spur."}
    assert ed.edit_line({"wait": 30}, text=" 45") == {"wait": 45}
    for bad in (lambda: ed.edit_line({"caption": "x"}, who="Pell"),
                lambda: ed.edit_line({"who": "S", "do": "x"}, do="y"),
                lambda: ed.edit_line({"wait": 30}, text="soon"),
                lambda: ed.edit_line({"wait": 30}, text="0")):
        with pytest.raises(ed.EditError):
            bad()
    s = story()
    ln = lines(s, "scene", "S01")[0]
    ed.replace_line(s, "scene", "S01", 0, 0, ed.edit_line(ln, text="Last turn."))
    assert lines(round_trip(s), "scene", "S01")[0]["say"] == "Last turn."


def test_every_highgale_line_converts_back_to_itself():
    """The kind/text accessors read every shape the real script uses: a line converted to its own kind is unchanged
    (bar a said line that has no do, which gains none)."""
    s, probs = storyfile.load(HIGHGALE)
    assert probs == []
    n = 0
    for _k, _b, _p, _i, ln in storyfile.all_lines(s):
        assert ed.convert_line(ln, ed.line_kind(ln)) == ln, ln
        n += 1
    assert n >= 200, "calibration: the real script has its acts' lines (the owner rewrites it; this is a floor)"


# --------------------------------------------------------------------------- headers
def test_set_a_scene_header_and_take_a_key_away():
    s = story()
    ed.set_beat(s, "scene", "S01", "title", "Up out of the Mist, again")
    ed.set_beat(s, "scene", "S01", "requires", "arrived, , bells_armed ")
    ed.set_beat(s, "scene", "S01", "sets", [])
    ed.set_beat(s, "scene", "S01", "ambient", True)
    ed.set_beat(s, "scene", "S01", "staging", "Two lines.\nOf staging.")
    s = round_trip(s)
    b = ed.find_beat(s, "scene", "S01")
    assert b["title"] == "Up out of the Mist, again"
    assert b["requires"] == ["arrived", "bells_armed"] and "sets" not in b
    assert b["ambient"] is True and b["staging"] == "Two lines.\nOf staging."
    ed.set_beat(s, "scene", "S01", "ambient", False)
    assert "ambient" not in round_trip(s)["scene"][0]


def test_a_new_start_drops_the_old_starts_key():
    s = story()
    ed.set_beat(s, "scene", "S03", "starts", "after")
    assert "talk_to" not in ed.find_beat(s, "scene", "S03")
    ed.set_beat(s, "scene", "S03", "after_scene", "S02")
    ed.set_beat(s, "scene", "S02", "starts", "entry")
    s = round_trip(s)
    assert ed.find_beat(s, "scene", "S02") .get("after_scene") is None
    assert ed.find_beat(s, "scene", "S03")["after_scene"] == "S02"
    assert [p.text for p in storyfile.lint(s, members=MEMBERS) if p.level == "error"] == []
    with pytest.raises(ed.EditError):
        ed.set_beat(s, "scene", "S03", "starts", "dawn")


def test_required_and_unknown_keys_are_refused():
    s = story()
    for call in (lambda: ed.set_beat(s, "scene", "S01", "title", "  "),
                 lambda: ed.set_beat(s, "scene", "S01", "id", "S99"),
                 lambda: ed.set_beat(s, "talk", "B1", "room", ""),
                 lambda: ed.set_beat(s, "ate", "ATE-A", "starts", "talk"),
                 lambda: ed.set_part(s, "scene", "S02", 0, "room", None),
                 lambda: ed.set_part(s, "talk", "B1", None, "room", "X"),
                 lambda: ed.set_act(s, "I", "title", ""),
                 lambda: ed.set_act(s, "IX", "title", "Nine")):
        with pytest.raises(ed.EditError):
            call()
    assert s == story()


def test_set_a_part_and_the_short_form_follows():
    """A one-part scene is written in the short form until its part holds more than room / cast / player /
    lines; the edit does not care, and the file reads back the same either way."""
    s = story()
    ed.set_part(s, "scene", "S01", 0, "cast", "Pell, Steiner, Lotte")
    ed.set_part(s, "scene", "S01", 0, "room", "HG_YARD_H")
    assert "[[scene.part]]" not in storyfile.dumps(s).split('id = "S02"')[0]
    ed.set_part(s, "scene", "S01", 0, "label", "the landing")
    assert "[[scene.part]]" in storyfile.dumps(s).split('id = "S02"')[0]
    s = round_trip(s)
    p = ed.find_beat(s, "scene", "S01")["part"][0]
    assert p["cast"] == ["Pell", "Steiner", "Lotte"] and p["room"] == "HG_YARD_H" and p["label"] == "the landing"
    ed.set_part(s, "scene", "S01", 0, "label", "")
    assert "[[scene.part]]" not in storyfile.dumps(round_trip(s)).split('id = "S02"')[0]


def test_set_a_talk_an_ate_and_an_act():
    s = story()
    ed.set_beat(s, "talk", "B1", "where", "at the cairn")
    ed.set_beat(s, "ate", "ATE-A", "requires", ["arrived"])
    ed.set_part(s, "ate", "ATE-A", 1, "requires_clear", "bells_armed")
    ed.set_act(s, "II", "title", "The Thistle Spur")
    ed.set_act(s, "II", "note", "the deserters' half")
    s = round_trip(s)
    assert ed.find_beat(s, "talk", "B1")["where"] == "at the cairn"
    assert ed.find_beat(s, "ate", "ATE-A")["requires"] == ["arrived"]
    assert ed.find_beat(s, "ate", "ATE-A")["part"][1]["requires_clear"] == ["bells_armed"]
    assert ed.find_act(s, "II") == {"id": "II", "title": "The Thistle Spur", "note": "the deserters' half"}


# --------------------------------------------------------------------------- order
def test_a_scene_moves_within_its_act():
    s = story()
    assert not ed.can_move_beat(s, "scene", "S02", -1)       # first of act II (S01 is act I's)
    assert ed.move_beat(s, "scene", "S03", -1)
    assert not ed.move_beat(s, "scene", "S03", -1)
    s = round_trip(s)
    assert [b["id"] for b in s["scene"]] == ["S01", "S03", "S02"]


def test_a_scene_moved_to_another_act_and_then_along_it():
    s = story()
    ed.set_beat(s, "scene", "S03", "act", "I")
    assert ed.move_beat(s, "scene", "S03", -1)               # past S01, its new act's only other scene
    s = round_trip(s)
    assert [b["id"] for b in s["scene"]] == ["S03", "S01", "S02"]


def test_talks_and_ates_move_among_their_own_and_acts_move():
    s = story()
    s["talk"].append({"id": "B2", "room": "HG_LIFT", "lines": [{"who": "Freya", "say": "Hm."}]})
    assert ed.move_beat(s, "talk", "B2", -1)
    assert not ed.move_beat(s, "ate", "ATE-A", 1)
    assert ed.move_act(s, "II", -1) and not ed.move_act(s, "II", -1)
    s = round_trip(s)
    assert [t["id"] for t in s["talk"]] == ["B2", "B1"]
    assert [a["id"] for a in s["act"]] == ["II", "I"]


def test_an_edit_leaves_everything_else_alone():
    s = story()
    before = copy.deepcopy(s)
    ed.set_beat(s, "scene", "S02", "note", "a note")
    before["scene"][1]["note"] = "a note"
    assert s == before


def test_highgale_edits_round_trip_through_its_own_file(tmp_path):
    """The real script: a line changed, one added, a scene moved, a header set -- saved with storyfile.save and
    read back from disk, the same story."""
    s, probs = storyfile.load(HIGHGALE)
    assert probs == []
    last = len(ed.find_beat(s, "scene", "S05")["part"][0]["lines"]) - 1     # the owner rewrites the script: its LAST line
    assert last >= 0
    ed.replace_line(s, "scene", "S05", 0, last, ed.make_line("say", who="Steiner", text="A Knight of Pluto does not lean!"))
    ed.insert_line(s, "talk", "B9", None, 2, ed.make_line("say", who="Steiner", text="Then run!"))
    movable = next(b["id"] for b in s["scene"] if ed.can_move_beat(s, "scene", b["id"], -1))     # any: the owner cuts scenes too
    assert ed.move_beat(s, "scene", movable, -1)
    ed.set_beat(s, "scene", "S13", "note", "the centre of the story (edited)")
    out = tmp_path / "story.toml"
    storyfile.save(out, s)
    back, probs = storyfile.load(out)
    assert probs == [] and back == s
