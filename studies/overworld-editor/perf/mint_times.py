"""How long the island card's Check and Accept take, by size: the points ``islandedit.MINT_SECONDS`` is fitted to.

Each case is the card's own command (``islandedit.command`` + ``--target-disc 9 --all-sea-target``) run as the card
runs it, a fresh ``python -m ff9mapkit`` from the kit dir, in a fresh blank-world draft: the Check, then the Accept in
the same draft. The drawn coasts are C35's lumpy C (``span_probe``: 12 corners on an ellipse, the west side pulled
in) at several spans; the blobs are the card's own round island at two radii. ``old`` runs the package at BASE
(``lanes_identity``'s ``git archive``), ``new`` this worktree's.

    py studies/overworld-editor/perf/mint_times.py old|new [case ...]     -> out/perf/mint_times_<side>.json
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs_common as J  # noqa: E402
import lanes_identity as L  # noqa: E402
from jobs_wall import job_env  # noqa: E402   (the Workspace's own: bytecode cached, as a card's job runs)

OUT = J.WT / "studies" / "overworld-editor" / "out" / "perf" / "mint_times"
B9 = ["--target-disc", "9", "--all-sea-target"]


def lumpy_c(span, cx=768.0, cz=-640.0):
    pts = []
    for k in range(12):
        a = 2 * math.pi * k / 12
        r = 0.5 * span * (1.0 - (0.35 if 4 <= k <= 7 else 0.0))
        pts.append((round(cx + r * math.cos(a), 1), round(cz + 0.8 * r * math.sin(a), 1)))
    return pts


def octagon(span, cx=768.0, cz=-640.0):
    """A fat drawn coast: a regular octagon ``span`` across (the most blocks a coast under the span cap covers)."""
    r = 0.5 * span / math.cos(math.pi / 8)
    return [(round(cx + r * math.cos(math.pi / 8 + k * math.pi / 4), 1),
             round(cz + r * math.sin(math.pi / 8 + k * math.pi / 4), 1)) for k in range(8)]


CASES = {
    "r24": dict(center=(800.0, -672.0), radius=24.0, seed=17.0),
    "r72": dict(center=(800.0, -672.0), radius=72.0, seed=17.0),
    "C200": dict(sketch=lumpy_c(200.0), seed=5.0),
    "C380": dict(sketch=lumpy_c(380.0), seed=5.0),
    "C600": dict(sketch=lumpy_c(600.0), seed=5.0),
    "C900": dict(sketch=lumpy_c(900.0), seed=5.0),
    "O800": dict(sketch=octagon(800.0), seed=5.0),
}


def argv(case, draft, dry, report):
    from ff9mapkit.world import islandedit as IE
    c = CASES[case]
    if "sketch" in c:
        tail = IE.command(draft, None, seed=c["seed"], sketch=c["sketch"], dry_run=dry, report=report)
    else:
        tail = IE.command(draft, c["center"], seed=c["seed"], radius=c["radius"], dry_run=dry, report=report)
    return [sys.executable, "-m", "ff9mapkit", "--game", str(J.GAME)] + [str(a) for a in tail] + B9


def main():
    from ff9mapkit.world import draft as D
    side = sys.argv[1]
    kit = L.old_kit() if side == "old" else L.NEW_KIT
    pinned = L.pin(kit)
    want = sys.argv[2:] or list(CASES)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{side}{os.environ.get('MINT_TAG', '')}.json"
    res = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    res["kit"] = pinned
    subprocess.run([sys.executable, "-m", "ff9mapkit", "--help"], cwd=str(kit), env=job_env(),   # bytecode warm
                   capture_output=True)
    for case in want:
        root = OUT / "drafts" / case
        if root.exists():
            shutil.rmtree(root)
        draft = D.ensure_draft(J.SOURCE, game=J.GAME, root=root, disc=9)
        rec = {}
        for kind in ("check", "accept"):
            rep = OUT / f"{side}-{case}-{kind}.json"
            rep.unlink(missing_ok=True)
            t = time.perf_counter()
            r = subprocess.run(argv(case, draft, kind == "check", rep), cwd=str(kit), env=job_env(),
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            w = time.perf_counter() - t
            v = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {}
            rec[kind] = {"s": round(w, 2), "rc": r.returncode, "ok": v.get("ok"),
                         "blocks": len(v.get("blocks") or []), "written": len(v.get("written") or []),
                         "refused": (v.get("refused") or {}).get("message", "")[:200]}
            print(f"{side} {case:5s} {kind:6s} {w:7.1f}s rc={r.returncode} ok={v.get('ok')} "
                  f"blocks={rec[kind]['blocks']} {rec[kind]['refused'][:100]}", flush=True)
            if not v.get("ok"):
                break
        res[case] = rec
        path.write_text(json.dumps(res, indent=1), encoding="utf-8")
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
