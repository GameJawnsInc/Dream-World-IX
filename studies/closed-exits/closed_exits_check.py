"""Closed exits (`[[gateway]] blocked`) in game, on bench 30998 (bench/closed_exits.field.toml).

What a closed exit must do, by stock Dali's own example: the player walks in, control goes, he says the
line, turns and walks back out of the zone, control comes back, and nothing warps or fires again. A gated
one must say it's locked while its flag is clear and warp once the flag is set. The west exit is the
control: an ordinary open exit on the same bench, so a bench whose exits never fire cannot pass this.

    py tools/play.py studies/closed-exits/closed_exits_check.py --field 30998
"""
from ff9mapkit.content.doorface import region_contains

FIELD = 30998
SPAWN = (0, -800)
KEY_FLAG = 8990
NEAR = 70.0        # how close to the predicted walk-back point counts (a MovePC step is ~30u; the walk ends within one)

NORTH = dict(name="north", into=(0, -220), line="Not that way.", back=(0, -440),
             zone=[(-200, -100), (200, -100), (200, -350), (-200, -350)])
EAST = dict(name="east", into=(880, -850), line="It's locked.", back=(660, -850),
            zone=[(1000, -1000), (1000, -700), (750, -700), (750, -1000)])
WEST = dict(name="west", into=(-880, -850),
            zone=[(-1000, -700), (-1000, -1000), (-750, -1000), (-750, -700)])


def _home(g):
    g.warp(FIELD)
    g.wait_frames(45)
    g.calibrate_axes()


def _walk_in(g, ex):
    """Walk toward a point inside the exit; the walk stops the moment the exit takes control."""
    g.walk_to(ex["into"][0], ex["into"][1], strict=False, halt_on_transition=True)


def _close_dialog(g, budget=8):
    for _ in range(budget):
        if not g.state.dialog_open:
            return True
        g.press("confirm")
        g.wait_frames(20)
    return not g.state.dialog_open


def _turned_back(g, ex):
    tag = ex["name"]
    _walk_in(g, ex)
    g.check(g.expect_text(ex["line"], timeout=10), f"{tag}: walking in shows the line {ex['line']!r}")
    g.shot(f"{tag}-line")
    g.wait_frames(90)                                  # let the walk-back run under the window
    g.check(_close_dialog(g), f"{tag}: the line closes on Confirm")
    st = g.wait_for(lambda s: s.control, timeout=20, what=f"{tag}: control back after the turn-back")
    g.wait_frames(60)                                  # nothing may fire again once he stands outside
    st = g.state
    bx, bz = ex["back"]
    d = ((st.player_x - bx) ** 2 + (st.player_z - bz) ** 2) ** 0.5
    g.check(st.field_id == FIELD, f"{tag}: no warp -- still on the bench", f"field {st.field_id}")
    g.check(st.control and not st.dialog_open, f"{tag}: control is back and stays back", repr(st))
    g.check(d <= NEAR, f"{tag}: he ends at the walk-back point",
            f"at {st.pos}, predicted ({bx}, {bz}), {d:.0f}u off")
    g.check(not region_contains(st.player_x, st.player_z, ex["zone"]), f"{tag}: he ends outside the zone",
            f"at {st.pos}")
    g.shot(f"{tag}-after")


def _warps_home(g, ex, label):
    """Walk into an exit that should be OPEN; it warps back into this room, landing at the spawn."""
    _walk_in(g, ex)
    st = g.wait_for(lambda s: s.control and s.field_id == FIELD
                    and ((s.player_x - SPAWN[0]) ** 2 + (s.player_z - SPAWN[1]) ** 2) ** 0.5 < 150,
                    timeout=30, what=f"{label}: the warp lands at the spawn")
    g.check(True, f"{label}: the exit warped (landed at the spawn {st.pos})")
    g.check(not g.state.dialog_open, f"{label}: no line was shown")


def run(g, field: int = FIELD):
    g.note("closed_exits_check: blocked gateways turn the player back; open ones still warp")
    g.newgame()
    g.watch(KEY_FLAG)
    _home(g)
    g.check(g.state.flag(KEY_FLAG) in (False, 0, None), "the key flag starts clear")

    _turned_back(g, NORTH)                            # always closed

    _home(g)
    _turned_back(g, EAST)                             # gated: closed while the flag is clear

    _home(g)
    _warps_home(g, WEST, "west (open control)")

    _home(g)
    g.flag(KEY_FLAG, True)
    g.wait_frames(10)
    _warps_home(g, EAST, "east once the key flag is set")
