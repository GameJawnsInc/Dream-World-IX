"""One spelling law for the world verbs' placement flags (``world/args.py``): every point or block flag reads
``X,Z`` or ``X Z``, ``--at`` names a world point wherever a verb places by one, and no verb's ``--help`` can crash
a console that is not UTF-8."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from ff9mapkit import cli

KIT = Path(cli.__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def parser():
    return cli.build_parser()


def _parse(parser, argv):
    return parser.parse_args(argv)


# (argv, dest, the value the verb has always been handed)
BOTH = [
    (["world-island", "--mod-folder", "M", "--center", "96,-160"], "center", "96,-160"),
    (["world-island", "--mod-folder", "M", "--center", "96", "-160"], "center", "96,-160"),
    (["world-island", "--mod-folder", "M", "--at", "96", "-160"], "center", "96,-160"),
    (["world-island", "--mod-folder", "M", "--cell", "10,9"], "cell", "10,9"),
    (["world-island", "--mod-folder", "M", "--cell", "10", "9"], "cell", "10,9"),
    (["world-hill", "--mod-folder", "M", "--center", "96,-160"], "center", "96,-160"),
    (["world-hill", "--mod-folder", "M", "--at", "96", "-160", "--height", "4"], "center", "96,-160"),
    (["world-hill", "--mod-folder", "M", "--near", "96", "-160"], "near", "96,-160"),
    (["world-forest", "--mod-folder", "M", "--at", "96.5,-160"], "center", "96.5,-160"),
    (["world-mountain", "--mod-folder", "M", "--center=-4,-160"], "center", "-4,-160"),
    (["world-mountain", "--mod-folder", "M", "--center", "-4", "-160", "--rot", "30"], "center", "-4,-160"),
    (["world-terrain", "--mod-folder", "M", "--radius", "10", "--raise", "2", "--at", "96", "-160"], "at",
     [96.0, -160.0]),
    (["world-terrain", "--mod-folder", "M", "--radius", "10", "--raise", "2", "--at", "96,-160"], "at",
     [96.0, -160.0]),
    (["world-terrain", "--mod-folder", "M", "--radius", "10", "--raise", "2", "--center", "96,-160"], "at",
     [96.0, -160.0]),
    (["world-sink", "--at", "96", "-160", "--dry-run"], "at", [96.0, -160.0]),
    (["world-sink", "--at", "96,-160", "--dry-run"], "at", [96.0, -160.0]),
    (["world-prefab", "desert-peak-isle", "--cell", "10", "9", "--mod-folder", "M"], "cell", "10,9"),
    (["world-prefab", "desert-peak-isle", "--cell", "10,9", "--mod-folder", "M"], "cell", "10,9"),
]


@pytest.mark.parametrize("argv,dest,want", BOTH, ids=[" ".join(a[:1] + a[-3:]) for a, _d, _w in BOTH])
def test_a_placement_flag_reads_either_spelling(parser, argv, dest, want):
    """...and hands the verb the value in the shape it always took: no verb's code, and no recipe row, changes."""
    assert getattr(_parse(parser, argv), dest) == want


@pytest.mark.parametrize("argv", [
    ["world-island", "--mod-folder", "M", "--center", "96"],              # one number
    ["world-island", "--mod-folder", "M", "--center", "96,-160,4"],       # three
    ["world-island", "--mod-folder", "M", "--center", "east,-160"],       # not a number
    ["world-island", "--mod-folder", "M", "--cell", "10,9.5"],            # a block is whole numbers
    ["world-terrain", "--mod-folder", "M", "--radius", "10", "--raise", "2", "--at", "96"],
])
def test_a_pair_that_is_not_two_numbers_is_refused_in_words(parser, argv, capsys):
    with pytest.raises(SystemExit):
        _parse(parser, argv)
    assert "takes two numbers" in capsys.readouterr().err


def test_the_editor_s_commands_parse_to_the_same_rows(parser):
    """The cards build one-token comma points; a hand-typed two-token point is the same recipe row."""
    from ff9mapkit.world import recipe as RC
    a = RC.row_for(["world-hill", "--mod-folder", "M", "--center", "96,-160"])
    b = RC.row_for(["world-hill", "--mod-folder", "M", "--at", "96", "-160"])
    assert a == b == {"table": "hill", "center": [96.0, -160.0]}
    a = RC.row_for(["world-island", "--mod-folder", "M", "--center", "96,-160", "--seed", "5"])
    b = RC.row_for(["world-island", "--mod-folder", "M", "--at", "96", "-160", "--seed", "5"])
    assert a == b == {"table": "island", "center": [96.0, -160.0], "seed": 5.0}


@pytest.mark.parametrize("verb", ["world-entrance", "world-island", "world-terrain"])
def test_help_survives_a_console_that_is_not_utf8(verb):
    """``world-entrance --help`` holds a warning sign; on a cp1252 pipe it raised UnicodeEncodeError and printed a
    traceback in place of the help. ``main`` now makes the streams substitute before the parser can print."""
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONPATH": str(KIT)}
    r = subprocess.run([sys.executable, "-m", "ff9mapkit", verb, "--help"], cwd=str(KIT), env=env,
                       capture_output=True, timeout=120)
    assert r.returncode == 0, r.stderr.decode("cp1252", "replace")[-400:]
    assert b"usage: ff9mapkit " + verb.encode() in r.stdout and b"Traceback" not in r.stderr
