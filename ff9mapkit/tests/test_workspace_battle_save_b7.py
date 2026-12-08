"""Fences for the Battle + Save lane of GUI audit batch 7.

* P1 -- Battle Check ignored a refused fold: it validated the data BEHIND a form that does not parse and
  could call a stale battle clean. It now checks nothing and names the form and the field; every other
  refusal (a node switch, an Add, Save) names the field too, instead of "fix the highlighted field".
* P2 -- Battle Save rewrote the file with a plain ``write_text`` and dropped every comment, battle-import's
  guidance included. The write is atomic now, and a file that holds comments is first copied to
  ``<name>.bak`` (never overwritten); the Save, ``save()`` and Save All paths each say where they went.
* P3 -- the Fork dialog's install lists (BBGs / battle scenes) were read on the GUI thread (~1.3 s first
  use on the owner's machine, the window frozen). The read runs on a worker; the Browse button says so.
* P4 -- a failed save load left the OLD file's name, its Edit target and live Preview / Apply buttons
  that did nothing (both save docs: the shell opens a save into each).
* P5 -- Set / Clear flags refused the project's own flag names (``resolve`` was handed ``{}``).

Offscreen, behaviour and data only -- no width or font claim. Every battle.toml and every save is built
under ``tmp_path`` (never a real save, never the install); the prefs store is pinned by the root
conftest, and the one Workspace built here finds an EMPTY tmp game folder with the fall-through closed.
"""
from __future__ import annotations

import base64
import os
import threading
import time
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QProcess                                       # noqa: E402
from PySide6.QtWidgets import (QApplication, QDialog, QLineEdit, QMessageBox, QPushButton,   # noqa: E402
                               QVBoxLayout)

from ff9mapkit import save as S                                           # noqa: E402
from ff9mapkit.editor.theme import pick_palette                           # noqa: E402
from ff9mapkit.workspace import anim, battledoc                           # noqa: E402
from ff9mapkit.workspace.battledoc import BattleDoc                       # noqa: E402
from ff9mapkit.workspace.savedoc import ItemEquipDoc, StoryStateDoc       # noqa: E402

_PLAIN = """[battlemap]
bbg = "BBG_B013"

[scene]

[[scene.enemy]]
slot = 0
"""


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Every game lookup lands on an EMPTY tmp game folder, never the developer's install: the folder is
    made first (find_game_path trusts a path only when it exists) and the fall-through is closed."""
    from ff9mapkit import config
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])


def _pump_until(cond, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not cond() and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    return cond()


def _doc(posts=None):
    """A BattleDoc whose Problems posts land in ``posts`` as ``(verdict, [Problem])``."""
    sink = posts if posts is not None else []
    return BattleDoc(pick_palette("dark"), problems=lambda v, rows: sink.append((v, rows)))


def _texts(posts):
    return [p.message for _v, rows in posts for p in rows]


def _battle(tmp_path, text=_PLAIN, name="battle.toml"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


def _type_into_hp(doc, text):
    """Mount the first enemy slot and TYPE into its HP box (the real widget, so on_change marks it)."""
    row = next(r for r, n in enumerate(doc._nodes) if n[0] == "enemy")
    doc.nodes.setCurrentRow(row)
    hp = next(w for w in doc.host.findChildren(QLineEdit) if w.accessibleName() == "HP")
    hp.setText(text)
    assert doc._touched
    return row


# ================================================================== P1: Check uses the fold's verdict
def test_check_refuses_an_invalid_form_and_names_the_field(app, tmp_path, monkeypatch):
    """Check ran ``validate_battle`` over the data behind a form that did not fold -- a stale battle could
    read 'no problems'. It must check nothing and say which form and which field."""
    from ff9mapkit.battle import build as B
    ran = []
    monkeypatch.setattr(B, "validate_battle", lambda proj: ran.append(proj) or [])
    posts = []
    doc = _doc(posts)
    assert doc.load(str(_battle(tmp_path)))
    _type_into_hp(doc, "abc")
    posts.clear()
    doc._check()
    assert not ran, "Check validated the stale data behind a form that does not parse"
    msgs = _texts(posts)
    assert msgs and "HP" in msgs[0] and "'abc'" in msgs[0] and "Enemy slot 0" in msgs[0], msgs
    assert "did not run" in msgs[0], msgs
    assert posts[-1][0].level == "error", posts[-1][0]


def test_check_still_validates_a_good_form(app, tmp_path, monkeypatch):
    from ff9mapkit.battle import build as B
    ran = []
    monkeypatch.setattr(B, "validate_battle", lambda proj: ran.append(proj) or [])
    doc = _doc()
    assert doc.load(str(_battle(tmp_path)))
    _type_into_hp(doc, "900")
    doc._check()
    assert ran, "a form that folds is checked"
    assert doc.data["scene"]["enemy"][0]["hp"] == 900, "Check validates what the form shows"


def test_a_refused_node_switch_names_the_field(app, tmp_path):
    """The node-switch refusal (batch 2) said 'fix the highlighted field'; the audit asks it to say which."""
    posts = []
    doc = _doc(posts)
    assert doc.load(str(_battle(tmp_path)))
    row = _type_into_hp(doc, "abc")
    posts.clear()
    doc.nodes.setCurrentRow(0)                         # click Map
    assert doc.nodes.currentRow() == row
    msgs = _texts(posts)
    assert msgs and "HP: expected a whole number, got 'abc'" in msgs[0], msgs


def test_save_all_reason_names_the_field(app, tmp_path):
    """``save()`` is what the shell's Save All runs; its ``last_error`` is the reason Save All prints."""
    doc = _doc()
    assert doc.load(str(_battle(tmp_path)))
    _type_into_hp(doc, "abc")
    assert doc.save() is False
    assert "HP" in doc.last_error and "'abc'" in doc.last_error, doc.last_error


# ================================================================== P2: Save keeps the comments, atomically
def _imported_text():
    from ff9mapkit.battle import extract as ex          # the template battle-import writes (pure, no install)
    return ex._battle_toml("BBG_B013", "fight", 5000, 3, 2)


def test_save_keeps_battle_imports_comments_in_a_bak(app, tmp_path):
    original = _imported_text()
    assert battledoc.has_toml_comment(original)
    p = _battle(tmp_path, original)
    posts = []
    doc = _doc(posts)
    assert doc.load(str(p))
    doc._add_enemy()
    assert doc.save()
    bak = tmp_path / "battle.toml.bak"
    assert bak.is_file(), "Save dropped battle-import's comments with no copy kept"
    assert bak.read_text(encoding="utf-8") == original, "the .bak must be the file as it was"
    assert len(tomllib.loads(p.read_text(encoding="utf-8"))["scene"]["enemy"]) == 1
    assert "battle.toml.bak" in doc.last_note
    assert any("battle.toml.bak" in m for m in _texts(posts)), "save() must say where the comments went"
    doc._add_enemy()                                    # the rewritten file has no comments: no second copy
    assert doc.save()
    assert not (tmp_path / "battle.toml.bak.2").exists()
    assert doc.last_note == ""
    assert bak.read_text(encoding="utf-8") == original, "a .bak is never overwritten"


def test_the_save_button_says_where_the_comments_went(app, tmp_path):
    p = _battle(tmp_path, _imported_text())
    posts = []
    doc = _doc(posts)
    assert doc.load(str(p))
    doc.nodes.setCurrentRow(0)
    posts.clear()
    doc._save()
    msgs = _texts(posts)
    assert any("battle.toml.bak" in m and "comments" in m for m in msgs), msgs
    assert posts[-1][0].level == "warn"


def test_a_file_without_comments_gets_no_bak(app, tmp_path):
    p = _battle(tmp_path)
    doc = _doc()
    assert doc.load(str(p))
    doc._add_enemy()
    assert doc.save()
    assert not list(tmp_path.glob("*.bak*"))
    assert doc.last_note == ""


def test_save_is_atomic(app, tmp_path, monkeypatch):
    """A failure while the new text lands must leave the old file whole (a plain write_text truncates
    first) and say the save failed."""
    p = _battle(tmp_path)
    before = p.read_bytes()
    doc = _doc()
    assert doc.load(str(p))
    doc._add_enemy()

    def _boom(*_a, **_k):
        raise OSError("disk full")
    monkeypatch.setattr(os, "replace", _boom)
    assert doc.save() is False, "a write that did not land reported success"
    monkeypatch.undo()
    assert p.read_bytes() == before, "the old battle.toml was damaged by a failed write"
    assert not list(tmp_path.glob("*.tmp")), "the staging file must not be left behind"
    assert "disk full" in doc.last_error and doc.has_unsaved()


@pytest.mark.parametrize("text, has", [
    ('a = 1\n', False),
    ('# a note\na = 1\n', True),
    ('a = 1  # trailing\n', True),
    ('a = "#not a comment"\n', False),
    ("a = '#literal'\n", False),
    ('a = "esc \\" # still a string"\n', False),
    ('a = """\nmulti # line\n"""\n', False),
    ("a = '''\nmulti # line\n'''\n", False),
    ('a = """x""""  # after\n', True),
])
def test_has_toml_comment(text, has):
    assert tomllib.loads(text) is not None
    assert battledoc.has_toml_comment(text) is has


@pytest.fixture
def win(app, monkeypatch):
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    _apply_app_theme(app, pick_palette("dark"))
    w = Workspace(pick_palette("dark"))
    monkeypatch.setattr(w.world_doc, "shutdown", lambda: None)
    w.show()
    app.processEvents()
    yield w
    p = getattr(w, "proc", None)
    if p is not None and p.state() != QProcess.ProcessState.NotRunning:
        p.kill()
        p.waitForFinished(3000)
    w._close_after_job = False
    w.close()


def test_save_all_says_where_the_comments_went(win, tmp_path):
    """Save All posts its own summary over the doc's: the .bak note must be in it (THE CALL-SITE LAW)."""
    p = _battle(tmp_path, _imported_text())
    assert win.battle.load(str(p))
    win.battle._add_enemy()
    assert win._save_all()
    assert (tmp_path / "battle.toml.bak").is_file()
    rows = [win.problems.item(i).text() for i in range(win.problems.count())]
    assert any("battle.toml.bak" in r for r in rows), rows


# ================================================================== P3: the install list reads off the GUI thread
def test_the_install_list_is_read_off_the_gui_thread(app):
    seen, release = {}, threading.Event()

    def loader():
        seen["thread"] = threading.current_thread()
        release.wait(2)
        return ["BBG_B001", "BBG_B013"]

    doc = _doc()
    doc._choose = lambda _title, rows: rows[1]
    edit = QLineEdit()
    doc._pick_install_list("Battle backgrounds", loader, edit, "bbg")
    returned_first = not release.is_set()
    release.set()
    assert _pump_until(lambda: edit.text() == "BBG_B013"), "the list never opened once the read landed"
    assert seen["thread"] is not threading.main_thread(), "the install was read on the GUI thread"
    assert returned_first
    calls = []
    doc._pick_install_list("Battle backgrounds", lambda: calls.append(1) or [], edit, "bbg")
    assert not calls, "a second Browse reads the session cache, not the install"


def test_the_browse_button_shows_the_read_and_comes_back(app):
    release = threading.Event()
    doc = _doc()
    doc._choose = lambda _title, rows: rows[0]
    dlg = QDialog()
    lay = QVBoxLayout(dlg)
    edit, btn = QLineEdit(), QPushButton("Browse…")
    lay.addWidget(edit)
    lay.addWidget(btn)
    dlg.show()
    try:
        doc._pick_install_list("Battle scenes", lambda: release.wait(2) and ["EF_R007"], edit, "scene", btn)
        assert not btn.isEnabled() and btn.text() == "Reading install…"
        doc._pick_install_list("Battle scenes", lambda: pytest.fail("a second read started"), edit, "scene", btn)
        release.set()
        assert _pump_until(lambda: btn.isEnabled())
        assert btn.text() == "Browse…" and edit.text() == "EF_R007"
    finally:
        dlg.close()
        dlg.deleteLater()


def test_a_read_that_lands_after_the_dialog_closed_opens_nothing(app):
    release = threading.Event()
    doc = _doc()
    doc._choose = lambda _title, _rows: pytest.fail("a list opened over a closed Fork dialog")
    dlg = QDialog()
    lay = QVBoxLayout(dlg)
    edit, btn = QLineEdit(), QPushButton("Browse…")
    lay.addWidget(edit)
    lay.addWidget(btn)
    dlg.show()
    doc._pick_install_list("Battle backgrounds", lambda: release.wait(2) and ["BBG_B013"], edit, "bbg", btn)
    dlg.close()
    release.set()
    assert _pump_until(lambda: "bbg" in doc._install_lists), "the read is still cached for the next Browse"
    assert edit.text() == ""
    dlg.deleteLater()


class _NoBox:
    """A QMessageBox stand-in, name-swapped into battledoc so no static box can exec a modal here."""
    StandardButton = QMessageBox.StandardButton
    calls = []

    @classmethod
    def warning(cls, *a, **k):
        cls.calls.append(("warning", a))

    @classmethod
    def information(cls, *a, **k):
        cls.calls.append(("information", a))


def test_a_failed_read_warns_through_the_seam(app, monkeypatch):
    monkeypatch.setattr(battledoc, "QMessageBox", _NoBox)
    doc = _doc()
    said = []
    doc._warn = lambda title, text: said.append((title, text))

    def boom():
        raise RuntimeError("no install")
    doc._pick_install_list("Battle backgrounds", boom, QLineEdit(), "bbg")
    assert _pump_until(lambda: said)
    assert "UnityPy" in said[0][1] and "no install" in said[0][1]
    assert "bbg" not in doc._install_lists, "a failure is not cached"


def test_the_fork_dialog_hands_each_browse_its_button(app, monkeypatch):
    """THE CALL-SITE LAW: the busy label exists only if the Fork dialog passes its Browse button."""
    got = []
    doc = BattleDoc(pick_palette("dark"), run=lambda *a, **k: True, kit_root=".")
    monkeypatch.setattr(doc, "_pick_install_list", lambda *a: got.append(a))
    monkeypatch.setattr(doc, "_pick_out", lambda _edit: None)   # the Write-to Browse: a native folder picker

    class _ClickBrowse(QDialog):
        def exec(self):
            for b in self.findChildren(QPushButton):
                if b.text() == "Browse…":
                    b.click()
            return QDialog.DialogCode.Rejected
    monkeypatch.setattr(battledoc, "QDialog", _ClickBrowse)
    doc._fork_dialog()
    keys = [a[3] for a in got]
    assert "bbg" in keys and "scene" in keys, got
    assert all(isinstance(a[4], QPushButton) and a[4].text() == "Browse…" for a in got), got


# ================================================================== P4: a failed save load resets the doc
def _geg(sc):
    g = bytearray(2048)
    g[0], g[1] = sc & 0xFF, sc >> 8 & 0xFF
    return bytes(g)


def _make_save(geg_by_block):
    AES = pytest.importorskip("Crypto.Cipher.AES")
    key, iv = S._key_iv()
    nblocks = max(geg_by_block) + 1
    data = bytearray(S.BASE_SAVE_BLOCK_OFFSET + S.SAVE_BLOCK_SIZE * nblocks)
    for n, geg in geg_by_block.items():
        pt = bytearray(S.SAVE_BLOCK_SIZE)
        pt[0:4] = b"SAVE"
        b64 = base64.b64encode(geg)
        pt[23:23 + len(b64)] = b64
        data[S.BASE_SAVE_BLOCK_OFFSET + S.SAVE_BLOCK_SIZE * n:
             S.BASE_SAVE_BLOCK_OFFSET + S.SAVE_BLOCK_SIZE * (n + 1)] = \
            AES.new(key, AES.MODE_CBC, iv).encrypt(bytes(pt))
    return bytes(data)


def _story(tmp_path, out):
    p = tmp_path / "SavedData_ww.dat"
    p.write_bytes(_make_save({1: _geg(2500)}))
    doc = StoryStateDoc(pick_palette("dark"), output=out.append)
    assert doc.load(str(p))
    doc.slots.setCurrentRow(0)
    return doc, p


def _junk(tmp_path):
    j = tmp_path / "junk.dat"
    j.write_bytes(b"not a save at all")
    return j


def test_a_fresh_story_doc_has_nothing_to_preview_or_apply(app):
    doc = StoryStateDoc(pick_palette("dark"), output=[].append)
    assert not doc.preview_btn.isEnabled() and not doc.apply_btn.isEnabled()


def test_a_failed_story_load_leaves_nothing_that_looks_loaded(app, tmp_path):
    out = []
    doc, p = _story(tmp_path, out)
    assert doc.preview_btn.isEnabled() and doc.apply_btn.isEnabled()
    assert "Editing:" in doc.edit_target.text()
    assert not doc.load(str(_junk(tmp_path)))
    assert str(p) not in doc.path_lbl.text() and "junk.dat" in doc.path_lbl.text(), doc.path_lbl.text()
    assert "Editing:" not in doc.edit_target.text(), doc.edit_target.text()
    assert not doc.preview_btn.isEnabled() and not doc.apply_btn.isEnabled(), \
        "Preview / Apply stayed live over a save that is not loaded"
    assert doc.b_slot.count() == 0, "the Diff tab still listed the old file's slots"


def test_a_failed_load_disarms_undo_and_the_same_file_rearms_it(app, tmp_path):
    out = []
    doc, p = _story(tmp_path, out)
    doc._confirm = lambda detail: True
    doc.set_var.setText("8720")
    doc._apply()                                       # writes a .bak under tmp_path -> undo armed
    assert doc.undo_btn.isEnabled()
    assert not doc.load(str(_junk(tmp_path)))
    assert not doc.undo_btn.isEnabled(), "Undo stayed live for a file no longer shown"
    assert doc.load(str(p))
    assert doc.undo_btn.isEnabled(), "re-opening the edited file re-arms its undo"


def _extra_file(tmp_path, name, gil):
    from ff9mapkit import sjbinary as SJ
    c, pl, info = SJ.SJClass(), SJ.SJClass(), SJ.SJClass()
    pl.add("name", SJ.SJData(SJ.VALUE, "Zidane"))
    info.add("slot_no", SJ.SJData(SJ.INT, 0))
    pl.add("info", info)
    pl.add("equip", SJ.SJArray([SJ.SJData(SJ.INT, x) for x in [1, 112, 88, 149, 255]]))
    c.add("players", SJ.SJArray([pl]))
    c.add("gil", SJ.SJData(SJ.INT, gil))
    c.add("items", SJ.SJArray([]))
    root = SJ.SJClass()
    root.add("95000_Setting", SJ.SJClass())
    root.add("40000_Common", c)
    fp = tmp_path / name
    fp.write_bytes(SJ.dumps(root))
    return fp


def test_a_failed_item_load_leaves_nothing_that_looks_loaded(app, tmp_path):
    out = []
    good = _extra_file(tmp_path, "SavedData_ww_Memoria_0_2.dat", gil=12345)
    doc = ItemEquipDoc(pick_palette("dark"), output=out.append)
    assert doc.load(str(good))
    doc.slots.setCurrentRow(0)
    assert "Editing:" in doc.edit_target.text() and doc.gil_var.text() == "12345"
    assert not doc.load(str(_junk(tmp_path)))
    assert str(good) not in doc.path_lbl.text() and "junk.dat" in doc.path_lbl.text(), doc.path_lbl.text()
    assert "Editing:" not in doc.edit_target.text() and doc.gil_var.text() == ""
    assert not doc.undo_btn.isEnabled()


# ================================================================== P5: Set / Clear flags take the project's names
def _flag_set(path, block, bit):
    g = S.FF9Save.load(str(path)).gEventGlobal(block)
    return (g[bit >> 3] >> (bit & 7)) & 1


def test_set_flags_take_the_projects_own_names(app, tmp_path):
    out = []
    doc, p = _story(tmp_path, out)
    doc.set_flag_names({8720: "got_sword", 8721: "Gate Open"})   # what the shell pushes on project open
    doc.set_var.setText("got_sword, gate open")                  # case / spacing as resolve() normalises
    doc._preview()
    assert not any("Cannot apply" in t for t in out), out
    doc._confirm = lambda detail: True
    doc._apply()
    assert _flag_set(p, 1, 8720) == 1 and _flag_set(p, 1, 8721) == 1
    doc.clear_var.setText("GOT_SWORD")
    doc.set_var.setText("")
    doc._apply()
    assert _flag_set(p, 1, 8720) == 0 and _flag_set(p, 1, 8721) == 1


def test_an_unknown_or_ambiguous_name_is_refused_by_name(app, tmp_path):
    out = []
    doc, _p = _story(tmp_path, out)
    doc.set_flag_names({8720: "door", 8730: "door", 8740: "<ambiguous: a / b>"})
    doc.set_var.setText("door")
    doc._preview()
    assert "8720" in out[-1] and "8730" in out[-1] and "more than one bit" in out[-1], out[-1]
    doc.set_var.setText("<ambiguous: a / b>")
    doc._preview()
    assert "Cannot apply" in out[-1] and "unknown flag name" in out[-1], out[-1]
    doc.set_var.setText("8720")                                  # a bit number always passes straight through
    out.clear()
    doc._preview()
    assert out and "Cannot apply" not in out[-1], out
