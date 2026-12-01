"""Run the co-op benches on one engine and print one line each.   py coop_batch.py control|rebased [name ...]

``control`` = the current engine through the ordinary instance roots (C:/gd/ff9-inst/host, guest); ``rebased`` = the
engine copies (engine_root.py). Same scenarios, same arguments, one after the other, each waiting for the machine to
be free of pytest first (the harness refuses a bench under a running suite). Results go to coop_batch-<side>.json
beside the build logs; compare the two files, and REPEAT a side before believing a difference.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LOGS = Path("C:/gd/FFIX/Memoria-spike/build-logs")
S = "studies/test-harness/scenarios/"
# (name, kind, scenario, extra arguments)
BENCHES = (
    ("dialogue-authority", "solo", S + "coop_dialogue_authority.py", ["--field", "30801"]),
    ("talk-relay", "solo", S + "coop_talk_relay.py", ["--field", "30801"]),
    ("battle-diorama-p4", "duo", "studies/test-harness/multi-instance/duo_p4.py", []),
    ("session-edges", "duo", S + "coop_session_edges_duo.py", []),
    ("world-follow", "duo", S + "coop_world_follow.py", []),
)


def quiet(budget=2400):
    t0 = time.time()
    while time.time() - t0 < budget:
        n = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python' -and "
                            "$_.CommandLine -match '-m pytest' } | Measure-Object).Count"],
                           capture_output=True, text=True).stdout.strip()
        if n == "0":
            return True
        time.sleep(20)
    return False


def command(side, kind, scenario, extra, label):
    if side == "control":
        if kind == "solo":
            return ["py", "tools/play.py", scenario, *extra, "--instance", r"C:\gd\ff9-inst\host", "--label", label]
        return ["py", "tools/harness/duo.py", scenario, *extra, "--label", label]
    verb = "play" if kind == "solo" else "duo"
    return ["py", "studies/memoria-rebase/engine_root.py", verb, "--mods", "--", scenario, *extra, "--label", label]


def main() -> int:
    side = sys.argv[1]
    want = set(sys.argv[2:])
    out = {}
    for name, kind, scenario, extra in BENCHES:
        if want and name not in want:
            continue
        if not quiet():
            out[name] = {"verdict": "machine never went quiet"}
            continue
        label = f"coopb-{name}-{side}"
        log = LOGS / f"{label}.txt"
        t0 = time.time()
        import os
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        with open(log, "w", encoding="utf-8", errors="replace") as f:
            code = subprocess.run(command(side, kind, scenario, extra, label), cwd=REPO, stdout=f, stderr=subprocess.STDOUT,
                                  env=env).returncode
        text = log.read_text(encoding="utf-8", errors="replace")
        tally = re.findall(r"(\d+)/(\d+) checks passed", text)
        fails = sorted(set(re.findall(r"^\s*(?:\[duo\] )?FAIL\s+(.{0,150})", text, re.M)))
        errors = re.findall(r"!!! (.{0,200})", text)
        out[name] = {"exit": code, "checks": "/".join(tally[-1]) if tally else None, "seconds": round(time.time() - t0),
                     "fails": fails[:12], "errors": errors[:4]}
        print(f"{side:8} {name:20} exit {code}  checks {out[name]['checks']}  {out[name]['seconds']}s  "
              f"fails {len(fails)}  {errors[:1]}", flush=True)
        for x in fails[:6]:
            print(f"           FAIL {x}", flush=True)
    dst = LOGS / f"coop_batch-{side}.json"
    prev = json.loads(dst.read_text(encoding="utf-8")) if dst.is_file() and want else {}
    prev.update(out)
    dst.write_text(json.dumps(prev, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
