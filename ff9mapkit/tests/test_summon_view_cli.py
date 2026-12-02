"""``ff9mapkit summon-view``'s command line and the props (R5b S8): ``make`` and ``capture`` record the props by
default and ``export`` writes them; ``--no-props`` leaves them out on each action; after an export the command
prints ONE props line from what ``cast.export_cast`` returned -- the nodes written, the draws identified of those
that emitted polygons, the disclosures -- or says why there are none.

``cast.capture_effect`` is a stand-in (patched BY NAME on the module the CLI imports it from) that hands back a
synthetic capture written under ``tmp_path``; ``cast.export_cast`` is the real one, spied on the same way. Whether a
plugin build can record props stays ``capture_effect``'s decision alone (``cast.props_pinned``): the CLI asks for
props and never consults it. No game byte, no DLL, never the real install."""
from __future__ import annotations

import json

import pytest

from ff9mapkit import cli
from ff9mapkit.models import _gltf_io
from ff9mapkit.sfxhost import capture as CAP
from ff9mapkit.summons.view import cast as CAST
from ff9mapkit.summons.view import manifest as MAN
from ff9mapkit.summons.view import props as P
from tests import _props_synth as PS
from tests import _sfxcast_synth as SY
from tests import test_summon_view_props_export as TX


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch, tmp_path):
    """NEVER THE REAL INSTALL, NEVER THE REAL PER-USER FOLDER: a game path resolves only from what a test names (a
    tmp folder), and ``summon-view``'s per-user default folder is under ``tmp_path``."""
    from ff9mapkit import config, provision
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
    monkeypatch.setattr(provision, "_user_dir", lambda sub: tmp_path / "user" / sub)


def _props_capture(tmp_path):
    """A synthetic props capture (minor 2, every prop table): a linked slot drawing a ring plain, MIRRORED and
    FLATTENED on rows 1-3 -- two nodes, one family, three draws -- and on row 1 a second slot's matrix that emits
    no polygon: a fourth head, so the heads (4) are not the draws that emitted polygons (3)."""
    w = TX.TI.World([TX.TI.ring()])
    lay = {}
    for row, (r9, t) in {1: (TX._r9(4096), (100, -200, 300)), 2: (TX._r9(-4096), (-400, 250, -90)),
                         3: (TX._r9(0), (60, 70, 80))}.items():
        lay[row] = [{"gap": PS.SEPARATOR}, {"matrix": TX.M(t, r9), "slots": [(4, 0)]},
                    {"packets": w.packets(0, t, row=row, r9=r9)}]
    lay[1] += [{"gap": PS.SEPARATOR}, {"matrix": TX.M((0, 0, 0)), "slots": [(5, 0)]}]
    cap = w.cast(lay)
    return CAP.write(cap, tmp_path / "cap" / "ef999_r0_player.ff9cast"), cap


def _bare_capture(tmp_path):
    """A synthetic capture with the camera alone: no prop table (of a stock container, so ``make --ef`` remakes it)."""
    cap = CAP.build(SY.result(SY.orbit_rows(6)), container_sha256="ab" * 32,
                    container_source="X:/FF9/x64/FF9_Data/resources.assets", kit_version="test")
    return CAP.write(cap, tmp_path / "cap" / "ef227_r0_player.ff9cast"), cap


class Calls:
    """What the CLI asked of ``capture_effect`` and ``export_cast``."""

    def __init__(self):
        self.captures, self.exports = [], []


@pytest.fixture
def calls(tmp_path, monkeypatch):
    """The stand-in capture (it records its keywords and hands back the props capture) and the real export,
    spied; both patched on ``cast``, the module the CLI imports them from."""
    c = Calls()
    path, cap = _props_capture(tmp_path)

    def capture_effect(effect, **kw):
        c.captures.append(dict(kw, effect=effect))
        return path, cap, True

    real = CAST.export_cast

    def export_cast(capture_path, **kw):
        c.exports.append(dict(kw, capture=capture_path))
        return real(capture_path, **kw)
    monkeypatch.setattr(CAST, "capture_effect", capture_effect)
    monkeypatch.setattr(CAST, "export_cast", export_cast)
    return c


def _game(tmp_path):
    g = tmp_path / "GAME"
    g.mkdir(exist_ok=True)
    return str(g)


def _run(argv, capsys):
    rc = cli.main(argv)
    got = capsys.readouterr()
    return rc, got.out, got.err


def _props_lines(out):
    """The export's props lines (one after an export, none after a capture alone)."""
    return [ln for ln in out.splitlines() if ln.startswith("  props: ")]


def _props_line(out):
    lines = _props_lines(out)
    assert len(lines) == 1, out
    return lines[0]


def _capture_line(out):
    """The capture's second line: its frames, its camera self-check -- and whether it holds the props."""
    lines = out.splitlines()
    at = next(i for i, ln in enumerate(lines) if ln.startswith("captured ef"))
    return lines[at + 1]


# ================================================================ the defaults: props on
def test_make_records_and_writes_the_props_by_default(tmp_path, calls, capsys):
    rc, out, _err = _run(["summon-view", "make", "--ef", "999", "--game", _game(tmp_path),
                          "--out", str(tmp_path / "o")], capsys)
    assert rc == 0
    assert [c["props"] for c in calls.captures] == [True]
    assert [c["props"] for c in calls.exports] == [True]
    gltf, _blob = _gltf_io.read_glb(tmp_path / "o" / "ef999_r0_player_cast.glb")
    assert P.ROOT_NODE in [n.get("name") for n in gltf["nodes"]]


def test_capture_records_the_props_by_default_and_says_so(tmp_path, calls, capsys):
    rc, out, _err = _run(["summon-view", "capture", "--ef", "999", "--game", _game(tmp_path)], capsys)
    assert rc == 0 and [c["props"] for c in calls.captures] == [True] and calls.exports == []
    assert _capture_line(out).endswith("; props recorded") and _props_lines(out) == []


def test_export_writes_the_props_by_default(tmp_path, calls, capsys):
    path, _cap = _props_capture(tmp_path)
    rc, out, _err = _run(["summon-view", "export", "--capture", str(path), "--out", str(tmp_path / "o")], capsys)
    assert rc == 0 and calls.captures == [] and [c["props"] for c in calls.exports] == [True]
    assert _props_line(out).startswith("  props: 2 node(s)")


def test_the_cli_never_decides_whether_a_plugin_build_can_record_props(tmp_path, calls, capsys, monkeypatch):
    """ONE source of that decision: ``capture_effect`` downgrades a build with no measured prop offsets (with a
    note); the CLI only asks. Consulting ``props_pinned`` here would be a second source."""
    def asked(_sha):
        raise AssertionError("the CLI consulted props_pinned")
    monkeypatch.setattr(CAST, "props_pinned", asked)
    rc, _out, _err = _run(["summon-view", "make", "--ef", "999", "--game", _game(tmp_path),
                           "--out", str(tmp_path / "o")], capsys)
    assert rc == 0 and [c["props"] for c in calls.captures] == [True]


# ================================================================ --no-props, on every action
@pytest.mark.parametrize("action", ["make", "capture", "export"])
def test_no_props_turns_them_off_on_each_action(tmp_path, calls, capsys, action):
    path, _cap = _props_capture(tmp_path)
    argv = ["summon-view", action, "--no-props", "--out", str(tmp_path / "o")]
    argv += ["--capture", str(path)] if action == "export" else ["--ef", "999", "--game", _game(tmp_path)]
    rc, out, _err = _run(argv, capsys)
    assert rc == 0
    assert [c["props"] for c in calls.captures] == ([] if action == "export" else [False])
    assert [c["props"] for c in calls.exports] == ([] if action == "capture" else [False])
    if action == "capture":
        # the stand-in hands back a capture WITH the tables (a reused one): the line says what it holds
        assert _capture_line(out).endswith("; props recorded") and _props_lines(out) == []
        return
    assert _props_line(out) == "  props: off (--no-props)"
    gltf, _blob = _gltf_io.read_glb(tmp_path / "o" / "ef999_r0_player_cast.glb")
    assert not any(str(n.get("name", "")).startswith("ff9_prop") for n in gltf["nodes"])
    assert "props" not in json.loads((tmp_path / "o" / "ef999_r0_player_cast.view.json").read_text("utf-8"))


def test_a_capture_made_without_props_says_so(tmp_path, monkeypatch, capsys):
    path, cap = _bare_capture(tmp_path)
    monkeypatch.setattr(CAST, "capture_effect", lambda effect, **kw: (path, cap, False))
    rc, out, _err = _run(["summon-view", "capture", "--ef", "227", "--game", _game(tmp_path), "--no-props"],
                         capsys)
    assert rc == 0 and _capture_line(out).endswith("; props not recorded (--no-props)")
    rc, out, _err = _run(["summon-view", "capture", "--ef", "227", "--game", _game(tmp_path)], capsys)
    assert rc == 0 and _capture_line(out).endswith("; props not recorded")


def test_the_parser_takes_no_props_on_every_action():
    p = cli.build_parser()
    for action in ("make", "capture", "export"):
        assert p.parse_args(["summon-view", action, "--no-props"]).no_props is True
        assert p.parse_args(["summon-view", action]).no_props is False


# ================================================================ the props line after an export
def test_the_props_line_is_what_the_export_wrote(tmp_path, calls, capsys):
    """The line's numbers are the export's: the nodes in the sidecar, the GEOM families, the draws shown on the
    keys, the draws identified of those that emitted polygons, and the disclosures -- read back from the
    ``.view.json`` the same export wrote."""
    path, _cap = _props_capture(tmp_path)
    rc, out, _err = _run(["summon-view", "export", "--capture", str(path), "--out", str(tmp_path / "o")], capsys)
    assert rc == 0
    side = MAN.loads((tmp_path / "o" / "ef999_r0_player_cast.view.json").read_text(encoding="utf-8"))["props"]
    d = side["draws"]
    assert (len(side["nodes"]), d["written"], d["identified"], d["with_polys"], d["heads"]) == (2, 3, 3, 3, 4)
    assert _props_line(out) == (
        "  props: 2 node(s) of 1 GEOM famil(ies) showing 3 draw(s); identified 3 of the 3 prop draw(s) that "
        "emitted polygons; %d disclosure(s) in ef999_r0_player_cast.view.json" % len(side["disclosures"]))
    assert len(side["disclosures"]) >= 4               # the placeholder look, no polygon, MIRRORED, flattened


def test_an_export_of_a_capture_without_props_says_there_are_none_and_how_to_get_them(tmp_path, calls, capsys):
    path, _cap = _bare_capture(tmp_path)
    rc, out, _err = _run(["summon-view", "export", "--capture", str(path), "--out", str(tmp_path / "o")], capsys)
    assert rc == 0 and [c["props"] for c in calls.exports] == [True]
    assert _props_line(out) == "  props: none -- the capture holds no prop tables (the note below says why)"
    assert ("  ! no props: the capture was made without props -- ff9mapkit summon-view make --ef 227 captures it "
            "again with them") in out.splitlines()


def test_a_capture_whose_plugin_build_cannot_record_props_names_no_command(tmp_path, calls, capsys, monkeypatch):
    """A plugin build with no measured prop offsets records none however often ``make`` runs (``capture_effect``
    downgrades it): the note says so, and names no command that would only capture the same again."""
    path, _cap = _bare_capture(tmp_path)
    monkeypatch.setattr(CAST, "props_pinned", lambda _sha: False)
    rc, out, _err = _run(["summon-view", "export", "--capture", str(path), "--out", str(tmp_path / "o")], capsys)
    assert rc == 0 and _props_line(out).startswith("  props: none")
    assert "  ! no props: the plugin build that made it has no measured prop offsets" in out.splitlines()
