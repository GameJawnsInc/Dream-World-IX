"""``[[scene.text]]``: a forked battle scene's names made its own (Highgale's Stormroc is a fork of the Griffin's
scene and was called "Griffin"). Pure bytes."""
from __future__ import annotations

from ff9mapkit.battle import scenetext

MES = (b"[STRT=35,1]Griffin[ENDN][STRT=20,1]Tail[ENDN][STRT=27,1]Aero[ENDN]"
       b"[STRT=72,1]Annihilated...[ENDN]")


def test_entries_read_in_order():
    assert scenetext.entries(MES) == [(35, 1, "Griffin"), (20, 1, "Tail"), (27, 1, "Aero"), (72, 1, "Annihilated...")]


def test_one_entry_is_renamed_and_the_rest_is_byte_identical():
    out = scenetext.apply(MES, [{"index": 0, "text": "Stormroc"}], "us")
    got = scenetext.entries(out)
    assert got[0][2] == "Stormroc" and got[0][1] == 1 and got[0][0] > 35      # a longer name, a wider window
    assert got[1:] == scenetext.entries(MES)[1:]
    assert out.endswith(MES[MES.index(b"[STRT=20,1]"):])


def test_text_by_language_leaves_the_others_alone():
    edits = [{"index": 1, "text": {"us": "Talon"}}]
    assert scenetext.entries(scenetext.apply(MES, edits, "us"))[1][2] == "Talon"
    assert scenetext.apply(MES, edits, "fr") == MES


def test_bad_edits_are_refused():
    for bad in ([{"index": 9, "text": "x"}], [{"index": 0, "text": ""}], [{"index": 0, "text": "a[b]"}],
                [{"index": 0, "text": "a"}, {"index": 0, "text": "b"}], [{"index": 0, "text": {"xx": "a"}}]):
        assert scenetext.validate(bad, 4), bad
        try:
            scenetext.apply(MES, bad, "us")
        except scenetext.SceneTextError:
            pass
        else:
            raise AssertionError(f"{bad} must be refused")
