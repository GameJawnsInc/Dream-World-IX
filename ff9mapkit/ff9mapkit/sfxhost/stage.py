r"""STAGING THE USER'S PLUGIN -- find it in THEIR install, hash it, refuse what is not pinned, copy it local.

The headless host runs the user's own ``FF9SpecialEffectPlugin.dll``. It is never committed, never
redistributed and never patched: :func:`stage` copies it, with the two C runtime DLLs it links against,
from the user's install into a per-user cache OUTSIDE any git tree (``%LOCALAPPDATA%\ff9mapkit\cache\
sfxplugin\<sha12>\`` on Windows -- ``provision._user_dir``, not the checkout's gitignored cache folder:
gitignore is not a gate), and the child process loads it from there.

Every call re-hashes the install's DLL, so a game update is noticed instead of running a stale copy. Refused
up front, each with a reason a user can act on:

* not Windows, a 32-bit Python, or a non-x64 one such as Windows on ARM (the plugin is a Windows x64 DLL
  loaded into the child);
* a cache folder inside a git checkout (the plugin must never be committable);
* no plugin at ``<game>\x64\FF9_Data\Plugins\`` (the x64 build is the only one whose host offsets are
  measured; the x86 build has none);
* a plugin whose sha256 is not an x64 build in ``ff9mapkit.sfxplugin.PINNED_BUILDS``;
* a missing C runtime (``msvcr120.dll`` / ``msvcp120.dll``), which the study host used to skip silently
  until the load failed.

``game`` is always explicit: library code never auto-detects an install (``config.find_game_path`` falls
through to the real one); the CLI resolves it once.
"""
from __future__ import annotations

import hashlib
import os
import platform
import shutil
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .. import provision, sfxplugin

__all__ = ["PLUGIN", "CRT_DLLS", "HostRefused", "Staged", "platform_refusal", "plugin_path",
           "default_cache", "sha256_file", "stage"]

PLUGIN = sfxplugin.PLUGIN_NAME
CRT_DLLS = ("msvcr120.dll", "msvcp120.dll")


class HostRefused(RuntimeError):
    """The headless host cannot run here; the message says why and what to do."""


@dataclass(frozen=True)
class Staged:
    dir: Path            # the cache folder holding the plugin + its C runtime
    sha256: str          # the plugin's sha256 (== a pinned x64 build)
    pin: dict            # its sfxplugin.PINNED_BUILDS entry

    @property
    def plugin(self) -> Path:
        return self.dir / PLUGIN


def platform_refusal() -> Optional[str]:
    """Why this Python cannot host the plugin, or None."""
    if sys.platform != "win32":
        return ("the headless effect host runs the game's own FF9SpecialEffectPlugin.dll, a Windows x64 DLL: "
                "it needs Windows (this is %s)." % sys.platform)
    if struct.calcsize("P") != 8:
        return "the headless effect host needs a 64-bit Python (the plugin is the game's x64 build)"
    machine = platform.machine().lower()
    if machine not in ("amd64", "x86_64"):
        return ("the headless effect host needs an x64 Python (this one is %s; the plugin is the game's x64 "
                "build)" % machine)
    return None


def _in_git_tree(path: Path) -> Optional[Path]:
    p = Path(path).resolve()
    for anc in (p, *p.parents):
        if (anc / ".git").exists():
            return anc
    return None


def _copy_atomic(src: Path, dst: Path) -> None:
    """Copy so that ``dst`` is never a partial file: write beside it, then rename over it."""
    tmp = dst.with_name(dst.name + ".partial")
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def plugin_path(game) -> Path:
    """Where the x64 plugin sits in an install."""
    return Path(game) / "x64" / "FF9_Data" / "Plugins" / PLUGIN


def default_cache() -> Path:
    """The per-user plugin cache, outside any git tree."""
    return provision._user_dir("cache") / "sfxplugin"


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _crt_source(game: Path, name: str) -> Optional[Path]:
    for cand in (plugin_path(game).parent / name, Path(game) / "x64" / name):
        if cand.is_file():
            return cand
    return None


def stage(game, cache=None) -> Staged:
    """Stage the install's x64 plugin + C runtime into ``<cache>/<sha12>/`` and return it. Idempotent: an
    already-staged copy whose hash still matches is reused. Raises :class:`HostRefused`."""
    why = platform_refusal()
    if why:
        raise HostRefused(why)
    if game is None:
        raise HostRefused("no FF9 install given (the headless host needs the install folder)")
    game = Path(game)
    if not game.is_dir():
        raise HostRefused("the FF9 install %s does not exist" % game)
    src = plugin_path(game)
    if not src.is_file():
        raise HostRefused("no %s under %s -- the headless host needs the install's x64 build"
                          % (PLUGIN, src.parent))
    sha = sha256_file(src)
    pin = sfxplugin.PINNED_BUILDS.get(sha)
    if pin is None or pin["arch"] != "x64":
        known = ", ".join(s[:16] + "..." for s in sfxplugin.pinned_for("x64")) or "none"
        raise HostRefused(
            "this install's %s is a build the kit has no measured offsets for (sha256 %s; pinned x64: %s). "
            "The host reads the plugin's memory at fixed offsets, so it refuses rather than read the wrong "
            "words. A GOG or updated build works once its offsets are measured and pinned in "
            "ff9mapkit/sfxplugin.py." % (PLUGIN, sha, known))
    crts = {name: _crt_source(game, name) for name in CRT_DLLS}
    missing = sorted(n for n, p in crts.items() if p is None)
    if missing:
        raise HostRefused("the plugin's C runtime is missing from the install (%s, looked in %s and %s)"
                          % (", ".join(missing), src.parent, game / "x64"))
    root = Path(cache if cache is not None else default_cache())
    repo = _in_git_tree(root)
    if repo is not None:
        raise HostRefused("refusing to stage the game's %s into %s: it is inside the git checkout at %s, and "
                          "the plugin must never be committable (point the cache outside any repository)"
                          % (PLUGIN, root, repo))
    dst = root / sha[:12]
    dst.mkdir(parents=True, exist_ok=True)
    if not (dst / PLUGIN).is_file() or sha256_file(dst / PLUGIN) != sha:
        _copy_atomic(src, dst / PLUGIN)
    for name, p in crts.items():                       # by content, not size: a same-size wrong copy is replaced
        if not (dst / name).is_file() or sha256_file(dst / name) != sha256_file(p):
            _copy_atomic(p, dst / name)
    if sha256_file(dst / PLUGIN) != sha:
        raise HostRefused("the staged copy of %s at %s does not hash to the install's" % (PLUGIN, dst))
    return Staged(dst, sha, pin)
