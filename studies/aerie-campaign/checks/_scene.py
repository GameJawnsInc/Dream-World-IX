"""Shared by the play_sNN.py scripts: play a scene's windows in order in the game and time the gaps."""
import time


def page(g, marker, tag, report, timeout=120.0):
    t0 = time.time()
    g.wait_for(lambda s: s.dialog_open and marker in s.text.replace("\n", " "), timeout=timeout,
               what=f"the {marker!r} window")
    waited = round(time.time() - t0, 1)
    g.wait_frames(90)                                   # the page types in after it opens
    st = g.state
    report[tag] = {"text": st.text, "waited_s": waited, "shot": str(g.shot(tag))}
    for _ in range(6):
        g.press("confirm")
        g.wait_frames(20)
        s = g.state
        if not (s.dialog_open and marker in s.text.replace("\n", " ")):
            break


def play(g, room, entrance, lines, tag, report):
    """Warp in and close every line in order; returns the seconds from the last line to control coming back."""
    g.send(f"warp {room} {entrance} -1")
    g.wait_for(lambda s: s.field_id == room, timeout=60.0, what=f"field {room} to load")
    for i, marker in enumerate(lines, 1):
        page(g, marker, f"{tag}-{i:02d}", report)
    t0 = time.time()
    g.wait_control(timeout=120.0)
    tail = round(time.time() - t0, 1)
    g.wait_frames(30)
    return tail


def actors(g):
    return [o for o in (g.state.objects or []) if o.get("flags") is not None]
