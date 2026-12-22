"""THE TXID LAW: a dialogue line's number belongs to ONE language (found playing tutorial 18, 2026-12-21).

363 of the 818 stock fields number at least one line differently in another language. Two lanes read another
language's text by the ``us`` number: the Workspace's line edit (changing field 552's old man rewrote a different
townsman's line in fr/gr/it/es/jp and left his alone) and ``import --carry-text`` (a carried NPC said a neighbour's
line there).
"""
from __future__ import annotations

import json

import pytest

from ff9mapkit import build as B
from ff9mapkit import data, dialogue
from ff9mapkit import logic_edit as LE
from ff9mapkit.content import textcarry, verbatim
from ff9mapkit.eb import EbScript, edit, opcodes

CLEAN = data.blank_field_bytes("us")
SLOT = EbScript.from_bytes(CLEAN).first_free_slot()


def _entry(*funcs) -> bytes:
    table, body, pos = b"", b"", 4 * len(funcs)
    for tag, code in funcs:
        table += tag.to_bytes(2, "little") + pos.to_bytes(2, "little")
        body += code
        pos += len(code)
    return bytes([0, len(funcs)]) + table + body


def _script(*txids, extra=b"") -> bytes:
    """A field whose one object says ``txids`` in order when talked to."""
    talk = b"".join(opcodes.window_sync(1, 0x80, t) for t in txids) + extra + opcodes.RETURN
    return edit.append_entry(CLEAN, SLOT, _entry((0, opcodes.RETURN), (3, talk)))


def _mes(*lines) -> str:
    return "".join(f"[STRT=10,1]{x}[ENDN]" for x in lines)


# us says lines 1, 2; the other language stores an extra line first, so the same two are 2, 3 there
US, FR = _script(1, 2), _script(2, 3)
US_MES, FR_MES = _mes("sys", "Go away!", "Oh yeah!", "Marsha"), _mes("sys", "Marsha FR", "Va-t'en !", "Ah oui !")


def test_the_numbers_pair_by_position():
    assert dialogue.lang_txid_map(US, FR) == {1: 2, 2: 3}
    assert dialogue.lang_txid_map(US, US) == {1: 1, 2: 2}


def test_a_line_that_cannot_be_paired_is_unknown_not_guessed():
    two = edit.append_entry(US, EbScript.from_bytes(US).first_free_slot(),
                            _entry((0, opcodes.RETURN), (3, opcodes.window_sync(1, 0x80, 7) + opcodes.RETURN)))
    assert dialogue.lang_txid_map(two, FR) == {1: 2, 2: 3}                 # 7 has no partner: left out
    assert dialogue.lang_txid_map(two, US) == {1: 1, 2: 2, 7: 7}           # the two number alike: so does 7


@pytest.fixture
def fork(tmp_path):
    (tmp_path / "R.verbatim_eb.bin").write_bytes(US)
    (tmp_path / "R.verbatim_eb.fr.bin").write_bytes(FR)
    (tmp_path / "R.mes.json").write_text(json.dumps({"us": US_MES, "fr": FR_MES}), encoding="utf-8")

    def make(edits=()):
        t = ('[field]\nid = 4300\nname = "R"\n[camera]\npitch = 48\ndistance = 4500\nfov = 42.2\n[walkmesh]\n'
             'quad = [[-2000,-2000],[2000,-2000],[2000,2000],[-2000,2000]]\n[player]\nspawn = [0, 0]\n'
             '[verbatim_eb]\nbin = "R.verbatim_eb.bin"\ntext = "R.mes.json"\n')
        for e in edits:
            t += "[[logic_edit]]\n" + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in e.items())
        (tmp_path / "r.field.toml").write_text(t, encoding="utf-8")
        return B.FieldProject.load(tmp_path / "r.field.toml")
    return make


def _site(proj, find="Go away"):
    bodies = {"us": US_MES, "fr": FR_MES}
    return next(s for s in LE.editable_effects(US, SLOT, 3, entries=dialogue.parse_mes(US_MES), lang_bodies=bodies,
                                               lang_txids=verbatim.lang_txid_maps(proj))
                if s.group == "text" and find in s.old)


def test_an_edited_line_lands_on_the_same_line_in_every_language(fork):
    edits = LE.synth_edits(_site(fork()), "New line")
    assert {(e["lang"], e["txid"], e["old"]) for e in edits} == {("us", 1, "Go away!"), ("fr", 2, "Va-t'en !")}
    fr = LE.apply_logic_text_edits(FR_MES, edits, "fr")
    assert "New line" in fr and "Marsha FR" in fr and "Va-t'en !" not in fr


def test_the_row_says_which_language_it_could_not_reach():
    s = next(s for s in LE.editable_effects(US, SLOT, 3, entries=dialogue.parse_mes(US_MES),
                                            lang_bodies={"us": US_MES, "fr": FR_MES}, lang_txids={"fr": {}})
             if s.group == "text")
    assert [t["lang"] for t in s.templates] == ["us"] and "not fr" in s.note


BAD = [{"kind": "text", "lang": "us", "txid": 1, "old": "Go away!", "new": "Mine"},
       {"kind": "text", "lang": "fr", "txid": 1, "old": "Marsha FR", "new": "Mine"}]


def test_check_reports_an_edit_saved_with_the_wrong_number(fork):
    msgs = B.lint_edited_lines(fork(BAD))
    assert len(msgs) == 1 and "line 1" in msgs[0] and "fr" in msgs[0]
    assert msgs[0] in B.lint_all(fork(BAD)).logic
    assert B.lint_edited_lines(fork(LE.synth_edits(_site(fork()), "Mine"))) == []


def test_a_right_edit_that_shares_the_number_is_left_alone(fork):
    """us line 2 is fr line 3 and us line 1 is fr line 2: an fr edit of 2 belongs to the FIRST, whatever us 2 says."""
    maps = verbatim.lang_txid_maps(fork())
    both = [{"kind": "text", "lang": l, "txid": t, "old": "", "new": "Same"}
            for l, t in (("us", 1), ("us", 2), ("fr", 2), ("fr", 3))]
    assert LE.mislanded_text_edits(both, maps) == []
    assert LE.mislanded_text_edits(both[1:3], maps) == [both[2]]


def test_carried_dialogue_is_read_by_each_languages_own_number():
    asked = {}

    def loader(txids, lang):
        asked[lang] = list(txids)
        return {t: e for t, e in dialogue.parse_mes(FR_MES if lang == "fr" else US_MES).items() if t in txids}
    plan = textcarry.collect_carry(US, [{"donor_idx": SLOT, "graft_safety": "clean", "carry_tags": None}], [], 1,
                                   loader, lang_txids={"fr": dialogue.lang_txid_map(US, FR)})
    assert [e.donor_txid for e in plan] == [1, 2] and asked["fr"] == [2, 3]
    assert [e.texts["us"] for e in plan] == ["Go away!", "Oh yeah!"]
    assert [e.texts["fr"] for e in plan] == ["Va-t'en !", "Ah oui !"]
    blank = textcarry.collect_carry(US, [{"donor_idx": SLOT, "graft_safety": "clean", "carry_tags": None}], [], 1,
                                    loader, lang_txids={"fr": {}})
    assert [e.texts["fr"] for e in blank] == ["", ""]                      # unknown: empty, never a neighbour's


def test_a_new_menu_row_goes_on_the_same_menu_in_every_language():
    from ff9mapkit import logic_add as LA
    menu = "Buy?\n[CHOO][MOVE=18,0]Yes\n[MOVE=18,0]No"
    us, fr = _mes("sys", menu), _mes("sys", "Marsha FR", menu)
    plan = [(0, 1, "Maybe", 2)]                                            # (index, us txid, label, new row)
    out = LA.apply_menu_row_text(fr, plan, "fr", own_txids={1: 2})
    lines = dialogue.parse_mes(out)
    assert "Maybe" in lines[2].text and lines[1].text == "Marsha FR"
    assert "Maybe" in dialogue.parse_mes(LA.apply_menu_row_text(us, plan, "us"))[1].text
    with pytest.raises(LA.LogicAddError, match="no counterpart in the fr script"):
        LA.apply_menu_row_text(fr, plan, "fr", own_txids={})
