"""Judge the frames gate_bench.py took: in each, is the gate shut, on its way (picture 1, 2, 3) or open, and never two at once?

    py studies/drawn-motion/bench/read_gate.py <the run's folder>        # .harness-runs/<stamp>-gate_bench
    py studies/drawn-motion/bench/read_gate.py --self-test               # made-up frames with known answers

Each frame's gateway is compared with the scratch room as the game must stack it in every state, from its own files: the four
pictures with the open leaves hidden, the open leaves alone, and ``all``, everything at once, which is how the scene loads and
must never be seen. Only the gateway above a person's head is read, so nobody standing before it is in the way.
"""
import argparse
import json
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from read_frames import K, ROWS, Room, judge, runs, series  # noqa: E402

COPY = HERE.parent / "out" / "gate_door"
STATES = ("shut", "1", "2", "3", "open", "all")
ABOVE = 44                                               # the rows of the gateway read, game px from its top
SLOW = 0.2                                               # gate_bench.SLOW


class Gate(Room):
    def __init__(self, folder=COPY):
        self.dir = folder
        read = lambda kind: tomllib.loads((folder / f"gate_door.{kind}.toml").read_text(encoding="utf-8"))  # noqa: E731
        self.layers = read("scene")["layers"]
        self.rows = {r["name"]: r for r in read("field")["tile_animation"]}
        self.groups = {"gate": self.rows["gate"]}
        self.whole = {s: self.state(s) for s in STATES}
        w, h = self.whole["shut"].size
        self.gray = np.asarray(self.whole["shut"].convert("L").resize((w // K, h // K), Image.BOX), float)
        x, y, bw, bh = self.box("gate")
        self.want = {"gate": {s: np.asarray(im.crop((x * K, y * K, (x + bw) * K, (y + bh) * K)), float)
                              for s, im in self.whole.items()}}

    def box(self, g):
        r = self.rows[g]
        return r["position"][0], r["position"][1], r["size"][0], ABOVE

    def state(self, s):
        """The room as the game stacks it with the gate in state ``s``, the pennant on its first picture."""
        gate, pennant = self.rows["gate"], self.rows["pennant"]
        up = {"shut": [0], "1": [1], "2": [2], "3": [3], "open": [], "all": range(4)}[s]
        rows = [(r["z"], r["image"], r.get("position", (0, 0))) for r in self.layers
                if s in ("open", "all") or "front_leaves" not in r["image"]]
        rows += [(gate["z"], gate["images"][k], gate["position"]) for k in up]
        rows += [(pennant["z"], pennant["images"][0], pennant["position"])]
        im = None
        for _z, path, (x, y) in sorted(rows, key=lambda t: -t[0]):
            p = Image.open(self.dir / path).convert("RGBA")
            if im is None:
                im = Image.new("RGB", p.size)
            im.paste(p, (x * K, y * K), p)
        return im


def follows(got, order):
    """Is ``got`` the states of ``order``, one after the other, none left out and none twice?"""
    return [s for s, _n in got] == list(order)


def self_test():
    gate, bad = Gate(), []
    rng = np.random.default_rng(2)
    for s, im in gate.whole.items():
        x, y = 0, 60
        screen = im.crop((x, y * K, x + 384 * K, (y + ROWS) * K)).resize((1234, 720), Image.BILINEAR)
        dark = np.clip(np.asarray(screen, float) * 0.4 + rng.normal(0, 1.5, (720, 1234, 3)), 0, 255).astype("uint8")
        ax, ay, _fit, _score = gate.align(screen)
        got = judge(gate.patch(Image.fromarray(dark), "gate", (ax, ay)), gate.want["gate"])
        print(f"   {s:5} read as {got[0]:5} misfit {got[1]:.3f}, the next {got[2]:.3f}; the corner {ax:.2f}, {ay:.2f}")
        if got[0] != s or abs(ax - x) > 0.6 or abs(ay - y) > 0.6:
            bad.append(s)
    if follows([["shut", 2], ["2", 2], ["open", 1]], ("shut", "1", "2", "open")):
        bad.append("a picture left out")
    print("self-test:", "PASS" if not bad else f"FAIL {bad}")
    return not bad


def main(folder):
    folder, gate, report, fail = Path(folder), Gate(), {}, 0
    opens, shuts = ("shut", "1", "2", "3", "open"), ("open", "3", "2", "1", "shut")
    for tag, want in (("opening", opens), ("entry_open", ("open",)), ("back", ("open",)), ("closing", shuts),
                      ("entry_shut", ("shut",)), ("again", opens)):
        fs = series(folder, tag)
        if not fs:
            continue
        x, y, fit, score = gate.align(Image.open(fs[-1]).convert("RGB"))     # the view follows him, so each look has its own
        got = [judge(gate.patch(Image.open(f).convert("RGB"), "gate", (x, y)), gate.want["gate"]) for f in fs]
        names = [v[0] for v in got]
        lit = names
        if tag in ("entry_open", "entry_shut", "back"):   # only what is seen once the screen has been black
            last = max(i for i, n in enumerate(names) if n == "black")
            lit = names[last + 1:]
        seen = runs([n for n in lit if n != "dim"])
        t = [f.stat().st_mtime for f in fs]
        ok = follows(seen, want)
        fail += not ok
        on = [i for i, n in enumerate(names) if n in ("1", "2", "3")]
        line = f"{'PASS' if ok else 'FAIL'}  {tag}: " + " ".join(f"{s} x{n}" for s, n in seen)
        if want in (opens, shuts) and on:
            line += f"   on its way {(t[on[-1]] - t[on[0]]) * SLOW * 30:.1f} ticks"
        line += f"   (dim {names.count('dim')}, worst misfit {max((v[1] for v in got if v[0] not in ('dim', 'black')), default=0):.2f}; "
        line += f"the screen's corner {x:.1f}, {y:.1f}, {score:.2f})"
        print(line)
        report[tag] = {"ok": ok, "seen": seen, "names": names}
    (folder / "gate.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return fail


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    sys.exit((0 if self_test() else 1) if a.self_test else main(a.folder))
