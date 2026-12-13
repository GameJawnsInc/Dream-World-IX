"""The Build & Deploy tab's Revert button names the undo it will run.

It read "Revert test deploy" on every field destination, so the docs' "Install to game ... Revert
undoes it" sent the user to a button that said it undid a test-slot deploy. The label now follows the
selected destination, the same radios `_revert_plan` reads to pick the undo script.

Headless (offscreen). Drives the real BuildDoc; no deploy runs.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication          # noqa: E402

from ff9mapkit.editor.theme import pick_palette     # noqa: E402
from ff9mapkit.workspace.builddoc import BuildDoc   # noqa: E402

_REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _doc(app, tmp_path):
    doc = BuildDoc(pick_palette("dark"), _REPO, run=lambda argv, **kw: True,
                   problems=lambda *a, **k: None)
    p = tmp_path / "F.field.toml"
    p.write_text('[field]\nid = 30123\nname = "RVLBL"\narea = 11\n', encoding="utf-8")
    doc.path.setText(str(p))
    return doc


@pytest.mark.parametrize("radio, label", [
    ("rb_test", "Revert test deploy"),
    ("rb_own", "Revert own-id deploy"),
    ("rb_game", "Revert install"),
    ("rb_other", "Revert"),
])
def test_revert_label_follows_the_destination(app, tmp_path, radio, label):
    doc = _doc(app, tmp_path)
    getattr(doc, radio).setChecked(True)
    assert doc.rev.text() == label
    if radio == "rb_other":
        assert not doc.rev.isEnabled(), "Build only deploys nothing, so there is nothing to revert"


def test_revert_label_and_revert_plan_agree(app, tmp_path):
    """The label must name the same undo _revert_plan picks from the same radios."""
    doc = _doc(app, tmp_path)
    doc.rb_game.setChecked(True)
    assert doc._revert_plan()[1] == "install" and doc.rev.text() == "Revert install"
    doc.rb_test.setChecked(True)
    assert doc._revert_plan()[1].startswith("test field") and doc.rev.text() == "Revert test deploy"
    doc.rb_own.setChecked(True)
    assert doc._revert_plan()[1] == "field 30123" and doc.rev.text() == "Revert own-id deploy"


def test_battle_trigger_hint_does_not_exclude_forked_scenes(app):
    """battle/deploy.py wires the trigger for any project that mints a scene -- a forked scene too -- so
    the hint must not tell the user it is "not for a reskin/fork"."""
    doc = BuildDoc(pick_palette("dark"), _REPO, run=lambda argv, **kw: True,
                   problems=lambda *a, **k: None)
    text = doc.trigger_hint.text()
    assert "not a reskin/fork" not in text and "Mint scene id" in text
