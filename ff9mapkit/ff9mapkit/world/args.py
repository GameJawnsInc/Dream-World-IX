"""One spelling law for the world verbs' placement flags.

The world verbs grew one at a time and each spelled a point its own way: ``world-island --center 96,-160`` (one
token, a comma), ``world-terrain --at 96 -160`` (two tokens), ``world-sink --at 96 -160``, ``world-prefab --cell
10,9``. Moving between them meant re-reading ``--help`` for which spelling this verb wanted, and the wrong one died
in argparse with "expected one argument".

:class:`PairArg` reads EITHER spelling for every such flag -- ``X,Z`` or ``X Z`` -- and hands the verb the value in
the shape it always took (the comma string, or the two-number list), so no verb's code and no recipe row changes.
``--at`` names a world point on every verb that places by one (an alias of the relief verbs' and the island's
``--center``).

A LEADING MINUS. argparse reads a token that starts with ``-`` and is not a plain number as a flag, so a comma pair
whose first number is negative must be written ``--center=-4,-160`` (or with a space: ``--center -4 -160``). The
world's x runs 0 to 1536 and the editor folds every centre into it, so this only meets a hand-typed point west of
the seam.
"""
from __future__ import annotations

import argparse


class PairArg(argparse.Action):
    """Two numbers, spelled ``A,B`` or ``A B``. ``pair=float`` or ``int`` stores ``[a, b]`` (what ``nargs=2`` gave);
    ``pair=None`` stores the string ``"A,B"`` (what a one-token comma flag gave), its numbers checked by ``check``."""

    def __init__(self, option_strings, dest, *, pair=None, check=float, **kw):
        kw.pop("nargs", None)
        kw.pop("type", None)
        self.pair, self.check = pair, check
        super().__init__(option_strings, dest, nargs="+", **kw)

    def __call__(self, parser, namespace, values, option_string=None):
        toks = [t.strip() for v in values for t in str(v).split(",") if t.strip()]
        what = self.metavar if isinstance(self.metavar, str) else "X,Z"
        if len(toks) != 2:
            parser.error(f"{option_string} takes two numbers ({what}, or the two with a space between), not "
                         f"{' '.join(str(v) for v in values)!r}")
        try:
            nums = [(self.pair or self.check)(t) for t in toks]
        except ValueError:
            parser.error(f"{option_string} takes two numbers ({what}), not {' '.join(str(v) for v in values)!r}")
        setattr(namespace, self.dest, nums if self.pair is not None else ",".join(toks))
