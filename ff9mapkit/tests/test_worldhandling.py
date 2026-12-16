"""Vehicle handling on the world map (rung C43): world/handling.py, `world-handling`, the World tab's dialog.

A synthetic install: the game's own TransportControls.csv (the twelve stock rows Memoria installs -- the same numbers
``studies/custom-vehicle/TransportControls.csv`` transcribes), a Memoria.ini naming the folders, and a folder to edit.
The in-game proof of the speeds (the boat measured at 240 and at 480, landing on the C42 beach at 480) is
``studies/overworld-editor/c43_lab.py``; its numbers are in C43.md.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from ff9mapkit import cli
from ff9mapkit.world import handling as H

STOCK = """# This file contains world map transport control parameters.
# ----------------------------------------------------------------------------------------------------------------------------------
# type;flg_gake;speed_move;speed_rotation;speed_updown;speed_roll;speed_rollback;flg_fly;flg_upcam;fetchdist;music;se;encount;radius;camrot;type_cam;pad2;limit0;limit1
# Byte;Byte;Int16;Byte;Byte;SByte;SByte;Boolean;Boolean;Byte;Byte;Byte;Boolean;Int16;Boolean;Byte;UInt16;UInt32;UInt32
# ----------------------------------------------------------------------------------------------------------------------------------
0;0;112;64;0;0;0;0;1;2;0;0;1;0;1;0;0;1074815;3640605951;# Walking
0;0;200;64;0;0;0;0;1;2;1;0;0;300;1;1;0;1074815;3640605951;# Yellow Chocobo
0;1;200;64;0;0;0;0;1;2;1;0;0;300;1;1;0;553150079;3640605951;# Light Blue Chocobo
0;1;200;64;0;0;0;0;1;2;1;0;0;300;1;1;0;553543295;3640605951;# Red Chocobo
0;1;200;64;0;0;0;0;1;2;1;0;0;300;1;1;0;603940479;3640605951;# Deep Blue Chocobo
0;1;200;64;0;0;0;0;1;2;1;0;0;300;1;1;0;603940479;3640605951;# Gold Chocobo (ground)
1;0;300;30;128;64;0;1;0;3;1;0;0;400;0;4;0;2147444351;3640605951;# Gold Chocobo (air)
2;0;240;36;0;0;0;0;1;3;0;24;0;560;0;2;0;39845888;0;# Blue Narciss
1;0;500;13;255;127;0;1;0;4;2;23;0;640;0;3;0;2147444351;3640605951;# Hilda Garde III
1;0;500;13;255;127;0;1;0;4;2;22;0;720;0;3;0;2147444351;3640605951;# Invincible
3;0;140;32;255;0;0;0;1;3;0;0;0;480;0;0;0;4294967295;4294967295;# ???
0;0;0;0;0;0;0;0;0;0;0;0;0;0;0;0;0;0;0;# ???
"""
FOLDER = "FF9CustomMap-world"


@pytest.fixture
def game(tmp_path):
    g = tmp_path / "game"
    (g / H.REL).parent.mkdir(parents=True)
    (g / H.REL).write_text(STOCK.replace("\n", "\r\n"), encoding="utf-8")
    (g / "Memoria.ini").write_text('[Mod]\nFolderNames = "Higher", "FF9CustomMap-world", "Lower"\n', encoding="utf-8")
    for f in ("Higher", FOLDER, "Lower"):
        (g / f).mkdir()
    return g


def mine(game) -> Path:
    return game / FOLDER / H.REL


def rows_of(path):
    return [r.values for r in H.read(path).rows]


# ---------------------------------------------------------------------------------------------- the table


def test_the_stock_table_parses_and_formats_back_to_the_same_rows(game):
    t = H.stock(str(game))
    assert len(t.rows) == 12 and [r.type for r in t.rows] == [0, 0, 0, 0, 0, 0, 1, 2, 1, 1, 3, 0]
    assert t.rows[7].name == "Blue Narciss" and t.rows[7].get("speed_move") == 240
    again = H.parse(H.format_table(t))
    assert [r.values for r in again.rows] == [r.values for r in t.rows]
    assert [r.name for r in again.rows] == [r.name for r in t.rows]


def test_every_stock_vehicle_is_within_its_own_cap():
    """The caps are the game's own fastest per way of moving (and the boat's measured 480): stock never exceeds them."""
    t = H.parse(STOCK)
    for i in range(10):
        assert t.rows[i].get("speed_move") <= H.SPEED_TOP[t.rows[i].type]
    assert H.SPEED_TOP == {0: 200, 1: 500, 2: 480}


def test_current_reads_the_games_own_and_says_it(game):
    cur = H.current(FOLDER, game=str(game))
    assert Path(cur["reads"]) == game / H.REL
    words = [H.say(cur["rows"][i]) for i in range(10)]
    assert words[0].startswith("The party on foot: speed 112, random battles, goes on land")
    assert "plays" not in words[0] and "plays" not in words[9]                 # the engine sets those two's music
    assert "turns at 36" in words[7] and "goes on the sea" in words[7] and "climbs" not in words[7]
    assert "climbs at 255" in words[8] and "Aboard the Hilda Garde" in words[8]
    assert not any(cur["rows"][i]["changed"] for i in range(10))


def test_the_boat_at_480_writes_one_value_and_keeps_every_other(game):
    out = H.put(FOLDER, game=str(game), edits={7: {"speed": 480}})
    assert out["done"] == "written" and out["backup"] is None
    text = mine(game).read_text(encoding="utf-8")
    assert text.startswith(H.KIT_MARK) and "speed 480 (the game's own: 240)" in text
    got, base = rows_of(mine(game)), rows_of(game / H.REL)
    assert [i for i in range(12) if got[i] != base[i]] == [7]
    assert got[7][H.COLUMNS.index("speed_move")] == 480
    assert [c for c, a, b in zip(H.COLUMNS, got[7], base[7]) if a != b] == ["speed_move"]
    cur = H.current(FOLDER, game=str(game))
    assert Path(cur["reads"]) == mine(game) and cur["rows"][7]["changed"] == ["speed_move"]
    again = H.put(FOLDER, game=str(game), edits={7: {"speed": 480}})
    assert again["done"] == "unchanged"


@pytest.mark.parametrize("mode, edit, says", [
    (7, {"speed": 481}, "past 480"),
    (0, {"speed": 201}, "past 200"),
    (8, {"speed": 501}, "past 500"),
    (4, {"speed": 0}, "at least 1"),
    (0, {"speed": "fast"}, "a number, or a percent"),
    (0, {"turn": 50}, "turns toward the stick"),
    (7, {"climb": 50}, "does not fly"),
    (7, {"battles": "on"}, "have not been measured"),
    (8, {"battles": True}, "have not been measured"),
    (7, {"ground": "deep-blue"}, "keeps its own ground"),
    (2, {"ground": "walking"}, "may not lose ground"),
    (0, {"ground": "sideways"}, "no ground set"),
    (0, {"music": "kuja"}, "sets the party on foot's music itself"),
    (9, {"music": "chocobo"}, "sets the Invincible's music itself"),
    (1, {"music": "polka"}, "no song"),
    (1, {"warp": 1}, "unknown edit"),
])
def test_the_laws_refuse_in_words(game, mode, edit, says):
    with pytest.raises(H.HandlingRefused, match=says):
        H.plan(FOLDER, game=str(game), edits={mode: edit})
    assert not mine(game).exists()


def test_ground_is_another_vehicles_set_exactly_and_only_gained(game):
    base = H.stock(str(game))
    assert H.grounds_for(0, base) == ["walking", "light-blue", "red", "deep-blue", "airship"]
    assert H.grounds_for(3, base) == ["red", "deep-blue", "airship"]
    assert H.grounds_for(7, base) == ["boat"] and H.grounds_for(9, base) == ["airship"]
    H.put(FOLDER, game=str(game), edits={0: {"ground": "light-blue"}})
    row, src = H.read(mine(game)).rows[0], base.rows[2]
    assert row.limit == src.limit and row.get("flg_gake") == src.get("flg_gake") == 1
    assert row.get("speed_move") == 112                                        # the rest of the row is its own


def test_a_percent_speed_is_of_the_games_own(game):
    p = H.plan(FOLDER, game=str(game), edits={0: {"speed": "150%"}, 7: {"speed": "200%"}})
    assert p["rows"][0]["speed"] == 168 and p["rows"][7]["speed"] == 480


def test_battles_switch_off_anywhere_and_on_on_the_ground(game):
    p = H.plan(FOLDER, game=str(game), edits={0: {"battles": "off"}, 1: {"battles": "on"}})
    assert p["rows"][0]["battles"] is False and p["rows"][1]["battles"] is True


def test_reset_puts_a_vehicle_back_and_the_last_one_takes_the_file(game):
    H.put(FOLDER, game=str(game), edits={7: {"speed": 480}})
    H.put(FOLDER, game=str(game), edits={1: {"music": "kuja"}})
    out = H.put(FOLDER, game=str(game), reset=[7])
    assert out["done"] == "written" and H.read(mine(game)).rows[7].get("speed_move") == 240
    out = H.put(FOLDER, game=str(game), reset=[1])
    assert out["done"] == "deleted" and not mine(game).exists()
    H.put(FOLDER, game=str(game), edits={7: {"speed": 300}})
    assert H.put(FOLDER, game=str(game), reset_all=True)["done"] == "deleted" and not mine(game).exists()


def test_a_dry_run_writes_nothing(game):
    out = H.put(FOLDER, game=str(game), edits={7: {"speed": 480}}, dry_run=True)
    assert out["done"] == "written" and not mine(game).exists()


def test_a_higher_folders_table_is_what_the_game_reads_and_an_edit_here_is_refused(game):
    hi = game / "Higher" / H.REL
    hi.parent.mkdir(parents=True)
    hi.write_text(STOCK, encoding="utf-8")
    cur = H.current(FOLDER, game=str(game))
    assert Path(cur["reads"]) == hi and cur["standing"]["above"] == [hi]
    with pytest.raises(H.HandlingRefused, match="Higher loads before"):
        H.put(FOLDER, game=str(game), edits={7: {"speed": 300}})


def test_an_edit_starts_from_the_lower_folders_table_it_replaces(game):
    lo = game / "Lower" / H.REL
    lo.parent.mkdir(parents=True)
    lo.write_text(STOCK.replace("0;0;200;64;0;0;0;0;1;2;1;0;0;300;1;1;0;1074815;3640605951;# Yellow Chocobo",
                                "0;0;150;64;0;0;0;0;1;2;1;0;0;300;1;1;0;1074815;3640605951;# Yellow Chocobo"),
                  encoding="utf-8")
    H.put(FOLDER, game=str(game), edits={7: {"speed": 300}})
    t = H.read(mine(game))
    assert t.rows[1].get("speed_move") == 150 and t.rows[7].get("speed_move") == 300


def test_a_table_the_kit_did_not_write_is_kept_beside_it(game):
    mine(game).parent.mkdir(parents=True)
    mine(game).write_text(STOCK, encoding="utf-8")                              # a hand-made table (no kit mark)
    out = H.put(FOLDER, game=str(game), edits={7: {"speed": 300}})
    assert out["backup"] and Path(out["backup"]).read_text(encoding="utf-8") == STOCK
    assert H.read(mine(game)).rows[7].get("speed_move") == 300


def test_a_table_whose_vehicles_move_another_way_is_refused(game):
    mine(game).parent.mkdir(parents=True)
    mine(game).write_text(STOCK.replace("2;0;240;36", "0;0;240;36"), encoding="utf-8")
    with pytest.raises(H.HandlingRefused, match="moves by type 0, not the game's 2"):
        H.put(FOLDER, game=str(game), edits={0: {"speed": 150}})


def test_a_bad_table_is_refused_in_words(game):
    with pytest.raises(H.HandlingRefused, match="not a number"):
        H.parse("0;0;0x70;64;0;0;0;0;1;2;0;0;1;0;1;0;0;1;1;\n")
    with pytest.raises(H.HandlingRefused, match="outside Byte"):
        H.parse("0;0;112;300;0;0;0;0;1;2;0;0;1;0;1;0;0;1;1;\n")
    with pytest.raises(H.HandlingRefused, match="columns"):
        H.parse("0;0;112;\n")


def test_vehicle_and_song_names(game):
    assert [H.vehicle(k) for k in ("walking", "boat", "Blue Narciss", "hilda", "9", "gold_flying")] == [0, 7, 7, 8, 9, 6]
    assert H.song("kuja") == 4 and H.song("7") == 7 and H.song("Steiner") == 7
    with pytest.raises(H.HandlingRefused, match="no vehicle"):
        H.vehicle("submarine")


# ---------------------------------------------------------------------------------------------- the CLI


def test_the_cli_says_writes_and_refuses(game, tmp_path, capsys):
    assert cli.main(["--game", str(game), "world-handling", "--mod-folder", FOLDER]) == 0
    assert "The Blue Narciss: speed 240" in capsys.readouterr().out
    rep = tmp_path / "r.json"
    assert cli.main(["--game", str(game), "world-handling", "--mod-folder", FOLDER, "--vehicle", "boat",
                     "--speed", "200%", "--dry-run", "--report-json", str(rep)]) == 0
    assert not mine(game).exists() and "PLAN (dry run" in capsys.readouterr().out
    r = json.loads(rep.read_text(encoding="utf-8"))
    assert r["ok"] and r["rows"]["boat"]["speed"] == 480 and r["said"]["boat"] == ["speed 480"]
    assert cli.main(["--game", str(game), "world-handling", "--mod-folder", FOLDER, "--vehicle", "red",
                     "--ground", "deep-blue", "--battles", "on"]) == 0
    assert H.read(mine(game)).rows[3].get("encount") == 1
    assert cli.main(["--game", str(game), "world-handling", "--mod-folder", FOLDER, "--vehicle", "boat",
                     "--speed", "999", "--report-json", str(rep)]) == 2
    assert "past 480" in capsys.readouterr().err
    assert json.loads(rep.read_text(encoding="utf-8"))["refused"]["gate"] == "handling"
    assert cli.main(["--game", str(game), "world-handling", "--mod-folder", FOLDER, "--speed", "150"]) == 2
    assert cli.main(["--game", str(game), "world-handling", "--mod-folder", FOLDER, "--reset-all"]) == 0
    assert not mine(game).exists()


# ---------------------------------------------------------------------------------------------- the dialog


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _dialog(game, asked=None):
    from ff9mapkit.workspace.worldhandling import HandlingDialog

    def confirm(title, text):
        if asked is not None:
            asked.append((title, text))
        return True
    return HandlingDialog(game / FOLDER, str(game), confirm=confirm)


def test_the_dialog_shows_only_what_the_game_reads_for_each_vehicle(app, game):
    dlg = _dialog(game)
    dlg.show()
    seen = {}
    for m in range(10):
        dlg.vehicle_box.setCurrentIndex(dlg.vehicle_box.findData(m))
        seen[m] = (dlg.turn_spin.isVisible(), dlg.climb_spin.isVisible(), dlg.music_box.isVisible(),
                   dlg.speed_spin.maximum(), dlg.battles_box.isEnabled(), dlg.ground_box.isEnabled())
    assert seen[0] == (False, False, False, 200, True, True)
    assert seen[2] == (False, False, True, 200, True, True)
    assert seen[7] == (True, False, True, 480, False, False)
    assert seen[8] == (True, True, True, 500, False, False)
    assert seen[9] == (True, True, False, 500, False, False)
    dlg.close()


def test_the_dialog_says_a_change_applies_it_and_puts_it_back(app, game):
    asked = []
    dlg = _dialog(game, asked)
    dlg.vehicle_box.setCurrentIndex(dlg.vehicle_box.findData(7))
    dlg.speed_spin.setValue(400)
    dlg.turn_spin.setValue(48)
    assert dlg.edit() == {"speed": 400, "turn": 48}
    assert dlg.why_lbl.text().startswith("Apply: The Blue Narciss: speed 400 (the game's own: 240), turns at 48")
    out = dlg._apply()
    assert out["done"] == "written" and asked and "not a draft" in asked[-1][1]
    row = H.read(mine(game)).rows[7]
    assert (row.get("speed_move"), row.get("speed_rotation")) == (400, 48)
    assert dlg.now_lbl.text().startswith("Now: The Blue Narciss: speed 400") and dlg.reset_btn.isEnabled()
    assert dlg.why_lbl.text().startswith("Written. The next world-map load takes it.")
    dlg._reset()
    assert not mine(game).exists() and dlg.now_lbl.text().startswith("Now: The Blue Narciss: speed 240")
    dlg.close()


def test_the_dialog_refuses_in_the_planners_words(app, game):
    dlg = _dialog(game)
    dlg.vehicle_box.setCurrentIndex(dlg.vehicle_box.findData(0))
    dlg.ground_box.setCurrentIndex(dlg.ground_box.findData("red"))
    assert dlg.edit() == {"ground": "red"} and dlg.apply_btn.isEnabled()
    dlg.vehicle_box.setCurrentIndex(dlg.vehicle_box.findData(7))
    dlg.speed_spin.setMaximum(999)                       # past what the box offers: the planner still refuses
    dlg.speed_spin.setValue(600)
    assert "past 480" in dlg.why_lbl.text() and not dlg.apply_btn.isEnabled()
    dlg.close()


def test_the_dialog_will_not_edit_under_a_higher_folders_table(app, game):
    hi = game / "Higher" / H.REL
    hi.parent.mkdir(parents=True)
    hi.write_text(STOCK, encoding="utf-8")
    dlg = _dialog(game)
    assert not dlg.apply_btn.isEnabled() and "Higher loads before" in dlg.why_lbl.text()
    dlg.close()


def test_the_world_tab_menu_opens_the_dialog_on_its_folder(app, game, monkeypatch):
    from ff9mapkit.workspace import worlddoc as WD
    opened = []

    class _Census:
        root = game / FOLDER
    doc = WD.WorldDoc.__new__(WD.WorldDoc)                # the opener alone: no window to build
    doc._census, doc._game = _Census(), str(game)
    doc._handling_ask = lambda parent, root, g: opened.append((root, g)) or "shown"
    assert WD.WorldDoc.open_handling(doc) == "shown" and opened == [(game / FOLDER, str(game))]
    notes = []
    doc._census = None
    doc._prefab_note = lambda text, state: notes.append(text)
    assert WD.WorldDoc.open_handling(doc) is None and "world folder" in notes[0]
    assert "handling" in WD.BLANK_TOOLS


# ---------------------------------------------------------------------------------------------- the install


def test_the_installs_own_table_is_the_stock_one():
    """Install-gated: Memoria's installed table is the twelve rows this test transcribes (the kit edits against it)."""
    from ff9mapkit import config
    try:
        g = config.find_game_path(None)
    except config.ConfigError:
        import warnings
        warnings.warn("no FF9 install: the installed vehicle table went unchecked")
        pytest.skip("no FF9 install")
    p = Path(g) / H.REL
    if not p.is_file():
        pytest.skip("no installed vehicle table")
    assert rows_of(p) == [r.values for r in H.parse(STOCK).rows]
