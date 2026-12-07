"""Rows standing too close, in the Workspace: each row's card, the field's problem tally and the room
map name the SAME pairs Check reports -- they all read ``ff9mapkit.crowding``.

Every fence here is a relation or a pixel colour, never a text-derived width, so offscreen is sound.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint                                                  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QRegion                        # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget                                # noqa: E402

from ff9mapkit import build, crowding                                              # noqa: E402
from ff9mapkit.editor import fieldrefs, theme                                      # noqa: E402
from ff9mapkit.workspace import anim, roomsketch                                   # noqa: E402

_M = "T"
_TOML = '''
[field]
name = "T"
id = 30100
area = 11

[walkmesh]
quad = [[-1200, 400], [1200, 400], [1200, -1800], [-1200, -1800]]

[player]
spawn = [0, -400]

[[flag]]
name = "met"
index = 8720

[[npc]]
name = "bob"
preset = "vivi"
pos = [0, -300]

[[npc]]
name = "ann"
preset = "vivi"
pos = [700, -900]

[[npc]]
name = "cal"
preset = "vivi"
pos = [760, -900]

[[npc]]
name = "old_dee"
preset = "vivi"
pos = [-700, -900]
requires_flag_clear = "met"

[[npc]]
name = "new_dee"
preset = "vivi"
pos = [-680, -900]
requires_flag = "met"
'''


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    pal = pick_palette("dark")
    _apply_app_theme(app, pal)
    w = Workspace(pal)
    w.resize(1500, 800)
    w.show()
    p = tmp_path / "T.field.toml"
    p.write_text(_TOML, encoding="utf-8")
    assert w.open_field(str(p))
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    yield w
    w.close()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def _select(win, app, key):
    win._goto_tree_section(_M, key.split(":")[0])
    if ":" in key:
        win._select_object(_M, key)
    _pump(app)


def _pairs(crowds):
    return sorted(tuple(sorted((c.a.label, c.b.label))) for c in crowds)


WANT = [("NPC 'ann'", "NPC 'cal'"), ("NPC 'bob'", "the player's spawn")]


# =========================================================================== one rule, three places
def test_check_the_cards_and_the_map_name_the_same_pairs(win, app, tmp_path):
    lints = build.lint_logic(build.FieldProject.load(tmp_path / "T.field.toml"))
    check = sorted(s for s in lints if "they jam" in s)
    assert len(check) == 2 and "NPC 'ann' and NPC 'cal' stand 60 apart" in check[0], check
    data = win._doc(_M).data
    assert _pairs(win._crowds(_M)) == WANT
    assert [crowding.lint_words(c) for c in sorted(win._crowds(_M), key=lambda c: c.a.label)] == check, \
        "the Inspector's pairs ARE Check's pairs, in Check's words"
    _select(win, app, "npc:1")
    assert _pairs(win.insp_sketch.crowds()) == WANT, "the room map draws the same pairs"
    assert any("too close to NPC &#x27;cal&#x27;: 60 apart, they need 112" in line
               for line in win._node_problems("npc", data["npc"][1], _M))
    assert "too close to NPC &#x27;cal&#x27;" in win.insp_body.text(), "the card says it, first"


def test_the_player_card_says_which_placement(win, app):
    data = win._doc(_M).data
    lines = win._node_problems("player", data["player"], _M)
    assert any("The player&#x27;s spawn is too close to NPC &#x27;bob&#x27;" in line for line in lines), lines


def test_the_fields_tally_counts_every_row_of_every_pair(win):
    rows = dict(win._problem_rows(_M))
    assert {"npc:0", "npc:1", "npc:2", "player"} <= set(rows), rows
    assert not {"npc:3", "npc:4"} & set(rows), "the before/after pair is never there together"


def test_moving_a_row_apart_clears_it_everywhere(win, app):
    data = win._doc(_M).data
    data["npc"][2]["pos"] = [1000, -900]
    data["npc"][0]["pos"] = [0, -800]
    assert win._crowds(_M) == []
    assert not win._node_problems("npc", data["npc"][1], _M)
    _select(win, app, "npc:1")
    assert win.insp_sketch.crowds() == []


# =========================================================================== the map
def _painted_on(sk, ground) -> QImage:
    img = QImage(sk.size(), QImage.Format.Format_ARGB32)
    img.fill(QColor(ground))
    p = QPainter(img)
    sk.render(p, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    p.end()
    return img


def _crowd_room(sk, apart=60.0):
    raw = {"npc": [{"name": "a", "preset": "vivi", "pos": [-400, 0]}, {"name": "b", "preset": "vivi", "pos": [-400 + apart, 0]},
                   {"name": "c", "preset": "vivi", "pos": [400, 0]}]}
    marks = fieldrefs.sketch(raw)
    sk.set_room(marks, (), (), crowds=crowding.crowded(raw))
    return marks


def _ring_top_ink(sk, img, ground):
    """The best contrast along the top of each warning ring (a 1.4px circle always covers a pixel there)."""
    out = []
    for centre, r in sk.crowd_rings():
        x, y = round(centre.x()), round(centre.y() - r)
        out.append(max(theme._contrast(QColor(img.pixel(x, y + dy)).name(), ground) for dy in range(-2, 3)))
    return out


@pytest.mark.parametrize("name", sorted(theme.THEMES))
def test_the_warning_rings_clear_the_non_text_floor_in_every_theme(app, name):
    """A THIRD ink on the pane's ground owes its own fence (the ninth-ground law): 3:1 as a drawing. Its
    first cut drew in ``warn``, 3.14:1 as a token on solarized-light and 2.62:1 as painted pixels."""
    pal = theme.THEMES[name]
    sk = roomsketch.RoomSketch(pal, 100)
    sk.resize(240, 150)
    _crowd_room(sk)
    img = _painted_on(sk, pal["bg"])
    inks = _ring_top_ink(sk, img, pal["bg"])
    assert len(inks) == 2, "one ring per row of the pair"
    assert min(inks) >= 3.0, f"{name}: a warning ring is {min(inks):.2f}:1 on the pane"
    sk.deleteLater()


def test_a_ring_is_never_smaller_than_its_floor(app):
    """At a whole room's scale a reach of 56 is a few pixels -- under the mark it rings."""
    sk = roomsketch.RoomSketch(theme.pick_palette("dark"), 100)
    sk.resize(240, 150)
    raw = {"npc": [{"name": "a", "preset": "vivi", "pos": [-400, 0]}, {"name": "b", "preset": "vivi", "pos": [-340, 0]}]}
    floor = (((-6000.0, -6000.0), (6000.0, -6000.0), (6000.0, 6000.0)),)      # a big room: a small scale
    sk.set_room(fieldrefs.sketch(raw), floor, (), crowds=crowding.crowded(raw))
    least = roomsketch.DOT * roomsketch.CROWD_MIN * sk._g()
    assert 56 * sk._view()[0] < least, "calibration: at this scale a true-size ring would hide under its mark"
    assert len(sk.crowd_rings()) == 2 and all(r >= least - 1e-6 for _c, r in sk.crowd_rings())
    sk.deleteLater()


def test_a_clear_room_draws_no_warning_ink(app):
    pal = theme.pick_palette("dark")
    sk = roomsketch.RoomSketch(pal, 100)
    sk.resize(240, 150)
    _crowd_room(sk, apart=300.0)
    assert sk.crowds() == [] and sk.crowd_rings() == []
    img = _painted_on(sk, pal["bg"])
    warn = QColor(theme.derive(dict(pal))["warn_text"]).rgb()
    assert not any(img.pixel(x, y) == warn for x in range(img.width()) for y in range(img.height()))
    sk.deleteLater()


def test_the_tooltip_names_the_other_row(app):
    sk = roomsketch.RoomSketch(theme.pick_palette("dark"), 100)
    marks = _crowd_room(sk)
    a = next(m for m in marks if m.label.startswith("a"))
    words = roomsketch.mark_words(a, None, sk.crowds())
    assert "Too close to NPC 'b': 60 apart, they need 112" in words, words
    c = next(m for m in marks if m.label.startswith("c"))
    assert "Too close" not in roomsketch.mark_words(c, None, sk.crowds())
    assert "1 pair stands too close" in sk.accessibleDescription()
    sk.deleteLater()


def test_the_selection_ring_is_the_rows_own_reach(app):
    """A vivi reaches 56, not the player's 96: the dotted ring round the selection says so, true to scale."""
    pal = theme.pick_palette("dark")
    sk = roomsketch.RoomSketch(pal, 100)
    sk.resize(240, 150)
    raw = {"npc": [{"name": "a", "preset": "vivi", "pos": [0, 0]}]}
    marks = fieldrefs.sketch(raw)
    sk.set_room(marks, (), {"npc:0"}, reaches={s.key: s.reach for s in crowding.standers(raw)})
    view = sk._view()
    c = sk.mark_pos(marks[0])
    img = _painted_on(sk, pal["bg"])
    bg = QColor(pal["bg"]).rgb()

    def inked(r):
        """How many of 72 points round a circle of reach ``r`` (a pixel either side) are painted -- the
        ring is dotted and anti-aliased, so no single pixel is a sound witness."""
        import math
        rp = r * view[0]
        hits = 0
        for k in range(72):
            a = k * math.pi / 36
            if any(img.pixel(round(c.x() + (rp + d) * math.cos(a)), round(c.y() + (rp + d) * math.sin(a))) != bg
                   for d in (-1, 0, 1)):
                hits += 1
        return hits
    assert 56 * view[0] > roomsketch.DOT_SEL * sk._g() * 1.6, "calibration: the ring is big enough to draw"
    assert inked(56) > 24 and inked(96) == 0, (inked(56), inked(96))
    sk.deleteLater()
