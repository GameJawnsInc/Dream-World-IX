"""The author's-pass acceptance board (`author_pass_gates.py`), and proof that it can fail.

The board needs the install: it re-exports Ramuh's art, stamps it, and rebuilds the cast container
by both routes.  Without an install it skips.  The gate table itself is checked on a forged
measurement with no install at all, because a board that cannot say FAIL is not a board.
"""
from __future__ import annotations

import hashlib
import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import author_pass_gates as G                                    # noqa: E402


def _has_install() -> bool:
    try:
        from ff9mapkit import config
        return bool(config.find_game_path(None))
    except Exception:
        return False


needs_install = pytest.mark.skipif(not _has_install(), reason="no FF9 install resolvable")

#: a measurement every gate passes -- the numbers of the record, typed once
GOOD = {
    "stock": G.STOCK_SHA, "recolour": G.RECOLOUR_SHA, "reskin": G.RESKIN_SHA, "reskin_ok": True,
    "reskin_failing": [], "alone": G.CAMERA_ALONE_SHA, "riding": G.CAST_SHA,
    "composed": G.CAST_SHA, "declined": G.CAMERA_ALONE_SHA, "composed_flag": True,
    "riding_flag": False, "composed_guard_sha": G.STOCK_SHA, "composed_pin": G.STOCK_SHA,
    "riding_pin": G.RESKIN_SHA, "base_changed": 18357, "camera_changed": 3,
    "differ_from_stock": 18360, "same_bytes": True,
    "as_run": G.RESKIN_SHA, "as_run_ok": True, "as_run_from": "ab" * 32,
    "as_run_note": "art.manifest.json records ANOTHER container (sha256 %s), neither stock nor this "
                   "build's composition base -- ACCEPTED ON THE PAGE'S OWN EVIDENCE" % ("ab" * 8),
}


def _failed(m: dict) -> set:
    return {gid for gid, _title, ok, _detail in G.gates(m) if not ok}


def test_the_gate_table_passes_the_record_and_fails_each_way_it_should():
    assert _failed(GOOD) == set()
    assert _failed(dict(GOOD, stock="00" * 32)) == {"A1"}
    assert _failed(dict(GOOD, reskin="00" * 32)) == {"A2"}
    assert _failed(dict(GOOD, reskin_ok=False, reskin_failing=["x: y"])) == {"A2"}
    assert _failed(dict(GOOD, riding="00" * 32)) == {"A3"}
    # the composed route building something else, or building it while still pinned to a BUILD
    assert _failed(dict(GOOD, composed="00" * 32)) == {"A4"}
    assert _failed(dict(GOOD, composed_pin=G.RESKIN_SHA)) == {"A4"}
    assert _failed(dict(GOOD, same_bytes=False)) == {"A4"}
    assert _failed(dict(GOOD, composed_flag=False)) == {"A4"}
    assert _failed(dict(GOOD, differ_from_stock=18361)) == {"A5"}
    # the falsifier inverted: a "declined" build that is still the composed container
    assert _failed(dict(GOOD, declined=G.CAST_SHA)) == {"A6"}
    # the art guard: another reskin, a failing self-check, art that in fact came out of the recolour
    # alone (the OLD rule would pass that, so it proves nothing), and an acceptance that does not say so
    assert _failed(dict(GOOD, as_run="00" * 32)) == {"A7"}
    assert _failed(dict(GOOD, as_run_ok=False)) == {"A7"}
    assert _failed(dict(GOOD, as_run_from=G.RECOLOUR_SHA)) == {"A7"}
    assert _failed(dict(GOOD, as_run_note="art.manifest.json stock_sha256 MATCHES")) == {"A7"}


def test_the_cast_scenario_pins_the_container_the_board_builds():
    assert G.CAST_SHA.startswith(G._cast_pin())


@needs_install
def test_the_committed_ramuh_specs_build_the_cast_container_by_both_routes(tmp_path):
    """Fresh export, fresh stamps, both routes: the hand-pinned one and `compose = true`."""
    try:
        import PIL  # noqa: F401
    except Exception:                                            # pragma: no cover
        pytest.skip("Pillow not importable")
    m = G.rebuild(tmp_path)
    rows = G.gates(m)
    assert all(ok for _g, _t, ok, _d in rows), [r for r in rows if not r[2]]
    assert m["composed"] == m["riding"] == G.CAST_SHA


# ============================================================ tutorial 14's own example (section 13)
#: Phoenix ef211: the stock container, the reskin of the tutorial's table, the composition on it, and
#: the reskin a reader gets from the same hues with every saturation left at 1.0
PHOENIX_STOCK = "5d028c0bae621deb6814c504c15d7aa3c9ae9c65ea210011b1403d67e4b509c1"
PHOENIX_RESKIN = "4daab8ade69315e6452a96e5af1092c1bb943e1cec78968f3d9dc20e4d276790"
PHOENIX_COMPOSED = "17b6dcb630bd66ba39589af6fc047bc87e86cea0fe07a5d813293b096c7c1338"
PHOENIX_FULL_SATURATION = "98e93e92513da27161f311351beb74092a1edb2626272a1d6805bd251e757930"
_TUTORIAL = os.path.join(_HERE, "..", "..", "..", "ff9mapkit", "docs", "tutorials",
                         "14-summon-reskin-rescore.md")


def _tutorial_text() -> str:
    with open(_TUTORIAL, encoding="utf-8") as fh:
        return fh.read()


def _tutorial_key() -> dict:
    """``{palette row: (hue_to, saturation)}`` -- the table of tutorial 14, Part A step 2."""
    import re
    rows = {}
    for line in _tutorial_text().splitlines():
        m = re.match(r"\|\s*`(pal\.[^`]+)`[^|]*\|\s*([0-9.]+)\s*\|\s*([0-9.]+)\s*\|\s*$", line)
        if m:
            rows[m.group(1)] = (float(m.group(2)), float(m.group(3)))
    return rows


def _dial(scaffold: str, key: dict, saturations: bool = True) -> str:
    """The hand edit the tutorial describes, on a scaffold's text: in each keyed row the
    ``hue_rotate`` line and the commented ``hue_to`` under it become one ``hue_to`` line, and the
    row's saturation is set."""
    import re
    blocks = re.split(r"(?=^\[\[reskin\.target\]\])", scaffold, flags=re.M)
    done = set()
    for i, block in enumerate(blocks):
        m = re.search(r'^name = "([^"]+)"', block, flags=re.M)
        if not m or m.group(1) not in key:
            continue
        hue, sat = key[m.group(1)]
        block, n = re.subn(r"^hue_rotate = 0\.0\n# hue_to = [^\n]*\n", "hue_to = %s\n" % hue, block,
                           flags=re.M)
        assert n == 1, "the scaffold row of %s is not shaped as the tutorial says" % m.group(1)
        if saturations:
            block, n = re.subn(r"^saturation = 1\.0\n", "saturation = %s\n" % sat, block, flags=re.M)
            assert n == 1, m.group(1)
        blocks[i] = block
        done.add(m.group(1))
    assert done == set(key), sorted(set(key) - done)
    return "".join(blocks)


def test_tutorial_14s_table_is_the_committed_phoenix_key():
    """The tutorial's row table and `phoenix_reskin.toml` are one key written twice.  Its prose gave
    the hues and no saturation, and following it built another container (section 13)."""
    import tomllib
    with open(os.path.join(_HERE, "phoenix_reskin.toml"), "rb") as fh:
        spec = tomllib.load(fh)["reskin"]
    default = spec.get("defaults", {}).get("saturation", 1.0)
    moved = {t["name"]: (float(t["hue_to"]), float(t.get("saturation", default)))
             for t in spec["target"]
             if t.get("enabled", True) and not str(t.get("note", "")).startswith("INERT")}
    key = _tutorial_key()
    assert len(key) == 11 and key == moved
    text = _tutorial_text()
    for sha in (PHOENIX_STOCK, PHOENIX_RESKIN, PHOENIX_COMPOSED, PHOENIX_FULL_SATURATION):
        assert sha[:12] in text, "tutorial 14 no longer quotes %s" % sha[:12]
    # the cast scenario casts exactly the two builds the tutorial names
    with open(os.path.join(_HERE, "author_pass_cast.py"), encoding="utf-8") as fh:
        cast = fh.read()
    assert PHOENIX_RESKIN[:12] in cast and PHOENIX_COMPOSED[:12] in cast


@needs_install
def test_following_tutorial_14_builds_the_container_that_was_cast(tmp_path):
    """Scaffold, dial the table, compose: the tutorial's own steps, through the CLI's scaffolds, on
    the install's Phoenix.  The reskin is the cast-proven one, the composition is the container cast
    on 2026-11-30, and the committed composed spec builds the same bytes."""
    from ff9mapkit import cli
    from ff9mapkit.summons import repaint as RP
    from ff9mapkit.summons import rescore as R

    stock, _src = R.read_stock_effect(211)
    if hashlib.sha256(stock).hexdigest() != PHOENIX_STOCK:       # pragma: no cover - another build
        pytest.skip("this install's ef211 is not the container the tutorial's hashes are for")
    rs, cam = tmp_path / "phoenix_reskin.toml", tmp_path / "phoenix_rescore.toml"
    assert cli.main(["summon-reskin", "scaffold", "--ef", "211", "--out", str(rs)]) == 0
    assert cli.main(["summon-rescore", "scaffold", "--ef", "211", "--out", str(cam)]) == 0
    scaffold = rs.read_text(encoding="utf-8")

    def build(text):
        rs.write_text(text, encoding="utf-8")
        return RP.build_spec(RP.load_spec(rs), str(rs), blob=stock)

    assert hashlib.sha256(build(scaffold).patched).hexdigest() == PHOENIX_STOCK   # identity as written
    key = _tutorial_key()
    full = build(_dial(scaffold, key, saturations=False))
    assert full.ok and hashlib.sha256(full.patched).hexdigest() == PHOENIX_FULL_SATURATION
    reskin = build(_dial(scaffold, key))
    assert reskin.ok and hashlib.sha256(reskin.patched).hexdigest() == PHOENIX_RESKIN

    # Part B's one edit, and the two compose lines the scaffold carries as a comment
    text = cam.read_text(encoding="utf-8")
    for a, b in (("focal    = { distance = 384 }", "focal    = { distance = 288 }"),
                 ("# [rescore.orthogonality]\n", "[rescore.orthogonality]\n"),
                 ('# reskin  = "ef211_reskin.toml"', 'reskin  = "phoenix_reskin.toml"'),
                 ("# compose = true\n", "compose = true\n")):
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    cam.write_text(text, encoding="utf-8")
    composed = R.build_patched(R.load_spec(cam), str(cam), blob=stock)
    assert composed.composed and composed.sha_out == PHOENIX_COMPOSED
    assert R.load_spec(cam)["rescore"]["expect_sha256"] == PHOENIX_STOCK

    committed = os.path.join(_HERE, "phoenix_rescore_composed.toml")
    again = R.build_patched(R.load_spec(committed), committed, blob=stock)
    assert again.patched == composed.patched
