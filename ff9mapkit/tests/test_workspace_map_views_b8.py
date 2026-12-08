"""Map-view fences, batch 8 (GUI audit, the map_views lane): the campaign map, the concept map, the icons.

* V1 -- the campaign map's zoom and fit had drifted from BackdropCanvas. A sideways Ctrl+wheel (dy == 0) zoomed
  OUT; every wheel event was one whole 15% step whatever its delta; the fit read the LIVE viewport, which a
  zoomed view's scrollbars have shrunk (Ctrl+0 from a zoomed view fitted small -- a view input from a view
  output); and nothing re-fitted on a resize. Now: dy == 0 is no zoom, a step is ``1.15 ** (dy / 120)``, the fit
  reads ``maximumViewportSize()``, and the view follows a resize while it is still at its fit -- until the
  author zooms or pans (a fit clamped at the zoom floor still scrolls, and a pan is theirs). The hint chip is a
  viewport child that ``QWidget::scroll`` dragged along with the map; it re-pins after every scroll (the
  backdrop's own fix). Fenced over an ODD and an EVEN viewport width (parity is the gate), through
  ``QApplication.sendEvent(view.viewport(), ...)`` -- Qt's own delivery -- and under AnchorUnderMouse.
* V2 -- every tree selection redrew the whole map: every poster re-read from disk and re-scaled, ~70-90 ms, even
  with the map hidden behind another tab. A highlight now RESTYLES the two cards that change (and only them,
  to exactly what a full draw paints); the poster crops are cached per (file stamp, size, ratio); a draw asked
  for while the map is hidden in a shown window is owed and paid once on show.
* V3 -- the concept map's same-row edges ran from one box's foot to the next box's head, i.e. UNDER both boxes,
  leaving a directionless stub in the gap; no edge had an arrowhead. Same-row boxes now join side to side and
  every edge ends in a head whose tip sits on its target's border. Fenced at 100% and 150%.
* V4 -- icons rendered at the PRIMARY screen's ratio, so a window on a monitor of another ratio drew them scaled
  (soft or wasted), and ``clear_cache`` had no production caller. A QIcon now carries one render per connected
  screen ratio (Qt hands each widget its own); a label's pixmap is rendered at the LABEL's ratio and again when
  it is shown or its window's ratio changes; the tree's composite icons and the six docs' empty-state glyphs
  ride those paths; the map re-renders its posters and glyph on a ratio change; and the Workspace, when the
  SET of screen ratios changes, clears the cache and rebuilds every icon.

Offscreen. Nothing here reads a text width: the V1 numbers are the view's own transform and scroll range, V3's
are the hand-laid table's arithmetic, and V4 compares a render with a render of the same drawing. No install,
no thumbs cache (the posters are PNGs this file writes to tmp_path), no real prefs (the root conftest's pin plus
``prefs._path``), and the screens are a stub swapped in as the icons module's own NAME -- the real
``QApplication`` class is never patched. Widgets die through ``qt_drain`` (THE GC-CHILD LAW).
"""
from __future__ import annotations

import ast
import inspect
import math
import os
import pathlib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPoint, QPointF, QSize, Qt         # noqa: E402
from PySide6.QtGui import QColor, QIcon, QImage, QKeyEvent, QMouseEvent, QWheelEvent   # noqa: E402
from PySide6.QtWidgets import (QApplication, QGraphicsPixmapItem, QGraphicsPolygonItem,   # noqa: E402
                               QLabel, QTabWidget, QWidget)

from ff9mapkit import campaign, config, prefs                         # noqa: E402
from ff9mapkit.editor.theme import pick_palette                       # noqa: E402
from ff9mapkit.workspace import conceptmap, icons, mapview, widgets   # noqa: E402

_PAL = {"surface": "#1c1f26", "surface_btn": "#262b35", "accent": "#7aa2f7", "accent_fg": "#0b0e14",
        "text": "#c7ccd6", "muted": "#7d8493", "border": "#3a3f4b", "error": "#e05252",
        "warn": "#e0af68", "success": "#6ab96a"}
_PARITY = ("odd", "even")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: every install lookup answers "no game" (tests/test_worldforest.py's pin)."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


@pytest.fixture(autouse=True)
def _private_prefs(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")


@pytest.fixture(autouse=True)
def _teardown(qt_drain):
    yield
    qt_drain()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def _chain(n, *, entry=0):
    """A linear campaign R0 -> R1 -> ... -> R(n-1): one card per BFS row, so it grows TALL."""
    M = campaign.Member
    members = [M(300 + i, 30100 + i, f"R{i}", "borrow", 11, "", f"R{i}/r.field.toml", False) for i in range(n)]
    edges = [{"frm": f"R{i}", "to": f"R{i + 1}", "entrance": 0} for i in range(n - 1)]
    plan = campaign.CampaignPlan(name="CHAIN", mod_folder="M", id_base=30100,
                                 flag_base=campaign.FIRST_SAFE_FLAG, flags_per_field=64,
                                 entry_name=f"R{entry}", entry_entrance=0, members=members,
                                 edges=edges, seams=[])
    return campaign.campaign_graph(plan)


def _shown_map(app, graph, parity, *, w=620, h=420, **kw):
    """A shown map whose MAXIMUM viewport width has the asked parity (the frame's own width decides it, so
    the widget is nudged by a pixel until the viewport lands odd or even), rendered and fitted."""
    mv = mapview.CampaignMap(dict(_PAL), **kw)
    mv.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    mv.resize(w, h)
    mv.show()
    _pump(app)
    want = 1 if parity == "odd" else 0
    if mv.maximumViewportSize().width() % 2 != want:
        mv.resize(w + 1, h + 1)
        _pump(app)
    assert mv.maximumViewportSize().width() % 2 == want, "premise: the viewport parity under test"
    mv.render(graph)
    mv.viewport().update()
    _pump(app)
    assert not mv._fit_pending, "premise: the first paint ran the fit"
    return mv


def _wheel(view, dx, dy, mods=Qt.KeyboardModifier.ControlModifier, at=(120, 120)):
    pos = QPointF(*at)
    ev = QWheelEvent(pos, QPointF(view.viewport().mapToGlobal(pos.toPoint())), QPoint(0, 0), QPoint(dx, dy),
                     Qt.MouseButton.NoButton, mods, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(view.viewport(), ev)       # Qt's own delivery: the viewport, not the handler


def _ctrl_key(view, key):
    QApplication.sendEvent(view, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.ControlModifier))


def _fresh_fit(app, graph, size):
    """The fit a NEW map of this size chooses -- the reference no zoom history has touched."""
    ref = mapview.CampaignMap(dict(_PAL))
    ref.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    ref.resize(size)
    ref.show()
    _pump(app)
    ref.render(graph)
    ref.viewport().update()
    _pump(app)
    return ref._zoom


# ============================================================================ V1: the map's zoom + fit grammar
def test_v1_the_map_keeps_the_anchor_that_enables_hover_tracking(app):
    mv = mapview.CampaignMap(dict(_PAL))
    assert mv.transformationAnchor() == mv.ViewportAnchor.AnchorUnderMouse
    assert mv.viewport().hasMouseTracking(), "AnchorUnderMouse is what turns hover tracking on"


@pytest.mark.parametrize("parity", _PARITY)
def test_v1_a_sideways_ctrl_wheel_is_not_a_zoom(app, parity):
    mv = _shown_map(app, _chain(12), parity)
    z0 = mv._zoom
    _wheel(mv, 120, 0)                                   # tilt-wheel / horizontal swipe: dy == 0
    _wheel(mv, 0, 0)
    assert mv._zoom == z0 and mv.transform().m11() == pytest.approx(z0), \
        "a wheel with no vertical delta changed the zoom (it used to zoom OUT)"


@pytest.mark.parametrize("parity", _PARITY)
def test_v1_a_zoom_step_is_proportional_to_the_wheel_delta(app, parity):
    mv = _shown_map(app, _chain(12), parity)
    z0 = mv._zoom
    _wheel(mv, 0, 30)                                    # a touchpad's quarter detent
    assert mv._zoom == pytest.approx(z0 * 1.15 ** 0.25), "a quarter detent must be a quarter step"
    _wheel(mv, 0, 240)                                   # two detents in one event
    assert mv._zoom == pytest.approx(z0 * 1.15 ** 2.25)
    _wheel(mv, 0, -270)                                  # and back by the same total
    assert mv._zoom == pytest.approx(z0)
    assert mv.transform().m11() == pytest.approx(mv._zoom), "the transform is the zoom the map records"


@pytest.mark.parametrize("parity", _PARITY)
def test_v1_ctrl0_from_a_zoomed_view_fits_like_a_fresh_one(app, parity):
    """The fit reads maximumViewportSize(): zoomed in, both scrollbars show and the LIVE viewport shrinks by
    their width, so a fit computed from it came out small. Ctrl+0 from a zoomed view must equal the fit a
    fresh map of the same size chooses AT ONCE -- not after the scrollbars hide and a resize re-fit heals it
    (a fit that needs a second pass is the ratchet's first step) -- and a second Ctrl+0 changes nothing."""
    g = _chain(12)
    mv = _shown_map(app, g, parity)
    ref = _fresh_fit(app, g, mv.size())
    for _ in range(8):
        _wheel(mv, 0, 120)
    _pump(app)
    vbar, hbar = mv.verticalScrollBar(), mv.horizontalScrollBar()
    assert vbar.isVisible() and hbar.isVisible(), "premise: zoomed in, both scrollbars take room"
    assert mv.viewport().width() < mv.maximumViewportSize().width()
    _ctrl_key(mv, Qt.Key.Key_0)
    assert mv._zoom == pytest.approx(ref, rel=1e-9), "Ctrl+0 from a zoomed view fitted to the shrunk viewport"
    settled = mv._zoom
    _pump(app)
    assert mv._zoom == settled, "the fit moved again once the scrollbars hid: it read the live viewport"
    state = (mv.transform().m11(), hbar.value(), vbar.value())
    _ctrl_key(mv, Qt.Key.Key_0)
    _pump(app)
    assert (mv.transform().m11(), hbar.value(), vbar.value()) == state, "a refit moved a fitted view"


@pytest.mark.parametrize("parity", _PARITY)
def test_v1_a_resize_refits_until_the_author_zooms(app, parity):
    g = _chain(12)
    mv = _shown_map(app, g, parity)
    assert mv._zoom < 1.0, "premise: this campaign fits below 1:1, so the window size decides the fit"
    small = mv._zoom
    mv.resize(mv.width() + 300, mv.height() + 240)
    _pump(app)
    assert mv._zoom > small, "a window grown while the map sat at its fit kept the old, smaller fit"
    assert mv._zoom == pytest.approx(_fresh_fit(app, g, mv.size()), rel=1e-9), "...and it is THE fit"
    mv.resize(mv.width() - 300, mv.height() - 240)       # and back: the same fit, no drift
    _pump(app)
    assert mv._zoom == pytest.approx(small, rel=1e-12)
    _wheel(mv, 0, 120)                                   # the author zooms: the view is theirs now
    chosen = mv._zoom
    mv.resize(mv.width() + 300, mv.height() + 240)
    _pump(app)
    assert mv._zoom == chosen, "a resize threw away the author's own zoom"


@pytest.mark.parametrize("parity", _PARITY)
@pytest.mark.parametrize("gesture", ("wheel", "drag"))
def test_v1_a_pan_on_a_clamped_fit_survives_a_resize(app, parity, gesture):
    """A long chain fits only at the zoom floor, and that fit still scrolls. An author who scrolled it (plain
    wheel or a hand-drag, both through the viewport) has chosen a view: a resize must not snap it back."""
    mv = _shown_map(app, _chain(40), parity, h=300)
    vbar = mv.verticalScrollBar()
    assert mv._zoom == mapview._ZOOM_MIN and vbar.maximum() > vbar.minimum(), \
        "premise: the fit is clamped at the zoom floor and the map still scrolls"
    top = vbar.value()
    if gesture == "wheel":
        _wheel(mv, 0, -360, mods=Qt.KeyboardModifier.NoModifier)
    else:
        vp = mv.viewport()
        for typ, y, btns in ((QEvent.Type.MouseButtonPress, 250, Qt.MouseButton.LeftButton),
                             (QEvent.Type.MouseMove, 60, Qt.MouseButton.LeftButton),
                             (QEvent.Type.MouseButtonRelease, 60, Qt.MouseButton.NoButton)):
            p = QPointF(150, y)
            QApplication.sendEvent(vp, QMouseEvent(typ, p, QPointF(vp.mapToGlobal(p.toPoint())),
                                                   Qt.MouseButton.LeftButton, btns,
                                                   Qt.KeyboardModifier.NoModifier))
    _pump(app)
    moved = vbar.value()
    assert moved > top, f"premise: the {gesture} scrolled the map down"
    mv.resize(mv.width() + 40, mv.height() + 30)
    _pump(app)
    assert vbar.value() > top, "a resize snapped the author's scrolled view back to the top (a re-fit)"


@pytest.mark.parametrize("parity", _PARITY)
def test_v1_the_hint_chip_stays_in_its_corner_when_the_map_scrolls(app, parity):
    mv = _shown_map(app, _chain(40), parity, h=300)
    hint, vp = mv._hint, mv.viewport()
    assert hint.isVisible(), "premise: a campaign is on screen, so the hint shows"

    def corner():
        return (vp.width() - hint.geometry().right(), vp.height() - hint.geometry().bottom())

    home = corner()
    _wheel(mv, 0, -240, mods=Qt.KeyboardModifier.NoModifier)
    _pump(app)
    assert corner() == home, "the hint chip scrolled away with the map (a viewport child moves with scroll)"


# ============================================================================ V2: a highlight restyles, no redraw
def _card_inks(mv):
    """name -> (ring colour, ring width, compact fill or None, title ink, sub ink) as the SCENE holds them."""
    out = {}
    for name, it in mv._cards.items():
        fill = it["fill"].brush().color().name() if it["fill"] is not None else None
        out[name] = (it["ring"].pen().color().name(), it["ring"].pen().widthF(), fill,
                     it["title"].brush().color().name(), it["sub"].brush().color().name())
    return out


def _count_draws(monkeypatch, mv):
    calls = []
    real = mv._draw_campaign
    monkeypatch.setattr(mv, "_draw_campaign", lambda *a: calls.append(1) or real(*a))
    return calls


@pytest.mark.parametrize("parity", _PARITY)
def test_v2_a_highlight_restyles_two_cards_to_what_a_full_draw_paints(app, parity, monkeypatch):
    g = _chain(6)
    mv = _shown_map(app, g, parity)
    mv.highlight("R0")
    draws = _count_draws(monkeypatch, mv)
    before = set(map(id, mv._scene.items()))
    view = (mv.transform().m11(), mv.horizontalScrollBar().value(), mv.verticalScrollBar().value())
    mv.highlight("R3")
    assert draws == [], "a highlight redrew the whole map"
    assert set(map(id, mv._scene.items())) == before, "a highlight rebuilt scene items"
    assert (mv.transform().m11(), mv.horizontalScrollBar().value(), mv.verticalScrollBar().value()) == view
    ref = mapview.CampaignMap(dict(_PAL))                # the oracle: a FULL draw with R3 open
    ref.render(g, "R3")
    assert _card_inks(mv) == _card_inks(ref), "the restyled cards differ from what a full draw paints"
    assert _card_inks(mv)["R3"][0] == QColor(_PAL["accent"]).name() and _card_inks(mv)["R3"][1] == 3
    assert _card_inks(mv)["R3"][2] == QColor(_PAL["accent"]).name(), "premise: compact cards fill on open"


def test_v2_a_hovered_card_keeps_its_lift_through_a_restyle(app):
    mv = _shown_map(app, _chain(6), "even")
    vp = mv.viewport()
    n = mv._layout.by_name["R2"]
    at = mv.mapFromScene(QPointF(n.cx, n.cy))
    QApplication.sendEvent(vp, QMouseEvent(QEvent.Type.MouseMove, QPointF(at), QPointF(vp.mapToGlobal(at)),
                                           Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
                                           Qt.KeyboardModifier.NoModifier))
    assert mv._hover == "R2", "premise: a button-less move through the viewport reaches the hover"
    mv.highlight("R2")
    ring = mv._cards["R2"]["ring"].pen()
    assert ring.color().name() == QColor(_PAL["accent"]).name() and ring.widthF() == pytest.approx(3.8), \
        "the hovered card lost its lift, or kept the OLD rest pen, when it became the open one"
    QApplication.sendEvent(mv, QEvent(QEvent.Type.Leave))
    assert mv._cards["R2"]["ring"].pen().widthF() == pytest.approx(3.0), "leave restores the NEW rest pen"


def _posters(tmp_path, n):
    paths = {}
    for i in range(n):
        p = tmp_path / f"R{i}.png"
        img = QImage(64, 48, QImage.Format.Format_RGB32)
        img.fill(QColor(40 + 30 * i, 90, 140))
        assert img.save(str(p))
        paths[f"R{i}"] = str(p)
    return paths


def test_v2_poster_crops_are_cached_per_stamp_size_and_ratio(app, tmp_path, monkeypatch):
    paths = _posters(tmp_path, 4)
    mv = _shown_map(app, _chain(4), "odd", thumbs=paths.get)
    assert mv._use_thumbs, "premise: art is ready, so the cards are posters"
    crops = []
    real = mv._cover_art
    monkeypatch.setattr(mv, "_cover_art", lambda *a: crops.append(a[1:]) or real(*a))
    mv.rerender()                                        # a thumbnail-arrival redraw, nothing changed
    assert crops == [], f"an unchanged redraw re-cropped {len(crops)} poster(s)"
    os.utime(paths["R1"], ns=(os.stat(paths["R1"]).st_atime_ns, os.stat(paths["R1"]).st_mtime_ns + 10**9))
    mv.rerender()                                        # R1's thumbnail was re-rendered on disk
    assert len(crops) == 1, "a re-rendered thumbnail must be re-read (its stamp is a new key)"
    crops.clear()
    mv.set_scale(150)                                    # the dial: every card is a new size
    assert len(crops) == 4
    crops.clear()
    monkeypatch.setattr(mv, "devicePixelRatioF", lambda: 2.0)
    mv.rerender()                                        # another screen ratio: every crop is a new key
    assert len(crops) == 4
    assert all(it.pixmap().devicePixelRatio() == 2.0 for it in mv._scene.items()
               if isinstance(it, QGraphicsPixmapItem)), "a cached crop of the wrong ratio was served"
    assert len(mv._covers) == 4, "only the current draw's crops are kept"


def test_v2_a_map_hidden_behind_a_tab_owes_its_draw_and_pays_on_show(app, monkeypatch):
    host = QTabWidget()
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    other = QWidget()
    mv = mapview.CampaignMap(dict(_PAL))
    host.addTab(other, "Editor")
    host.addTab(mv, "Map")
    host.resize(640, 440)
    host.show()
    host.setCurrentWidget(mv)
    _pump(app)
    mv.render(_chain(5), "R0")
    _pump(app)
    host.setCurrentWidget(other)
    _pump(app)
    assert not mv.isVisible() and host.isVisible(), "premise: the map sits behind another tab of a shown window"
    draws = _count_draws(monkeypatch, mv)
    for _ in range(3):
        mv.rerender()                                    # thumbnail arrivals while hidden
    mv.highlight("R2")                                   # ...and a tree selection
    mv.set_scale(125)
    assert draws == [], f"the hidden map drew {len(draws)} time(s) for nobody"
    host.setCurrentWidget(mv)
    _pump(app)
    assert draws == [1], "showing the map must pay the owed draw exactly once"
    assert _card_inks(mv)["R2"][0] == QColor(_PAL["accent"]).name(), "the owed draw reads the latest highlight"
    assert mv._layout.nodes[0].w == round(160 * 1.25), "...and the latest dial"


def test_v2_the_shell_routes_a_tree_selection_through_highlight():
    """THE CALL-SITE LAW: the restyle is spent only if the tree's selection path calls highlight (never
    render/rerender, which are full draws)."""
    from ff9mapkit.workspace import shell
    src = inspect.getsource(shell)
    tree = ast.parse(src)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "map"]
    names = sorted({c.func.attr for c in calls})
    assert "highlight" in names
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
              and any(isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "highlight"
                      and getattr(getattr(c.func, "value", None), "attr", "") == "map" for c in ast.walk(n)))
    inside = {c.func.attr for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
              and getattr(c.func.value, "attr", "") == "map"}
    assert not inside & {"render", "rerender"}, f"{fn.name} redraws the map on a selection"


# ============================================================================ V3: the concept map's edges
def _boxes(k):
    return [(x * k, y * k, (x + conceptmap._NW) * k, (y + conceptmap._NH) * k)
            for _t, _ti, _s, x, y in conceptmap._NODES]


@pytest.mark.parametrize("scale", (100, 150))
def test_v3_no_edge_runs_under_a_box(app, scale):
    v = conceptmap.ConceptMapView(dict(_PAL), on_concept=lambda t: None, scale=scale)
    k = scale / 100
    shafts = [it.path() for it in v._scene.items() if it.data(0) == "edge"]
    assert len(shafts) == len(conceptmap._EDGES)
    for path in shafts:
        for x0, y0, x1, y1 in _boxes(k):
            for i in range(0, 201):
                p = path.pointAtPercent(i / 200)
                assert not (x0 + 0.5 < p.x() < x1 - 0.5 and y0 + 0.5 < p.y() < y1 - 0.5), \
                    f"an edge runs under the box at {(x0, y0)} (a hidden line, a stub in the gap)"


@pytest.mark.parametrize("scale", (100, 150))
def test_v3_every_edge_ends_in_a_head_on_its_targets_border(app, scale):
    v = conceptmap.ConceptMapView(dict(_PAL), on_concept=lambda t: None, scale=scale)
    k = scale / 100
    heads = [it.polygon() for it in v._scene.items() if isinstance(it, QGraphicsPolygonItem)]
    assert len(heads) == len(conceptmap._EDGES), "every edge carries an arrowhead"
    boxes = _boxes(k)

    def tip_of(pts):
        """The head's POINT: its sharpest vertex (an isosceles head is narrower at the tip than at its base)."""
        def angle(i):
            p, q, r = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            a1 = math.atan2(p.y() - q.y(), p.x() - q.x())
            a2 = math.atan2(r.y() - q.y(), r.x() - q.x())
            d = abs(a1 - a2) % (2 * math.pi)
            return min(d, 2 * math.pi - d)
        return pts[min(range(len(pts)), key=angle)]

    for a, b in conceptmap._EDGES:
        x0, y0, x1, y1 = boxes[b]
        mine = []
        for poly in heads:
            pts = [poly.at(i) for i in range(poly.size())]
            tip = tip_of(pts)
            on_x = x0 - 0.01 <= tip.x() <= x1 + 0.01 and (abs(tip.y() - y0) < 0.01 or abs(tip.y() - y1) < 0.01)
            on_y = y0 - 0.01 <= tip.y() <= y1 + 0.01 and (abs(tip.x() - x0) < 0.01 or abs(tip.x() - x1) < 0.01)
            if on_x or on_y:
                mine.append(pts)
        assert mine, f"edge {a}->{b} has no head whose tip sits on its target's border"
        for pts in mine:
            for p in pts:                            # the head is outside the target: it points AT the box
                assert not (x0 + 0.5 < p.x() < x1 - 0.5 and y0 + 0.5 < p.y() < y1 - 0.5)


def test_v3_two_boxes_on_one_row_join_side_to_side(app):
    same_row = 0
    for a, b, (sx, sy), (ex, ey), axis in conceptmap._routes(1.0):
        ay, by = conceptmap._NODES[a][4], conceptmap._NODES[b][4]
        if abs(ay - by) < conceptmap._NH:
            same_row += 1
            assert axis == "h" and sy == ey == ay + conceptmap._NH / 2, "a same-row edge runs level, mid-height"
            assert sx == conceptmap._NODES[a][3] + conceptmap._NW and ex == conceptmap._NODES[b][3]
        else:
            assert axis == "v", "an edge to another row enters its target vertically"
    assert same_row == 2, "premise: Journey > Campaign > Field share one row"


# ============================================================================ V4: the icon family's ratio
class _Screen:
    def __init__(self, dpr):
        self._d = dpr

    def devicePixelRatio(self):
        return self._d


class _Desk:
    """A mixed-DPI desk: the PRIMARY screen at 1.0, a second at 1.5. Swapped in as icons.QApplication (the
    importing module's NAME), never by patching the real class."""

    def __init__(self, dprs=(1.0, 1.5)):
        self._screens = [_Screen(d) for d in dprs]

    def instance(self):
        return self

    def screens(self):
        return self._screens

    def primaryScreen(self):
        return self._screens[0]

    def devicePixelRatio(self):
        return max(s.devicePixelRatio() for s in self._screens)


def _same(a, b):
    return a.size() == b.size() and a.toImage() == b.toImage()


def test_v4_a_pixmap_renders_at_its_widgets_ratio_and_never_the_primarys(app, monkeypatch):
    icons.clear_cache()
    monkeypatch.setattr(icons, "QApplication", _Desk())

    class _OnSecond:
        def devicePixelRatioF(self):
            return 1.5

    pm = icons.pixmap("field", "#c7ccd6", 16, widget=_OnSecond())
    assert pm.devicePixelRatio() == 1.5 and pm.width() == 24, "rendered at the PRIMARY screen's ratio"
    assert icons._dpr() == 1.5, "with no widget, the fallback is the highest ratio, never the primary's"


def test_v4_a_qicon_carries_every_screens_ratio(app, monkeypatch):
    icons.clear_cache()
    monkeypatch.setattr(icons, "QApplication", _Desk())
    ic = icons.icon("rocket", "#7aa2f7", 16)
    for d in (1.0, 1.5):
        got = ic.pixmap(QSize(16, 16), d)
        want = icons.pixmap("rocket", "#7aa2f7", 16, dpr=d)
        assert _same(got, want), f"on the {d} screen the icon is a scaled render, not its own"


def test_v4_the_trees_composite_icon_carries_every_ratio_with_its_marks(app, monkeypatch):
    from ff9mapkit.workspace import shell
    icons.clear_cache()
    monkeypatch.setattr(icons, "QApplication", _Desk())
    pal = pick_palette("dark")

    class _Win:
        pass

    w = _Win()
    w.pal = pal
    w._derived = lambda key: pal["accent"]
    w._blank_icon = QIcon()
    ic = shell.Workspace._type_icon(w, "field", unsaved=True, problem=True)
    for d in (1.0, 1.5):
        base = icons.pixmap(shell._KIND_ICON["field"], pal["muted"], 16, dpr=d)
        want = icons.with_corner_mark(icons.with_corner_dot(base, pal["warn"]), pal["warn"])
        assert _same(ic.pixmap(QSize(16, 16), d), want), f"the tree row's icon is scaled on the {d} screen"
        sel = icons.with_corner_mark(icons.with_corner_dot(
            icons.pixmap(shell._KIND_ICON["field"], pal["text"], 16, dpr=d), pal["warn"]), pal["warn"])
        assert _same(ic.pixmap(QSize(16, 16), d, QIcon.Mode.Selected), sel), "the Selected render is real"


def _handed(monkeypatch, lbl):
    """What the label is HANDED. Qt 6's QLabel.pixmap() re-derives a copy at the label's real (offscreen 1.0)
    ratio from what it stores, so the stored render is read at the door instead."""
    seen = []
    real = lbl.setPixmap
    monkeypatch.setattr(lbl, "setPixmap", lambda pm: seen.append(pm) or real(pm))
    return seen


def test_v4_a_label_icon_follows_its_label_to_another_ratio(app, monkeypatch):
    icons.clear_cache()
    lbl = QLabel()
    ratio = {"d": 1.0}
    monkeypatch.setattr(lbl, "devicePixelRatioF", lambda: ratio["d"])
    seen = _handed(monkeypatch, lbl)
    icons.set_label_icon(lbl, "pin", "#c7ccd6", 14)
    assert len(seen) == 1 and _same(seen[-1], icons.pixmap("pin", "#c7ccd6", 14, dpr=1.0))
    ratio["d"] = 2.0                                    # the window moved to a 200% monitor
    QApplication.sendEvent(lbl, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert len(seen) == 2 and _same(seen[-1], icons.pixmap("pin", "#c7ccd6", 14, dpr=2.0)), \
        "the label kept its old-ratio pixmap after its window changed ratio"
    QApplication.sendEvent(lbl, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert len(seen) == 2, "an unchanged ratio re-renders nothing"
    ratio["d"] = 1.5                                    # built here, SHOWN on another screen
    lbl.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    lbl.show()
    _pump(app)
    assert seen[-1].devicePixelRatio() == 1.5 and seen[-1].width() == 21, \
        "a label is re-rendered for the screen it is shown on"


def test_v4_an_empty_state_glyph_renders_at_its_own_labels_ratio(app, monkeypatch):
    icons.clear_cache()
    host = widgets.empty_state("", "No battle map open", icon_pixmap=icons.Glyph("battle", "#7d8493", 44))
    g = next(lb for lb in host.findChildren(QLabel) if not lb.pixmap().isNull())
    monkeypatch.setattr(g, "devicePixelRatioF", lambda: 2.0)
    seen = _handed(monkeypatch, g)
    QApplication.sendEvent(g, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert seen and _same(seen[-1], icons.pixmap("battle", "#7d8493", 44, dpr=2.0)), \
        "the empty-state glyph is a one-ratio pixmap, not a label kept at its own ratio"


_PKG = pathlib.Path(icons.__file__).parent


def test_v4_every_icon_call_site_names_its_ratio():
    """THE CALL-SITE LAW, read from the code: no production ``icons.pixmap(...)`` without ``widget=``/``dpr=``;
    no label handed a ready pixmap (``.setPixmap(icons.pixmap(...))``); the six docs' empty-state glyphs are
    ``icons.Glyph`` specs; the shell's label helper and the tree's composite ride the ratio-aware paths."""
    bare = []
    for py in sorted(_PKG.glob("*.py")):
        if py.name == "icons.py":
            continue
        for node in ast.walk(ast.parse(py.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "pixmap"
                    and getattr(node.func.value, "id", "") == "icons"
                    and not {k.arg for k in node.keywords} & {"widget", "dpr"}):
                bare.append(f"{py.name}:{node.lineno}")
    assert bare == [], f"icons.pixmap at the primary-or-unknown ratio: {bare}"
    for doc, name in (("battledoc", "battle"), ("behaviordoc", "script"), ("cutscenedoc", "play"),
                      ("soundsdoc", "sound"), ("summonsdoc", "summon"), ("worlddoc", "pin")):
        src = (_PKG / f"{doc}.py").read_text(encoding="utf-8")
        assert f'icons.Glyph("{name}"' in src, f"{doc}'s empty-state glyph is not rendered at its label's ratio"
    from ff9mapkit.workspace import shell
    assert "icons.set_label_icon(lbl" in inspect.getsource(shell.Workspace._set_lbl_icon)
    assert "icons.icon(" in inspect.getsource(shell.Workspace._type_icon)


def test_v4_the_map_re_renders_on_a_ratio_change(app, tmp_path, monkeypatch):
    paths = _posters(tmp_path, 3)
    mv = _shown_map(app, _chain(3), "even", thumbs=paths.get)
    assert {it.pixmap().devicePixelRatio() for it in mv._scene.items() if isinstance(it, QGraphicsPixmapItem)} \
        == {1.0}
    monkeypatch.setattr(mv, "devicePixelRatioF", lambda: 2.0)
    QApplication.sendEvent(mv, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert {it.pixmap().devicePixelRatio() for it in mv._scene.items() if isinstance(it, QGraphicsPixmapItem)} \
        == {2.0}, "the posters stayed at the old screen's ratio"
    mv.clear()                                           # the empty state's glyph rides the same ratio
    glyphs = [it for it in mv._scene.items() if isinstance(it, QGraphicsPixmapItem)]
    assert glyphs and all(it.pixmap().devicePixelRatio() == 2.0 for it in glyphs)


@pytest.fixture
def win(app, qt_drain):
    from ff9mapkit.workspace import anim, shell
    anim.set_enabled(False)
    w = shell.Workspace(pick_palette("dark"))
    w._songs_warmed = True
    yield w
    w.close()
    qt_drain()


def test_v4_the_workspace_rebuilds_its_icons_when_the_screen_ratios_change(win, monkeypatch):
    """A move between monitors the icons already carry costs nothing; a ratio no screen had when they were
    built (a monitor plugged in, a scale changed) clears the cache and re-tints the whole family -- through
    Qt's own delivery of the window's DevicePixelRatioChange."""
    calls = []
    monkeypatch.setattr(win, "retheme", lambda pal: calls.append(pal))
    monkeypatch.setattr(icons, "screen_dprs", lambda: win._icon_dprs)
    QApplication.sendEvent(win, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert calls == [], "a move between already-covered ratios rebuilt every icon"
    icons._PIX_CACHE[("sentinel",)] = None
    monkeypatch.setattr(icons, "screen_dprs", lambda: (1.0, 2.5))
    QApplication.sendEvent(win, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert calls == [win.pal], "a new screen ratio must rebuild the icon family once"
    assert ("sentinel",) not in icons._PIX_CACHE, "...on a cleared cache (clear_cache's production caller)"
    assert win._icon_dprs == (1.0, 2.5)
    QApplication.sendEvent(win, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert len(calls) == 1, "the same set again is no change"
