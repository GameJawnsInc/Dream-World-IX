"""WHAT leaves the Game Over screen? Measured, because the recovery ladder got stuck on it.

On 2026-12-02 a core suite run lost `flee_check`'s fight (its escape roll is a few percent a second against a party
that lasts under a minute), the game went to the Game Over screen, and the runner's ladder could not get back to
the title: `close_ui` pressed Cancel six times and waited out its 20 s, the soft-reset chord waited out its 45 s,
and the two scenarios after it were poisoned. Neither rung was wrong about itself. Nothing in the ladder knew this
screen.

Reading the engine gives one answer. `GameOverUI` has a single handler, `OnKeyConfirm`: it fades its panel for a
second and replaces the scene with Title. It has no `OnKeyCancel`, and the soft-reset branch does not fire there.
This scenario settles it against the game, three ways, and proves the ladder's rung (`Session.leave_game_over`):

1. Cancel does NOT leave it.
2. The soft reset does NOT leave it.
3. Confirm DOES, and a Confirm sent the moment the screen is first published is taken too (the rung re-sends only
   against a fresh GameOver read, never on a timer: the title answers Confirm as well).

THE FIGHT IS LOST ON PURPOSE AND FAST. Nothing is pressed, so a level-1 Zidane alone is worn down by scene 67's
Goblin; `timescale` runs the fight at four times speed because the fight is the wait, not the subject. It goes back
to 1 before anything is measured.

    py tools/play.py studies/test-harness/scenarios/gameover_reach.py --field 30801
"""
import time

FIELD = 30801
SCENE = 67
LOSE_WITHIN = 240.0         # real seconds for the party to be wiped at four times speed (about 15 measured)


def _lose(g, field: int) -> float:
    """A fresh game, one fight, nothing pressed: returns the real seconds from the fight's start to the screen."""
    g.newgame()
    g.warp(field)
    g.wait_frames(60)
    g.start_battle(SCENE)
    t0 = time.time()
    g.timescale(4.0)
    try:
        g.wait_for(lambda s: s.ui_state == "GameOver", timeout=LOSE_WITHIN,
                   what="the fight to be lost and the Game Over screen to come up")
    finally:
        g.timescale(1.0)
    return time.time() - t0


def _still_up(g) -> bool:
    return g.state.ui_state == "GameOver"


def run(g, field: int = FIELD):
    g.note("game over: what leaves the screen")

    # --- fight 1: the two keys the ladder already had, then the one it lacked -----------------------------
    took = _lose(g, field)
    st = g.state
    print(f"[gameover] screen up {took:.1f}s after the fight began: result={st.battle_result_name} "
          f"battle.active={st.battle.get('active')} field={st.field_id}")
    g.shot("gameover-00-up")

    for _ in range(3):
        g.press("cancel", 4)
        g.wait_frames(30)
    g.check(_still_up(g), "Cancel does NOT leave the Game Over screen (why close_ui timed out on it)",
            f"ui_state={g.state.ui_state!r} after three Cancels")

    reached = False
    if _still_up(g):
        try:
            g.soft_reset(timeout=8.0)
            reached = True
        except Exception as err:
            print(f"[gameover] soft reset: NO -- {str(err)[:100]}")
    g.check(not reached and _still_up(g),
            "the soft reset does NOT leave the Game Over screen (why the ladder's last rung timed out on it)",
            f"ui_state={g.state.ui_state!r}: {'reached the title -- the engine changed' if reached else 'not answered, as measured'}")

    if _still_up(g):
        t0 = time.time()
        g.press("confirm", 4)
        try:
            g.wait_for(lambda s: s.ui_state == "Title", timeout=20.0, what="Confirm to hand over to the title")
        except Exception as err:
            print(f"[gameover] confirm: {str(err)[:120]}")
        print(f"[gameover] one Confirm on a screen long up: ui_state={g.state.ui_state!r} after {time.time() - t0:.1f}s")
    g.check(g.state.ui_state == "Title", "Confirm DOES leave it, for the title",
            f"ui_state={g.state.ui_state!r}")
    g.wait_frames(30)
    ok, why = g.at_baseline()
    g.check(ok, "and what it leaves is a baseline the next scenario can start from", why)

    # --- fight 2: the rung itself, called the moment the screen is first published ------------------------
    # The screen fades in before it takes a key, so this is the case the rung's re-send exists for. However many
    # presses it took, the proof is the same: the title, reached, and never passed through into a new game.
    took = _lose(g, field)
    t0 = time.time()
    try:
        g.leave_game_over()
        err = None
    except Exception as e:
        err = e
    st = g.state
    print(f"[gameover] leave_game_over at first sight (screen up after {took:.1f}s): ui_state={st.ui_state!r} "
          f"in {time.time() - t0:.1f}s{' -- ' + str(err)[:100] if err else ''}")
    g.check(err is None and st.ui_state == "Title",
            "leave_game_over reaches the title when called the moment the screen appears",
            f"ui_state={st.ui_state!r}" + (f"; {str(err)[:120]}" if err else ""))
    g.wait_frames(30)
    ok, why = g.at_baseline()
    g.check(ok, "and it stopped AT the title (a Confirm too many would have started a game)", why)
    g.shot("gameover-01-title")
