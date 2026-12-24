"""Fences for the no-emoji pass's SHELL lane (C2): the Workspace shell, the Ctrl-K palette, the breadcrumb and the
feedback glyphs draw no colour-emoji character. Every warning, verdict and pictogram is an icons.py shape in the
ink, or a word.

THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): a character Windows draws from Segoe UI Emoji paints
as a COLOUR BITMAP that ignores the app's ink -- unreadable on dark grounds, off-language everywhere. The lane spends
the mechanisms the M-lane built (tests/test_workspace_marks_b10.py fences them), at every call site its row names:

* the Inspector's warning lines and Home's setup banner (shell._warn_line) -- M1: the alert-warn / alert-error
  ``<img>`` (icons.inline_img) in the line's own derived ink, sized to the capitals of the label that shows it, and
  re-drawn by a live theme switch;
* the plain-text lines -- the Editor's malformed-row refusal, the protected-copy notes (_warn_label), the form
  dialogs' live hints (_say_hint), the bare-journey seed note -- M2: the label's warn state draws the mark
  (widgets.set_state -> state_mark) and the words carry none; an accepted value clears both;
* the drift chip's tooltip and the Ctrl-K palette's key column -- words: "Warning:", and a key spelled out;
* the Problems banner -- its STATE draws the warn / error mark (a ClampLabel wears state_mark from birth); a clean
  result and a running job keep their typographic tick and ellipsis;
* the Jobs menu -- an icons.py shape per verdict (a new ringed "stopped" for a Stop), its ACTIVE pixmap in the
  accent's ink for the highlighted row, sized from the menu's own font (it follows the text dial), and the
  verdict's WORD at the row's end (a menu item's accessible name is its text);
* the breadcrumb's GLYPH table and editor/feedback.py's _GLYPH -- typography only (their one reader is the Tk
  editor; the Workspace's crumb draws the battle SVG, and its banner the state mark).

And the lane's whole-file census: the M5 scanner (tests/_glyph_census.py) finds no emoji-class site in the four
files the lane owns.

The review round's fences: a warning line whose words read as a plain fact SAYS "Problem:" / "Warning:" (the
picture is U+FFFC to a screen reader); _warn_line's default label is read lazily and a mark that cannot draw costs
no line; Home's banner mark is sized to its own label, proven with a face the Inspector body does not share; the
"Could not load" stand-ins and a malformed arrival row wear the mark; every accepted branch of the prize and the
Add-effect hints clears a refusal; the dial fence restores the process-wide scale on failure; and gui_snap flags
the Jobs menu it pops up, so no snap ever shows a window on the developer's desktop.

Offscreen: colour and structure (font-independent), and the menu's icon size compared with ITS OWN font's metrics
(a live widget against itself, no width claimed). The pixels at 100/150, light and nord, were read natively with
tools/gui_snap.py (console:jobs, dlg:palette, insp:problem / list / unreachable, console:rows / floor, a11y:crumb,
tab:battle). Nothing touches the developer's machine: every install lookup answers "no game" (the fall-through
closed, proven by the first test), prefs are the root conftest's per-test pin, projects are tmp files, every
dialog is answered through the window's ``_run_dialog`` seam under the shared watchdog, and widgets are drained
deterministically (THE GC-CHILD LAW).
"""
from __future__ import annotations

import base64
import os
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QCoreApplication, QEvent, QSize                     # noqa: E402
from PySide6.QtGui import QColor, QIcon, QImage                                # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit, QStyle   # noqa: E402

from ff9mapkit import campaign, config                                         # noqa: E402
from ff9mapkit.editor import breadcrumb as bc                                  # noqa: E402
from ff9mapkit.editor import feedback as fb                                    # noqa: E402
from ff9mapkit.editor import tomldiff                                          # noqa: E402
from ff9mapkit.editor.theme import derive, pick_palette                        # noqa: E402
from ff9mapkit.workspace import anim, icons, palette, shell, widgets           # noqa: E402
from tests import _glyph_census as gc                                          # noqa: E402

WARN_SIGN, STOP_SIGN, KEYBOARD, SWORDS = chr(0x26A0), chr(0x23F9), chr(0x2328), chr(0x2694)   # never spelled
LANE_FILES = ("workspace/shell.py", "workspace/palette.py", "editor/breadcrumb.py", "editor/feedback.py")


def _emoji(text) -> list[str]:
    """Every emoji-class character in ``text`` (the M5 census's own class), named."""
    return [f"U+{ord(c):04X} {gc.char_name(ord(c))}" for c in str(text) if gc.is_emoji_class(ord(c))]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL (tests/test_worldforest.py's _no_real_install): no game path from the environment,
    the user config, the registry, Steam or the default path; the deploy probes answer "no game" and the revert
    cache is a tmp folder."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
    from ff9mapkit.editor import jobs
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    return scroll


def test_no_test_here_finds_the_real_install():
    with pytest.raises(config.ConfigError):
        config.find_game_path()


@pytest.fixture(autouse=True)
def _teardown(qt_drain, seam_watchdog):
    """THE GC-CHILD LAW's teardown half (every window, dialog and menu built here is parked by qt_drain), and the
    shared watchdog for the dialogs answered through ``_run_dialog``: a call site that stops spending the seam
    FAILS, named, instead of hanging the run."""
    yield
    qt_drain()


@pytest.fixture
def win(app):
    anim.set_enabled(False)
    pal = pick_palette("dark")
    shell._apply_app_theme(app, pal)
    w = shell.Workspace(pal)
    w.resize(1280, 850)
    w.show()
    _pump(app)
    yield w
    w.close()


def _pump(app, n=4):
    """processEvents does NOT deliver DeferredDelete (only a running loop does): flush them as the loop would."""
    for _ in range(n):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _marked(label, state="warn"):
    """``label`` READS as a warning or a problem without a glyph: its state, the mark's room taken, the meaning
    spoken, and no emoji-class character in its words."""
    assert label.property("state") == state, (label.text(), label.property("state"))
    assert widgets.mark_room(label) > 0, f"{label.text()!r} is {state} with no mark (a colour-only warning)"
    assert label.accessibleDescription() == widgets.state_mark_spec(state)[1]
    assert not _emoji(label.text()), _emoji(label.text())


# =============================================================================================== the whole lane
def test_the_lanes_four_files_hold_no_emoji_class_character():
    """THE LANE'S CENSUS (M5's scanner on the files this lane owns): no output literal of the shell, the palette,
    the breadcrumb or the feedback module holds an emoji-class character -- the 15 warning signs, the stop sign,
    the keyboard sign, the crossed swords and the feedback table's warning sign are all gone. And the one state
    write left past widgets.set_state is the banner's, a ClampLabel that wears the mark from birth."""
    assert gc.emoji_sites(list(LANE_FILES)) == []
    left = [w.src for w in gc.bare_state_writes(list(LANE_FILES))]
    assert left == ["self.banner.setProperty('state', {fb.OK: 'ok', fb.WARN: 'warn', fb.ERROR: 'error', "
                    "fb.RUNNING: 'running'}.get(verdict.level, 'running'))"], left


# ============================================================================== M1: the Inspector's warning lines
_FIELD = """[field]
id = 30998
name = "GLEN"
area = 11

[camera]
borrow = "c.bgx"

[player]
spawn = [0, 0]

[[npc]]
name = "Typo"
preset = "vivvi"
pos = [0, 400]
"""


def _loose(tmp_path):
    """A loose field GLEN whose NPC has an unknown preset (a row problem)."""
    d = tmp_path / "GLEN"
    d.mkdir()
    p = d / "GLEN.field.toml"
    p.write_text(_FIELD, encoding="utf-8")
    return p


def _open_glen(win, app, tmp_path, *, malformed=False):
    """Open GLEN; ``malformed`` adds a list row that is no table (``npc = [..., "not-a-table"]``, the in-module
    smoke's probe) as ``npc:1``."""
    assert win.open_field(_loose(tmp_path))
    if malformed:
        doc = win._docs["GLEN"]
        doc.data["npc"].append("not-a-table")
        win.tree.blockSignals(True)
        win._refresh_objects("GLEN")
        win.tree.blockSignals(False)
    win._member_items["GLEN"].setExpanded(True)
    _pump(app)


def _unreachable(tmp_path):
    """A campaign of two fields and no doors: GLADE is the entry, TRAIL cannot be reached from it."""
    root = tmp_path / "isle"
    root.mkdir()
    names = ("GLADE", "TRAIL")
    mem = [campaign.Member(100 + i, 30100 + i, nm, "borrow", 11, "", f"{nm}/{nm}.field.toml", False)
           for i, nm in enumerate(names)]
    plan = campaign.CampaignPlan(name="Isle", mod_folder="M", id_base=30100, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name=names[0], entry_entrance=0,
                                 members=mem, edges=[], seams=[])
    (root / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    for i, nm in enumerate(names):
        (root / nm).mkdir()
        (root / nm / f"{nm}.field.toml").write_text(
            f'[field]\nid = {30100 + i}\nname = "{nm}"\narea = 11\n\n[player]\nspawn = [0, 0]\n', encoding="utf-8")
    return root / "campaign.toml"


def _card(win, member, key):
    """Draw the Inspector's card for a row the way a selection does (``_inspect``); ``key`` None = the field."""
    item = win._member_items[member] if key is None else win._object_item(member, key)
    assert item is not None, f"no row {key!r} in {member}"
    win.tree.blockSignals(True)
    try:
        win.tree.setCurrentItem(item)
    finally:
        win.tree.blockSignals(False)
    win._inspect(item, win._payload(item), member)
    return win.insp_body.text()


_IMG = re.compile(r'<img src="data:image/png;base64,([A-Za-z0-9+/=]+)" width="(\d+)" height="(\d+)"')


def _mark_pixels(html):
    """The first inline mark's image, decoded: (QImage, its logical px)."""
    m = _IMG.search(html)
    assert m, f"no inline mark in {html!r}"
    img = QImage.fromData(base64.b64decode(m.group(1)), "PNG")
    assert not img.isNull()
    return img, int(m.group(2))


def _all_in(img, ink, tol=60):
    """Every pixel the mark paints (alpha past half) is the ink: a shape that follows the line, not a bitmap."""
    c0 = QColor(ink)
    n = off = 0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() < 128:
                continue
            n += 1
            if abs(c.red() - c0.red()) + abs(c.green() - c0.green()) + abs(c.blue() - c0.blue()) > tol:
                off += 1
    return n, off


@pytest.mark.parametrize("what", ["row problem", "malformed entry", "rows with a problem", "unreachable"])
def test_an_inspector_warning_line_leads_with_the_alert_mark_in_its_ink(win, app, tmp_path, what):
    """Each warning line of a card -- a row's own problem, a malformed list row, the field's "N rows with a
    problem", a campaign field unreachable from the entry -- leads with M1's ``<img>``: alert-warn in the derived
    ``warn_text`` (alert-error in ``error_text`` for the unreachable error), sized to the capitals of the
    Inspector body's font at its device ratio. No warning sign is left in the words. After a LIVE theme switch the
    re-drawn card carries the new palette's ink -- the mark follows the line."""
    if what == "unreachable":
        assert win.open_campaign(_unreachable(tmp_path))
        member, key, token, name = "TRAIL", None, "error_text", "alert-error"
    else:
        _open_glen(win, app, tmp_path, malformed=(what == "malformed entry"))
        member, token, name = "GLEN", "warn_text", "alert-warn"
        key = {"row problem": "npc:0", "malformed entry": "npc:1", "rows with a problem": None}[what]
    win.tabs.setCurrentWidget(win.map)
    _pump(app)
    for theme in ("dark", "light"):
        if theme != "dark":
            win.retheme(pick_palette(theme))          # the card is re-drawn by the switch, not by a re-selection
            _pump(app)
        else:
            _card(win, member, key)
        html = win.insp_body.text()
        ink = derive(dict(pick_palette(theme)))[token]
        want = icons.inline_img(name, ink, win.insp_body)
        assert want in html, f"{theme}: the {what} line does not lead with the {name} mark in {ink}"
        assert f'color:{ink};">{want}&nbsp;' in html, f"{theme}: the mark is not the first thing on its line"
        assert not _emoji(html), _emoji(html)
        img, px = _mark_pixels(html[html.index(want):])
        assert px == icons.text_icon_px(win.insp_body.font())
        n, off = _all_in(img, ink)
        assert n > 0 and off == 0, f"{theme}: {off} of the mark's {n} pixels are not the line's ink {ink}"


def test_homes_setup_banner_leads_with_the_mark_sized_to_its_own_label(win, app, monkeypatch):
    """Home's setup banner spends the same line, at ITS OWN label's capitals (not the Inspector body's). The two
    labels share a face in the app sheet, so the banner is given a larger one first: the same tag from either
    widget would otherwise be byte-identical, and the "own label" half of this fence could not fail."""
    from ff9mapkit import health
    monkeypatch.setattr(health, "quick_issues", lambda: ["The game folder is not set"])
    win.tabs.setCurrentWidget(win._welcome_tab)
    win._home_setup.setStyleSheet("font-size: 30px;")      # a face the Inspector body does not have
    win._home_setup.ensurePolished()
    own, body = icons.text_icon_px(win._home_setup.font()), icons.text_icon_px(win.insp_body.font())
    assert own != body, (own, body)
    win._refresh_home_status()
    _pump(app)
    html = win._home_setup.text()
    ink = derive(dict(win.pal))["warn_text"]
    assert icons.inline_img("alert-warn", ink, win._home_setup) in html, html[:200]
    _img, px = _mark_pixels(html)
    assert px == own, f"the banner's mark is {px}px: sized to another label's capitals, not its own {own}px"
    assert "The game folder is not set" in html and not _emoji(html)


# ------------------------------------------------- the words carry the meaning; the mark never costs the line
def _gateway_glen(tmp_path):
    """GLEN with one gateway to a field that is neither a member nor a real FF9 field (its card warns)."""
    p = _loose(tmp_path)
    p.write_text(p.read_text(encoding="utf-8") + '\n[[gateway]]\nto = 31999\nzone = [[0, 0], [10, 0], [10, 10]]\n',
                 encoding="utf-8")
    return p


def _spoken(label) -> str:
    """What a screen reader hears for ``label``: its accessible NAME (QLabel's rich text, the picture as U+FFFC)."""
    from PySide6.QtGui import QAccessible
    iface = QAccessible.queryAccessibleInterface(label)
    assert iface is not None
    return iface.text(QAccessible.Text.Name)


@pytest.mark.parametrize("what", ["unreachable", "dangling gateway"])
def test_a_warning_line_whose_words_are_a_plain_fact_says_so_to_a_screen_reader(win, app, tmp_path, what):
    """The mark is a picture -- a screen reader hears U+FFFC there -- so a warning line whose words alone read as
    an ordinary fact ("unreachable from the entry" under CONNECTIONS, "destination not in this campaign" on a
    gateway card) SAYS it: "Problem:" / "Warning:" after the mark, in the line's ink. The mark still leads."""
    if what == "unreachable":
        assert win.open_campaign(_unreachable(tmp_path))
        member, key, token, name = "TRAIL", None, "error_text", "alert-error"
        said = "Problem: unreachable from the entry"
    else:
        assert win.open_field(_gateway_glen(tmp_path))
        win._member_items["GLEN"].setExpanded(True)
        _pump(app)
        member, key, token, name = "GLEN", "gateway:0", "warn_text", "alert-warn"
        said = "Warning: destination not in this campaign"
    win.tabs.setCurrentWidget(win.map)
    _pump(app)
    html = _card(win, member, key)
    _pump(app)
    ink = derive(dict(win.pal))[token]
    assert f'color:{ink};">{icons.inline_img(name, ink, win.insp_body)}&nbsp;{said}' in html, html
    heard = _spoken(win.insp_body)
    assert said in heard, f"a screen reader hears {heard!r}: the line does not say it is a {said.split(':')[0]}"


def test_a_warning_line_drawn_before_the_inspector_exists_sizes_to_the_window(win, monkeypatch):
    """_warn_line's default label is read LAZILY: Home is built before the Inspector, so a line drawn first finds
    no ``insp_body`` -- it sizes the mark to the window's own font instead of raising (which, inside the problem
    scan's catch-all, would have cut a field's problem list short with no error)."""
    monkeypatch.delattr(win, "insp_body")
    html = win._warn_line("a line drawn before the Inspector")
    _img, px = _mark_pixels(html)
    assert px == icons.text_icon_px(win.font()), (px, icons.text_icon_px(win.font()))
    assert html.endswith("&nbsp;a line drawn before the Inspector</span>"), html[-80:]


class _NoMarks:
    """``shell``'s ``icons`` name, with the one call that draws an inline mark failing (the importing module's
    NAME is swapped -- never the shared module's attribute)."""

    def __getattr__(self, name):
        return getattr(icons, name)

    @staticmethod
    def inline_img(*_a, **_k):
        raise RuntimeError("no mark today")


def test_a_mark_that_cannot_draw_costs_no_problem_line(win, monkeypatch):
    """Should the picture fail to draw, every problem line still says its words, led by the spoken word -- the
    problem scan (which swallows an exception and returns what it has) must not stop at the first line."""
    chest = {"pos": [0, 0], "item": ["NoSuchItem", 1], "gil": 5, "flag": 8400}   # four problems, at least
    want = win._node_problems("chest", chest, "GLEN")
    assert len(want) >= 3, want
    monkeypatch.setattr(shell, "icons", _NoMarks())
    got = win._node_problems("chest", chest, "GLEN")
    assert len(got) == len(want), f"{len(want) - len(got)} of {len(want)} problem lines lost with the mark"
    warn = derive(dict(win.pal))["warn_text"]
    for line in got:
        assert line.startswith(f'<span style="color:{warn};">Warning: ') and "<img" not in line, line
    err = win._warn_line("unreachable from the entry", ink="error_text")
    assert ">Problem: unreachable from the entry<" in err, err


# ============================================================================= M2: the plain-text warning lines
def test_the_editors_malformed_row_refusal_is_marked_not_glyphed(win, app, tmp_path):
    """Selected the author's way on the Editor tab, a list row that is no table gets the Editor's refusal -- a
    warn line whose mark is the label's state, and words with no warning sign."""
    _open_glen(win, app, tmp_path, malformed=True)
    win.tabs.setCurrentWidget(win.editor_page)
    win.tree.setCurrentItem(win._object_item("GLEN", "npc:1"))
    _pump(app)
    said = [lab for lab in win.doc_host.findChildren(QLabel) if "malformed entry (not a table)" in lab.text()]
    assert len(said) == 1, [lab.text() for lab in win.doc_host.findChildren(QLabel)]
    _marked(said[0])
    assert said[0].text().startswith("malformed entry"), "the words lead -- the mark is drawn before them"


def test_a_protected_copy_note_is_a_marked_warn_label(win):
    """``_warn_label`` (the logic panel's and the Chocobo panel's "this is a protected copy" note) is a muted line
    in the warn state that WEARS the mark -- it set the state bare before, so dropping the sign would have left a
    colour-only warning."""
    lab = win._warn_label("Bundled example. Save a copy in a folder of your own to author edits.")
    assert lab.property("role") == "muted"
    _marked(lab)


def test_the_seed_dialog_says_the_same_for_every_journey(win, tmp_path, monkeypatch):
    """The base-party dialog told a single-field journey that its party would not apply, under a warn mark. It does
    now (the pick sets it), so no journey gets a warning, and a custom character's id is shown and not a crash."""
    hub = tmp_path / "journeys.toml"
    hub.write_text("", encoding="utf-8")
    said = []

    def probe(dlg):
        said.append(([lab.text() for lab in _warned(dlg)],
                     [lab.text() for lab in dlg.findChildren(QLabel) if "picks this journey" in lab.text()],
                     [e.text() for e in _edits(dlg)]))
        return False
    win._run_dialog = probe
    for bare in (True, False):
        jny = SimpleNamespace(id="j1", name="One", tuning={}, is_bare=bare, campaigns=None,
                              seed=SimpleNamespace(party=["Vivi", 13], scenario=2600))
        monkeypatch.setattr(win, "manifest", SimpleNamespace(journeys=[jny], flags=[]), raising=False)
        monkeypatch.setattr(win, "journey_root", str(hub), raising=False)
        win.on_set_journey_seed("j1")
    assert said[0] == said[1] and said[0][0] == [] and len(said[0][1]) == 1
    assert said[0][2] == ["Vivi, 13", "2600"]


def _edits(dlg):
    return dlg.findChildren(QLineEdit)


def _type(app, ed, text):
    ed.setText(text)
    _pump(app, 2)


def _warned(dlg):
    return [lab for lab in dlg.findChildren(QLabel) if lab.property("state") == "warn"]


_ITEM_SITE = SimpleNamespace(label="Chest", value_kind="item", old=1, note="", count_old=1, group="item")


def _chocobo_timer(win, monkeypatch):
    win._chocobo_scan = {}
    monkeypatch.setattr(win, "_doc", lambda member: SimpleNamespace(data={}))
    win._edit_chocobo_timer("ROOM")


def _logic_add(win, monkeypatch):
    monkeypatch.setattr(win, "_routine_anchors", lambda *a: [])
    win._logic_add_dialog("ROOM", 0, 0, None)


def _menu_row(win, monkeypatch):
    monkeypatch.setattr(win, "_menu_txid_hint", lambda *a: None)
    win._menu_row_dialog("ROOM", 0, 0, None)


# name -> (open the dialog, the box to type into (picked from the dialog's line edits), a refused value, an accepted
# value, the words the refusal must say)
_HINTS = {
    "value dialog (an item)": (
        lambda w, mp: w._logic_value_dialog(SimpleNamespace(label="Gil", value_kind="item", old=1, note="",
                                                            count_old=None, group="item")),
        lambda eds: eds[0], "zzz not an item", "Potion", "unknown item"),
    "item reward dialog": (lambda w, mp: w._logic_item_dialog(_ITEM_SITE),
                           lambda eds: eds[0], "zzz not an item", "Potion", "unknown item"),
    "chocobo prize": (lambda w, mp: w._chocobo_prize_dialog(SimpleNamespace(index=0, value=1, tier=None)),
                      lambda eds: eds[0], "zzz not an item", "Potion", "zzz"),
    "chocobo timer": (_chocobo_timer, lambda eds: eds[0], "0", "60", "Enter a whole number"),
    "add effect: the item": (_logic_add, lambda eds: next(e for e in eds if e.text() == "Potion"),
                             "zzz not an item", "Ether", "unknown item"),
    "add menu row: the item": (_menu_row, lambda eds: next(e for e in eds if e.text() == "Potion"),
                               "zzz not an item", "Ether", "unknown item"),
}


@pytest.mark.parametrize("which", sorted(_HINTS))
def test_a_dialogs_live_hint_marks_a_refused_value_and_clears_for_an_accepted_one(win, app, monkeypatch, which):
    """Every live hint under a form box (_say_hint): a refused value turns the hint into a warn line -- the
    words say what is wrong, the mark and the spoken "Warning" are the label's state, no sign in the words -- and
    an accepted value turns it back into a plain line with the mark gone. Answered through ``_run_dialog``."""
    open_, box, bad, good, says = _HINTS[which]
    seen = []

    def probe(dlg):
        ed = box(_edits(dlg))
        _type(app, ed, bad)
        warned = _warned(dlg)
        assert len(warned) == 1, [(lab.text(), lab.property("state")) for lab in dlg.findChildren(QLabel)]
        _marked(warned[0])
        assert says in warned[0].text(), warned[0].text()
        hint = warned[0]
        _type(app, ed, good)
        assert _warned(dlg) == [], [lab.text() for lab in _warned(dlg)]
        assert widgets.mark_room(hint) == 0 and hint.accessibleDescription() == "", "the accepted value kept the mark"
        assert hint.text().startswith("\N{RIGHTWARDS ARROW}"), hint.text()
        seen.append(which)
        return False
    win._run_dialog = probe
    open_(win, monkeypatch)
    assert seen == [which], "the dialog never ran through the seam"


def test_the_add_effect_dialogs_anchor_refusal_is_marked(win, app, monkeypatch):
    """The Add-effect dialog's message hint, when "After an instruction" is picked on a routine with no
    instructions to anchor after: a warn line, marked by its state; back to "At start" clears it."""
    monkeypatch.setattr(win, "_routine_anchors", lambda *a: [])
    seen = []

    def probe(dlg):
        place = next(c for c in dlg.findChildren(QComboBox) if c.findData("after") >= 0)
        place.setCurrentIndex(place.findData("after"))
        _pump(app, 2)
        warned = [lab for lab in _warned(dlg) if "anchor after" in lab.text()]
        assert len(warned) == 1, [lab.text() for lab in dlg.findChildren(QLabel)]
        _marked(warned[0])
        place.setCurrentIndex(place.findData("prepend"))
        _pump(app, 2)
        assert widgets.mark_room(warned[0]) == 0 and warned[0].property("state") == ""
        seen.append(True)
        return False
    win._run_dialog = probe
    win._logic_add_dialog("ROOM", 0, 0, None)
    assert seen == [True]


def _cleared(hint):
    """The hint is a plain line again: no state, no mark's room, nothing spoken as a warning."""
    assert hint.property("state") == "" and widgets.mark_room(hint) == 0, (hint.text(), hint.property("state"))
    assert hint.accessibleDescription() == "", hint.accessibleDescription()


def test_the_add_effect_dialogs_message_hint_clears_on_its_show_line_branch(win, app, monkeypatch):
    """The OTHER accepted branch of the same hint: with "Show a message" picked, the refused anchor warns, and
    "At start" then says the show-line words -- the mark and the warn state go with the refusal."""
    monkeypatch.setattr(win, "_routine_anchors", lambda *a: [])
    seen = []

    def probe(dlg):
        combos = dlg.findChildren(QComboBox)
        kind = next(c for c in combos if c.findData("show_line") >= 0)
        place = next(c for c in combos if c.findData("after") >= 0)
        kind.setCurrentIndex(kind.findData("show_line"))
        place.setCurrentIndex(place.findData("after"))
        _pump(app, 2)
        warned = [lab for lab in _warned(dlg) if "anchor after" in lab.text()]
        assert len(warned) == 1, [lab.text() for lab in dlg.findChildren(QLabel)]
        _marked(warned[0])
        place.setCurrentIndex(place.findData("prepend"))
        _pump(app, 2)
        assert warned[0].text().startswith("Shown in a dialogue window"), warned[0].text()
        _cleared(warned[0])
        seen.append(True)
        return False
    win._run_dialog = probe
    win._logic_add_dialog("ROOM", 0, 0, None)
    assert seen == [True]


@pytest.mark.parametrize("kind_index, says", [(2, "the dig finds nothing"), (3, "vanilla")])
def test_the_chocobo_prize_hint_clears_when_the_award_needs_no_value(win, app, kind_index, says):
    """The prize dialog's "Nothing" and "Vanilla (revert)" awards take no value: after a refused item, picking
    either one turns the hint back into a plain line -- the mark and the warn state go with the refusal."""
    seen = []

    def probe(dlg):
        ed = _edits(dlg)[0]
        _type(app, ed, "zzz not an item")
        warned = _warned(dlg)
        assert len(warned) == 1, [(lab.text(), lab.property("state")) for lab in dlg.findChildren(QLabel)]
        _marked(warned[0])
        kind = next(c for c in dlg.findChildren(QComboBox) if c.count() == 4)
        kind.setCurrentIndex(kind_index)
        _pump(app, 2)
        assert says in warned[0].text(), warned[0].text()
        _cleared(warned[0])
        seen.append(kind_index)
        return False
    win._run_dialog = probe
    win._chocobo_prize_dialog(SimpleNamespace(index=0, value=1, tier=None))
    assert seen == [kind_index], "the dialog never ran through the seam"


# ------------------------------------------------- a failure or a refusal line wears the mark, wherever it is
def test_a_field_that_cannot_load_is_an_error_line_in_the_editor(win, app, tmp_path, monkeypatch):
    """The Editor's "Could not load GLEN: ..." stand-in is a FAILURE: the error state draws the alert-error mark
    and the error ink; it was a muted line with no mark."""
    _open_glen(win, app, tmp_path)

    def broken(member):
        raise RuntimeError("the toml is mid-write")
    monkeypatch.setattr(win, "_doc", broken)
    win._open_editor("GLEN", "object", "npc:0")
    _pump(app)
    said = [lab for lab in win.doc_host.findChildren(QLabel) if lab.text().startswith("Could not load GLEN")]
    assert len(said) == 1, [lab.text() for lab in win.doc_host.findChildren(QLabel)]
    _marked(said[0], "error")


@pytest.mark.parametrize("panel", ["logic", "chocobo"])
def test_a_script_that_cannot_load_is_an_error_line_in_the_editor(win, app, monkeypatch, panel):
    """The logic panel's and the Chocobo panel's "Could not load the script for ROOM: ..." stand-in is a
    FAILURE too: error state, alert-error mark, no glyph."""
    def broken(member):
        raise RuntimeError("no .eb for ROOM")
    monkeypatch.setattr(win, "_member_logic_inputs", broken)
    if panel == "logic":
        win._mount_logic_node("ROOM", 0, 0)
    else:
        win._mount_chocobo("ROOM")
    _pump(app)
    said = [lab for lab in win.doc_host.findChildren(QLabel)
            if lab.text().startswith("Could not load the script for ROOM")]
    assert len(said) == 1, [lab.text() for lab in win.doc_host.findChildren(QLabel)]
    _marked(said[0], "error")


def test_a_malformed_arrival_row_is_a_marked_line_on_the_player_card(win):
    """The Player card's "arrival: malformed row (not a table)" is the same refusal as its sibling "malformed
    entry": a warning line led by the alert-warn mark in the warn ink (it was a plain muted line)."""
    lines = win._player_lines({"spawn": [0, 0], "arrival": ["not-a-table", {"entrance": 1, "pos": [5, 5]}]})
    bad = [ln for ln in lines if "arrival: malformed row (not a table)" in ln]
    assert len(bad) == 1, lines
    ink = derive(dict(win.pal))["warn_text"]
    assert bad[0].startswith(f'<span style="color:{ink};">{icons.inline_img("alert-warn", ink, win.insp_body)}'
                             '&nbsp;arrival: malformed'), bad[0]
    assert not _emoji(bad[0])


# ======================================================================================== words: drift + palette
def test_the_drift_chips_caution_is_a_word(win, monkeypatch):
    """Two changes under one test: the chip's tooltip says "Warning:" in words (a tooltip cannot hold the mark);
    one change is the rule being followed and says nothing of the kind."""
    one = [tomldiff.Change("CHANGED", "camera.pitch", 30, 45)]
    two = one + [tomldiff.Change("CHANGED", "field.title", "Cold", "Colder")]
    for changes, warns in ((one, False), (two, True)):
        monkeypatch.setattr(win, "_drift_changes", lambda c=changes: ({"project": "p", "when": 0}, c))
        win._refresh_drift_chip()
        tip = win.drift_chip.toolTip()
        assert ("Warning: more than one change is under this test" in tip) is warns, tip
        assert not _emoji(tip), _emoji(tip)


def test_the_palettes_key_column_holds_no_keyboard_sign(win, app):
    """The Ctrl-K palette's rows, as the real palette lists them over the window's own command index: a row with a
    key ends with the key after the gap, and no row holds an emoji-class character (U+2328 led the key column)."""
    p = palette.CommandPalette(win, win._command_index(), win.pal)
    p.q.setText("new")
    _pump(app)
    rows = [p.lst.item(i).text() for i in range(p.lst.count())]
    keyed = [r for r in rows if r.endswith(palette.SHORTCUT_GAP + "Ctrl+N")]
    assert keyed and keyed[0].startswith("Action"), rows
    assert not [r for r in rows if _emoji(r)], [(r, _emoji(r)) for r in rows if _emoji(r)]
    assert not [r for r in rows if KEYBOARD in r]
    assert palette.display_row("Deploy now (F9)", "command").endswith(palette.SHORTCUT_GAP + "F9")
    p.reject()


# ================================================================================ the Problems banner's verdict
@pytest.mark.parametrize("level, state, lead", [(fb.WARN, "warn", None), (fb.ERROR, "error", None),
                                               (fb.OK, "ok", "\N{CHECK MARK}"),
                                               (fb.RUNNING, "running", "\N{HORIZONTAL ELLIPSIS}")])
def test_the_problems_banner_marks_a_warning_and_a_failure_by_its_state(win, app, level, state, lead):
    """A warning or a failure is drawn by the banner's STATE -- the alert mark before its first drawn line, the
    meaning spoken -- and its words lead with the headline, no sign; a clean result and a running job keep their
    typographic tick and ellipsis (which follow the ink) and wear no mark."""
    win._show_problems(fb.Verdict(level, "Saved GLADE"), [])
    _pump(app)
    b = win.banner
    if lead is None:
        _marked(b, state)
        assert b.text().startswith("Saved GLADE"), b.text()
    else:
        assert b.property("state") == state and widgets.mark_room(b) == 0
        assert b.text().startswith(lead) and not _emoji(b.text()), b.text()


# ============================================================================================ the Jobs menu
_SESSION = [("09:41:02", "Build field 4003", 0, False), ("09:42:07", "Import field 354", 1, False),
            ("09:43:30", "Deploy field 4005", 1, True), ("09:44:02", "Build field 4005", None, False)]
_VERDICT = {"Build field 4003": ("alert-ok", "done"), "Import field 354": ("alert-error", "failed (exit 1)"),
            "Deploy field 4005": ("stopped", "stopped"), "Build field 4005": ("hourglass", "running")}


def _seed_jobs(win):
    idx = []
    for stamp, subject, code, stopped in _SESSION:
        head = f"[{stamp}] {subject}"
        idx.append({"head": head, "time": stamp, "subject": subject, "code": code, "stopped": stopped})
        win._log(head, "head")
        win._log("wrote something", "body")
    win._job_index = idx


def _menu_px(win):
    m = win._jobs_menu
    return m.style().pixelMetric(QStyle.PixelMetric.PM_SmallIconSize, None, m)


def test_every_jobs_menu_row_wears_its_verdicts_shape_and_says_it(win, app):
    """Each row: its verdict's icons.py shape in the menu's text ink, the ACCENT's ink for the highlighted row
    (QMenu draws it in the icon's Active mode), and the verdict's word at the end -- never a glyph (the stop sign
    painted as a colour emoji)."""
    _seed_jobs(win)
    win._fill_jobs_menu()
    px = _menu_px(win)
    acts = [a for a in win._jobs_menu.actions() if not a.isSeparator()][:len(_SESSION)]
    assert len(acts) == len(_SESSION)
    for act in acts:
        subject = next(s for s in _VERDICT if s in act.text())
        shape, word = _VERDICT[subject]
        assert act.text().endswith(f"\N{EM DASH}  {word}"), act.text()
        assert STOP_SIGN not in act.text() and not _emoji(act.text()), _emoji(act.text())
        for mode, ink in ((QIcon.Mode.Normal, win.pal["text"]), (QIcon.Mode.Active, win.pal["accent_fg"])):
            got = act.icon().pixmap(QSize(px, px), 1.0, mode).toImage()
            want = icons.pixmap(shape, ink, px, dpr=1.0).toImage()
            assert got == want, f"{subject}: the {mode.name} icon is not {shape} in {ink} at {px}px"
    assert "stopped" in icons.names(), "the ringed stop shape is part of the family (the icon sweep renders it)"


def test_the_jobs_menu_icons_follow_the_text_dial(win, app):
    """The verdict shapes are sized from the menu's OWN font (icons.text_icon_px), so they grow with the words at
    the text dial; a QMenu otherwise draws icons at the style's fixed 16px."""
    _seed_jobs(win)
    sizes = {}
    try:
        for pct in (100, 150):
            win._apply_text_scale(pct)
            _pump(app)
            win._fill_jobs_menu()
            px = _menu_px(win)
            assert px == icons.text_icon_px(win._jobs_menu.font()), (pct, px)
            act = next(a for a in win._jobs_menu.actions() if not a.isSeparator())
            assert QSize(px, px) in act.icon().availableSizes(), (pct, px, act.icon().availableSizes())
            sizes[pct] = px
        assert sizes[150] > sizes[100], sizes
    finally:
        win._apply_text_scale(100)        # forms_qt._TEXT_SCALE is process-wide: a failed step must not leak 150


class _OffByOne:
    """THIS module's ``icons`` name with ``text_icon_px`` one px off from its second call on, so the dial fence's
    100 step passes and its 150 step fails (the shell's own ``icons`` -- the shared module -- is untouched)."""

    def __init__(self):
        self.calls = 0

    _real = icons                                           # bound now: the swapped name is this class

    def __getattr__(self, name):
        return getattr(self._real, name)

    def text_icon_px(self, font):
        self.calls += 1
        return self._real.text_icon_px(font) + (self.calls > 1)


def test_a_failed_dial_step_leaves_no_text_scale_behind(win, app, monkeypatch):
    """The dial fence above restores the PROCESS-WIDE scale (forms_qt._TEXT_SCALE, written by _apply_text_scale)
    even when its 150 step fails: a 150 left behind would size every later forms_qt test in this process that
    builds no Workspace (only a new Workspace resets it)."""
    from ff9mapkit.workspace import forms_qt
    import sys
    monkeypatch.setattr(sys.modules[__name__], "icons", _OffByOne())
    with pytest.raises(AssertionError) as failed:
        test_the_jobs_menu_icons_follow_the_text_dial(win, app)
    assert "150" in str(failed.value), f"the 150 step was meant to fail, not: {failed.value}"
    assert forms_qt._TEXT_SCALE == 100 and win._text_scale == 100, (forms_qt._TEXT_SCALE, win._text_scale)


_GUI_SNAP = Path(__file__).resolve().parents[2] / "tools" / "gui_snap.py"


def _unhidden_popups(src: str) -> list[str]:
    """Every ``<menu>.popup(...)`` in ``src`` whose function did not first give that same menu
    WA_DontShowOnScreen (``_hide_flag(<menu>)`` or ``<menu>.setAttribute(...WA_DontShowOnScreen...)``) -- as
    "function:line receiver"."""
    import ast
    bad = []
    for fn in ast.walk(ast.parse(src)):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
        hidden = []                                         # (line, receiver) of each hide
        for c in calls:
            if isinstance(c.func, ast.Name) and c.func.id == "_hide_flag" and c.args:
                hidden.append((c.lineno, ast.unparse(c.args[0])))
            elif (isinstance(c.func, ast.Attribute) and c.func.attr == "setAttribute" and c.args
                  and "WA_DontShowOnScreen" in ast.unparse(c.args[0])):
                hidden.append((c.lineno, ast.unparse(c.func.value)))
        for c in calls:
            if isinstance(c.func, ast.Attribute) and c.func.attr == "popup":
                who = ast.unparse(c.func.value)
                if not any(line < c.lineno and rcv == who for line, rcv in hidden):
                    bad.append(f"{fn.name}:{c.lineno} {who}")
    return bad


def test_the_snap_tools_jobs_menu_never_shows_on_the_desktop():
    """tools/gui_snap.py's console:jobs step pops the Jobs menu up to grab its highlighted row. A popup is its OWN
    top-level window -- the main window's WA_DontShowOnScreen does not reach it -- so unflagged it appeared on the
    developer's desktop as the active popup, holding the mouse and keyboard (Enter would run the hot row). Every
    popup the tool opens is flagged first. (The tool refuses offscreen, so this reads its source.)"""
    if not _GUI_SNAP.is_file():
        pytest.skip("tools/gui_snap.py is not beside this kit (an installed copy)")
    src = _GUI_SNAP.read_text(encoding="utf-8")
    assert "win._jobs_menu.popup(" in src, "the console:jobs step no longer pops the menu: re-aim this fence"
    assert _unhidden_popups(src) == [], _unhidden_popups(src)
    probe = "def f(win):\n    win._m.popup(p)\n\ndef g(win):\n    _hide_flag(win._m)\n    win._m.popup(p)\n"
    assert _unhidden_popups(probe) == ["f:2 win._m"]        # the reader's own teeth


# ===================================================================================== the two glyph tables
def test_the_breadcrumb_glyphs_are_typography_and_the_workspace_crumb_draws_the_battle_svg(win, app):
    """editor/breadcrumb.py's GLYPH (the Tk crumb's leading marks) holds typography only -- BATTLE was U+2694
    CROSSED SWORDS. The Workspace's crumb never draws GLYPH: a battle crumb leads with the "battle" SVG in the
    text ink, and no crumb label holds an emoji-class character."""
    assert not [(lvl, g) for lvl, g in bc.GLYPH.items() if _emoji(g)], bc.GLYPH
    assert bc.GLYPH[bc.BATTLE] and SWORDS not in "".join(bc.GLYPH.values())
    win.crumb.set([bc.Crumb(bc.BATTLE, "Battle 4003")])
    _pump(app)
    labels = win.crumb.findChildren(QLabel)
    assert not [lab.text() for lab in labels if _emoji(lab.text())]
    drawn = [lab for lab in labels if lab.pixmap() is not None and not lab.pixmap().isNull()]
    want = icons.pixmap("battle", win.pal["text"], 14, dpr=drawn[0].devicePixelRatioF()).toImage() if drawn else None
    assert drawn and drawn[0].pixmap().toImage() == want, "the battle crumb does not lead with the battle SVG"


def test_the_feedback_glyph_table_is_typography():
    """editor/feedback.py's _GLYPH (its one reader is the Tk FeedbackPanel; the Workspace banner draws the state
    mark) holds typography only -- WARN was U+26A0."""
    assert not [(lvl, g) for lvl, g in fb._GLYPH.items() if _emoji(g)], fb._GLYPH
    assert fb._GLYPH[fb.WARN] and WARN_SIGN not in "".join(fb._GLYPH.values())
    assert Path(fb.__file__).is_file()
