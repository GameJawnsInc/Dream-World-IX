"""The Build & Deploy destination a user CLICKS sticks to that project.

Walking tutorials S1-S3: a verbatim fork defaults to In-place on its donor, the tutorial has you pick
"Deploy at its own id", and the choice was lost twice -- every new Workspace session, and every time a fork of
another donor was opened (S3 forks a second room, then reopens the first). F9 then deployed onto the real
donor field instead of the fork's own id. Prefs are pinned to a tmp dir by the root conftest.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication          # noqa: E402

from ff9mapkit import prefs                          # noqa: E402
from ff9mapkit.editor.theme import pick_palette     # noqa: E402
from ff9mapkit.workspace.builddoc import BuildDoc   # noqa: E402

_REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _doc():
    doc = BuildDoc(pick_palette("dark"), _REPO, run=lambda argv, **kw: True, problems=lambda *a, **k: None)
    doc._confirm = lambda *a, **k: True
    return doc


def _fork(tmp, stem, fid, donor):
    d = tmp / stem
    d.mkdir()
    p = d / f"{stem}.field.toml"
    p.write_text(f'[field]\nid = {fid}\nname = "{stem.upper()}"\narea = 20\n\n'
                 f'[verbatim_eb]\nbin = "x.bin"\ndonor = {donor}\n', encoding="utf-8")
    return p


def test_own_id_survives_opening_another_fork_and_coming_back(app, tmp_path):
    room1, room2 = _fork(tmp_path, "room1", 4200, 1911), _fork(tmp_path, "room2", 4201, 310)
    doc = _doc()
    doc.path.setText(str(room1))
    assert doc.rb_inplace.isChecked(), "a fork's first default is still In-place"
    doc.rb_own.setChecked(True)                        # S1: the user picks Deploy at its own id
    doc.path.setText(str(room2))                       # S3: fork the second room
    assert doc.rb_inplace.isChecked(), "a project with no pick of its own still defaults to In-place"
    doc.path.setText(str(room1))                       # S3: reopen the first room
    assert doc.rb_own.isChecked() and not doc.rb_inplace.isChecked(), \
        "room 1's own-id pick came back; it used to snap to In-place on field 1911"
    assert doc.deploy_dest_key() == ("own", 4200)


def test_own_id_survives_a_new_session(app, tmp_path):
    room1 = _fork(tmp_path, "room1", 4200, 1911)
    first = _doc()
    first.path.setText(str(room1))
    first.rb_own.setChecked(True)
    later = _doc()                                     # a fresh Workspace session
    later.path.setText(str(room1))
    assert later.rb_own.isChecked() and not later.rb_inplace.isChecked()


def test_a_clicked_in_place_is_remembered_too(app, tmp_path):
    room1 = _fork(tmp_path, "room1", 4200, 1911)
    doc = _doc()
    doc.path.setText(str(room1))
    doc.rb_test.setChecked(True)
    doc.rb_inplace.setChecked(True)                    # the user goes back to In-place on purpose
    assert prefs.deploy_dest_for(room1) == "inplace"
    assert prefs.deploy_dest() != "inplace", "In-place is never a GLOBAL preference"
    later = _doc()
    later.path.setText(str(room1))
    assert later.rb_inplace.isChecked()


def test_the_automatic_default_is_not_saved_as_a_choice(app, tmp_path):
    room1 = _fork(tmp_path, "room1", 4200, 1911)
    doc = _doc()
    doc.path.setText(str(room1))
    assert doc.rb_inplace.isChecked()
    assert prefs.deploy_dest_for(room1) is None, "only a click is a preference (the squeeze law)"
