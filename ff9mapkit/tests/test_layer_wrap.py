"""THE OPPOSITE-EDGE LINE: the kit warns (build + lint) when a ``[[layers]]`` PNG will draw a 1-px line down its edge.

The engine loads each layer's PNG as one texture with Unity's defaults, bilinear AND wrap mode REPEAT (Memoria's
``AssetManager.LoadTextureGeneric`` sets neither), so an edge texel blends with the OPPOSITE edge's. A front piece
the frame cuts (opaque along that edge) drew a 1-px line down its far side: proven in the game by the Hollowmere art
pass (``studies/village-cave-campaign/README.md``, *In the game*), whose cut now keeps a clear ring one game px wide.
The build ships an author's PNG verbatim, so the kit's guard is ``build._validate_layer_art``, which the build and
``lint`` both run: every authoring path (form editor, Blender, a paint program, image-to-field, an editable fork)
meets it.

Calibrated on real art before these tests were written: the twelve Hollowmere front pieces as they were before the
study's ring (git ``c9c5d162^``) all warn, on the edges the study saw in the game (the Root Stair's column: left; its
arch: top; Cliff Hollow's boulder: right; the Old Road's trees: bottom), and the same twelve with the ring are quiet;
of every ``[[layers]]`` PNG in the repo only Vivi's house's fence and birch pieces warned (the same cut, never
ringed; ringed since). In the game at 1920x1080 the fence's line was a 129-px dark column at its far edge, gone with
the ring (``studies/field-painting/vivi-house/README.md``); at 1280x720 that edge fell between pixel centres.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from ff9mapkit import build
from ff9mapkit.build import FieldProject, build_mod, lint_all

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
HOLLOWMERE = ROOT / "studies" / "village-cave-campaign"
ROCK = (40, 30, 20, 255)
CANVAS = (384, 448)

# Cliff Hollow's boulder, as the study cut it: a 71x80 piece at the frame's left edge, its PNG size x4.
BOULDER_POS, BOULDER_SIZE = [0, 252], [71, 80]


def _png(path, wh, box=None, ring=0):
    """An RGBA PNG: opaque rock inside ``box`` (texels; None = all of it), clear elsewhere, then a clear ring
    ``ring`` texels wide all round (the study's fix)."""
    im = Image.new("RGBA", tuple(wh), (0, 0, 0, 0))
    im.paste(ROCK, box or (0, 0, wh[0], wh[1]))
    w, h = wh
    if ring:
        for b in ((0, 0, w, ring), (0, h - ring, w, h), (0, 0, ring, h), (w - ring, 0, w, h)):
            im.paste((0, 0, 0, 0), b)
    im.save(path)
    return path


def _boulder(path, ring=0):
    """The frame cuts its LEFT edge (rock from texel column 0); its right edge ends over the floor (clear)."""
    return _png(path, (BOULDER_SIZE[0] * 4, BOULDER_SIZE[1] * 4), box=(0, 40, 200, 300), ring=ring)


class _Proj:
    """Just enough of a FieldProject for the layer-art validator."""

    def __init__(self, base, layers):
        self.base, self.raw = Path(base), {"layers": layers}

    def path(self, rel):
        return self.base / rel


def _warn(tmp_path, **layer):
    warnings = []
    build._validate_layer_art(_Proj(tmp_path, [layer]), CANVAS, warnings)
    return [w for w in warnings if "wrap mode REPEAT" in w]


# ---------------------------------------------------------------- the detector

def test_a_piece_the_frame_cuts_draws_its_line_down_the_far_edge(tmp_path):
    _boulder(tmp_path / "boulder.png")
    # rows 40-299 opaque at the left edge, clear at the right: 260 texel rows = 65 game px of the right edge
    assert build._layer_wrap_lines(tmp_path / "boulder.png", BOULDER_SIZE, BOULDER_POS, CANVAS) == [("right", 65, 4)]
    [w] = _warn(tmp_path, image="boulder.png", z=1300, position=BOULDER_POS, size=BOULDER_SIZE)
    assert "'boulder.png'" in w and "its right edge" in w and "left edge is opaque" in w
    assert "clear ring 1 game px (4 texels)" in w


def test_the_studys_clear_ring_silences_it(tmp_path):
    _boulder(tmp_path / "boulder.png", ring=4)
    assert build._layer_wrap_lines(tmp_path / "boulder.png", BOULDER_SIZE, BOULDER_POS, CANVAS) == []
    assert _warn(tmp_path, image="boulder.png", z=1300, position=BOULDER_POS, size=BOULDER_SIZE) == []


def test_a_ring_one_texel_short_of_a_game_px_still_warns(tmp_path):
    # the ring is ONE GAME PX of the png (4 texels at size x4), the width the study proved in the game
    _boulder(tmp_path / "boulder.png", ring=3)
    assert [e for e, _n, _r in build._layer_wrap_lines(tmp_path / "boulder.png", BOULDER_SIZE, BOULDER_POS,
                                                       CANVAS)] == ["right"]


def test_the_ring_scales_with_the_png(tmp_path):
    # a piece painted at size x1: one game px is one texel, so a 1-texel ring is enough
    _png(tmp_path / "small.png", BOULDER_SIZE, box=(0, 10, 50, 75), ring=1)
    assert build._layer_wrap_lines(tmp_path / "small.png", BOULDER_SIZE, BOULDER_POS, CANVAS) == []
    _png(tmp_path / "small.png", BOULDER_SIZE, box=(0, 10, 50, 75))
    assert build._layer_wrap_lines(tmp_path / "small.png", BOULDER_SIZE, BOULDER_POS, CANVAS) == [("right", 65, 1)]


def test_every_edge_with_a_line_is_named(tmp_path):
    # Vivi's birch: the frame cuts its left AND top edges, so lines run down its right and along its bottom
    _png(tmp_path / "birch.png", (264, 376), box=(0, 0, 150, 300))
    found = build._layer_wrap_lines(tmp_path / "birch.png", (66, 94), (0, 0), CANVAS)
    assert sorted(e for e, _n, _r in found) == ["bottom", "right"]
    [w] = _warn(tmp_path, image="birch.png", z=1300, position=[0, 0], size=[66, 94])
    assert "its right edge" in w and "its bottom edge" in w


def test_a_plate_opaque_all_round_is_quiet(tmp_path):
    # opaque against opaque blends two colours at the frame -- not the line over the floor
    _png(tmp_path / "plate.png", (CANVAS[0] * 4, CANVAS[1] * 4))
    assert _warn(tmp_path, image="plate.png", z=4000) == []


def test_a_line_on_the_canvas_border_is_quiet(tmp_path):
    # a full-canvas back layer: sky along the top, clear below (the floor layer is drawn over it). Its line would
    # draw along the canvas's bottom border -- the frame's edge -- so it is not reported.
    _png(tmp_path / "back.png", (CANVAS[0] * 4, CANVAS[1] * 4), box=(0, 0, CANVAS[0] * 4, 600))
    assert _warn(tmp_path, image="back.png", z=4000) == []
    # the same art as a piece whose bottom edge is inside the picture: reported
    assert [e for e, _n, _r in build._layer_wrap_lines(tmp_path / "back.png", CANVAS, (0, -100), CANVAS)] == [
        "bottom"]


def test_a_piece_off_the_canvas_is_judged_by_the_edge_inside_it(tmp_path):
    # hanging 10 px off the left of the canvas: the left edge is out of the picture, the right one in it
    _boulder(tmp_path / "boulder.png")
    assert [e for e, _n, _r in build._layer_wrap_lines(tmp_path / "boulder.png", BOULDER_SIZE, [-10, 252],
                                                       CANVAS)] == ["right"]


def test_a_light_layer_is_not_judged(tmp_path):
    # a blend-shader layer carries its light in the RGB, not the alpha: not this check's business
    _boulder(tmp_path / "glow.png")
    assert _warn(tmp_path, image="glow.png", z=1300, position=BOULDER_POS, size=BOULDER_SIZE,
                 shader="PSX/FieldMap_Abr_1") == []


def test_an_unreadable_image_never_crashes_the_check(tmp_path):
    (tmp_path / "broken.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 8 + b"IHDR" + b"\0\0\1\0\0\0\1\0")
    assert build._layer_wrap_lines(tmp_path / "broken.png", (64, 64), (8, 8), CANVAS) == []
    assert _warn(tmp_path, image="broken.png", z=1300, position=[8, 8], size=[64, 64]) == []


# ---------------------------------------------------------------- what ships today stays quiet

def _layers_tomls(root):
    import tomllib
    for t in sorted(list(root.rglob("*.field.toml")) + list(root.rglob("*.scene.toml"))):
        raw = tomllib.loads(t.read_text(encoding="utf-8"))
        if raw.get("layers"):
            yield t, raw


def test_the_bundled_examples_layers_are_quiet():
    # the byte-exact golden examples: their layers are full-canvas, so no line can land inside the picture
    checked = 0
    for t, raw in _layers_tomls(EXAMPLES):
        warnings = []
        build._validate_layer_art(_Proj(t.parent, raw["layers"]), (raw.get("camera") or {}).get("range", CANVAS),
                                  warnings)
        assert not [w for w in warnings if "wrap mode REPEAT" in w], t
        checked += 1
    assert checked >= 5


@pytest.mark.skipif(not HOLLOWMERE.is_dir(), reason="the Hollowmere study is not in this checkout")
def test_the_hollowmere_pieces_with_their_ring_are_quiet():
    # the art the study proved clean in the game (frames before and after at the same spots)
    pieces = 0
    for t, raw in _layers_tomls(HOLLOWMERE):
        warnings = []
        build._validate_layer_art(_Proj(t.parent, raw["layers"]), (raw.get("camera") or {}).get("range", CANVAS),
                                  warnings)
        assert not [w for w in warnings if "wrap mode REPEAT" in w], t
        pieces += sum(1 for ly in raw["layers"] if "front_" in ly["image"])
    assert pieces >= 30


# ---------------------------------------------------------------- lint and the build both say it

ROOM = """\
[field]
id = 30999
name = "WRAPROOM"
area = 11

[camera]
pitch = 45

[walkmesh]
quad = [[-1200, -100], [1200, -100], [1200, -1400], [-1200, -1400]]

[player]
spawn = [0, -700]

[[layers]]
image = "plate.png"
z = 4000

[[layers]]
image = "boulder.png"
position = [0, 252]
size = [71, 80]
z = 1300
"""


def _room(where, ring):
    where.mkdir()
    _png(where / "plate.png", (CANVAS[0] * 4, CANVAS[1] * 4))
    _boulder(where / "boulder.png", ring=ring)
    (where / "wrap.field.toml").write_text(ROOM, encoding="utf-8")
    return FieldProject.load(where / "wrap.field.toml")


def test_lint_reports_the_line_and_is_clean_with_the_ring(tmp_path):
    bad = lint_all(_room(tmp_path / "bad", ring=0))
    assert [w for w in bad.placement if "'boulder.png'" in w and "its right edge" in w]
    assert not bad.ok
    good = lint_all(_room(tmp_path / "good", ring=4))
    assert good.ok, good.warnings                      # the same room, ringed: nothing else to say


def test_the_build_warns_and_ships_the_art_verbatim(tmp_path):
    # the build never rewrites an author's art: it says what will happen, and ships the PNG byte for byte
    proj = _room(tmp_path / "room", ring=0)
    out = build_mod([proj], tmp_path / "mod")          # needs extracted templates (conftest skips without)
    assert [w for w in out["warnings"] if "'boulder.png'" in w and "wrap mode REPEAT" in w]
    shipped = list((tmp_path / "mod").rglob("boulder.png"))
    assert len(shipped) == 1
    assert shipped[0].read_bytes() == (tmp_path / "room" / "boulder.png").read_bytes()
