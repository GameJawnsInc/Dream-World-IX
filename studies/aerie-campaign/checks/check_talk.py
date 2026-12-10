"""Talk-started scenes, in the game (talk_room.field.toml: what each visit does).

    py tools/deploy_field.py studies/aerie-campaign/checks/talk_room.field.toml --id 31736
    py tools/play.py studies/aerie-campaign/checks/check_talk.py

Checks: the room loads with the player free (no entry scene); a talk to Hilde starts scene A, control stays held
through every page of it and comes back after; a second talk gets her own line (A is once, B not yet offered); after
a room load the talk starts B; a last talk gets her own line again. Frames of each page. Writes out/check_talk.json.
"""
import json
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))          # THIS worktree's kit, not an installed one

ROOM = 31736
OUT = HERE / "out" / "check_talk.json"


def hilde(st):
    objs = [o for o in (st.objects or []) if o.get("flags") is not None]
    return objs[0] if len(objs) == 1 else None


def close_dialogue(g, tries=8):
    for _ in range(tries):
        if not g.state.dialog_open:
            break
        g.press("confirm")
        g.wait_frames(20)


def step_beside(g):
    """Walk up beside Hilde (west of her) and face her."""
    h = hilde(g.state)
    g.walk_to(h["x"] - 140, h["z"], tolerance=30.0, strict=False)
    g.walk("right", 2)


def talk(g, tag, report):
    """Press Confirm beside her and read what opened: the page text, control, a frame."""
    st = g.interact()
    if st is None:
        report[tag] = {"text": None}
        return None
    g.wait_frames(90)
    st = g.state
    report[tag] = {"text": st.text, "control": bool(st.control), "shot": str(g.shot(tag))}
    return st


class Sampler:
    """Reads the published state on its own thread (a pure read; it sends nothing): every sample's open page and
    control, so a whole scene can be judged afterwards (the pattern of check_rooms.py)."""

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


def scene_pages(g, first, tag, report, markers):
    """Sit through a talk scene from its first page with the harness's own watch_cutscene (it presses each page
    and waits out the gestures between them), sampling all through: control must be held on every page of the
    scene and come back after."""
    with Sampler(g) as sm:
        lines = g.watch_cutscene(timeout=90.0)
        st = g.wait_control(timeout=20.0)
    pages = [first.text] + [str(x) for x in lines]
    on_pages = [(t, c) for o, t, c in sm.rows if o and t and "TALK CHECK" in t]
    held = [not c for _t, c in on_pages]
    report[tag] = {"pages": pages, "page_samples": len(on_pages), "held_on_each_page": all(held),
                   "control_after": bool(st.control), "shot": str(g.shot(f"{tag}-after"))}
    joined = " | ".join(pages)
    for m in markers:
        g.check(m in joined, f"{tag}: the scene said {m!r}", joined[:300])
    g.check(bool(on_pages) and all(held), f"{tag}: control was held on every sampled page of the scene",
            f"{len(on_pages)} samples, {held.count(False)} with control")
    g.check(bool(st.control), f"{tag}: control came back after the scene", "")


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)

    # ---- visit 1 ---------------------------------------------------------------------------------------
    g.warp(ROOM)                                             # waits for control: no entry scene holds it
    g.wait_frames(30)
    st = g.state
    report["v1-entry"] = {"control": bool(st.control), "shot": str(g.shot("v1-0-entry"))}
    g.check(bool(st.control), "visit 1: the room loads with the player free (the talk scene did not play on entry)")
    step_beside(g)
    a = talk(g, "v1-1-talk", report)
    g.check(a is not None and "TALK CHECK A:" in a.text, "visit 1: the first talk starts scene A",
            f"{report['v1-1-talk'].get('text')!r}")
    if a is not None and "TALK CHECK A" in a.text:
        scene_pages(g, a, "v1-scene-A", report, ["TALK CHECK A:", "TALK CHECK A2:"])
    else:
        close_dialogue(g)
    step_beside(g)
    own = talk(g, "v1-2-talk-again", report)
    g.check(own is not None and "TALK CHECK OWN" in own.text,
            "visit 1: a second talk gets her own line (A played once; B is not offered before a load)",
            f"{report['v1-2-talk-again'].get('text')!r}")
    close_dialogue(g)
    g.wait_control(timeout=20.0)

    # ---- visit 2 ---------------------------------------------------------------------------------------
    g.warp(ROOM)
    g.wait_frames(30)
    step_beside(g)
    b = talk(g, "v2-1-talk", report)
    g.check(b is not None and "TALK CHECK B" in b.text, "visit 2: after a load the talk starts scene B",
            f"{report['v2-1-talk'].get('text')!r}")
    if b is not None and "TALK CHECK B" in b.text:
        scene_pages(g, b, "v2-scene-B", report, ["TALK CHECK B"])
    else:
        close_dialogue(g)
    step_beside(g)
    own2 = talk(g, "v2-2-talk-again", report)
    g.check(own2 is not None and "TALK CHECK OWN" in own2.text, "visit 2: then her own line again",
            f"{report['v2-2-talk-again'].get('text')!r}")
    close_dialogue(g)
    g.wait_control(timeout=20.0)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
