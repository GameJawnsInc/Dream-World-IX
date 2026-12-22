"""STOCK'S FLAGS, for the timing: 851, the North Gate, whose far flags are eight pictures at 128 like our pennant.

    py tools/play.py studies/drawn-motion/bench/stock_flags.py
    py studies/drawn-motion/bench/read_frames.py <the run's folder>

Nothing is changed: a new game (its saves are sandboxed) goes to the stock room and looks. The room opens with a conversation,
so nothing here waits for control. The room is looked at once at the game's own speed and once slowed, like the pennant.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pennant_bench import SLOW, look  # noqa: E402

STOCK = 851


def run(g):
    g.newgame()
    g.send(f"warp {STOCK} -1 -1")                        # not g.warp(): that one waits for control
    st = g.wait_for(lambda s: s.field_id == STOCK, timeout=60.0, what="the North Gate")
    g.wait_frames(240)
    g.shot("stock_room")
    g.timescale(SLOW)
    try:
        look(g, "stock", 120)
    finally:
        g.timescale(1.0)
    g.check(g.state.field_id == STOCK, "still in the North Gate", f"field {st.field_id}")
