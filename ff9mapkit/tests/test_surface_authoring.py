"""Authoring ``[[surface]]`` rows (walkmesh footstep surfaces and door strips) from the GUI.

The format landed with the build (``build._apply_surfaces``, fenced in ``test_walkmesh_attrs.py``);
this file owns the two editors' half:

  * the form vocabulary -- ``forms.SURFACE_SPEC``, the ENUM and POLYZONE kinds, the row summary --
    and its round trip, fenced against the BUILD's own tables (never a copy that can drift);
  * THE PICK IS ONE OWNER: the triangles Place paints for a row are ``build.surface_picks`` over the
    render-frame mesh, and they are exactly the triangles the build marks -- proven on a real
    composed room, against the bytes ``resolve_walkmesh`` ships;
  * a [[surface]] row the build would refuse never costs the author the whole Place room;
  * Place's Surface kind: a drawn zone lands one row, its triangles fill in, a floor-only row keeps
    a label and a menu, and a field with no walkmesh of its own refuses the kind with the reason;
  * the Workspace tree: the list, its label, its LOUDLY invalid default, its badge.

Behaviour + data only -- no geometry or font claim -- so offscreen is sound here (the pixels are
checked by snapping the real surface with tools/gui_snap.py).
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit import build as B                          # noqa: E402
from ff9mapkit.editor import forms, model                 # noqa: E402


# ------------------------------------------------------------------------------- the form vocabulary
def test_the_words_are_the_builds_own():
    """The form spells the build's tables (to stay free of its import chain); this is the fence."""
    assert set(forms.SURFACE_FOOTSTEPS) == set(B.SURFACE_FOOTSTEP)
    assert set(forms.SURFACE_BLOCKS) == set(B.SURFACE_BLOCKS)
    spec = {f.key: f for f in forms.SURFACE_SPEC}
    assert spec["footstep"].choices == forms.SURFACE_FOOTSTEPS
    assert spec["blocks"].choices == forms.SURFACE_BLOCKS
    # every key the form writes is one the build reads (the shape check names exactly these)
    assert set(spec) == {"footstep", "blocks", "floor", "zone"}
    assert forms.SECTION_HELP.get("surface")


@pytest.mark.parametrize("row", [
    {"footstep": "alt", "zone": [[-300, -900], [300, -900], [300, -1500], [-300, -1500]]},
    {"floor": "doorway", "blocks": "player"},
    {"floor": 1, "footstep": "normal", "blocks": "none"},
    {"blocks": "both", "zone": [[0, 0], [10.5, 0], [10, 10]]},        # a triangle, with a decimal
    {"footstep": "alt", "zone": [[0, 0], [100, 0], [150, 50], [100, 100], [0, 100], [-50, 50]]},
    {},                                                                # the empty (refused) row
])
def test_a_surface_row_round_trips_through_the_form(row):
    assert forms.build_entity(forms.SURFACE_SPEC, forms.entity_to_values(forms.SURFACE_SPEC, row)) == row


def test_enum_omits_a_blank_and_refuses_a_word_the_build_does_not_take():
    assert forms.parse_enum("", ("alt", "normal")) is None
    assert forms.parse_enum(" alt ", ("alt", "normal")) == "alt"
    with pytest.raises(ValueError, match="alt, normal"):
        forms.parse_enum("Alt", ("alt", "normal"))          # exactly as the build spells it
    with pytest.raises(ValueError):
        forms.build_entity(forms.SURFACE_SPEC, {"blocks": "door"})


def test_a_surface_zone_takes_three_or_more_points_unlike_a_trigger_quad():
    assert forms.parse_polyzone("0 0; 100 0; 50 80") == [[0, 0], [100, 0], [50, 80]]
    assert forms.parse_polyzone("") is None
    with pytest.raises(ValueError, match="3 or more"):
        forms.parse_polyzone("0 0; 100 0")
    with pytest.raises(ValueError):
        forms.parse_polyzone("0 0; 100 x; 50 80")
    with pytest.raises(ValueError):                          # the gateway quad's rule is unchanged
        forms.parse_zone("0 0; 100 0; 50 80")
    # the form never rounds an authored decimal it then writes back
    assert forms.format_polyzone([[0, 0], [10.5, -3.25], [7, 7]]) == "0 0; 10.5 -3.25; 7 7"


def test_the_row_summary_says_what_it_does_and_where():
    assert forms.surface_summary({"footstep": "alt", "zone": [[0, 0]] * 4}) == "alt footstep · zone (4 pts)"
    assert forms.surface_summary({"floor": "doorway", "blocks": "player"}) == "door strip · floor 'doorway'"
    assert forms.surface_summary({"floor": 0, "footstep": "alt", "blocks": "npc"}) == \
        "alt footstep + closed to NPCs · floor 0"
    assert forms.surface_summary({}) == "sets nothing · every triangle"
    assert "'Alt'" in forms.surface_what({"footstep": "Alt"})   # an unknown word shows as written


def test_the_serializer_keeps_rows_in_order_beside_the_walkmesh():
    import tomllib
    rows = [{}, {"footstep": "alt", "zone": [[0, 0], [10.5, 0], [10, 10]]}, {"floor": "x", "blocks": "player"}]
    text = model.dumps({"field": {"id": 30000}, "npc": [{"name": "a"}], "walkmesh": {"quad": [[0, 0]] * 4},
                       "surface": rows})
    assert tomllib.loads(text)["surface"] == rows          # rows apply in FILE ORDER: never reordered
    assert text.index("[walkmesh]") < text.index("[[surface]]") < text.index("[[npc]]")


# ------------------------------------------------------------------------------ the build's judges
def test_the_home_problem_is_the_validators_own():
    assert B.surface_home_problem({"field": {"borrow_bg": "x"}})
    assert B.surface_home_problem({"walkmesh": {"bgi": "walkmesh.bgi"}}) == B._SURFACE_ON_BGI
    assert B.surface_home_problem({"walkmesh": {"obj": "walkmesh.obj"}}) is None
    problems = []
    B._validate_surfaces(B.FieldProject({"walkmesh": {"bgi": "w.bgi"}, "surface": [{"footstep": "alt"}]},
                                        Path(".")), problems)
    assert B._SURFACE_ON_BGI in problems


def test_an_alt_footstep_is_inaudible_on_the_template_pair_only():
    assert B.alt_footstep_inaudible({}) == 912                      # the template plays 912 on both
    assert B.alt_footstep_inaudible({"player": {"footstep_alt": 907}}) is None
    assert B.alt_footstep_inaudible({"player": {"footstep": 907, "footstep_alt": 907}}) == 907
    assert B.alt_footstep_inaudible({"verbatim_eb": {"donor": 351}}) is None   # the donor's own player
    assert B.alt_footstep_inaudible({"player_func": [{}]}) is None


def _compose_room(tmp_path):
    from ff9mapkit import floorplan as FP
    plan = {"name": "D", "mod_folder": "FF9CustomMap", "id_base": 30700, "entry": "A",
            "rooms": [{"name": "A", "poly": [[0, 0], [2400, 0], [2400, 1800], [0, 1800]]}], "doors": []}
    FP.compose_and_emit(plan, tmp_path, log=None)
    return next((tmp_path / "A").glob("*.field.toml"))


# The composed room's own floor (x -1200..1200, z -1843..-43) as TWO named floors of two quads each,
# the composer's winding -- so a floor = "name" row and a zone cutting across both can be proven.
_TWO_FLOORS = """o ground
v -1200 0 -1843
v 0 0 -1843
v 0 0 -943
v -1200 0 -943
v 0 0 -43
v -1200 0 -43
f 4 1 2
f 2 3 4
f 6 4 3
f 3 5 6
o dais
v 0 0 -1843
v 1200 0 -1843
v 1200 0 -943
v 0 0 -943
v 1200 0 -43
v 0 0 -43
f 10 7 8
f 8 9 10
f 12 10 9
f 9 11 12
"""


def test_the_painted_triangles_are_the_ones_the_build_marks(tmp_path):
    """★ ONE PICK. Place paints ``build.surface_picks`` over the RENDER-frame mesh (y flipped) of
    the room it loaded; the build marks through the same function over ``world_verts``. On a real
    composed room re-floored as two NAMED floors, with a zone that cuts across both and a row held
    to a floor by its name, the painted set is exactly the set whose attribute byte the shipped
    walkmesh carries."""
    from ff9mapkit.scene import bgi
    from ff9mapkit.workspace import placedoc as P
    toml = _compose_room(tmp_path)
    (toml.parent / "walkmesh.obj").write_text(_TWO_FLOORS, encoding="utf-8")
    surf = P.build_surface_from_project(toml)
    names = surf["floor_names"]
    assert names == ["ground", "dais"], "an .obj's floor names ride the bundle, in BUILT floor order"
    zone = [[-1100, -1800], [600, -1800], [600, -1000], [-1100, -1000]]
    rows = [{"footstep": "alt", "zone": zone}, {"floor": "dais", "blocks": "player"}]
    feed = P.surface_rows({"surface": rows}, surf["tris"], surf["floors"], names)
    assert len(feed[0]["picked"]) == 3 and "cuts through" in feed[0]["warn"]   # 2 ground + 1 dais
    assert len(feed[1]["picked"]) == 4
    with toml.open("a", encoding="utf-8") as fh:
        fh.write('\n[[surface]]\nfootstep = "alt"\nzone = %s\n\n[[surface]]\nfloor = "dais"\nblocks = "player"\n'
                 % (zone,))
    proj = B.FieldProject.load(str(toml))
    mesh = bgi.BgiWalkmesh.from_bytes(B.resolve_walkmesh(proj, B.resolve_camera(proj)))
    import ff9mapkit.imagefield as IF
    tris, _f = IF.mesh_world_tris(mesh)
    marked_alt = {tris[i] for i, t in enumerate(mesh.tris) if B.tri_attr(t.tri_flags) & B.TRI_ATTR_STEP2}
    marked_cpc = {tris[i] for i, t in enumerate(mesh.tris) if B.tri_attr(t.tri_flags) & B.TRI_ATTR_CPC}
    assert set(feed[0]["picked"]) == marked_alt
    assert set(feed[1]["picked"]) == marked_cpc


def test_a_refused_row_never_costs_the_author_the_room(tmp_path):
    """resolve_walkmesh APPLIES the rows and raises on one the build refuses -- and the Workspace's
    new row is empty on purpose (LOUDLY invalid). Place reads the geometry without them."""
    from ff9mapkit.workspace import placedoc as P
    toml = _compose_room(tmp_path)
    with toml.open("a", encoding="utf-8") as fh:
        fh.write('\n[[surface]]\n\n[[surface]]\nfloor = "no_such_floor"\nblocks = "player"\n')
    proj = B.FieldProject.load(str(toml))
    with pytest.raises(B.BuildError):
        B.resolve_walkmesh(proj, B.resolve_camera(proj))   # the build still refuses them
    surf = P.build_surface_from_project(toml)              # ...Place does not lose the room
    feed = P.surface_rows(proj.raw, surf["tris"], surf["floors"], surf["floor_names"])
    assert "sets nothing" in feed[0]["warn"] and not feed[0]["picked"]
    assert "names no floor" in feed[1]["warn"] and not feed[1]["picked"]


def test_row_problems_speak_the_builds_words_without_the_row_number():
    from ff9mapkit.workspace import placedoc as P
    assert P.surface_row_problems({}, {}) == [B._surface_problems({}, 0)[0].split(": ", 1)[1]]
    assert any("inaudible" in m and "912" in m for m in P.surface_row_problems({}, {"footstep": "alt"}))
    assert P.surface_row_problems({"player": {"footstep_alt": 907}}, {"footstep": "alt"}) == []
    assert P.surface_row_problems({"field": {"borrow_bg": "x"}}, {"blocks": "player"})


# ------------------------------------------------------------------------------- the Qt surfaces
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QComboBox      # noqa: E402

from ff9mapkit.editor.theme import pick_palette            # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _private_cache(tmp_path, monkeypatch):
    from ff9mapkit import provision
    monkeypatch.setattr(provision, "cache_dir", lambda: tmp_path / "_kit_cache")


@pytest.fixture(autouse=True)
def _drain(qt_drain):
    yield
    qt_drain()


def test_an_enum_field_is_a_fixed_combo_that_shows_a_word_it_refuses(app):
    from ff9mapkit.workspace import forms_qt
    w, getters = forms_qt.build_form(forms.SURFACE_SPEC,
                                     forms.entity_to_values(forms.SURFACE_SPEC, {"footstep": "Alt"}),
                                     pick_palette("dark"))
    combos = {c.accessibleName(): c for c in w.findChildren(QComboBox)}
    fs, bl = combos["Footstep"], combos["Closed to"]
    assert not fs.isEditable() and not bl.isEditable()
    assert [bl.itemData(i) for i in range(bl.count())] == ["", *forms.SURFACE_BLOCKS]
    assert fs.currentData() == "Alt" and getters["footstep"]() == "Alt"   # shown, never dropped
    assert w.validate() == 1                                              # ...and refused, out loud
    fs.setCurrentIndex(fs.findData("alt"))
    assert w.validate() == 0 and getters["footstep"]() == "alt" and getters["blocks"]() == ""
    assert forms.build_entity(forms.SURFACE_SPEC, forms_qt.read(getters)) == {"footstep": "alt"}


def _place(app, data, bundle, path="C:/somewhere/ROOM.field.toml", on_open=None):
    from ff9mapkit.workspace import placedoc as P
    calls = []
    d = P.PlaceDoc(pick_palette("dark"), on_edit=lambda m, lb: calls.append((m, lb)), on_open=on_open)
    d.resize(700, 640)
    d.show()
    d.show_field("ROOM", data, Path(path))
    if bundle["source"][0] == "project":              # keyed the way the doc spells its own file
        bundle = dict(bundle, source=d._source)
    d._bundles[(bundle["source"], 0)] = bundle
    d._apply_bundle(bundle, refit=True)
    d.tools.set_current("regions")
    QApplication.processEvents()
    return d, calls


def _flat(x0=-1000, x1=1000, z0=500, z1=2500):
    a, b, c, dd = (x0, 0.0, z0), (x1, 0.0, z0), (x1, 0.0, z1), (x0, 0.0, z1)
    return [(a, b, c), (a, c, dd)]


def _bundle(source=("project", "C:/somewhere/ROOM.field.toml"), tris=None, names=None):
    from ff9mapkit.scene import guide
    tris = tris if tris is not None else _flat() + _flat(x0=1000, x1=3000)
    return {"donor": None, "source": source, "cam_index": 0, "n_cams": 1,
            "cam": guide.make_camera(26.0, 3000.0, fov_x_deg=42.0), "png": None,
            "tris": tris, "floors": [0, 0, 1, 1][:len(tris)], "floor_names": names}


def test_a_drawn_surface_lands_one_row_and_paints_what_it_marks(app):
    data = {"field": {"id": 30000}, "player": {"footstep_alt": 907}}
    d, calls = _place(app, data, _bundle())
    assert d.rkind_btns["surface"].isEnabled()
    d.rkind_btns["surface"].setChecked(True)
    assert d.sf_marks.isVisible() and not d.gw_to.isVisible()        # its own cluster, alone
    d.sf_marks.setCurrentIndex(d.sf_marks.findData("blocks=player"))
    assert d.sf_marks.currentText() == "door strip"
    d._on_region_drawn([(-900.0, 600.0), (900.0, 600.0), (900.0, 2400.0), (-900.0, 2400.0)])
    assert data["surface"] == [{"blocks": "player",
                                "zone": [[-900, 600], [900, 600], [900, 2400], [-900, 2400]]}]
    assert len(calls) == 1 and "surface #1" in calls[0][1]
    (row,) = [r for r in d.canvas._regions if r["kind"] == "surface"]
    assert len(row["picked"]) == 2 and row["data_index"] == 0      # floor 0's two triangles, whole
    tags = [it.data(0) for it in d.canvas._scene.items()]
    assert tags.count("surfacetri") == 2 and "regionquad" in tags
    assert "regionspill" not in tags and "regiongap" not in tags   # no trigger law on a surface
    assert "2 triangles marked" in d.status.text()


def test_a_floor_only_row_keeps_a_label_and_its_menu_opens_the_form(app):
    opened = []
    data = {"field": {"id": 30000}, "player": {"footstep_alt": 907},
            "surface": [{"floor": "upper", "footstep": "alt"}]}
    d, _ = _place(app, data, _bundle(names=["lower", "upper"]), on_open=lambda m, k: opened.append((m, k)))
    (row,) = d.canvas._regions
    assert row["quad"] is None and len(row["picked"]) == 2 and row["warn"] is None
    tags = [it.data(0) for it in d.canvas._scene.items()]
    assert "regionlabel" in tags and "regionquad" not in tags and "regionpt" not in tags
    assert row["open"]
    d.canvas.region_opened.emit(row["i"])
    assert opened == [("ROOM", "surface:0")]


def test_a_field_with_no_walkmesh_of_its_own_refuses_the_kind(app):
    """A BG-borrow fork runs the donor's real walkmesh: the canvas is the donor's room, and no row
    can mark it. The radio says why; a drawn zone writes nothing; an existing row draws locked."""
    data = {"field": {"id": 30000, "borrow_bg": "FBG_N00_TSHP_MAP000_TS_MRT_0", "source_field": 351},
            "surface": [{"footstep": "alt", "zone": [[0, 600], [500, 600], [500, 900], [0, 900]]}]}
    d, calls = _place(app, data, _bundle(source=("real", 351)))
    assert not d.rkind_btns["surface"].isEnabled()
    assert "BG-borrow" in d.rkind_btns["surface"].toolTip()
    (row,) = [r for r in d.canvas._regions if r["kind"] == "surface"]
    assert row["locked"] and not row["picked"]
    d.rkind_btns["surface"].setChecked(True)                # (a late draw still asks the judge)
    d._on_region_drawn([(0.0, 600.0), (500.0, 600.0), (500.0, 900.0), (0.0, 900.0)])
    assert calls == [] and len(data["surface"]) == 1


def test_a_reshaped_or_deleted_surface_routes_by_row(app):
    data = {"field": {"id": 30000}, "player": {"footstep_alt": 907},
            "gateway": [{"name": "door0", "to": 4005, "zone": [[0, 500], [100, 500], [100, 600], [0, 600]]}],
            "surface": [{"footstep": "alt", "zone": [[-900, 600], [900, 600], [0, 2400]]}]}
    d, calls = _place(app, data, _bundle())
    i = next(r["i"] for r in d.canvas._regions if r["kind"] == "surface")
    d._on_region_changed(i, [(-800, 600), (800, 600), (0, 2000)])
    assert data["surface"][0]["zone"] == [[-800, 600], [800, 600], [0, 2000]]
    assert data["gateway"][0]["zone"][0] == [0, 500]
    assert calls[-1][1] == "reshape surface #1 zone"
    i = next(r["i"] for r in d.canvas._regions if r["kind"] == "surface")
    d._on_region_deleted(i)
    assert data["surface"] == [] and len(data["gateway"]) == 1
    assert calls[-1][1] == "delete surface #1"


def test_the_workspace_lists_surfaces_with_a_loudly_invalid_default(app, tmp_path, monkeypatch):
    from ff9mapkit import prefs
    from ff9mapkit.workspace import shell
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    assert shell._SECTION_SPEC["surface"] is forms.SURFACE_SPEC
    assert ("surface", "Surfaces") in shell._LISTS
    # THE DEFAULT-VALUE LAW: real, or loudly invalid -- an empty row is refused by the build's judge
    assert B._surface_problems(shell._LIST_DEFAULTS["surface"], 0)
    p = tmp_path / "X.field.toml"
    p.write_text('[field]\nid = 30000\nname = "X"\narea = 11\n\n[walkmesh]\n'
                 'quad = [[-1000, 500], [1000, 500], [1000, 2500], [-1000, 2500]]\n\n'
                 '[[surface]]\nfootstep = "alt"\nzone = [[0, 600], [500, 600], [500, 900]]\n',
                 encoding="utf-8")
    w = shell.Workspace(pick_palette("dark"))
    try:
        w.open_field(p)
        mi = w._member_items["X"]
        mi.setExpanded(True)
        grp = w._object_item("X", "surface", kind="group")
        assert grp is not None and grp.text(0).startswith("Surfaces (1)")
        assert grp.child(0).text(0) == "alt footstep · zone (3 pts)"
        # no footstep_alt: the template plays 912 on both -> the badge says the surface is inaudible
        probs = w._node_problems("surface", w._doc("X").data["surface"][0], "X")
        assert any("inaudible" in s for s in probs)
        w._add_list_item("X", "surface")
        assert w._doc("X").data["surface"][-1] == {}
        assert w._save_ctx["section"] == "surface" and w._save_ctx["spec"] is forms.SURFACE_SPEC
        assert any("sets nothing" in s for s in w._node_problems("surface", {}, "X"))
    finally:
        w.hide()
