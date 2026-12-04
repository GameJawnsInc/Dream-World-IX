"""Run a bench check from an instance root with Memoria's AllCharactersAvailable hack OFF.

    py studies/playable-characters/bench/benchcheck_run.py on           # benchcheck.py on the s171 engine
    py studies/playable-characters/bench/benchcheck_run.py off          # ... on the pre-s171 engine (its DLL set)
    py studies/playable-characters/bench/benchcheck_run.py on s172      # benchflags.py on the s172 engine
    py studies/playable-characters/bench/benchcheck_run.py off s172     # ... on the s171 engine just before it
    py studies/playable-characters/bench/benchcheck_run.py on save-write   # savecheck.py: save ...
    py studies/playable-characters/bench/benchcheck_run.py on save-read    # ... then Continue in a fresh process
    py studies/playable-characters/bench/benchcheck_run.py on rename       # renamecheck.py: the rename screen
    py studies/playable-characters/bench/benchcheck_run.py on shop         # shopcheck.py: s172 at a shop

The owner's install runs with [Hacks] AllCharactersAvailable = 1, under which the Party menu lists every character
whatever its bench flag -- so the menu cannot show what s171 or s172 changes. An instance root (tools/harness/instance.py)
shares the install's engine DLLs and mod folders through junctions but has its OWN Memoria.ini, regenerated from the
install's at every launch with the root's overlay on top. `extra_overlay` is the one writer that survives that
regeneration, so the hack goes off there and nowhere else; the root's ini is put back to install + base after.
"""
from __future__ import annotations

import importlib.util
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "ff9mapkit"))

from harness import HarnessError, Session                          # noqa: E402
from harness.benchguard import bench_blockers, refuse_message      # noqa: E402
from harness.instance import Instance                              # noqa: E402

ROOT = Path(r"C:\gd\ff9-inst\host")
# the check -> (its scenario module, its BENCH_PHASE)
SCENARIOS = {"s171": ("benchcheck", ""), "s172": ("benchflags", ""),
             "save-write": ("savecheck", "write"), "save-read": ("savecheck", "read"),
             "rename": ("renamecheck", ""), "shop": ("shopcheck", "")}


def main() -> int:
    # an empty party slot's cursor label is Japanese placeholder text, which a cp1252 console cannot print
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    variant = (sys.argv[1] if len(sys.argv) > 1 else "on").strip()
    patch = (sys.argv[2] if len(sys.argv) > 2 else "s171").strip()
    if variant not in ("on", "off") or patch not in SCENARIOS:
        print("usage: benchcheck_run.py on|off [s171|s172|save-write|save-read|rename|shop]", file=sys.stderr)
        return 2
    refusals, notes = bench_blockers()
    for n in notes:
        print(f"[benchcheck] note: {n}")
    if refusals:
        print(refuse_message(refusals), file=sys.stderr)
        return 2
    os.environ["S171_VARIANT"] = variant           # benchcheck.py
    os.environ["BENCH_VARIANT"] = variant          # benchflags.py
    os.environ["S171_HACK_OFF"] = "1"
    module, phase = SCENARIOS[patch]
    os.environ["BENCH_PHASE"] = phase              # savecheck.py
    spec = importlib.util.spec_from_file_location(module, Path(__file__).with_name(module + ".py"))
    scenario = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenario)

    label = f"{patch}-{variant}-hackoff"
    inst = Instance(ROOT, label=label)
    inst.extra_overlay = {"Hacks": {"AllCharactersAvailable": "0"}}
    started = time.time()
    try:
        with Session(label=label, instance=inst, boot_timeout=900) as g:
            scenario.run(g)
            passed, checks, run_dir = g.passed, list(g.checks), g.run_dir
    except HarnessError as err:
        print(f"\n!!! harness error: {err}", file=sys.stderr)
        return 1
    finally:
        inst.extra_overlay = {}
        try:
            if inst.restore_ini():
                print(f"[benchcheck] {ROOT}\\Memoria.ini put back to install + base overlay")
        except Exception as err:                                   # noqa: BLE001 -- report, never mask the run
            print(f"[benchcheck] could not restore {ROOT}\\Memoria.ini: {err}", file=sys.stderr)

    print(f"\n{'-' * 72}\n{label}: {sum(1 for c in checks if c['ok'])}/{len(checks)} checks passed in "
          f"{time.time() - started:.0f}s")
    for c in checks:
        if not c["ok"]:
            print(f"  FAIL  {c['what']}\n        {c['detail']}")
    print(f"artifacts: {run_dir}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
