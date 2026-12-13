"""The Import tab's fork id: blank means the next FREE id, never the shared test slot.

The box used to start at ``4003`` -- the Build tab's shared "Test slot 4003" id -- so a fork deployed "at its
own id" landed on the test slot, and every fork made without touching the box shared that one id (the engine's
registries are global, so the second deploy replaced the first). A blank box now picks the lowest id from 4100
that no mod folder in the install registers and that this tab has not already handed out."""
import pytest

from ff9mapkit import deploystack, pack


# ----------------------------------------------------------------------------- the pure helpers ---
def test_suggest_free_field_id_starts_at_4100_and_skips_what_is_taken():
    assert pack.suggest_free_field_id() == 4100
    assert pack.suggest_free_field_id({4100, 4101, 4103}) == 4102


def test_suggest_free_field_id_never_returns_the_test_slot_or_the_world_hole():
    assert pack.suggest_free_field_id(start=4003) == 4004
    assert pack.suggest_free_field_id(start=8999, taken={8999}) == 9013


def test_suggest_free_field_id_refuses_a_full_band():
    with pytest.raises(ValueError, match="no free custom field id"):
        pack.suggest_free_field_id(taken=range(4000, 9900))


def test_registered_field_ids_reads_every_mod_folder(tmp_path):
    (tmp_path / "FF9CustomMap").mkdir()
    (tmp_path / "FF9CustomMap" / "DictionaryPatch.txt").write_text(
        "FieldScene 4100 11 FBG_N11_X A 4100\nBattleScene 4102 SC BBG\n", encoding="utf-8")
    (tmp_path / "OtherMod").mkdir()
    (tmp_path / "OtherMod" / "DictionaryPatch.txt").write_text("FieldScene 4101 11 FBG B 4101\n",
                                                                encoding="utf-8")
    (tmp_path / "NoPatch").mkdir()
    assert deploystack.registered_field_ids(tmp_path) == {4100, 4101, 4102}


def test_registered_field_ids_is_empty_for_a_missing_install(tmp_path):
    assert deploystack.registered_field_ids(tmp_path / "nope") == set()


# ----------------------------------------------------------------------------- the Import tab ---
pytest.importorskip("PySide6")

from pathlib import Path                                              # noqa: E402

from PySide6.QtWidgets import QApplication                            # noqa: E402

from ff9mapkit.workspace.importdoc import ImportDoc                  # noqa: E402
from ff9mapkit.workspace.shell import pick_palette                   # noqa: E402

_KIT = Path(__file__).resolve().parents[2] / "ff9mapkit"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def game(tmp_path, monkeypatch):
    """A tmp install that registers 4100 -- never the developer's: the folder exists first (find_game_path
    trusts only a path that exists) and every fall-through to a real install is closed."""
    from ff9mapkit import config
    g = tmp_path / "game"
    (g / "FF9CustomMap").mkdir(parents=True)
    (g / "FF9CustomMap" / "DictionaryPatch.txt").write_text("FieldScene 4100 11 FBG_N11_X A 4100\n",
                                                            encoding="utf-8")
    monkeypatch.setenv("FF9_GAME_PATH", str(g))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    return g


@pytest.fixture(autouse=True)
def _drain(qt_drain):
    yield
    qt_drain()


def _doc():
    return ImportDoc(pick_palette("dark"), _KIT, run=lambda *a, **k: True, problems=lambda *a, **k: None)


def test_the_fork_id_box_no_longer_starts_on_the_test_slot(app, game):
    doc = _doc()
    assert doc.fid.text() == "", "the box starts blank (auto), not on the shared test slot 4003"
    assert doc.fid.placeholderText() == "auto"


def test_a_blank_box_picks_the_next_id_the_install_does_not_register(app, game):
    doc = _doc()
    assert doc._fork_id() == 4101, "4100 is registered in the tmp install"
    assert doc._fork_id() == 4102, "a second fork before any deploy must not reuse the first one's id"


def test_a_typed_id_still_wins_and_is_band_checked(app, game):
    doc = _doc()
    doc.fid.setText("4200")
    assert doc._fork_id() == 4200
    doc.fid.setText("99999")
    with pytest.raises(ValueError, match="custom band"):
        doc._fork_id()


def test_import_passes_the_auto_id_to_the_fork_job(app, game, tmp_path):
    doc = _doc()
    doc.field.setText("100")
    doc.out.setText(str(tmp_path / "out"))
    calls = []
    doc._kit = lambda args, **k: calls.append(args)
    doc.on_import()
    assert calls, "the import job ran"
    argv = calls[-1]
    assert argv[argv.index("--id") + 1] == "4101"


# ----------------------------------------------------------------------------- the CLI ---
def test_cli_import_no_longer_defaults_to_the_test_slot():
    from ff9mapkit import cli
    args = cli.build_parser().parse_args(["import", "100", "--out", "x"])
    assert args.id is None, "a blank --id means 'pick a free one', not the shared test slot 4003"


def test_cli_free_fork_id_skips_what_the_install_registers(game):
    from ff9mapkit import cli
    assert cli._free_fork_id(str(game)) == 4101, "4100 is registered in the tmp install"


def test_cli_import_prints_and_uses_the_auto_id(game, tmp_path, monkeypatch, capsys):
    """The id reaches the fork writer, and the user is told which one it got."""
    from ff9mapkit import cli, extract
    seen = {}

    def _fake_write(field, out, *, field_id, **kw):
        seen["id"] = field_id
        raise RuntimeError("stop here")      # the id is all this test is about; _cmd_import reports and returns 2

    monkeypatch.setattr(extract, "write_native_project", _fake_write)
    args = cli.build_parser().parse_args(["--game", str(game), "import", "100", "--out", str(tmp_path / "o"),
                                          "--native"])
    cli._cmd_import(args)
    assert seen.get("id") == 4101
    assert "field id: 4101" in capsys.readouterr().out


# -------------------------------------------------------------- image-field, the same rule ---
def test_cli_image_field_no_longer_defaults_to_the_test_slot():
    from ff9mapkit import cli
    args = cli.build_parser().parse_args(["image-field", "photo.png", "--floor", "0,0 1,0 1,1", "--out", "x"])
    assert args.id is None, "a blank --id means 'pick a free one', not the shared test slot 4003"


def test_cli_image_field_prints_and_uses_the_auto_id(game, tmp_path, monkeypatch, capsys):
    from ff9mapkit import cli, imagefield
    seen = {}

    def _fake_build(image, floor, out, *, field_id, **kw):
        seen["id"] = field_id
        raise ValueError("stop here")         # the id is all this test is about; the command reports and returns 2

    monkeypatch.setattr(imagefield, "build_image_field", _fake_build)
    args = cli.build_parser().parse_args(["--game", str(game), "image-field", str(tmp_path / "p.png"),
                                          "--floor", "10,300 300,300 200,420", "--out", str(tmp_path / "o")])
    assert cli._cmd_image_field(args) == 2
    assert seen.get("id") == 4101
    assert "field id: 4101" in capsys.readouterr().out
