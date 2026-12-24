"""What a dialog's boxes hold, checked before the dialog closes. No Qt.

A dialog runs its planner on OK, and the step that writes runs the same one again. A refusal is a :class:`BadInput`: it
names the box it came from, so the dialog stays open, puts the cursor there and says what is wrong in plain words
(``Workspace._input_check`` and ``_ok_cancel``)."""
from __future__ import annotations


class BadInput(ValueError):
    """A value a dialog cannot use, plus the KEY of the box it came from (``None`` = no one box: the dialog still stays
    open and says why). A ValueError, so every caller that reports one keeps working."""

    def __init__(self, box, message):
        super().__init__(message)
        self.box = box


def whole_number(value, *, box, what, lo=None, hi=None, default=None, range_why=""):
    """``value`` (a box's text, or an int) as a whole number, or ``default`` when it is blank. Raises
    :class:`BadInput` naming ``what`` -- never Python's own int() text."""
    s = "" if value is None else str(value).strip()
    if not s:
        if default is None:
            raise BadInput(box, f"{what} is empty. Type a whole number.")
        return default
    try:
        n = int(s)
    except ValueError:
        raise BadInput(box, f"{what} must be a whole number, and {s!r} is not one.") from None
    if (lo is not None and n < lo) or (hi is not None and n > hi):
        span = (f"from {lo} to {hi}" if hi is not None else f"{lo} or more") if lo is not None else f"{hi} or less"
        raise BadInput(box, f"{what} must be {span}; {n} is not.{range_why}")
    return n
