"""The cast scene's hide / show steps, in the game (hide_room.field.toml: what each visit does).

    py tools/deploy_field.py studies/aerie-campaign/checks/hide_room.field.toml --id 31735
    py tools/play.py studies/aerie-campaign/checks/check_hide.py

Reads Steiner's published object (s89 ``objects``: ``flags``, ``shown``, ``coll``) at every window of the scenes,
expecting 5 (drawn, solid to the player, talkable: the engine's Actor default a kit NPC carries) -> 14 (hidden: not
drawn, walked through, no talk) -> 5, takes a frame of each, then checks the two things the flags promise in free play: after ``show`` his talk
works; after a closing ``hide`` the player walks through his spot and a Confirm there opens nothing. A third visit
checks a room load brings him back. Writes out/check_hide.json (gitignored).
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))          # THIS worktree's kit, not an installed one

ROOM = 31735
OUT = HERE / "out" / "check_hide.json"


def steiner(st):
    """Steiner's published object: the only other actor in the room (its own entry; the scene's conductor and
    the watchdog are code entries, not objects)."""
    objs = [o for o in (st.objects or []) if o.get("flags") is not None]
    return objs[0] if len(objs) == 1 else None


def page(g, marker, tag, report, timeout=60.0):
    """Wait for the window carrying ``marker``, let it type out, read Steiner + take a frame, then close it."""
    st = g.wait_for(lambda s: s.dialog_open and marker in s.text, timeout=timeout, what=f"the {marker!r} window")
    g.wait_frames(90)                                   # the page types in after it opens (harness memory)
    st = g.state
    o = steiner(st)
    report[tag] = {"text": st.text, "steiner": o, "objects": st.objects, "shot": str(g.shot(tag))}
    g.press("confirm")
    g.wait_for(lambda s: not (s.dialog_open and marker in s.text), timeout=10.0, what=f"the {marker!r} window to close")
    return o


def close_dialogue(g, tries=6):
    """Close whatever window is up: a page's first Confirm is often dropped while it types (harness memory), so press
    until it is gone, then wait for control."""
    for _ in range(tries):
        if not g.state.dialog_open:
            break
        g.press("confirm")
        g.wait_frames(20)
    g.wait_control(timeout=20.0)


def flags_of(o):
    return None if o is None else o.get("flags")


def enter_into_scene(g, entrance=-1):
    g.send(f"warp {ROOM} {int(entrance)} -1")
    return g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what=f"field {ROOM} to load")


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)

    # ---- visit 1: hide, show -----------------------------------------------------------------------------
    enter_into_scene(g)
    o1 = page(g, "HIDE CHECK 1", "v1-1-standing", report)
    o2 = page(g, "HIDE CHECK 2", "v1-2-steiner-hidden", report)
    o3 = page(g, "HIDE CHECK 3", "v1-3-both-hidden", report)
    o4 = page(g, "HIDE CHECK 4", "v1-4-back", report)
    g.check(flags_of(o1) == 5, "visit 1: before any hide Steiner carries flags 5 (the kit's SHOWN value)",
            f"{o1}")
    g.check(flags_of(o2) == 14, "visit 1: after hide his flags are 14", f"{o2}")
    g.check(o2 is not None and not o2.get("shown"), "visit 1: after hide he is not shown", f"{o2}")
    g.check(flags_of(o3) == 14, "visit 1: he stays hidden while the player is hidden", f"{o3}")
    g.check(flags_of(o4) == 5, "visit 1: after show his flags are 5 again", f"{o4}")
    g.check(o4 is not None and bool(o4.get("shown")), "visit 1: after show he is shown", f"{o4}")
    g.wait_control(timeout=30.0)
    g.wait_frames(30)

    # show restored talk: walk up beside him (west of him, facing east) and press
    sx, sz = o4["x"], o4["z"]
    g.walk_to(sx - 140, sz, tolerance=30.0, strict=False)
    g.walk("right", 2)
    talk = g.interact()
    report["v1-talk"] = {"text": None if talk is None else talk.text, "shot": str(g.shot("v1-5-talk"))}
    g.check(talk is not None and "HIDE CHECK TALK" in talk.text, "visit 1: after show Steiner talks again",
            f"{report['v1-talk']['text']!r}")
    close_dialogue(g)

    # ---- visit 2: the companion falls in behind and stays hidden --------------------------------------
    enter_into_scene(g)
    o5 = page(g, "HIDE CHECK 5", "v2-1-before-hide", report)
    g.wait_control(timeout=30.0)
    g.wait_frames(30)
    st = g.state
    o6 = steiner(st)
    report["v2-after"] = {"steiner": o6, "player": [st.player_x, st.player_z], "shot": str(g.shot("v2-2-hidden"))}
    g.check(flags_of(o5) == 5, "visit 2: Steiner is shown while he speaks", f"{o5}")
    g.check(flags_of(o6) == 14, "visit 2: after the closing hide his flags stay 14 in free play", f"{o6}")
    g.check(o6 is not None and o6.get("coll") is False, "visit 2: the harness reads him as walk-through",
            f"{o6}")
    # walk the player onto his spot: a solid body would hold him ~r away
    hx, hz = o6["x"], o6["z"]
    g.walk_to(hx, hz, tolerance=30.0, strict=False)
    st = g.state
    dist = math.hypot(st.player_x - hx, st.player_z - hz)
    report["v2-walk"] = {"to": [hx, hz], "at": [st.player_x, st.player_z], "dist": dist,
                         "shot": str(g.shot("v2-3-on-his-spot"))}
    g.check(dist < 60.0, "visit 2: the player walks onto the hidden actor's spot (no collision)",
            f"{dist:.0f} u from it")
    talk2 = g.interact()
    report["v2-talk"] = None if talk2 is None else talk2.text
    g.check(talk2 is None, "visit 2: a Confirm on the hidden actor's spot opens nothing (no talk)",
            f"{report['v2-talk']!r}")
    close_dialogue(g)

    # ---- visit 3: a room load brings him back ---------------------------------------------------------
    g.warp(ROOM)
    g.wait_frames(60)
    o7 = steiner(g.state)
    report["v3"] = {"steiner": o7, "shot": str(g.shot("v3-reloaded"))}
    g.check(flags_of(o7) == 5, "visit 3: after a room load he is back in view (flags 5)", f"{o7}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
