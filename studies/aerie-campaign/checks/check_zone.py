"""Zone-started scenes, in the game (zone_room.field.toml: what each zone does).

    py tools/deploy_field.py studies/aerie-campaign/checks/zone_room.field.toml --id 31737
    py tools/play.py studies/aerie-campaign/checks/check_zone.py

Checks: the room loads with the player free; standing in the PRESS zone opens nothing; the action button there starts
scene P, control held on every page and back after; pressing there again opens nothing; walking into the WALK zone
starts scene W with no press, control held, back after; walking out and back in opens nothing. Writes
out/check_zone.json.
"""
import json
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))          # THIS worktree's kit, not an installed one

ROOM = 31737
P_CENTRE = (600, -1500)
W_CENTRE = (0, -950)
OUT = HERE / "out" / "check_zone.json"


class Sampler:
    """A pure read of the published state on its own thread: every sample's open page and control."""

    def __init__(self, g):
        self.g, self.rows, self._stop = g, [], threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            try:
                st = self.g.channel.state()
                if st is not None:
                    self.rows.append((bool(st.dialog_open), st.text, bool(st.control)))
            except Exception:                                  # noqa: BLE001 -- a torn read; the next one lands
                pass
            time.sleep(0.05)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join(timeout=2.0)


def close_dialogue(g, tries=8):
    for _ in range(tries):
        if not g.state.dialog_open:
            break
        g.press("confirm")
        g.wait_frames(20)


def watch_scene(g, tag, report, markers, sm):
    """Sit through the scene now on screen (watch_cutscene presses each page), then judge the sampler's rows."""
    lines = g.watch_cutscene(timeout=90.0)
    st = g.wait_control(timeout=20.0)
    on_pages = [(t, c) for o, t, c in sm.rows if o and t and "ZONE CHECK" in t]
    held = [not c for _t, c in on_pages]
    joined = " | ".join([t for t, _c in on_pages] + [str(x) for x in lines])
    report[tag] = {"pages": sorted({t for t, _c in on_pages}), "samples": len(on_pages),
                   "held": all(held), "control_after": bool(st.control), "shot": str(g.shot(f"{tag}-after"))}
    for m in markers:
        g.check(m in joined, f"{tag}: the scene said {m!r}", joined[:300])
    g.check(bool(on_pages) and all(held), f"{tag}: control was held on every sampled page",
            f"{len(on_pages)} samples, {held.count(False)} with control")
    g.check(bool(st.control), f"{tag}: control came back after the scene")


def nothing_opens(g, frames=90):
    """Wait ``frames`` and report whether a window opened or control was taken (False = something did)."""
    for _ in range(frames // 15):
        g.wait_frames(15)
        st = g.state
        if st.dialog_open or not st.control:
            return False
    return True


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    g.warp(ROOM)
    g.wait_frames(30)
    g.check(bool(g.state.control), "the room loads with the player free (no zone scene played on entry)")

    # ---- P: the press zone ------------------------------------------------------------------------------
    g.walk_to(*P_CENTRE, tolerance=60.0, strict=False)
    st = g.state
    report["P-standing"] = {"at": [st.player_x, st.player_z], "shot": str(g.shot("P-0-standing"))}
    g.check(nothing_opens(g), "P: standing in the press zone opens nothing", f"at {report['P-standing']['at']}")
    with Sampler(g) as sm:
        g.press("confirm")
        g.wait_for(lambda s: s.dialog_open and "ZONE CHECK P" in s.text, timeout=10.0, what="scene P")
        g.wait_frames(60)
        g.shot("P-1-scene")
        watch_scene(g, "P-scene", report, ["ZONE CHECK P:", "ZONE CHECK P2:"], sm)
    g.press("confirm")
    g.check(nothing_opens(g), "P: pressing in the zone again opens nothing (P is once)")
    close_dialogue(g)

    # ---- W: the walk zone -------------------------------------------------------------------------------
    with Sampler(g) as sm:
        try:
            g.walk_to(*W_CENTRE, tolerance=60.0, strict=False)
        except Exception as e:                                 # noqa: BLE001 -- the scene takes control mid-walk
            report["W-walk-note"] = repr(e)
        g.wait_for(lambda s: s.dialog_open and "ZONE CHECK W" in s.text, timeout=15.0, what="scene W")
        g.wait_frames(60)
        g.shot("W-1-scene")
        watch_scene(g, "W-scene", report, ["ZONE CHECK W:"], sm)
    g.walk_to(0, -1400, tolerance=80.0, strict=False)          # out of the zone ...
    g.walk_to(*W_CENTRE, tolerance=60.0, strict=False)         # ... and back in
    st = g.state
    report["W-again"] = {"at": [st.player_x, st.player_z], "shot": str(g.shot("W-2-again"))}
    g.check(nothing_opens(g), "W: walking out and back into the zone opens nothing (W is once)",
            f"at {report['W-again']['at']}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
