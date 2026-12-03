"""Does the escape actually ROLL -- and was the recorded reason it did not the RIGHT one?

WHY THIS EXISTS AS ITS OWN SCENARIO. Until s83 rev 4 the harness could not run away from a fight,
and the cause was written up twice before it was measured:

1. "The scene forbids running." FALSE -- scene 67's `btl_scene.Info.Runaway` is true, checked below.
2. "A command menu freezes the ATB that `CheckEscape` requires." ALSO FALSE, and this scenario is
   what settles it. `IsNativeEnableAtb()` in WAIT mode returns
   `CurrentPlayerIndex == -1 || ActiveGroup == "Battle.Command" || ActiveGroup == ""`, so the
   TOP-LEVEL command list -- which is exactly where the trace found the cursor -- leaves the gauge
   ENABLED. Only a submenu (target / ability / item panel) freezes it. The gate was open the whole
   time.

The real cause was the driver re-issuing its hold every 0.8s against a threshold of 1.0 UNBROKEN
seconds, while `HarnessAgent.Schedule` restarted `_downFrame` at `frameCount + 1` and so dropped the
button for the frame each re-issue landed on. `BattleHUD._runCounter` reset in that hole every time,
`btl_sys.CheckEscape(true)` was therefore never reached, and `btl_escape_key` -- set BEFORE the
counter is even tested -- kept Zidane running on screen throughout. Owner-observed: "the flee
animation for a couple of seconds but he didn't actually leave."

So this holds ONCE, continuously, and records what was on screen when the roll landed. The rate is
`200 / avgEnemyLevel * avgPlayerLevel / 16` percent per roll, integer division throughout
(BattleCalculator.cs:358) -- single digits -- which is why it is willing to wait.

THE ODDS, AND WHY THE FIGHT RUNS SLOW WHILE THE KEYS ARE HELD (2026-12-03). The roll is made once per unbroken
REAL second (`BattleHUD.Update` counts `RealTime.deltaTime`) and not while an enemy is acting; the fight itself
runs on game time. On this install scene 67 is a level-5 Goblin against a level-1 Zidane alone: 2 percent a roll,
and at full speed he is dead after about 49 seconds of holding. That is four runs in ten ending in a defeat before
any roll lands, on any engine -- measured on the day the engine base moved, when this scenario failed once in a
core suite run and twice in five, and was read as a possible regression until the arithmetic was done. "Three 60s
windows is ~180 rolls; a red after that is a gate, not luck" was only ever true for a party that lives 180 s.

So the hold runs at `timescale` 0.1 -- the precedent is `coop_follow_race_duo.py` -- which stretches the party's
life tenfold in real seconds and leaves the roll's clock alone; the fight goes back to full speed the moment the
roll wins, so the exit is the real one. The number of windows is sized from the published levels to leave under
half a percent for the dice, and a rate of ZERO (integer division: any enemy thirteen times the party's level) is
said up front instead of held for. A defeat is still reported, as what it is.

    py tools/play.py studies/test-harness/scenarios/flee_check.py --field 30801
"""
import math
import time

FIELD = 30801
SCENE = 67
SLOW = 0.1              # the fight's clock while the bumpers are held (the agent's floor; the roll stays real-time)
WINDOW_S = 60.0         # one hold
ROLLS_PER_WINDOW = 39   # a roll a second, less the stretches an enemy is acting (about a third, measured)
DICE_BUDGET = 0.005     # the chance left for "it never rolled, by luck" over all windows
WINDOWS = (3, 8)        # never fewer than the three it always had, never more than eight minutes of holding


def roll_percent(st) -> int:
    """BattleCalculator.TryEscape's rate for the units now in the fight, with its integer divisions."""
    units = st.battle.get("units") or []
    foes = [int(u.get("level") or 0) for u in units if not u.get("player")]
    party = [int(u.get("level") or 0) for u in units if u.get("player")]
    foe = max(1, sum(foes)) // max(1, len(foes)) or 1
    own = max(1, sum(party)) // max(1, len(party))
    return 200 // foe * own // 16


def windows_for(rate: int) -> int:
    """How many holds leave less than DICE_BUDGET for an unlucky streak at ``rate`` percent a roll."""
    if rate >= 100:
        return WINDOWS[0]
    rolls = math.log(DICE_BUDGET) / math.log(1.0 - rate / 100.0)
    return max(WINDOWS[0], min(WINDOWS[1], math.ceil(rolls / ROLLS_PER_WINDOW)))


def run(g, field: int = FIELD):
    g.note("battle play: the escape rolls")
    g.newgame()
    g.warp(field)
    g.wait_frames(60)
    st = g.start_battle(SCENE)
    g.check(st.can_escape is not False, "this scene permits running at all",
            f"scene_info={st.battle.get('scene_info')}")

    # Wait for a command menu to be OPEN before holding, so the run happens under exactly the
    # condition the ATB-deadlock story said was fatal. If that story were right, nothing below
    # could ever succeed.
    try:
        slot = g.wait_turn(timeout=90.0)
        cursor = g.state.battle_cursor
    except Exception as err:
        slot, cursor = -1, {}
        print(f"[flee] no turn came up before the hold: {err}")
    rate = roll_percent(g.state)
    windows = windows_for(rate) if rate > 0 else 0
    levels = [(u.get("name"), u.get("level")) for u in g.state.battle.get("units") or []]
    print(f"[flee] holding with turn.slot={slot} cursor={cursor}; the roll is {rate}% a second for {levels}: "
          f"up to {windows} hold(s) of {WINDOW_S:.0f}s at timescale {SLOW}")
    if not g.check(rate > 0, "the roll CAN land for this party in this scene",
                   f"200 / enemy level * party level / 16 is {rate} percent for {levels}: with integer division an "
                   f"enemy far above the party makes it zero, and holding would only wait for a defeat"):
        return

    got, held, hp0 = False, 0.0, [u.get("hp") for u in g.state.battle.get("units") or [] if u.get("player")]
    g.timescale(SLOW)
    try:
        for attempt in range(windows):
            t0 = time.time()
            try:
                got = g.flee(timeout=WINDOW_S)
            except Exception as err:
                print(f"[flee] attempt {attempt}: {err}")
                break
            finally:
                held += time.time() - t0
            st = g.state
            print(f"[flee] attempt {attempt}: escaped={got} escaping={st.escaping} "
                  f"turn.slot={st.turn_slot} result={st.battle_result_name}")
            if got or not st.in_battle or st.battle_result != 0:
                break
    finally:
        g.timescale(1.0)            # the exit, and everything after this scenario, at the game's own speed
    st = g.state
    hp1 = [u.get("hp") for u in st.battle.get("units") or [] if u.get("player")]
    print(f"[flee] held {held:.0f}s over {attempt + 1} hold(s); party hp {hp0} -> {hp1}")
    lost = (not got) and st.battle_result_name in ("defeat", "gameover")
    g.check(got, "the party actually runs away (a roll of a few percent per held second)",
            (f"the party was DEFEATED after {held:.0f}s of holding, before a roll landed: the dice and the enemy, "
             f"not the gate ({rate}% a second; see the odds in this file's header)" if lost else
             f"{windows} holds of {WINDOW_S:.0f}s at {rate}% a second leave under {DICE_BUDGET:.1%} for luck, so a "
             f"red here is a gate") + f". held={held:.0f}s result={st.battle_result_name}")

    # ⚠ THE CORRECTION, MEASURED RATHER THAN ARGUED. A menu was open when the hold started, and the
    # roll landed anyway -- so the command menu is not what was blocking the escape. Recorded here
    # because the wrong cause was already written into the docs and the memory once.
    if got:
        g.check(slot >= 0,
                "and it rolled with a command menu OPEN, which the recorded cause said was fatal",
                f"turn.slot was {slot} ({cursor.get('group')!r}) when the hold began; "
                f"IsNativeEnableAtb is true for the top-level command group in WAIT mode")

    # `escaping` is the queued SysEscape -- the roll won. The RESULT lands once the party has
    # finished leaving, and that is the outcome worth asserting: a queued escape that never became
    # one would be a new and much stranger bug.
    try:
        g.wait_for(lambda s: s.battle_result == 4 or not s.in_battle,
                   timeout=45.0, what="the escape to finish and the battle to end")
        ended = g.state.battle_result
    except Exception as err:
        ended = None
        print(f"[flee] the escape queued but the battle did not end: {err}")
    g.check(ended == 4, "and the battle ends in an escape, not merely a queued one",
            f"result={g.state.battle_result_name} ({ended})")
    g.shot("flee-00-after")
