"""This zone's rooms, as the shared room tools read them. They are written in ../zone.toml: change them there."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3] / "tools"))
from zonekit.registry import expose  # noqa: E402

expose(__file__, globals())

if __name__ == "__main__":
    for _k in ORDER:                                                                          # noqa: F821
        _r = Room(_k)                                                                         # noqa: F821
        print(f"{_r.id}  {_r.name:18s} {_r.kind:9s} {_r.camera_preset:9s} -> {', '.join(d for d, _e in _r.exits.values())}")
    _bad = check_graph()                                                                      # noqa: F821
    print("doors: OK" if not _bad else "doors:\n  " + "\n  ".join(_bad))
    raise SystemExit(1 if _bad else 0)
