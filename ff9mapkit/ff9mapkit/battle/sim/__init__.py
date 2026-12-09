"""A fight simulator: FF9's battle rules run outside the game, to test balance in seconds instead of hours.

- ``rules``   -- the engine's damage and hit formulas, ported script by script (no data, no files)
- ``fight``   -- one battle on the engine's clock: turn gauges, the command queue, statuses
- ``policy``  -- the simulated player (a careful one, a careless one)
- ``report``  -- play it a thousand times and say what usually happens
- ``data``    -- build the party and the enemies from the player's own install

What it is for and what it cannot tell you: ``docs/BATTLE_SIM.md``.
"""
from .fight import Bag, Fight, Fighter, Result, StatusTable, Timing
from .policy import Policy, careful, careless
from .report import PathSummary, Scenario, Summary, run_path, simulate
from .rules import Move, Outcome, perform

__all__ = ["Bag", "Fight", "Fighter", "Result", "StatusTable", "Timing", "Policy", "careful", "careless",
           "PathSummary", "Scenario", "Summary", "run_path", "simulate", "Move", "Outcome", "perform"]
