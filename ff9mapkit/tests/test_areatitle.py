"""Area-title overlay control: hide a forked/BG-borrowed field's "Ice Cavern"/"Mognet Central" card.
The title is a scene-overlay range (areatitle manifest); content.areatitle prepends ShowTile(i,0) to
Main_Init so a synthesized field that borrows an area-title room doesn't statically claim to be that place.
"""
from __future__ import annotations

import pytest

from ff9mapkit import data
from ff9mapkit.content import areatitle as AT
from ff9mapkit.eb import EbScript, opcodes

SHOWTILE = 0x5B


def _tag0_ops(ebb):
    eb = EbScript.from_bytes(ebb)
    f0 = eb.entry(0).func_by_tag(0)
    return [(i.op, list(i.args or [])) for i in eb.instrs(f0)]


def test_hide_prepends_showtile_off_per_overlay():
    src = data.blank_field_bytes("us")
    out = AT.hide(src, 46, 47)
    assert EbScript.from_bytes(out).to_bytes() == out                 # still a valid .eb (fpos fixed up)
    assert len(out) == len(src) + 2 * len(opcodes.encode(SHOWTILE, 0, 0))   # 2 overlays x ShowTile
    ops = _tag0_ops(out)
    # the FIRST ops of Main_Init are exactly ShowTile(46,0), ShowTile(47,0) -- title hidden from frame 1
    assert ops[0] == (SHOWTILE, [46, 0])
    assert ops[1] == (SHOWTILE, [47, 0])


def test_hide_single_overlay_range():
    src = data.blank_field_bytes("us")
    out = AT.hide(src, 7, 7)                                           # start == end (e.g. a Chocobo row)
    assert _tag0_ops(out)[0] == (SHOWTILE, [7, 0])
    assert len(out) == len(src) + len(opcodes.encode(SHOWTILE, 0, 0))


def test_no_range_is_a_noop():
    src = data.blank_field_bytes("us")
    assert AT.hide(src, None, None) == src                            # field has no area title -> unchanged


def test_build_wires_hide_area_title_from_field_block(tmp_path):
    from ff9mapkit import build
    base = ('[field]\nid=4700\nname="F"\nborrow_bg="MGNT_MAP810_MN_MOG_0"\narea=56\ntext_block=8\n'
            '{flag}[camera]\npitch=30\ndistance=900\nfov=40\n[player]\nspawn=[0,0]\n')
    p = tmp_path / "f.field.toml"
    # hide_area_title + explicit overlays -> Main_Init starts with ShowTile(46,0)/(47,0) (no resources.assets read)
    p.write_text(base.format(flag="hide_area_title=true\narea_title_overlays=[46,47]\n"), encoding="utf-8")
    ops = _tag0_ops(build.build_script(build.FieldProject.load(p), "us", {}))
    assert ops[0] == (SHOWTILE, [46, 0]) and ops[1] == (SHOWTILE, [47, 0])
    # absent -> unchanged (no ShowTile prepend)
    p.write_text(base.format(flag=""), encoding="utf-8")
    ops2 = _tag0_ops(build.build_script(build.FieldProject.load(p), "us", {}))
    assert ops2[0] != (SHOWTILE, [46, 0])


def test_native_synth_fork_suppresses_verbatim_keeps():
    # a synth (non-verbatim) native/editable fork of an area-title room would show the card STATICALLY
    # (no donor .eb to fade it) -> auto-emit hide_area_title; a verbatim fork carries the real fade -> keep.
    from ff9mapkit.extract import _area_title_hide_lines
    from ff9mapkit import areatitle
    mognet = {"area": 56, "mapid": "MGNT_MAP810_MN_MOG_0"}
    assert _area_title_hide_lines(mognet, verbatim=True) == ""        # verbatim: donor .eb owns the show+fade
    assert _area_title_hide_lines(None) == ""                         # no meta -> nothing
    if not areatitle._manifest(None):
        pytest.skip("area-title manifest not reachable (no install / UnityPy)")
    out = _area_title_hide_lines(mognet)                              # synth native fork of Mognet Central
    assert "hide_area_title = true" in out and "area_title_overlays = [46, 47]" in out
    assert _area_title_hide_lines({"area": 99, "mapid": "NOT_A_REAL_FIELD_0"}) == ""     # a no-title room


def test_manifest_reader_overlay_ranges():
    # needs the user's install (resources.assets via UnityPy) -- skip if unreachable.
    from ff9mapkit import areatitle
    if not areatitle._manifest(None):
        pytest.skip("area-title manifest not reachable (no install / UnityPy)")
    assert areatitle.title_range("FBG_N56_MGNT_MAP810_MN_MOG_0") == (46, 47)   # Mognet Central
    assert areatitle.title_range("FBG_N05_ICCV_MAP085_IC_ENT_0") == (2, 3)     # Ice Cavern Entrance
    assert areatitle.title_range("FBG_N99_NOT_A_REAL_FIELD_0") is None         # no area title


# ---------------------------------------------------------------- the table is read out of 590 MB once
TABLE = "FBG,x,y,start,end\nFBG_N56_MGNT_MAP810_MN_MOG_0,0,0,46,47\nFBG_N05_ICCV_MAP085_IC_ENT_0,0,0,2,3\nbroken,0,0,x,y\n"
MOGNET, ICE = "FBG_N56_MGNT_MAP810_MN_MOG_0", "FBG_N05_ICCV_MAP085_IC_ENT_0"


@pytest.fixture
def install(tmp_path, monkeypatch):
    """A game with the table in its resources.assets, and a temp folder of its own; ``read`` = how often that file was."""
    from types import SimpleNamespace as NS

    from ff9mapkit import areatitle, extract
    res = tmp_path / "game" / "x64" / "FF9_Data" / "resources.assets"
    res.parent.mkdir(parents=True)
    res.write_bytes(b"590 MB")
    game = NS(res=res, read=0, table=TABLE, temp=tmp_path / "temp")
    game.temp.mkdir()
    monkeypatch.setattr(areatitle.tempfile, "gettempdir", lambda: str(game.temp))
    monkeypatch.setattr(areatitle.config, "find_game_path", lambda key=None: tmp_path / "game")

    def load(path):
        assert path == str(res)
        game.read += 1
        asset = NS(m_Name=f"{areatitle.MANIFEST_NAME}.txt", m_Script=game.table)
        return NS(objects=[NS(type=NS(name="Texture2D")), NS(type=NS(name="TextAsset"), read=lambda: asset)])
    monkeypatch.setattr(extract, "_unitypy", lambda: NS(load=load))
    areatitle._manifest.cache_clear()
    game.ask = lambda name: (areatitle._manifest.cache_clear(), areatitle.title_range(name))[1]     # as the next deploy does
    yield game
    areatitle._manifest.cache_clear()


def test_the_next_deploy_does_not_read_the_game_again(install):
    assert (install.ask(MOGNET), install.ask(ICE), install.ask("FBG_N21_GRGR_MAP420_GR_CEN_0")) == ((46, 47), (2, 3), None)
    assert install.read == 1 and len(list(install.temp.rglob("*.json"))) == 1


def test_another_version_of_the_game_is_read(install):
    install.ask(MOGNET)
    install.table = TABLE.replace("46,47", "48,49")
    install.res.write_bytes(b"591 MB, patched")
    assert install.ask(MOGNET) == (48, 49) and install.read == 2


@pytest.mark.parametrize("broken", ["", "[1, 2]", '{"FBG": 5}', "\x00"])
def test_a_broken_table_is_read_from_the_game_again(install, broken):
    install.ask(MOGNET)
    kept, = install.temp.rglob("*.json")
    kept.write_text(broken, encoding="utf-8")
    assert install.ask(MOGNET) == (46, 47) and install.read == 2
    assert install.ask(MOGNET) == (46, 47) and install.read == 2


def test_a_temp_folder_that_can_not_be_written_costs_only_time(install):
    install.temp.rmdir()
    install.temp.write_text("a file", encoding="utf-8")
    assert install.ask(MOGNET) == (46, 47) == install.ask(MOGNET) and install.read == 2


def test_without_unitypy_there_is_no_table_and_nothing_is_kept(install, monkeypatch):
    from ff9mapkit import extract

    def absent():
        raise RuntimeError("extraction needs UnityPy")
    monkeypatch.setattr(extract, "_unitypy", absent)
    assert install.ask(MOGNET) is None and not list(install.temp.iterdir())
