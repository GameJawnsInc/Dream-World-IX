"""What header byte 2 says across every `.eb` this machine holds.

Two sweeps, both read-only:

  1. the stock corpus -- every `eventbinary/<group>/<lang>/<name>.eb.bytes` in the install's events
     bundle (field, battle and world, all languages): the 9753 binaries `eb-src --verify-all` walks;
  2. loose files -- every `*.eb.bytes` / `*.eb` under the roots given on the command line (the
     install's mod folders, the repo, the Memoria clone's patcher assets).

For each file: byte 2 (the format version, `EventEngineUtils.FORMAT_EB_VERSION_VANILLA` = 2) and, when
byte 2 > 2, byte 3 (the file mode). The question it answers: can the kit tell the two container
layouts apart by byte 2 alone, i.e. does any stock file say something other than 2?

Run from the worktree's `ff9mapkit/` directory:

    py ../studies/eb-container/byte2_census.py [root ...]

Prints one tally per sweep. Exit 0 always (it measures, it does not gate).
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
KIT = HERE.parents[2] / "ff9mapkit"
sys.path.insert(0, str(KIT))

import ff9mapkit  # noqa: E402
from ff9mapkit import extract  # noqa: E402

# a study script must measure THIS checkout's package, not whichever one is installed
assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT), ff9mapkit.__file__


def _key(data: bytes) -> tuple:
    if len(data) < 4 or data[:2] != b"EV":
        return ("not-EV", None)
    return (data[2], data[3] if data[2] > 2 else None)


def stock() -> None:
    bundle = extract._events_bundle()
    env = extract._load_env(extract._streaming_assets() / bundle)
    tally: dict = {}
    total = 0
    for k, obj in env.container.items():
        kl = k.lower()
        if "eventbinary/" not in kl or not kl.endswith(".eb.bytes"):
            continue
        group = kl.split("eventbinary/")[1].split("/")[0]
        data = extract._raw_bytes(obj.read())
        tally.setdefault(group, Counter())[_key(data)] += 1
        total += 1
    print(f"stock corpus ({bundle}): {total} binaries")
    for group in sorted(tally):
        for (b2, mode), n in sorted(tally[group].items(), key=str):
            print(f"  {group:7s} byte2={b2} mode={mode}: {n}")


def loose(roots) -> None:
    for root in roots:
        root = Path(root)
        tally: Counter = Counter()
        odd = []
        n = 0
        for pat in ("*.eb.bytes", "*.eb"):
            for p in root.rglob(pat):
                try:
                    with open(p, "rb") as fh:
                        head = fh.read(4)
                except OSError:
                    continue
                k = _key(head)
                tally[k] += 1
                n += 1
                if k != (2, None):
                    odd.append((k, p))
        print(f"loose files under {root}: {n}")
        for (b2, mode), c in sorted(tally.items(), key=str):
            print(f"  byte2={b2} mode={mode}: {c}")
        for k, p in odd[:40]:
            print(f"    {k}: {p}")
        if len(odd) > 40:
            print(f"    ... and {len(odd) - 40} more")


if __name__ == "__main__":
    stock()
    loose(sys.argv[1:])
