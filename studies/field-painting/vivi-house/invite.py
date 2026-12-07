"""Play Vivi's invitation end to end: say no and stay, say yes and go in, walk back out of the door.

    py tools/play.py studies/field-painting/vivi-house/invite.py

Deploy both fields first (31520 the outside, 31521 the room; the room's first deploy needs a relaunch, which
this run is). What it checks is the wiring, not the look: the question opens on talking to Vivi, each answer
does what it says, the room's arrival and exit put the player where the plans say. It takes frames along the
way so the layers can be looked at afterwards.
"""
OUTSIDE, INSIDE = 31520, 31521
BACK_OUT = (85, -754)            # the outside field's arrival 1 (wire_field.py prints it)
VIVI_OUT = (54, -416)
ROOM_ARRIVE = (0, -1350)         # plan_room.ARRIVE in world coordinates
VIVI_IN = (-150, -435)


def near(st, p, r):
    return st.player_x is not None and abs(st.player_x - p[0]) <= r and abs(st.player_z - p[1]) <= r


def ask(g):
    """Walk up to Vivi from the south and talk: returns the open question, or None."""
    g.walk_to(VIVI_OUT[0], VIVI_OUT[1] - 120, tolerance=40, strict=False)      # he stops us at arm's length, facing him
    return g.interact(timeout=8.0)


def pick(g, word):
    opts = g.options()
    i = next((k for k, o in enumerate(opts) if word.lower() in o.lower()), None)
    g.check(i is not None, f"the question offers a row with {word!r}", f"rows {opts}")
    # A Confirm while the question is still typing only finishes the typing, so let it finish, then use the
    # verb that confirms until the GAME took the answer (a plain choose() presses once and hopes).
    g.wait_frames(150)
    g.choose_landed(i if i is not None else len(opts) - 1)
    # his answer is a second window: wait for it to be up before paging, or there is nothing yet to page
    g.wait_for(lambda st: st.dialog_open and not st.choice, timeout=10.0, what="his answer to open")
    return g.advance()


def run(g):
    g.newgame()
    st = g.warp(OUTSIDE, entrance=1)
    g.check(st.field_id == OUTSIDE, "arrived outside Vivi's house", f"field {st.field_id}")
    g.wait_control(timeout=60.0)
    g.wait_frames(60)
    st = g.state
    g.check(near(st, BACK_OUT, 90), "entrance 1 puts the player on the path below the door", f"at ({st.player_x}, {st.player_z})")
    g.calibrate_axes()

    # 1. say no: the question, his answer, and nothing else happens
    box = ask(g)
    g.check(box is not None and bool(box.choice), "talking to Vivi opens a question", repr(box.text[:90]) if box else "nothing opened")
    if box is None:
        return
    g.check("come in" in g.prompt().lower(), "he asks you in", repr(g.prompt()[:120]))
    g.wait_frames(200)
    g.shot("1-the-question")
    pages = pick(g, "later")
    g.check(any("right here" in p for p in pages), "declining gets his answer", repr(pages))
    g.wait_control(timeout=30.0)
    g.wait_frames(45)
    st = g.state
    g.check(st.field_id == OUTSIDE and near(st, (VIVI_OUT[0], VIVI_OUT[1] - 200), 160), "declined: still outside, where you stood",
            f"field {st.field_id} at ({st.player_x}, {st.player_z})")

    # 2. say yes: his answer, then the room
    box = g.interact(timeout=8.0)
    g.check(box is not None and bool(box.choice), "he asks again when talked to again", repr(box.text[:90]) if box else "nothing opened")
    if box is None:
        return
    pages = pick(g, "love")
    g.check(any("brim" in p for p in pages), "accepting gets his answer", repr(pages))
    g.wait_for(lambda s: s.field_id == INSIDE, timeout=40.0, what="the warp into the room")
    g.wait_control(timeout=60.0)
    g.wait_frames(90)
    st = g.state
    g.check(st.field_id == INSIDE and near(st, ROOM_ARRIVE, 90), "accepted: inside, just within the door", f"field {st.field_id} at ({st.player_x}, {st.player_z})")
    g.shot("2-inside-at-the-door")

    # 3. the room: talk to Vivi by the rug, then stand at the back so the hanging pieces draw over the player
    g.calibrate_axes()
    g.walk_to(VIVI_IN[0], VIVI_IN[1] - 120, tolerance=40, strict=False)
    box = g.interact(timeout=8.0)
    g.check(box is not None and "welcome" in box.text.lower(), "Vivi welcomes you inside", repr(box.text[:90]) if box else "nothing opened")
    if box is not None:
        g.wait_frames(200)
        g.shot("3-inside-with-vivi")
        g.advance()
        g.wait_control(timeout=30.0)
    g.walk_to(330, -700, tolerance=60, strict=False)
    g.walk_to(330, -330, tolerance=60, strict=False)
    g.wait_frames(45)
    g.shot("4-inside-at-the-back")

    # 4. out by the door
    g.walk_to(ROOM_ARRIVE[0], ROOM_ARRIVE[1], tolerance=60, strict=False)
    g.walk_to(ROOM_ARRIVE[0], -1800, tolerance=40, strict=False, halt_on_transition=True)
    g.wait_for(lambda s: s.field_id == OUTSIDE, timeout=40.0, what="the door back out")
    g.wait_control(timeout=60.0)
    g.wait_frames(90)
    st = g.state
    g.check(near(st, BACK_OUT, 90), "the door leads back to the path below the house", f"field {st.field_id} at ({st.player_x}, {st.player_z})")
    g.shot("5-back-outside")
