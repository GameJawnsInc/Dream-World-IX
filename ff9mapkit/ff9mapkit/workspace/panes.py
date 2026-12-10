"""What each Workspace tab keeps in its side panes -- redesign direction C, "tabs own the side panes".

The central splitter is ``[left | documents | right]``. Until this module both outer panes were the
SAME on every tab: the project tree and the Inspector, 300 + 240 px of a 1280 window. A tab whose
subject is a canvas (Place) or a rule ladder (Behavior) worked in whatever was left, beside a full
tree it never reads and an Inspector describing a row it does not show. Now every tab DECLARES what
its outer panes hold, and the shell swaps them on a tab change.

Pure and PySide6-free on purpose: the shell owns the widgets, this owns the decisions, so the tests
that pin the decisions run headless and cannot be fooled by the offscreen font DB.

The vocabulary:

* ``TREE`` -- the project navigator: every row of every field. The Editor's index.
* ``SWITCHER`` -- a narrow list of the open project's FIELDS. A tab that renders one whole field
  needs to choose WHICH field, never to see its rows.
* ``INSPECTOR`` -- the ordinary card for the selected row.
* ``INSTRUMENTS`` -- the tab's own column (its ``.instruments``: Problems, Compile, Staging...),
  docked where the card sits. Only a document that HAS such a column may declare it.
* ``None`` -- the tab wants nothing there. The pane starts SHUT, and only shut: its handle stays,
  so a drag still opens it, onto the classic content (a collapsed pane whose handle is gone can
  never come back -- the round-7 a11y lesson).
"""
from __future__ import annotations

from dataclasses import dataclass

TREE = "tree"
SWITCHER = "switcher"
INSPECTOR = "inspector"
INSTRUMENTS = "instruments"

LEFT_KINDS = (TREE, SWITCHER, None)
RIGHT_KINDS = (INSPECTOR, INSTRUMENTS, None)

# The classic layout's default, in px: [tree, documents, inspector]. Kept exactly as it was so a
# layout persisted before this module still means what it meant (round 7 chose it, and
# "much better" closed that report).
CLASSIC_SPLIT = (300, 640, 240)

# The new panes' defaults are in TEXT units, not px: a px constant cannot hear the CALIBRE dial.
# The shell turns them into px with the live font (``ch_px`` = the average character width).
SWITCHER_CH = (12, 24)    # (floor, ceiling) of the switcher's default, in average characters; the
#                           default itself is the list's own widest row (name + icon + padding)
INSTRUMENTS_CH = 25       # the instruments column: its widest control is a ~14-char button label
# Direction B: the Editor's page is the field's room with the selected row's form BESIDE it. The form's
# default share, in text units: wide enough for a label column and an input a coordinate pair fits in,
# and no wider -- the room is the point of the page, so it takes every pixel the form does not.
ROOM_FORM_CH = 56
ROOM_FORM_MAX = 0.55      # ...and never more than this share of the page, however large the text


def room_form_width(page_px: int, ch_px: float, floor_px: int = 0) -> int:
    """The form's default width beside the room: ``ROOM_FORM_CH`` characters, held under
    ``ROOM_FORM_MAX`` of the page and over the form's own floor (never under its floor: a form cut
    narrower than its widest row scrolls sideways, which is worse than a smaller room)."""
    want = int(round(ROOM_FORM_CH * ch_px))
    return max(int(floor_px), min(want, int(page_px * ROOM_FORM_MAX)))


def key_ok(key) -> bool:
    """A persistence key is a short lowercase name -- it is written into prefs.json, and a key a
    corrupt file invents must not be able to grow the file without bound."""
    return (isinstance(key, str) and 0 < len(key) <= 24
            and all(c.isascii() and (c.islower() or c.isdigit() or c == "_") for c in key))


@dataclass(frozen=True)
class PaneSpec:
    """One tab's declaration: what its left and right panes hold, and the key its sizes persist
    under. Tabs that share a key share their sizes (the classic tabs are one layout, so dragging
    the tree on the Editor does not leave the Map's tree where it was)."""

    left: str | None
    right: str | None
    key: str

    def __post_init__(self):
        if self.left not in LEFT_KINDS:
            raise ValueError(f"left pane kind {self.left!r} (know {LEFT_KINDS})")
        if self.right not in RIGHT_KINDS:
            raise ValueError(f"right pane kind {self.right!r} (know {RIGHT_KINDS})")
        if not key_ok(self.key):
            raise ValueError(f"pane key {self.key!r} is not a short lowercase name")


CLASSIC = PaneSpec(TREE, INSPECTOR, "classic")

# EVERY tab, by the shell's tab id. A tab missing here is a tab nobody decided about, and the shell's
# fence fails on it (test_workspace_panes) -- the classic layout is a declaration, not a fallback.
def _solo(key: str) -> PaneSpec:
    """A tab that works on no field of the open project: both outer panes start SHUT (their handles
    stay, so a drag still opens either one, and that tab remembers it)."""
    return PaneSpec(None, None, key)


TAB_SPECS: dict[str, PaneSpec] = {
    # The FIELD tabs. The Editor and the Map work THROUGH the project's fields row by row -- the tree is
    # the Editor's index, and the Map highlights the selected member while the card describes it.
    # Direction B, "the room is the editor": the Editor's page is now the field's ROOM with the selected
    # row's form beside it, so the form sits where the card sat and the card starts shut (its handle
    # stays: one drag brings the Inspector back, onto the classic card).
    "editor": PaneSpec(TREE, None, "editor"),
    "map": CLASSIC,
    # The FIELD-RENDERING tabs. Each draws one whole field, so the tree shrinks to a switcher. (Place was
    # one, until it retired into the Editor's room -- direction B rung 2.)
    "behavior": PaneSpec(SWITCHER, INSTRUMENTS, "behavior"),  # Problems / Walkability / Compile
    "cutscene": PaneSpec(SWITCHER, INSTRUMENTS, "cutscene"),  # Problems / Staging / Open .toml
    "trace": PaneSpec(SWITCHER, INSTRUMENTS, "trace"),        # the session summary (T41)
    # Every tab that works on no field of the open project gives both panes back (the owner's call):
    # the landing page, forking a real room, the plan-view composer, the overworld, battles, summons,
    # the install's models and sounds, deploy, the save editors and co-op. Each keeps its own sizes.
    "home": _solo("home"), "import": _solo("import"), "floorplan": _solo("floorplan"),
    "world": _solo("world"), "battle": _solo("battle"), "summons": _solo("summons"),
    "models": _solo("models"), "sounds": _solo("sounds"), "build": _solo("build"),
    "story": _solo("story"), "items": _solo("items"), "coop": _solo("coop"),
    # The Screenplay reads the whole campaign's story.toml, no one field: its outline and room column are its own.
    "screenplay": _solo("screenplay"),
}


def switcher_width(row_px: int, ch_px: float) -> int:
    """The switcher's default width: its widest ROW as the list itself measures it (the name, the
    type icon and the style's padding -- a character count under-reads capitals, and the first cut's
    "BGLADE" elided to an icon and "..."), clamped to ``SWITCHER_CH`` in text units so one long
    field name cannot take the pane back and an empty list still has room for its one-line teach."""
    lo, hi = SWITCHER_CH
    return int(max(lo * ch_px, min(hi * ch_px, row_px)))


def switcher_floor(row_px: int, ch_px: float) -> int:
    """The narrowest the FIT may take the switcher: its widest row, or ``SWITCHER_CH[0]`` characters if
    that is less. The list widget itself would go to ~60 px, where a row is an icon and an ellipsis --
    a switcher nobody can read is not a switcher (measured: Cutscene at 1000 px / 125 %). So a short
    budget is taken from the instruments first, whose buttons elide with their full label kept."""
    return int(min(row_px, SWITCHER_CH[0] * ch_px)) if row_px > 0 else 0


def default_sizes(spec: PaneSpec, ch_px: float, switcher_px: int = 0) -> list[int]:
    """The px request for a tab nobody has dragged: ``[left, documents, right]``.

    The middle value is nominal -- the documents pane holds the splitter's stretch, so it absorbs
    whatever the outer two leave. A ``None`` pane asks for 0: shut, its handle still there.
    ``switcher_px`` is the switcher's widest row (``switcher_width`` clamps it)."""
    left = {TREE: CLASSIC_SPLIT[0], None: 0}.get(spec.left)
    if left is None:                                   # SWITCHER
        left = switcher_width(switcher_px, ch_px)
    right = {INSPECTOR: CLASSIC_SPLIT[2], None: 0}.get(spec.right)
    if right is None:                                  # INSTRUMENTS
        right = int(round(INSTRUMENTS_CH * ch_px))
    return [left, CLASSIC_SPLIT[1], right]


def repair(sizes, floors, default) -> list[int]:
    """A SQUEEZE IS NOT A PREFERENCE (round 7's law, now per tab).

    A pane within 2 px of its floor is what a too-narrow window leaves behind -- there is no width
    there to have chosen -- so the whole record falls back to ``default``. A pane at EXACTLY 0 is
    the opposite: the user dragged it shut (or the tab declared it shut), and that is kept. Hence
    ``0 < size <= floor + 2``. ``floors`` is ``(left, right)``, READ at runtime by the caller (the
    floors are font-dependent; a literal here would be right at one scale only)."""
    if not isinstance(sizes, (list, tuple)) or len(sizes) != 3:
        return list(default)
    for side, floor in ((0, floors[0]), (2, floors[1])):
        if 0 < sizes[side] <= floor + 2:
            return list(default)
    return [int(x) for x in sizes]


def fit(left: int, right: int, budget: int, floors) -> tuple[int, int]:
    """Shrink the outer panes to what the window can AFFORD -- the clamp the old shell comment said
    the narrow case needed ("clamp the RESTORED SIZES ... against what the window can actually
    afford -- not pin the widget").

    ``budget`` is the width left for the two outer panes once the documents pane has its floor.
    Within budget, nothing moves. Over it, each pane gives up width in proportion to what it holds
    ABOVE its own floor, so neither is driven to a sliver while the other keeps its full ask (the
    "64 px Inspector" at 1000 px / 125 % was exactly that). A shut pane stays shut, and nothing is
    pushed below a floor: if even the floors do not fit, the window is simply too narrow and Qt's
    own clamp is the honest answer. The result is a REQUEST -- never recorded as a preference."""
    if left + right <= budget:
        return left, right
    give_l = max(0, left - floors[0]) if left > 0 else 0
    give_r = max(0, right - floors[1]) if right > 0 else 0
    room = give_l + give_r
    if room <= 0:
        return left, right
    take = min(left + right - max(budget, 0), room)
    cut_l = (take * give_l + room // 2) // room
    cut_r = take - cut_l
    return left - cut_l, right - cut_r
