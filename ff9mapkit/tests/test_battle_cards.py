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


def test_a_scene_card_stands_its_enemies_on_the_bottom_edge():
    bg = Image.new("RGBA", (cardart.CARD_W, cardart.CARD_H), (0, 0, 255, 255))
    foe = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    foe.paste((255, 0, 0, 255), (16, 8, 48, 56))
    card = cardart.compose_scene_card(bg, [foe, foe])
    # two 128px slots centred from x=52: the first foe's middle column, just above the 4px bottom margin
    assert card.getpixel((52 + 64, cardart.CARD_H - 6))[:3] == (255, 0, 0)
    assert card.getpixel((52 + 64, cardart.CARD_H - 4 - 128 - 2))[:3] == (0, 0, 255), "nothing above its slot"
    assert card.getpixel((4, 4))[:3] == (0, 0, 255), "the background shows behind"
    assert cardart.compose_scene_card(None, [None]) is None, "nothing to draw is a miss"
    alone = cardart.compose_scene_card(None, [foe])
    assert alone.getpixel((4, 4))[3] == 0, "no background: the enemies on a transparent card"


def test_the_enemies_are_every_formations_types_each_once(monkeypatch):
    """Evil Forest's first formation is a lone Goblin; the card says it brings a Fang too."""
    from ff9mapkit.battle import scene_codec
    put = lambda t: SimpleNamespace(type_no=t)
    pats = [SimpleNamespace(monster_count=1, puts=[put(0), put(1), put(1), put(0)]),
            SimpleNamespace(monster_count=3, puts=[put(0), put(1), put(9), put(0)])]
    mons = [SimpleNamespace(geo=152), SimpleNamespace(geo=151)]
    monkeypatch.setattr(scene_codec, "parse_scene", lambda raw: SimpleNamespace(patterns=pats, monsters=mons))
    assert cardart.scene_enemy_geos(b"") == ["GEO_MON_B3_001", "GEO_MON_B3_002"]
    assert cardart.scene_enemy_geos(b"", limit=1) == ["GEO_MON_B3_001"]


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


def test_a_scene_card_is_its_background_plus_its_enemies(cache, monkeypatch):
    bg = Image.new("RGBA", (cardart.CARD_W, cardart.CARD_H), (0, 128, 0, 255))
    bg_png = cache / "bg.png"
    cache.mkdir(parents=True)
    bg.save(bg_png)
    asked = []
    monkeypatch.setattr(cardart, "_env", lambda ctx: ctx.setdefault("raw16", {}))
    monkeypatch.setattr(cardart, "build_bbg_card", lambda bbg, ctx=None: asked.append(bbg) or str(bg_png))
    png = cardart.build_scene_card("EF_R007", {})
    assert asked == ["BBG_B013"] and png and os.path.isfile(png)
    assert Image.open(png).getpixel((4, 4))[:3] == (0, 128, 0)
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
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QPushButton, QWidget   # noqa: E402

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
    dlg = _picker("bbg", initial="BBG_B013")
    assert dlg.listw.count() == 1 and dlg.windowTitle() == "Pick a battle background"
    dlg._ok()
    assert dlg.result == "BBG_B013"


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
