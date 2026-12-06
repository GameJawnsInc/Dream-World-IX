"""Lane coastnav (the coast-navigation stamp made fast): shared setup for the identity harness and the timing probe.

THE PIN: this worktree's package first on sys.path, asserted. THE OLD CODE: ``coastnav.py`` as it stood at the base
commit, read from git (never from memory) and loaded INSIDE the package as ``ff9mapkit.world._old_coastnav`` so its
relative imports resolve to the same modules the new one uses -- only coastnav.py differs between the two, so the
comparison is the stamp and nothing else. ``use(mod)`` swaps which coastnav the kit's own call sites see (they all
import it at call time: ``from . import coastnav as CN``), for the mint / prefab paths.

Nothing here writes under the install: every folder is made under this worktree's out/perf/coastnav/.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

WT = Path(__file__).resolve().parents[3]                 # the worktree these probes live in
KIT = WT / "ff9mapkit"
if str(KIT) not in sys.path:
    sys.path.insert(0, str(KIT))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT.resolve()), ff9mapkit.__file__

BASE = "ae42dd7e"
# git runs in REPO: this worktree, or (for a copy of these files outside any checkout) the checkout $COASTNAV_REPO names
REPO = Path(os.environ.get("COASTNAV_REPO") or WT)
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
SOURCE = GAME / "FF9CustomMap-world"
OUT = WT / "studies" / "overworld-editor" / "out" / "perf" / "coastnav"
LEDGER = ".ff9world.jsonl"


def _inside_install(p: Path) -> bool:
    try:
        Path(p).resolve().relative_to(GAME.resolve())
        return True
    except ValueError:
        return False


def guard(p) -> Path:
    """Every folder this lane writes: refuse one under the install."""
    p = Path(p)
    assert not _inside_install(p), f"refusing to write under the install: {p}"
    return p


def load_old():
    """The base commit's coastnav.py, loaded as a module of the same package."""
    src = subprocess.check_output(["git", "-C", str(REPO), "show", f"{BASE}:ff9mapkit/ff9mapkit/world/coastnav.py"])
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "_old_coastnav.py"
    path.write_bytes(src)
    name = "ff9mapkit.world._old_coastnav"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "ff9mapkit.world"
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_new():
    from ff9mapkit.world import coastnav as CN
    assert Path(CN.__file__).resolve().is_relative_to(KIT.resolve()), CN.__file__
    return CN


@contextlib.contextmanager
def use(mod):
    """Every kit call site that does ``from . import coastnav as CN`` sees ``mod`` while this is open."""
    import ff9mapkit.world as WP
    real = sys.modules["ff9mapkit.world.coastnav"]
    saved = getattr(WP, "coastnav", real)
    WP.coastnav = mod
    sys.modules["ff9mapkit.world.coastnav"] = mod
    try:
        yield mod
    finally:
        WP.coastnav = saved
        sys.modules["ff9mapkit.world.coastnav"] = real


def canon(obj, roots=()) -> str:
    """An ORDER-SENSITIVE text form of a summary (repr keeps dict insertion order, list order and -0.0), with the
    given folder roots replaced by placeholders so two identical copies compare equal."""
    s = repr(obj)
    for i, r in enumerate(roots):
        for form in {str(r), str(Path(r).resolve()), str(r).replace("\\", "/"), str(r).replace("\\", "\\\\")}:
            s = s.replace(form, f"<ROOT{i}>")
    return s


_BAK = re.compile(r"^(?P<base>.+)\.bak-\d{8}-\d{6}(?:-\d+)?$")


def _drop_at(obj):
    if isinstance(obj, dict):
        return {k: _drop_at(v) for k, v in obj.items() if k != "at"}
    if isinstance(obj, list):
        return [_drop_at(v) for v in obj]
    return obj


def ledger_rows(data: bytes) -> bytes:
    """The ``.ff9world.jsonl`` ledger with each row's ``"utc"`` dropped and NOTHING else: every row (cell, part, disc,
    the post-write sha256, the argv) in its file order -- the order is the write order, which later ownership checks
    read. A line that is not JSON is kept as it is."""
    out = []
    for line in data.decode("utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            out.append(line)
            continue
        out.append(json.dumps({k: v for k, v in row.items() if k != "utc"}) if isinstance(row, dict) else line)
    return "\n".join(out).encode("utf-8")


def tree_digest(root: Path, *, skip=()) -> dict:
    """``{relative path: sha256}`` over every file under ``root``. Wall-clock stamps the WRITERS put in are taken out,
    nothing else: the ledger compares row by row with its ``"utc"`` dropped (:func:`ledger_rows`), deploy_override's
    ``.bak-<time>`` backups compare as the multiset of their contents per backed-up file, and world_manifest.json
    compares with its ``"at"`` times dropped."""
    out, baks = {}, {}
    for p in sorted(Path(root).rglob("*")):
        if not p.is_file() or p.name in skip:
            continue
        rel = p.relative_to(root).as_posix()
        data = p.read_bytes()
        m = _BAK.match(p.name)
        if m:
            baks.setdefault(f"{p.parent.relative_to(root).as_posix()}/{m['base']}.bak-*", []).append(
                hashlib.sha256(data).hexdigest())
            continue
        if p.name == "world_manifest.json":
            data = json.dumps(_drop_at(json.loads(data.decode("utf-8"))), sort_keys=True).encode()
        elif p.name == LEDGER:
            data = ledger_rows(data)
        out[rel] = hashlib.sha256(data).hexdigest()
    out.update({k: sorted(v) for k, v in baks.items()})
    return out


def sea_files(root: Path) -> list:
    return sorted(p for p in Path(root).rglob("*.ff9mesh") if p.stem.split(" ")[-1] in
                  ("Sea1", "Sea2", "Sea3", "Sea4", "Sea5"))


def copy_tree(src: Path, dst: Path) -> Path:
    guard(dst)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    return dst


def save(name: str, obj) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    p.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")
    return p
