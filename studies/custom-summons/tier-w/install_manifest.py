r"""A HASH MANIFEST OF THE SHARED INSTALL -- taken before a bench deploy, held to after the revert.

    py install_manifest.py take  <manifest.json>      # sha-256 of every file under the mod folder, and Memoria.ini
    py install_manifest.py check <manifest.json>      # exit 0 only if nothing is gone, new or changed

Many sessions share one game install.  A cast deploys a bench field and a container override into
`FF9CustomMap` and takes both out again; "taken out" is a claim about every file there, so it is
checked against the files, not against the revert scripts' own account.

Covered: every file under `<game>\FF9CustomMap` and `<game>\Memoria.ini`.  Not covered, on purpose:
the harness's own folder (`x64\ff9harness`: its sandboxed save and state files, rewritten by every
run), the game-root `sfxmeshprobe.log` (truncated by every launch while the probe is armed) and
`Memoria.log`.  The manifest holds paths, sizes and hashes -- no file content.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
MOD = "FF9CustomMap"


def game() -> Path:
    sys.path.insert(0, str(_HERE.parents[2] / "ff9mapkit"))
    from ff9mapkit.config import find_game_path
    return Path(find_game_path())


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def take(root: Path) -> dict:
    files = {}
    for p in sorted((root / MOD).rglob("*")):
        if p.is_file():
            files[p.relative_to(root).as_posix()] = [p.stat().st_size, _sha(p)]
    ini = root / "Memoria.ini"
    files[ini.name] = [ini.stat().st_size, _sha(ini)]
    return {"game": str(root), "covers": [MOD, "Memoria.ini"], "files": files}


def diff(before: dict, after: dict) -> dict:
    a, b = before["files"], after["files"]
    return {"gone": sorted(set(a) - set(b)), "new": sorted(set(b) - set(a)),
            "changed": sorted(k for k in set(a) & set(b) if a[k] != b[k])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("verb", choices=("take", "check"))
    ap.add_argument("manifest")
    a = ap.parse_args(argv)
    now = take(game())
    path = Path(a.manifest)
    if a.verb == "take":
        if path.exists():
            raise SystemExit("%s exists: a manifest is taken once, before the deploy" % path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(now, indent=1), encoding="utf-8")
        print("%d files under %s + Memoria.ini -> %s" % (len(now["files"]), MOD, path))
        return 0
    d = diff(json.loads(path.read_text(encoding="utf-8")), now)
    print("%d files now; gone %d, new %d, changed %d" % (len(now["files"]), len(d["gone"]), len(d["new"]),
                                                       len(d["changed"])))
    for k, names in d.items():
        for n in names[:40]:
            print("  %-8s %s" % (k, n))
    return 0 if not any(d.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
