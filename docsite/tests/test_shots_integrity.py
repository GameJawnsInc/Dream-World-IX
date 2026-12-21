"""The shot pipeline's Qt-free gates: manifest <-> committed assets <-> the pages that embed them.

Rendering itself is Windows+native-Qt (gui_snap's law) and runs locally via `py docsite/shots.py
--check`; THESE tests are the half CI can always run -- and they FAIL when assets are missing,
never skip (the worktree-skip trap: a green run that verified nothing).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import shots as S  # noqa: E402

ASSETS = S.ASSETS
PAIR = list(S.THEME_PAIR.values())


@pytest.fixture(scope="module")
def manifest():
    return S.load_manifest()


def test_manifest_is_not_empty(manifest):
    assert manifest, "shots.toml declares no figures"


def test_every_shot_has_both_theme_assets_and_sidecars(manifest):
    for name, shot in manifest.items():
        for theme in shot.get("themes", PAIR):
            png = ASSETS / f"{name}_{theme}.png"
            sidecar = png.with_suffix(".json")
            assert png.is_file(), f"{png.name} missing -- run: py docsite/shots.py {name}"
            assert sidecar.is_file(), f"{sidecar.name} missing"


def test_sidecar_schema_and_rect_containment(manifest):
    for name, shot in manifest.items():
        for theme in shot.get("themes", PAIR):
            meta = json.loads((ASSETS / f"{name}_{theme}.json").read_text(encoding="utf-8"))
            for key in ("shot", "surface", "theme", "size", "kit_version", "annotations"):
                assert key in meta, f"{name}_{theme}: sidecar lost its {key!r}"
            w, h = meta["size"]
            assert w > 100 and h > 100
            for a in meta["annotations"]:
                x, y, rw, rh = a["rect"]
                assert 0 <= x and 0 <= y and x + rw <= w and y + rh <= h, \
                    f"{name}_{theme}: annotation {a['widget']} escapes the image"


def test_every_used_by_page_embeds_the_figure(manifest):
    repo = HERE.parent.parent
    for name, shot in manifest.items():
        for rel in shot.get("used_by", []):
            page = repo / rel
            assert page.is_file(), f"{name}: used_by names a missing page {rel}"
            assert f"docsite/assets/shots/{name}_mist.png" in page.read_text(encoding="utf-8"), \
                f"{rel} no longer embeds {name} -- update shots.toml's used_by or the page"


def test_no_orphan_assets(manifest):
    owned = {f"{name}_{theme}" for name, shot in manifest.items()
             for theme in shot.get("themes", PAIR)}
    for f in ASSETS.glob("*.png"):
        assert f.stem in owned, f"{f.name} is committed but no shot in shots.toml owns it"
    for f in ASSETS.glob("*.json"):
        assert f.stem in owned, f"{f.name} is committed but no shot in shots.toml owns it"


def test_provenance_allowlist_has_teeth(tmp_path):
    bad = tmp_path / "shots.toml"
    bad.write_text('[shot.sneaky]\nsurface = "map:art"\n', encoding="utf-8")
    with pytest.raises(SystemExit):
        S.load_manifest(bad)


def test_annotations_refused_on_blackbox_surfaces(tmp_path):
    bad = tmp_path / "shots.toml"
    bad.write_text('[shot.x]\nsurface = "form:npc"\n'
                   'annotate = [ { widget = "a.b", label = "1" } ]\n', encoding="utf-8")
    with pytest.raises(SystemExit):
        S.load_manifest(bad)


def _circled(text: str) -> set[int]:
    return {ord(c) - 0x245F for c in text if "\u2460" <= c <= "\u2473"}


def test_the_stamps_are_in_the_committed_pixels(manifest):
    """GitHub shows the bare PNG: a callout that lives only in the sidecar is a number the reader
    cannot find. Look for the disc's ink just inside its rim, clear of the digit."""
    from PIL import Image, ImageColor
    seen = 0
    for name, shot in manifest.items():
        for theme in shot.get("themes", PAIR):
            meta = json.loads((ASSETS / f"{name}_{theme}.json").read_text(encoding="utf-8"))
            assert [a["label"] for a in meta["annotations"]] == \
                [a["label"] for a in shot.get("annotate", [])], \
                f"{name}_{theme}: the sidecar is older than shots.toml -- run: py docsite/shots.py {name}"
            if not meta["annotations"]:
                continue
            want = ImageColor.getrgb(S.STAMP_INK[theme][0])
            with Image.open(ASSETS / f"{name}_{theme}.png") as im:
                im = im.convert("RGB")
                assert list(im.size) == meta["size"]
                for a in meta["annotations"]:
                    cx, cy = S.stamp_center(a, meta["size"])
                    d = S.STAMP_R - 3
                    for at in ((cx - d, cy), (cx + d, cy), (cx, cy - d), (cx, cy + d)):
                        assert im.getpixel(at) == want, \
                            f"{name}_{theme}.png has no stamp {a['label']} at {at}"
                    seen += 1
    assert seen, "no annotated figure left: this test checks nothing"


def test_every_circled_number_on_a_page_is_stamped_on_a_figure_above_it():
    """A page's circled numbers must exist on its nearest figure above, and the figure's caption
    must name exactly the numbers it carries."""
    import re
    checked = 0
    docs = HERE.parent.parent / "ff9mapkit" / "docs"
    for page in sorted(docs.rglob("*.md")):
        stamps = None
        for no, line in enumerate(page.read_text(encoding="utf-8").splitlines(), 1):
            fig = re.search(r"!\[(.*?)\]\([^)]*docsite/assets/shots/([\w-]+_\w+)\.png\)", line)
            if fig:
                meta = json.loads((ASSETS / f"{fig[2]}.json").read_text(encoding="utf-8"))
                stamps = {int(a["label"]) for a in meta["annotations"]}
                assert _circled(fig[1]) == stamps, \
                    f"{page.name}:{no}: the caption names {_circled(fig[1])}, the picture has {stamps}"
                continue
            nums = _circled(line)
            if nums:
                checked += 1
                assert stamps and nums <= stamps, \
                    f"{page.name}:{no}: cites {nums}, the figure above it has {stamps}"
    assert checked, "no page cites a numbered callout: this test checks nothing"


def test_a_right_corner_stamp_and_the_image_edge():
    size = [200, 100]
    note = {"rect": [50, 50, 60, 20]}
    assert S.stamp_center(note, size)[0] < 50 < 110 < S.stamp_center({**note, "corner": "right"}, size)[0]
    x, y = S.stamp_center({"rect": [0, 0, 10, 10]}, size)
    assert x > S.STAMP_R and y > S.STAMP_R


def test_an_annotation_needs_its_number(tmp_path):
    bad = tmp_path / "shots.toml"
    bad.write_text('[shot.x]\nsurface = "tab:import"\n'
                   'annotate = [ { widget = "a.b" } ]\n', encoding="utf-8")
    with pytest.raises(SystemExit):
        S.load_manifest(bad)


def test_a_caption_is_escaped_once():
    import build as B
    errors: list[str] = []
    html, used = B.upgrade_shot_figures(
        '<img alt="Build &amp; Deploy" src="docsite/assets/shots/build-deploy_mist.png" />',
        "x.md", ASSETS, errors)
    assert used == ["build-deploy"] and not errors
    assert "<figcaption>Build &amp; Deploy " in html
