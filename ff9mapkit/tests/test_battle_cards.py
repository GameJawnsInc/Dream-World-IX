"""Fences for the battle card pickers (the Battle tab's Fork a battle… -> Cards…) and their card art.

Two halves:

* ``battle.cardart`` -- Qt-free: the baked scene -> background table, the background render (Y flipped, near
  walls culled, framed on the arena), the scene card composite, the caches, and the pickers' catalogs
  (places from the battle-location census, name codes without it). No install: the install readers are
  monkeypatched, the cache is a tmp dir.
* ``workspace.battlecards`` -- the picker dialog, headless (offscreen, FF9MAPKIT_NO_THUMBS=1 unless a test
  turns previews on), over a stub service with the real signal surface; and the Fork dialog's call sites.
"""
from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit import _scenedb                                         # noqa: E402
from ff9mapkit.battle import cardart                                   # noqa: E402

PIL = pytest.importorskip("PIL")
from PIL import Image                                                  # noqa: E402


# ------------------------------------------------------------------------------------- fixtures ---
@pytest.fixture
def cache(tmp_path, monkeypatch):
    """The card cache in a tmp dir (the narrow accessor -- never FF9MAPKIT_DATA, which also moves templates)."""
    monkeypatch.setattr(cardart.provision, "cache_dir", lambda: tmp_path)
    return tmp_path / "battlecards"


def _fake_map():
    """A tiny BattleMap stand-in: EF_R007 fought in Evil Forest (field 250), AC_E031 in a castle (field 1200),
    WM_R000-ish scenes on the world map, the rest nowhere."""
    ef, ac = _scenedb.SCENES["BSC_EF_R007"], _scenedb.SCENES["BSC_AC_E031"]
    wm = next(v for k, v in _scenedb.SCENES.items() if k.startswith("BSC_WM_") and k in _scenedb.MAP_MODEL)
    return SimpleNamespace(
        scene_sites={ef: [(250, "random")], ac: [(1200, "scripted")]},
        field_arc={250: "evil_forest", 1200: "a_castle"},
        arcs={"evil_forest": {"name": "Evil Forest"}, "a_castle": {"name": "A. Castle"}},
        names={ef: {"names": {"us": ["Goblin", "Fang"]}}, ac: {"names": {"us": ["Zorn", "Thorn"]}}},
        classification={ef: "placed", ac: "placed", wm: "overworld"},
    )


# ------------------------------------------------------------------------------ the baked table ---
def test_every_background_entry_names_a_known_scene_and_a_bbg():
    assert len(_scenedb.MAP_MODEL) >= 500
    for scene, bbg in _scenedb.MAP_MODEL.items():
        assert scene in _scenedb.SCENES, scene
        assert bbg.startswith("BBG_B") and bbg[5:].isdigit(), (scene, bbg)
    assert cardart.scene_background("EF_R007") == "BBG_B013"           # Evil Forest's goblins
    assert cardart.scene_background("ef_r007") == "BBG_B013"           # Fork's box is case-blind
    assert cardart.scene_background("NO_SUCH") is None


def test_the_scene_picker_lists_only_scenes_with_a_background():
    """The scenes Fork can take: 562 of 856 ids ship a scene folder, exactly the MapModel ones."""
    forkable = cardart.forkable_scene_names()
    assert len(forkable) == len(_scenedb.MAP_MODEL) < len(cardart.scene_names())
    assert all(cardart.scene_background(s) for s in forkable)
    assert [e.name for e in cardart.scene_entries()] == forkable


def test_background_names_are_number_ordered_and_invert_the_table():
    names = cardart.background_names()
    assert names == sorted(set(_scenedb.MAP_MODEL.values()), key=lambda n: int(n[5:]))
    users = cardart.scenes_by_background()
    assert "EF_R007" in users["BBG_B013"]
    assert sum(len(v) for v in users.values()) == len(_scenedb.MAP_MODEL)


# ---------------------------------------------------------------------------- the renders ---
def _quad(name, y=0.0, size=10.0, ccw=True):
    """One square of two triangles at height ``y`` (Y-up, like a BBG's verts)."""
    v = [(-size, y, -size), (size, y, -size), (size, y, size), (-size, y, size)]
    tris = [[0, 1, 2], [0, 2, 3]] if ccw else [[0, 2, 1], [0, 3, 2]]
    return {"name": name, "verts": v, "normals": None, "uvs": [(0, 0)] * 4,
            "submeshes": [{"texture": None, "tris": tris}]}


def test_bbg_struct_flips_y_and_maps_each_texture_once():
    g = _quad("Group_2", y=5.0)
    g["submeshes"] = [{"texture": "image1", "tris": [[0, 1, 2]]}, {"texture": "image1", "tris": [[0, 2, 3]]}]
    s = cardart.bbg_struct([g], {"image1": "IMG"})
    assert all(v[1] == -5.0 for v in s["meshes"][0]["verts"]), "a BBG is Y-up; the renderer is Y-down"
    assert s["materials"] == [{"texture": "image1"}] and s["textures"] == {"image1": "IMG"}
    assert [sm["material_idx"] for sm in s["meshes"][0]["submeshes"]] == [0, 0]


def test_cull_back_drops_the_triangles_facing_away():
    """The renderer's new option: off, both windings paint; on, only the counter-clockwise one does -- and
    the default stays off, so every model preview renders exactly as before."""
    from ff9mapkit.models import preview
    tri = lambda ccw: {"meshes": [{"verts": [(0, 0, 0), (10, 0, 0), (0, 10, 0)], "uvs": [], "normals": None,
                                   "submeshes": [{"tris": [[0, 1, 2] if ccw else [0, 2, 1]]}]}]}
    painted = lambda img: img.getchannel("A").getbbox() is not None
    for ccw in (True, False):
        assert painted(preview.render_model(tri(ccw), size=64, yaw=0, pitch=0, shade=False))
    assert painted(preview.render_model(tri(True), size=64, yaw=0, pitch=0, shade=False, cull_back=True))
    assert not painted(preview.render_model(tri(False), size=64, yaw=0, pitch=0, shade=False, cull_back=True))


def test_the_arena_frames_the_card_unless_there_is_no_sky_or_only_ground():
    sky, ground, plus = _quad("Group_8", size=100), _quad("Group_2", size=10), _quad("Group_0", y=4, size=10)
    assert cardart.arena_fit([ground, plus]) is None, "no sky: frame the whole map"
    assert cardart.arena_fit([ground, sky]) is None, "a bare ground alone is a blank card (Red Rose)"
    box = cardart.arena_fit([ground, plus, sky])
    assert box is not None
    minx, maxx, _miny, _maxy = box
    assert -12 < minx < -10 and 10 < maxx < 12, "the arena's span, padded -- not the 100-wide sky"


def test_fit_card_centres_the_drawn_art_in_a_3_by_2_card():
    img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    img.paste((255, 0, 0, 255), (40, 40, 60, 50))                   # a 20x10 red bar
    card = cardart.fit_card(img)
    assert card.size == (cardart.CARD_W, cardart.CARD_H)
    box = card.getchannel("A").getbbox()
    assert box[0] == 0 and box[2] == cardart.CARD_W, "a 2:1 bar fills the card's width"
    assert cardart.fit_card(Image.new("RGBA", (50, 50))).getchannel("A").getbbox() is None


def test_the_stage_framing_matches_the_render(monkeypatch):
    """stage_point is the render's own arithmetic: a floor tile at a known spot paints where it maps."""
    box = (-2400, 2400, -2400, 2400)
    tile = _quad("Group_2", size=150)
    for v in range(4):
        x, y, z = tile["verts"][v]
        tile["verts"][v] = (x + 1000, y, z + 800)
    tile["submeshes"][0]["tris"] += [[0, 2, 1], [0, 3, 2]]          # both windings: one faces the camera
    card = cardart.render_stage_card([tile], {}, box, [])
    px, py = cardart.stage_point(cardart.stage_fit(box), 1000, 0, 800)
    assert card.getpixel((round(px), round(py)))[3] > 0
    qx, qy = cardart.stage_point(cardart.stage_fit(box), -1000, 0, -800)
    assert card.getpixel((round(qx), round(qy)))[3] == 0
    assert card.size == (cardart.CARD_W, cardart.CARD_H)


def test_a_stage_card_stands_each_enemy_on_its_spot_far_ones_first():
    box = (-2400, 2400, -2400, 2400)
    fit = cardart.stage_fit(box)
    red = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    red.paste((255, 0, 0, 255), (16, 0, 48, 64))
    blue = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    blue.paste((0, 0, 255, 255), (16, 0, 48, 64))
    card = cardart.render_stage_card([], {}, box, [(0, 0, 400, red), (0, 0, 700, blue)])
    px, py = cardart.stage_point(fit, 0, 0, 400)
    assert card.getpixel((round(px), round(py) - 3))[:3] == (255, 0, 0), "standing on its own spot"
    assert card.getpixel((round(px), round(py) + 3))[3] == 0, "nothing below its feet"
    bx, by = cardart.stage_point(fit, 0, 0, 700)
    assert by < py, "a farther enemy stands higher up the card"
    assert card.getpixel((round(px), round(py) - 6))[:3] == (255, 0, 0), "the NEAR one is drawn over the far"
    assert cardart.render_stage_card([], {}, box, [(0, 0, 0, None)]) is None, "nothing to draw is a miss"


def test_a_stock_card_shows_the_largest_formation(monkeypatch):
    from ff9mapkit.battle import scene_codec
    pats = [SimpleNamespace(monster_count=1), SimpleNamespace(monster_count=3), SimpleNamespace(monster_count=3)]
    monkeypatch.setattr(scene_codec, "parse_scene", lambda raw: SimpleNamespace(patterns=pats))
    assert cardart.largest_pattern(b"") == 1, "the most enemies; the first on a tie"


# ------------------------------------------------------------------------------- the builders ---
def test_a_background_card_renders_once_then_comes_from_the_cache(cache, monkeypatch):
    from ff9mapkit.battle import extract
    reads = []
    groups = [_quad("Group_2"), _quad("Group_2", ccw=False), _quad("Group_0", y=4)]   # one winding faces us
    monkeypatch.setattr(cardart, "_env", lambda ctx: ctx.setdefault("tex", {}) or "ENV")
    monkeypatch.setattr(extract, "read_bbg", lambda bbg, env=None: reads.append(bbg) or (groups, env, bbg))
    png = cardart.build_bbg_card("bbg_b013", {"tex": {}})
    assert png and png.endswith(f"bbg_BBG_B013_v{cardart.VERSION}.png") and os.path.isfile(png)
    assert cardart.cached_bbg_card("BBG_B013") == png
    assert cardart.build_bbg_card("BBG_B013", {}) == png and reads == ["BBG_B013"], "the second is a stat"


def test_a_background_missing_from_the_install_is_a_miss(cache, monkeypatch):
    from ff9mapkit.battle import extract

    def missing(bbg, env=None):
        raise ValueError("battle map not found")
    monkeypatch.setattr(cardart, "_env", lambda ctx: "ENV")
    monkeypatch.setattr(extract, "read_bbg", missing)
    assert cardart.build_bbg_card("BBG_B999", {}) is None
    assert not cache.exists() or not list(cache.iterdir())


def test_a_scene_card_is_its_map_plus_its_formation(cache, monkeypatch):
    from ff9mapkit.battle import extract, formation
    asked = []
    floor = [_quad("Group_2", size=3000), _quad("Group_2", size=3000, ccw=False)]
    monkeypatch.setattr(cardart, "_env", lambda ctx: ctx.setdefault("raw16", {}))
    monkeypatch.setattr(extract, "read_bbg", lambda bbg, game=None, env=None: asked.append(bbg) or (floor, None, None))
    monkeypatch.setattr(cardart, "_bbg_textures", lambda ctx, bbg, stems: {})
    png = cardart.build_scene_card("EF_R007", {})
    assert asked == ["BBG_B013"] and png and os.path.isfile(png)
    assert png.endswith(f"_v{cardart.SCENE_VERSION}.png")
    px, py = cardart.stage_point(cardart.stage_fit(formation.stage_box(None)), 0, 0, 0)
    assert Image.open(png).getpixel((round(px), round(py)))[3] > 0, "the map's floor under the stage"
    assert cardart.cached_scene_card("ef_r007") == png


# ------------------------------------------------------------------------------- the catalogs ---
def test_without_the_census_cards_are_listed_under_their_name_codes():
    scenes = {e.name: e for e in cardart.scene_entries(None)}
    assert scenes["EF_R007"].places == ("EF_…",)
    assert scenes["EF_R007"].caption == "BBG_B013", "no monster names yet: the background says something"
    groups = dict(cardart.groups_of(list(scenes.values())))
    assert groups["EF_…"] == sum(1 for s in scenes if s.startswith("EF_"))


def test_with_the_census_cards_are_listed_by_place_named_and_searchable():
    bm = _fake_map()
    scenes = {e.name: e for e in cardart.scene_entries(bm)}
    ef = scenes["EF_R007"]
    assert ef.places == ("Evil Forest",) and ef.caption == "Goblin, Fang"
    assert "fought in Evil Forest" in ef.summary and "background BBG_B013" in ef.summary
    assert "goblin" in ef.search and "bbg_b013" in ef.search
    groups = [g for g, _n in cardart.groups_of(list(scenes.values()), bm)]
    assert groups[:2] == ["Evil Forest", "A. Castle"], "places in story order (their first field id)"
    assert groups[-2:] == [cardart.WORLD_MAP, cardart.NOT_IN_A_FIELD]
    bbgs = {e.name: e for e in cardart.bbg_entries(bm)}
    assert bbgs["BBG_B013"].places == ("Evil Forest",) and bbgs["BBG_B013"].caption == "Evil Forest"
    assert "ef_r007" in bbgs["BBG_B013"].search and "goblin" in bbgs["BBG_B013"].search


def test_an_install_only_background_is_listed_as_unused():
    e = {x.name: x for x in cardart.bbg_entries(None, extra=("bbg_b177",))}["BBG_B177"]
    assert e.places == (cardart.NO_SCENE,) and e.caption == "unused"


# ============================================================================== the Qt half ===
QtW = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QEvent, QObject, Signal                     # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QLineEdit, QPushButton, QWidget   # noqa: E402

from ff9mapkit.editor.theme import pick_palette                        # noqa: E402
from ff9mapkit.workspace import battlecards, battledoc                 # noqa: E402
from ff9mapkit.workspace import thumbs as thumbs_mod                   # noqa: E402
from ff9mapkit.workspace.battlecards import BattleCardPicker           # noqa: E402
from ff9mapkit.workspace.battledoc import BattleDoc                    # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class _StubCards(QObject):
    """The BattleCardService signal surface with NO worker and NO install reach."""
    ready = Signal(str, str)
    missed = Signal(str)

    def __init__(self, warm=None):
        super().__init__()
        self.requests, self.bulk, self.warm = [], [], dict(warm or {})

    def cached(self, member):
        return self.warm.get(member)

    def request(self, member):
        self.requests.append(member)
        return self.warm.get(member)

    def request_many(self, members):
        fresh = [m for m in members if m not in self.warm and m not in self.bulk]
        self.bulk.extend(fresh)
        return len(fresh)

    def bulk_pending(self):
        return len(self.bulk)

    def cancel_bulk(self):
        n = len(self.bulk)
        self.bulk.clear()
        return n


def _picker(kind="scene", cards=None, **kw):
    kw.setdefault("battle_map", _fake_map())
    return BattleCardPicker(None, pick_palette("dark"), cards if cards is not None else _StubCards(),
                            kind=kind, **kw)


def test_the_stub_covers_the_whole_card_service_surface():
    """The stub is the contract the picker spends: everything it calls exists on the real service."""
    for name in ("cached", "request", "request_many", "bulk_pending", "cancel_bulk", "ready", "missed"):
        assert hasattr(thumbs_mod.BattleCardService, name), name


def test_the_scene_picker_lists_every_forkable_scene_and_a_place_filters(app):
    dlg = _picker()
    assert dlg.listw.count() == len(cardart.forkable_scene_names())
    labels = [dlg.regions.item(i).text() for i in range(dlg.regions.count())]
    assert labels[0].startswith("Everywhere") and labels[1].startswith("Evil Forest")
    dlg.regions.setCurrentRow(1)
    assert [dlg.listw.item(i).text() for i in range(dlg.listw.count())] == ["EF_R007\nGoblin, Fang"]
    dlg.reject()


def test_search_finds_a_scene_by_its_monster_and_answers_its_name(app):
    dlg = _picker()
    dlg.q.setText("zorn")
    assert dlg.listw.count() == 1
    dlg._ok()
    assert dlg.result == "AC_E031"


def test_the_background_picker_answers_a_bbg_name(app):
    dlg = _picker("bbg")
    dlg.q.setText("BBG_B013")
    assert dlg.listw.count() == 1 and dlg.windowTitle() == "Pick a battle background"
    dlg._ok()
    assert dlg.result == "BBG_B013"


def test_an_exact_name_opens_on_its_card_among_its_neighbours(app):
    """A filled box hands its name in: the picker opens in that card's place with it highlighted -- not
    filtered down to the one card the box already named."""
    dlg = _picker("scene", initial="ef_r007")
    assert dlg.q.text() == "" and widgets_data(dlg.regions) == "Evil Forest"
    assert widgets_data(dlg.listw) == "EF_R007"
    dlg.regions.setCurrentRow(0)                                   # everywhere: still the chosen card
    assert widgets_data(dlg.listw) == "EF_R007" and dlg.listw.count() > 1
    dlg.reject()
    partial = _picker("scene", initial="EF_")
    assert partial.q.text() == "EF_", "a partial name is a search"
    partial.reject()


def widgets_data(lst):
    from ff9mapkit.workspace import widgets
    return widgets.current_data(lst)


def test_the_picker_requests_only_the_visible_cards_under_its_kind(app, monkeypatch):
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    cards = _StubCards()
    dlg = _picker(cards=cards)
    dlg.resize(900, 600)
    dlg.show()
    QApplication.processEvents()
    dlg._request_visible()
    assert 0 < len(cards.requests) <= battlecards._VISIBLE_BATCH < dlg.listw.count()
    assert all(m.startswith("scene:") for m in cards.requests)
    dlg.reject()


def test_a_landed_card_paints_only_in_the_picker_of_its_kind(app, tmp_path):
    png = tmp_path / "c.png"
    Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(png)
    cards = _StubCards()
    dlg = _picker(cards=cards)
    cards.ready.emit("bbg:EF_R007", str(png))                          # the other picker's member
    assert dlg.card("EF_R007").icon().isNull() or "EF_R007" not in dlg._icons
    cards.ready.emit("scene:EF_R007", str(png))
    assert "EF_R007" in dlg._icons
    dlg.reject()


def test_a_cold_census_is_built_on_the_worker_and_regroups_the_cards(app, monkeypatch):
    from ff9mapkit.battle import locate
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    monkeypatch.setattr(locate, "cached_map", lambda game=None: None)
    monkeypatch.setattr(locate, "build_map", lambda game=None, force=False: _fake_map())
    spawned = []
    dlg = BattleCardPicker(None, pick_palette("dark"), _StubCards(), kind="scene",
                           spawn=lambda work: spawned.append(work))
    assert dlg.regions.item(1).text().startswith("AC_…"), "name codes until the census lands"
    assert "first time only" in dlg.info.text()
    assert len(spawned) == 1
    spawned[0]()                                                       # the worker, run inline
    QApplication.processEvents()
    assert any(dlg.regions.item(i).text().startswith("Evil Forest") for i in range(dlg.regions.count()))
    assert "first time only" not in dlg.info.text()
    dlg.reject()


def test_a_failed_census_keeps_the_name_codes_and_says_so(app, monkeypatch):
    from ff9mapkit.battle import locate
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    monkeypatch.setattr(locate, "cached_map", lambda game=None: None)

    def boom(game=None, force=False):
        raise RuntimeError("no install")
    monkeypatch.setattr(locate, "build_map", boom)
    spawned = []
    dlg = BattleCardPicker(None, pick_palette("dark"), _StubCards(), kind="bbg", spawn=spawned.append)
    spawned[0]()
    QApplication.processEvents()
    assert "Places unavailable" in dlg.info.text()
    dlg.reject()


def test_no_census_build_and_no_render_button_when_previews_are_off(app, monkeypatch):
    from ff9mapkit.battle import locate
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "1")
    monkeypatch.setattr(locate, "cached_map", lambda game=None: None)
    spawned = []
    dlg = BattleCardPicker(None, pick_palette("dark"), _StubCards(), kind="scene", spawn=spawned.append)
    assert spawned == [] and dlg.render_btn is None
    dlg.reject()


def test_render_all_queues_every_card_of_its_kind_and_the_same_button_stops_it(app, monkeypatch):
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    cards = _StubCards()
    dlg = _picker("bbg", cards=cards)
    dlg.on_render_all()
    assert cards.bulk == [f"bbg:{e.name}" for e in dlg._all]
    assert dlg.render_btn.text().startswith("Stop rendering")
    dlg.on_render_all()
    assert cards.bulk == [] and dlg.render_btn.text() == battlecards._RENDER_ALL
    dlg.reject()


def test_a_closed_picker_is_freed(app):
    parent = QWidget()
    for close in ("reject", "accept"):
        dlg = BattleCardPicker(parent, pick_palette("dark"), _StubCards(), battle_map=None)
        dlg.result = "kept"
        getattr(dlg, close)()
        assert dlg.result == "kept"
        QApplication.sendPostedEvents(dlg, QEvent.Type.DeferredDelete)
    assert not [c for c in parent.children() if isinstance(c, QDialog)], "a closed picker survived"


# ---------------------------------------------------------------------- the Fork dialog's call sites ---
def test_the_fork_dialog_offers_cards_on_both_rows(app, monkeypatch):
    """THE CALL-SITE LAW: each row's Cards… opens its picker on that row's own box."""
    got = []
    doc = BattleDoc(pick_palette("dark"), run=lambda *a, **k: True, kit_root=".")
    monkeypatch.setattr(doc, "_pick_cards", lambda kind, target, background=None:
                        got.append((kind, target, background)))
    monkeypatch.setattr(doc, "_pick_out", lambda _edit: None)

    class _ClickCards(QDialog):
        def exec(self):
            for b in self.findChildren(QPushButton):
                if b.text() == "Cards…":
                    b.click()
            return QDialog.DialogCode.Rejected
    monkeypatch.setattr(battledoc, "QDialog", _ClickCards)
    doc._fork_dialog()
    assert [k for k, _t, _b in got] == ["bbg", "scene"], got
    (_k1, bbg_box, none), (_k2, scene_box, bg_for_scene) = got
    assert none is None and bg_for_scene is bbg_box and scene_box is not bbg_box


class _Answer(QDialog):
    """A picker double: answers ``picked`` at once (Accepted)."""
    picked = None
    made = []

    def __init__(self, parent, palette, cards, *, kind, initial="", extra=()):
        super().__init__(parent)
        self.result, self.kind, self.initial, self.extra = None, kind, initial, extra
        _Answer.made.append(self)

    def exec(self):
        self.result = _Answer.picked
        return QDialog.DialogCode.Accepted


def test_a_picked_scene_fills_an_empty_background_with_its_map(app, monkeypatch):
    monkeypatch.setattr(battlecards, "BattleCardPicker", _Answer)
    doc = BattleDoc(pick_palette("dark"), run=lambda *a, **k: True, kit_root=".")
    _Answer.picked = "EF_R007"
    scene, bbg = QLineEdit(), QLineEdit()
    assert doc._pick_cards("scene", scene, bbg) == "EF_R007"
    assert scene.text() == "EF_R007" and bbg.text() == "BBG_B013"
    bbg.setText("BBG_B001")                                        # the author's own choice stays
    doc._pick_cards("scene", scene, bbg)
    assert bbg.text() == "BBG_B001"


def test_the_background_picker_gets_the_install_list_when_browse_read_it(app, monkeypatch):
    monkeypatch.setattr(battlecards, "BattleCardPicker", _Answer)
    doc = BattleDoc(pick_palette("dark"), run=lambda *a, **k: True, kit_root=".")
    doc._install_lists["bbg"] = ["BBG_B001", "BBG_B177"]
    _Answer.made.clear()
    _Answer.picked = None
    box = QLineEdit("BBG_B0")
    assert doc._pick_cards("bbg", box) is None and box.text() == "BBG_B0", "a cancel changes nothing"
    assert _Answer.made[-1].extra == ["BBG_B001", "BBG_B177"] and _Answer.made[-1].initial == "BBG_B0"


# ------------------------------------------------------------------------------------ the service ---
def test_the_card_service_routes_each_member_to_its_cache_and_builder(app, cache, monkeypatch):
    svc = thumbs_mod.BattleCardService()
    assert svc._disk_png("bbg:BBG_B013") is None and svc._disk_png("nonsense") is None
    cache.mkdir(parents=True)
    Image.new("RGBA", (4, 4)).save(cardart.bbg_card_path("BBG_B013"))
    assert svc._disk_png("bbg:BBG_B013") == str(cardart.bbg_card_path("BBG_B013"))
    built = []
    monkeypatch.setattr(cardart, "build_bbg_card", lambda n, ctx: built.append(("bbg", n, ctx is svc._ctx)))
    monkeypatch.setattr(cardart, "build_scene_card", lambda n, ctx: built.append(("scene", n, ctx is svc._ctx)))
    svc._build("bbg:BBG_B001")
    svc._build("scene:EF_R007")
    assert built == [("bbg", "BBG_B001", True), ("scene", "EF_R007", True)]
    assert svc._THREAD != thumbs_mod.ModelThumbService._THREAD


# ================================================================ the Battle tab's own battle.toml previews ===
def _project(tmp_path, *, donor_json=None, header=None, scene=False, bbg="BBG_B013"):
    """A tiny battle project on disk: battle.toml + <bbg>.fbx (two-winding floor + a wall, one texture) + its PNG."""
    from ff9mapkit.battle import fbx as _fbx
    groups = [_quad("Group_2", size=3000), _quad("Group_2", size=3000, ccw=False), _quad("Group_0", y=4, size=3000)]
    for g in groups:                                  # a stage-sized floor: a scene card frames the formation
        for sm in g["submeshes"]:
            sm["texture"] = "image0"
    text, _n = _fbx.emit_fbx(groups)
    (tmp_path / f"{bbg}.fbx").write_text(text, encoding="ascii")
    Image.new("RGBA", (16, 16), (200, 40, 40, 255)).save(tmp_path / "image0.png")
    body = (header or "") + f'\n[battlemap]\nbbg = "{bbg}"\nfbx = "{bbg}.fbx"\n'
    if scene:
        body += 'scene_id = 5000\nscene_name = "MY_FIGHT"\n'
    (tmp_path / "battle.toml").write_text(body, encoding="utf-8")
    if donor_json is not None:
        (tmp_path / "scene").mkdir(exist_ok=True)
        (tmp_path / "scene" / "donor.json").write_text(donor_json, encoding="utf-8")
    return tmp_path / "battle.toml"


def test_the_donor_is_read_from_the_sidecar_then_the_header_comment_then_a_bak(tmp_path):
    a = tmp_path / "a"
    a.mkdir()
    _project(a, donor_json='{"donor": "EF_R007", "donor_id": 67, "src_bbg": "BBG_B013"}')
    assert cardart.donor_of(a) == {"donor": "EF_R007", "donor_id": 67, "src_bbg": "BBG_B013"}
    b = tmp_path / "b"
    b.mkdir()
    _project(b, header="# donor scene IC_R003 (id 81) into scene/")
    assert cardart.donor_of(b) == {"donor": "IC_R003", "donor_id": 81}
    c = tmp_path / "c"
    c.mkdir()
    _project(c)                                                         # a Workspace save dropped the comment...
    (c / "battle.toml.bak").write_text("# donor scene GV_E089C (id 300)\n", encoding="utf-8")   # ...into a .bak
    assert cardart.donor_of(c)["donor"] == "GV_E089C"
    d = tmp_path / "d"
    d.mkdir()
    _project(d)
    assert cardart.donor_of(d) is None


def test_a_project_card_draws_its_own_fbx_and_redraws_when_a_png_changes(tmp_path, cache):
    proj = tmp_path / "p"
    proj.mkdir()
    toml = _project(proj)
    png = cardart.build_project_card(toml, {})
    assert png and os.path.isfile(png) and cardart.cached_project_card(toml) == png
    px = Image.open(png)
    assert any(px.getpixel((x, y))[:3] == (200, 40, 40) for x in range(0, 360, 6) for y in range(0, 240, 6)), \
        "the project's OWN texture paints its card"
    Image.new("RGBA", (16, 16), (40, 200, 40, 255)).save(proj / "image0.png")
    os.utime(proj / "image0.png", ns=(1, 10 ** 18))                    # a repaint: a new mtime for sure
    assert cardart.cached_project_card(toml) is None, "a repaint is a new card"
    png2 = cardart.build_project_card(toml, {})
    assert png2 != png and not os.path.exists(png), "the stale card of the same project is pruned"


def test_a_project_without_its_geometry_has_no_card(tmp_path, cache):
    toml = _project(tmp_path)
    (tmp_path / "BBG_B013.fbx").unlink()
    assert cardart.project_card_path(toml) is None and cardart.build_project_card(toml, {}) is None


def test_the_card_service_never_memoizes_a_project_card(app, tmp_path, cache, monkeypatch):
    """A project card's name follows its inputs: the service must re-read the disk on every ask, or a
    re-export kept showing the old picture for the rest of the session."""
    import ff9mapkit.workspace.thumbs as T
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    svc = thumbs_mod.BattleCardService()
    toml = _project(tmp_path)
    member = f"proj:{toml}"
    first = cardart.build_project_card(toml, {})
    assert svc.cached(member) == first
    os.utime(tmp_path / "image0.png", ns=(1, 10 ** 18))
    assert svc.cached(member) is None, "the memo of the old card must not answer"
    built, geo = [], []
    monkeypatch.setattr(cardart, "build_project_card", lambda t, ctx: built.append(t) or "X")
    monkeypatch.setattr(T, "build_model_thumb", lambda name, ctx: geo.append(name))
    svc._build(member)
    svc._build("geo:GEO_MON_B3_001")
    assert built == [str(toml)] and geo == ["GEO_MON_B3_001"]


def test_the_new_card_kinds_are_workspace_only(app):
    from ff9mapkit.editor import battle_forms as bf
    from ff9mapkit.editor import forms
    by = {f.key: f for f in bf.BATTLEMAP_SPEC + bf.ENEMY_SPEC}
    assert by["bbg"].catalog == "battlebg" and by["repoint_scene"].catalog == "battlescene"
    assert by["model_scene"].catalog == "battlescene"
    assert not any(forms.tk_browsable(by[k]) for k in ("bbg", "repoint_scene", "model_scene")), \
        "the tk editor has no card picker: no Browse it cannot answer"
    assert forms.wants_id(by["repoint_scene"]) and not forms.wants_id(by["model_scene"])


def _doc(cards=None):
    return BattleDoc(pick_palette("dark"), run=lambda *a, **k: True, kit_root=".",
                     battle_cards=cards if cards is not None else _StubCards())


def test_the_map_node_previews_the_battle_this_file_builds(app, tmp_path, monkeypatch):
    from ff9mapkit.battle import locate
    monkeypatch.setattr(locate, "cached_map", lambda game=None: None)
    cards = _StubCards()
    doc = _doc(cards)
    toml = _project(tmp_path, donor_json='{"donor": "EF_R007", "donor_id": 67}', scene=True)
    assert doc.load(str(toml))
    assert f"proj:{toml}" in cards.requests, "the Map node asks for the project's own card"
    text = " ".join(lbl.text() for lbl in doc.host.findChildren(QLabel))
    assert "the scene you forked, EF_R007" in text
    png = tmp_path / "card.png"
    Image.new("RGBA", (36, 24), (1, 2, 3, 255)).save(png)
    cards.ready.emit(f"proj:{toml}", str(png))
    views = doc._live_views(f"proj:{toml}")
    assert views and views[0][0].pixmap() is not None and not views[0][0].pixmap().isNull()


def test_the_map_form_offers_card_pickers_and_answers_what_each_box_takes(app, tmp_path, monkeypatch):
    """THE CALL-SITE LAW: the Background slot / Repoint scene id rows grow a Browse… that opens the card picker;
    the id box gets the scene's encounter id, the name box the name."""
    from ff9mapkit.battle import locate
    from PySide6.QtWidgets import QPushButton
    monkeypatch.setattr(locate, "cached_map", lambda game=None: None)
    monkeypatch.setattr(battlecards, "BattleCardPicker", _Answer)
    doc = _doc()
    assert doc.load(str(_project(tmp_path)))
    names = {b.accessibleName() for b in doc.host.findChildren(QPushButton)}
    assert {"Browse Background slot", "Browse Repoint scene id"} <= names, names
    _Answer.picked = "EF_R007"
    assert doc._pick_form_catalog("battlescene", "", want_id=True) == str(_scenedb.SCENES["BSC_EF_R007"])
    assert doc._pick_form_catalog("battlescene", "") == "EF_R007"
    _Answer.made.clear()
    doc._pick_form_catalog("battlescene", str(_scenedb.SCENES["BSC_EF_R007"]), want_id=True)
    assert _Answer.made[-1].initial == "EF_R007", "an id box opens the picker on that scene"
    _Answer.picked = "BBG_B041"
    assert doc._pick_form_catalog("battlebg", "BBG_B013") == "BBG_B041"
    assert doc._pick_form_catalog("flag", "x") is None


def test_the_location_panel_names_the_forked_donor_not_the_minted_id(app, tmp_path, monkeypatch):
    """It looked up [battlemap] scene_id -- the MINTED id, fought nowhere -- so a fork never showed it."""
    from ff9mapkit.battle import locate
    asked = []
    monkeypatch.setattr(locate, "cached_map", lambda game=None: object())
    monkeypatch.setattr(locate, "scene_places", lambda sid, game=None: asked.append(sid) or
                        [{"arc_name": "Evil Forest", "fields": [250], "kinds": ["random"]}])
    monkeypatch.setattr(locate, "monster_names", lambda sid, game=None: ["Goblin", "Fang"])
    doc = _doc()
    toml = _project(tmp_path, donor_json='{"donor": "EF_R007", "donor_id": 67}', scene=True)
    doc.load(str(toml))
    assert asked == [67]
    text = " ".join(lbl.text() for lbl in doc.host.findChildren(QLabel))
    assert "EF_R007" in text and "Goblin, Fang" in text


def test_an_override_lists_every_real_battle_its_map_changes(app, tmp_path, monkeypatch):
    from ff9mapkit.battle import locate
    monkeypatch.setattr(locate, "cached_map", lambda game=None: None)
    doc = _doc()
    doc.load(str(_project(tmp_path)))                                   # bare BBG_B013 override, no scene
    text = " ".join(lbl.text() for lbl in doc.host.findChildren(QLabel))
    assert "Every real battle that loads this map" in text and "EF_R007" in text


def test_an_enemy_slot_shows_its_enemy_and_names_it(app, tmp_path, monkeypatch):
    cards = _StubCards()
    doc = _doc(cards)
    monkeypatch.setattr(battledoc, "donor_baseline", lambda raw, e: (0, [("HP", 120)]))
    monkeypatch.setattr(battledoc, "donor_enemy_model", lambda raw, mes, e: ("GEO_MON_B3_001", "Goblin"))
    toml = _project(tmp_path, scene=True)
    (tmp_path / "scene").mkdir(exist_ok=True)
    (tmp_path / "scene" / "dbfile0000.raw16.bytes").write_bytes(b"\0" * 8)
    toml.write_text(toml.read_text(encoding="utf-8") + "\n[[scene.enemy]]\nslot = 0\n", encoding="utf-8")
    from ff9mapkit.battle import locate
    monkeypatch.setattr(locate, "cached_map", lambda game=None: None)
    doc.load(str(toml))
    doc.nodes.setCurrentRow(2)                                          # Map, Formation, Enemy slot 0
    assert "geo:GEO_MON_B3_001" in cards.requests
    text = " ".join(lbl.text() for lbl in doc.host.findChildren(QLabel))
    assert "Goblin (enemy type 0)" in text


def test_the_fork_dialog_previews_what_its_boxes_name(app, monkeypatch):
    cards = _StubCards()
    doc = _doc(cards)
    seen = {}

    class _Look(QDialog):
        def exec(self):
            boxes = self.findChildren(QLineEdit)
            boxes[0].setText("bbg_b013")
            boxes[1].setText("EF_R007")
            seen["after"] = list(cards.requests)
            boxes[1].setText("NOT_A_SCENE")
            seen["labels"] = [lbl.text() for lbl in self.findChildren(QLabel) if lbl.text() == "—"]
            return QDialog.DialogCode.Rejected
    monkeypatch.setattr(battledoc, "QDialog", _Look)
    doc._fork_dialog()
    assert "bbg:BBG_B013" in seen["after"] and "scene:EF_R007" in seen["after"]
    assert seen["labels"], "a name the game lacks shows a dash"


# ======================================================== the field.toml encounter picker's scene card view ===
def test_the_encounter_picker_offers_the_scene_card_view_only_with_the_service(app):
    from ff9mapkit.workspace.forms_qt import CatalogPicker
    pal = pick_palette("dark")
    with_cards = CatalogPicker(None, ["encounter", "scene"], "", None, pal, want_id=True, battle_cards=_StubCards())
    assert with_cards.cards_btn is not None and with_cards.cards_btn.text() == "Card view…"
    without = CatalogPicker(None, ["encounter", "scene"], "", None, pal, want_id=True)
    assert without.cards_btn is None, "no service, no card view (it would show no art at all)"
    other = CatalogPicker(None, ["flag"], "", None, pal, battle_cards=_StubCards())
    assert other.cards_btn is None
    for d in (with_cards, without, other):
        d.reject()


def test_a_scene_card_pick_answers_the_encounter_box_with_the_id(app, monkeypatch):
    """[encounter] scene is a CATINT: its Browse wants the scene's encounter id back (forms.wants_id)."""
    from ff9mapkit.workspace.forms_qt import CatalogPicker
    monkeypatch.setattr(battlecards, "BattleCardPicker", _Answer)
    pal = pick_palette("dark")
    sid = _scenedb.SCENES["BSC_EF_R007"]
    _Answer.picked = "EF_R007"
    _Answer.made.clear()
    dlg = CatalogPicker(None, ["encounter", "scene"], str(sid), None, pal, want_id=True, battle_cards=_StubCards())
    dlg._open_scene_cards()
    assert _Answer.made[-1].initial == "EF_R007" and _Answer.made[-1].kind == "scene", "opens on the box's scene"
    assert dlg.result == str(sid)
    by_name = CatalogPicker(None, ["scene"], "BSC_EF_R007", None, pal, battle_cards=_StubCards())
    by_name._open_scene_cards()
    assert _Answer.made[-1].initial == "EF_R007" and by_name.result == "BSC_EF_R007"
    _Answer.picked = None
    cancelled = CatalogPicker(None, ["scene"], "", None, pal, want_id=True, battle_cards=_StubCards())
    cancelled._open_scene_cards()
    assert cancelled.result is None


# ================================================== the encounter form's card + the re-skin donor type ===
def test_a_box_value_names_its_scene_by_id_or_name():
    assert cardart.scene_of(67) == cardart.scene_of("67") == "EF_R007"
    assert cardart.scene_of("bsc_ef_r007") == cardart.scene_of(" EF_R007 ") == "EF_R007"
    for nothing in (None, "", "  ", 99999, "NO_SUCH", True):
        assert cardart.scene_of(nothing) is None, nothing


def test_a_scene_summary_says_who_and_where_or_its_background():
    assert cardart.scene_summary(_fake_map(), "EF_R007") == "EF_R007 · Goblin, Fang · fought in Evil Forest"
    assert cardart.scene_summary(None, "EF_R007") == "EF_R007 · background BBG_B013"


def test_a_scenes_types_are_indexed_with_their_models_and_names(monkeypatch):
    from ff9mapkit.battle import scene_codec
    mons = [SimpleNamespace(geo=152), SimpleNamespace(geo=-1), SimpleNamespace(geo=151)]
    monkeypatch.setattr(scene_codec, "parse_scene", lambda raw: SimpleNamespace(monsters=mons))
    assert cardart.scene_types(b"", ["Goblin", None, "Fang"]) == [
        (0, "GEO_MON_B3_001", "Goblin"), (1, None, None), (2, "GEO_MON_B3_002", "Fang")]
    assert cardart.type_names(_fake_map(), _scenedb.SCENES["BSC_AC_E031"]) == ["Zorn", "Thorn"]
    assert cardart.type_names(None, 67) == []


def test_the_scene_card_preview_follows_its_box(app):
    cards = _StubCards(warm={"scene:EF_R007": _png_file()})
    pv = battlecards.SceneCardPreview(pick_palette("dark"), cards, battle_map=_fake_map())
    pv.show_value("67")
    assert pv.art.isVisibleTo(pv) and pv.art.has_art(), "a warm card paints at once"
    assert "Goblin, Fang" in pv.caption.text() and "Evil Forest" in pv.caption.text()
    pv.show_value("BSC_AC_E031")
    assert cards.requests[-1] == "scene:AC_E031" and pv.art.text() == "Drawing the card…"
    cards.ready.emit("scene:EF_R007", _png_file())                   # a stale card lands: ignored
    assert not pv.art.has_art()
    cards.ready.emit("scene:AC_E031", _png_file())
    assert pv.art.has_art()
    pv.show_value("")
    assert not pv.art.isVisibleTo(pv) and "no random battles" in pv.caption.text()
    pv.show_value("12345")
    assert not pv.art.isVisibleTo(pv) and "not a battle scene" in pv.caption.text()


def test_the_scene_card_fits_a_narrow_column(app):
    """The Editor page's form column is narrow: the card must not put a width floor under the form."""
    pv = battlecards.SceneCardPreview(pick_palette("dark"), _StubCards(), battle_map=None)
    ch = pv.fontMetrics().averageCharWidth()
    assert pv.minimumSizeHint().width() <= ch * 20, "a fixed-width card would scroll the whole form sideways"
    assert pv.art.heightForWidth(300) == 200 and pv.art.heightForWidth(10 ** 4) == ch * 52 * 2 // 3


def _png_file(_cache=[]):
    if not _cache:
        import tempfile
        path = os.path.join(tempfile.mkdtemp(prefix="ff9cards-"), "card.png")
        Image.new("RGBA", (36, 24), (0, 200, 0, 255)).save(path)
        _cache.append(path)
    return _cache[0]


def _types_picker(read, cards=None, **kw):
    return battlecards.EnemyTypePicker(None, pick_palette("dark"), cards or _StubCards(), "IC_R003", read,
                                       spawn=lambda work: work(), **kw)


def test_the_type_picker_shows_the_donor_scenes_enemies_and_answers_a_type(app):
    cards = _StubCards(warm={"geo:GEO_MON_B3_002": _png_file()})
    rows = [(0, "GEO_MON_B3_001", "Flan"), (1, "GEO_MON_B3_002", "Cave Imp")]
    dlg = _types_picker(lambda scene: rows if scene == "IC_R003" else [], cards, initial=1)
    QApplication.processEvents()
    assert [dlg.grid.item(i).text() for i in range(dlg.grid.count())] == ["Flan\ntype 0", "Cave Imp\ntype 1"]
    assert dlg.grid.currentRow() == 1 and dlg.use_btn.isEnabled(), "opens on the box's type"
    assert not dlg.grid.item(1).icon().isNull() and dlg.grid.item(0).icon().isNull()
    cards.ready.emit("geo:GEO_MON_B3_001", _png_file())
    assert not dlg.grid.item(0).icon().isNull(), "a picture that lands later fills its tile"
    dlg.grid.setCurrentRow(0)
    dlg._ok()
    assert dlg.result == 0


def test_the_type_picker_says_why_when_the_scene_cannot_be_read(app):
    def boom(scene):
        raise ValueError("no battle scene 'IC_R003' in this install")
    dlg = _types_picker(boom)
    QApplication.processEvents()
    assert dlg.grid.count() == 0 and "Couldn't read IC_R003" in dlg.note.text()


class _TypeAnswer(QDialog):
    picked, made = None, []

    def __init__(self, parent, palette, cards, scene, read, *, initial=None):
        super().__init__(parent)
        self.scene, self.read, self.initial, self.result = scene, read, initial, None
        _TypeAnswer.made.append(self)

    def exec(self):
        self.result = _TypeAnswer.picked
        return QDialog.DialogCode.Accepted


def _enemy_form(doc, scene_text):
    from ff9mapkit.editor import battle_forms
    from ff9mapkit.workspace.forms_qt import build_form
    from ff9mapkit.editor import forms
    spec = battle_forms.ENEMY_SPEC
    form, getters = build_form(spec, forms.entity_to_values(spec, {"slot": 0, "model_scene": scene_text}),
                               pick_palette("dark"))
    doc._ctx = {"kind": "enemy", "idx": 0, "spec": spec, "getters": getters}
    return form, getters


def test_re_skin_donor_type_browses_the_donor_scenes_enemies(app, monkeypatch):
    monkeypatch.setattr(battlecards, "EnemyTypePicker", _TypeAnswer)
    doc = BattleDoc(pick_palette("dark"), run=lambda *a, **k: True, kit_root=".")
    _form, getters = _enemy_form(doc, "ic_r003")
    _TypeAnswer.made.clear()
    _TypeAnswer.picked = 1
    assert doc._pick_form_catalog("battletype", "0") == "1"
    made = _TypeAnswer.made[-1]
    assert made.scene == "IC_R003" and made.initial == 0 and made.read == doc._read_donor_types
    _TypeAnswer.picked = None
    assert doc._pick_form_catalog("battletype", "") is None, "a cancel changes nothing"


def test_re_skin_donor_type_with_no_donor_scene_picks_the_scene_first(app, monkeypatch):
    monkeypatch.setattr(battlecards, "EnemyTypePicker", _TypeAnswer)
    monkeypatch.setattr(battlecards, "BattleCardPicker", _Answer)
    doc = BattleDoc(pick_palette("dark"), run=lambda *a, **k: True, kit_root=".")
    _form, getters = _enemy_form(doc, "")
    _Answer.picked, _TypeAnswer.picked = "AC_E031", 0
    assert doc._pick_form_catalog("battletype", "") == "0"
    assert getters["model_scene"]() == "AC_E031", "the picked donor scene fills its own box"
    assert _TypeAnswer.made[-1].scene == "AC_E031"
    _Answer.picked = None
    _form, getters = _enemy_form(doc, "")
    n = len(_TypeAnswer.made)
    assert doc._pick_form_catalog("battletype", "") is None and len(_TypeAnswer.made) == n


def test_re_skin_donor_type_is_a_workspace_only_picker():
    from ff9mapkit.editor import battle_forms, forms
    field = next(f for f in battle_forms.ENEMY_SPEC if f.key == "model_type")
    assert field.catalog == "battletype" and "battletype" in forms.GUI_ONLY_CATALOGS


def test_the_encounter_form_shows_its_fight(app, tmp_path, monkeypatch):
    """THE CALL-SITE LAW: the shell mounts the card under the [encounter] form, and it follows the box."""
    from ff9mapkit import prefs
    from ff9mapkit.battle import locate
    from ff9mapkit.workspace import shell
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    monkeypatch.setattr(locate, "cached_map", lambda game=None: _fake_map())
    win = shell.Workspace(pick_palette("dark"))
    p = tmp_path / "X.field.toml"
    p.write_text('[field]\nid = 30999\nname = "X"\narea = 11\nsource_field = 351\n\n'
                 '[encounter]\nscene = 67\nfreq = 64\n', encoding="utf-8")
    assert win.open_field(p)
    win._open_editor("X", "object", "encounter")
    from ff9mapkit.workspace.battlecards import SceneCardPreview
    pv = win.doc_host.findChild(SceneCardPreview, "encounterCard")
    assert pv is not None, "no fight card under the encounter form"
    assert "Goblin, Fang" in pv.caption.text()
    win._save_ctx["getters"]["scene"].__self__.setText("BSC_AC_E031")
    assert "Zorn, Thorn" in pv.caption.text()
    win._open_editor("X", "object", "field")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)   # the old page's widgets, freed
    assert win.doc_host.findChild(SceneCardPreview, "encounterCard") is None, "only under the encounter form"
    win.hide()
