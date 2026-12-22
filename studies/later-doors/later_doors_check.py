"""`[[gateway]] later` and `[[cutscene]] then_entrance` in game, on benches 30971-30973 (bench/*.field.toml).

What has to hold, walked rather than read:

* one door, three stages of the story: to 30972 at first, to 30973 once a flag is set IN THE ROOM (no reload), and to
  30973 by another entrance once the next one is (the first still set);
* with the door's other keys: shut and saying so while its own gate is, its on-exit write made whichever way it leads;
* a scene that names its entrance lands there, though the last door used points elsewhere; the same scene naming none
  lands where that door points;
* THE CONTROL, the form Check warns about: two doors on one spot under opposite gates. If both stages of that pair led
  somewhere, `later` would not be needed and the docs would be wrong.

    py tools/play.py studies/later-doors/later_doors_check.py --field 30971

35 of 35 in 121 s, every arrival 0 units off its row; the old pair led nowhere before its flag and to 30973 after.
"""
from ff9mapkit.content.doorface import region_contains

HUB, FIRST, LATER = 30971, 30972, 30973
BELLS, DAWN, KEY, PASSED, OLD = 8991, 8992, 8993, 8994, 8995
ARRIVE = {1: (-700, -500), 2: (700, -500), 3: (-700, -1350), 4: (700, -1350)}      # both destinations' rows
NORTH, EAST, WEST = (0, -220), (880, -850), (-880, -850)
WEST_ZONE = [(-1000, -700), (-1000, -1000), (-750, -1000), (-750, -700)]
NAMED, UNNAMED = (-550, -1450), (550, -1450)
NEAR = 60.0                                   # an arrival is a placement, not a walk: it lands on the row


def _hub(g):
    """Back to the hub's spawn, with the axes measured there."""
    g.warp(HUB)
    g.wait_frames(45)
    g.calibrate_axes()


def _go(g, *points):
    for x, z in points:
        g.walk_to(x, z, strict=False, halt_on_transition=True)


def _lands(g, field, entrance, label, shot=None):
    """The transition ends in ``field``, with the party standing on the arrival row for ``entrance``."""
    st = g.wait_for(lambda s: s.field_id != HUB and s.control, timeout=40, what=f"{label}: a room behind the door")
    g.wait_frames(20)
    st = g.state
    want = ARRIVE[entrance]
    off = {e: ((st.player_x - x) ** 2 + (st.player_z - z) ** 2) ** 0.5 for e, (x, z) in ARRIVE.items()}
    at = min(off, key=off.get)
    g.check(st.field_id == field, f"{label}: leads to {field}", f"field {st.field_id}")
    g.check(at == entrance and off[entrance] <= NEAR, f"{label}: arrives at entrance {entrance}",
            f"at {st.pos}, row {entrance} is {want}, nearest row {at} ({off[at]:.0f}u)")
    if shot:
        g.shot(shot)


def _back(g):
    """Out by the destination's own door, which writes entrance 4: the last door used, from here on."""
    g.calibrate_axes()
    x = g.state.player_x
    _go(g, (x, -850), (0, -850), NORTH)
    g.wait_for(lambda s: s.field_id == HUB and s.control, timeout=40, what="back in the hub")
    g.wait_frames(45)
    g.calibrate_axes()


def _close_dialog(g, budget=8):
    for _ in range(budget):
        if not g.state.dialog_open:
            return True
        g.press("confirm")
        g.wait_frames(20)
    return not g.state.dialog_open


def _scene(g, spot, line, entrance, label):
    _go(g, (spot[0], -850), spot)
    g.check(g.expect_text(line, timeout=15), f"{label}: the scene plays")
    g.wait_frames(150)                                   # the window types its page in
    g.shot(f"scene-{label.split()[0]}")
    g.check(_close_dialog(g), f"{label}: its line closes")
    _lands(g, LATER, entrance, label, shot=f"after-{label.split()[0]}")


def run(g, field: int = HUB):
    g.note("later_doors_check: one door that turns with the story; a scene that names its arrival")
    g.newgame()
    g.watch(BELLS, DAWN, KEY, PASSED, OLD)
    _hub(g)
    mark = g.log_mark()
    g.shot("hub")
    for bit in (BELLS, DAWN, KEY, PASSED, OLD):
        g.check(g.state.flag(bit) in (False, 0, None), f"flag {bit} starts clear")

    # --- one door, three stages; each flag raised while standing in the room
    _go(g, NORTH)
    _lands(g, FIRST, 2, "north, before", shot="north-1-before")
    _back(g)
    g.flag(BELLS, True)
    g.wait_frames(10)
    _go(g, NORTH)
    _lands(g, LATER, 2, "north, bells down", shot="north-2-bells")
    _back(g)
    g.flag(DAWN, True)
    g.wait_frames(10)
    _go(g, NORTH)
    _lands(g, LATER, 4, "north, dawn (both flags set)", shot="north-3-dawn")

    # --- the gated door: shut whatever it would lead to; its write goes with either destination
    _back(g)
    _go(g, EAST)
    g.check(g.expect_text("It's locked.", timeout=10), "east, no key: says it is locked, though bells_down is set")
    g.wait_frames(90)
    g.shot("east-locked")
    g.check(_close_dialog(g), "east, no key: the line closes")
    g.wait_for(lambda s: s.control, timeout=20, what="east: control back after the turn-back")
    g.check(g.state.field_id == HUB and not g.state.flag(PASSED), "east, no key: no warp and nothing written",
            f"field {g.state.field_id}, passed {g.state.flag(PASSED)}")
    g.flag(KEY, True)
    _hub(g)
    _go(g, EAST)
    _lands(g, LATER, 1, "east, key and bells", shot="east-later")
    g.check(bool(g.state.flag(PASSED)), "east, key and bells: the on-exit flag is written on the later way out")
    g.flag(PASSED, False)
    g.flag(BELLS, False)
    g.flag(DAWN, False)
    _hub(g)
    _go(g, EAST)
    _lands(g, FIRST, 1, "east, key alone")
    g.check(bool(g.state.flag(PASSED)), "east, key alone: ...and on the first one")

    # --- the scenes. The last door used writes entrance 4, so 3 can only come from the scene
    _back(g)
    _scene(g, NAMED, "names entrance three", 3, "named scene")
    _back(g)
    _scene(g, UNNAMED, "names none", 4, "unnamed scene (lands where the last door points)")

    # --- the control: two doors on one spot, opposite gates
    led = {}
    for state in (False, True):
        g.flag(OLD, state)
        _hub(g)
        _go(g, WEST)
        g.wait_frames(150)
        st = g.state
        inside = st.field_id == HUB and region_contains(st.player_x, st.player_z, WEST_ZONE)
        led[state] = None if inside and st.control else st.field_id
        g.check(inside or st.field_id in (FIRST, LATER), f"old form, flag {state}: he reached the doors",
                f"field {st.field_id} at {st.pos}")
        g.shot(f"old-form-{'set' if state else 'clear'}")
        if st.field_id != HUB:
            g.wait_for(lambda s: s.control, timeout=40, what="old form: the room behind it")
    g.check(sorted(v is None for v in led.values()) == [False, True],
            "old form: one of the two doors is dead, the shut one answers for both", f"led to {led}")
    thrown = g.exceptions_since(mark)
    g.check(not thrown, "no engine exception was thrown on the whole walk", "; ".join(map(str, thrown[:5])))
