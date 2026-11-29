"""Tests for the seed probe's own arithmetic -- no plugin, no corpus.

    py -m pytest studies/custom-summons/headless/test_seed_probe.py -q
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seed_probe as S                          # noqa: E402


def lcg(s: int, n: int = 1) -> int:
    for _ in range(n):
        s = (s * 1103515245 + 12345) & 0xFFFFFFFF
    return s


def test_the_generator_is_the_ansi_c_one_and_its_first_draw_from_zero_is_zero():
    """THE LAW the probe found: a fresh process starts the state word at 0, and the first value the ANSI
    C LCG yields from 0 is 0 -- so a run from the default state always takes variant 0 on its first roll."""
    assert (S.LCG_A, S.LCG_C) == (1103515245, 12345)
    assert lcg(0) >> 16 == 0
    assert lcg(0, 2) >> 16 != 0


def test_draws_between_counts_steps_on_the_orbit_and_refuses_off_it():
    assert S.draws_between(7, 7) == 0
    assert S.draws_between(0, lcg(0, 452)) == 452
    assert S.draws_between(0, lcg(0, 50), limit=10) == -1


def test_seed_zero_is_the_state_the_dll_loads_with():
    assert S.seed_for(0, 0) == 0 and S.seed_for(0, 1234) == 1234
    seeds = [S.seed_for(i, 0) for i in range(1, 9)]
    assert len(set(seeds)) == 8 and 0 not in seeds and all(0 < s < 1 << 32 for s in seeds)


def test_unstable_names_only_the_reads_some_seed_lacks():
    runs = [{"seed_index": 0, "reads": {"a": 1, "b": 1}},
            {"seed_index": 1, "reads": {"a": 1, "c": 1}},
            {"seed_index": 2, "reads": {"a": 1, "b": 1, "c": 1}}]
    assert S.unstable(runs) == {"b": [0, 2], "c": [1, 2]}
