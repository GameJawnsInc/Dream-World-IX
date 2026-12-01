"""Staging the user's plugin (``ff9mapkit.sfxhost.stage``) on a FAKE install under tmp.

No real install, no real DLL, no real cache: the fake plugin's bytes are pinned for the length of one test
(``monkeypatch.setitem`` on ``sfxplugin.PINNED_BUILDS``), the cache is always a tmp folder, and the
fall-through to the real install is closed even though staging never auto-detects one.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from ff9mapkit import provision, sfxplugin
from ff9mapkit.sfxhost import stage as ST

FAKE_DLL = b"MZ fake plugin bytes for the staging tests -- not a DLL"
FAKE_SHA = hashlib.sha256(FAKE_DLL).hexdigest()


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: a missing tmp game path raises, never auto-detects."""
    from ff9mapkit import config
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


@pytest.fixture
def host_ok(monkeypatch):
    """Stage as if on Windows x64 with the fake plugin pinned (the platform check has its own test)."""
    monkeypatch.setattr(ST, "platform_refusal", lambda: None)
    monkeypatch.setitem(sfxplugin.PINNED_BUILDS, FAKE_SHA, {"arch": "x64", "machine": 0x8664, "stamp": 1,
                                                           "size_of_image": 2})


def fake_install(tmp_path, *, dll=FAKE_DLL, crts=("msvcr120.dll", "msvcp120.dll"), crt_dir="x64") -> Path:
    game = tmp_path / "game"
    plugins = game / "x64" / "FF9_Data" / "Plugins"
    plugins.mkdir(parents=True)
    if dll is not None:
        (plugins / ST.PLUGIN).write_bytes(dll)
    for name in crts:
        d = game / "x64" if crt_dir == "x64" else plugins
        (d / name).write_bytes(b"crt " + name.encode())
    return game


def test_staging_copies_the_plugin_and_its_runtime_into_the_cache(tmp_path, host_ok, monkeypatch):
    game, cache = fake_install(tmp_path), tmp_path / "cache"
    copies = []
    real = ST._copy_atomic
    monkeypatch.setattr(ST, "_copy_atomic", lambda src, dst: (copies.append(Path(dst).name), real(src, dst)))
    st = ST.stage(game, cache)
    assert st.sha256 == FAKE_SHA and st.dir == cache / FAKE_SHA[:12]
    assert st.plugin.read_bytes() == FAKE_DLL
    assert sorted(p.name for p in st.dir.iterdir()) == sorted([ST.PLUGIN, *ST.CRT_DLLS])
    assert sorted(copies) == sorted([ST.PLUGIN, *ST.CRT_DLLS])
    # idempotent: a second stage copies nothing (copy2 keeps mtimes, so the copies are counted instead)
    copies.clear()
    assert ST.stage(game, cache) == st and copies == []


def test_a_runtime_next_to_the_plugin_is_found_too(tmp_path, host_ok):
    st = ST.stage(fake_install(tmp_path, crt_dir="plugins"), tmp_path / "cache")
    assert (st.dir / "msvcr120.dll").is_file()


def test_every_stage_rehashes_the_install(tmp_path, host_ok, monkeypatch):
    game, cache = fake_install(tmp_path), tmp_path / "cache"
    ST.stage(game, cache)
    (game / "x64" / "FF9_Data" / "Plugins" / ST.PLUGIN).write_bytes(FAKE_DLL + b" (a game update)")
    with pytest.raises(ST.HostRefused, match="no measured offsets"):
        ST.stage(game, cache)                                     # the new build is not pinned: refused


def test_a_stale_cached_copy_is_replaced(tmp_path, host_ok):
    game, cache = fake_install(tmp_path), tmp_path / "cache"
    st = ST.stage(game, cache)
    st.plugin.write_bytes(b"tampered")
    assert ST.stage(game, cache).plugin.read_bytes() == FAKE_DLL


def test_a_same_size_wrong_runtime_is_replaced_by_content(tmp_path, host_ok):
    game, cache = fake_install(tmp_path), tmp_path / "cache"
    st = ST.stage(game, cache)
    good = (st.dir / "msvcr120.dll").read_bytes()
    (st.dir / "msvcr120.dll").write_bytes(bytes(len(good)))          # same size, wrong bytes
    ST.stage(game, cache)
    assert (st.dir / "msvcr120.dll").read_bytes() == good
    assert not list(st.dir.glob("*.partial"))                        # copies land atomically


def test_a_cache_inside_a_git_checkout_is_refused(tmp_path, host_ok):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    with pytest.raises(ST.HostRefused, match="inside the git checkout"):
        ST.stage(fake_install(tmp_path), repo / "cache")
    assert not (repo / "cache").exists()


@pytest.mark.parametrize("make, needle", [
    (lambda t: fake_install(t, dll=None), "no FF9SpecialEffectPlugin.dll"),
    (lambda t: fake_install(t, dll=b"some other build"), "no measured offsets"),
    (lambda t: fake_install(t, crts=("msvcr120.dll",)), "msvcp120.dll"),
    (lambda t: t / "no-such-game", "does not exist"),
])
def test_each_refusal_says_why(tmp_path, host_ok, make, needle):
    with pytest.raises(ST.HostRefused, match=needle):
        ST.stage(make(tmp_path), tmp_path / "cache")
    assert not (tmp_path / "cache").exists()                     # a refusal stages nothing


def test_no_game_given_is_refused_not_auto_detected(tmp_path, host_ok):
    with pytest.raises(ST.HostRefused, match="no FF9 install given"):
        ST.stage(None, tmp_path / "cache")


def test_an_x86_pin_is_not_an_x64_pin(tmp_path, monkeypatch):
    monkeypatch.setattr(ST, "platform_refusal", lambda: None)
    monkeypatch.setitem(sfxplugin.PINNED_BUILDS, FAKE_SHA, {"arch": "x86"})
    with pytest.raises(ST.HostRefused, match="no measured offsets"):
        ST.stage(fake_install(tmp_path), tmp_path / "cache")


def _host(monkeypatch, platform="win32", ptr=8, machine="AMD64"):
    """Swap the NAMES stage.py looks up (never the shared stdlib modules -- a process-wide patch)."""
    monkeypatch.setattr(ST, "sys", SimpleNamespace(platform=platform))
    monkeypatch.setattr(ST, "struct", SimpleNamespace(calcsize=lambda fmt: ptr))
    monkeypatch.setattr(ST, "platform", SimpleNamespace(machine=lambda: machine))


@pytest.mark.parametrize("kw, needle", [
    ({"platform": "linux"}, "Windows"), ({"ptr": 4}, "64-bit"), ({"machine": "ARM64"}, "x64 Python"),
])
def test_the_platform_check(monkeypatch, kw, needle):
    _host(monkeypatch, **kw)
    assert needle in ST.platform_refusal()


def test_the_platform_check_passes_windows_x64(monkeypatch):
    _host(monkeypatch)
    assert ST.platform_refusal() is None


def test_a_non_windows_host_refuses_before_touching_anything(tmp_path, monkeypatch):
    game = fake_install(tmp_path)
    _host(monkeypatch, platform="linux")
    with pytest.raises(ST.HostRefused, match="Windows"):
        ST.stage(game, tmp_path / "cache")
    assert not (tmp_path / "cache").exists()


def test_the_default_cache_is_per_user_and_outside_any_git_tree():
    cache = ST.default_cache()
    assert cache == provision._user_dir("cache") / "sfxplugin"
    repo = Path(__file__).resolve().parents[2]
    assert repo not in cache.parents                             # not the checkout's gitignored cache
    assert ".ff9mapkit-cache" not in cache.parts
