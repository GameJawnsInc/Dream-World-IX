"""Ask-user #14 (low-risk half) + #7 (tree half) -- the Inspector stops lying and starts jumping.

#14: 'Select something on the left.' is an INSTRUCTION, only true on the tree-driven Editor tab with a
populated tree (anywhere else a tree click JUMPS you away, and over an empty tree there is nothing to
select). The untouched inspector now shows a thin muted rule in the false cases instead.

#7: the CONTENTS rollup's tallies ('3 NPCs, BGM, ...') were inert muted text one line under a linked
encounter -- the call-site law's exhibit. Every tally is now a ``goto:tree:`` link that lands its own
tree row (group header for lists, section node for singles, member-row fallback -- never a dead click).

Headless (offscreen), NO_THUMBS -- opening a field must not touch any preview cache; prefs are isolated
by the root conftest's autouse ``_isolate_user_config``.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication                                     # noqa: E402

from ff9mapkit.workspace import anim                                           # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)                              # a test that leaves motion on strands real animations
    _apply_app_theme(app, pick_palette("dark"))
    w = Workspace(pick_palette("dark"))
    w.show()
    app.processEvents()
    yield w
    w.close()


def _open_test_field(win, tmp_path, app):
    """A loose field with a list section (npc), two singles (music + encounter), and a name the rollup
    links will carry."""
    p = tmp_path / "T.field.toml"
    p.write_text(
        '[field]\nname = "T"\nid = 30100\n\n'
        '[music]\nsong = 42\n\n'
        '[encounter]\nscene = 67\nfreq = 32\n\n'
        '[[npc]]\nname = "bob"\npreset = "vivi"\ndialogue = "hi"\n',
        encoding="utf-8")
    assert win.open_field(str(p))
    app.processEvents()
    return p


# --------------------------------------------------------------------- #14: the tab-aware empty-state
def test_the_untouched_inspector_never_instructs_where_following_is_a_jump(win, app):
    """With nothing ever inspected: Home (empty tree) and a self-contained tab both show the thin muted
    rule -- never 'Select something on the left.', which is false in both places."""
    assert "Select something" not in win.insp_body.text(), "empty tree: nothing to select, no instruction"
    win.tabs.setCurrentWidget(win.build_deploy)
    app.processEvents()
    assert "Select something" not in win.insp_body.text(), "a self-contained tab never shows the instruction"
    assert win.insp_body.text(), "presence, not a blank void -- the rule is drawn"


def test_a_mounted_card_ends_the_empty_states_watch(win, app, tmp_path):
    """Opening a field mounts a real card; switching to a self-contained tab must keep the CARD (content
    stays put across tabs, as it always has) -- the tab-aware refresh only owns the never-touched state."""
    _open_test_field(win, tmp_path, app)
    card = win.insp_body.text()
    assert card and "Select something" not in card, "a real card mounted on open"
    win.tabs.setCurrentWidget(win.build_deploy)
    app.processEvents()
    assert win.insp_body.text() == card, "the card survives the tab change untouched"


# ------------------------------------------------------------------------- #7: rollup tallies are links
def test_every_rollup_tally_is_a_tree_link(win, app, tmp_path):
    """The Contents line links each tally: the npc LIST, and the music + encounter SINGLES ('BGM' was the
    proposal's named inert exhibit)."""
    _open_test_field(win, tmp_path, app)
    body = win.insp_body.text()
    assert 'href="goto:tree:T:npc"' in body, body
    assert 'href="goto:tree:T:music"' in body, "BGM must carry the jump it always named"
    assert 'href="goto:tree:T:encounter"' in body


def test_a_rollup_link_lands_its_own_tree_row(win, app, tmp_path):
    """Dispatching the npc tally's href selects the NPCs group row (the _reveal_after_undo resolve,
    finally spent from the rollup)."""
    _open_test_field(win, tmp_path, app)
    mi = win._member_items["T"]
    win.tree.expandItem(mi)                              # build the lazy subtree so the group row exists
    app.processEvents()
    win._inspect_link("goto:tree:T:npc")
    app.processEvents()
    p = win._payload(win.tree.currentItem())
    assert p and p[0] == "group" and p[2] == "npc", f"landed {p!r}, not the NPCs group"


def test_a_rollup_link_is_never_a_dead_click(win, app, tmp_path):
    """An EMPTY section's tree row still exists (group headers show their count + Add), so the jump
    lands it -- and an href for a member that is gone (stale card) is a guarded no-op, never a crash."""
    _open_test_field(win, tmp_path, app)
    win._inspect_link("goto:tree:T:gateway")             # no gateways authored -> the (0) group row
    app.processEvents()
    p = win._payload(win.tree.currentItem())
    assert p and p[0] == "group" and p[2] == "gateway", f"landed {p!r}, not the Gateways group"
    before = win.tree.currentItem()
    win._inspect_link("goto:tree:GONE:npc")              # a member that no longer exists
    app.processEvents()
    assert win.tree.currentItem() is before, "a stale href changes nothing (and crashes nothing)"


# ------------------------------------------------------------------ the card fits its pane
def test_thumb_img_attr_fences_the_rendered_width_to_the_pane():
    """A rich-text <img> is atomic: its declared width floors the whole card's wrap width, and the
    inspector's h-bar-off scroll host CLIPS past the viewport. So the attr must be a function of the
    pane, never a constant (width="300" in the 240px default pane was the shipped clip)."""
    import re
    from ff9mapkit.workspace.shell import Workspace
    f = Workspace._thumb_img_attr
    assert f(400, 300, 220) == 'width="220"', "landscape squeezed: the pane wins over the 300 cap"
    assert f(400, 300, 900) == 'width="300"', "landscape roomy: the historical cap holds"
    assert f(0, 0, 220) == 'width="220"', "a null pixmap still fences to the pane"
    for w, h, avail in [(300, 600, 150), (300, 600, 220), (256, 1024, 200)]:
        m = re.fullmatch(r'height="(\d+)"', f(w, h, avail))
        assert m, "a tall room caps by height"
        hh = int(m.group(1))
        assert hh <= 380 and (hh * w) // h <= avail, "the rendered width never exceeds the pane"


def test_the_inspector_thumbnail_bakes_the_pane_width_and_refits_on_resize(win, app, tmp_path):
    """The bake must follow the pane at render time, and a pane resize must arm the coalesced re-bake --
    otherwise the card keeps wrapping at the old width and the pane clips it (the '2 cutscenes (8 ste'
    rollup). Relationship asserts only: the html quotes the SAME width the pane reports, this run."""
    from PySide6.QtGui import QPixmap
    png = tmp_path / "thumb.png"
    pm = QPixmap(400, 200)
    pm.fill()                                          # an uninitialized pixmap saves garbage
    assert pm.save(str(png))
    win.thumbs.request = lambda *a, **k: str(png)      # the warm-cache answer, no install touched
    win.tabs.setCurrentWidget(win.map)                  # a card tab: Home declares no side panes, and the
    #                                                    Editor's card is shut beside its room (direction B)
    app.processEvents()
    win._insp_scroll.setFixedWidth(320)                # a known-wide pane first: offscreen's default is
    app.processEvents()                                # cramped enough to sit ON the 160 floor already
    _open_test_field(win, tmp_path, app)
    sp = win._central_split                            # a standalone field opens on its Editor, whose card
    sp.moveSplitter(sp.width() - 340, 2)               # starts shut beside the room (direction B): one
    app.processEvents()                                # drag opens it, as the author would
    assert sp.sizes()[2] > 0
    win._refit_inspector()
    avail = win._insp_avail()
    assert f'width="{min(300, avail)}"' in win.insp_body.text(), \
        "the baked img width is the pane's own, not a constant"
    win._insp_scroll.setFixedWidth(210)                # squeeze the pane (still above the 160 floor)
    app.processEvents()
    assert win._insp_refit.isActive(), "a pane resize arms the coalesced refit timer"
    win._refit_inspector()
    new_avail = win._insp_avail()
    assert new_avail < avail
    assert f'width="{min(300, new_avail)}"' in win.insp_body.text(), \
        "after a squeeze the card re-bakes to the new width instead of clipping at the old one"
