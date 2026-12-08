"""The PySide6 workspace shell (Qt UI) -- Phase 3 of the GUI makeover.

One window: a left project tree (journey > campaign > field > object), a clickable breadcrumb, a central
document area, a right inspector, and a collapsible bottom Output/Problems console. It reuses the kit's
tk-free backends verbatim -- :mod:`..editor.feedback` (Verdict/Problem), :mod:`..editor.breadcrumb`
(Crumb/trail), :mod:`..campaign` (CampaignPlan/graph), :mod:`..editor.model` (FieldDoc) -- so only this
view layer is Qt. Long jobs stream via ``QProcess`` (the Qt analogue of the tkinter apps' thread+queue).

Launch:  ``py apps/ff9_workspace.pyw``  (or ``py -m ff9mapkit.workspace.shell``).
"""

from __future__ import annotations

import codecs
import collections
import copy
import html
import logging
import os
import sys
import threading
import contextlib
import time
import tomllib
from pathlib import Path

from PySide6.QtCore import Qt, QElapsedTimer, QEvent, QObject, QProcess, QProcessEnvironment, QSize, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QAction, QBrush, QColor, QDesktopServices, QFontMetricsF, QIcon, QKeySequence, QPainter, QPalette,
    QPixmap, QShortcut, QTextCharFormat, QTextCursor, QTextDocument,
)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMenu, QMessageBox, QPlainTextEdit, QProxyStyle, QPushButton, QRadioButton, QScrollArea, QSizePolicy,
    QSplitter, QProgressBar, QStackedWidget, QStyle, QStyleOptionTabWidgetFrame, QTabWidget, QTextEdit,
    QToolBar, QToolButton, QTreeWidget, QTreeWidgetItem, QTreeWidgetItemIterator, QVBoxLayout, QWidget,
)

from .. import __version__
from .. import campaign as C
from .. import prefs
from .. import provision
from .. import save as _save
from .. import tomlcache
from .. import update_check
from ..editor import breadcrumb as bc
from ..editor import deploysnap
from ..editor import feedback as fb
from ..editor import fieldrefs
from ..editor import forms
from ..editor import jobs
from ..editor import model as _model
from ..editor import names
from ..editor import screenframe
from ..editor import tomldiff
from ..editor.model import FieldDoc, protected_reason
from ..editor.theme import THEME_CHOICES, derive, pick_palette
from . import cutscenescan
from . import facingdial
from . import roomsketch
from .battledoc import BattleDoc
from .behaviordoc import BehaviorDoc
from .cutscenedoc import CutsceneDoc
from .builddoc import BuildDoc
from .coopdoc import CoopDoc
from .floorplandoc import FloorplanDoc
from .forms_qt import _wrap_preview_panel, build_form, pick_catalog, read
from .hero import ColophonMark, HeroBand, LedeCard
from .importdoc import ImportDoc
from .mapview import CampaignMap
from .savedoc import ItemEquipDoc, StoryStateDoc
from .placedoc import PlaceDoc
from .tracedoc import TraceDoc
from .worlddoc import WorldDoc
from .style import qss, space, type_px
from . import thumbs as _thumbs, widgets
from . import anim
from . import animpicker
from . import concepts
from . import logfind
from . import icons
from . import panes as _panes
from .animframes import AnimFrameService
from .modelsdoc import ModelsDoc
from .soundsdoc import SoundsDoc
from .summonsdoc import SummonsDoc
from .thumbs import ModelThumbService, ThumbService
from .widgets import (PlaceholderListWidget, install_wheel_guard, nameplate,
                      prose as widgets_prose, repolish, section)

_log = logging.getLogger(__name__)                 # failures a UI path recovers from, but must not hide

KIT = Path(__file__).resolve().parents[2]          # the kit root (holds pyproject) -> `-m ff9mapkit` cwd
REPO = KIT.parent                                  # the repo root (holds tools/, apps/, .ff9deploy.toml)
WORLD_TELEPORT = REPO / "tools" / "world_teleport.py"   # dev checkout only: the World tab's harness teleport
WORLD_RELOAD = REPO / "tools" / "world_reload.py"       # ...and its reload (the game re-reads the world, rung C4)
_LAYOUT_VERSION = 2                                # bump when saveState()'s object graph changes (2 = no docks)
_THUMB_QUIET_MS = 600                              # thumb workers stay paused this long after an open settles
_THUMB_QUIET_STARTUP_MS = 3000                     # the CONSTRUCTION hold's grace: main()'s show()/
                                                   # processEvents()/update-flow window pumps timer events
                                                   # BEFORE restore_last_session, so a short grace released
                                                   # the workers into the restore (measured: 0.9s -> 1.7s);
                                                   # any open re-arms down to the short grace anyway
_DEFAULT_CONSOLE_SPLIT = [560, 220]                # [documents, console] px when nothing is persisted
_CONSOLE_BODY_FLOOR = 120                          # the console body is never shorter than this; at a larger
#                                                    text size its floor is MEASURED (_console_body_floor)
_DEFAULT_CENTRAL_SPLIT = list(_panes.CLASSIC_SPLIT)   # [tree, documents, inspector] px when nothing is persisted
#                                                    (the CLASSIC tabs' default; each tab's own is panes.TAB_SPECS)

# The detached PowerShell helper for the one-click "Upgrade & restart" (see Workspace._run_upgrade). It
# waits for the app to exit so uv isn't fighting a locked venv, upgrades, then relaunches the GUI. All
# inputs are passed as parameters (no string interpolation -> no injection); a failure leaves the console
# open so the user can read it. Windows-only path (the caller gates on os.name == "nt").
_UPGRADE_PS1 = r"""param([int]$AppPid, [string]$Uv, [string]$Launcher)
$host.UI.RawUI.WindowTitle = 'Dream World IX - updating'
Write-Host 'Waiting for Dream World IX to close...'
try { Wait-Process -Id $AppPid -Timeout 120 -ErrorAction SilentlyContinue } catch {}
Start-Sleep -Milliseconds 800
Write-Host 'Upgrading ff9mapkit from PyPI...'
& $Uv tool upgrade ff9mapkit
if ($LASTEXITCODE -eq 0) {
    Write-Host 'Done. Relaunching Dream World IX...'
    if (Test-Path $Launcher) { Start-Process $Launcher }
} else {
    Write-Host ''
    Write-Host "Upgrade failed (exit $LASTEXITCODE). Run this manually:  uv tool upgrade ff9mapkit"
    Read-Host 'Press Enter to close'
}
"""


def _app_icon() -> QIcon:
    """The Workspace window / taskbar icon -- our multi-resolution ``dreamworldix.ico``, shipped beside
    this module as package data. Returns an empty ``QIcon`` if it's missing (e.g. a partial checkout)
    so the GUI still launches. Lazy: QIcon defers the actual decode until first paint."""
    ico = Path(__file__).resolve().parent / "dreamworldix.ico"
    return QIcon(str(ico)) if ico.is_file() else QIcon()


def _qpalette(pal) -> QPalette:
    """A QPalette derived from the theme palette, so anything the stylesheet does NOT reach (native-drawn
    frames, combo popups, message boxes, the Fusion base style's fallbacks) still follows the chosen theme.
    Without this, Qt keeps the PLATFORM palette -- on a dark-mode OS every light theme rendered as a broken
    dark/light mix (and vice versa)."""
    p = QPalette()
    roles = {
        QPalette.ColorRole.Window: pal["bg"],
        QPalette.ColorRole.WindowText: pal["text"],
        QPalette.ColorRole.Base: pal["field"],
        QPalette.ColorRole.AlternateBase: pal["surface"],
        QPalette.ColorRole.Text: pal["text"],
        QPalette.ColorRole.Button: pal["surface_btn"],
        QPalette.ColorRole.ButtonText: pal["text"],
        QPalette.ColorRole.Highlight: pal["accent"],
        QPalette.ColorRole.HighlightedText: pal["accent_fg"],
        QPalette.ColorRole.ToolTipBase: pal["surface"],
        QPalette.ColorRole.ToolTipText: pal["text"],
        QPalette.ColorRole.PlaceholderText: pal["muted"],
        QPalette.ColorRole.Link: derive(dict(pal))["accent_text"],   # a link is WORDS: the accent's text rung
    }
    for role, color in roles.items():
        p.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor(pal["muted"]))
    return p


class _DwixStyle(QProxyStyle):
    """Fusion with ONE metric overridden: ``PM_ToolBarExtensionExtent`` (12px in Fusion) both SIZES and
    POSITIONS the toolbar's overflow button -- too narrow for any legible glyph, which is how a squeezed
    toolbar's door (Refresh/Lint/Info Hub/Search/Settings all fold into it) went invisible. A widget
    minimum cannot fix it: the layout places the button from this metric, so a widened button just hangs
    off the window edge (probed: geom x=841 w=28 in an 860 window)."""

    def pixelMetric(self, metric, option=None, widget=None):
        if metric == QStyle.PixelMetric.PM_ToolBarExtensionExtent:
            return 28
        return super().pixelMetric(metric, option, widget)


def _apply_app_theme(app, pal):
    """Point the whole application at ``pal``: the Fusion base style (the one built-in style that fully
    honours stylesheets -- the Windows-11 default paints its own OS-mode chrome UNDER the QSS) + the derived
    QPalette. Idempotent; called at launch and on a live theme switch."""
    if not isinstance(app.style(), _DwixStyle):
        app.setStyle(_DwixStyle("fusion"))
    app.setPalette(_qpalette(pal))


class _RailTabs(QTabWidget):
    """A QTabWidget for the Phase-6 workspace rail: switching to a tab the rail currently HIDES
    (``setTabVisible(False)``) must reliably LAND on it, not cascade onto an adjacent visible tab. So make the
    target tab visible just before it becomes current. Both switch methods are overridden because Qt's
    ``setCurrentIndex`` isn't virtual, so a C++ ``setCurrentWidget`` wouldn't dispatch to a Python override of
    the other -- our switches all originate in Python, so overriding both catches them; ``_sync_rail`` then
    re-groups from ``currentChanged``."""

    def setCurrentIndex(self, index):              # noqa: N802 (Qt override)
        if 0 <= index < self.count():
            self.setTabVisible(index, True)
        super().setCurrentIndex(index)

    def setCurrentWidget(self, widget):            # noqa: N802 (Qt override)
        i = self.indexOf(widget)
        if i >= 0:
            self.setTabVisible(i, True)
        super().setCurrentWidget(widget)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.currentChanged.connect(lambda _i: self.updateGeometry())   # the floor below moves with the tab

    def minimumSizeHint(self):                     # noqa: N802 (Qt override)
        """THE CURRENT TAB'S FLOOR, NOT THE FATTEST TAB'S (direction C).

        QTabWidget asks its QStackedLayout, which takes the MAXIMUM over every page, hidden or not, so
        the whole window was floored by whichever tab is widest: measured natively, 932 / 1043 / 1142 px
        at 100 / 125 / 150 %, set by Cutscene and Behavior even while the Editor showed. A 1000 px window
        at 125 % was therefore below the app's own floor on EVERY tab, and the only panes that could give
        were the outer two -- the "64 px Inspector". Each tab now floors the column at its own minimum.

        Safe in both directions: never ABOVE Qt's own answer (``min``), and a window width that was legal
        before is still legal on every tab. Switching to a tab wider than a window the user narrowed on
        a thin tab grows the window to that tab's floor -- the alternative is clipping it."""
        base = super().minimumSizeHint()
        page = self.currentWidget()
        if page is None:
            return base
        # qSmartMinSize, the width half -- what a layout reads off the page
        pol = page.sizePolicy().horizontalPolicy()
        if pol == QSizePolicy.Policy.Ignored:
            pw = 0
        elif pol.value & QSizePolicy.PolicyFlag.ShrinkFlag.value:
            pw = page.minimumSizeHint().width()
        else:
            pw = max(page.sizeHint().width(), page.minimumSizeHint().width())
        pw = min(pw, page.maximumWidth())
        if page.minimumWidth() > 0:
            pw = page.minimumWidth()
        opt = QStyleOptionTabWidgetFrame()
        self.initStyleOption(opt)
        inner = QSize(max(pw, self.tabBar().minimumSizeHint().width()), base.height())
        w = self.style().sizeFromContents(QStyle.ContentsType.CT_TabWidget, opt, inner, self).width()
        return QSize(min(w, base.width()), base.height())

class _CurrentPageStack(QStackedWidget):
    """A QStackedWidget floored by the page it SHOWS. QStackedLayout takes the maximum minimum over every
    page, hidden or not, so the navigator's "Nothing open yet" teach (a 150 px wrapped measure) floored the
    tree pane at 198 px natively while the tree itself needs ~90 -- and at 1000 px / 125 % that floor is
    what the Inspector paid for. The _RailTabs fix, one level down."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.currentChanged.connect(lambda _i: self.updateGeometry())

    def minimumSizeHint(self):                     # noqa: N802 (Qt override)
        page = self.currentWidget()
        base = super().minimumSizeHint()
        if page is None:
            return base
        return QSize(min(base.width(), page.minimumSizeHint().width()), base.height())


class _NavTree(QTreeWidget):
    """The project navigator. A row the program makes CURRENT is shown, with its ancestors.

    The tree filter hides the rows that do not match its text, and it runs over rows as they are built
    (a populate, a lazy expand, a rebuilt subtree). A landing -- Add, Define, a redo, an Inspector link,
    a project's entry -- then made a HIDDEN row current: ``selectedItems()`` leaves hidden rows out, so
    the selection handler saw nothing and the new row's form never mounted (GUI audit review). Every
    landing in the shell calls ``self.tree.setCurrentItem``, so this one override reaches all of them;
    the filter keeps its text over every other row, and keeps the current row shown
    (:meth:`Workspace._filter_tree`)."""

    def setCurrentItem(self, item, *args):         # noqa: N802 (Qt name; a Python-side landing hook)
        node = item
        while node is not None:
            node.setHidden(False)
            node = node.parent()
        super().setCurrentItem(item, *args)


# the 'loading…' placeholder of a row whose own rows are built on expand: never a filter match
_LAZY_KINDS = ("__lazy__", "__lazy_logic__")


# section key -> forms spec.  Single tables + the list-entity kinds the Qt editor can edit today.
# (cutscene steps + choice options are list-in-list sub-editors -- a Phase-4b follow-up.)
_SECTION_SPEC = {"field": forms.FIELD_SPEC, "encounter": forms.ENCOUNTER_SPEC, "music": forms.MUSIC_SPEC,
                 "dialogue": forms.DIALOGUE_SPEC, "npc": forms.NPC_SPEC, "gateway": forms.GATEWAY_SPEC,
                 "event": forms.EVENT_SPEC, "chest": forms.CHEST_SPEC, "flag": forms.FLAG_SPEC,
                 "marker": forms.MARKER_SPEC, "party": forms.PARTY_SPEC, "startup": forms.STARTUP_SPEC,
                 "sps": forms.SPS_SPEC, "playable": forms.PLAYABLE_SPEC, "player": forms.PLAYER_SPEC,
                 "prop": forms.PROP_SPEC, "surface": forms.SURFACE_SPEC}
_SINGLES = ("field", "encounter", "music", "dialogue", "party", "startup", "player")

# object groups inside a field.toml, mirroring the tkinter editor's tree (editor/app.py).
_SINGLE = [("player", "Player & entry"), ("dialogue", "Dialogue"), ("encounter", "Encounter"),
           ("music", "Music"), ("cutscene", "Cutscene"), ("party", "Party"), ("startup", "Startup beat")]
_LISTS = [("npc", "NPCs"), ("prop", "Props"), ("gateway", "Gateways"), ("event", "Events"),
          ("surface", "Surfaces"), ("chest", "Chests"), ("flag", "Flags"),
          ("marker", "Markers"), ("choice", "Choices"), ("sps", "Effects"), ("playable", "Playables")]
_LIST_SINGULAR = {"npc": "NPC", "prop": "Prop", "gateway": "Gateway", "event": "Event", "chest": "Chest",
                  "flag": "Flag", "surface": "Surface",
                  "marker": "Marker", "choice": "Choice", "sps": "Effect", "playable": "Playable"}
# the default new entity per list kind -- mirrors the tkinter editor's _add_entity (editor/app.py).
_LIST_DEFAULTS = {
    # THE DEFAULT-VALUE LAW (two rung-4 playtests): a minted default must be either REAL (it
    # renders correctly in-game) or LOUDLY INVALID (a gate refuses it) -- never quietly valid.
    # gateway to=100 was the worst offender: a REAL field id nobody chose, silently warping to
    # it; to=0 puts the row under the Field(0) validate error + the canvas NO TARGET warn.
    # An NPC minted with dialogue "..." shipped a hand-rolled placeholder window; with NO
    # dialogue the build's silent-talk channel emits the canonical FF9 silent line instead.
    # A default prop of "chest" LOOKED openable but wasn't (a real openable is [[chest]]).
    "npc": {"name": "NPC", "preset": "vivi"},
    "prop": {"name": "prop", "prop": "barrel", "pos": [0, 0]},  # static set-dressing (no dialogue, no turn)
    "gateway": {"name": "door", "to": 0, "entrance": 0},
    "event": {"name": "event", "message": "..."},     # + a `flag`, picked per add (_free_flag)
    # A new [[surface]] row is EMPTY, so LOUDLY invalid: the tree badges it and Check/the build refuse it
    # ("sets nothing") until the author picks what it does. Any quiet default -- footstep = "alt" -- would
    # re-mark EVERY triangle of the field (no floor and no zone picks them all).
    "surface": {},
    "chest": {"pos": [0, 0], "item": ["Potion", 1]},  # + a `flag`, picked per add (_free_flag)
    "flag": {"name": "flag", "index": 8712},          # index picked per add (_free_flag) -- a fixed
                                                      # index would alias every added flag onto ONE
                                                      # save bit
    "marker": {"name": "spot", "pos": [0, 0]},
    "choice": {"npc": "", "prompt": "What'll it be?", "options": [{"text": "Yes"}, {"text": "No"}]},
    "sps": {"id": 5000, "template": "fire", "pos": [0, 0]},   # a from-scratch particle effect (Tier-2 creator)
    "playable": {"name": "Newhero", "borrow": "Vivi", "recruit": True},   # a custom 13th+ party member
}
# What a single section is called when it is REMOVED. The button used to be built from the storage key --
# "Remove player", which reads as removing the player, over a confirm that said "Delete this player".
_SINGLE_NOUN = {"player": "player setup", "dialogue": "dialogue setup", "party": "party change",
                "startup": "startup beat"}


def _single_noun(section):
    """The plain noun for a single section (the key itself where it already reads as one)."""
    return _SINGLE_NOUN.get(section, section)


def _list_noun(kind, n):
    """A list kind as a common noun for ``n`` rows: ``NPC`` / ``NPCs``, ``gateway`` / ``gateways``. An
    acronym keeps its capitals."""
    sing = _LIST_SINGULAR.get(kind, kind)
    word = sing if sing.isupper() else sing.lower()
    return word if n == 1 else word + "s"


def _count_noun(kind, n):
    """``2 NPCs`` / ``1 gateway`` / ``0 props``: a count of a list's rows, in words. The old
    ``2 npc(s)`` lower-cased the acronym and left the plural to the reader."""
    return f"{n} {_list_noun(kind, n)}"


_ROLE = Qt.UserRole                                # per-item payload: (kind, label, key)
_DIM = Qt.UserRole + 3                              # True on a row drawn DIM: nothing there yet (see _set_dim)
_DETAIL = Qt.UserRole + 1                           # read-only decoded detail (logic-map nodes): list[str]
_TINT = Qt.UserRole + 2                             # optional per-item icon tint hex (a field's _health colour)
_PROBLEM = Qt.UserRole + 4                          # True on a row that wears the problem mark
_LOGIC_KINDS = ("logic_root", "logic_entry", "logic_node")   # read-only logic-map nodes (not editable)
# Every way a gesture on the Editor's room begins: a press (a drag, a click, a right-click's menu), a
# double-click, a key (Enter clicks at the crosshair, Delete deletes). The form beside the room is folded
# before any of them reaches the canvas (Workspace._fold_for_room).
_ROOM_GESTURES = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.KeyPress)
# the rows _node_problems judges -- the field's tally and its links walk exactly these
_PROBLEM_LISTS = ("npc", "prop", "event", "chest", "flag", "choice", "surface")
_PROBLEM_SINGLES = ("encounter", "cutscene", "music", "player")
# a block with no row in the tree, as a link calls it (the link opens the tab that edits it)
_OTHER_BLOCKS = {"behavior": "the Behavior tab"}
# a row with no place of its own is WHERE the NPC it hangs on stands (fieldrefs' own words for the tie)
_SKETCH_VIA = ("held by", "asked by talking to")
# the kinds with a place on the floor: selecting one (or its list) shows the Inspector's room map
_SKETCH_SECTIONS = frozenset({"npc", "prop", "chest", "marker", "sps", "gateway", "event", "choice",
                              "surface", "player"})

# tree-node KIND -> its SVG icon (Phase 8; the same family as the breadcrumb/Home). Unmapped kinds
# (group / note / undef_spatial / lazy placeholders) keep the reserved transparent slot. The four spine
# kinds render in the accent colour (matching their accent text); the rest in subtle body text, except a
# field, whose icon takes its _health tint (entry green / warn amber / error red) so status stays visible.
_KIND_ICON = {"jset": "hub", "journey": "journey", "jcampaign": "campaign", "campaign": "campaign",
              "jbare": "bare", "field": "field", "chocobo_root": "chocobo", "object": "object",
              "logic_root": "script"}
_ACCENT_KINDS = {"jset", "journey", "campaign", "jcampaign"}

# A row UNDER a field -> the glyph for the KIND of thing it is, keyed by its SECTION (the part of its key
# before the colon), so a group row and the rows inside it wear the same mark. Every such row used to
# wear "object" -- a rounded square that reads as an unticked checkbox, twenty times per field.
_SECTION_ICON = {"field": "tag", "camera": "camera", "player": "pin", "dialogue": "speech",
                 "encounter": "battle", "music": "sound", "cutscene": "clapper", "party": "people",
                 "startup": "bookmark", "npc": "person", "prop": "crate", "gateway": "door",
                 "event": "bolt", "surface": "tiles", "chest": "chest", "flag": "pennant",
                 "marker": "crosshair", "choice": "options", "sps": "burst", "playable": "person-plus"}
_SECTION_KINDS = ("object", "group")               # the tree kinds whose key names a section


def _section_icon(kind, key):
    """The per-kind glyph for a row under a field, or None (the caller falls back to its tree-kind icon)."""
    if kind not in _SECTION_KINDS:
        return None
    return _SECTION_ICON.get(str(key or "").split(":")[0])

# Hover help per tree-node KIND -- so a glyph is never the ONLY cue to what a row is (the icons read alike).
_KIND_HELP = {
    "jset": "Hub — the journeys.toml front door (the menu of playable journeys)",
    "journey": "Journey — one playable arc (a hub menu row)",
    "jcampaign": "Campaign — a member arc of this journey (double-click to open it)",
    "jbare": "Field — a bare single-field journey (warps straight to this field)",
    "campaign": "Campaign — a chain of fields",
    "field": "Field — one explorable screen",
    "group": "A list of objects in this field",
    "object": "An object in this field (NPC / gateway / event / …)",
}


def _badge(node) -> str:
    """A leading health glyph for a campaign member (mirrors the tkinter navigator)."""
    if not node.reachable:
        return "✕"
    if node.needs_export:
        return "⚠"
    if node.is_entry:
        return "◆"
    if node.dead_end:
        return "○"
    return "•"


def _health(node, pal):
    """The member row's colour (problems loudest), or None for a healthy interior field."""
    if not node.reachable:
        return pal["error"]
    if node.needs_export:
        return pal["warn"]
    if node.is_entry:
        return pal["success"]
    return None


# THE NEW DIALOGS CHECK BEFORE THEY CLOSE (audit N1). New Field / New Campaign / New Journey and the
# hub's Add journey used to read their boxes only AFTER exec() returned: a typo in one box closed the
# dialog, threw away every other value the author had typed, and reported Python's own int() text
# ("invalid literal for int() with base 10: 'abc'"). Each dialog now runs a PLANNER on OK -- the same
# function its create step runs -- and a refusal names the box it came from, so the dialog stays open,
# puts the cursor in that box and says what is wrong with it in plain words.
class _BadInput(ValueError):
    """A value a New dialog cannot use, plus the KEY of the box it came from (``None`` = no one box: the
    dialog still stays open and says why). A ValueError, so every caller that reports one keeps working."""

    def __init__(self, box, message):
        super().__init__(message)
        self.box = box


# Characters Windows refuses in a folder name -- a New name becomes a folder, so this is a refusal the
# dialog can make before the scaffold's mkdir makes it as an OSError after the dialog is gone.
_BAD_NAME_CHARS = '<>:"|?*'

# Names Windows keeps for devices: no folder can be called one, with or without an extension ("NUL",
# "com1.txt"). A New Field named NUL passed the dialog and then failed in the scaffold's mkdir with
# "[WinError 3] The system cannot find the path specified: '...\\NUL\\art'", every value already gone.
_DEVICE_NAMES = frozenset({"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
                          | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)})


def _folder_name_problem(part) -> "str | None":
    """Why Windows will not make a folder called ``part``, in plain words -- or None when it will.
    Shared by the New Field name and every New dialog's destination, so both refuse the same names."""
    if part in (".", ".."):
        return "that name means this folder or the one above it"
    bad = sorted({c for c in part if c in "/\\" + _BAD_NAME_CHARS or ord(c) < 32})
    if bad:
        shown = " ".join(c if ord(c) >= 32 else repr(c)[1:-1] for c in bad)   # a control char as \x07
        return f"Windows does not allow {shown} in a folder name"
    if part.split(".")[0].rstrip(" ").upper() in _DEVICE_NAMES:
        return "Windows keeps that name for a device"
    if part.endswith((".", " ")):
        return "Windows drops a dot or a space at the end of a folder name, so the folder would get another name"
    return None


def _whole_number(value, *, box, what, lo=None, hi=None, default=None, range_why=""):
    """``value`` (a box's text, or an int) as a whole number, or ``default`` when it is blank. Raises
    :class:`_BadInput` naming ``what`` -- never Python's own int() text."""
    s = "" if value is None else str(value).strip()
    if not s:
        if default is None:
            raise _BadInput(box, f"{what} is empty. Type a whole number.")
        return default
    try:
        n = int(s)
    except ValueError:
        raise _BadInput(box, f"{what} must be a whole number, and {s!r} is not one.") from None
    if (lo is not None and n < lo) or (hi is not None and n > hi):
        span = (f"from {lo} to {hi}" if hi is not None else f"{lo} or more") if lo is not None else f"{hi} or less"
        raise _BadInput(box, f"{what} must be {span}; {n} is not.{range_why}")
    return n


def _custom_id_box(value, *, box, what):
    """A field id typed into a New dialog, checked by the ONE band validator (``pack.check_custom_id``)
    and re-said as a sentence about the box (``what`` is its label). Raises :class:`_BadInput`."""
    from .. import pack
    s = "" if value is None else str(value).strip()
    if not s:
        raise _BadInput(box, f"{what} is empty. Type a field id from the custom band "
                             f"{pack.CUSTOM_ID_MIN}–{pack.FIELD_ID_MAX}.")
    try:
        return pack.check_custom_id(s, what=what)
    except ValueError as e:
        msg = str(e)
        raise _BadInput(box, msg[:1].upper() + msg[1:] + ("" if msg.endswith(".") else ".")) from None


def _new_folder_name(name, *, box, what):
    """A New Field NAME (it becomes a subdir + the ``EVT_<name>``/``FBG`` ids): trimmed, or
    :class:`_BadInput` saying why not. Mirrors :func:`..campaign._validate_member_name`, plus every name
    Windows will not make a folder of (:func:`_folder_name_problem`) -- on every OS, because the name is
    the project's own token and the game it is for runs on Windows."""
    name = "" if name is None else str(name).strip()
    if not name:
        raise _BadInput(box, f"{what} is empty. Type a name, such as MY_ROOM.")
    why = _folder_name_problem(name)
    if why:
        raise _BadInput(box, f"{what} {name!r} cannot be a folder name: {why}. Use letters, digits and "
                             "underscores.")
    return name


def _dest_folder(dest, *, box, what):
    """A New dialog's destination as a Path, or :class:`_BadInput` when the disk would refuse to make the
    dialog's folders there -- said while the values are still on screen, not as raw OS text after the
    dialog closed. The deepest part of the path that EXISTS must be a folder (a path under a file failed
    with "[WinError 183] Cannot create a file when that file already exists"); on Windows every part the
    dialog would create must also be a name Windows takes (a ``<``, a device name, a trailing dot)."""
    d = Path(str(dest).strip())
    if os.name == "nt":
        for part in (d.parts[1:] if d.anchor else d.parts):   # the drive / share is not a folder name
            if part in (".", ".."):                # a step through the path, never a folder it makes
                continue
            why = _folder_name_problem(part)
            if why:
                raise _BadInput(box, f"{what} {str(d)!r} has a folder named {part!r} in it: {why}. Choose "
                                     "another folder.")
    up = d
    while not up.exists() and up.parent != up:
        up = up.parent
    if up.exists() and not up.is_dir():
        if up == d:
            raise _BadInput(box, f"{what} {str(d)!r} is a file, not a folder. Choose a folder.")
        raise _BadInput(box, f"{what} {str(d)!r} is inside {up.name!r}, which is a file, not a folder. "
                             "Choose a folder.")
    return d


# One undo step = a member's whole doc.data BEFORE and AFTER an edit, plus the tree node to re-show.
# (Snapshot-of-the-document, not a per-op delta -- simple + always-correct for a small TOML tree.)
_UndoRec = collections.namedtuple("_UndoRec", "member before after label focus")
UNDO_LIMIT = 100                                   # cap the history so a long session can't grow unbounded


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


# The Script subtree's story-beat line. Its detail is joined into a RICH-TEXT card (_inspect), where a
# bare "<beat>" parses as an unknown tag and Qt silently drops it -- the sentence read "scenario = to land
# on a specific one". Escaped once, here, so the card shows the placeholder.
_STARTUP_BEAT_NOTE = _esc("Startup picks a path by STORY BEAT — a fork boots at beat 0; set "
                          "[startup] scenario = <beat> to land on a specific one.")

# _write_dirty's reason for a member whose file changed on disk and whose edits the author chose to KEEP
# (Cancel in _ask_disk_conflict): a failure like any other for Save All, but the close prompt reads it as
# the author's own Cancel and stops instead of asking "continue and lose them?".
_KEPT_OVER_DISK = "kept your edits; the file changed on disk"


def _snip(s, n=44) -> str:
    """A one-line, length-capped preview of a value (Inspector dialogue/message snippets)."""
    s = str(s).replace("\n", " ").strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def _toml_str(s) -> str:
    """Escape a value for a double-quoted TOML string (the New-Journey template's hub name)."""
    return str(s).replace("\\", "\\\\").replace('"', '\\"')


def _getstarted_show(*, setup_incomplete: bool, has_target: bool, has_recent: bool,
                     has_deployed: bool, dismissed: bool) -> bool:
    """THE GOES-AWAY LAW: onboarding is for someone who has not yet done the thing, so DONE is measured,
    never assumed -- and once measured done, the guide leaves on its own.

    Pure so the whole truth table is a fence (test_home_beginner). The arc the guide teaches now runs
    all the way to the payoff -- setup, fork, DEPLOY-and-play -- so its completion signal is the last
    rung, not the middle one. ``has_deployed`` is that signal: a sticky, save-persistent latch set on
    the first real deploy (prefs.has_deployed), and it is exactly what separates "a veteran who closed a
    project" from "a newcomer who forked a field and has not yet put it in the game".

    * dismissed wins over everything -- Hide is an explicit user choice, and the Home setup banner (a
      one-liner, not a checklist) still surfaces real setup problems underneath it.
    * setup incomplete -> show: the app cannot build anything until these steps run. This is checked BEFORE
      has_deployed on purpose -- a proven veteran whose install later goes unreachable (moved/uninstalled,
      or prefs copied to a fresh machine) genuinely needs the setup steps back, so the "veteran never sees
      it" guarantee below is precisely "a veteran WITH A HEALTHY SETUP never sees it".
    * has_deployed -> gone: the user has completed the whole arc once with a healthy setup; Home's job is
      now Recent + the spine, and this branch is silent forever after.
    * setup complete, never deployed -> show while a target is OPEN (this is the "now deploy and press
      ~" moment the old rule cut off the instant the fork opened a target), OR to a true first-run user
      with no history at all. A closed project with history but no deploy relies on Recent + the spine
      (``not has_recent`` is False there) -- reopening it brings has_target back and the guide with it.

    The old rule was ``not has_target and not has_recent``, which VANISHED the guide the moment the fork
    opened a target -- exactly when "now deploy" is the next thing to say. Re-derived (not patched) so
    the arc closes at the payoff instead of at the fork.
    """
    if dismissed:
        return False
    if setup_incomplete:
        return True
    if has_deployed:
        return False
    return has_target or not has_recent


def _getstarted_primary_ix(steps) -> int:
    """The index of the guide's ONE accented step: the first NOT-done step (``steps[i][2]`` is the done
    flag). ``-1`` when every step is done -- only the Ctrl-K FORCED peek by a done-everything veteran reaches
    that, and accenting nothing keeps the one-accent budget while never nudging a veteran toward an
    already-completed step (a non-forced show always has an unmet step, so it never hits the ``-1``)."""
    return next((i for i, s in enumerate(steps) if not s[2]), -1)


def _render_journey_toml(*, hub_name, hub_id, borrow_bg, jid, jname, kind="bare", entry=4100,
                         scenario=None, campaigns=None) -> str:
    """Render a New-Journey journeys.toml from the dialog's choices. ``kind='bare'`` -> a COMPLETE,
    ready-to-build file (the hub warps to one field). ``kind='multi'`` -> the hub + first journey filled in,
    with a placeholder entry + a commented links/seed block (those need member names from forked campaigns).
    Always loads (the schema is valid); a multi template's missing campaign folders surface as a helpful
    'fork the campaigns first' note in the overview/lint -- onboarding, not a crash."""
    from .. import hub as _hub
    L = ["# A JOURNEY = one playable arc the World Hub selects + warps into. The hub is a small BG-borrow",
         "# field that shows a menu; each journey seeds its story state and warps in. docs/JOURNEYS.md.",
         "",
         "[hub]",
         f'name = "{_hub.name_token(hub_name)}"      # an EVT_/FBG_ token (no spaces -- becomes the field name)',
         f"id = {int(hub_id)}                  # the hub field id (custom band, >= 4000)",
         f'borrow_bg = "{_toml_str(borrow_bg)}"   # a real field whose art the hub reuses (`ff9mapkit list-fields`)',
         "",
         "[[journey]]",
         f'id = "{_toml_str(jid)}"           # a stable slug -- the hub-choice key (A-Z, 0-9, _)',
         f'name = "{_toml_str(jname)}"       # the label shown on the hub menu']
    if kind == "bare":
        L.append(f"entry = {int(entry)}              # the field id the hub warps straight into")
        if scenario is not None:
            L.append(f"set_scenario = {int(scenario)}        # seed this story beat before warping in")
    else:
        folders = [f for f in (campaigns or []) if f] or ["campaign_folder"]
        clist = ", ".join(f'"{_toml_str(f)}"' for f in folders)
        L += [f"campaigns = [{clist}]   # campaign FOLDERS beside this file (fork them first: import-chain)",
              f'entry = {{ campaign = "{_toml_str(folders[0])}", field = "ENTRY_MEMBER" }}   '
              "# CHANGE: the member you start in",
              "",
              "# Cross-campaign warps AUTO-WIRE at deploy from the real .eb seams -- no [[journey.link]] needed.",
              "# Add a row ONLY to OVERRIDE one (a custom connection the game lacks); else leave this out:",
              "# [[journey.link]]",
              f'# from = {{ campaign = "{_toml_str(folders[0])}", field = "BOUNDARY_MEMBER" }}',
              '# to = { campaign = "NEXT_FOLDER", field = "ARRIVAL_MEMBER", entrance = 0 }',
              "",
              "# The New-Game starting state (the story_flags capstone). Uncomment + edit:",
              "# [journey.seed]",
              "# scenario = 2600",
              '# party = ["Zidane", "Vivi"]']
    return "\n".join(L) + "\n"


def _coord_like(s) -> bool:
    """True if a string looks like ``"x, z"`` coordinates rather than an entity NAME -- so a cutscene
    ``walk = "100, -800"`` isn't mistaken for a (missing) marker reference."""
    parts = [p.strip() for p in str(s).split(",")]
    if len(parts) != 2:
        return False
    try:
        float(parts[0]); float(parts[1])
        return True
    except ValueError:
        return False


_single_block = forms.single_block     # the ONE owner (editor/forms.py) -- shared with the Tk editor


class BreadcrumbBar(QWidget):
    """A one-line clickable path built from :func:`..editor.breadcrumb.trail`. ``on_nav(crumb)`` fires
    when an ancestor segment is clicked (the leaf is inert)."""

    # each hierarchy level -> its SVG icon (the same family as the tree/Home), replacing bc.GLYPH's unicode
    _CRUMB_ICON = {bc.HUB: "hub", bc.JOURNEY: "journey", bc.CAMPAIGN: "campaign", bc.FIELD: "field",
                   bc.OBJECT: "object", bc.BATTLE: "battle", bc.SAVE: "save"}

    def __init__(self, pal):
        super().__init__()
        self.pal = pal
        self.on_nav = None
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(12, 6, 12, 6)
        self._lay.setSpacing(6)
        # NO stylesheet. A SELECTOR-LESS widget sheet ("background:...;border-bottom:...") does not
        # apply to this widget -- it applies to this widget AND CASCADES TO EVERY CHILD, so each
        # crumb label, the chevron and the type icon wore their own stray underline six pixels above
        # the real rule. Rendered proof: the selector-less form paints border ink on TWO rows (the
        # bar's own edge AND the labels'); scoped to an id, only one. The clickable ancestors escaped
        # it only because they set `border:none` themselves -- so the app underlined the one crumb you
        # cannot click and left the ones you can flat.
        # Deleting it needs no replacement: this is a QWidget SUBCLASS without WA_StyledBackground, so
        # it does not paint the universal QWidget{background-color:$bg} rule either -- #crumbRow shows
        # through, and the bar becomes theme-live for free (the hand re-tint below is gone too).
        self._chip = QLabel("")                    # a PERSISTENT left-anchored doc-mode chip (never cleared by set)
        self._chip.setVisible(False)
        self._lay.addWidget(self._chip)
        self.set([])

    def set_chip(self, text, fill="", ink=""):
        """The always-visible 'what am I editing' chip (JOURNEY / CAMPAIGN / FIELD / BATTLE / SAVE / BUILD).
        Empty text hides it. Persists across :meth:`set` so it stays truthful on every tab.

        FILL AND INK TRAVEL TOGETHER, because they were never two decisions. This line took a `color` and
        hardcoded `#ffffff` against it -- the only hardcoded white in the package -- and the caller was
        free to hand it any fill at all. Measured across the 8 palettes: the accent chip fails AA in 5 and
        the BATTLE chip (a `$warn` fill) fails in 7, bottoming out at **1.12:1** on dracula -- white on
        pale yellow, at 12px/600, on screen, on every tab. Not latent: rendered and counted, 168 white
        pixels of it.

        The palette carried the answer the whole time. `accent_fg` is hand-authored per palette and
        `theme.py` explains at length why white on an accent is wrong; the Tk editor spends it in six
        places. This chip -- the app's most-visible piece of coloured text -- did not.

        BOTH ARE REQUIRED, and they used to default INDEPENDENTLY (`fill or accent` / `ink or accent_fg`).
        Censused, neither default was reachable -- the one real caller passes both -- so they were the
        same "unexploded" shape this round removed from `PlaceholderListWidget`, left standing in the very
        method the fix is about. Worse, independent defaults made this docstring's own promise a wish: a
        caller passing only `fill` got `accent_fg` on a foreign ground -- `set_chip("BATTLE", pal["warn"])`
        measures **1.56** on nord (paired: 8.97). That is exactly the accent_fg-on-$help hazard
        `test_an_ink_is_never_borrowed_from_the_ground_next_door` exists to fence. Required, so the promise
        is kept by the signature rather than by hope.
        """
        if not text:
            self._chip.setVisible(False)
            return
        self._chip.setText(text)
        self._chip.setStyleSheet(
            f"background:{fill};color:{ink};border-radius:3px;padding:1px 7px;font-weight:600;")
        self._chip.setVisible(True)

    def repaint_pal(self, pal):
        """Re-tint the bar for a LIVE theme switch: its own background/border (set once in __init__ and
        not QSS-driven) plus the trail labels (rebuilt from the new palette). The persistent chip is
        re-driven by the caller (it knows the current mode -> the right palette key)."""
        self.pal = pal
        # NO stylesheet -- see __init__. The bar is transparent; #crumbRow paints it, live.
        self.set(self._crumbs)                      # rebuild the trail in the new palette

    def set(self, crumbs):
        self._crumbs = list(crumbs)                # remembered so a theme switch can rebuild the trail
        while self._lay.count() > 1:               # keep index 0 (the persistent chip); clear the trail after it
            w = self._lay.takeAt(1).widget()
            if w:
                w.deleteLater()
        if not crumbs:
            ph = QLabel("No project open  —  open a journey, campaign, or field to navigate it.")
            ph.setProperty("role", "muted")
            self._lay.addWidget(ph)
            self._lay.addStretch(1)
            return
        last = len(crumbs) - 1
        for i, c in enumerate(crumbs):
            if i:
                sep = QLabel()                          # the ▸ separator -> a muted chevron icon (family-consistent)
                icons.set_label_icon(sep, "chevron-right", self.pal["muted"], 12)   # at its own screen ratio
                sep.setAlignment(Qt.AlignmentFlag.AlignVCenter)
                self._lay.addWidget(sep)
            name = self._CRUMB_ICON.get(c.level)
            if c.level == bc.OBJECT:                    # a row under a field: the glyph its tree row wears
                name = _SECTION_ICON.get(str(c.key or "").split(":")[0], name)
            if i == last:
                if name:                                # a leading type-icon pixmap, then the strong label
                    ic = QLabel()
                    icons.set_label_icon(ic, name, self.pal["text"], 14)
                    ic.setAlignment(Qt.AlignmentFlag.AlignVCenter)
                    self._lay.addWidget(ic)
                leaf = QLabel(c.label)
                leaf.setProperty("role", "strong")
                self._lay.addWidget(leaf)
            else:
                btn = QPushButton(c.label)              # the ancestor: an icon + label flat link
                if name:                                # in the link's own ink (the accent's TEXT rung, as
                    btn.setIcon(icons.icon(name, derive(self.pal)["accent_text"], 14))   # #crumbLink's words)
                btn.setFlat(True)
                btn.setCursor(Qt.PointingHandCursor)
                # styled by the APP sheet (QPushButton#crumbLink), never a widget sheet: a widget sheet
                # out-ranks the app's, so its `border:none` hid the focus ring on every crumb
                btn.setObjectName("crumbLink")
                btn.clicked.connect(lambda _=False, cc=c: self.on_nav and self.on_nav(cc))
                self._lay.addWidget(btn)
        self._lay.addStretch(1)


class _UpdateSignals(QObject):
    """Marshals an update-check result from a worker thread back to the GUI thread (a queued signal)."""

    done = Signal(dict)


class _RecentStatSignals(QObject):
    """Carries one Home Recent path's answer -- ``(show generation, path, exists)`` -- from its stat thread
    back to the GUI thread (a queued signal: the receiver lives on the GUI thread).

    The path rides as ``object``, NOT ``str``: a typed ``str`` is converted to a QString and back, and that
    round trip silently DROPS a lone surrogate (a Windows file name need not be valid UTF-16, and Python keeps
    one as ``\\udcXX``). The answer then came back under a different string than the row looks itself up by,
    and that row said "checking" forever, on every show. An ``object`` is the very same Python string."""

    landed = Signal(int, object, bool)


def _recent_path_alive(path) -> bool:
    """Is a Recent path still there? WORKER THREADS ONLY: a stat on a dead network share blocks for as long as
    the OS keeps retrying the server (tens of seconds), and on the GUI thread that is a frozen window. A path
    that cannot be stat'ed at all (permission, a malformed name) cannot be opened either, so it reads as gone."""
    try:
        return Path(path).exists()
    except (OSError, ValueError):
        return False


def _recent_stat_worker(sig, gen, path) -> None:
    """One Recent path's stat, off the GUI thread. Touches no widget: the answer goes back through ``sig``."""
    alive = _recent_path_alive(path)
    try:
        sig.landed.emit(gen, path, alive)
    except RuntimeError:                           # the window, and with it the signal's QObject, is gone
        pass


# A container that must not paint the page colour over what is behind it.
#
# THE EXACT-CLASS SELECTOR IS LOAD-BEARING. A bare `setStyleSheet("background: transparent;")` has an
# implicit universal selector, and in Qt a stylesheet set on a WIDGET out-ranks the QApplication
# stylesheet REGARDLESS OF SPECIFICITY -- so it cascades down and beats `QPushButton#accent { background:
# $accent; }` from the app sheet. The button then loses its FILL while keeping `color: $accent_fg` and
# `border: 1px solid $accent` (which the container rule never set), i.e. accent-coloured ink on the page.
# Where accent_fg is dark ink -- dracula's #282a36 IS its bg, gruvbox's #282828 IS its bg -- the label
# went literally invisible. Measured on Home's get-started CTA: 1.00:1 in dracula and gruvbox-dark, 1.02
# in mist, 1.09 in light, 1.11 in solarized-light. Five of eight palettes; the newcomer's primary button.
#
# `.QWidget` matches a plain QWidget and NOT its subclasses (Qt's exact-class selector), so a container
# goes transparent while every real control inside it keeps its own styling.
#
# ONE definition, in widgets.py -- because the second, hand-typed copy of this rule is exactly where the
# bare form came back (page_column shipped `"background: transparent;"` verbatim in round 5 and unfilled
# every form-doc button for two rounds; the round-9 co-op snaps caught it).
_TRANSPARENT = widgets.TRANSPARENT


class Workspace(QMainWindow):
    """The shell: a project tree (left) + document tabs (center) + inspector (right) + Output/Problems
    console (bottom, collapsible), with a breadcrumb above. Open a campaign.toml to populate it."""

    def __init__(self, pal):
        super().__init__()
        self.pal = pal
        self.plan = None
        self.campaign_path = None
        self.member_paths = {}                     # member name -> field.toml path
        self.journey_name = None
        self.manifest = None                       # the loaded JourneyManifest in JOURNEY mode (else None)
        self.journey_root = None                   # the open journeys.toml path (journey mode)
        self._journey_label_path = None            # a journeys.toml found NEAR an opened campaign (for "jump to journey")
        self._loose = None                         # the open standalone field's name (loose mode), else None
        self._docs = {}                            # member name -> loaded FieldDoc (cached, edited in place)
        self._clean = {}                           # member name -> deepcopy(doc.data) at load/last-save (dirty baseline)
        self._clean_rows = {}                      # member -> {list section: [the LIVE row objects, in the
        #                                            saved order]} -- see _note_clean_rows / _ctx_base_row
        self._touched = set()                      # members with in-progress (typed-but-uncommitted) edits
        self._name_valid = {}                      # (catalog, value) -> bool, memoized (the catalogs are static)
        self._logic_maps = {}                      # member -> (eb signature, logic_map.LogicMap) -- see _logic_node
        self._scene_names = {}                     # member -> (mtime, npc names, marker names) from the scene.toml
        self._active_save = None                   # the mounted form's Save handler (Ctrl-S target)
        self._save_btn = None                      # the mounted form's Save button (greys when clean)
        self._reset_btn = None                     # the mounted form's Reset button (revert to last save)
        self._save_state = None                    # the save bar's line saying what is unsaved
        self._save_said = None                     # (member, words): what the last Save did beyond writing
        self._carry = []                           # rows the last fold reported, for the action that folded
        self._kept_notes = []                      # "comments kept in <name>.bak" notes no settled report has said
        self._job_notes = []                       # the running job's own: taken off the queue as it started
        self._notes_held = 0                       # >0: inside a save, a report shows those notes but keeps them
        self._last_kept = None                     # the .bak the LAST _save_member write kept (None: no copy)
        self._form_name = None                     # the mounted form's title label
        self._save_ctx = None                      # {member, key, spec, getters, single|kind, idx} for Save
        self._fold_error = []                      # the last refused fold's own rows (Save All repeats them)
        self._save_left = {"members": [], "battle": False}   # what the last Save All could not write
        self._undo_stack = []                      # [_UndoRec] -- applied edits (Ctrl-Z pops the last)
        self._redo_stack = []                      # [_UndoRec] -- undone edits (Ctrl-Shift-Z re-applies)
        self._undo_base = {}                       # member -> deepcopy(doc.data) at the last checkpoint
        self._deployed_target = None               # the file path last deployed OK -> the spine's post-deploy hint
        self._deployed_field_id = None             # the field id that last deploy targeted -> the spine's Copy-warp receipt
        self._deployed_dest = None                 # the destination key at deploy time -> the spine drops its Undo once the radio moves off it
        self._deployed_revertible = False          # did that deploy write a revert script -> no Undo for a deploy that cannot be undone
        self._last_new_dir = str(REPO)             # remembered folder for the New Field / New Campaign pickers
        self._content_crumbs = []                  # cached tree-driven trail -> restored when returning to a content tab
        self._content_chip = None                  # cached chip mode for the SELECTED node (hub/journey/campaign/field)
        self._loose_parent = (None, None, None)    # (campaign.toml, member, name) when a loose field is a campaign member
        self._update_result = None                 # last PyPI update-check result (None until checked)
        self.setWindowTitle(f"Dream World IX — Workspace   ·   v{__version__}")
        self.setWindowIcon(_app_icon())
        self.setAcceptDrops(True)                  # drop a project/save/.glb anywhere on the window to open it
        self.resize(1280, 820)
        self._density = prefs.density()            # UI density (comfortable default / compact); live-toggleable
        self._text_scale = prefs.text_scale()      # CALIBRE: the text-size dial, an int percent (100 default)
        from . import forms_qt as _fq             # Guided/Full beginner mode read by build_form
        _fq.set_guided(prefs.guided())
        _fq.set_text_scale(self._text_scale)   # the Info Hub's rich text is HTML: no QSS role reaches it
        app = QApplication.instance()
        if app is not None:                        # direct construction (smoke/tests) gets the same base
            _apply_app_theme(app, pal)             # style as main() -- Fusion + the theme QPalette
        self.setStyleSheet(qss(pal, self._density, self._text_scale))
        install_wheel_guard()                                 # combos/spin boxes don't eat wheel-scroll in the panels
        self.thumbs = ThumbService(self)                      # field background thumbnails (async, disk-cached)
        self.model_thumbs = ModelThumbService(self)           # 3D-model previews (async, disk-cached)
        # ONE clip-frame service for the whole window: the Models tab's player and every animation
        # PICKER share it, so a clip filled for the tab is already warm in the dialog (and two threads
        # never race the same PNG). It spawns nothing until something arms a clip.
        self.anim_frames = AnimFrameService(self)             # rendered animation frames (async, disk-cached)
        self.thumbs.ready.connect(self._on_thumb_ready)
        # HOLD both workers before any tab can enqueue a build (ModelsDoc's construction-time refill
        # queues its top-of-list batch RIGHT NOW on a cold cache), with the LONG startup grace: main()
        # pumps events (show/update-flow) before restore_last_session, so a short grace would release
        # the workers into the restore. The restore's own open re-arms down to the short grace.
        self._thumbs_quiet(ms=_THUMB_QUIET_STARTUP_MS)
        self._thumb_rerender = QTimer(self)                   # coalesce N thumbnail arrivals -> one Map redraw
        self._thumb_rerender.setSingleShot(True)
        self._thumb_rerender.setInterval(250)
        self._thumb_rerender.timeout.connect(lambda: self.map.rerender())
        self._blank_icon = self._make_dot_icon(None)          # a transparent same-size icon reserving the slot for
        self._root_items = []                                 # kinds with no type icon (the dot rides the type icon)
        self._icon_retint = []                                # apply-callbacks re-tinting persistent SVG icons on a
        self._icon_dprs = icons.screen_dprs()                 # the screen ratios every icon was rendered for
        # Home is built ONCE (inside __init__), so the hero can't re-read the palette on its own -- ride the
        # sanctioned retint hook, which retheme() iterates.
        self._build_toolbar()                                 # live theme switch (toolbar/rail/Home; see retheme)
        self._build_central()
        self._build_console()
        self.statusBar().showMessage("Open a journey, campaign, or field to begin.")
        self._build_mode_chip()
        self._build_drift_chip()
        self._build_version_label()
        self._restore_layout()                     # window/splitters/console from last session (best-effort)

    # ---- beginner-mode chip ----
    def _build_mode_chip(self):
        """A quiet status-bar chip naming the beginner mode (Guided / Full), added left of the version chip.
        It exists because the cross-tab lever (ASK #12) makes the mode consequential -- a user who flips it
        now sees where it lives. Click / Enter / Space opens Preferences. Quiet tier (muted, no accent), a
        real keyboard tab stop with a visible focus ring (the QSS #modeChip:focus rule), and dial-proof --
        it sizes to its own text, so CALIBRE grows it cleanly with no hardcoded width."""
        self.mode_chip = QToolButton()
        self.mode_chip.setObjectName("modeChip")
        self.mode_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode_chip.setFocusPolicy(Qt.FocusPolicy.TabFocus)   # reachable by Tab; not a click-focus grabber
        self.mode_chip.clicked.connect(self._open_preferences)
        self.statusBar().addPermanentWidget(self.mode_chip)
        self._refresh_mode_chip()

    def _refresh_mode_chip(self):
        """Re-label the status-bar mode chip for the current beginner mode. Reads ``forms_qt._GUIDED`` live
        so a flip from Preferences/Ctrl-K/Cancel-revert always lands on the right word. A no-op until the
        chip is built (guarded, since the shell wires ``_apply_guided`` before the chrome in some paths)."""
        chip = getattr(self, "mode_chip", None)
        if chip is None:
            return
        from . import forms_qt
        guided = forms_qt._GUIDED
        chip.setText("Guided" if guided else "Full")
        chip.setToolTip(
            "Beginner mode: Guided — expert fields tuck into an Advanced drawer. Click to change in Preferences."
            if guided else
            "Beginner mode: Full — every field and expert drawer is shown. Click to change in Preferences.")
        chip.setAccessibleName("Beginner mode: " + ("Guided" if guided else "Full"))

    # ---- the DRIFT chip: is what I am looking at what the game is running? ----
    def _build_drift_chip(self):
        """A quiet status-bar chip answering the question the brief's loudest law depends on.

        *"One change per in-game test. When a build breaks, we need to know which edit did it."* -- and until
        now nothing in the toolkit could say WHICH edit, so obeying it meant holding the list in your head
        across an edit session. This chip carries the count; clicking it lists them.

        NO NEW MODAL, deliberately. The obvious placement for a one-change-per-test warning is a confirm on
        F9 -- but ASK #1 removed exactly that confirm on purpose ("make F9 a true one-key loop"), so putting
        one back would undo a ratified decision. An always-visible chip costs zero clicks and says the same
        thing earlier. Same tier/keyboard treatment as the mode chip beside it.
        """
        self.drift_chip = QToolButton()
        self.drift_chip.setObjectName("modeChip")          # the quiet chip tier, already styled + dial-proof
        self.drift_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.drift_chip.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.drift_chip.clicked.connect(self._open_drift)
        self.statusBar().addPermanentWidget(self.drift_chip)
        # Recomputing means parsing the project's tomls, and the edit funnel (_refresh_dirty_marks) is
        # documented as "free to call per keystroke" -- so the chip is coalesced behind a timer rather than
        # computed inline. Same shape as the find bar's restat timer.
        self._drift_timer = QTimer(self)
        self._drift_timer.setSingleShot(True)
        self._drift_timer.setInterval(350)
        self._drift_timer.timeout.connect(self._refresh_drift_chip)
        self._drift_snapshot = None                        # cached snapshot payload for the open project
        self._refresh_drift_chip()

    def _drift_files(self, *, from_disk=False):
        """``{label: parsed_toml}`` for the current deploy target -- the project's own comparable content.

        ``from_disk`` picks WHICH truth: the snapshot taken at deploy time must record what was DEPLOYED (the
        bytes on disk that the subprocess read), while the live comparison must reflect what the user is
        LOOKING at (the open doc's in-memory data, unsaved edits included). Those differ, and conflating them
        would either hide unsaved work from the count or record edits that never reached the game.
        """
        unread = []                                        # members left out: they cannot be read
        if not from_disk:
            self._drift_unread = unread                    # the chip's tooltip names them (_refresh_drift_chip)
        t = self._deploy_target()
        if not t:
            return {}
        target = Path(t)
        out = {}

        def parse(path, label):
            if not from_disk:
                for m, doc in getattr(self, "_docs", {}).items():         # prefer the LIVE doc when open
                    if getattr(doc, "path", None) and Path(doc.path) == path:
                        out[label] = doc.data
                        return
            try:
                if from_disk:
                    # the snapshot records the very bytes the deploy subprocess reads: a fresh parse
                    out[label] = tomllib.loads(path.read_text(encoding="utf-8"))
                else:
                    # The LIVE count runs on every typing pause, and an unopened member has not changed
                    # since the last pause -- the mtime+size cache serves it without a re-parse (an edit
                    # on disk changes the signature and IS re-read). It hands back a private copy.
                    out[label] = tomlcache.load_toml(path)
            except (OSError, ValueError) as e:            # ValueError: TOMLDecodeError AND a non-UTF-8 file
                # An unreadable member is simply absent -- never a crash here -- but it is SAID, once per
                # distinct failure: a silent skip made a broken member look like "no changes".
                unread.append(path)
                self._drift_log_once(
                    f"member {path}: {type(e).__name__}: {e}",
                    f'Could not read {path.name} ({e}). The "game:" count of changes since your last deploy '
                    f'leaves it out.',
                    "drift chip: skipping %s, which cannot be read: %s", path, e)
        parse(target, target.name)
        # A campaign's edits live in its MEMBER field.tomls, so a campaign snapshot that covered only
        # campaign.toml would report "no changes" after a day of editing rooms. `member_paths` is the shell's
        # own name -> path map, already built on open.
        if self.plan is not None and self.campaign_path is not None:
            for name, p in sorted(getattr(self, "member_paths", {}).items()):
                with contextlib.suppress(OSError):
                    parse(Path(p), f"{name}")
        return out

    def _drift_changes(self):
        """``(snapshot, changes)`` for the open project. ``snapshot`` is None before its first deploy.

        GATED ON SOMETHING BEING OPEN, via the same ``_current_target()`` predicate Home's guide uses -- not on
        the Build tab's path box. Closing a project deliberately LEAVES that box set (round 10 persists the
        destination choice), so a chip keyed on it alone went on reporting "in sync" about a project the user
        had just closed. The chip describes what you have open; nothing open, nothing to say.
        """
        if self._current_target()[0] is None:
            return None, []
        t = self._deploy_target()
        if not t:
            return None, []
        if self._drift_snapshot is None or self._drift_snapshot.get("project") != str(t):
            self._drift_snapshot = deploysnap.read(t) or {"project": str(t), "absent": True}
        snap = self._drift_snapshot
        if snap.get("absent"):
            return None, []
        return snap, deploysnap.changes(snap, self._drift_files())

    def _drift_reset(self):
        """A different project is open: the cached snapshot describes the old one. Drop it and re-read."""
        self._drift_snapshot = None
        self._drift_logged = set()             # a new project's failures are news, even when worded the same
        self._refresh_drift_chip()

    def _refresh_drift_chip(self):
        """Re-label the chip from the live state. Hidden entirely when it has nothing true to say."""
        chip = getattr(self, "drift_chip", None)
        if chip is None:
            return
        try:
            snap, changes = self._drift_changes()
        except Exception as e:                             # noqa: BLE001 -- diagnostics must never break the UI
            # ...and must never hide their own breakage either: this used to swallow EVERY error with no
            # trace, so a bug here looked exactly like "never deployed". Logged with its traceback, once
            # per distinct error (the chip refreshes on every typing pause).
            self._drift_log_once(
                f"refresh: {type(e).__name__}: {e}",
                f'Could not compare this project with your last deploy ({type(e).__name__}: {e}). The "game:" '
                f'chip is hidden until it can.',
                "drift chip: could not compare the project with the last deploy", exc=True)
            chip.setVisible(False)
            return
        if snap is None:
            # No project open, or this one has never been deployed from here. There is no drift to report and
            # a chip reading "0 changes" would imply the game is running something. THE GOES-AWAY LAW.
            chip.setVisible(False)
            return
        chip.setVisible(True)
        n = len(changes)
        ago = deploysnap.age_str(snap)
        if not n:
            chip.setText("game: in sync")
            chip.setToolTip(f"The project matches what you deployed {ago}. Click for details.")
        else:
            chip.setText(f"game: {n} ahead")
            law = ("" if n == 1 else
                   "  ⚠ More than one change is under this test — if it breaks, you will not know which edit "
                   "did it.")
            chip.setToolTip(f"{tomldiff.summarize(changes)} since the deploy {ago}."
                            f"{law}  Click to list them.")
        chip.setAccessibleName(f"Changes since the last deploy: {tomldiff.summarize(changes)}")
        # A member that cannot be read is OUT of the count, so the count may be short: say so for as long as
        # it is true (the status-bar line from _drift_log_once is said once, and the next message replaces it).
        unread = getattr(self, "_drift_unread", None) or []
        left_out = (f"Left out of the count, because it cannot be read: {', '.join(p.name for p in unread)}."
                    if unread else "")
        if left_out:
            chip.setToolTip(f"{chip.toolTip()}  {left_out}")
        chip.setAccessibleDescription(left_out)

    def _drift_log_once(self, key, say, msg, *args, exc=False):
        """Report a drift-chip failure ONCE per distinct ``key`` per project -- the chip re-runs on every
        typing pause, so an unconditional report would repeat the same line every 350 ms for as long as a
        member stays broken.

        Two sinks, because one of them reaches nobody: ``msg`` goes to this module's logger (a developer
        running from a console sees it), and ``say`` -- plain words, naming the file and what it costs -- to
        the status bar. The log ALONE was "logged instead of hidden" only on paper: the app runs under
        pythonw, where sys.stderr is None, nothing attaches a handler, and logging's last resort drops the
        record. The status bar is where the shell already says such things ("No longer exists: ...")."""
        seen = getattr(self, "_drift_logged", None)
        if seen is None:
            seen = self._drift_logged = set()
        if key in seen:
            return
        seen.add(key)
        (_log.exception if exc else _log.warning)(msg, *args)
        self.statusBar().showMessage(say)

    def _note_drift(self):
        """Ask for a chip refresh (coalesced). Safe to call per keystroke."""
        if getattr(self, "_drift_timer", None) is not None:
            self._drift_timer.start()

    def _open_drift(self):
        """The change list: what is different between this project and the last thing you deployed."""
        snap, changes = self._drift_changes()
        dlg = QDialog(self)
        dlg.setWindowTitle("Since your last deploy")
        lay = QVBoxLayout(dlg)
        if snap is None:
            lay.addWidget(widgets.role_label(
                "Nothing has been deployed from this project yet, so there is nothing to compare against.\n"
                "Deploy once (F9) and this will list every edit you make afterwards.", "body"))
        else:
            head_text = tomldiff.summarize(changes) + f" since the deploy {deploysnap.age_str(snap)}"
            head = widgets.role_label(head_text[:1].upper() + head_text[1:],   # 'no changes…' is a heading:
                                      "head")                                  # sentence case, not a fragment
            lay.addWidget(head)
            where = snap.get("dest")
            now = self.build_deploy.deploy_dest_key() if getattr(self, "build_deploy", None) else None
            sub = f"That deploy went to {self._dest_phrase(where)}."
            if where and now and list(now) != list(where):
                # The snapshot is keyed by PROJECT, not by destination (see deploysnap.write) -- so say it
                # plainly rather than silently comparing across two different places.
                sub += f"  You are now aimed at {self._dest_phrase(now)}."
            lay.addWidget(widgets.caption(sub))
            if len(changes) > 1:
                lay.addWidget(widgets.notice(
                    "More than one change is under this test. If it breaks, you will not know which edit did "
                    "it — the project's own rule is one change per in-game test.", kind="warn"))
            # A LIST, not a QPlainTextEdit, and that is fit_dialog's OWN mechanism rather than a new one:
            # it sizes a populated QListWidget from real content (longest row, up to `list_rows`), while a
            # text box's sizeHint is a fixed ~256x192 whatever is in it -- which is exactly why the first
            # cut opened 368px tall for three rows. The list also brings keyboard navigation and a per-row
            # tooltip carrying the UNELIDED values for free.
            box = PlaceholderListWidget("The project matches what is deployed.", self.pal["muted"])
            # NO mono property here, and the first cut's was a silent no-op anyway: style.py's rule is
            # `QLabel[mono="true"], QLineEdit[mono="true"]` -- setting it on a QListWidget styles nothing.
            # Proportional is also the RIGHT call by the kit's own DICTION rule (widgets.kv: mono is for
            # machine tokens, never prose, because "mono on a sentence reads as a bug"). These rows are both
            # at once -- a dotted path AND a line of dialogue -- so the prose half wins.
            box.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
            last = None
            for c in changes:
                if c.file and c.file != last:              # GROUP by file: a campaign's rows read per room
                    # a heading is not a row you can pick -- and not a greyed-out one either: list_heading
                    # keeps it in the text ink the sheet would otherwise mute an unpickable row to
                    widgets.list_heading(box, c.file, bold=True)
                    last = c.file
                it = QListWidgetItem(("   " if c.file else "") + c.render(with_file=False))
                if c.kind == tomldiff.CHANGED:             # the full values, unelided, on hover
                    it.setToolTip(f"was: {c.old!r}\nnow: {c.new!r}")
                box.addItem(it)
            lay.addWidget(box, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(dlg.reject)
        bb.accepted.connect(dlg.accept)
        lay.addWidget(bb)
        widgets.fit_dialog(dlg, ch=86, lines=max(4, min(len(changes) + 2, 20)))
        self._exec_and_free(dlg)

    def _capture_deploy_snapshot(self):
        """Called when a deploy LAUNCHES: remember what is being deployed, from disk.

        AT LAUNCH, NOT ON SUCCESS. A build takes seconds and the user keeps working -- read the files after
        the subprocess returns and a save landed mid-run would be recorded as "already deployed", so the very
        edit under test would vanish from the next comparison. Captured here, promoted only if it succeeded.
        """
        t = self._deploy_target()
        self._pending_snapshot = (t, self._drift_files(from_disk=True)) if t else None

    def _commit_deploy_snapshot(self):
        """A deploy SUCCEEDED: promote the pending capture, so "since the last deploy" now means this one."""
        pend = getattr(self, "_pending_snapshot", None)
        self._pending_snapshot = None
        if not pend or not pend[1]:
            return
        t, files = pend
        deploysnap.write(t, files, dest=getattr(self, "_deployed_dest", None),   # captured at launch
                         field_id=getattr(self, "_deployed_field_id", None))
        self._drift_snapshot = None                        # force a re-read on the next chip refresh
        self._refresh_drift_chip()

    _DEST_PHRASE = {"test": "the shared test slot", "install": "your game (Install to game)",
                    "inplace": "in place, over its donor", "own": "its own field id",
                    "campaign": "a campaign deploy", "journey": "a journey deploy", "battle": "a battle deploy"}

    def _dest_phrase(self, dest) -> str:
        """A deploy destination as English. ``deploy_dest_key()`` returns a tuple whose first element is the
        kind and whose second (when present) is the donor/id -- readable to the code, not to a reader."""
        if not dest:
            return "an unknown destination"
        head = str(dest[0])
        tail = next((str(x) for x in list(dest)[1:] if x not in (None, "")), "")
        return self._DEST_PHRASE.get(head, head) + (f" ({tail})" if tail else "")

    # ---- version + update check ----
    def _build_version_label(self):
        """A clickable version chip in the status bar — always shows the running version, and lights up
        (accent) when a newer release is found. Click / Space opens the update dialog (manual check + the
        upgrade command).

        A BUTTON, on the mode chip's own tier (#modeChip): it was a QLabel with a patched mousePressEvent,
        so ANY mouse button opened it, Tab never reached it, a screen reader heard a bare "v1.0.0b22"
        with no hint it did anything, and it had no focus ring to show. The tier gives it the ring, the
        hover and the press; ``clicked`` is the left button only; the name says what it is and does."""
        self.version_label = QToolButton()
        self.version_label.setObjectName("modeChip")             # the quiet chip tier, styled + dial-proof
        self.version_label.setText(f"v{__version__}")
        self.version_label.setToolTip("ff9mapkit version — click to check for updates")
        self.version_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.version_label.setFocusPolicy(Qt.FocusPolicy.TabFocus)   # a Tab stop, like the chips beside it
        self.version_label.clicked.connect(self._open_update_dialog)
        self.statusBar().addPermanentWidget(self.version_label)
        self._retint_version_chip()

    def _retint_version_chip(self):
        """Set the status-bar version chip's state (plain vs. accented 'update available') and its spoken
        name. The INK is the app sheet's (#modeChip, and its [state="update"] rule), so a live theme switch
        recolours it with no inline sheet to re-tint; this only says which state it is in."""
        res = self._update_result
        newer = bool(res and res.get("newer"))
        self.version_label.setProperty("state", "update" if newer else "")
        widgets.repolish(self.version_label)
        # THE NAME STARTS WITH THE WORDS ON THE CHIP (WCAG 2.5.3, label in name): a voice-control user says
        # what they SEE -- "click update" -- and a name that never says "update" is a button they cannot hit.
        # The words are the chip's own text read back, less its two marks (the · separator and the ▸
        # pointer, which a reader would spell out by their Unicode names), so the two cannot drift apart.
        shown = " ".join(t for t in self.version_label.text().split() if t not in ("·", "▸"))
        if newer:
            name = f"{shown}: ff9mapkit {res.get('latest')} is available, press to see how to upgrade"
        else:
            name = f"{shown}: ff9mapkit version, press to check for updates"
        self.version_label.setAccessibleName(name)

    def event(self, e):                                       # noqa: N802 (Qt override)
        if icons.is_dpr_change(e):                            # never the type by name: Qt 6.5 has none
            self._on_dpr_change()
        return super().event(e)

    def _on_dpr_change(self):
        """The window's screen ratio changed: it moved to another monitor, or that monitor's scale changed.
        Every SVG icon carries a render per screen ratio that existed when it was built, so a move between
        those monitors needs nothing (the labels and the map re-render themselves). A ratio NO screen had
        then -- a monitor plugged in mid-session, a scale changed -- means the family was rendered for the
        wrong set: drop the old renders and rebuild every icon for the new one (the theme path re-tints
        them all)."""
        now = icons.screen_dprs()
        if now == getattr(self, "_icon_dprs", now):
            return
        self._icon_dprs = now
        icons.clear_cache()
        self.retheme(self.pal)

    def _icon_color(self, role):
        """Resolve an icon-tint ROLE to a hex from the current palette -- a DERIVED token too (``accent_text``,
        ``focus``: not in the raw ``self.pal``, so a bare ``.get`` silently drew them in body text) -- falling
        back to body text for a name that is neither."""
        if role in self.pal:
            return self.pal[role]
        try:
            return self._derived(role)
        except KeyError:
            return self.pal["text"]

    def _set_btn_icon(self, btn, name, role="text", size=16):
        """Give a button an SVG icon tinted by ``role``, and register it so a live theme switch re-tints it."""
        apply = lambda: btn.setIcon(icons.icon(name, self._icon_color(role), size))  # noqa: E731
        apply()
        self._icon_retint.append(apply)

    def _set_lbl_icon(self, lbl, name, role="text", size=16):
        """Put an SVG icon pixmap on a QLabel (tinted by ``role``, at the label's own screen ratio), registered
        for live re-tint."""
        apply = lambda: icons.set_label_icon(lbl, name, self._icon_color(role), size)  # noqa: E731
        apply()
        self._icon_retint.append(apply)

    def retheme(self, pal):
        """Apply ``pal`` LIVE: swap the global stylesheet, then re-tint the small remaining chrome that is
        NOT QSS-driven (the version chip's 2-state colour, the doc-mode chip, the unsaved-changes dot, the
        breadcrumb bar's own background, and the SVG icons — a fresh colour is a fresh render). Everything
        role/#id-styled (labels, Info Hub button, inspector body, console/crumb strips) re-tints
        automatically via ``setStyleSheet(qss)`` below."""
        self.pal = pal
        app = QApplication.instance()
        if app is not None:
            _apply_app_theme(app, pal)                        # keep the app-wide palette in step with the QSS
        self.setStyleSheet(qss(pal, self._density, self._text_scale))
        self._retint_tree_icons()                             # tree type icons (+ the unsaved dot) re-render for pal
        self._retint_doc_labels()                             # a mounted panel's '(unsaved)' tails: inline ink
        if getattr(self, "insp_sketch", None) is not None:
            self.insp_sketch.retheme(pal)                     # the room map paints, so no sheet reaches it
        for _dial in self.findChildren(facingdial.FacingDial):
            _dial.retheme(pal)                                # ...and so does a facing compass in an open form
        if getattr(self, "problems", None) is not None:
            self.problems.placeholder_color = pal["muted"]    # the empty-state hint follows the theme
        for _svd in (getattr(self, "story_state", None), getattr(self, "item_equip", None)):
            _sl = getattr(_svd, "slots", None)                # the save docs' empty slot-list hint (painted, not QSS)
            if isinstance(_sl, PlaceholderListWidget):
                _sl.placeholder_color = pal["muted"]
        self._retint_version_chip()                           # dynamic 2-state (accent 'update' vs muted)
        for _apply in getattr(self, "_icon_retint", []):      # toolbar / Home SVG icons -> re-render under pal
            _apply()
        self._refresh_deploy_btn()                            # the Deploy rocket follows accent_fg + enabled state
        if getattr(self, "crumb", None) is not None:
            self.crumb.repaint_pal(pal)                       # the bar's own bg/border + its icons (rebuilt on set)
            self._set_chip(getattr(self, "_chip_mode", None)) # the doc-mode chip (dynamic colour per mode)
        if getattr(self, "map", None) is not None:
            self.map.retheme(pal)                             # the custom-painted campaign map (nodes + empty-state)
        if getattr(self, "world_doc", None) is not None:
            self.world_doc.retheme(pal)                       # the world atlas canvas + its tinted guide glyph
        if getattr(self, "sounds_doc", None) is not None:
            self.sounds_doc.retheme(pal)                      # its transport icons + guide glyph are tinted
        if getattr(self, "summons_doc", None) is not None:
            self.summons_doc.retheme(pal)                     # its page ground + guide glyph are tinted
        if getattr(self, "behavior_doc", None) is not None:
            self.behavior_doc.retheme(pal)                    # the stage canvas + guide glyph paint too
        if getattr(self, "cutscene_doc", None) is not None:
            self.cutscene_doc.retheme(pal)                    # its stage canvas + guide glyph too
        if getattr(self, "trace_doc", None) is not None:
            self.trace_doc.retheme(pal)                       # the backdrop canvas paints too
        if getattr(self, "editor_room", None) is not None:
            self.editor_room.retheme(pal)                     # its backdrop canvas and its map paint too
        if getattr(self, "floorplan_doc", None) is not None:
            self.floorplan_doc.retheme(pal)                   # the plan chart paints too
        if getattr(self, "_find_bar", None) is not None:
            self._find_bar.retheme(pal)                       # both highlight tiers are QTextCharFormats --
                                                              # QPainter-side, so the sheet cannot reach them
        self._restyle_home()                                  # Home bakes pal into its rows (no sheet reaches)

    def _apply_density(self, density):
        """Switch UI density LIVE (comfortable/compact) -- just re-render the QSS with the new padding profile;
        no palette change. Used by Preferences' live preview and the Ctrl-K toggle."""
        self._density = density if density in prefs.DENSITIES else "comfortable"
        self.setStyleSheet(qss(self.pal, self._density, self._text_scale))
        self._sync_console_floor()                 # row padding is part of what the console's floor holds
        if getattr(self, "_hero", None) is not None:
            self._hero.set_density(self._density, self._text_scale)   # the band's metrics are PYTHON -- a QSS
                                                                      # re-render alone leaves its old height
        self._restyle_home()

    def _toggle_density(self):
        """Flip Comfortable <-> Compact and persist it (the Ctrl-K quick command)."""
        self._apply_density("compact" if self._density == "comfortable" else "comfortable")
        prefs.set_density(self._density)
        self.statusBar().showMessage(f"Density: {self._density}", 3000)

    def _apply_text_scale(self, pct):
        """Switch the TEXT SIZE live -- re-render the QSS with the type table at `pct` percent.

        The whole feature is one re-render because QUARTO P3 put all eight sizes in one table and CALIBRE
        put the two boxes-drawn-around-text (the "?" badge's circle, the console head's buttons) into the
        sheet beside them. A pin left in Python would freeze while its text grew, and any widget built
        before the change would keep the stale box.

        WHY AN IN-APP DIAL AND NOT THE OS: the app cannot follow Windows' text slider -- Qt cannot see it
        (see prefs.TEXT_SCALES). Display -> Scale already works and is a different setting.
        """
        self._text_scale = pct if pct in prefs.TEXT_SCALES else 100
        self.setStyleSheet(qss(self.pal, self._density, self._text_scale))
        self._sync_console_floor()                 # the console's floors are px set from Python
        # The Info Hub / concept cards are HTML in a QTextEdit -- a widget stylesheet OUT-RANKS the sheet
        # above and survives its re-render, so they have to be told. Same owner + lifecycle as set_guided.
        # Imported HERE, not at module scope: `_fq` in __init__ is a LOCAL, and reaching for it from this
        # method is a NameError that 3621 passing tests did not see, because nothing drove the live dial.
        from . import forms_qt as _fq
        _fq.set_text_scale(self._text_scale)
        if getattr(self, "_hero", None) is not None:
            # PLINTH: the band paints with QPainter, so no QSS reaches it -- it has to be TOLD. This call
            # already existed and was inert (it re-applied the density and dropped the scale on the floor),
            # which is why the front door used to sit at 156px while every tab around it grew.
            self._hero.set_density(self._density, self._text_scale)
        if getattr(self, "_lede", None) is not None:
            self._lede.set_scale(self._text_scale)     # the card's mark is PAINTED -- see LedeCard._up
        if getattr(self, "insp_sketch", None) is not None:
            self.insp_sketch.set_scale(self._text_scale)   # the Inspector's room map paints too
        for _dial in self.findChildren(facingdial.FacingDial):
            _dial.set_scale(self._text_scale)              # a facing compass in the open form: painted, and
                                                           # its form is not rebuilt by a text-size change
        if getattr(self, "map", None) is not None:
            self.map.set_scale(self._text_scale)       # the campaign map is a QGraphicsScene -- same story
        if getattr(self, "world_doc", None) is not None:
            self.world_doc.set_scale(self._text_scale)  # the world atlas canvas paints too
        if getattr(self, "behavior_doc", None) is not None:
            self.behavior_doc.set_scale(self._text_scale)   # the behavior stage canvas too
        if getattr(self, "cutscene_doc", None) is not None:
            self.cutscene_doc.set_scale(self._text_scale)   # the cutscene stage canvas too
        if getattr(self, "trace_doc", None) is not None:
            self.trace_doc.set_scale(self._text_scale)      # the backdrop canvas too
        if getattr(self, "editor_room", None) is not None:
            self.editor_room.set_scale(self._text_scale)    # the Editor's room (its canvas and map) too
        if getattr(self, "floorplan_doc", None) is not None:
            self.floorplan_doc.set_scale(self._text_scale)  # the plan chart + its findings list
        self._restyle_home()                                # Home bakes the dial into its step numbers

    def _set_theme(self, mode):
        """Apply a theme LIVE and persist it (the Ctrl-K quick command).

        One command PER theme rather than a cycler or a sub-picker: the palette is fuzzy-matched, so
        "mist" lands "Theme: Mist (FF9)" in two keystrokes, which beats both cycling through eight and
        four clicks into Preferences. Persists immediately -- unlike Preferences' live preview, there is
        no Cancel to revert to, so a Ctrl-K pick is a decision, not a trial.
        """
        self.retheme(pick_palette(mode))
        prefs.set_theme(mode)
        self.statusBar().showMessage(f"Theme: {dict(THEME_CHOICES).get(mode, mode)}", 3000)

    def _toggle_motion(self):
        """Flip UI motion on <-> off and persist it (the Ctrl-K quick command). Explicit on/off overrides the
        'auto' (match-system) default; nothing here loops or auto-plays."""
        new = "off" if anim.enabled() else "on"
        anim.configure(new)
        prefs.set_motion(new)
        self.statusBar().showMessage(f"Motion: {new}", 3000)

    def _apply_guided(self, on):
        """Set Guided/Full beginner mode LIVE + re-mount the open form so it applies now. Guided tucks each
        form's expert fields into an 'Advanced options' drawer; Full shows every field inline. Nothing removed.

        The CROSS-TAB LEVER (ASK #12): 'Full' also opens every expert drawer on the doc tabs (builddoc's
        Advanced, importdoc's Walk-as + 'More ways to import') and re-renders the
        _GUIDED-gated Battle panel -- so flipping the mode is consequential everywhere, not just on the
        open form. Each doc's ``apply_guided`` fences its own computed auto-expand overrides (a configured
        Walk-as swap) so those keep WINNING over the mode default (chair
        ruling). Re-callable from the live Preferences preview AND its Cancel-revert path."""
        from . import forms_qt
        forms_qt.set_guided(bool(on))
        if getattr(self, "tree", None) is not None and self.tree.currentItem() is not None:
            self._on_select()                              # re-render the current form under the new mode
        for _doc in (getattr(self, "build_deploy", None), getattr(self, "coop_doc", None),
                     getattr(self, "import_field", None), getattr(self, "battle", None)):
            if _doc is not None and hasattr(_doc, "apply_guided"):
                _doc.apply_guided(bool(on))
        self._refresh_mode_chip()                          # keep the status-bar mode chip in step

    def _toggle_guided(self):
        """Flip Guided <-> Full and persist it (the Ctrl-K quick command)."""
        from . import forms_qt
        on = not forms_qt._GUIDED
        prefs.set_guided(on)
        self._apply_guided(on)
        self.statusBar().showMessage(
            "Beginner mode: Guided — expert fields tucked into an Advanced drawer" if on
            else "Beginner mode: Full — every field shown inline", 5000)

    def startup_update_flow(self):
        """First-run opt-in prompt, then (if opted in) a quiet once-a-day background check. Called from
        :func:`main` AFTER show(); NEVER under --smoke (the smoke path returns before show, so no network
        call and no modal ever run headless). NO-OP from a SOURCE CHECKOUT — not uv/pip-managed, so a dev
        updates via git, not `uv tool upgrade` (set FF9MAPKIT_UPDATE_CHECK=1 to force it on for testing)."""
        if not update_check.auto_check_allowed():
            return
        if not update_check.was_prompted():
            ans = QMessageBox.question(
                self, "Check for updates?",
                "Check pypi.org once a day for a newer Dream World IX (ff9mapkit) release?\n\n"
                "Only the version number is fetched — no personal data is sent. You can change this anytime "
                "by clicking the version in the bottom-right.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            update_check.set_preference(ans == QMessageBox.StandardButton.Yes)
        if update_check.should_check_now():
            self._start_update_check()

    def _start_update_check(self, manual=False):
        """Run the PyPI check OFF the UI thread; the result returns via a queued signal (never blocks)."""
        if getattr(self, "_upd_busy", False):
            return
        self._upd_busy = True
        if manual and getattr(self, "_upd_dialog", None) is not None:
            self._upd_check_btn.setEnabled(False)
            self._refresh_update_dialog()
        sig = _UpdateSignals()
        sig.done.connect(lambda res, m=manual: self._on_update_result(res, m))
        self._upd_sig = sig                            # keep the QObject alive until it fires
        threading.Thread(target=lambda: sig.done.emit(update_check.check()), daemon=True).start()

    def _on_update_result(self, res, manual):
        self._upd_busy = False
        self._update_result = res
        if res.get("newer"):                           # light up the status-bar chip
            self.version_label.setText(f"v{__version__}  ·  update ▸")
            self.version_label.setToolTip(f"ff9mapkit {res['latest']} is available — click for upgrade steps")
        self._retint_version_chip()
        if getattr(self, "_upd_dialog", None) is not None:
            self._upd_check_btn.setEnabled(True)
            self._refresh_update_dialog()
        elif manual:
            self._open_update_dialog()

    def _open_update_dialog(self):
        dlg = QDialog(self)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dlg.setWindowTitle("Dream World IX — updates")
        lay = QVBoxLayout(dlg)
        tag = "" if update_check.is_installed() else "  ·  source checkout"
        lay.addWidget(QLabel(f"<b>ff9mapkit</b>   v{__version__}{tag}"))
        self._upd_status = QLabel()
        self._upd_status.setWordWrap(True)
        self._upd_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self._upd_status)
        self._upd_cmd_box = QWidget()                  # shown only when a newer version exists
        cb = QVBoxLayout(self._upd_cmd_box)
        cb.setContentsMargins(0, 0, 0, 0)
        cmd_row = QHBoxLayout()
        self._upd_cmd = QLineEdit()
        self._upd_cmd.setReadOnly(True)
        cmd_row.addWidget(self._upd_cmd, 1)
        copy = QPushButton("Copy")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self._upd_cmd.text()))
        cmd_row.addWidget(copy)
        cb.addLayout(cmd_row)
        btn_row = QHBoxLayout()
        self._upd_go = QPushButton("Upgrade && restart")    # && -> a literal & in a Qt button label
        self._upd_go.setObjectName("accent")
        self._upd_go.setToolTip("Close the app, run `uv tool upgrade ff9mapkit`, and reopen")
        self._upd_go.clicked.connect(self._run_upgrade)
        btn_row.addWidget(self._upd_go)
        pypi = QPushButton("Open the PyPI page")
        pypi.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(update_check.PYPI_PROJECT_URL)))
        btn_row.addWidget(pypi)
        btn_row.addStretch(1)
        cb.addLayout(btn_row)
        lay.addWidget(self._upd_cmd_box)
        lay.addStretch(1)
        row = QHBoxLayout()
        self._upd_check_btn = QPushButton("Check for updates")
        self._upd_check_btn.setEnabled(not getattr(self, "_upd_busy", False))
        self._upd_check_btn.clicked.connect(lambda: self._start_update_check(manual=True))
        row.addWidget(self._upd_check_btn)
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(dlg.accept)
        row.addWidget(close)
        lay.addLayout(row)
        self._upd_dialog = dlg
        dlg.finished.connect(lambda _r: setattr(self, "_upd_dialog", None))
        self._refresh_update_dialog()
        # lines= because the content ARRIVES LATER: the upgrade-command box is hidden until a check
        # returns, and a dialog sized to the empty state would jump when it appears.
        widgets.fit_dialog(dlg, ch=76, lines=11)
        dlg.exec()

    def _refresh_update_dialog(self):
        """Repaint the open update dialog from ``self._update_result`` / the busy flag (no-op if closed)."""
        if getattr(self, "_upd_dialog", None) is None:
            return
        res = self._update_result
        if getattr(self, "_upd_busy", False):
            self._upd_status.setText("Checking pypi.org…")
            self._upd_cmd_box.setVisible(False)
        elif res is None:
            self._upd_status.setText("Click “Check for updates” to ask pypi.org for a newer release.")
            self._upd_cmd_box.setVisible(False)
        elif not res.get("ok"):
            self._upd_status.setText("Couldn't reach pypi.org (offline?). Try again later.")
            self._upd_cmd_box.setVisible(False)
        elif res.get("newer") and update_check.is_installed():
            self._upd_status.setText(f"<b>Update available:</b> {res['latest']}  (you have {res['current']}).<br>"
                                     "Run this in a terminal, then restart the app:")
            self._upd_cmd.setText(update_check.UPGRADE_COMMAND)
            self._upd_cmd_box.setVisible(True)
        elif res.get("newer"):                         # newer on PyPI, but we're a SOURCE CHECKOUT (not uv/pip)
            self._upd_status.setText(f"The latest published release is <b>{res['latest']}</b> — you're running "
                                     f"v{res['current']} from a <b>source checkout</b>. Update the checkout with "
                                     "<code>git pull</code>; <code>uv tool upgrade</code> only affects an "
                                     "installed copy.")
            self._upd_cmd_box.setVisible(False)
        else:
            self._upd_status.setText(f"You're on the latest release (v{res['current']}).")
            self._upd_cmd_box.setVisible(False)

    def _run_upgrade(self):
        """Tier-3 one-click upgrade for an INSTALLED copy. ``uv`` can't replace the tool's venv while THIS
        process is running (Windows holds the loaded DLLs locked), so we hand off to a small detached
        helper that waits for us to exit, runs the upgrade, then relaunches — and quit. Anything we can't
        resolve (no ``uv`` on PATH, or not Windows) degrades to showing the manual command."""
        import shutil
        import subprocess

        uv = shutil.which("uv")
        if not uv or os.name != "nt":
            QMessageBox.information(
                self, "Upgrade ff9mapkit",
                "Run this in a terminal, then reopen the app:\n\n"
                f"    {update_check.UPGRADE_COMMAND}")
            return
        if getattr(self, "proc", None) and self.proc.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.information(                        # a job child shares this venv -> would hold it locked
                self, "Upgrade ff9mapkit",
                "A build/deploy job is still running. Let it finish, then upgrade.")
            return
        latest = (self._update_result or {}).get("latest") or "the latest release"
        if QMessageBox.question(
                self, "Upgrade & restart",
                f"Update to {latest}?\n\nThe app will close, update from PyPI in a terminal window, "
                "and reopen automatically.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes) != QMessageBox.StandardButton.Yes:
            return
        if not self.close():                               # closeEvent is the ONE ask (fields + trace); the
            return                                         # updater starts only once it is accepted
        launcher = (shutil.which("ff9mapkit-workspace")
                    or str(Path.home() / ".local" / "bin" / "ff9mapkit-workspace.exe"))
        try:
            script = provision._user_dir("config") / "upgrade.ps1"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text(_UPGRADE_PS1, encoding="utf-8")
            subprocess.Popen(                              # detached: survives our exit in its own console
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                 "-AppPid", str(os.getpid()), "-Uv", uv, "-Launcher", launcher],
                creationflags=subprocess.CREATE_NEW_CONSOLE)
        except OSError as e:
            QMessageBox.warning(
                self, "Upgrade ff9mapkit",
                f"Couldn't start the updater ({e}). Run this in a terminal instead:\n\n"
                f"    {update_check.UPGRADE_COMMAND}")
            return
        QApplication.quit()

    def _open_preferences(self):
        """A small settings dialog: pick a theme (applied live as you choose) and toggle the daily update
        check. The theme persists via :mod:`..prefs`; Cancel/Esc reverts the live preview."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Preferences")
        lay = QVBoxLayout(dlg)
        form = QFormLayout()
        combo = QComboBox()
        for mode, label in THEME_CHOICES:
            combo.addItem(label, mode)
        ix = combo.findData(prefs.theme())
        combo.setCurrentIndex(ix if ix >= 0 else 0)
        combo.currentIndexChanged.connect(lambda i: self.retheme(pick_palette(combo.itemData(i))))
        form.addRow("Theme", combo)
        dens_combo = QComboBox()
        for mode, label in (("comfortable", "Comfortable — roomier (default)"), ("compact", "Compact — tighter")):
            dens_combo.addItem(label, mode)
        dix = dens_combo.findData(self._density)
        dens_combo.setCurrentIndex(dix if dix >= 0 else 0)
        dens_combo.currentIndexChanged.connect(lambda i: self._apply_density(dens_combo.itemData(i)))
        form.addRow("Density", dens_combo)
        # CALIBRE. Sits under Density because they are the same KIND of control -- how the app is set, not
        # what it is. Labelled "Text size" and not "Zoom": it scales TYPE (and the two boxes drawn around
        # type), never the whole UI, which is what Windows' Display -> Scale already does correctly.
        scale_combo = QComboBox()
        # HEED: when Windows' own text slider is set and the user has not overridden it, that rung is the
        # DEFAULT -- so say so here rather than in the code only. An app that quietly scales when nothing
        # else on the desktop does reads as broken rather than considerate, and this line is the whole
        # difference: it turns an unexplained size into a setting the user recognises as their own.
        os_pct = prefs.os_text_scale()
        for pct in prefs.TEXT_SCALES:
            tag = ""
            if pct == os_pct and os_pct != 100:
                tag = "  — following Windows text size"
            elif pct == 100 and os_pct == 100:
                tag = "  — default"
            scale_combo.addItem(f"{pct}%{tag}", pct)
        six = scale_combo.findData(self._text_scale)
        scale_combo.setCurrentIndex(six if six >= 0 else 0)
        scale_combo.currentIndexChanged.connect(lambda i: self._apply_text_scale(scale_combo.itemData(i)))
        form.addRow("Text size", scale_combo)
        mode_combo = QComboBox()
        for val, label in ((True, "Guided — tuck expert fields into an Advanced drawer (default)"),
                           (False, "Full — show every field inline")):
            mode_combo.addItem(label, val)
        mode_combo.setCurrentIndex(0 if prefs.guided() else 1)
        mode_combo.currentIndexChanged.connect(lambda i: self._apply_guided(mode_combo.itemData(i)))
        form.addRow("Beginner mode", mode_combo)
        motion_combo = QComboBox()
        for val, label in (("auto", "Match system (default)"), ("on", "On — subtle transitions"),
                           ("off", "Off — no animation")):
            motion_combo.addItem(label, val)
        mmix = motion_combo.findData(prefs.motion())
        motion_combo.setCurrentIndex(mmix if mmix >= 0 else 0)
        motion_combo.currentIndexChanged.connect(lambda i: anim.configure(motion_combo.itemData(i)))
        form.addRow("Motion", motion_combo)
        lay.addLayout(form)
        hint = QLabel("Applies instantly. “Match system” follows your Windows light/dark setting.")
        hint.setWordWrap(True)
        hint.setProperty("role", "muted")
        lay.addWidget(hint)
        restore = QCheckBox("Reopen the last project on launch")
        restore.setObjectName("restore_chk")
        restore.setToolTip("Pick up exactly where you left off — the most recent journey/campaign/field "
                           "opens automatically when the Workspace starts.")
        restore.setChecked(prefs.restore_session())
        lay.addWidget(restore)
        # ASK #1 (Wave A shipped the pref + skip-by-default; this is its Preferences row). A reversible deploy
        # (test slot / in-place fork) skips its confirm modal by default so F9 is a true one-keystroke loop;
        # ticking this opts the confirm back IN. Install-to-game + the wholesale campaign/journey deploys keep
        # their unconditional confirm regardless. Sibling pattern: read now, persist in _accept, drop on Cancel.
        confirm_rev = QCheckBox("Ask before reversible deploys (test slot / in-place fork)")
        confirm_rev.setObjectName("confirm_reversible_chk")
        confirm_rev.setToolTip("Off (default): F9 deploys straight to the test slot / in-place with no modal — "
                               "Revert undoes it in one click. On: a confirm appears first. Install to game and "
                               "campaign/journey deploys always confirm.")
        confirm_rev.setChecked(prefs.confirm_reversible_deploys())
        lay.addWidget(confirm_rev)
        # ASK #16 (raise/flash only -- the chair killed the synthetic tilde-tap). Opt-in, default OFF:
        # focus-stealing is intrusive as a default. Windows-only by mechanism; elsewhere it no-ops.
        raise_chk = QCheckBox("Bring the FF9 window to the front after a deploy")
        raise_chk.setObjectName("raise_game_chk")
        raise_chk.setToolTip("After a successful deploy, raise the running game so ~ (tilde) is one "
                             "keypress away. Off (default): the Workspace keeps focus. If Windows "
                             "refuses the raise, the game's taskbar button flashes instead.")
        raise_chk.setChecked(prefs.raise_game_after_deploy())
        lay.addWidget(raise_chk)
        if update_check.is_installed():
            chk = QCheckBox("Check pypi.org once a day for a newer release")
            chk.setObjectName("update_chk")
            chk.setChecked(update_check.is_enabled())
            lay.addWidget(chk)
        else:                                          # a source checkout: no auto-check (you update via git)
            chk = None                                 # -> a plain explanation, not a dead/disabled checkbox
            note = QLabel("Update checks apply to installed copies — you're running from a source checkout "
                          "(update with git pull).")
            note.setWordWrap(True)
            note.setProperty("role", "muted")
            lay.addWidget(note)
        lay.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        lay.addWidget(bb)
        original = self.pal
        original_density = self._density
        original_scale = self._text_scale
        original_guided = prefs.guided()
        original_motion = prefs.motion()
        state = {"ok": False}

        def _accept():
            state["ok"] = True
            prefs.set_theme(combo.currentData())
            prefs.set_density(dens_combo.currentData())
            prefs.set_text_scale(scale_combo.currentData())
            prefs.set_guided(bool(mode_combo.currentData()))
            prefs.set_motion(motion_combo.currentData())
            prefs.set_restore_session(restore.isChecked())
            prefs.set_confirm_reversible_deploys(confirm_rev.isChecked())
            prefs.set_raise_game_after_deploy(raise_chk.isChecked())
            if chk is not None:                           # the toggle only exists on an installed copy
                update_check.set_preference(chk.isChecked())
            dlg.accept()

        def _finish(_r):
            if not state["ok"]:                           # Cancel/Esc -> revert the live theme + density + mode preview
                # _apply_, never a bare assign. The sheet is only HALF of what the preview moved: the hero
                # band, the lede, the room sketch, the map, every facing dial and forms_qt's own
                # _TEXT_SCALE are told by _apply_text_scale / _apply_density, and retheme() re-renders
                # the QSS alone -- so an assign-only Cancel after a 150% preview left all of those at 150.
                # (The sheet gets built a couple of extra times; Cancel is not a hot path.)
                self._apply_density(original_density)
                self._apply_text_scale(original_scale)
                from . import forms_qt
                if forms_qt._GUIDED != original_guided:   # only revert the mode (and re-default the cross-tab
                    self._apply_guided(original_guided)   # drawers) if it was actually previewed-changed -- a
                                                          # blanket re-default would disturb drawers a Cancel
                                                          # never touched (the round-5 density lesson).
                anim.configure(original_motion)           # revert the live motion preview too
                self.retheme(original)                    # re-applies qss() with the restored density

        bb.accepted.connect(_accept)
        bb.rejected.connect(dlg.reject)
        dlg.finished.connect(_finish)
        widgets.fit_dialog(dlg, ch=74)
        self._exec_and_free(dlg)          # _accept / _finish read its widgets before exec returns

    def _concept_dialog(self, concept):
        """Build (but do NOT exec) the small themed concept card -- separated so it's grab-testable."""
        dlg = QDialog(self)
        dlg.setWindowTitle(concept.title)
        lay = QVBoxLayout(dlg)
        title = QLabel(concept.title)
        title.setProperty("role", "head")
        lay.addWidget(title)
        body = QLabel(concept.plain)
        body.setWordWrap(True)
        lay.addWidget(body)
        if concept.engine_term:
            aside = widgets.caption(f"Under the hood: {concept.engine_term}")
            aside.setContentsMargins(0, 4, 0, 0)
            lay.addWidget(aside)
        lay.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(dlg.accept)                # the Close button (Esc too) just dismisses
        bb.accepted.connect(dlg.accept)
        lay.addWidget(bb)
        widgets.fit_dialog(dlg, ch=72)
        return dlg

    def _show_concept(self, concept):
        """Pop a small, themed concept card explaining one domain term in plain language -- the shared viewer
        for the Ctrl-K 'What is X?' rows, a '?' jargon badge, and What's-This. ``concept`` may be a Concept or
        a free-text term (resolved via concepts.resolve); a miss is a silent no-op."""
        if isinstance(concept, str):
            concept = concepts.resolve(concept)
        if concept is None:
            return
        self._exec_and_free(self._concept_dialog(concept))

    def _show_concept_map(self):
        """Open the 'How it all fits' concept map -- a diagram of how a project nests (journey ▸ campaign ▸
        field ▸ contents), each box opening its plain-language card. The map is a QGraphicsScene, so the
        CALIBRE dial has to be THREADED (no stylesheet reaches painted text -- the mapview law)."""
        from .conceptmap import show_concept_map
        self._exec_and_free(show_concept_map(self, self.pal, self._show_concept, scale=self._text_scale))

    def _open_about(self):
        """An About box: icon, version + install mode, the provenance/license one-liner, and links."""
        mode = "installed" if update_check.is_installed() else "source checkout"
        dlg = QDialog(self)
        dlg.setWindowTitle("About Dream World IX")
        lay = QVBoxLayout(dlg)
        # The colophon earns the signet: the icon + wordmark sit in a card that paints the one gold mark
        # (ColophonMark), the same corner the hero and lede draw, at reduced ink. The left content margin
        # clears the mark's arm exactly as the lede's does.
        head_card = ColophonMark(self.pal, scale=self._text_scale)
        head = QHBoxLayout(head_card)
        head.setContentsMargins(ColophonMark._INSET + 22, 14, 16, 14)
        head.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(_app_icon().pixmap(48, 48))
        head.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        title = QLabel(f"<b>Dream World IX</b> · ff9mapkit<br>"
                       f"<span style='color:{self.pal['muted']}'>v{__version__} · {mode}</span>")
        head.addWidget(title, 1)
        lay.addWidget(head_card)
        # NOT registered for live retint: the About box is a short-lived modal rebuilt fresh on each open
        # with the current palette, and a retint lambda would outlive the dialog and touch a deleted widget.
        body = QLabel(
            "Build brand-new playable <i>Final Fantasy IX</i> fields — and faithfully fork the real ones — "
            "for the Memoria engine.<br><br>"
            "Ships no Final Fantasy IX game data; it operates only on a copy of the game you legally own. "
            "Unofficial, fan-made, not affiliated with or endorsed by Square Enix.<br><br>"
            "<a href='https://github.com/GameJawnsInc/Dream-World-IX'>Project on GitHub</a> &nbsp;·&nbsp; "
            "<a href='https://pypi.org/project/ff9mapkit/'>PyPI</a> &nbsp;·&nbsp; "
            "<a href='https://github.com/GameJawnsInc/Dream-World-IX/issues'>Report an issue</a><br><br>"
            "MIT licensed (© 2026 GameJawnsInc). The bundled engine patches modify "
            "<a href='https://github.com/Albeoris/Memoria'>Memoria</a> (MIT, © Albeoris).")
        body.setWordWrap(True)
        body.setOpenExternalLinks(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        lay.addWidget(body)
        lay.addStretch(1)
        row = QHBoxLayout()
        upd = QPushButton("Check for updates…")
        upd.clicked.connect(lambda: (dlg.accept(), self._open_update_dialog()))
        row.addWidget(upd)
        row.addStretch(1)
        close = QPushButton("Close")
        close.setObjectName("accent")
        close.clicked.connect(dlg.accept)
        row.addWidget(close)
        lay.addLayout(row)
        widgets.fit_dialog(dlg, ch=79)
        self._exec_and_free(dlg)

    def _exec_and_free(self, dlg, read=None):
        """Run a dialog parented to this window (through the :meth:`_run_dialog` seam) and FREE it once it
        closes: :func:`widgets.exec_and_free`, the one freer. True when accepted -- or, given ``read`` (the
        reader of the dialog's widgets, run BEFORE the free), what ``read()`` returns for an accepted dialog
        and None otherwise. Parented to the window, an exec'd dialog nobody deletes lives for the session --
        each About, Preferences (its whole form of combos and boxes, re-polished on every retheme and
        text-size change), concept card and Ctrl-K palette left one more behind (K3), and so did every New
        dialog, journey editor, logic editor and unsaved-changes box (D1).

        No ``always``: the seam answers a bool, so a dialog whose answer is a BUTTON (the window's message
        boxes) cannot go through it -- those call :func:`widgets.exec_and_free` with ``always=True``."""
        return widgets.exec_and_free(dlg, read, run=self._run_dialog)

    # ---- chrome ----
    _GEAR_ICON = 18                      # the gear's glyph, rendered AND slotted at this size (_build_toolbar)

    def _build_toolbar(self):
        tb = QToolBar()
        # NAMED: saveState() keys a bar by its objectName, and an unnamed bar prints "'objectName' not set"
        # on every save and is matched back on restore only by its position among the unnamed (fenced).
        tb.setObjectName("toolbar")
        tb.setMovable(False)
        # NO "hide this toolbar" ENTRY. A right-click on the toolbar strip opens QMainWindow's popup, which
        # lists each bar's toggleViewAction -- a BLANK checkable row (the bars have no title), and unchecking
        # it hid the bar, with saveState() keeping it hidden across launches and nothing left to right-click
        # to get it back. Neither bar is optional chrome; with no visible entry the popup does not open.
        tb.toggleViewAction().setVisible(False)
        self.addToolBar(tb)
        self._toolbar = tb
        # Project-file ops consolidated into 3 hierarchy dropdowns (Field / Campaign / Journey), each New +
        # Open. The keyboard shortcuts (below) are independent of the menus, so the keys still work directly.
        self._field_btn = self._menu_button(tb, "Field", "Create or open a standalone field", [
            ("New Field…   (Ctrl-N)", self.on_new_field),
            ("Trace a photo…", lambda: self.tabs.setCurrentWidget(self.trace_doc)),   # T37
            ("Open Field…", self.on_open_field)])
        self._campaign_btn = self._menu_button(tb, "Campaign", "Create or open a campaign (a chain of fields)", [
            ("New Campaign…   (Ctrl-Shift-N)", self.on_new_campaign),
            ("Open Campaign…", self.on_open_campaign)])
        self._journey_btn = self._menu_button(tb, "Journey", "Create or open a journey (the whole arc — the "
                                              "project front door)", [
            ("New Journey…   (commented template)", self.on_new_journey),
            ("Open Journey…", self.on_open_journey)])
        tb.addSeparator()
        act_open_save = QAction("Open Save…", self)
        # A toolbar button paints the action's ICON TEXT, which Qt derives from the text by STRIPPING a
        # trailing ellipsis -- so this rendered as "Open Save", a noun wedged between two verbs (Close,
        # Save All) with the one mark that says "this opens a dialog" removed. An explicit icon text is
        # used as written.
        act_open_save.setIconText("Open Save…")
        act_open_save.setToolTip("Open a game save to edit story state / items / equipment")
        act_open_save.triggered.connect(self._open_save)
        tb.addAction(act_open_save)
        self.act_close = QAction("Close", self)
        self.act_close.setToolTip("Close the open project and return to the empty Workspace (works from any tab).")
        self.act_close.triggered.connect(self._close_project)
        tb.addAction(self.act_close)
        tb.addSeparator()
        self.act_undo = QAction("Undo", self)
        self.act_undo.setToolTip("Undo (Ctrl+Z)")
        self.act_undo.setEnabled(False)
        self.act_undo.triggered.connect(self._undo)             # the toolbar button is always app-level undo
        tb.addAction(self.act_undo)
        self.act_redo = QAction("Redo", self)
        self.act_redo.setToolTip("Redo (Ctrl+Shift+Z)")
        self.act_redo.setEnabled(False)
        self.act_redo.triggered.connect(self._redo)
        tb.addAction(self.act_redo)
        self.act_save_all = QAction("Save All", self)
        self.act_save_all.setToolTip("Save every field with unsaved changes (Ctrl-Shift-S)")
        self.act_save_all.triggered.connect(self._save_all)
        tb.addAction(self.act_save_all)
        tb.addSeparator()                               # end the EDIT group (undo/redo/save) before VALIDATE
        self.act_check = QAction("Check", self)
        self.act_check.setToolTip("Validate the open field/campaign now, in-process (schema + story/flag "
                                  "logic) — findings appear in the Problems panel. Fast; no subprocess.")
        self.act_check.triggered.connect(self.on_check)
        self.act_check.setEnabled(False)
        tb.addAction(self.act_check)
        self.act_refresh = QAction("Refresh", self)
        self.act_refresh.setShortcut(QKeySequence(Qt.Key_F5))
        self.act_refresh.setToolTip("Re-read the Blender-owned scene.toml from disk (after a re-export) and "
                                    "rebuild the tree — updates the 'needs definition' nodes + counts and the "
                                    "Inspector WITHOUT re-opening the field. Your unsaved field.toml edits are "
                                    "kept. (F5)")
        self.act_refresh.triggered.connect(self.on_refresh_scene)
        tb.addAction(self.act_refresh)                  # always enabled: a benign read; no-ops if nothing's loaded
        self.act_lint_cli = QAction("Lint", self)
        self.act_lint_cli.setToolTip("Run the full `ff9mapkit lint` through the CLI (the complete validator "
                                     "suite, in a subprocess) — output streams to the Output console.")
        self.act_lint_cli.triggered.connect(self.run_cli_lint)
        self.act_lint_cli.setEnabled(False)
        tb.addAction(self.act_lint_cli)
        tb.addSeparator()                               # set the INFO group (browse/reference) apart
        self.act_hub = QAction("Info Hub", self)
        self.act_hub.setToolTip("Open the Info Hub catalog library (browse models / NPCs / props / items / "
                                "flags by name)")
        self.act_hub.triggered.connect(self._open_catalog)
        tb.addAction(self.act_hub)
        self._hub_btn = tb.widgetForAction(self.act_hub)   # a violet OUTLINE (info hue, secondary to Deploy) via
        self._hub_btn.setObjectName("hub")                  # the QToolButton#hub id-rule in style.py (re-tints on theme switch)
        # SEARCH AND THE GEAR ARE PINNED: they live in a SECOND toolbar, as ONE item, so they never fold.
        # A QToolBar folds its items from the END, and these two were its end -- so at 150% text in a
        # 1280px window, Info Hub, Search and Settings all went into the overflow door together, and the
        # app's two ways to find anything (Ctrl-K and Preferences) were behind a chevron nobody could see.
        # Why this shape and not another:
        #   * ONE item, not three (spacer, search, gear): a toolbar always shows its FIRST item and folds
        #     the rest, so a lone container can never fold -- three items could still lose the last two.
        #   * a second QMainWindow toolbar on the SAME line, not a toolbar nested in a row widget: a bar
        #     whose parent is not the main window overflows into a POPUP MENU, and the menu buttons
        #     (Field/Campaign/Journey) are widgets with no action text -- they would fold in as blank rows.
        #     A main-window bar keeps Qt's in-place expansion, which shows the real buttons.
        #   * the line gives space to its toolbars IN ORDER, each up to its own size hint, and the last one
        #     stretches to the end (QToolBarAreaLayoutLine::fitLayout). So the left bar keeps everything it
        #     can, this one shrinks to its floor first (the search pill elides, as before), and only then
        #     does the left bar fold -- its tail (Refresh/Lint/Info Hub) goes into the door, which now sits
        #     right beside the search pill.
        pin = QToolBar()
        pin.setObjectName("toolbarPinned")  # saveState() keys bars by name; an old one-bar state restores
        pin.setMovable(False)               # this one after the first, on the same line (fenced)
        pin.toggleViewAction().setVisible(False)   # unchecking a blank row hid Search AND the gear (above)
        self.addToolBar(pin)
        self._toolbar_pinned = pin
        pinned = QWidget()
        pinned.setObjectName("toolbarPinnedRow")
        pinned.setStyleSheet(_TRANSPARENT)   # the global QWidget rule would paint it $bg -- a dark hole
        pinned.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        prow = QHBoxLayout(pinned)
        prow.setContentsMargins(0, 0, 0, 0)
        prow.setSpacing(4)                   # == the toolbar's own tb_space (4px in both densities, no dial)
        prow.addStretch(1)                   # the old spacer: pushes the pair to the window's right edge
        # A FLEXIBLE width (not the old fixed 320px): at the default window size the fixed button pushed
        # itself AND the settings menu into the toolbar's overflow chevron -- the app's two discoverability
        # features were invisible until the window grew. Now it shrinks first and never evicts anything.
        search = widgets.ElideButton("Search anything  (Ctrl-K)",   # elides under squeeze, never chops --
                                     short="Search anything")       # and drops the hint before a letter
        search.setObjectName("search")
        self._set_btn_icon(search, "search", "text", 16)   # the ⌕ glyph -> the SVG search icon (re-tints on theme)
        search.setToolTip("Jump to any command, field, or object (Ctrl-K)")
        # 148, NOT 150 -- THE PAIR'S FLOOR MAY COST THE LINE NO MORE THAN IT DID IN ONE BAR (the 1280px / 100%
        # budget style.py documents: every item fits, 15/15). A second bar costs its own toolbar margin (QSS
        # pads a bar uniformly: 8px a side in comfortable) where the old spacer cost two 4px spacings -- 8px
        # more. The gear's box gives 6 back (its icon slot is its glyph's 18px, below) and the pill the
        # other 2. Measured natively: with the gear at the bar's 24px slot and the pill at 150, Info Hub
        # folded at 100%; at 142 it stayed, but the pill's own words elided ("Search anythi…"). At 148 both
        # hold: nothing folds, "Search anything" whole (fenced: test_the_pinned_pair_costs_the_toolbar_...).
        search.setMinimumWidth(148)
        search.setMaximumWidth(360)
        search.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        search.clicked.connect(self._open_palette)
        prow.addWidget(search)
        self._settings_btn = self._menu_button(None, "", "Preferences, Setup, About, and updates", [
            ("Setup && health…", self._open_setup),
            ("Preferences…", self._open_preferences),
            ("Check for updates…", self._open_update_dialog),
            ("About Dream World IX", self._open_about),
        ])
        self._settings_btn.setObjectName("gear")           # compact, chevron-free (see the QSS #gear rules)
        self._settings_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self._settings_btn.setAccessibleName("Settings")   # the ⚙ glyph -> the SVG settings icon; name it for a11y
        self._set_btn_icon(self._settings_btn, "settings", "text", self._GEAR_ICON)
        # THE GEAR IS STILL A TOOLBAR BUTTON, though a row widget is now its parent -- and Qt grants a
        # QToolButton its toolbar look only while a QToolBar is its DIRECT parent: the bar's icon slot (in
        # initStyleOption; the 16px button default otherwise) and auto-raise (set on the parent change).
        # Lost, the 18px glyph was SCALED DOWN into a 16px slot, and the gear's box, the pill beside it and
        # the strip all shrank (offscreen, like for like: 47x41 -> 39x33, strip 57 -> 49px). Restated here:
        #   * THE SLOT IS THE GLYPH'S OWN 18px, not the bar's 24. The icon is an 18px PIXMAP, and a QIcon
        #     never scales a pixmap UP -- in the bar's 24px slot it painted at 18 too, centred in 6px of
        #     air. Same ink to the pixel (fenced), and a box 6px narrower, which the toolbar line's 1280px
        #     budget needs (see the pill's floor above).
        #   * auto-raise, as every toolbar button has.
        #   * the gear FILLS THE ROW'S HEIGHT like the pill beside it (a QToolButton is Fixed both ways by
        #     default): a short box beside a taller pill read as two different controls (fenced).
        self._settings_btn.setIconSize(QSize(self._GEAR_ICON, self._GEAR_ICON))
        self._settings_btn.setAutoRaise(True)
        self._settings_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        prow.addWidget(self._settings_btn)
        pin.addWidget(pinned)
        # THE OVERFLOW DOOR MUST BE VISIBLE. When the window (or a high CALIBRE rung) squeezes the
        # toolbar, Qt folds the tail -- Check/Refresh/Lint/Info Hub -- into this extension button, whose
        # default style-drawn arrow painted INVISIBLY here: the app's discoverability features vanished
        # with no door. A themed icon (re-tinted like every other) makes it one.
        ext = tb.findChild(QToolButton, "qt_toolbar_ext_button")
        if ext is not None:
            self._set_btn_icon(ext, "chevron-right", "text", 16)
            # its WIDTH comes from _DwixStyle's PM_ToolBarExtensionExtent (28), never a widget minimum; its
            # PADDING is zeroed by style.py's #qt_toolbar_ext_button rule -- the [popupMode="2"] dropdown
            # rule's 20px right pad (meant for a menu arrow this button never draws) plus the toolbar pad
            # left the 16px chevron less than nothing to paint in: it rendered about 2x3px.
            ext.setToolTip("More toolbar items — the window is too narrow to show them all")
            ext.setAccessibleName("More toolbar items")
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self._open_palette)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save_shortcut)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, activated=self._save_all)
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.on_new_field)
        QShortcut(QKeySequence("Ctrl+Shift+N"), self, activated=self.on_new_campaign)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self._open_find())
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=self._undo_shortcut)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, activated=self._redo_shortcut)
        QShortcut(QKeySequence(Qt.Key_F9), self, activated=self._deploy_now)   # save-all + deploy the target

    def _menu_button(self, tb, text, tooltip, items):
        """A toolbar DROPDOWN button: ``text ▾`` opening a menu of (label, callback) items. Returns the
        QToolButton. Used to fold New/Open into one button per hierarchy level (Field/Campaign/Journey).
        ``tb=None`` builds the button without adding it (the pinned gear goes into its own row)."""
        btn = QToolButton()
        btn.setText(text)
        btn.setToolTip(tooltip)
        btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(btn)
        for label, cb in items:
            menu.addAction(label, cb)
        btn.setMenu(menu)
        if tb is not None:
            tb.addWidget(btn)
        return btn

    def _build_central(self):
        central = QWidget()
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        # The crumb ROW: the breadcrumb (stretching) + a contextual Deploy button on its right — the
        # one-keystroke dev loop (F9): save everything, then run the Build tab's configured deploy for
        # whatever is open. Lives here (not the toolbar, which is width-budgeted to fit 1280) because it
        # acts on exactly the thing the breadcrumb names.
        crumb_row = QWidget()
        crumb_row.setObjectName("crumbRow")                 # bg/border via QWidget#crumbRow (re-tints on theme switch)
        crumb_row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)   # a bare QWidget needs this to paint an ancestor bg rule
        ch = QHBoxLayout(crumb_row)
        ch.setContentsMargins(0, 0, 8, 0)
        ch.setSpacing(6)
        self.crumb = BreadcrumbBar(self.pal)
        self.crumb.on_nav = self._on_crumb
        ch.addWidget(self.crumb, 1)                    # stretch 0 while the spine speaks (_refresh_spine)
        self._crumb_lay = ch
        self.deploy_btn = QPushButton("Deploy   F9")      # the ▶ glyph -> the SVG rocket (set in _refresh_deploy_btn)
        self.deploy_btn.setObjectName("accent")
        self.deploy_btn.setToolTip(
            "Save everything, then build & deploy what the breadcrumb names (F9).\n"
            "Reversible — your game files are backed up first. After it deploys, press ~ (tilde) in-game to "
            "reload the field (or ~ → Warp to jump straight to it).")
        self.deploy_btn.clicked.connect(self._deploy_now)
        self.deploy_btn.setEnabled(False)
        ch.addWidget(self.deploy_btn)
        v.addWidget(crumb_row)

        # Phase 7: the cohesion SPINE -- a modest 'what do I do next' strip below the breadcrumb, driven by the
        # shell state. Answers the third question ("what's my next step") the breadcrumb ("where am I") +
        # Ctrl-K ("what is X") don't. Auto-hides when it has nothing to say. Rebuilt (state-cached, so it's
        # free per keystroke) via _refresh_spine.
        # It drove FOUR states and now drives TWO: it is hidden at cold start and when merely ready, because
        # those were restating Home's lede and the visible Deploy button respectively -- 43px on every tab
        # for a sentence the screen already carried. The full argument is in _next_actions. A strip that is
        # usually silent is what makes it worth reading when it speaks.
        # IT LIVES IN THE CRUMB ROW, between the trail and Deploy -- not on a row of its own. A whole 43px
        # band for one sentence and one or two buttons was the owner's complaint ("a large chunk of space
        # just for 2 buttons"), and its buttons are verbs about the very thing the trail names, next to
        # the Deploy button its sentence points at. One line, elided; the full sentence is the tooltip.
        spine = QWidget()
        spine.setObjectName("spineRow")
        spine.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        sh = QHBoxLayout(spine)
        sh.setContentsMargins(10, 2, 3, 2)
        sh.setSpacing(8)
        # muted, not accent: a pointer glyph is not a verb you press, and accent-as-text measures 2.44:1
        # on nord / 3.06 solarized-dark (sub-AA). It now matches the guidance text it introduces.
        # PAINTED (widgets.GlyphMark), not label text: a label's text is its screen-reader name, so the
        # strip announced "rightwards arrow" before the sentence it points at.
        sh.addWidget(widgets.GlyphMark("→", "muted"))
        self._spine_text = widgets.ElideLabel("", "muted", min_ch=8)   # yields to the row, never floors it
        sh.addWidget(self._spine_text, 1)
        self._spine_btns_lay = QHBoxLayout()
        self._spine_btns_lay.setContentsMargins(0, 0, 0, 0)
        self._spine_btns_lay.setSpacing(6)
        sh.addLayout(self._spine_btns_lay)
        self._spine_row = spine
        spine.setVisible(False)
        ch.insertWidget(ch.indexOf(self.deploy_btn), spine, 1)
        self._refresh_deploy_btn()                     # (it refreshes the spine: both exist by now)

        # The console (Problems · Output) is the bottom pane of a VERTICAL splitter, not a QDockWidget --
        # see _build_console. Floating/re-docking it was never useful and its drag machinery mis-sized the
        # panes above it; a splitter pane with a collapse toggle is what the panel always wanted to be.
        vsplit = QSplitter(Qt.Vertical)
        v.addWidget(vsplit, 1)
        self._vsplit = vsplit

        split = QSplitter(Qt.Horizontal)
        vsplit.addWidget(split)
        self._pane_bodies = {}                     # outer pane -> the body that hides while it is shut

        tree_col = QWidget()                       # the tree + its filter box, one splitter pane
        tv = QVBoxLayout(tree_col)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(4)
        self.tree_filter = QLineEdit()
        self.tree_filter.setPlaceholderText("Filter the tree…")     # the ⌕ glyph -> a leading SVG search icon
        self.tree_filter.setAccessibleName("Filter the tree")       # placeholder isn't a screen-reader name
        _tf_act = self.tree_filter.addAction(icons.icon("search", self._icon_color("muted"), 14),
                                             QLineEdit.ActionPosition.LeadingPosition)
        self._icon_retint.append(lambda: _tf_act.setIcon(icons.icon("search", self._icon_color("muted"), 14)))
        self.tree_filter.setClearButtonEnabled(True)
        self.tree_filter.textChanged.connect(self._filter_tree)
        tv.addWidget(self.tree_filter)
        self.tree = _NavTree()                     # a landing on a filtered-out row shows it (see the class)
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName("Project navigator")   # a headerless custom tree -> name it for a screen reader
        self.tree.setAccessibleDescription("The open journey, campaign, or field and the objects inside it")
        self.tree.setUniformRowHeights(True)        # the type icon + unsaved dot must NOT change a row's height
        self.tree.setIconSize(QSize(16, 16))        # room for the SVG type icons (was 12 for the dot-only slot)
        self.tree.itemSelectionChanged.connect(self._on_select)
        self.tree.itemExpanded.connect(self._on_expand)
        self.tree.itemDoubleClicked.connect(self._on_tree_double)   # double-click = open (Editor / Map)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)        # right-click = Add / Delete / Remove
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        del_sc = QShortcut(QKeySequence(Qt.Key_Delete), self.tree, activated=self._delete_selected)
        del_sc.setContext(Qt.ShortcutContext.WidgetShortcut)        # Delete only when the tree has focus
        for _ekey in (Qt.Key_Return, Qt.Key_Enter):                 # Enter = open (parity with double-click)
            esc = QShortcut(QKeySequence(_ekey), self.tree, activated=self._open_current_tree_item)
            esc.setContext(Qt.ShortcutContext.WidgetShortcut)
        # The empty stage has a voice: with no project the tree is a blank void, so a QStackedWidget swaps it
        # for a teaching empty-state (a QTreeWidget can't host a child overlay cleanly). Toggled on the open/
        # close path via the tree model's row signals -- any addTopLevelItem/clear re-evaluates the count.
        self._nav_stack = _CurrentPageStack()       # floored by the SHOWING page, not the teach page
        self._nav_stack.addWidget(self.tree)                        # index 0 = the populated tree
        self._nav_empty = widgets.empty_state(
            "◇", "Nothing open yet",
            teach="Open a journey, campaign, or field from the toolbar — or start on Home.",
            teach_width=(150, 240))                                 # a narrow measure -- the navigator column is
        #                                                             ~300px; the wide default would inflate it
        self._nav_stack.addWidget(self._nav_empty)                  # index 1 = the void's teaching state
        tv.addWidget(self._nav_stack, 1)
        _navmodel = self.tree.model()
        for _navsig in (_navmodel.rowsInserted, _navmodel.rowsRemoved, _navmodel.modelReset):
            _navsig.connect(self._sync_nav_stack)
        self._sync_nav_stack()
        # Direction C: the LEFT pane holds the tree OR the field switcher, as the current tab declares
        # (panes.TAB_SPECS). Both live in one body and only one is visible, so the pane's floor is the
        # visible one's -- a hidden widget does not count in a layout's minimum, and the collapsible
        # wrapper's retainSizeWhenHidden sits on the BODY, one level up.
        left_body = QWidget()
        lb = QVBoxLayout(left_body)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.setSpacing(0)
        lb.addWidget(tree_col, 1)
        self._tree_col = tree_col
        self._switcher_col = self._build_field_switcher()
        self._switcher_col.hide()
        lb.addWidget(self._switcher_col, 1)
        split.addWidget(self._collapsible_pane(left_body))

        self.tabs = _RailTabs()
        self.tabs.setDocumentMode(True)
        self._welcome()
        # the Editor tab: a scrollable host we refill with the selected node's form (Phase 4)
        # A FooterScrollArea: a mounted form's Save row is pinned UNDER the scrolled page (see _add_save),
        # so it is on screen for the whole of a form that is twice the viewport's height.
        self.doc_scroll = widgets.FooterScrollArea()
        # NoFrame like the other 7: Qt draws its own frame here otherwise, in a colour taken from the
        # STYLE palette rather than ours -- it is in no palette, never re-tints on a theme switch, and
        # measured #eaebee/1.011 in light and ~1.24 in the darks. Quiet, but un-chosen. 7 of 10 already
        # set this; these were the stragglers.
        self.doc_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.doc_scroll.setWidgetResizable(True)
        self.doc_host = QWidget()
        self.doc_host.setObjectName("docHost")     # the sheet's form-column rule keys on it (_cap_doc)
        self.doc_host_lay = QVBoxLayout(self.doc_host)
        self.doc_host_lay.setContentsMargins(14, 14, 14, 14)
        self.doc_host_lay.setSpacing(8)
        self.doc_scroll.setWidget(self.doc_host)
        # DIRECTION B, "the room is the editor": the Editor's page is the selected row's FIELD, drawn on
        # its own art, with that row's form beside it. The room is a Place doc in its Select tool (a click
        # on a placed thing or a zone opens its form here; the bare floor takes nothing), the op layer and
        # write channel the retired Place tab had -- its edits checkpoint and land back here. It shows only while the selection is inside a field the room can serve (_sync_editor_room); every
        # other page this host mounts (a campaign, a journey, a refused example) keeps the whole width.
        self.editor_room = PlaceDoc(self.pal, on_edit=self._on_room_edit, on_open=self._open_from_place,
                                    scale=self._text_scale, flag_fn=self._new_once_flag,
                                    on_placed=self._open_from_place)
        self.editor_room.setAccessibleName("The field's room")
        # Rung 1: the room loads ITSELF, and until its art is here -- or when it cannot be, a bundled
        # example, a failed read -- the field's top-down map stands in. The room OWNS the map and arms
        # its tools on it (rung 3: place, drag, draw in world x/z; Art | Map picks it with the art too);
        # this shell FEEDS it, from the document alone (_feed_room_map), and a click on a mark opens
        # that row, like a click on the art.
        self.room_map = self.editor_room.room_map
        self.room_map.picked.connect(self._on_sketch_pick)
        # a gesture on the room is preceded by folding the form beside it (_fold_for_room): typed values
        # would otherwise be written back over the room's change by the next fold (review finding P1)
        self.editor_room.canvas.installEventFilter(self)
        self.editor_room.canvas.viewport().installEventFilter(self)
        self.room_map.installEventFilter(self)      # rung 3: the map places, drags and draws too
        self.editor_page = QWidget()
        self.editor_page.setObjectName("editorPage")
        page_lay = QHBoxLayout(self.editor_page)
        page_lay.setContentsMargins(0, 0, 0, 0)
        page_lay.setSpacing(0)
        self._room_split = QSplitter(Qt.Orientation.Horizontal)
        self._room_split.addWidget(self.editor_room)
        self._room_split.addWidget(self.doc_scroll)
        self._room_split.setStretchFactor(0, 1)      # the room takes what the form does not
        self._room_split.setStretchFactor(1, 0)
        self._room_split.setCollapsible(1, False)    # the form is never dragged away
        self._room_sized = False                     # the default split: applied once, when first shown
        self._room_dragged = False                   # ...and never touched again after the author's drag
        self._room_split.splitterMoved.connect(lambda *_a: setattr(self, "_room_dragged", True))
        page_lay.addWidget(self._room_split)
        self.editor_room.hide()                      # until a field is selected
        self.tabs.addTab(self.editor_page, "Editor")
        self._doc_placeholder("Select a field or an object on the left to edit it.")
        self.map = CampaignMap(self.pal, on_open=self._select_member,   # the campaign graph as a document
                               thumbs=self.thumbs.cached,               # nodes show the real art when cached
                               scale=self._text_scale)                  # CALIBRE reaches painted text by hand
        self.map.setAccessibleName("Campaign map")       # a custom-painted canvas is a screen-reader void without this
        self.map.setAccessibleDescription("The open campaign's fields and the gateways between them")
        self.tabs.addTab(self.map, "Map")
        # the save docs route their console output to the shared bottom Output panel (so the doc body
        # reclaims that height); standalone (output=None) they'd keep an in-pane console.
        self.story_state = StoryStateDoc(self.pal, output=self._save_output)       # save STATE layer (5b-i)
        self.tabs.addTab(self.story_state, "Story State")
        self.item_equip = ItemEquipDoc(self.pal, output=self._save_output)         # gil/inventory/equip (5b-ii)
        self.tabs.addTab(self.item_equip, "Item && Equip")     # && -- a lone & is eaten as a mnemonic
        self.battle = BattleDoc(self.pal, output=self._save_output, problems=self._show_problems,
                                run=self.run_job, kit_root=KIT,            # encounter editor + Fork battle…
                                on_open=self._on_battle_open)              # opening/forking a battle.toml pre-aims Build & Deploy
        self.tabs.addTab(self.battle, "Battle")
        # the custom-3D-models pillar's front door: browse every model with rendered previews + run the
        # whole DLL-free edit round-trip (export .glb / import / mint / clips) on the selection.
        self.models_doc = ModelsDoc(self.pal, KIT, run=self.run_job, problems=self._show_problems,
                                    model_thumbs=self.model_thumbs, anim_frames=self.anim_frames)
        self.tabs.addTab(self.models_doc, "Models")
        # the audio pillar's front door: browse / hear / name every sound in the install + the DLL-free
        # round trip (export .ogg / replace / add). It reads NOTHING until the user's own Load click
        # (the startup-spend law) and does not even choose an audio player until the first Play.
        self.sounds_doc = SoundsDoc(self.pal, KIT, run=self.run_job, problems=self._show_problems,
                                    on_setup=self._open_setup)
        self.tabs.addTab(self.sounds_doc, "Sounds")
        # the summon pillar's front door: look inside a stock summon (texture pages, palettes, camera
        # shots), decoded in memory from the user's own install. It reads NOTHING until the user picks
        # an effect (the startup-spend law), and the tab itself writes no decoded art: its View in
        # Blender card runs `summon-view make`, whose cast is the CLI's own local-only output.
        self.summons_doc = SummonsDoc(self.pal, KIT, run=self.run_job, problems=self._show_problems,
                                      on_setup=self._open_setup, on_change=self._summons_changed,
                                      was_stopped=lambda: bool(self._stopped))
        self.tabs.addTab(self.summons_doc, "Summons")
        # Phase 6b: Build & Deploy + Import folded in as documents (retiring the standalone tkinter apps).
        # They build argv via editor.jobs and stream through run_job -> the bottom Output panel.
        self.build_deploy = BuildDoc(self.pal, REPO, run=self.run_job, problems=self._show_problems,
                                     on_coop=lambda: self.tabs.setCurrentWidget(self.coop_doc),
                                     before_go=self._save_before_build, after_go=self._after_build_go)
        self.tabs.addTab(self.build_deploy, "Build && Deploy")   # && -- a lone & is eaten as a mnemonic
        self.import_field = ImportDoc(self.pal, KIT, run=self.run_job, problems=self._show_problems,
                                      on_forked=self._import_forked,       # a clean fork auto-opens its project
                                      thumbs=self.thumbs,                  # fork preview shows the room's art
                                      on_open_models=lambda: self.tabs.setCurrentWidget(self.models_doc),
                                      place_ctx=self._place_members_by_donor,  # already-forked rooms offer
                                      on_place=self.open_place_for_member)     # 'Place content…' instead
        self.tabs.addTab(self.import_field, "Import")
        # click-authoring Rung 1 (studies/click-authoring): trace a photo's floor ON the art and
        # generate a walkable field — the image→field on-ramp as a first-class surface. Streams
        # the same `image-field` CLI through run_job; touches no disk until Open/Generate.
        self.trace_doc = TraceDoc(self.pal, KIT, run=self.run_job, problems=self._show_problems,
                                  scale=self._text_scale, on_generated=self.open_field,
                                  can_generate=self._trace_can_generate,
                                  on_regenerated=self._trace_regenerated,
                                  was_stopped=lambda: bool(self._stopped),
                                  on_history=self._refresh_undo_actions)   # its own Undo/Redo
        self.tabs.addTab(self.trace_doc, "Trace")
        # the multiplayer ghost-sync front door: host/join a session point-and-click (wraps `ff9mapkit coop`;
        # the setup streams through run_job, the ws->wss bridge runs in-process inside this app).
        self.coop_doc = CoopDoc(self.pal, KIT, run=self.run_job, on_setup=self._open_setup,
                                on_build=lambda: self.tabs.setCurrentWidget(self.build_deploy),
                                closing=lambda: self._close_after_job)
        self.tabs.addTab(self.coop_doc, "Co-op")
        # the overworld pillar's front door: an atlas of the deployed Block[x][y] override tree
        # (islands / mountains / water carries / donors / the Disc4 mirror). Scans ONLY on the user's
        # own Scan click -- construction and tab-show touch no filesystem (the startup-spend law).
        self.world_doc = WorldDoc(self.pal, on_setup=self._open_setup, scale=self._text_scale,
                                  on_teleport=self._world_teleport if WORLD_TELEPORT.is_file() else None,
                                  on_reload=self._world_reload if WORLD_RELOAD.is_file() else None,
                                  story_seams={"flag_names": self._story_flag_names})
        self.tabs.addTab(self.world_doc, "World")
        # rung A of the Behavior GUI (studies/behavior-trees/GUI-VISION.md): a READ-ONLY render of
        # the open field's [behavior] block. The shell PUSHES the parsed open doc (tab show / tree
        # select) -- the doc itself reads no files; its Compile button is the one disk touch.
        self.behavior_doc = BehaviorDoc(self.pal, scale=self._text_scale,
                                        on_edit=self._on_behavior_edit,
                                        flag_names_fn=self._campaign_flag_names)
        self.tabs.addTab(self.behavior_doc, "Behavior")
        # the Cutscene doc tab (the redesign — studies/cutscene-authoring/REVIEW.md): the scene
        # rail renders the WHOLE [[cutscene]] dispatch, the ladder its steps, the stage its
        # staging, the strip a beat-indexed storyboard. Feed contract = Behavior's (the shell
        # pushes the parsed open dict; the doc's one disk touch is the staging check's walkmesh).
        self.cutscene_doc = CutsceneDoc(self.pal, scale=self._text_scale,
                                        on_edit=self._on_cutscene_edit,
                                        flag_names_fn=self._campaign_flag_names,
                                        open_toml=self._open_member_toml,
                                        pick_anim=self._pick_cutscene_anim,
                                        pick=self._pick, flag_fn=self._new_once_flag)
        self.tabs.addTab(self.cutscene_doc, "Cutscene")
        # (The Place tab -- click-authoring Rung 3 -- RETIRED into the Editor's room: direction B rung 2.
        # Its tools, Place and Regions, are on the room's own strip beside the form; open_place_for_member
        # is how the field cards and Ctrl-K reach them now.)
        # click-authoring Rung 6c (studies/click-authoring/RUNG6.md): lay several rooms out on a
        # plan-view chart, declare which shared walls are doors, Compose a wired dungeon through
        # the `floorplan` CLI verb -> open_campaign, so the composed graph is visible at once.
        # Undo is DOC-LOCAL (a door edit spans two rooms; _UndoRec is single-member), and the doc
        # touches no disk until the user's own Open / Compose.
        self.floorplan_doc = FloorplanDoc(self.pal, KIT, run=self.run_job,
                                          problems=self._show_problems, scale=self._text_scale,
                                          on_composed=self.open_campaign,
                                          busy=self._job_running,   # asked BEFORE Compose writes
                                          closing=lambda: self._close_after_job,   # ...and opens nothing then
                                          on_history=self._refresh_undo_actions)   # its own Undo/Redo
        self.tabs.addTab(self.floorplan_doc, "Floorplan")
        # do-now #1: keep the breadcrumb + doc-mode chip truthful on EVERY tab (the indicator used to update
        # ONLY on tree selection, so it lied on the 5 self-contained doc tabs). Wired AFTER all addTab calls
        # so it doesn't fire mid-construction (current index is the Home tab, which _on_tab_changed no-ops).
        self.tabs.currentChanged.connect(self._on_tab_changed)
        # Phase 6: the workspace RAIL -- a segmented control above the tab strip that swaps WHICH tabs show
        # (grouped by intent), so the strip never overflows the 640px pane into a chevron. The tree (left) +
        # inspector (right) are unmoved; only the middle tab set swaps. Any setCurrentWidget self-heals: it
        # fires currentChanged -> _on_tab_changed -> _sync_rail reveals the tab's group (proven: switching to
        # a setTabVisible(False) tab still works + fires the signal).
        # Grouped by WHAT YOU ARE WORKING ON, one noun per group, so a tab's group is guessable from its
        # name. (The first cut grouped by verb -- Author/Assets/State/Ship -- and the "Assets" group became
        # a drawer: two ways to MAKE a field, the battle editor and the summons viewer sat beside the
        # models and sounds, while the overworld atlas sat under "Ship".)
        #   Fields  -- one room: edit it, place on its art, its actors, its cutscenes, and the two ways
        #              to start one (fork a real room, trace a photo).
        #   Maps    -- how rooms join up: the campaign graph, the plan-view composer, the overworld.
        #              Floorplan authors the TOPOLOGY the Map renders, so they sit together.
        #   Battles -- encounters + the summon viewer (summons are battle effects).
        #   Assets  -- the install's models and sounds, used by fields and battles alike.
        #   Play    -- everything that touches the real game: deploy, the save it boots from, co-op.
        # The order here IS the strip order (the tabs are moved to match below), and a rail click opens
        # the group's FIRST tab.
        self._rail_groups = [
            ("Home", [self._welcome_tab]),
            ("Fields", [self.editor_page, self.behavior_doc, self.cutscene_doc,
                        self.import_field, self.trace_doc]),
            ("Maps", [self.map, self.floorplan_doc, self.world_doc]),
            ("Battles", [self.battle, self.summons_doc]),
            ("Assets", [self.models_doc, self.sounds_doc]),
            ("Play", [self.build_deploy, self.story_state, self.item_equip, self.coop_doc]),
        ]
        # make the strip order match the group order: addTab order is construction order, which is
        # not reading order (Battle was built before Models, so it led the old Assets strip while a
        # rail click opened Import -- the strip and the click disagreed about which tab was first).
        _bar = self.tabs.tabBar()
        for _to, _w in enumerate(w for _n, ms in self._rail_groups for w in ms):
            _bar.moveTab(self.tabs.indexOf(_w), _to)
        self._rail_busy = False
        rail = QWidget()
        rail.setObjectName("railBar")
        rail.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)   # paint the #railBar bg rule
        rl = QHBoxLayout(rail)
        rl.setContentsMargins(6, 4, 6, 0)
        rl.setSpacing(4)
        rail_icon = {"Home": "home", "Fields": "field", "Maps": "pin", "Battles": "battle",
                     "Assets": "assets", "Play": "play"}
        self._rail_segs = []
        for gi, (name, _members) in enumerate(self._rail_groups):
            seg = QToolButton()
            seg.setText(name)
            seg.setObjectName("railSeg")
            seg.setCheckable(True)
            seg.setAutoExclusive(True)                  # arrow-key nav within the segmented control
            seg.setCursor(Qt.CursorShape.PointingHandCursor)
            seg.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)   # a leading group icon + the label
            self._set_btn_icon(seg, rail_icon[name], "text", 16)   # Fields/Battles wear the tree's own glyphs
            seg.setAccessibleName(f"{name} workspace")
            seg.setToolTip(f"{name} — " + ", ".join(self.tabs.tabText(self.tabs.indexOf(m)).replace("&&", "&")
                                                     for m in _members))
            seg.clicked.connect(lambda _=False, i=gi: self._activate_group(i))
            self._rail_segs.append(seg)
            rl.addWidget(seg)
        rl.addStretch(1)
        mid_col = QWidget()
        mcl = QVBoxLayout(mid_col)
        mcl.setContentsMargins(0, 0, 0, 0)
        mcl.setSpacing(0)
        mcl.addWidget(rail)
        mcl.addWidget(self.tabs, 1)
        split.addWidget(mid_col)

        insp = QWidget()
        iv = QVBoxLayout(insp)
        iv.setContentsMargins(10, 10, 10, 10)
        self.insp_title = QLabel("Inspector")
        self.insp_title.setTextFormat(Qt.TextFormat.PlainText)   # a user-typed entity name is never markup
        self.insp_title.setProperty("role", "head")
        self.insp_title.setWordWrap(True)          # a nameless row's title is a SENTENCE ([[surface]])
        # The empty-state is TAB-AWARE (ask-user #14's low-risk half) and set by _refresh_insp_empty
        # below once the tabs exist -- a construction literal here would ship the false instruction.
        self.insp_body = QLabel("")
        self._insp_empty = True                    # True until a card mounts; re-armed only by
                                                   # _reset_inspector (opening a journey selects nothing)
        self.insp_body.setWordWrap(True)
        # THE CARD NEVER FLOORS THE PANE. What a label SAYS is its minimum width -- the whole string for
        # a one-line label, the longest word for a wrapped one -- and this pane's scroll host has its
        # h-bar off, so a floor past the viewport is a CLIP of the entire card, every line cut mid-word
        # (measured: a [[surface]] row's title put 391px of card in a 238px viewport). The old
        # `setMinimumWidth(0)` here could not hold that law: 0 is already the default minimum, and it is
        # the minimumSizeHint a layout honours. An IGNORED horizontal policy is what makes the layout
        # stop asking; the labels then wrap at whatever the pane is, and one unbreakable word can only
        # ever cut ITSELF. The policy is edited in place because setWordWrap owns its height-for-width bit.
        for _lab in (self.insp_title, self.insp_body):
            _sp = _lab.sizePolicy()
            _sp.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
            _lab.setSizePolicy(_sp)
        self.insp_body.setTextFormat(Qt.TextFormat.RichText)        # the file line is a copy-to-clipboard link
        self.insp_body.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                               | Qt.TextInteractionFlag.TextSelectableByMouse)
        self.insp_body.linkActivated.connect(self._inspect_link)
        self._inspect_path = None
        self.insp_body.setProperty("role", "muted")   # re-tints via QSS -> retheme's insp_body re-tint was dropped
        self.insp_body.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self._refresh_insp_empty()                 # seed the tab-aware empty-state (tabs + tree exist by here)
        # THE ROOM, SEEN FROM ABOVE: where the selected row stands next to everything else in its field.
        # Hidden until a selection has something placed (_sync_sketch), and whenever another tab docks
        # its own column here (_card_visible).
        self.insp_sketch = roomsketch.RoomSketch(self.pal, self._text_scale)
        self.insp_sketch.picked.connect(self._on_sketch_pick)
        self.insp_sketch.hide()
        self._sketch_wanted = False
        self._sketch_note = ""
        self._sketch_screen = ""                   # "Up on screen is north-west on this map." -- or nothing
        self._floor_cache = {}                     # member -> (signature, triangles): one read per file
        self._cam_cache = {}                       # member -> (signature, cameras): one resolve per table
        iv.addWidget(self.insp_title)
        iv.addWidget(self.insp_sketch)
        iv.addWidget(self.insp_body, 1)
        self._insp_lay = iv                        # the Behavior tab docks its Instruments here
        # Scrollable: a tall card (thumbnail + rollup + xrefs) must scroll, not clip -- and without the
        # scroll area its minimumSizeHint would also make the whole window un-shrinkable.
        insp_scroll = QScrollArea()
        insp_scroll.setWidgetResizable(True)
        insp_scroll.setFrameShape(QFrame.Shape.NoFrame)
        insp_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        insp_scroll.setWidget(insp)
        insp_pane = self._collapsible_pane(insp_scroll)
        insp_pane.setMaximumWidth(420)              # an info panel -- cap it so long content can't balloon it
        #                                             (on the PANE: the splitter sizes the wrapper, and a cap
        #                                             left on the scroll area would strand a void beside it)
        split.addWidget(insp_pane)
        self._insp_scroll = insp_scroll
        # The field card BAKES its thumbnail width into rich text at render time (a QLabel <img> has no
        # max-width), so the pane's width at render is part of the card. A later resize re-bakes it,
        # coalesced -- otherwise the old width keeps wrapping the whole card and the pane clips.
        self._insp_refit = QTimer(self)
        self._insp_refit.setSingleShot(True)
        self._insp_refit.setInterval(200)
        self._insp_refit.timeout.connect(self._refit_inspector)
        insp_scroll.viewport().installEventFilter(self)

        split.setSizes(list(_DEFAULT_CENTRAL_SPLIT))
        split.setStretchFactor(1, 1)
        # NO FLOOR ON THE DOCUMENT PANE, AND THE ATTEMPT IS WORTH RECORDING.
        # The real defect: a layout saved at 1920 ([300, 1198, 420]) replayed at 1280 leaves the document
        # 558 -- under Import's 603 -- so it horizontal-scrolls. setStretchFactor(1, 1) makes the doc
        # absorb all growth and therefore all shrink, so the whole deficit lands there. (The DEFAULT is
        # clean: [300, 640, 240] -> [300, 738, 240] at 1280, every tab clear.)
        #
        # `mid_col.setMinimumWidth(700)` shipped here for one commit and was REVERTED, because a widget
        # minimum cannot express this and the numbers say so in both directions:
        #   * IT RAISES THE APP'S HARD FLOOR. A pane minimum propagates to the top level: the window's own
        #     minimum went 686 -> 844, so `resize(720)` returns 844 and A 720px WINDOW BECOMES UNREACHABLE.
        #     720 is in scope -- test_toolbar_overflows_gracefully_at_narrow_width asks for exactly that,
        #     and it kept passing while silently measuring 844.
        #   * AND AT 150% IT LOWERS THE FLOOR. 700 is a 100%-scale constant; mid_col's own layout minimum
        #     is 542 / 575 / 685 / 796 across the dial. At 150% the "floor" sits 96px BELOW the real
        #     minimum -- worse than absent, at the setting a low-vision user turned it to.
        # Those are not tuning errors. ANY explicit minimum above mid_col's own 542 raises the window
        # floor, so "fix the narrow-persisted case" and "keep 720 reachable" cannot both hold this way.
        #
        # WHAT THE FIX WOULD HAVE TO BE: clamp the RESTORED SIZES at restore time (or on resize) against
        # what the window can actually afford -- not pin the widget. That re-proportions a layout the user
        # dragged, so it wants its own design and its own eye. Until then the narrow-persisted case still
        # scrollbars: it is the user's own saved layout, it is one horizontal scrollbar, and it is cheaper
        # than making the app refuse to be 720px wide.
        # (Direction C is that design: `_fit_panes` clamps every request to the window's budget, on a tab
        # change and on a resize, and nothing it computes is ever recorded.)
        self._central_split = split                # persisted across sessions (see _restore_layout)
        # DIRECTION C -- every tab declares its side panes (panes.TAB_SPECS) and _apply_panes swaps them on
        # a tab change. Sizes are RECORDED only from a real drag (splitterMoved never fires for setSizes),
        # keyed by the tab's declared key, so the classic tabs share one layout and each field-rendering
        # tab keeps its own. A value the app computed is not a value the user chose.
        self._tab_ids = {
            self._welcome_tab: "home", self.editor_page: "editor", self.map: "map",
            self.behavior_doc: "behavior", self.cutscene_doc: "cutscene",
            self.trace_doc: "trace", self.import_field: "import", self.floorplan_doc: "floorplan",
            self.world_doc: "world", self.battle: "battle", self.summons_doc: "summons",
            self.models_doc: "models", self.sounds_doc: "sounds", self.build_deploy: "build",
            self.story_state: "story", self.item_equip: "items", self.coop_doc: "coop",
        }
        # A page that dropped its display title says what it is for here instead (its TAGLINE): the tab
        # strip names the tab, the tooltip teaches it, and the work area keeps the height.
        for _i in range(self.tabs.count()):
            _tag = getattr(self.tabs.widget(_i), "TAGLINE", "")
            if _tag:
                self.tabs.setTabToolTip(_i, _tag)
        self._pane_records = {}                    # spec key -> [l, m, r] the user's own drag (raw)
        self._pane_key = _panes.CLASSIC.key        # whose layout the splitter is showing now
        split.splitterMoved.connect(self._on_central_drag)
        self._pane_refit = QTimer(self)            # a resize re-fits the current tab's request,
        self._pane_refit.setSingleShot(True)       # coalesced: a window drag streams resize events
        self._pane_refit.setInterval(60)
        self._pane_refit.timeout.connect(self._refit_panes)
        split.installEventFilter(self)
        self.setCentralWidget(central)
        self._activate_group(0, switch=False)      # start on the Home workspace (Home is the current tab)
        self._refresh_spine()                      # settle the spine's initial state (it starts HIDDEN: at
        #                                            cold start Home's lede owns the "what next" -- see
        #                                            _next_actions. The call still matters: it seeds
        #                                            _spine_key so the first real state change repaints.)

    def _panel_header(self, text):
        """A small bold caption for a console panel (replaces the old tab labels, since both panels now show
        at once)."""
        lab = QLabel(text)
        lab.setProperty("role", "strong")
        return lab

    def _build_console(self):
        # Problems + Output were tabs (one visible at a time), but they're almost always wanted TOGETHER (a
        # job streams to Output while its verdict lands in Problems). So show both side-by-side in one panel,
        # split by a draggable divider.
        panel = QWidget()
        panel_v = QVBoxLayout(panel)
        panel_v.setContentsMargins(0, 0, 0, 0)
        panel_v.setSpacing(0)

        head = QWidget()                            # the always-visible title strip = the collapse control
        head.setObjectName("consoleHead")           # bg/border via QWidget#consoleHead (re-tints on theme switch)
        head.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)   # a bare QWidget needs this to paint an ancestor bg rule
        hh = QHBoxLayout(head)
        hh.setContentsMargins(4, 0, 4, 0)
        self._console_btn = QToolButton()
        self._console_btn.setObjectName("consoleToggle")   # flat link-style toggle via QToolButton#consoleToggle
        self._console_btn.setAutoRaise(True)
        self._console_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._console_btn.clicked.connect(lambda: self._toggle_console())
        hh.addWidget(self._console_btn)
        hh.addStretch(1)
        # a loading state so a long build never reads as a frozen panel: a 'Working…' label (always) + an
        # indeterminate bar (only when motion is on -- an animated barber-pole is exactly what reduced-motion
        # asks to avoid; the text carries the meaning either way).
        self._busy_label = QLabel("Working…")
        self._busy_label.setProperty("role", "muted")
        self._busy_label.setVisible(False)
        hh.addWidget(self._busy_label)
        self._busy_bar = QProgressBar()
        self._busy_bar.setRange(0, 0)                # indeterminate
        self._busy_bar.setTextVisible(False)
        self._busy_bar.setFixedSize(120, 6)
        self._busy_bar.setVisible(False)
        self._busy_bar.setAccessibleName("Working")
        hh.addWidget(self._busy_bar)
        # a Stop control so a wedged job is escapable without killing the whole app (a silent UnityPy bundle
        # read freezes both the bar and Output -- a slow import reads identically to a hang). Hidden except
        # while a job runs; styled like the other console-head buttons.
        self._stop_btn = QPushButton("Stop")
        self._stop_btn.setObjectName("consoleHeadBtn")
        self._stop_btn.setToolTip("Stop the running job (kills the subprocess; the verdict reads 'Stopped.')")
        self._stop_btn.clicked.connect(self._stop_job)
        self._stop_btn.setVisible(False)
        hh.addWidget(self._stop_btn)
        # the elapsed clock + stall detector: text, not motion (reduced-motion-safe). All fenced OFF whenever
        # no job runs -- the timer is only active between _set_busy(True) and (False).
        self._busy = False
        self._stopped = False
        self._close_after_job = False                  # "Close when it finishes": _proc_done re-closes the window
        self._coop_close_ok = False                    # ...and a yes to the co-op question carries into that close
        self._elapsed = QElapsedTimer()
        self._last_output_ms = 0
        self._job_timer = QTimer(self)
        self._job_timer.setInterval(1000)
        self._job_timer.timeout.connect(self._tick_job)
        self._console_head = head
        panel_v.addWidget(head)

        split = QSplitter(Qt.Horizontal)

        prob_page = QWidget()                       # left: the lint verdict banner + the Problems rows
        pv = QVBoxLayout(prob_page)
        _w = space("space_2")                        # the console's inset, on the grid (was a hand-typed 8)
        pv.setContentsMargins(_w, _w, _w, _w)
        pv.setSpacing(6)
        self._prob_head = self._panel_header("Problems")
        pv.addWidget(self._prob_head)
        # A ClampLabel: a result of three lines in the ONE line of room the console's floor gives it
        # shows that line whole and ends in an ellipsis. A plain QLabel drew the text from above its
        # own box -- the top of the first line cut off, the top of the second showing under it.
        self.banner = widgets.ClampLabel("")
        self.banner.setProperty("role", "banner")   # a per-verdict accent stripe; state set in _show_problems
        self.banner.setVisible(False)
        self.banner.setWordWrap(True)
        self.problems = PlaceholderListWidget(
            "No problems yet — Check (toolbar) validates the open project and reports here.",
            self.pal["muted"])
        self.problems.setAccessibleName("Problems")
        self.problems.setIconSize(QSize(16, 16))     # room for the per-row severity icon (error/warn shapes)
        # ROWS WRAP. The column is ~360px and a lint sentence is not: the list scrolled sideways, and at
        # the console's default height its scrollbar sat on the single row there is room for.
        widgets.wrap_rows(self.problems)
        # A failed job posts a single anchor row that carries the offending line in UserRole -- clicking (or
        # Enter-ing) it reveals that line in the Output console. Rows WITHOUT an anchor (validation errors,
        # etc.) carry no UserRole and _jump_to_anchor no-ops on them, so this is safe to wire once for all.
        self.problems.itemClicked.connect(self._jump_to_anchor)
        self.problems.itemActivated.connect(self._jump_to_anchor)
        pv.addWidget(self.banner)
        pv.addWidget(self.problems, 1)
        self.problems_page = prob_page

        out_page = QWidget()                        # right: the streamed process/console output
        ov = QVBoxLayout(out_page)
        ov.setContentsMargins(_w, _w, _w, _w)
        ov.setSpacing(6)
        out_head = QHBoxLayout()
        out_head.addWidget(self._panel_header("Output"))
        out_head.addStretch(1)
        # THE JOB INDEX. run_job stopped clearing the console on purpose ("a separator with nothing above it
        # separates nothing"), which made this a MULTI-JOB DOCUMENT -- and nothing spent its structure. The
        # head lines are that structure, and the GUI writes them itself, so this list is certain rather than
        # sniffed. Built on demand so a jump is never offered to a job the 5000-block cap has eaten.
        self._jobs_btn = QToolButton()
        self._jobs_btn.setObjectName("consoleHeadBtn")
        # "Jobs", not "Jobs ▾": an InstantPopup QToolButton draws its OWN menu indicator, so a typed caret
        # renders a SECOND arrow beside Qt's (measured in the 150% snap -- two carets on one button).
        self._jobs_btn.setText("Jobs")
        self._jobs_btn.setToolTip("Jump to a job's output in this session's log")
        self._jobs_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._jobs_menu = QMenu(self._jobs_btn)
        self._jobs_menu.aboutToShow.connect(self._fill_jobs_menu)
        self._jobs_btn.setMenu(self._jobs_menu)
        self._out_find = QPushButton("Find")
        self._out_find.setToolTip("Find in the output (Ctrl+F)")
        self._out_find.clicked.connect(lambda: self._open_find())
        self._out_wrap = QPushButton("Wrap")
        self._out_wrap.setCheckable(True)
        self._out_wrap.setToolTip("Toggle line wrapping (long deploy lines vs a horizontal scroll)")
        self._out_wrap.clicked.connect(
            lambda on: self.output.setLineWrapMode(
                QPlainTextEdit.LineWrapMode.WidgetWidth if on else QPlainTextEdit.LineWrapMode.NoWrap))
        out_copy = QPushButton("Copy")
        # SELECTION FIRST, and that is the job index paying for the old control rather than adding one. When
        # the log held a single job, "copy everything" WAS "copy this job"; accumulation silently turned it
        # into "copy the whole session" -- the wrong granularity for pasting one failure into a report. A
        # Jobs row selects that job's span, so Copy right after it copies exactly that job.
        out_copy.setToolTip("Copy the selection — or the whole console when nothing is selected")
        out_copy.clicked.connect(self._copy_output)
        out_clear = QPushButton("Clear")
        out_clear.clicked.connect(self._clear_output)
        out_head.addWidget(self._jobs_btn)
        for b in (self._out_find, self._out_wrap, out_copy, out_clear):
            # The height pin is QSS now (style.py's #consoleHeadBtn, keyed to style.CONSOLE_H) rather than
            # a setFixedHeight(24) here. A Python pin is invisible to the text-size dial: audited, these
            # labels outgrow a frozen 24 at 125%, and setFixedHeight clips rather than grows. In QSS one
            # re-render moves the box with the text.
            b.setObjectName("consoleHeadBtn")
            out_head.addWidget(b)
        ov.addLayout(out_head)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        # The log accumulates across jobs now (run_job no longer clears), so it needs a ceiling. 5000
        # blocks is a deep build's whole output several times over, and it is the cheap price of the
        # header meaning anything.
        self.output.setMaximumBlockCount(5000)
        self.output.setAccessibleName("Output console")
        self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)   # console default; Wrap toggles
        self.output.setPlaceholderText("Build, deploy, lint and import output streams here.")
        ov.addWidget(self.output, 1)
        # Find-in-Output: hidden until asked for, below the log so opening it never reflows the head row.
        self._find_bar = logfind.FindBar(self.output, self.pal)
        self._find_bar.closed.connect(lambda: self._grow_console_for_find(-1))
        self._find_split = None                      # the split WE set for the bar (see _grow_console_for_find)
        ov.addWidget(self._find_bar)

        split.addWidget(prob_page)
        split.addWidget(out_page)
        split.setSizes([360, 720])                  # Output starts wider (build/deploy logs run long); draggable
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setMinimumHeight(_CONSOLE_BODY_FLOOR)  # provisional: _sync_console_floor measures it below
        self.console_split = split
        self.console_body = split
        panel_v.addWidget(split, 1)

        self.console_panel = panel
        self._vsplit.addWidget(panel)
        self._vsplit.setCollapsible(0, False)        # the documents never collapse to nothing
        self._vsplit.setCollapsible(1, False)        # the console collapses via the header toggle, not a drag
        self._vsplit.setStretchFactor(0, 1)          # extra window height goes to the documents
        self._vsplit.setStretchFactor(1, 0)
        self._vsplit.setSizes(_DEFAULT_CONSOLE_SPLIT)
        self._console_open = True                    # the state of record: a not-yet-shown body reads
        self._console_sizes = None                   # isVisible() == False, which would flip the arrow
        self._sync_console_btn()                     # the last EXPANDED [docs, console] split, for re-expand
        # Start COLLAPSED to its header strip: on a cold start there is nothing to show (both panels are
        # empty placeholders) and the reclaimed height goes to the documents. Any job re-expands it
        # (run_job -> _raise_console); a restored session (below, opt-in) overrides this if it was open.
        self._toggle_console(expand=False)
        self._sync_console_floor()                   # the body's floor, measured at this text size

    # ---- the collapsible console (was a QDockWidget) ----
    def _console_head_h(self):
        return self._console_head.sizeHint().height()

    def _console_floors(self) -> tuple:
        """``(the Problems list's least height, the console BODY's least height)``: room in the
        Problems column for its heading, a one-line result and the first line of the first row, at
        the text size and density in force.

        The body's floor was ``120`` at every size -- "a px constant cannot hear the dial". 120 is
        what those three need at 100%, and the floor is not a rare state: the documents above hold
        their own minimum, so in a window of ordinary height the console sits AT its floor. At 150%
        that showed 32 px of a 46 px result line and 22 px of a list whose first line ends at 38
        (native, ``gui_snap console:floor``). Measured from the widgets, not scaled from 120: the
        sheet's paddings do not grow with the type, and every px here is a px of window minimum.

        THE LIST'S OWN FLOOR is what makes the sum come out. A QListWidget's minimum size hint is
        about 76 px, so at the body's floor the column's layout is short of its items' minimums --
        and a box layout in that state takes from the biggest first, which ends with the result line
        and the list sharing the room EVENLY whatever each needs (the result line got 36 of its 37 px
        at 100% for as long as the floor was 120). An explicit minimum of exactly one line on the
        list puts the layout back in the case where every item gets what it asked for.

        ...UNLESS THE RESULT WRAPS. A result of two lines asks for more than the floor has, the
        layout is short again, and it caps the result and the list at the SAME height. So the room
        the two share is the list's line twice over when that is the larger of the two (it is, from
        125% up, by a pixel or two): otherwise the cap lands one px under the list's own minimum and
        the list sticks out of the column by that pixel, its bottom border cut off."""
        lay = self.problems_page.layout()
        for w in (self._prob_head, self.banner, self.problems):
            w.ensurePolished()                       # the sheet's font and box, even before first show
        m, gap = lay.contentsMargins(), lay.spacing()
        box = self.banner.contentsMargins()          # a styled QLabel's padding and stripe ARE its margins
        result = self.banner.fontMetrics().height() + box.top() + box.bottom()
        rows = 2 * self.problems.frameWidth() + widgets.first_line_bottom(self.problems)
        need = (m.top() + self._prob_head.sizeHint().height() + gap + max(result, rows) + gap + rows
                + m.bottom())
        return rows, max(_CONSOLE_BODY_FLOOR, need)

    def _console_body_floor(self) -> int:
        return self._console_floors()[1]

    def _sync_console_floor(self):
        """Put the console's floors back in step with the text: the open body's minimum (and the
        Problems list's, see ``_console_floors``), and the collapsed strip's pinned height. Called
        when the console is built and whenever the sheet is re-rendered at another text size or
        density -- all three are px set from Python, which a re-render of the sheet cannot reach
        (the strip stayed 32 px tall under a 41 px header at 150%)."""
        if getattr(self, "console_body", None) is None:
            return
        rows, body = self._console_floors()
        self.problems.setMinimumHeight(rows)
        self.console_body.setMinimumHeight(body)
        if not self._console_open:
            head = self._console_head_h()
            if self.console_panel.maximumHeight() != head:
                self.console_panel.setMaximumHeight(head)
                total = sum(self._vsplit.sizes())
                self._vsplit.setSizes([max(total - head, 200), head])

    def _elapsed_str(self):
        """``m:ss`` of the running job, or ``""`` when nothing runs (the clock is fenced to the busy window)."""
        if not (getattr(self, "_busy", False) and getattr(self, "_elapsed", None) is not None
                and self._elapsed.isValid()):
            return ""
        s = self._elapsed.elapsed() // 1000
        return f"{s // 60}:{s % 60:02d}"

    def _sync_console_btn(self):
        # while a job runs, the collapsed toggle carries the elapsed clock so the running state is legible
        # even with the console collapsed (the always-visible chrome, mirrored -- see also _refresh_deploy_btn).
        el = self._elapsed_str()
        base = ("▾  " if self._console_open else "▸  ") + "Problems  ·  Output"
        self._console_btn.setText(base + (f"  —  Working… {el}" if el else ""))
        self._console_btn.setToolTip("Collapse the console panel" if self._console_open
                                     else "Expand the console panel")

    def _toggle_console(self, expand=None):
        """Collapse/expand the bottom console to its header strip. The panel is a splitter pane, so
        collapsing means: hide the body, pin the pane to the header's height, and hand the reclaimed
        pixels back to the documents above."""
        want = (not self._console_open) if expand is None else bool(expand)
        if want == self._console_open:
            return
        self._console_open = want
        sizes = self._vsplit.sizes()
        total = sum(sizes)
        head = self._console_head_h()
        if want:
            self.console_body.setVisible(True)
            self.console_panel.setMaximumHeight(16777215)     # QWIDGETSIZE_MAX -- release the pin
            con = (self._console_sizes or _DEFAULT_CONSOLE_SPLIT)[1]
            self._vsplit.setSizes([max(total - con, 200), con])
        else:
            if len(sizes) == 2 and sizes[1] > head:
                self._console_sizes = sizes                   # remember where the divider was
            self.console_body.setVisible(False)
            self.console_panel.setMaximumHeight(head)
            self._vsplit.setSizes([max(total - head, 200), head])
        self._sync_console_btn()

    def _raise_console(self):
        """Both panels are always visible now (side-by-side splitter), so 'focus Problems/Output' just means
        make sure the console itself is expanded -- e.g. if the user collapsed it."""
        if getattr(self, "console_panel", None) is not None:
            self._toggle_console(expand=True)

    # ---- find in Output + the session job index (see workspace/logfind.py for the why) ----
    def _open_find(self, seed=""):
        """Ctrl+F / the Output head's Find button: expand the console, show the bar, take focus.

        The console can be collapsed to its header strip, so raising it FIRST is load-bearing -- a find bar
        inside a hidden body takes focus the user cannot see and swallows every keystroke."""
        if getattr(self, "_find_bar", None) is None:
            return
        self._raise_console()
        was_open = self._find_bar.isVisible()
        self._find_bar.open_for(seed)
        if not was_open:
            self._grow_console_for_find(+1)

    # px of DOCUMENTS the find bar may never take the pane below. A plain px is right here and not a TAILOR
    # violation: this bounds a PANE, not text -- the height being moved is itself read from the bar's own
    # sizeHint, so the amount taken already tracks the dial even though the floor does not.
    _FIND_DOCS_FLOOR = 220

    def _grow_console_for_find(self, sign):
        """Make room for the find bar out of the DOCUMENTS pane, not out of the log.

        THE BAR MUST NOT PAY FOR ITSELF. Measured in the snaps: the console opens ~152px tall, so adding a
        ~40px bar inside it left the log ONE visible line and clipped the next mid-height -- the squeeze law
        ("a squeezed thing does not shrink, it overpaints") in the panel that exists to be read while you
        search it. So the pane grows by exactly the bar's height and shrinks back by the same amount.

        AND GIVING IT BACK IS CONDITIONAL, because a value the user chose outranks one we did: if the split
        no longer reads as the one we set, they dragged the divider while searching, and round 7's law cuts
        the other way here -- restoring blindly would discard a real preference. We only undo our own edit.
        """
        sizes = self._vsplit.sizes()
        if len(sizes) != 2:
            return
        h = self._find_bar.sizeHint().height() + 4          # + the layout's top margin
        if sign > 0:
            take = min(h, max(0, sizes[0] - self._FIND_DOCS_FLOOR))
            if take <= 0:
                return                                       # no room to give -- leave the split alone
            new = [sizes[0] - take, sizes[1] + take]
        else:
            if sizes != getattr(self, "_find_split", None):   # the user moved it: their value wins
                self._find_split = None
                return
            give = min(h, max(0, sizes[1] - self._console_head_h()))
            new = [sizes[0] + give, sizes[1] - give]
        self._vsplit.setSizes(new)
        self._find_split = self._vsplit.sizes() if sign > 0 else None

    def _copy_output(self):
        """Copy the SELECTION when there is one, else the whole console. See the Copy button's comment: the
        log accumulates across jobs now, so 'everything' stopped being the granularity anyone wants, and a
        Jobs-menu jump leaves exactly one job selected."""
        cur = self.output.textCursor()
        text = self.output.toPlainText()
        if cur.hasSelection():
            # Read the RANGE out of the plain text rather than QTextCursor.selectedText(), which joins
            # blocks with U+2029 (PARAGRAPH SEPARATOR) instead of a newline -- paste that into a bug
            # report or a terminal and a 40-line failure arrives as ONE unbroken line. Documented Qt
            # behaviour, easy to miss. Slicing by OFFSET fixes it without putting a U+2029 literal in
            # this file -- which matters beyond taste: str.splitlines() SPLITS on U+2029, so the literal
            # form makes every line-based reader of shell.py see a broken line (it broke this edit).
            # The selection is in DOCUMENT positions and the slice is a str: converted (logfind.PositionMap),
            # or every emoji above the selection shifted the copy one character late.
            pm = logfind.PositionMap(text)
            lo, hi = sorted((pm.to_py(cur.selectionStart()), pm.to_py(cur.selectionEnd())))
            text = text[lo:hi]
        QApplication.clipboard().setText(text)

    def _clear_output(self):
        """Clear the log AND the index that describes it -- a job index outliving its document would offer
        jumps to lines that no longer exist (every row would simply disable, which is worse than empty)."""
        self.output.clear()
        self._job_index = []
        if getattr(self, "_find_bar", None) is not None and self._find_bar.isVisible():
            self._find_bar.close_bar()

    _JOB_GLYPH = {None: "·", 0: "✓"}          # running / ok; anything else is a failure -> below

    def _fill_jobs_menu(self):
        """Rebuild the Jobs menu from this session's index, newest first.

        VERDICT BY SHAPE, NOT BY COLOUR (WCAG 1.4.1): a glyph, since a QMenu row's text colour is the one
        thing the menu QSS owns. A job whose head has been trimmed off the front of the 5000-block log is
        DISABLED and says so rather than jumping somewhere wrong -- the whole reason a job is remembered by
        its head TEXT and not by a block number."""
        m = self._jobs_menu
        m.clear()
        idx = getattr(self, "_job_index", [])
        if not idx:
            act = m.addAction("No jobs yet in this session")
            act.setEnabled(False)
            return
        # ONE pass for every row (job_spans, not job_span per row -- the latter rescans the whole document
        # each call, so a 200-job session would scan a 5000-block log 200 times to open a menu).
        spans = logfind.job_spans(self.output.toPlainText(), [r["head"] for r in idx])
        for i in range(len(idx) - 1, -1, -1):
            rec = idx[i]
            glyph = self._JOB_GLYPH.get(rec["code"], "✗")
            if rec["code"] is not None and rec.get("stopped"):
                glyph = "⏹"
            span = spans[i]
            act = m.addAction(f"{glyph}  {rec['time']}   {rec['subject']}")
            if span is None:
                act.setEnabled(False)
                act.setText(act.text() + "   (scrolled out of the log)")
            else:
                act.triggered.connect(lambda _c=False, _i=i: self._goto_job(_i))
        m.addSeparator()
        last = m.addAction("Copy the last job's output")
        last.setToolTip("The whole of the most recent job — for pasting into a bug report")
        last.triggered.connect(lambda _c=False: self._copy_job(len(idx) - 1))

    def _job_span(self, i, text=None):
        """``(start, end)`` of job ``i`` as ``str`` offsets into ``text`` (the live document's by default), or
        ``None`` if trimmed away. A caller that also converts or slices passes its OWN snapshot, so the span
        and the text it indexes are one reading."""
        idx = getattr(self, "_job_index", [])
        return logfind.job_span(self.output.toPlainText() if text is None else text, [r["head"] for r in idx], i)

    def _goto_job(self, i):
        """Scroll to job ``i`` and SELECT its span, so Copy right after this yields exactly that job."""
        text = self.output.toPlainText()
        span = self._job_span(i, text)
        if span is None:
            return
        self._raise_console()
        # SELECT BACKWARD -- anchor at the job's end, cursor at its HEAD. ensureCursorVisible scrolls to
        # the cursor POSITION, so a forward selection reveals the job's LAST line and scrolls its header
        # off the top: you end up looking at the end of the thing you asked to see. The selection is
        # identical either way, so the direction is free -- and only one of the two is right.
        # The span is str offsets and setPosition takes DOCUMENT positions: converted (logfind.PositionMap),
        # or every emoji above the job moved the selection one character early.
        pm = logfind.PositionMap(text)
        cur = self.output.textCursor()
        cur.setPosition(pm.to_doc(span[1]))
        cur.setPosition(pm.to_doc(span[0]), QTextCursor.MoveMode.KeepAnchor)
        self.output.setTextCursor(cur)
        self.output.ensureCursorVisible()

    def _copy_job(self, i):
        # All str: the span indexes the same snapshot it slices, so no position crosses into the document.
        text = self.output.toPlainText()
        span = self._job_span(i, text)
        if span is None:
            return
        QApplication.clipboard().setText(text[span[0]:span[1]])

    def _copy_last_job(self):
        """The Ctrl-K route to the high-value case: paste the most recent job -- and only it -- into a report.
        No-op with an empty index rather than silently copying the whole console."""
        idx = getattr(self, "_job_index", [])
        if idx:
            self._copy_job(len(idx) - 1)

    def _welcome(self):
        """The 'Start here' HOME (do-now #4): a live front door that names every entry point in hierarchy
        order — the .toml spine top-down (journey ▸ campaign ▸ field) + the off-spine starts (battle / import /
        save) — each a real button on the existing open/new handlers, plus a 'Currently editing …' line. Answers
        'where do I start / do I need a journey?' at the moment of entry. Tab index 0, shown on cold start."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        # SIGNET (studies/gui-aesthetics/IDENTITY.md): the front door is a full-bleed painted band, then
        # the existing width-capped centred column beneath it.
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(0)
        body = QWidget()                           # the content column: width-capped + centred so lines
        body.setMaximumWidth(860)                  # don't stretch across a wide monitor
        # The hero reads the body's REAL geometry, so the wordmark, the gold elbow and every card below
        # sit on ONE axis at any window width. A parallel formula disagrees with the layout by +30px.
        # scale= at CONSTRUCTION, not only via set_density: Home is built once, and a session that LAUNCHES
        # at 125% would otherwise paint its first front door at 100% and only correct if the dial was touched.
        self._hero = HeroBand(self.pal, column_source=body, scale=self._text_scale)
        pv.addWidget(self._hero)
        self._icon_retint.append(lambda: self._hero.set_palette_(self.pal))   # retheme() iterates this
        row = QWidget()
        row.setStyleSheet(_TRANSPARENT)   # the universal QWidget{background-color:$bg} rule
        ph = QHBoxLayout(row)                           # would otherwise paint the page over the band
        ph.setContentsMargins(30, 22, 30, 26)
        ph.addStretch(1)
        # Stretch 20, not 4. At 4:1:1 the body got 4/6 of the width, which targeted 435px at the 1280
        # default -- so the column was rescued only by its own 512px minimumSizeHint, and that minimum is
        # propped up by un-word-wrapped labels. MEASURED: 512 at 1280, 656 at 1600, 860 only at 1920. The
        # moment a future round wraps those labels the column would silently collapse to ~398. Factor 20
        # pins it to 860 as early as geometry allows: 604 at 1280, 860 from 1600.
        ph.addWidget(body, 20)
        ph.addStretch(1)
        pv.addWidget(row)
        pv.addStretch(1)
        v = QVBoxLayout(body)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        # The display title and the status line now live in the hero, PAINTED. The QLabel status baked
        # pal["muted"] into inline HTML at build time and went stale on a live theme switch; a painted one
        # re-tints. (self._home_setup below STAYS a real QLabel -- it has a linkActivated connection.)
        # First-run affordance: when the install isn't configured (or templates aren't extracted), say so
        # HERE — the alternative is a fresh user meeting greyed-out buttons with no explanation.
        # THE LEDE -- the ONE next thing, named, with the signet's own mark on it. First in the column so
        # it sits directly under the wordmark, on the axis the hero already reads off `body`.
        v.addWidget(self._build_lede())
        self._home_setup = QLabel("")
        self._home_setup.setWordWrap(True)
        self._home_setup.setTextFormat(Qt.TextFormat.RichText)
        self._home_setup.setVisible(False)
        self._home_setup.linkActivated.connect(lambda _h: self._open_setup())
        v.addWidget(self._home_setup)
        # GET STARTED (Phase 4): a provenance-clean newcomer path. The kit ships ZERO FF9 content, so there's
        # nothing to "open" out of the box -- the first working project is one the user FORKS from their own
        # install. This is a live 3-step checklist (point at the game -> extract templates -> fork a real
        # field), rebuilt each Home show so a step ticks ✓ the moment it's done. Placed first, before Recent.
        # ONE BLOCK, ONE FATE: everything beginner-voiced on this page (the "New here?" intro, the
        # provenance note, the steps, the F9 reassurance) lives in this block and shows/hides as a unit --
        # per the goes-away law (_getstarted_show) or the Hide link. Beginner guidance scattered outside
        # the block is how the veteran's Home grew clutter that nothing could retire.
        head_row = QWidget()
        head_row.setStyleSheet(_TRANSPARENT)
        hr = QHBoxLayout(head_row)
        hr.setContentsMargins(0, 0, 0, 0)
        hr.setSpacing(8)
        hr.addWidget(self._home_section("Get started"))
        hr.addStretch(1)
        # A quiet BUTTON, not a rich-text link. A link is mouse-only by default (a tab stop is what Tab
        # REACHES), and giving a QLabel the keyboard flag makes it a tab stop that shows NOTHING when
        # focused (`* { outline: 0 }` killed the native rect; the a11y tab-stop fence caught exactly
        # that). The quiet button tier already carries the app's deliberate focus ring for free.
        hide = QPushButton("Hide")
        hide.setProperty("role", "quiet")
        hide.setToolTip("Hide this guide. It also leaves on its own once you're set up and have a "
                        "project; Ctrl-K → “Show the Get started guide” brings it back any time.")
        hide.setAccessibleName("Hide the Get started guide")
        hide.clicked.connect(self._hide_getstarted)
        hr.addWidget(hide, 0, Qt.AlignmentFlag.AlignBottom)
        self._start_head = head_row
        v.addWidget(self._start_head)
        self._start_intro = QLabel("New here? A <b>field</b> is one explorable screen — the smallest piece, "
                                   "and the easiest place to start. <b>Campaigns</b> chain fields into a story; "
                                   "a <b>journey</b> bundles the whole arc. You can open any level directly — "
                                   "none needs the others.")
        self._start_intro.setWordWrap(True)
        self._start_intro.setTextFormat(Qt.TextFormat.RichText)
        self._start_intro.setProperty("role", "muted")
        v.addWidget(self._start_intro)
        self._start_note = QLabel("Dream World IX includes <b>no</b> FINAL FANTASY IX content. You point it at "
                                  "your own installed copy, and it reads every field, texture, and byte from "
                                  "there — so the base game stays untouched and anything you make is yours.")
        self._start_note.setWordWrap(True)
        self._start_note.setTextFormat(Qt.TextFormat.RichText)
        self._start_note.setProperty("role", "muted")
        v.addWidget(self._start_note)
        self._start_box = QWidget()
        self._start_box.setStyleSheet(_TRANSPARENT)
        self._start_lay = QVBoxLayout(self._start_box)
        self._start_lay.setContentsMargins(0, 2, 0, 4)
        self._start_lay.setSpacing(8)
        v.addWidget(self._start_box)
        # 'Try it now' reassurance -- closes the first-10-minutes arc (fork → deploy → play) for a nervous
        # newcomer: trying a fork in-game is a safe, reversible sandbox.
        self._start_footer = widgets.caption("Once you've forked a field, press <b>F9</b> to try it in your game — it "
                                             "deploys to a safe test slot and backs up first, so you can explore "
                                             "without risk. This guide steps aside on its own once you're set up "
                                             "with a project.")
        self._start_footer.setTextFormat(Qt.TextFormat.RichText)
        self._start_footer.setContentsMargins(0, 2, 0, 0)
        v.addWidget(self._start_footer)
        # Recent projects -- rebuilt on every Home show (see _refresh_home_status); hidden while empty.
        self._recent_head = self._home_section("Recent")
        v.addWidget(self._recent_head)
        self._recent_box = QWidget()
        self._recent_box.setStyleSheet(_TRANSPARENT)
        self._recent_lay = QVBoxLayout(self._recent_box)
        self._recent_lay.setContentsMargins(4, 0, 0, 4)
        self._recent_lay.setSpacing(5)
        v.addWidget(self._recent_box)
        v.addWidget(self._home_section("The project spine — top-down"))
        v.addWidget(self._home_row("journey", "Journey", "the whole arc: a hub + member campaigns + links (the front door)",
                                   [("Open…", self.on_open_journey, False), ("New…", self.on_new_journey, False)]))
        v.addWidget(self._home_row("campaign", "Campaign", "a connected chain of fields",
                                   [("Open…", self.on_open_campaign, False), ("New…", self.on_new_campaign, False)]))
        v.addWidget(self._home_row("field", "Field", "one explorable screen (edit it standalone)",
                                   [("Open…", self.on_open_field, False), ("New…", self.on_new_field, False)]))
        v.addWidget(self._home_section("Off to the side"))
        v.addWidget(self._home_row("battle", "Battle", "a battle background / encounter — a referenced sibling of a field",
                                   [("Go to Battle", lambda: self.tabs.setCurrentWidget(self.battle), False)]))
        v.addWidget(self._home_row("download", "Import", "fork a real FF9 field into a new project",
                                   [("Go to Import", lambda: self.tabs.setCurrentWidget(self.import_field), False)]))
        v.addWidget(self._home_row("assets", "Models", "browse every FF9 3D model with previews — export, edit "
                                   "in Blender, reimport",
                                   [("Go to Models", lambda: self.tabs.setCurrentWidget(self.models_doc), False)]))
        v.addWidget(self._home_row("sound", "Sounds", "hear every FF9 music track and sound effect — "
                                   "name them, export one, swap in your own",
                                   [("Go to Sounds", lambda: self.tabs.setCurrentWidget(self.sounds_doc), False)]))
        v.addWidget(self._home_row("summon", "Summons", "look inside a stock summon — its texture pages, "
                                   "palettes and camera shots",
                                   [("Go to Summons", lambda: self.tabs.setCurrentWidget(self.summons_doc), False)]))
        v.addWidget(self._home_row("save", "Save", "edit a real save's story flags / items / equipment "
                                   "(orthogonal state)",
                                   [("Open Save…", self._open_save, False)]))
        v.addWidget(self._home_row("pin", "Co-op", "play a live session with a friend — ghost sync on a "
                                   "shared field, co-op battles (a play session, not shipping)",
                                   [("Go to Co-op", lambda: self.tabs.setCurrentWidget(self.coop_doc), False)]))
        v.addStretch(1)
        hint = QLabel("Press <b>Ctrl-K</b> to jump anywhere · <a href=\"conceptmap\">How it all fits</a> · "
                      "<b>Close</b> (toolbar) returns here.")
        hint.setTextFormat(Qt.TextFormat.RichText)
        hint.setProperty("role", "muted")
        hint.setContentsMargins(0, 6, 0, 0)                # was margin-top:6px in the inline sheet
        hint.linkActivated.connect(lambda _h: self._show_concept_map())
        v.addWidget(hint)
        scroll.setWidget(page)
        self._welcome_tab = scroll                 # kept so Close can return here
        self.tabs.addTab(scroll, "Home")
        self._refresh_home_status()

    def _home_section(self, text):
        lab = QLabel(text.upper())
        lab.setProperty("role", "overline")
        lab.setContentsMargins(0, 10, 0, 0)                # was margin-top:10px in the inline sheet
        return lab

    def _home_row(self, icon_name, title, desc, buttons):
        """One entry-point CARD: a tinted TYPE ICON + name + one-line description on the left, its action
        button(s) right-aligned (the same icon family as the tree/breadcrumb, so the visual language is
        consistent). ``buttons`` = (label, callback, is_primary) -- the ONE primary action on the page
        (Journey ▸ Open, the recommended front door) renders in the accent colour."""
        box = QFrame()
        box.setProperty("role", "card")     # the app's ONE card language (widgets.section's too)
        h = QHBoxLayout(box)
        h.setContentsMargins(16, 12, 14, 12)
        h.setSpacing(12)
        g = QLabel()
        # the accent-tinted SVG type icon (re-tints on theme switch), in the accent's TEXT rung: the raw accent on
        # the card's surface_2 read 2.12:1 on nord, under the 3.0 non-text floor (accent_text clears it in all 8)
        self._set_lbl_icon(g, icon_name, "accent_text", 20)
        g.setFixedWidth(26)
        g.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        h.addWidget(g)
        col = QWidget()
        col.setStyleSheet(_TRANSPARENT)
        cv = QVBoxLayout(col)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(2)
        t = QLabel(title)
        t.setProperty("role", "strong")
        d = QLabel(desc)
        d.setWordWrap(True)
        d.setProperty("role", "muted")
        cv.addWidget(t)
        cv.addWidget(d)
        h.addWidget(col, 1)
        for label, cb, primary in buttons:
            b = QPushButton(label)
            if primary:
                b.setObjectName("accent")
            b.setMinimumWidth(96)
            b.clicked.connect(lambda _=False, c=cb: c())
            h.addWidget(b)
        return box

    def _getstarted_steps(self):
        """The newcomer's provenance-clean first-steps, each with a ``done`` flag + a primary action. Nothing
        here ships FF9 content: the setup steps point the kit at the user's OWN install, then the creative
        arc forks a real field FROM that install and deploys it into the game.

        EVERY step's done is MEASURED (no ``done=None`` action step): the accent walks the arc, so the one
        primary step is always the exact next thing. The fork step reads done from an open target or any
        project history (either means the creative step happened); the deploy step reads the sticky
        first-deploy latch. A ``None`` here would freeze primary_ix on it forever -- the bug the round fixed."""
        from .. import health, provision
        game, _err = health.find_game()
        have_game = game is not None
        have_templates = False
        if have_game:
            try:
                have_templates = bool(provision.templates_present())
            except Exception:                          # noqa: BLE001 -- a probe hiccup must not break Home
                have_templates = False
        forked = self._current_target()[0] is not None or bool(prefs.recent())
        return [
            ("Point the kit at your FF9 install", "So it can read the game's own fields, art, and data — "
             "nothing is shipped with the tool.", have_game, "Locate game…", self._open_setup),
            ("Extract the base templates (a one-time ~1–2 min copy)", "The kit builds from these, regenerated "
             "from YOUR install — never from Square-Enix bytes.", have_templates, "Run setup…", self._open_setup),
            ("Fork your first field from the game", "Turn any real FF9 screen into an editable project — "
             "starting from one that already works is the fastest way to learn.", forked, "Go to Import",
             lambda: self.tabs.setCurrentWidget(self.import_field)),
            ("Deploy your fork and play it", "Press Deploy (F9) to put it in the game, then in-game press "
             "~ → Reload field to walk it.", prefs.has_deployed(), "Go to Build",
             lambda: self.tabs.setCurrentWidget(self.build_deploy)),
        ]

    def _getstarted_row(self, num, title, desc, done, label, cb, primary):
        """One numbered get-started step: a ✓ (done, green) or an accent step-number, the title + one-line
        why, and the step's action (the ONE primary step renders accent; a done gate shows a muted 'done')."""
        box = QFrame()
        box.setProperty("role", "card")     # the app's ONE card language (widgets.section's too)
        h = QHBoxLayout(box)
        h.setContentsMargins(16, 10, 14, 10)
        h.setSpacing(12)
        g = QLabel("✓" if done else str(num))
        # The pending step's NUMBER was role="accent" -- 2.71:1 on solarized-light, 2.84 nord, below even
        # the 3.0 large-text floor. It is a structural marker, not an action: the step's own accent BUTTON
        # already says "do this". $text at 600 clears 4.94:1 everywhere. The done state keeps its green
        # tick (shape + colour, per the status-by-icon-shape law).
        g.setProperty("role", "ok" if done else "strong")     # themed via QSS (no stale colour on retheme)
        # The size is INLINE because `role` is single-valued and already spent on the colour above -- but it
        # is no longer a private number. It was a hard 15px: a stray one pixel over the body, which is not a
        # tier (QUARTO P2 killed the same 1px step between h2 and h3), and an inline font-size cannot hear
        # the text-size dial, so this marker would have frozen while its own row grew around it.
        g.setStyleSheet(f"font-size:{type_px('type_body', self._text_scale)}px;font-weight:600;")
        g.setFixedWidth(22)
        g.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        h.addWidget(g)
        col = QWidget()
        col.setStyleSheet(_TRANSPARENT)
        cv = QVBoxLayout(col)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(2)
        t = QLabel(title)
        t.setProperty("role", "strong")
        d = QLabel(desc)
        d.setWordWrap(True)
        d.setProperty("role", "muted")
        cv.addWidget(t)
        cv.addWidget(d)
        h.addWidget(col, 1)
        if done:
            chk = QLabel("done")
            chk.setProperty("role", "muted")
            h.addWidget(chk)
        else:
            b = QPushButton(label)
            if primary:
                b.setObjectName("accent")
            b.setMinimumWidth(112)
            b.clicked.connect(lambda _=False, c=cb: c())
            h.addWidget(b)
        return box

    def _refresh_getstarted(self):
        """Rebuild the Home 'Get started' guide from the live setup state; the ONE accent is the first
        not-yet-done step, so it points at the exact next thing to do. Visibility is the goes-away law
        (:func:`_getstarted_show`): newcomer -> guide; measured-done or dismissed -> gone, as one block.
        Supersedes the terse ``_home_setup`` banner while shown."""
        if not hasattr(self, "_start_box"):
            return
        self._clear_layout(self._start_lay)
        steps = self._getstarted_steps()
        setup_incomplete = any(s[2] is False for s in steps[:2])     # only the two gating steps count
        # _getstarted_forced: Ctrl-K "Show the Get started guide" for a user the law says is PAST it --
        # session-only on purpose (they asked to see it now, not to be a newcomer again at every launch).
        show = getattr(self, "_getstarted_forced", False) or _getstarted_show(
            setup_incomplete=setup_incomplete,
            has_target=self._current_target()[0] is not None,
            has_recent=bool(prefs.recent()),
            has_deployed=prefs.has_deployed(),
            dismissed=prefs.getstarted_hidden())
        for w in (self._start_head, self._start_intro, self._start_note, self._start_box, self._start_footer):
            w.setVisible(show)
        if show and hasattr(self, "_home_setup"):
            self._home_setup.setVisible(False)                        # the checklist covers the setup warning
        # THE ONE-ACCENT LAW, enforced at the call site: while the guide is up, its primary step IS the
        # page's single accent, so the lede (also accent) must yield -- showing both renders two accent
        # buttons that name the same next step (the lede reuses these very steps). The guide keeps it:
        # it carries the context (step N of 4, the ✓s, the arc through Deploy). Now the guide can show
        # WITH a target open (the "now deploy" moment), the yield is unconditional on `show` -- the old
        # `target is not None or not show` predated the guide reaching that state and would double the
        # accent there.
        if hasattr(self, "_lede"):
            self._lede.setVisible(not show)
        if not show:
            return
        primary_ix = _getstarted_primary_ix(steps)      # first not-done step, or -1 (forced peek, all done)
        for i, (title, desc, done, label, cb) in enumerate(steps):
            self._start_lay.addWidget(self._getstarted_row(i + 1, title, desc, done, label, cb, i == primary_ix))

    def _hide_getstarted(self):
        """The guide's Hide link: a persisted user choice (prefs), reversible via Ctrl-K."""
        self._getstarted_forced = False
        prefs.set_getstarted_hidden(True)
        self._refresh_home_status()
        self.statusBar().showMessage("Get started hidden — Ctrl-K → “Show the Get started guide” brings it back.")

    def _show_getstarted(self):
        """Ctrl-K 'Show the Get started guide': clear any dismissal, force it visible for this session
        (a veteran the goes-away law would hide has still ASKED to see it), and land on Home."""
        prefs.set_getstarted_hidden(False)
        self._getstarted_forced = True
        self.tabs.setCurrentWidget(self._welcome_tab)
        self._refresh_home_status()

    def _build_lede(self):
        """Home's LEDE: one card, one gold corner, one accent verb naming the next thing.

        `_home_row`'s docstring has promised this since Phase 4 -- "the ONE primary action on the page
        (Journey ▸ Open, the recommended front door) renders in the accent colour" -- and all ten call
        sites pass ``False``, so `if primary:` is live code nothing reaches. SIGNET then built a title
        page and handed straight off to an index: ten identical cards, none of which answers the question
        Home exists to ask. This is the answer, and it is the ONLY accent on the page.
        """
        card = LedeCard(self.pal, scale=self._text_scale)
        h = QHBoxLayout(card)
        h.setContentsMargins(LedeCard._INSET + 22, 14, 16, 14)   # clear of the mark's arm
        h.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(2)
        self._lede_title = QLabel("")
        self._lede_title.setProperty("role", "head")
        self._lede_note = widgets_prose("")
        col.addWidget(self._lede_title)
        col.addWidget(self._lede_note)
        h.addLayout(col, 1)
        self._lede_btn = QPushButton("")
        self._lede_btn.setObjectName("accent")           # the page's ONE accent -- Law II
        self._lede_btn.setMinimumHeight(28)
        # Connected ONCE to a dispatcher; _refresh_lede re-points `_lede_cb` instead of reconnecting.
        # Disconnect-and-reconnect looks equivalent and is not: PySide6 WARNS rather than raising on an
        # empty disconnect ("Failed to disconnect (None) from signal clicked()"), so a try/except around
        # it catches nothing and the console grows a warning on every Home show.
        self._lede_cb = None
        self._lede_btn.clicked.connect(lambda: self._lede_cb and self._lede_cb())
        h.addWidget(self._lede_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self._lede = card
        self._icon_retint.append(lambda: setattr(self._lede, "pal", self.pal) or self._lede.update())
        return card

    def _lede_state(self):
        """(title, note, button, callback) -- the next action for THIS user's state.

        Zero new state: `_current_target()`, `prefs.recent()` and `_getstarted_steps()` already know
        everything. Order of authority: an OPEN project ("Continue X") beats project HISTORY ("Pick up
        X") beats the newcomer steps -- because before the history rung existed, a veteran who closed a
        project was handed "Fork your first field from the game", the newcomer fallback, on a Home whose
        guide had (correctly) hidden itself. When the fallback IS a step, the guide usually shows the
        same row and _refresh_getstarted hides this card (the one-accent law) -- with ONE deliberate
        corner: the history rung drops a path whose stat came back missing (a lede cannot open a missing
        file) while the goes-away law counts RAW history (an unplugged drive is not a reset), so a
        veteran whose entire history is temporarily unreachable sees the step here WITHOUT the guide. One
        pointer, no duplication -- accepted, not accidental.

        A path still being CHECKED keeps its place as the most recent one, but the callback is None: the
        button is offered DISABLED until the worker's answer lands. Live, a click ran ``_open_recent``'s
        own stat on the GUI thread -- the very freeze the worker exists to avoid, moved onto the page's one
        accent button. A landed "there" opens WITHOUT asking again (``checked=True``).
        """
        name, level = self._current_target()
        if name is not None:
            return (f"Continue {name}",
                    f"You have a {level.lower()} open — build it and walk it in-game.",
                    "Build & Deploy", lambda: self.tabs.setCurrentWidget(self.build_deploy))
        rows = self._recent_rows()       # no stat here: the answers come from the worker (_recent_rows)
        if rows:
            e, alive = rows[0]
            if not alive:
                return (f"Pick up {self._recent_display(e)}",
                        f"Checking that your most recent {e['kind']} is still there…", "Open", None)
            return (f"Pick up {self._recent_display(e)}",
                    f"Your most recent {e['kind']} — reopen it where you left off.",
                    "Open", lambda k=e["kind"], p=e["path"]: self._open_recent(k, p, checked=True))
        steps = self._getstarted_steps()
        i = next((k for k, s in enumerate(steps) if not s[2]), len(steps) - 1)
        title, desc, _done, label, cb = steps[i]
        return (title, desc, label, cb)

    def _refresh_lede(self):
        if not hasattr(self, "_lede"):
            return
        title, note, label, cb = self._lede_state()
        self._lede_title.setText(title)
        self._lede_note.setText(note)
        # && -> a literal & (same trap as the updates dialog): the "Build & Deploy" label was rendering
        # as "Build _Deploy", Qt having eaten the & as a mnemonic. Seen in a harness grab, not by a test.
        self._lede_btn.setText(label.replace("&", "&&"))
        self._lede_cb = cb                               # the dispatcher is already connected -- see _build_lede
        self._lede_btn.setEnabled(cb is not None)        # None: a Recent path still being checked (_lede_state)
        self._lede_btn.setAccessibleName(f"{label} — {title}")
        self._lede_btn.setAccessibleDescription("" if cb is not None else self._RECENT_CHECKING)

    def _current_target(self):
        """(name, level-label) of what's currently open — for the Home 'Currently editing' line. (None, None)
        when the Workspace is empty."""
        if self.manifest is not None and self.plan is None:
            return (self.journey_name, "Journey")
        if self.plan is not None:
            return (self.plan.name, "Campaign")
        if self._loose is not None:
            return (self._loose, "Field")
        return (None, None)

    def _restyle_home(self):
        """Re-render Home after a live THEME, TEXT-SIZE or DENSITY change -- when Home is the tab on screen.

        Home builds its rows with values baked in at build time, where no stylesheet re-render can reach
        them: the Recent rows' type icons (accent) and their kind and path (muted, inline HTML), the setup
        banner's warning ink, and the get-started step numbers' inline font size. So after a theme pick in
        Preferences (whose live preview sits over Home) they kept the OLD palette and size until the user
        left Home and came back. A hidden Home needs nothing: its next show rebuilds it
        (``_on_tab_changed``). No re-stat: the rows re-render from the answers already in hand."""
        if getattr(self, "_welcome_tab", None) is None or getattr(self, "tabs", None) is None:
            return                                          # Home not built yet (a restyle during __init__)
        if self.tabs.currentWidget() is self._welcome_tab:
            self._refresh_home_status(restat=False)

    def _refresh_home_status(self, restat=True):
        """Update the Home 'Currently editing …' line (called when Home is shown, so it's always fresh).

        ``restat`` asks again whether each Recent path is still there (off the GUI thread -- see
        :meth:`_start_recent_stat`); a RESTYLE (theme / text size / density, :meth:`_restyle_home`) re-renders
        from the answers already in hand instead, so a theme preview does not drop every row back to
        "checking"."""
        if not hasattr(self, "_hero"):
            return
        if restat:
            self._start_recent_stat()      # FIRST: the stats run while the rest of Home is rebuilt below
        name, level = self._current_target()
        # The hero PAINTS this, so it re-tints on a live theme switch. The old QLabel baked pal["muted"]
        # into inline HTML at build time and went stale until you left Home and came back.
        if name is None:
            self._hero.set_status("Nothing open yet — pick a starting point below.")
        else:
            self._hero.set_status(f"Currently editing a {level}: {name}.")
        if hasattr(self, "_home_setup"):
            try:
                from .. import health
                issues = health.quick_issues()
            except Exception:   # noqa: BLE001  (the banner must never break Home)
                issues = []
            self._home_setup.setVisible(bool(issues))
            if issues:
                self._home_setup.setText(
                    f'<span style="color:{self.pal["warn"]};">⚠ {_esc(" · ".join(issues))}</span> — '
                    f'<a href="setup">open Setup &amp; health</a> to fix it.')
        self._refresh_lede()                           # the ONE next action, for this user's state
        self._refresh_getstarted()                     # the provenance-clean first-steps (may hide _home_setup)
        self._refresh_recent()

    _RECENT_ICON = {"journey": "journey", "campaign": "campaign", "field": "field", "save": "save"}

    @staticmethod
    def _recent_display(entry):
        """A short human name for a recent row: the project folder for a journey/campaign, the field name
        for a field.toml, the file name for a save."""
        p = Path(entry["path"])
        if entry["kind"] in ("journey", "campaign"):
            return p.parent.name or p.name
        if entry["kind"] == "field":
            return p.name.removesuffix(".toml").removesuffix(".field") or p.stem
        return p.name

    _RECENT_CHECKING = "Checking that this file is still there…"
    _RECENT_ROWS = 6                     # Home lists at most this many Recent rows (prefs keeps RECENT_LIMIT)

    def _start_recent_stat(self):
        """Ask, OFF the GUI thread, whether each Recent path Home will show is still there -- once per show.

        Home used to stat every Recent path on the GUI thread, up to TWICE per show (the lede's history rung,
        then the Recent rows), so one project on an offline NAS froze the whole window for as long as Windows
        kept retrying the share -- on every visit to Home. Now each path gets its own short-lived thread (one
        dead share cannot hold up the answers for the paths behind it), a row whose answer has not landed
        shows as CHECKING (:meth:`_refresh_recent`), and every answer carries this show's generation
        (:meth:`_on_recent_stat` says what a superseded show's answer is worth). The asking is
        :meth:`_ask_recent`'s: only the rows that can show, and never twice at once for one path."""
        if getattr(self, "_recent_sig", None) is None:
            self._recent_sig = _RecentStatSignals(self)          # parented: it lives on the GUI thread
            # QUEUED, said out loud: the answer rebuilds widgets, which only the GUI thread may touch. Auto
            # would queue too (the emitter is a worker), but a rebuilt-off-thread row is a crash, not a bug.
            self._recent_sig.landed.connect(self._on_recent_stat, Qt.ConnectionType.QueuedConnection)
        self._recent_gen = getattr(self, "_recent_gen", 0) + 1
        self._recent_alive = {}          # this show's answers, path -> exists: a re-show starts from CHECKING
        self._ask_recent()

    def _ask_recent(self):
        """Start a stat for every path Home would show that has no answer yet and no question out.

        * ONLY THE ROWS THAT CAN SHOW -- the first ``_RECENT_ROWS`` not known to be missing, which is also
          where the lede looks. prefs keeps up to RECENT_LIMIT (10) paths; the other four were stat'ed for
          nothing. When an answer comes back "missing", the next path moves into view and is asked then.
        * ONE QUESTION PER PATH AT A TIME. A stat on a dead share hangs for the OS timeout, and every Home
          show used to start another -- Close from another tab is two shows back to back (the tab change,
          then Close's own refresh), so each visit stacked more hung threads on the same dead path. A path
          whose question is still out is not asked again; the answer, when it lands, is the newer show's
          to judge (:meth:`_on_recent_stat`). This is also what asks a duplicated path only once."""
        flight = self.__dict__.setdefault("_recent_flight", {})    # path -> the generation that asked it
        sig, gen = getattr(self, "_recent_sig", None), getattr(self, "_recent_gen", 0)
        if sig is None:
            return                                                   # no show has asked yet
        for e, alive in self._recent_rows()[:self._RECENT_ROWS]:
            path = e["path"]
            if alive is None and path not in flight:
                flight[path] = gen
                threading.Thread(target=_recent_stat_worker, args=(sig, gen, path),
                                 name="ff9-recent-stat", daemon=True).start()

    def _on_recent_stat(self, gen, path, alive):
        """One Recent path's answer, back on the GUI thread.

        An answer from the CURRENT show is taken. One from a SUPERSEDED show is a question the newer show did
        not repeat (one question per path, :meth:`_ask_recent`), so it is judged rather than dropped whole:
        "there" is taken (the file WAS there -- as true as a fresh stat that answered a moment earlier), but
        a late "missing" is NEVER allowed to knock a row off the newer show's page -- the share that timed out
        may be back -- so it is dropped and the path asked again, now for this show."""
        flight = self.__dict__.setdefault("_recent_flight", {})
        if flight.get(path) == gen:
            del flight[path]
        current = gen == getattr(self, "_recent_gen", 0)
        if not current and (not alive or path in self._recent_alive):
            self._ask_recent()                          # the late "missing" is dropped: ask this show's own
            return
        self._recent_alive[path] = bool(alive)
        self._refresh_recent()
        self._refresh_lede()                            # its history rung reads the same answers
        self._ask_recent()                              # a missing path lets the next one into view

    def _recent_rows(self):
        """``[(entry, exists)]`` for the Recent list and the lede, from the stat answers in hand -- this never
        stats. ``exists`` is True, or None while the path's answer has not landed (shown as checking). A path
        whose answer came back missing is left out: DISPLAY-filtered only, never pruned (see _refresh_recent)."""
        known = getattr(self, "_recent_alive", {})
        rows = [(e, known.get(e["path"])) for e in prefs.recent()]
        return [(e, alive) for e, alive in rows if alive is not False]

    def _refresh_recent(self):
        """Rebuild the Home Recent rows from prefs and the stat answers in hand (dropping entries whose file
        vanished). Cheap: at most six label rows, and no stat -- :meth:`_start_recent_stat` asks off-thread."""
        if not hasattr(self, "_recent_lay"):
            return
        self._clear_layout(self._recent_lay)
        # DISPLAY-filter unreachable paths only -- never persist the prune here: a network share or an
        # unplugged drive is transient, and silently deleting the row would lose the user's list. The
        # persistent prune happens in _open_recent, where the user clicked (a Ctrl-K Reopen row) and saw the
        # message; Home's own rows only link a path whose answer came back "there".
        rows = self._recent_rows()[:self._RECENT_ROWS]
        self._recent_head.setVisible(bool(rows))
        self._recent_box.setVisible(bool(rows))
        for e, alive in rows:
            row = QWidget()
            row.setStyleSheet(_TRANSPARENT)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(6)
            ic = QLabel()                              # the ◆/▣/●/◈ glyph -> its SVG type icon (accent)
            if alive:
                # the accent's TEXT rung: the raw accent read 2.69:1 on nord's page ground (non-text floor 3.0)
                icons.set_label_icon(ic, self._RECENT_ICON.get(e["kind"], "field"),
                                     self._derived("accent_text"), 14)
            else:
                # NOT CHECKED YET: an hourglass in place of the type icon -- same 14px in the same 18px
                # slot, so the row does not move when the answer lands; muted, because it is a state, not
                # a thing you can press.
                icons.set_label_icon(ic, "hourglass", self.pal["muted"], 14)
                ic.setToolTip(self._RECENT_CHECKING)
            ic.setFixedWidth(18)
            ic.setAlignment(Qt.AlignmentFlag.AlignVCenter)
            rl.addWidget(ic)
            # The name is a LINK only once the answer says the file is there. While it is out, a click had
            # nothing to go on but _open_recent's own stat, on the GUI thread -- for a dead share, the very
            # freeze the worker exists to avoid. Plain text meanwhile; the answer re-renders the row.
            name = _esc(self._recent_display(e))
            lab = QLabel((f'<a href="open">{name}</a>' if alive else name) +
                         f'&nbsp; <span style="color:{self.pal["muted"]};">{e["kind"]} · '
                         f'{_esc(_snip(e["path"], 64))}</span>')
            lab.setTextFormat(Qt.TextFormat.RichText)
            # A RECENT ROW MUST NOT DICTATE HOME'S WIDTH, AND THIS ONE DID. Un-wrapped, a QLabel's
            # minimumSizeHint IS its fully-rendered line -- so HOME'S MINIMUM WIDTH DEPENDED ON WHAT THE
            # USER HAD OPENED. Measured natively with a real history: Home needed 903 and horizontal-
            # scrolled at 1280 AND 1440. No test could have seen it -- the trigger lives in the user's
            # prefs, not in the repo, and a journey/campaign's display name is its parent FOLDER's name,
            # i.e. as long as whatever the user called their directory.
            #
            # ONE LINE, AND IT IS MOST OF THE FIX: wrapped, the row's minimum becomes its longest
            # UNBREAKABLE RUN rather than its whole rendered line, so Home falls back to its own 525 for
            # every real history and the row gives instead of the page.
            #
            # NOT "never scrolls at any width", which is what this comment first claimed and is false. The
            # minimum is a different FUNCTION of the name, not independent of it: measured natively, one
            # fresh process per case -- 5ch -> 525 · a 53ch HYPHENATED name -> 525 (it breaks) · 55ch
            # CamelCase -> 539 · a 90ch SINGLE TOKEN -> 732, which still scrolls at 1280. Qt cannot break
            # a run with no break opportunity, so a pathological folder name still pushes. That is a far
            # smaller and much rarer surface than "every history over ~40 chars", and the tooltip carries
            # the full path -- but it is not zero, and saying zero is how the next reader stops looking.
            #
            # TWO FIXES DIED HERE AND BOTH LOOKED RIGHT:
            #   * setMinimumWidth(0) + SizePolicy.Ignored -- shrinks the row by CLIPPING rich text, i.e.
            #     trades a scrollbar for the silent-clip trap widgets.py exists to document.
            #   * _snip(display, 40) -- cap the name the way the path above is capped. Measured, it took
            #     903 -> 840: still over the 724 viewport, still scrolling at 1280, and it "fixed" 1440
            #     only by luck. Tuning it to fit would be curve-fitting a constant to one font at one
            #     scale, and the text dial would re-break it at 125%. And once wrap is in, the cap changes
            #     NOTHING: same 525, same row heights to the pixel (38/19/38). A constant that buys
            #     nothing is worse than no constant -- the next reader assumes it is load-bearing.
            # The tooltip carries the full path regardless.
            lab.setWordWrap(True)
            lab.setToolTip(e["path"])
            if alive:
                lab.linkActivated.connect(
                    lambda _h, k=e["kind"], p=e["path"]: self._open_recent(k, p, checked=True))
            else:
                lab.setAccessibleDescription(self._RECENT_CHECKING)
            rl.addWidget(lab, 1)
            self._recent_lay.addWidget(row)

    def _open_recent(self, kind, path, *, checked=False):
        """Reopen a recent project by kind; a vanished file prunes itself instead of erroring.

        ``checked=True`` is Home's: its worker has just answered that the path is there, so it is opened
        WITHOUT another stat on the GUI thread (a share can die between the answer and the click; the
        opener then says "Open failed" like any unreadable file). Other callers still check here."""
        if not checked and not Path(path).exists():
            self.statusBar().showMessage(f"No longer exists: {path}")
            prefs.remove_recent(path)
            self._refresh_recent()
            return False
        open_ = {"journey": self.open_journey, "campaign": self.open_campaign,
                 "field": self.open_field, "save": self.open_save}[kind]
        return open_(path)

    # ---- item helpers ----
    def _mk(self, kind, label, key=""):
        it = QTreeWidgetItem([label])              # the leading unicode glyph is now an SVG type icon (Phase 8)
        it.setData(0, _ROLE, (kind, label, key))
        it.setIcon(0, self._type_icon(kind, key=key))   # kind (+ section) -> its glyph; blank if unmapped
        help_ = self._row_tip(kind, key)
        if help_:
            it.setToolTip(0, help_)                # hover names the TYPE -- the icon isn't the only cue
        return it

    @staticmethod
    def _row_tip(kind, key, dim=False, problem=False):
        """Hover help for a tree row. A row under a field says what its KIND is for, in the same sentence
        its form opens with -- "An object in this field (NPC / gateway / event / ...)" told the author
        nothing the row had not. A DIM row also says what dim means, and a MARKED row what its mark
        means: there is no other legend."""
        section = str(key or "").split(":")[0]
        what = forms.SECTION_HELP.get(section) if kind in _SECTION_KINDS else None
        if not what:
            return _KIND_HELP.get(kind)
        if kind == "group":
            return what + (" None yet (shown dim) — select this row to add one." if dim else "") \
                + (" One of these has a problem (marked) — open the list to see which." if problem else "")
        mark = " It has a problem (marked) — select it to see what." if problem else ""
        if ":" in str(key):
            return f"{_LIST_SINGULAR.get(section, section)} — {what}{mark}"
        return what + (" Not set yet (shown dim) — select it to set it up." if dim else "") + mark

    def _set_dim(self, item, dim):
        """Draw a row DIM (or bring it back): a single section the file does not have yet, or a list with
        nothing in it. One owner, so the tooltip always explains the dimming and a theme switch can
        re-colour it (the brush is baked from the palette of the moment)."""
        item.setData(0, _DIM, bool(dim))
        item.setForeground(0, QBrush(QColor(self.pal["muted" if dim else "text"])))
        pl = self._payload(item)
        if pl:
            tip = self._row_tip(pl[0], pl[2], bool(dim), bool(item.data(0, _PROBLEM)))
            if tip:
                item.setToolTip(0, tip)

    def _set_warn_ink(self, item):
        """Draw a tree row's TEXT in the cautionary ink -- a scene-placed entity no field row defines.
        `warn` is a HUE (icons, stripes: the 3.0 non-text floor); as text it measured 3.3-4.3:1 on the
        tree in light, solarized-light and solarized-dark (GUI audit). `warn_text` is the same hue moved
        to clear 4.5 on the tree's ground. Baked into the brush, so a theme switch re-runs this
        (:meth:`_retint_tree_icons`)."""
        item.setForeground(0, QBrush(QColor(self._derived("warn_text"))))

    def _edit_state(self, saved) -> str:
        """The '(saved)' / '(unsaved)' tail of an edit row in a script or Chocobo panel -- rich text, so
        its ink is inline. '(unsaved)' is TEXT, so it takes `warn_text` (raw `warn` measured 3.1-3.9:1
        on the page in light and solarized-light); '(saved)' stays muted. A row built with this
        re-renders on a theme switch through :meth:`_live_label`."""
        word, ink = ("saved", self.pal["muted"]) if saved else ("unsaved", self._derived("warn_text"))
        return f'<span style="color:{ink};">({word})</span>'

    def _live_label(self, build):
        """A rich-text QLabel whose HTML is ``build()`` -- and is built again on a theme switch
        (:meth:`_retint_doc_labels`), because a colour written into rich text is baked into it. For the
        rows of a mounted panel; :meth:`_clear_doc` forgets them with the panel."""
        lbl = QLabel(build())
        lbl.setTextFormat(Qt.TextFormat.RichText)
        self._doc_labels = getattr(self, "_doc_labels", [])
        self._doc_labels.append((lbl, build))
        return lbl

    def _retint_doc_labels(self):
        """Re-render the mounted panel's live labels under the current palette (a live theme switch)."""
        keep = []
        for lbl, build in getattr(self, "_doc_labels", []):
            try:
                lbl.setText(build())
            except RuntimeError:                       # its panel was torn down: forget it
                continue
            keep.append((lbl, build))
        self._doc_labels = keep

    def _set_problem(self, item, on):
        """Give a row the problem mark (or take it off) and say so in its tooltip."""
        item.setData(0, _PROBLEM, bool(on))
        item.setIcon(0, self._type_icon_for(item))
        pl = self._payload(item)
        if pl:
            tip = self._row_tip(pl[0], pl[2], bool(item.data(0, _DIM)), bool(on))
            if tip:
                item.setToolTip(0, tip)

    def _refresh_problem_marks(self, member):
        """Mark every row of a field that has a problem -- and the list it is in, and the field's own
        row -- so a problem shows in the tree without selecting anything. The SAME predicate as the
        Inspector's card (:meth:`_problem_rows`), so a marked row's card always says why.

        Only for a field whose rows are BUILT: this is called from the row builder and after an edit,
        never to badge a campaign member nobody has opened (that would read every member's file)."""
        mi = getattr(self, "_member_items", {}).get(member)
        if mi is None:
            return
        try:
            bad = {k for k, _lbl in self._problem_rows(member)}
        except Exception:                               # noqa: BLE001 -- a mark, never a broken tree
            bad = set()
        lists = {k.split(":")[0] for k in bad if ":" in k}
        stack = [mi.child(i) for i in range(mi.childCount())]
        while stack:
            it = stack.pop()
            pl = self._payload(it)
            if pl and pl[0] in ("object", "group"):
                on = (pl[2] in lists) if pl[0] == "group" else (pl[2] in bad)
                if bool(it.data(0, _PROBLEM)) != on:
                    self._set_problem(it, on)
            stack += [it.child(i) for i in range(it.childCount())]
        if bool(mi.data(0, _PROBLEM)) != bool(bad):
            mi.setData(0, _PROBLEM, bool(bad))
            mi.setIcon(0, self._type_icon_for(mi, unsaved=member in self._unsaved()))

    @staticmethod
    def _payload(item):
        return item.data(0, _ROLE) if item is not None else None

    # ---- campaign io ----
    def on_open_journey(self):
        f, _ = QFileDialog.getOpenFileName(self, "Open a journeys.toml", "",
                                           "Journeys (journeys.toml);;TOML (*.toml);;All files (*)")
        if f:
            self.open_journey(Path(f))

    def open_journey(self, path) -> bool:
        """Open a journeys.toml as the project FRONT DOOR: the whole arc (hub + member campaigns + links) is
        the index -- no directory searching. Loads + lints the manifest, shows the resolved plan, and lets
        you drill into any campaign to edit it (the journey stays remembered)."""
        if not self._maybe_prompt_unsaved():
            return False
        self._thumbs_quiet()                       # a mid-churn worker must not tax this open for the GIL
        self._clear_doc()
        path = Path(path)
        try:
            from .. import journey as J
            manifest = J.load_journeys(path)
        except Exception as e:                     # noqa: BLE001
            self.statusBar().showMessage(f"Open failed: {e}")
            return False
        self._forget_cutscene_typing()             # the switch goes ahead: the question was asked
        self.manifest = manifest
        self.journey_root = path
        self.plan = None
        self.campaign_path = None
        self._loose = None
        self._journey_label_path = None            # journey mode uses self.manifest, not the reverse-search path
        self.journey_name = (manifest.hub.get("name") if manifest.hub else None) or path.parent.name
        self.member_paths = {}
        self._docs = {}
        self._clean = {}
        self._touched = set()
        self._drift_reset()        # a different project -> a different 'last deploy'
        self._logic_maps = {}                      # member names recur across projects (same-FBG forks)
        self._fork_queue = []                      # a fresh journey -> no stale fork chain can re-drain
        self._reset_history()
        self.map.clear()                           # the journey overview lives in the doc area, not the Map
        self.build_deploy.set_target(self.journey_root)   # pre-aim Build & Deploy at the journey (deploy_journey)
        self.act_check.setEnabled(True)            # Check = lint the journey manifest
        self.act_lint_cli.setEnabled(False)
        self._populate_journey()
        self._lint_journey()                       # the namespace guarantee -> Problems panel, on open
        self._mount_journey_overview()
        self.tabs.setCurrentWidget(self.editor_page)
        # NOTHING OF THE LAST FIELD STAYS UP. The tree is rebuilt with nothing selected, so no selection
        # handler runs: the Inspector kept the last field's card (its name, its rows, its copy-path link
        # to a file of a project no longer open), its room map, the Editor's room beside the overview,
        # and the crumb trail down to that field's NPC (GUI audit). The hub is where you are now.
        self._reset_inspector()
        self._sync_editor_room()                   # no field is selected: the room gives the page back
        hub = self._root_items[0] if self._root_items else None
        self._content_crumbs = self._journey_crumbs(hub) if hub is not None else []
        self._content_chip = "hub"
        self.crumb.set(self._content_crumbs)       # explicitly: an Editor tab already current emits no
        self._set_chip(self._content_chip)         # currentChanged, so _on_tab_changed never re-set them
        self.statusBar().showMessage(f"Journey {self.journey_name} — {len(manifest.journeys)} journey(s) — {path}")
        self._refresh_flag_names()                 # re-annotate an already-open Story State save with this journey
        prefs.add_recent("journey", path)
        self._refresh_deploy_btn()
        return True

    def _populate_journey(self):
        """The journey tree: the manifest -> each [[journey]] -> its member campaigns (open one to edit it).
        Journey mode = self.manifest set, self.plan None."""
        self.tree.clear()
        self._root_items = []
        self._member_items = {}
        jset = self._mk("jset", self.journey_name, "@journeys")   # the HUB (accent icon -- distinct from a journey)
        jset.setForeground(0, QBrush(QColor(self._derived("accent_text"))))   # a name: the accent's text rung
        self.tree.addTopLevelItem(jset)
        jset.setExpanded(True)
        self._root_items.append(jset)
        for j in self.manifest.journeys:
            jn = self._mk("journey", j.name or j.id, f"@journey:{j.id}")
            jset.addChild(jn)
            jn.setExpanded(True)
            if j.is_bare:                          # a single-field journey -> the hub warps straight to a field
                jn.addChild(self._mk("jbare", f"→ field {j.entry.field}", f"@bare:{j.id}"))
            else:
                for folder in j.campaigns:
                    jn.addChild(self._mk("jcampaign", folder, folder))
        self._reapply_tree_filter()                # the box's text still stands over the new rows

    def _mount_journey_overview(self, selected_jid=None):
        """Show the resolved journey plan (campaigns, entry ids, flag windows, cross-campaign links) in the
        doc area -- read-only; render_journey_plan is the same view as `lint-journey --graph`. Below it, a
        'Fork the arcs' panel surfaces the Step-1 fork playbook (per-arc status + a Fork button) so a fresh
        reference-arc scaffold reads as 'next steps', not just a red lint error. When ``selected_jid`` names a
        specific [[journey]] row, a per-journey action row (seed / tuning / remove) is mounted -- the same
        authoring that used to live ONLY in the tree right-click menu, now a visible compartment."""
        self._clear_doc()
        self._set_editor_tab("Journey")
        self._header(self.journey_name, "The assembled journey plan. Open a campaign in the tree to edit it; "
                     "Check (or open) lints the global id/flag namespace into Problems.")
        addrow = QHBoxLayout()
        add_journey = QPushButton("Add journey…")
        add_journey.setToolTip("Add a menu row that warps New Game into an installed slice (the World-Hub selector)")
        add_journey.clicked.connect(self.on_add_journey_row)
        addrow.addWidget(add_journey)
        if any(j.campaigns for j in self.manifest.journeys):       # a multi-campaign journey -> grow it + STEP-2 fill
            addregion = QPushButton("Add region to arc…")
            addregion.setToolTip("Append an FF9 region (its own forked campaign) to this chain — the bottom-up "
                                 "fork-a-region-at-a-time loop. Allocates a disjoint id band; links auto-wire at deploy.")
            addregion.clicked.connect(self.on_add_region_to_arc)
            addrow.addWidget(addregion)
            fillb = QPushButton("Fill entry from forks")
            fillb.setToolTip("STEP 2: fill the ENTRY member from the forked entry campaign + clear the obsolete "
                             "link templates. Cross-campaign warps AUTO-WIRE at deploy from the real .eb seams -- "
                             "no link rows to fill. Run after Fork all. Idempotent.")
            if self._needs_reconcile():
                fillb.setObjectName("accent")          # highlight while the ENTRY_MEMBER placeholder remains
            fillb.clicked.connect(self.on_reconcile_journey)
            addrow.addWidget(fillb)
        addrow.addStretch(1)
        self.doc_host_lay.addLayout(addrow)
        if selected_jid is not None:
            self._mount_journey_row_actions(selected_jid)
        self._mount_fork_panel()                   # Step-1 fork helper (only if the manifest has campaigns)
        box = QPlainTextEdit()
        box.setReadOnly(True)
        try:
            from .. import journey as J
            box.setPlainText(J.render_journey_plan(self.manifest))
        except Exception as e:                     # noqa: BLE001
            box.setPlainText(f"Could not resolve the journey plan:\n{e}")
        self.doc_host_lay.addWidget(box, 1)

    def _mount_journey_row_actions(self, jid):
        """A visible per-journey action row (mounted when a specific [[journey]] row is selected): Set base
        party / seed, Set tuning, Remove -- the journey-tier authoring that was previously reachable ONLY
        from the tree right-click menu. Wired to the same callbacks the context menu binds."""
        j = next((x for x in self.manifest.journeys if x.id == jid), None)
        if j is None:
            return
        row = QHBoxLayout()
        lbl = QLabel(f"Journey ‘{j.name or j.id}’:")
        lbl.setProperty("role", "muted")
        row.addWidget(lbl)
        seed_b = QPushButton("Set base party / seed…")
        seed_b.setToolTip("Edit [journey.seed] — the base party + start beat seeded into the entry member at "
                          "deploy (the story-flags capstone)")
        seed_b.clicked.connect(lambda _=False, j=jid: self.on_set_journey_seed(j))
        row.addWidget(seed_b)
        tune_b = QPushButton("Set tuning…")
        tune_b.setToolTip("Edit [journey.tuning] — the mod-global player / ability CSV deltas (BaseStats / "
                          "abilities / leveling)")
        tune_b.clicked.connect(lambda _=False, j=jid: self.on_set_journey_tuning(j))
        row.addWidget(tune_b)
        rm_b = QPushButton("Remove journey")
        rm_b.setToolTip("Remove this [[journey]] menu row from the hub (the installed slice it points to is "
                        "NOT deleted)")
        rm_b.clicked.connect(lambda _=False, j=jid: self.on_remove_journey_row(j))
        row.addWidget(rm_b)
        row.addStretch(1)
        self.doc_host_lay.addLayout(row)

    # ---- Step-1 fork helper (run import-chain per arc, from the journey overview) ----
    def _campaign_forked(self, folder) -> bool:
        """True if a member campaign has actually been forked (its campaign.toml exists beside the manifest)."""
        try:
            return (self.manifest.root / folder / "campaign.toml").is_file()
        except Exception:                          # noqa: BLE001
            return False

    def _mount_fork_panel(self):
        """The 'Fork the arcs' card: every member campaign with its status (forked / not) + a Fork button that
        runs its `import-chain` command (parsed from the journeys.toml header playbook) right in the GUI. Shown
        only when the manifest has campaigns; Fork buttons appear only for arcs whose command is in the header
        (a reference-arc scaffold, or any journey whose comments carry the playbook)."""
        folders = []
        for j in self.manifest.journeys:
            for f in j.campaigns:
                if f not in folders:
                    folders.append(f)
        if not folders:
            return
        self._fork_cmds = {}
        try:
            from .. import refarc as RA
            text = Path(self.journey_root).read_text(encoding="utf-8")
            self._fork_cmds = {pf.key: pf for pf in RA.parse_fork_commands(text)}
        except Exception:                          # noqa: BLE001
            self._fork_cmds = {}
        self._fork_order = folders
        done = [f for f in folders if self._campaign_forked(f)]
        missing_cmds = [f for f in folders if f not in done and f in self._fork_cmds]

        box = section(f"Fork the arcs   ({len(done)}/{len(folders)} forked)")
        gv = box.content_layout
        if len(done) < len(folders):
            hint = QLabel("These campaigns don't exist yet — <b>Step 1</b> is to fork them from their real FF9 "
                          "fields. Click <b>Fork</b> (runs <code>import-chain</code> into a folder beside this "
                          "file; needs UnityPy + your install), or run the commands in a terminal. The lint "
                          "clears each one as it's forked.")
            hint.setTextFormat(Qt.TextFormat.RichText)
            hint.setWordWrap(True)
            hint.setProperty("role", "muted")
            gv.addWidget(hint)
        self._fork_buttons = {}
        self._fork_rows = {}                        # key -> the status QLabel (restyled while a fork runs)
        for f in folders:
            row = QHBoxLayout()
            forked = self._campaign_forked(f)
            pf = self._fork_cmds.get(f)
            tag = QLabel(("✓ " if forked else "○ ") + f + (f"  (real field {pf.seed})" if pf else ""))
            if forked:
                # was role="accent" (2.44:1 on nord). The done-ness is already carried by the GLYPH
                # (checkmark vs circle) -- the app's own status-by-icon-shape law -- so this only needs
                # WEIGHT, not a hue. $text at 600 clears 4.94:1 in every palette.
                tag.setProperty("role", "strong")
            self._fork_rows[f] = tag
            row.addWidget(tag)
            row.addStretch(1)
            if forked:
                lbl = QLabel("forked")
                lbl.setProperty("role", "muted")
                row.addWidget(lbl)
            elif pf:
                b = QPushButton("Fork")
                b.clicked.connect(lambda _=False, key=f: self._fork_campaign(key))
                self._fork_buttons[f] = b
                row.addWidget(b)
            else:
                lbl = QLabel("fork manually")
                lbl.setProperty("role", "muted")
                row.addWidget(lbl)
            gv.addLayout(row)
            if not forked and pf is None:              # no playbook command -> show the shape to run by hand
                cmd = QLineEdit(f'py -m ff9mapkit import-chain <seed field id> --out "{self.manifest.root / f}"')
                cmd.setReadOnly(True)
                crow = QHBoxLayout()
                crow.addWidget(cmd, 1)
                cpy = QPushButton("Copy")
                cpy.clicked.connect(lambda _=False, c=cmd: QApplication.clipboard().setText(c.text()))
                crow.addWidget(cpy)
                gv.addLayout(crow)
        if missing_cmds:
            allb = QPushButton(f"Fork all missing ({len(missing_cmds)})")
            allb.setObjectName("accent")
            allb.clicked.connect(self._fork_all_missing)
            self._fork_all_btn = allb
            gv.addWidget(allb)
        self.doc_host_lay.addWidget(box)

    def _mark_fork_running(self, key):
        """Reflect an in-progress fork in the panel so it's obvious something's happening: the active arc's row
        flips to '⟳ … forking…' and its button to 'Forking…', and EVERY fork control disables (you can't
        double-launch). The panel re-mounts on completion (showing the arc's ✓ + re-enabling the rest)."""
        for f, b in getattr(self, "_fork_buttons", {}).items():
            b.setEnabled(False)
            b.setText("Forking…" if f == key else "Fork")
        tag = getattr(self, "_fork_rows", {}).get(key)
        if tag is not None:
            tag.setText(f"⟳ {key}  (forking…)")
            tag.setProperty("role", "strong")         # in-progress reads from the glyph, not a sub-AA hue
            repolish(tag)                             # long-lived widget -> re-evaluate the role at runtime
        allb = getattr(self, "_fork_all_btn", None)
        if allb is not None:
            allb.setEnabled(False)
            allb.setText("Forking…")

    def _fork_argv(self, key):
        """The runnable import-chain argv for arc ``key`` (its --out rewritten to an absolute path beside the
        manifest, so the fork runs from the kit root yet lands the folder next to the journeys.toml)."""
        pf = self._fork_cmds[key]
        return jobs.fork_command_argv(pf.command, out_abs=self.manifest.root / key)

    def _fork_campaign(self, key):
        """Fork ONE arc via import-chain (streamed to Output); on success, refresh the overview + re-lint."""
        if key not in self._fork_cmds:
            return
        pf = self._fork_cmds[key]
        if self.run_job(self._fork_argv(key), cwd=KIT, subject=f"Fork {key} (import-chain {pf.seed})",
                        ok_headline=f"Forked {key} → {self.manifest.root / key}",
                        ok_next="The arc folder exists now; the journey lint clears it. Fill the entry (links auto-wire).",
                        fail_hint="import-chain needs UnityPy + your FF9 install. See the Output panel.",
                        on_finished=lambda code: self._after_fork()):
            self._mark_fork_running(key)           # immediate 'Forking…' feedback (the job streams to Output)
        else:
            self.statusBar().showMessage("a job is already running — wait for it to finish")

    def _on_journey_overview(self) -> bool:
        """True iff the journey overview is the active context (manifest open, not drilled into a campaign).
        The fork chain + its refresh both gate on this so navigating away stops the background forks."""
        return self.manifest is not None and self.plan is None and bool(self.journey_root)

    def _fork_all_missing(self):
        """Fork every not-yet-forked arc that has a command, one after another (stop on the first failure)."""
        self._fork_queue = [f for f in getattr(self, "_fork_order", [])
                            if f in self._fork_cmds and not self._campaign_forked(f)]
        self._fork_next_in_queue()

    def _fork_next_in_queue(self):
        # bail (clearing the queue) if we've left the journey overview -- don't keep launching forks in the
        # background after the user drills into a campaign or closes the journey.
        if not self._on_journey_overview():
            self._fork_queue = []
            return
        while getattr(self, "_fork_queue", None):
            key = self._fork_queue[0]              # PEEK -- only consume on a successful launch (no lost arc)
            pf = self._fork_cmds.get(key)
            if pf is None or self._campaign_forked(key):   # vanished from the header / already forked -> drop
                self._fork_queue.pop(0)
                continue
            if self.run_job(self._fork_argv(key), cwd=KIT, subject=f"Fork {key} (import-chain {pf.seed})",
                            ok_headline=f"Forked {key}", on_finished=lambda code: self._after_queued_fork(code)):
                self._fork_queue.pop(0)            # launched -> consume it; the rest run from on_finished
                self._mark_fork_running(key)       # show THIS arc as forking (the rest disable)
            else:                                  # a job is already running -> keep the queue, let the user retry
                self.statusBar().showMessage("a job is already running — click ‘Fork all missing’ again when it finishes")
            return                                 # one fork at a time (launched OR deferred)
        self._after_fork()                         # queue drained -> refresh once

    def _after_queued_fork(self, code):
        if code != 0:
            self._fork_queue = []                  # stop the chain on a failure; let the user see the Output
        self._after_fork()                         # re-mount: the just-forked arc shows ✓ (and re-enables the rest)
        if code == 0 and getattr(self, "_fork_queue", None):
            self._fork_next_in_queue()             # ...then launch the next arc (marks it running on the fresh panel)

    def _after_fork(self):
        """Refresh the journey overview + re-lint after a fork (only if still on the journey overview)."""
        if self._on_journey_overview():
            self._mount_journey_overview()
            self._lint_journey()
            # all arcs forked but the entry is still a placeholder -> nudge STEP 2 (the lint shows the
            # ENTRY_MEMBER error; the 'Fill entry from forks' button resolves it; links auto-wire at deploy).
            folders = getattr(self, "_fork_order", [])
            if folders and all(self._campaign_forked(f) for f in folders) and self._needs_reconcile():
                self.statusBar().showMessage("All arcs forked — click ‘Fill entry from forks’ to "
                                             "set the entry (STEP 2; cross-campaign links auto-wire at deploy).")

    def _lint_journey(self):
        """Lint the open journeys.toml -> the Problems panel (the GLOBAL id/flag-disjointness guarantee)."""
        try:
            from .. import journey as J
            errs, warns = J.lint_manifest(self.manifest)
        except Exception as e:                     # noqa: BLE001
            errs, warns = [f"journey lint failed: {e}"], []
        v = fb.classify(errs, warns, subject=f"Journey lint ({self.journey_name})",
                        clean_headline=f"{self.journey_name} — no problems")
        self._show_problems(v, fb.problems(errs, warns))

    def _open_member_campaign(self, folder):
        """Drill from the journey into one member campaign (the existing single-campaign editor); the journey
        stays remembered so the journey root row returns to the overview."""
        cpath = self.manifest.root / folder / "campaign.toml"
        if not cpath.is_file():
            self.statusBar().showMessage(f"no campaign.toml in {folder}")
            return
        self.open_campaign(cpath, keep_journey=True)

    def _back_to_journey(self):
        if self.journey_root:                      # open_journey runs its own unsaved-prompt -- don't double it
            self.open_journey(self.journey_root)

    def on_add_journey_row(self):
        """Add a ``[[journey]]`` menu row to the open hub: a row that warps New Game into an ALREADY-INSTALLED
        field. The World-Hub selector builder -- validates (slug + entry id, no dup), appends to the
        journeys.toml, and re-opens so the row lints + lists. (Reach an installed slice via Build & Deploy.)"""
        if self.manifest is None or not self.journey_root:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Add journey to hub")
        form, outer = widgets.scrolling_form(dlg)      # the refusal + OK / Cancel stay whole on a short screen
        jid = QLineEdit()
        jid.setPlaceholderText("dali   (a slug: A-Z, 0-9, _)")
        jname = QLineEdit()
        jname.setPlaceholderText("Dali")
        scenario = QLineEdit()
        scenario.setPlaceholderText("optional story beat (set_scenario)")
        form.addRow("Journey id", jid)
        form.addRow("Menu label", jname)
        entry = widgets.id_field(form, "Entry field id",
                                 placeholder="4100   (the installed field this row warps into)")
        form.addRow("Scenario", scenario)
        form.addRow(widgets.caption("Leave blank unless a fork/report gave you a beat number."))
        note = QLabel("Each row is a menu choice on the hub. Install the slice first (fork + deploy); this row "
                      "just points New Game at its field id.")
        note.setWordWrap(True)
        note.setProperty("role", "muted")
        form.addRow(note)
        values = (lambda: (jid.text(), jname.text(), entry.text(), scenario.text()))
        outer.addWidget(self._ok_cancel(dlg, self._input_check(
            lambda: self._plan_journey_row(*values()),
            {"jid": jid, "entry": entry, "scenario": scenario}, {})))
        widgets.fit_dialog(dlg, ch=72)                 # the placeholders are the teaching -- show them whole
        got = self._exec_and_free(dlg, values)
        if got is None:
            return
        self._append_journey_row(*got)

    def _plan_journey_row(self, sid, name, entry_text, scenario_text) -> dict:
        """Every Add-journey value checked and parsed, or :class:`_BadInput` naming the box at fault -- run
        by the dialog on OK (it stays open on a refusal, audit N1) and again by :meth:`_append_journey_row`.
        A hub the writer will refuse (a bundled example) is refused here too, before the dialog closes."""
        from .. import journey as J
        sid = "" if sid is None else str(sid).strip()   # strip BEFORE the empty/dup checks
        if not sid:
            raise _BadInput("jid", "Journey id is empty. Type a short id such as dali.")
        if not J._SLUG_RE.match(sid):
            raise _BadInput("jid", f"Journey id {sid!r} can only hold letters, digits and underscores (it is "
                                   "the hub menu's key for this row).")
        if sid in {j.id for j in self.manifest.journeys}:
            raise _BadInput("jid", f"Journey id {sid!r} is already a row on this hub. Pick another id.")
        ent = _custom_id_box(entry_text, box="entry", what="Entry field id")
        sc = None
        if scenario_text is not None and str(scenario_text).strip():
            sc = _whole_number(scenario_text, box="scenario", what="Scenario", lo=0, hi=J.SCENARIO_MAX)
        words = self._protected_hub_words()
        if words:
            raise _BadInput(None, words)
        name = "" if name is None else str(name).strip()
        return {"sid": sid, "name": name or sid, "entry": ent, "scenario": sc}

    def _protected_hub_words(self) -> "str | None":
        """The sentence for an open hub that ``_write_journey`` will refuse (a bundled example), said
        BEFORE a dialog collects edits that could not be saved -- or None when the hub can be written."""
        if not self.journey_root:
            return None
        why = protected_reason(self.journey_root)
        if not why:
            return None
        return (f"{Path(self.journey_root).name} cannot be changed here: {why.split(' -- ')[0]}. "
                "Copy the hub to a folder of your own first.")

    def _protected_campaign_words(self) -> "str | None":
        """The sentence for an open campaign.toml that must not be written (a bundled example), said
        BEFORE a dialog collects edits that could not be saved -- or None when it can be written. The
        campaign twin of :meth:`_protected_hub_words`."""
        if not self.campaign_path:
            return None
        why = protected_reason(self.campaign_path)
        if not why:
            return None
        return (f"{Path(self.campaign_path).name} cannot be changed here: {why.split(' -- ')[0]}. "
                "Copy the campaign to a folder of your own first.")

    def _append_journey_row(self, sid, name, entry_text, scenario_text) -> bool:
        """Validate + append a ``[[journey]]`` row to the open hub, then re-open (re-lint + re-list). Returns
        True on success. The dialog-free core of :meth:`on_add_journey_row` (so it's headlessly testable)."""
        import tomllib
        from .. import journey as J
        try:
            p = self._plan_journey_row(sid, name, entry_text, scenario_text)
            sid, ent = p["sid"], p["entry"]
            row = J.render_journey_row(sid, p["name"], ent, scenario=p["scenario"])
            text = Path(self.journey_root).read_text(encoding="utf-8").rstrip("\n") + "\n\n" + row
            tomllib.loads(text)                    # belt-and-suspenders: the result must still parse
            self._write_journey(text)
            self.open_journey(self.journey_root)   # re-lint + re-list (the new row appears in the tree)
            self.statusBar().showMessage(f"Added journey '{sid}' → field {ent}")
            return True
        except (ValueError, J.JourneyError, tomllib.TOMLDecodeError, OSError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't add the journey"),
                                [fb.Problem(fb.ERROR, str(e))])
            return False

    def on_set_journey_seed(self, jid):
        """Edit a journey's ``[journey.seed]`` -- its BASE PARTY + start beat (the destination-side story_flags
        capstone). A dialog prefilled from the current seed. For a BARE single-field journey the party seed
        won't apply (warned -> set it on the entry field's [party]); the start beat still applies hub-side."""
        if self.manifest is None or not self.journey_root:
            return
        j = next((x for x in self.manifest.journeys if x.id == jid), None)
        if j is None:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Base party / seed — {jid}")
        form = QFormLayout(dlg)
        party = QLineEdit(", ".join(j.seed.party))
        party.setPlaceholderText("Zidane, Vivi, Dagger   (character names, comma-separated)")
        scenario = QLineEdit("" if j.seed.scenario is None else str(j.seed.scenario))
        scenario.setPlaceholderText("optional story beat (the seed scenario)")
        form.addRow("Base party", party)
        form.addRow("Start beat", scenario)
        form.addRow(widgets.caption("Leave blank unless a fork/report gave you a beat number."))
        if j.is_bare:
            note = QLabel("⚠ This is a BARE single-field journey: the base PARTY won't apply (it's injected into "
                          "a MULTI-campaign entry's script at deploy). Set the party on the entry FIELD's [party] "
                          "in the Editor instead. The start beat still seeds hub-side.")
            note.setProperty("role", "muted")
            note.setProperty("state", "warn")
        else:
            note = QLabel("The base party + start beat seed the journey's entry member at deploy (the story_flags "
                          "capstone). Zidane is implicit — New Game already seeds him in slot 0.")
            note.setProperty("role", "muted")
        note.setWordWrap(True)
        form.addRow(note)
        form.addRow(self._ok_cancel(dlg))
        widgets.fit_dialog(dlg, ch=72)
        got = self._exec_and_free(dlg, lambda: (scenario.text().strip(), party.text().strip()))
        if got is None:
            return
        self._apply_journey_seed(jid, *got)

    def _apply_journey_seed(self, jid, scenario_text, party_text) -> bool:
        """Validate + upsert journey ``jid``'s ``[journey.seed]`` in the open hub, then re-open (re-lint +
        re-list). Returns True on success. The dialog-free core of :meth:`on_set_journey_seed` (headlessly
        testable). ``party_text`` is a comma-separated name list; blank scenario clears the start beat."""
        import tomllib
        from .. import journey as J
        try:
            party = [p.strip() for p in str(party_text).split(",") if p.strip()]
            sc = int(scenario_text) if str(scenario_text).strip() else None
            text = J.set_journey_seed(Path(self.journey_root).read_text(encoding="utf-8"), jid,
                                      scenario=sc, party=party)
            tomllib.loads(text)                    # belt-and-suspenders: the result must still parse
            self._write_journey(text)
            self.open_journey(self.journey_root)   # re-lint (the bare-party warning surfaces here) + re-list
            self.statusBar().showMessage(f"Set base party / seed for '{jid}'")
            return True
        except (ValueError, TypeError, J.JourneyError, tomllib.TOMLDecodeError, OSError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't set the journey seed"),
                                [fb.Problem(fb.ERROR, str(e))])
            return False

    def on_set_journey_tuning(self, jid):
        """Edit a journey's ``[journey.tuning]`` -- the mod-GLOBAL player/ability CSV deltas (BaseStats /
        abilities / leveling) -- in a modal editor that reuses the battle Party & abilities forms. For a BARE
        journey it won't apply (warned in the dialog + the lint)."""
        if self.manifest is None or not self.journey_root:
            return
        j = next((x for x in self.manifest.journeys if x.id == jid), None)
        if j is None:
            return
        from .tuningdialog import TuningDialog
        dlg = TuningDialog(self, self.pal, jid, j.tuning, is_bare=j.is_bare)
        tuning = self._exec_and_free(dlg, lambda: dlg.result_tuning)   # FREED: its whole form host, every open
        if tuning is None:
            return                                         # cancelled (accept-with-empty -> {} clears the tuning)
        self._apply_journey_tuning(jid, tuning)

    def _apply_journey_tuning(self, jid, tuning) -> bool:
        """Write journey ``jid``'s ``[journey.tuning]`` back to the open hub + re-open (re-lint surfaces the
        mod-global / bare warnings). Returns True on success. The dialog-free core (headlessly testable)."""
        import tomllib
        from .. import journey as J
        try:
            text = J.set_journey_tuning(Path(self.journey_root).read_text(encoding="utf-8"), jid, tuning)
            tomllib.loads(text)                            # belt-and-suspenders: the result must still parse
            self._write_journey(text)
            self.open_journey(self.journey_root)           # re-lint + re-list
            self.statusBar().showMessage(f"Set tuning for '{jid}'")
            return True
        except (ValueError, TypeError, J.JourneyError, tomllib.TOMLDecodeError, OSError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't set the journey tuning"),   # TypeError: an
                                [fb.Problem(fb.ERROR, str(e))])                             # unserializable value
            return False

    def on_remove_journey_row(self, jid):
        """Confirm + remove a hub menu row (the dialog/Delete-key entry to :meth:`_remove_journey_row`)."""
        if self._confirm(f"Remove journey '{jid}'",
                         f"Remove the menu row '{jid}' from this hub?\n\n(The installed slice it points to is "
                         "NOT deleted — only this menu choice.)"):
            self._remove_journey_row(jid)

    def _write_journey(self, text):
        """The ONE writer of the open hub's journeys.toml. Refuses a protected path (the bundled
        world_hub example was being rewritten in place), refuses text that no longer parses (the remove
        path never checked), and writes atomically. Raises OSError -- every caller already reports it."""
        import tomllib
        from ..fsutil import atomic_write_text
        path = Path(self.journey_root)
        why = protected_reason(path)
        if why:
            raise OSError(f"{path.name} is protected: {why}")
        try:
            tomllib.loads(text)
        except tomllib.TOMLDecodeError as e:
            raise OSError(f"the edited {path.name} would no longer parse ({e}) -- nothing was written") from e
        atomic_write_text(path, text, encoding="utf-8", newline="\n")

    def _remove_journey_row(self, jid) -> bool:
        """Remove the ``[[journey]]`` row ``jid`` from the open hub, then re-open (re-lint + re-list). Returns
        True on success. The dialog-free core (so it's headlessly testable)."""
        if self.manifest is None or not self.journey_root:
            return False
        from .. import journey as J
        try:
            text = J.remove_journey_row(Path(self.journey_root).read_text(encoding="utf-8"), jid)
            self._write_journey(text)
            self.open_journey(self.journey_root)
            self.statusBar().showMessage(f"Removed journey '{jid}'")
            return True
        except (J.JourneyError, OSError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't remove the journey"),
                                [fb.Problem(fb.ERROR, str(e))])
            return False

    # ---- grow a multi-campaign arc: add an FF9 region (refarc.append_region_to_arc) ----
    def _has_multi_arc(self) -> bool:
        """True iff the open manifest has a multi-campaign journey (``campaigns = [...]``) -- the gate for
        'Add region to arc' + 'Fill entry from forks'."""
        return self.manifest is not None and any(j.campaigns for j in self.manifest.journeys)

    def _pick_regions(self, *, title="Add region to arc", exclude=None):
        """Show the FF9 region catalog (``refarc``'s ``reference_arcs.toml``) as a checkable list; return the
        selected region KEYS in catalog order (``[]`` on cancel / none checked). Regions in ``exclude`` are shown
        disabled (default = the open arc's members, so 'Add region to arc' can't re-add; pass ``set()`` from the
        New-Journey picker where there's no target arc). The dialog half (headless core = :meth:`_apply_add_region`)."""
        from .. import refarc as RA
        try:
            arcset = RA.load_region_catalog()
        except Exception as e:                          # noqa: BLE001
            self._show_problems(fb.Verdict(fb.ERROR, "Region catalog"),
                                [fb.Problem(fb.ERROR, f"Couldn't load the FF9 region catalog: {e}")])
            return []
        existing = exclude if exclude is not None else {
            c for j in (self.manifest.journeys if self.manifest else []) for c in (j.campaigns or [])}
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        lay = QVBoxLayout(dlg)
        intro = QLabel(f"<b>{html.escape(arcset.title)}</b> — check the FF9 region(s) to add to the arc, in story "
                       "order. Each becomes its own forked campaign with a disjoint id band + flag window; the "
                       "boundary link is wired by 'Fill entry &amp; links from forks' after you fork it.")
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.TextFormat.RichText)
        intro.setProperty("role", "muted")
        lay.addWidget(intro)
        lst = widgets.region_catalog_list(arcset, exclude=existing, show_counts=True)
        lay.addWidget(lst)

        def _set_all(checked):
            state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            for i in range(lst.count()):
                it = lst.item(i)
                if it.flags() & Qt.ItemFlag.ItemIsEnabled:   # leave already-in-arc rows alone
                    it.setCheckState(state)
        selrow = QHBoxLayout()
        sel_all = QPushButton("Select all")
        sel_all.clicked.connect(lambda: _set_all(True))
        sel_none = QPushButton("Select none")
        sel_none.clicked.connect(lambda: _set_all(False))
        selrow.addWidget(sel_all)
        selrow.addWidget(sel_none)
        selrow.addStretch(1)
        lay.addLayout(selrow)

        bb = QDialogButtonBox()
        bb.addButton("Add selected", QDialogButtonBox.ButtonRole.AcceptRole)
        bb.addButton(QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        widgets.fit_dialog(dlg, ch=78, list_rows=14)   # the twin of importdoc's region catalog (measured
        #                                                385x409 there before TAILOR -- same list, same fix)
        return self._exec_and_free(dlg, lambda: [lst.item(i).data(Qt.ItemDataRole.UserRole)
                                                 for i in range(lst.count())
                                                 if lst.item(i).checkState() == Qt.CheckState.Checked]) or []

    def on_add_region_to_arc(self):
        """Add FF9 region(s) to the open multi-campaign arc -- the bottom-up faithful-recreation loop
        (fork-a-region, playtest, add the next). Opens the catalog -> :meth:`_apply_add_region`."""
        if not self._has_multi_arc() or not self.journey_root:
            return
        keys = self._pick_regions()
        if keys:
            self._apply_add_region(keys)

    def _apply_add_region(self, keys) -> bool:
        """Append the chosen region keys (in order) to the open arc's chain
        (:func:`ff9mapkit.refarc.append_region_to_arc` each), then write + re-open (re-lint + re-list). Notes go
        to the Output console; the re-open's journey lint owns Problems. Dialog-free core (headlessly testable).
        Returns True iff it changed the file."""
        if self.manifest is None or not self.journey_root:
            return False
        import tomllib
        from .. import refarc as RA
        try:
            bykey = {a.key: a for a in RA.load_region_catalog().arcs}
            orig = Path(self.journey_root).read_text(encoding="utf-8")
            text, added, log = orig, [], []
            for k in keys:
                arc = bykey.get(k)
                if arc is None:
                    log.append(f"unknown region {k!r} — skipped")
                    continue
                text, notes = RA.append_region_to_arc(text, arc)
                log.extend(n.text for n in notes)
                if any(n.level == "filled" for n in notes):
                    added.append(k)
            if text == orig:
                self._show_problems(fb.Verdict(fb.WARN, "Add region — nothing added"),
                                    [fb.Problem(fb.WARN, t) for t in log] or [fb.Problem(fb.WARN, "nothing to add")])
                return False
            tomllib.loads(text)                          # belt-and-suspenders: the result must still parse
            self._write_journey(text)
            self.output.appendPlainText("Add region to arc:\n  " + "\n  ".join(log))
            self.open_journey(self.journey_root)         # re-lint + re-list (now owns Problems)
            self.statusBar().showMessage(f"Added {len(added)} region(s): {', '.join(added)} — fork them "
                                         "(Fork panel), then 'Fill entry from forks'")
            return True
        except (ValueError, tomllib.TOMLDecodeError, OSError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't add the region"),
                                [fb.Problem(fb.ERROR, str(e))])
            return False

    def _needs_reconcile(self) -> bool:
        """True iff the open manifest has a multi-campaign journey still carrying STEP-2 placeholders
        (``ENTRY_MEMBER`` / ``BOUNDARY_MEMBER`` / ``ARRIVAL_MEMBER``) -- the signal to offer 'Fill entry &
        links from forks'. Cheap text check (no resolution)."""
        if self.manifest is None or not self.journey_root:
            return False
        if not any(j.campaigns for j in self.manifest.journeys):
            return False
        try:
            text = Path(self.journey_root).read_text(encoding="utf-8")
        except OSError:
            return False
        return any(ph in text for ph in ("ENTRY_MEMBER", "BOUNDARY_MEMBER", "ARRIVAL_MEMBER"))

    def on_reconcile_journey(self):
        """Fill the multi-campaign journey's ``entry`` + ``[[journey.link]]`` rows from the forked campaigns
        beside the manifest (STEP 2, automated). The button/palette entry to :meth:`_reconcile_journey`."""
        self._reconcile_journey()

    def _reconcile_journey(self) -> bool:
        """STEP 2: replace the reference-arc scaffold's ``ENTRY_MEMBER`` + commented ``[[journey.link]]``
        templates with the REAL member names of the campaigns forked beside the manifest
        (:func:`ff9mapkit.refarc.reconcile_arc_journey`). Writes + re-opens (the journey lint then shows the
        now-resolved state -- clean, or a precise 'fill this boundary' error for any seam it couldn't auto-find).
        Dialog-free core (headlessly testable); returns True iff it wrote a change."""
        if self.manifest is None or not self.journey_root:
            return False
        import tomllib
        from .. import refarc as RA, journey as J
        try:
            text = Path(self.journey_root).read_text(encoding="utf-8")
            new_text, notes = RA.reconcile_arc_journey(text, self.manifest.root)
            filled = [n.text for n in notes if n.level == "filled"]
            verify = [n.text for n in notes if n.level == "verify"]
            if new_text == text:                       # nothing filled -> show why (no re-open, so Problems is ours)
                self._show_problems(
                    fb.Verdict(fb.WARN if (verify or not filled) else fb.OK, "Reconcile — nothing to fill"),
                    [fb.Problem(fb.WARN, n.text) for n in notes] or [fb.Problem(fb.WARN, "nothing to reconcile")])
                return False
            tomllib.loads(new_text)                    # belt-and-suspenders: the result must still parse
            self._write_journey(new_text)
            self.open_journey(self.journey_root)       # re-lint + re-list -- the lint now owns Problems (cleaner)
            tail = f" — {len(verify)} note(s) to review (see the Output console + any inline # VERIFY/# FILL)" if verify else ""
            self.statusBar().showMessage(f"Filled entry & links from the forked campaigns{tail}")
            return True
        except (ValueError, J.JourneyError, tomllib.TOMLDecodeError, OSError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't reconcile the journey"),
                                [fb.Problem(fb.ERROR, str(e))])
            return False

    def on_open_campaign(self):
        f, _ = QFileDialog.getOpenFileName(self, "Open campaign.toml", "",
                                           "Campaign (campaign.toml);;TOML (*.toml);;All files (*)")
        if f:
            self.open_campaign(Path(f))

    def on_open_field(self):
        # default to ALL .toml (the old "*.field.toml" default HID a plainly-named field.toml -> "nothing happened")
        f, _ = QFileDialog.getOpenFileName(self, "Open a field.toml", "",
                                           "Field / TOML (*.toml);;Field only (*.field.toml);;All files (*)")
        if f:
            self.open_field(Path(f))

    def _close_project(self):
        """The escape hatch: close whatever is open (journey / campaign / loose field) and return to the empty
        Workspace, from ANY tab. Prompts for unsaved edits first. This is the visible 'way out' -- previously
        the only exit was Open Field (which silently no-ops if its file dialog is cancelled)."""
        if not self._maybe_prompt_unsaved():
            return
        self.plan = self.campaign_path = self.journey_name = None
        self.manifest = self.journey_root = self._journey_label_path = self._loose = None
        self._loose_parent = (None, None, None)
        self.member_paths = {}
        self._docs = {}
        self._clean = {}
        self._touched = set()
        self._drift_reset()        # a different project -> a different 'last deploy'
        self._logic_maps = {}                      # member names recur across projects (same-FBG forks)
        self._reset_history()
        self.tree.clear()
        self._member_items = {}
        self._root_items = []
        self._clear_doc()
        self._floor_cache = {}                     # member names recur across projects, floors do not
        self._cam_cache = {}                       # ...and neither do cameras
        self._sync_sketch(None, None, None)        # the closed field's room map must not stay clickable
        for tab in (getattr(self, "cutscene_doc", None), getattr(self, "behavior_doc", None)):
            if tab is not None:                    # nothing re-feeds them on Close: without this
                tab.show_none()                    # they kept the closed field, its warm walkmesh,
        #                                            and its verdict for the next same-named member
        if getattr(self, "editor_room", None) is not None:
            self.editor_room.show_none()           # the Editor's room too: it sits ON the Editor page,
            self.editor_room.hide()                # so the closed field's art stayed up beside nothing
            self.room_map.set_room([])             # ...and its map (a click on a mark would select
            #                                        a row of a field that is gone)
        self.map.clear()
        self._content_crumbs = []
        self._content_chip = None
        self.crumb.set([])
        self.crumb.set_chip("")
        self.act_check.setEnabled(False)
        self.story_state.set_flag_names({})        # no project -> drop the authored-flag labels
        self.tabs.setCurrentWidget(self._welcome_tab)
        # EXPLICITLY, not via the tab switch: setCurrentWidget on the ALREADY-current tab emits no
        # currentChanged (Qt early-returns), so Close clicked while ON Home left the hero saying
        # "Currently editing", the lede offering "Continue <closed project>", and the goes-away law
        # unevaluated until the user left Home and came back. Found by the round-8 adversarial review.
        self._refresh_home_status()
        self._refresh_deploy_btn()                 # Build & Deploy stays aimed (existing behavior); the
        self.statusBar().showMessage("Closed — open a journey, campaign, or field to begin.")   # tooltip re-names it

    # ---- create new (field / campaign / member) ----
    def _default_new_dest(self) -> str:
        """The folder the New pickers start in (the last one chosen, else the repo root)."""
        return getattr(self, "_last_new_dir", None) or str(REPO)

    def _pick_dir(self, line_edit, caption):
        d = QFileDialog.getExistingDirectory(self, caption, line_edit.text().strip() or self._default_new_dest())
        if d:
            line_edit.setText(d)
            self._last_new_dir = d

    def _dir_row(self, line_edit, caption):
        """A folder QLineEdit + a Browse… button, as one row widget (for the New dialogs).
        The caption doubles as the pair's accessible name -- without it the edit is nameless and
        every Browse… in a dialog is indistinguishable (to a screen reader and to the docs'
        UI-inventory harvest alike)."""
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        line_edit.setAccessibleName(caption)
        h.addWidget(line_edit, 1)
        b = QPushButton("Browse…")
        b.setAccessibleName(caption)
        b.clicked.connect(lambda _=False: self._pick_dir(line_edit, caption))
        h.addWidget(b)
        return row

    @staticmethod
    def _ok_cancel(dlg, check=None, *, clear_on=()):
        """OK / Cancel for a small dialog. Returns the button box.

        With ``check`` it is a VALIDATING pair (audit N1) and returns a widget holding an error notice
        above the buttons: OK runs ``check()`` first, which answers None (the values are good -- accept)
        or ``(box, message)``. A refusal keeps the dialog OPEN with every value still typed, shows the
        message, and puts the cursor in ``box`` (None = no single box to blame). Enter in a box presses
        OK, so it takes the same road.

        The dialog GROWS to give the message every line it wraps to (``widgets.grow_to_fit``): it was
        sized before any message existed, and a long refusal was cut to one line with OK squeezed. The
        message goes away once it is stale -- when the box it blamed is edited, or when any signal in
        ``clear_on`` fires (New Journey's kind radios: a kind can hide the very box it names). OK
        re-checks either way."""
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.rejected.connect(dlg.reject)
        if check is None:
            bb.accepted.connect(dlg.accept)
            return bb
        problem = widgets.notice("", kind="error")
        problem.hide()
        watched = []                                   # the boxes whose edits already clear the notice

        def _clear(*_):
            problem.hide()

        for signal in clear_on:
            signal.connect(_clear)

        def _ok():
            bad = check()
            if bad is None:
                problem.hide()
                dlg.accept()
                return
            box, message = bad
            problem.setText(message)
            problem.setAccessibleName(message)
            problem.show()
            widgets.grow_to_fit(dlg, changed=problem)
            if box is not None and hasattr(box, "textChanged") and not any(b is box for b in watched):
                watched.append(box)
                box.textChanged.connect(_clear)
            if box is not None:
                box.setFocus(Qt.FocusReason.OtherFocusReason)
                if isinstance(box, QLineEdit):
                    box.selectAll()                # typing replaces the bad value
                p = box.parentWidget()             # a scrolling body (New Journey on a short screen):
                while p is not None and p is not dlg:   # setFocus alone never scrolls -- bring the box
                    if isinstance(p, QScrollArea):      # the author must fix into view
                        p.ensureWidgetVisible(box)
                        break
                    p = p.parentWidget()

        bb.accepted.connect(_ok)
        holder = QWidget()
        v = QVBoxLayout(holder)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(problem)
        v.addWidget(bb)
        return holder

    @staticmethod
    def _input_check(plan, boxes, out):
        """The ``check`` for :meth:`_ok_cancel`: run ``plan()`` (a New planner over the dialog's boxes),
        keep its parsed values in ``out`` for the create step, and turn a refusal into ``(box, message)``
        -- the box looked up from the planner's KEY in ``boxes``."""
        def check():
            out.clear()
            try:
                out.update(plan())
            except _BadInput as e:
                return boxes.get(e.box), str(e)
            except ValueError as e:                # a planner refusal with no box to blame
                return None, str(e)
            return None
        return check

    def _run_dialog(self, dlg) -> bool:
        """Run a dialog modally; True when it was accepted. The ONE seam the window's dialogs exec through
        (:meth:`_exec_and_free` runs it, then frees the dialog), so a test drives the real dialog (types,
        presses OK, reads what it says) on the instance -- never by patching a Qt class's exec."""
        return dlg.exec() == QDialog.DialogCode.Accepted

    def _plan_new_field(self, name, dest, *, field_id=None, area=11, pitch=48.0, title=None) -> dict:
        """Every New Field value checked and parsed -- the kwargs :meth:`_new_field` creates from -- or
        :class:`_BadInput` naming the box at fault. The dialog runs this on OK and stays open on a refusal;
        :meth:`_new_field` runs it again, so the two can never disagree. ``field_id`` blank = auto."""
        import math
        from .. import pack
        name = _new_folder_name(name, box="name", what="Name")
        dest = _dest_folder(dest, box="dest", what="Destination")
        if field_id is not None and str(field_id).strip():
            field_id = _custom_id_box(field_id, box="field_id", what="Field id")
        else:
            field_id = None
        area = _whole_number(area, box="area", what="Area", lo=10, default=11,
                             range_why=" Single-digit areas black-screen the game.")
        s = "" if pitch is None else str(pitch).strip()
        try:
            pitch = float(s) if s else 48.0
        except ValueError:
            raise _BadInput("pitch", f"Camera pitch must be a number of degrees, and {s!r} is not one.") from None
        if not math.isfinite(pitch):
            raise _BadInput("pitch", f"Camera pitch must be a number of degrees, and {s!r} is not one.")
        try:
            pack.scaffold_frame(pitch)
        except ValueError:
            raise _BadInput("pitch", f"Camera pitch {pitch:g} cannot see the new room's floor: the camera has "
                                     "to tilt down at it. Try about 48 degrees.") from None
        room = dest / name
        if room.exists() and not room.is_dir():
            # the room's FOLDER is the name, and a file already holds it: pack.new_project's mkdir then
            # failed after the dialog closed, with raw OS text ("[WinError 183] Cannot create a file when
            # that file already exists") and every typed value gone (GUI audit)
            raise _BadInput("name", f"{room.name!r} in {dest} is a file, so the room's folder cannot be "
                                    "made there. Pick another name, or another destination.")
        fpath = room / f"{name.lower()}.field.toml"
        if fpath.exists():
            raise _BadInput("name", f"{fpath.name} already exists in {fpath.parent}. Pick another name, or "
                                    "another destination.")
        return {"name": name, "dest": dest, "field_id": field_id, "area": area, "pitch": pitch,
                "title": (title or None)}

    def _new_field(self, name, dest, *, field_id=None, area=11, pitch=48.0, title=None):
        """Scaffold a standalone field project (``pack.new_project`` -- placeholder art, walkable) and open
        it. Returns the new field.toml path. Raises ValueError (a :class:`_BadInput`) on a value it cannot
        use -- a bad name, an existing project -- checked by :meth:`_plan_new_field`."""
        from .. import pack
        p = self._plan_new_field(name, dest, field_id=field_id, area=area, pitch=pitch, title=title)
        name, dest = p["name"], p["dest"]
        fpath = dest / name / f"{name.lower()}.field.toml"
        pack.new_project(name, dest, field_id=p["field_id"], area=p["area"], pitch=p["pitch"],
                         title=p["title"])
        self._last_new_dir = str(dest)
        self.open_field(fpath)
        return fpath

    def on_new_field(self):
        """New Field… dialog -> scaffold + open a standalone field.toml. The values are checked BEFORE it
        closes (:meth:`_plan_new_field`): a typo keeps the dialog open on the box at fault."""
        dlg = QDialog(self)
        dlg.setWindowTitle("New field")
        form, outer = widgets.scrolling_form(dlg)      # the refusal + OK / Cancel stay whole on a short screen
        name = QLineEdit()
        name.setPlaceholderText("MY_ROOM")
        dest = QLineEdit(self._default_new_dest())
        area = QLineEdit("11")
        pitch = QLineEdit("48")
        form.addRow("Name", name)
        form.addRow("Destination", self._dir_row(dest, "Choose where to scaffold the field"))
        fid = widgets.id_field(form, "Field id")
        form.addRow("Area (≥10)", area)
        form.addRow("Camera pitch", pitch)
        form.addRow(widgets.caption("Downward camera tilt in degrees (0 = level; ~48 is typical). "
                                    "Leave as-is if unsure."))
        note = QLabel("A new walkable room with PLACEHOLDER art is created under "
                      "<dest>/<NAME>/ and opened. Repaint the layers + author it here.")
        note.setProperty("role", "muted")
        note.setWordWrap(True)
        form.addRow(note)
        plan = {}
        outer.addWidget(self._ok_cancel(dlg, self._input_check(
            lambda: self._plan_new_field(name.text(), dest.text().strip() or self._default_new_dest(),
                                         field_id=fid.text(), area=area.text(), pitch=pitch.text()),
            {"name": name, "dest": dest, "field_id": fid, "area": area, "pitch": pitch}, plan)))
        widgets.fit_dialog(dlg, ch=84)                 # a Destination PATH must show as a path, not 15 chars
        if not self._exec_and_free(dlg):               # `plan` is filled on OK, before it closes
            return
        try:
            self._new_field(**plan)
        except (ValueError, OSError) as e:             # the disk refused (the values were checked on OK)
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't create the field"),
                                [fb.Problem(fb.ERROR, str(e))])

    def _plan_new_campaign(self, name, dest, *, mod_folder="FF9CustomMap", id_base=4000) -> dict:
        """Every New Campaign value checked and parsed -- the kwargs :meth:`_new_campaign` creates from --
        or :class:`_BadInput` naming the box at fault (the dialog stays open on it)."""
        name = "" if name is None else str(name).strip()
        if not name:
            raise _BadInput("name", "Name is empty. Type a name for the campaign.")
        dest = _dest_folder(dest, box="dest", what="Folder")
        id_base = _custom_id_box(id_base, box="id_base", what="First field id")   # the one shared band voice
        if (dest / "campaign.toml").exists():
            raise _BadInput("dest", f"A campaign.toml already exists in {dest}. Choose an empty folder.")
        mod_folder = "" if mod_folder is None else str(mod_folder).strip()
        return {"name": name, "dest": dest, "mod_folder": mod_folder or "FF9CustomMap", "id_base": id_base}

    def _new_campaign(self, name, dest, *, mod_folder="FF9CustomMap", id_base=4000):
        """Create an EMPTY campaign (``campaign.new_campaign``) and open it. Add rooms afterward from the
        campaign root. Returns the campaign.toml path. Raises ValueError / CampaignError on bad input."""
        p = self._plan_new_campaign(name, dest, mod_folder=mod_folder, id_base=id_base)
        dest = p["dest"]
        cpath = dest / "campaign.toml"
        C.new_campaign(p["name"], p["mod_folder"], dest, id_base=p["id_base"])
        self._last_new_dir = str(dest)
        self.open_campaign(cpath)
        return cpath

    def on_new_campaign(self):
        """New Campaign… dialog -> create + open an empty campaign.toml. The values are checked BEFORE it
        closes (:meth:`_plan_new_campaign`): a typo keeps the dialog open on the box at fault."""
        mod_folder, _fid = jobs.detect_deploy_target(REPO)
        dlg = QDialog(self)
        dlg.setWindowTitle("New campaign")
        form, outer = widgets.scrolling_form(dlg)      # the refusal + OK / Cancel stay whole on a short screen
        name = QLineEdit()
        name.setPlaceholderText("My Campaign")
        dest = QLineEdit(self._default_new_dest())
        mod = QLineEdit(mod_folder or "FF9CustomMap")
        form.addRow("Name", name)
        form.addRow("Folder", self._dir_row(dest, "Choose the campaign folder (campaign.toml goes here)"))
        form.addRow("Mod folder", mod)
        mod.setToolTip("The Memoria mod folder this campaign deploys into — leave as FF9CustomMap unless "
                       "you keep separate mod stacks.")
        # the one band lesson, same as New Field / New Journey / Import (this box was the lone holdout)
        idb = widgets.id_field(form, "First field id", value="4000", placeholder="")
        note = QLabel("An empty campaign.toml is created here and opened. Right-click the campaign in the "
                      "tree (or its root) to <b>Add field…</b>.")
        note.setProperty("role", "muted")
        note.setWordWrap(True)
        form.addRow(note)
        plan = {}
        outer.addWidget(self._ok_cancel(dlg, self._input_check(
            lambda: self._plan_new_campaign(name.text(), dest.text().strip() or self._default_new_dest(),
                                            mod_folder=mod.text(),
                                            id_base=idb.text().strip() or 4000),   # blank = the 4000 default
            {"name": name, "dest": dest, "id_base": idb}, plan)))
        widgets.fit_dialog(dlg, ch=84)                 # the Folder PATH is the point of this form
        if not self._exec_and_free(dlg):               # `plan` is filled on OK, before it closes
            return
        try:
            self._new_campaign(**plan)
        except (ValueError, C.CampaignError, OSError) as e:    # the disk refused (values checked on OK)
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't create the campaign"),
                                [fb.Problem(fb.ERROR, str(e))])

    @staticmethod
    def _all_catalog_regions(campaigns) -> bool:
        """True iff every name in ``campaigns`` is a known FF9 region key (``refarc``'s ``reference_arcs.toml``)
        -- the signal that a Multi journey should render the FAITHFUL fork playbook, not the typed-folder
        placeholder template. False (caught) if the catalog can't load."""
        try:
            from .. import refarc as RA
            keys = {a.key for a in RA.load_region_catalog().arcs}
            return bool(campaigns) and all(c in keys for c in campaigns)
        except Exception:                               # noqa: BLE001 -- no catalog -> fall back to the template
            return False

    def _plan_new_journey(self, name, dest, *, kind="bare", hub_id=4600, borrow_bg="N11_HUT", jid="intro",
                          jname="Intro", entry=4100, scenario=None, campaigns=None) -> dict:
        """Every New Journey value checked and parsed -- the kwargs :meth:`_new_journey` writes from -- or
        :class:`_BadInput` naming the box at fault (the dialog stays open on it). Only the boxes the
        chosen ``kind`` shows are checked: a Bare entry id means nothing to a World Hub."""
        from .. import journey as J
        name = "" if name is None else str(name).strip()
        if not name:
            raise _BadInput("name", "Hub name is empty. Type a name for the hub, such as My Hub.")
        dest = _dest_folder(dest, box="dest", what="Folder")
        hub_id = _custom_id_box(hub_id, box="hub_id", what="Hub field id")
        if kind in ("bare", "multi"):
            jid = "" if jid is None else str(jid).strip()
            if jid and not J._SLUG_RE.match(jid):
                raise _BadInput("jid", f"First journey id {jid!r} can only hold letters, digits and "
                                       "underscores (it is the hub menu's key for this journey).")
        if kind == "bare":
            entry = _custom_id_box(entry, box="entry", what="Entry field id")
            if scenario is not None and str(scenario).strip():
                scenario = _whole_number(scenario, box="scenario", what="Scenario", lo=0, hi=J.SCENARIO_MAX)
            else:
                scenario = None
        if (dest / "journeys.toml").exists():
            raise _BadInput("dest", f"A journeys.toml already exists in {dest}. Choose another folder.")
        return {"name": name, "dest": dest, "kind": kind, "hub_id": hub_id, "borrow_bg": borrow_bg,
                "jid": jid, "jname": jname, "entry": entry, "scenario": scenario, "campaigns": campaigns}

    def _new_journey(self, name, dest, *, kind="bare", hub_id=4600, borrow_bg="N11_HUT", jid="intro",
                     jname="Intro", entry=4100, scenario=None, campaigns=None):
        """Write a journeys.toml from the New-Journey choices + open it. ``kind='bare'`` = a complete file;
        ``kind='multi'`` = hub + first journey filled in, links/seed left to fill; ``kind='refarc'`` = the FF9
        reference-arc scaffold (the disc-1 story spine as a chained journey + the per-arc import-chain fork
        playbook, via `refarc`). Returns the path. Raises ValueError (a :class:`_BadInput`) on a value it
        cannot use -- an empty name, a bad id, an existing manifest -- checked by :meth:`_plan_new_journey`."""
        p = self._plan_new_journey(name, dest, kind=kind, hub_id=hub_id, borrow_bg=borrow_bg, jid=jid,
                                   jname=jname, entry=entry, scenario=scenario, campaigns=campaigns)
        name, dest, hub_id, entry, scenario = p["name"], p["dest"], p["hub_id"], p["entry"], p["scenario"]
        jpath = dest / "journeys.toml"
        dest.mkdir(parents=True, exist_ok=True)
        if kind == "refarc":
            from .. import refarc as RA
            # the generic N11_HUT placeholder OR the Mognet bg -> use refarc's full Mognet-Central default
            # (borrow_bg + area + borrow_field, so `deploy_journey --apply` auto-extracts the camera); a truly
            # custom borrow_bg is passed through (just the bg + a commented borrow_field hint).
            bg = (borrow_bg or "").strip()
            use = None if bg in ("", "N11_HUT", RA.HUB_BORROW_BG) else bg
            text = RA.render_arc_journey_toml(RA.load_reference_arcs(), hub_name=name, hub_id=hub_id, borrow_bg=use)
        elif kind == "hub":
            from .. import journey as J, refarc as RA
            bg = (borrow_bg or "").strip()                 # same Mognet-Central default as the reference-arc hub
            use = None if bg in ("", "N11_HUT", RA.HUB_BORROW_BG) else bg
            text = J.render_selector_hub_toml(hub_name=name, hub_id=hub_id, borrow_bg=use)
        elif kind == "multi" and campaigns and self._all_catalog_regions(campaigns):
            # the campaign names are all FF9 catalog regions -> render the FAITHFUL multi-campaign arc (the fork
            # PLAYBOOK + entry/link templates), so the Fork panel can fork each and reconcile wires the seams.
            from .. import refarc as RA
            bykey = {a.key: a for a in RA.load_region_catalog().arcs}
            picked = RA.ReferenceArcSet(title=(jname or "FF9 region arc"), arcs=[bykey[c] for c in campaigns])
            bg = (borrow_bg or "").strip()
            use = None if bg in ("", "N11_HUT", RA.HUB_BORROW_BG) else bg
            text = RA.render_arc_journey_toml(picked, hub_name=name, hub_id=hub_id,
                                              journey_id=(jid or "ff9_arc"), journey_name=(jname or None), borrow_bg=use)
        else:
            text = _render_journey_toml(hub_name=name, hub_id=hub_id, borrow_bg=borrow_bg or "N11_HUT",
                                        jid=jid or "intro", jname=jname or "Intro", kind=kind,
                                        entry=entry, scenario=scenario, campaigns=campaigns)
        jpath.write_text(text, encoding="utf-8", newline="\n")
        self._last_new_dir = str(dest)
        self.open_journey(jpath)
        return jpath

    def _fork_ff9_regions(self):
        """Open the FF9 region catalog on the Import tab — pick real FF9 areas to fork as campaigns (one, or
        several composed into one). The region-fork home (the old New-Journey 'FF9 reference arc' moved here)."""
        self.tabs.setCurrentWidget(self.import_field)
        self.import_field.open_region_catalog()

    def on_new_journey(self):
        """New Journey… dialog: pick Bare / Multi-campaign / World Hub + the hub / first-journey values,
        so the generated journeys.toml has REAL values (not placeholders) and the dialog itself shows what a
        journey IS.

        ONE form, one label column (audit N2). The kind-specific boxes used to live in nested forms on a
        stacked page, each with its own label column, so "Entry field id" sat at a different x than every
        box above it; and the regions hint rode inside the Type row of a plain QFormLayout, whose stale
        height cache cut its second line off. Every row is now a row of this ONE ``widgets.FormLayout``,
        and the kind shows or hides its own rows (``setRowVisible``). The form scrolls in a
        ``widgets.ScrollBody`` so a short screen keeps OK / Cancel on it, and the values are checked
        BEFORE the dialog closes (:meth:`_plan_new_journey`, audit N1)."""
        dlg = QDialog(self)
        dlg.setWindowTitle("New journey")
        form, outer = widgets.scrolling_form(dlg)
        body = form.parentWidget()
        bare_rb = QRadioButton("Bare — the hub warps straight to ONE field")
        multi_rb = QRadioButton("Multi-campaign arc — chain forked campaigns")
        hub_rb = QRadioButton("World Hub — a menu that lists installed journeys, pick one at New Game")
        bare_rb.setChecked(True)
        grp = QButtonGroup(dlg)
        grp.addButton(bare_rb)
        grp.addButton(multi_rb)
        grp.addButton(hub_rb)
        trow = QWidget()
        tl = QVBoxLayout(trow)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(bare_rb)
        tl.addWidget(multi_rb)
        tl.addWidget(hub_rb)
        form.addRow("Type", trow)
        # The wrapped labels here are Prose, not bare QLabels: a bare wrapped QLabel's sizeHint is a guess
        # (~195px wide, 5 lines tall for this hint) that the form takes as the row's PREFERRED height, so
        # the row came out 95px for 38px of text and the gap read as a missing line. Prose hints the height
        # its own measure needs, and holds the text to a readable line.
        regions_hint = widgets.prose("Forking FF9 areas as campaigns moved to <b>Import → Browse FF9 "
                                     "regions…</b> (or Ctrl-K → “Fork FF9 regions”) — a region catalog, "
                                     "not a journey.")
        regions_hint.setTextFormat(Qt.TextFormat.RichText)
        regions_hint.setProperty("role", "muted")
        form.addRow("", regions_hint)                 # its OWN row: the form gives it every wrapped line
        name = QLineEdit()
        name.setPlaceholderText("My Hub")
        dest = QLineEdit(self._default_new_dest())
        borrow = QLineEdit("N11_HUT")
        jid = QLineEdit("intro")
        jname = QLineEdit("Intro")
        form.addRow("Hub name", name)
        form.addRow("Folder", self._dir_row(dest, "Choose a folder for the journeys.toml"))
        hub_id = widgets.id_field(form, "Hub field id", value="4600")
        form.addRow("Hub art (borrow a real field)", borrow)
        r0 = form.rowCount()
        form.addRow("First journey id", jid)
        form.addRow("First journey name", jname)
        journey_rows = range(r0, form.rowCount())     # a World Hub has no first journey: hidden there
        scenario = QLineEdit()
        scenario.setPlaceholderText("optional story beat")
        campaigns = QLineEdit()
        campaigns.setPlaceholderText("dali, dali_outside   (folders you've forked)")
        r0 = form.rowCount()
        entry = widgets.id_field(form, "Entry field id", value="4100")
        form.addRow("Scenario", scenario)
        form.addRow(widgets.caption("Leave blank unless a fork/report gave you a beat number."))
        bare_rows = range(r0, form.rowCount())
        r0 = form.rowCount()
        form.addRow("Campaign folders", campaigns)
        pick_regions = QPushButton("Pick FF9 regions…")
        pick_regions.setToolTip("Choose real FF9 regions from the catalog — they fill the folders above AND make "
                                "this a faithful arc with a fork playbook (each region forks into its own band).")
        pick_regions.clicked.connect(
            lambda: campaigns.setText(", ".join(self._pick_regions(title="Pick FF9 regions", exclude=set()))
                                      or campaigns.text()))
        form.addRow("", pick_regions)
        multi_rows = range(r0, form.rowCount())
        hub_blurb = widgets.prose("Creates an empty World Hub (just the <code>[hub]</code> menu field). After it "
                                  "opens, use <b>Add journey…</b> to add one menu row per installed slice — each "
                                  "row warps into a field you've already forked &amp; deployed.")
        hub_blurb.setTextFormat(Qt.TextFormat.RichText)
        r0 = form.rowCount()
        form.addRow(hub_blurb)
        hub_rows = range(r0, form.rowCount())
        note = widgets.prose("")
        note.setTextFormat(Qt.TextFormat.RichText)
        note.setProperty("role", "muted")
        form.addRow(note)

        def _values():
            kind = "bare" if bare_rb.isChecked() else "multi" if multi_rb.isChecked() else "hub"
            return dict(
                name=name.text().strip() or {"hub": "World Hub"}.get(kind, ""),
                dest=dest.text().strip() or self._default_new_dest(), kind=kind,
                hub_id=hub_id.text().strip() or 4600, borrow_bg=borrow.text().strip() or "N11_HUT",
                jid=jid.text().strip() or "intro", jname=jname.text().strip() or "Intro",
                entry=entry.text().strip() or 4100,
                scenario=scenario.text() if kind == "bare" else None,
                campaigns=[c.strip() for c in campaigns.text().split(",") if c.strip()] if kind == "multi" else None)

        plan = {}
        outer.addWidget(self._ok_cancel(dlg, self._input_check(
            lambda: self._plan_new_journey(**_values()),
            {"name": name, "dest": dest, "hub_id": hub_id, "jid": jid, "entry": entry, "scenario": scenario},
            plan), clear_on=(bare_rb.toggled, multi_rb.toggled, hub_rb.toggled)))   # a kind hides boxes

        from .. import refarc as _RA
        _NOTES = {
            0: "A <b>complete</b>, ready-to-build journeys.toml — the hub menu warps straight to your entry field.",
            1: "A faithful multi-campaign arc (New Game plays straight through). <b>Pick FF9 regions…</b> for the "
               "fork playbook (each region forks into its own id band; <b>Add region to arc…</b> grows it later), "
               "or type folders you forked yourself. Fork the campaigns, then 'Fill entry &amp; links from forks'.",
            2: "A journey SELECTOR: New Game lands on the hub and you pick which installed journey to play. "
               "Creates the empty hub; add a menu row per slice with <b>Add journey…</b> afterward. The hub "
               "defaults to <b>Mognet Central</b> (the journey nexus).",
        }
        def _toggle():
            rbs = [bare_rb, multi_rb, hub_rb]
            idx = next((i for i, rb in enumerate(rbs) if rb.isChecked()), 0)
            for rows, shown in ((bare_rows, idx == 0), (multi_rows, idx == 1), (hub_rows, idx == 2),
                                (journey_rows, idx != 2)):
                for r in rows:
                    form.setRowVisible(r, shown)
            # swap the borrow-art default to match the kind (the World-Hub field defaults to Mognet Central,
            # FF9's journey nexus) WITHOUT clobbering a value the user actually typed.
            cur = borrow.text().strip()
            if idx == 2 and cur in ("", "N11_HUT"):
                borrow.setText(_RA.HUB_BORROW_BG)
            elif idx != 2 and cur in ("", _RA.HUB_BORROW_BG):
                borrow.setText("N11_HUT")
            note.setText(_NOTES[idx])
            # the dialog was sized for the kind it opened on; a taller kind (Multi) grows it while the
            # screen has room, so its rows show unscrolled -- past that the body scrolls
            widgets.grow_to_fit(dlg, changed=body)
        for rb in (bare_rb, multi_rb, hub_rb):
            rb.toggled.connect(_toggle)
        _toggle()
        widgets.fit_dialog(dlg, ch=96)                 # radios already push ~680 at 100%; this floor is for the dial
        if not self._exec_and_free(dlg):               # `plan` is filled on OK, before it closes
            return
        try:
            self._new_journey(**plan)
        except (ValueError, OSError) as e:             # the disk refused (the values were checked on OK)
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't create the journey"),
                                [fb.Problem(fb.ERROR, str(e))])

    def _add_field_to_campaign(self, name, *, source=None):
        """Append a member to the OPEN campaign (``campaign.add_field``): a blank walkable room (offline) or
        -- with ``source`` (a real field id/name) -- a fork (needs the game). Re-renders the tree + Map and
        selects the new member. Returns the new Member (or None if no campaign is open)."""
        if self.plan is None or self.campaign_path is None:
            return None
        member = C.add_field(self.plan, self.campaign_path.parent, name=name, source=source, game=None)
        self.member_paths = {m.name: (self.campaign_path.parent / m.toml_rel).resolve()
                             for m in self.plan.members}
        self._populate()
        g = C.campaign_graph(self.plan)
        self.map.render(g, g.entry or (self.plan.members[0].name if self.plan.members else None))
        self._prefetch_thumbs()                    # the NEW member's art: without this its card kept the
        self._select_member(member.name)           # placeholder band until the campaign was reopened
        msg = f"Added {member.name} (id {member.new_id}) to {self.plan.name}"
        if self._behavior_target() != member.name:   # the switch to it was refused: keep the reason,
            why = (self.statusBar().currentMessage() if self._cutscene_unsaved() is not None   # not
                   else "the open form has a value that is not valid (see Problems).")         # erase it
            msg += f", but it is not open yet. {why}"
        self.statusBar().showMessage(msg)
        return member

    def _edit_shared_flags(self, title, flags, *, floor=None, reserved=frozenset()):
        """A small modal editor for a SHARED [[flag]] table (name + safe-band index) -- rows + Add/Remove.
        Returns the edited list of ``{name, index}`` (strings; the backend validates) on OK, else None. Used
        for BOTH the campaign-level and journey-level shared-flag editors. ``floor`` (default FIRST_SAFE_FLAG)
        + ``reserved`` (indices used by OTHER tiers / windows) drive the AUTO index a new row gets -- the next
        free value at/above ``floor`` not already used here or reserved -- so two new flags can't default to the
        SAME bit (the cross-tier-collision footgun)."""
        from PySide6.QtWidgets import (QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView)
        from .. import flags as _flags
        floor = int(floor) if floor is not None else _flags.FIRST_SAFE_FLAG
        reserved = set(reserved)
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        lay = QVBoxLayout(dlg)
        note = QLabel(f"Named story flags shared across fields. The bit is GLOBAL (one gEventGlobal save "
                      f"array) — the name just lets every field gate by it. A new flag auto-picks the next free "
                      f"index at/above {floor} (clear of the other tiers + the auto-flag windows); safe band "
                      f"[{_flags.FIRST_SAFE_FLAG}, {_flags.SAFE_CUSTOM_END}).")
        note.setWordWrap(True)
        note.setProperty("role", "muted")
        lay.addWidget(note)
        tbl = QTableWidget(0, 2)
        tbl.setHorizontalHeaderLabels(["Name", "Index"])
        tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        def _used_indices():
            out = set()
            for r in range(tbl.rowCount()):
                t = tbl.item(r, 1)
                if t and t.text().strip().lstrip("-").isdigit():
                    out.add(int(t.text().strip()))
            return out

        def add_row(name="", index=None):
            if index is None:                            # a NEW flag: smallest free index >= floor, not reused
                taken = _used_indices() | reserved
                index = floor
                while index in taken:
                    index += 1
            r = tbl.rowCount()
            tbl.insertRow(r)
            tbl.setItem(r, 0, QTableWidgetItem(str(name)))
            tbl.setItem(r, 1, QTableWidgetItem(str(index)))

        for f in (flags or []):
            add_row(f.get("name", ""), f.get("index", floor))
        lay.addWidget(tbl)
        btns = QHBoxLayout()
        addb = QPushButton("Add flag")
        addb.setIcon(icons.icon("plus", self.pal["text"], 14))
        addb.clicked.connect(lambda: add_row())
        rmb = QPushButton("Remove")
        rmb.setIcon(icons.icon("minus", self.pal["text"], 14))
        rmb.setToolTip("Remove the selected flag row.")
        rmb.setEnabled(tbl.currentRow() >= 0)            # nothing selected -> nothing to remove (don't no-op silently)
        rmb.clicked.connect(lambda: tbl.removeRow(tbl.currentRow()) if tbl.currentRow() >= 0 else None)
        tbl.itemSelectionChanged.connect(lambda: rmb.setEnabled(tbl.currentRow() >= 0))
        btns.addWidget(addb)
        btns.addWidget(rmb)
        btns.addStretch(1)
        lay.addLayout(btns)
        lay.addWidget(self._ok_cancel(dlg))
        # ~10 visible rows of the table, measured in ITS font (fit_dialog sizes lists, not tables).
        tbl.ensurePolished()
        tbl.setMinimumHeight(round(QFontMetricsF(tbl.font()).height() * 1.9 * 10))
        widgets.fit_dialog(dlg, ch=76)

        def _rows():
            out = []
            for r in range(tbl.rowCount()):
                nm = (tbl.item(r, 0).text() if tbl.item(r, 0) else "").strip()
                ix = (tbl.item(r, 1).text() if tbl.item(r, 1) else "").strip()
                if nm or ix:
                    out.append({"name": nm, "index": ix})
            return out
        return self._exec_and_free(dlg, _rows)

    def on_campaign_shared_flags(self):
        """Campaign root -> edit the SHARED [[flag]] table in campaign.toml (cross-field named flags every
        member gates by name). New flags auto-pick an index ABOVE the member auto-flag blocks + clear of any
        open journey's global flags; a collision is blocked before save. Saved via campaign.set_shared_flags.
        A campaign.toml that cannot be written (a bundled example) is said BEFORE the flags editor opens --
        as the journey tier does: the editor is its own modal, and a refusal after it closed threw away
        every flag just typed. The write re-asks, so a file that became protected meanwhile is refused."""
        if self.plan is None or self.campaign_path is None:
            return
        words = self._protected_campaign_words()
        if words:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't edit shared flags"), [fb.Problem(fb.ERROR, words)])
            return
        K = getattr(self.plan, "flags_per_field", 64)
        floor = self.plan.flag_base + len(self.plan.members) * K      # above the per-member auto-flag blocks
        reserved = {f["index"] for f in (getattr(self.manifest, "flags", None) or [])
                    if isinstance(f.get("index"), int) and not isinstance(f.get("index"), bool)}  # journey-global
        new = self._edit_shared_flags(f"Shared flags — {self.plan.name}", list(self.plan.flags or []),
                                      floor=floor, reserved=reserved)
        if new is None:
            return
        try:
            cleaned = C.validate_shared_flags(new)                    # safe band + within-tier unique
        except (C.CampaignError, ValueError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't save shared flags"), [fb.Problem(fb.ERROR, str(e))])
            return
        probs = []                                                   # the member-window + cross-tier collisions
        for f in cleaned:
            if f["index"] < floor:
                probs.append(f"flag {f['name']!r} index {f['index']} is inside the member auto-flag window "
                             f"(< {floor}) — pick >= {floor}.")
            if f["index"] in reserved:
                probs.append(f"flag {f['name']!r} index {f['index']} collides with a journey-global flag "
                             f"(same global bit) — pick a different index.")
        if probs:
            self._show_problems(fb.Verdict(fb.ERROR, "Flag collision"), [fb.Problem(fb.ERROR, p) for p in probs])
            return
        words = self._protected_campaign_words()          # AT the write too: the door is not the lock
        if words:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't save shared flags"), [fb.Problem(fb.ERROR, words)])
            return
        try:
            C.set_shared_flags(self.plan, self.campaign_path.parent, cleaned)
        except (C.CampaignError, ValueError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't save shared flags"), [fb.Problem(fb.ERROR, str(e))])
            return
        self._populate()
        self.statusBar().showMessage(f"saved {len(self.plan.flags)} shared flag(s) to {self.plan.name}")

    def on_journey_shared_flags(self):
        """Journey hub root -> edit the journey-GLOBAL [[flag]] table in journeys.toml (the whole-game shared
        tier; propagated to every campaign of every journey by name at deploy). Validated like the campaign
        tier, rendered by ``journey.set_manifest_flags_text`` and saved through the ONE guarded hub writer,
        :meth:`_write_journey`. A hub that writer would refuse (a bundled example) is said BEFORE the flags
        editor opens: refusing at the write threw away every flag the author had just entered."""
        if not self.journey_root:
            return
        words = self._protected_hub_words()
        if words:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't edit journey flags"), [fb.Problem(fb.ERROR, words)])
            return
        from .. import journey as J
        try:
            manifest = J.load_journeys(self.journey_root)
        except Exception as e:                               # noqa: BLE001 -- a malformed manifest -> clean error
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't read journeys.toml"),
                                [fb.Problem(fb.ERROR, str(e))])
            return
        floor, reserved = J.shared_flag_reservation(manifest)        # above all campaign windows + clear of campaign flags
        new = self._edit_shared_flags("Shared flags — journey (whole game)", list(manifest.flags or []),
                                      floor=floor, reserved=reserved)
        if new is None:
            return
        try:
            manifest.flags = C.validate_shared_flags(new)            # safe band + within-tier unique
        except (C.CampaignError, ValueError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't save journey flags"), [fb.Problem(fb.ERROR, str(e))])
            return
        flag_errs = [e for e in J.lint_manifest(manifest, deep=False)[0]    # the FULL cross-tier collision lint
                     if "shared-flag index" in e or "journey-global flag" in e]
        if flag_errs:
            self._show_problems(fb.Verdict(fb.ERROR, "Flag collision"), [fb.Problem(fb.ERROR, e) for e in flag_errs])
            return
        try:
            # through the ONE guarded hub writer (audit N3): it refuses a bundled/protected hub, refuses text
            # that no longer parses, and writes atomically -- set_manifest_flags wrote the file bare.
            self._write_journey(J.set_manifest_flags_text(
                Path(self.journey_root).read_text(encoding="utf-8"), manifest.flags))
            self.manifest = J.load_journeys(self.journey_root)   # refresh in-session manifest -> picker/lint see them
        except (C.CampaignError, ValueError, J.JourneyError, OSError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't save journey flags"),
                                [fb.Problem(fb.ERROR, str(e))])
            return
        self.statusBar().showMessage(f"saved {len(manifest.flags)} journey-global flag(s) to {Path(self.journey_root).name}")

    def on_add_field(self):
        """Add field… dialog (from the campaign root's right-click) -> scaffold a blank member + select it."""
        if self.plan is None or self.campaign_path is None:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Add field to campaign")
        form = QFormLayout(dlg)
        name = QLineEdit()
        name.setPlaceholderText("ROOM2")
        form.addRow("Name", name)
        note = QLabel("A new blank, walkable room is scaffolded and added to this campaign.<br>"
                      "To fork a REAL field into the campaign, use the <b>Import</b> tab or "
                      "<code>ff9mapkit add-field --source</code>.")
        note.setProperty("role", "muted")
        note.setWordWrap(True)
        form.addRow(note)
        form.addRow(self._ok_cancel(dlg))
        widgets.fit_dialog(dlg, ch=72)
        typed = self._exec_and_free(dlg, lambda: name.text().strip())
        if typed is None:
            return
        try:
            self._add_field_to_campaign(typed)
        except (ValueError, C.CampaignError, OSError, RuntimeError) as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't add the field"),
                                [fb.Problem(fb.ERROR, str(e))])

    def _save_output(self, text):
        """Sink for the embedded save editors' Preview/Apply output -> the bottom Output panel (console's
        natural home), so an embedded save doc doesn't spend its body height on its own console box."""
        stamp = time.strftime("%H:%M:%S")
        head = f"[{stamp}] Save editor"
        # Its OWN Jobs row (a finished one): job_spans ends a job at the next INDEXED head, so an unindexed
        # head let the previous job's span -- and "Copy the last job's output" -- run on through it.
        self._job_index = (getattr(self, "_job_index", []) + [
            {"head": head, "time": stamp, "subject": "Save editor", "code": 0, "stopped": False}])[-200:]
        self._log(head, "head")
        self._log(str(text).rstrip(), "body")     # APPEND: setPlainText wiped every job's log and orphaned
        self._raise_console()                      # the Jobs menu's index (each row disabled)

    def _campaign_flag_names(self) -> dict:
        """``{flag name: absolute bit}`` from the OPEN campaign's shared ``[[flag]]`` table -- what
        ``FieldProject.load`` needs to resolve a MEMBER standalone. A member gates on names the campaign
        owns, so without this every standalone load of one dies in flag resolution ("unknown flag name
        'chapel_open'") and the staging check reports "no walkmesh" about a field whose mesh is fine.
        Note the direction: name->index, the INVERSE of :meth:`_project_flag_names`, which maps
        index->name to LABEL a save. Fail-safe: any error -> ``{}``."""
        try:
            if self.plan is None:
                return {}
            return C.collect_flag_defs({"flag": getattr(self.plan, "flags", []) or []}) or {}
        except Exception:                          # noqa: BLE001 -- a staging check must never raise
            return {}

    def _project_flag_names(self) -> dict:
        """``{absolute gEventGlobal bit: authored [[flag]] name}`` for the OPEN project (loose field / campaign /
        journey), to annotate the Story State save view (audit #7). A named ``[[flag]] index`` is ABSOLUTE --
        never offset by a campaign/journey flag-window -- so this is a pure identity map (no offset math, the
        whole no-mislabel guarantee). Fail-safe: ANY error -> ``{}`` (no annotation rather than a wrong one).
        A cross-source index collision -> an ``<ambiguous: a / b>`` sentinel naming every claimant, never a
        silent pick (Story State's Set / Clear flags still take each of those names: all mean that one bit)."""
        from .. import flags as _flags
        # mtime+size-cached parse: the journey branch below re-reads every member field.toml the lint
        # pass just parsed (800+ files on a full arc) -- the cache turns those into cheap copies.
        from ..tomlcache import load_toml as _read
        seen: dict = {}

        def _add(raw):
            for idx, name in _flags.project_flag_names(raw).items():
                prev = seen.get(idx)
                if prev in (None, name):
                    seen[idx] = name
                else:
                    seen[idx] = _flags.flag_label(dict.fromkeys(_flags.label_names(prev) + _flags.label_names(name)))

        try:
            if self.manifest is not None and self.plan is None:        # JOURNEY: every member of every campaign
                for j in self.manifest.journeys:
                    for folder in (j.campaigns or []):
                        ct = self.manifest.root / folder / "campaign.toml"
                        if ct.is_file():
                            plan = C.load_campaign(ct)
                            _add({"flag": getattr(plan, "flags", []) or []})
                            for m in plan.members:
                                mp = ct.parent / m.toml_rel
                                if mp.is_file():
                                    _add(_read(mp))
            elif self.plan is not None:                                # CAMPAIGN: shared flags + each member
                _add({"flag": getattr(self.plan, "flags", []) or []})
                for name, mp in self.member_paths.items():
                    doc = self._docs.get(name)                         # prefer the IN-MEMORY doc (picks up unsaved edits)
                    if doc is not None:
                        _add(doc.data)
                    elif Path(mp).is_file():
                        _add(_read(mp))
            elif self._loose is not None:                              # LOOSE single field
                doc = self._docs.get(self._loose)
                if doc is not None:
                    _add(doc.data)
        except Exception:                                              # noqa: BLE001 -- fail-safe to no annotation
            return {}
        return seen

    def _refresh_flag_names(self):
        """Re-push the open project's authored flag names to Story State, so an already-loaded save re-annotates
        when you open/close/switch a project (and clears to bare numbers when nothing is open)."""
        self.story_state.set_flag_names(self._project_flag_names())

    def _open_save(self):
        """Open a save into BOTH save documents (story state + item/equip) -- a cross-cutting document,
        not a field. The two read different parts of the same file via different backends."""
        f, _ = QFileDialog.getOpenFileName(self, "Open a save (SavedData_ww.dat / extra-save / JSON)",
                                            _save.default_save_dir() or "",
                                            "FF9 save (*.dat);;Save JSON / Base64 (*.json *.txt);;All files (*)")
        if not f:
            return
        self.open_save(f)

    def open_save(self, path) -> bool:
        """Open ``path`` into both save documents (the path-taking core of :meth:`_open_save`, so a
        Recent row can re-open a save). True when at least one document loaded it."""
        ok = bool(self.story_state.load(str(path)))
        ok = bool(self.item_equip.load(str(path))) or ok
        self.story_state.set_flag_names(self._project_flag_names())   # annotate with the open project's [[flag]] names
        self.tabs.setCurrentWidget(self.story_state)
        if ok:
            prefs.add_recent("save", path)
        return ok

    def open_field(self, path) -> bool:
        """Open a STANDALONE field.toml (no campaign) -- the 'Loose field' mode, so any authored field
        can be edited directly. Mirrors the tkinter editor opening a lone file."""
        if not self._maybe_prompt_unsaved():
            return False
        self._thumbs_quiet()                       # a mid-churn worker must not tax this open for the GIL
        self._clear_doc()                          # drop the prior file's mounted form (stale _save_ctx)
        self.thumbs.invalidate()                   # same-named fields across projects (see open_campaign)
        path = Path(path)
        try:
            doc = FieldDoc.load(path)
        except Exception as e:                     # noqa: BLE001
            self.statusBar().showMessage(f"Open failed: {e}")
            return False
        self._forget_cutscene_typing()             # the switch goes ahead: the question was asked
        name = (doc.data.get("field", {}) or {}).get("name") or path.stem
        self.plan = None
        self.campaign_path = None
        self.journey_name = None
        self.manifest = None                       # a standalone field leaves any journey context
        self.journey_root = None
        self._loose = name
        self._loose_parent = self._field_parent_campaign(path)   # is this loose field actually a campaign member?
        self.member_paths = {name: path.resolve()}
        self._docs = {name: doc}
        self._clean = {name: copy.deepcopy(doc.data)}
        self._clean_rows = {}
        self._note_clean_rows(name)
        self._touched = set()                      # fresh open -> nothing in-progress
        self._drift_reset()        # a different project -> a different 'last deploy'
        self._logic_maps = {}                      # same-named member as a prior project -> don't reuse its map
        self._reset_history()                      # a different file -> drop the old undo history
        self._seed_undo_base(name)
        self.map.clear()                           # a standalone field has no campaign map
        self.build_deploy.set_target(path)         # pre-aim Build & Deploy at the open field
        self.act_check.setEnabled(True)
        self.act_lint_cli.setEnabled(False)       # lint-campaign is campaign-only
        self._populate_field(name)
        self.statusBar().showMessage(f"{name} — standalone field — {path}")
        self._select_member(name)
        self.tabs.setCurrentWidget(self.editor_page)   # a standalone field has no map -> show its Editor
        self._refresh_flag_names()                    # re-annotate an already-open Story State save with this field
        prefs.add_recent("field", path)
        self._refresh_deploy_btn()
        self._say_scene_error(name, doc)              # opened WITHOUT an unreadable scene file: say which, and why
        return True

    def _say_scene_error(self, member, doc):
        """A field whose scene file could not be read opens WITHOUT it (FieldDoc.load) -- it used to fail to
        open at all, under a parse error that did not name the file. Say which file and why in the Problems
        banner as the field opens; the field's Inspector card keeps saying it while the doc is open."""
        note = doc.scene_notice() if doc is not None else ""
        if note:
            # a load can land INSIDE a save run (a member reloaded mid Save All): the comment notes that run
            # has collected belong to ITS report, so this one leaves them pending instead of draining them
            pending, self._kept_notes = self._kept_notes, []
            self._show_problems(
                fb.Verdict(fb.WARN, f"{doc.scene_path.name} could not be read — {member} opened without it"),
                [fb.Problem(fb.WARN, note)])
            self._kept_notes = pending + self._kept_notes
            self._refresh_spine()                      # a campaign member's first load: the spine says it too

    def _populate_field(self, name):
        self.tree.clear()
        self._member_items = {}
        self._root_items = []                      # loose mode: the member IS the top-level (it gets its own dot)
        mi = self._mk("field", name, name)
        self.tree.addTopLevelItem(mi)
        self._member_items[name] = mi
        mi.addChild(self._mk("__lazy__", "loading…"))   # lazy object load on expand (same as a member)
        mi.setExpanded(True)                            # -> _on_expand loads the rows AND re-runs the filter
        self._refresh_dirty_marks()                     # reserve the icon slot from the first paint

    def _field_parent_campaign(self, field_path):
        """If a standalone field.toml is actually a MEMBER of a campaign, return (campaign.toml, member_name,
        campaign_name); else (None, None, None). Reverse-searches campaign.toml in the field's own dir + up to
        2 ancestors and matches by RESOLVED member path (mirrors open_campaign's member_paths resolution) -- so
        a loosely-opened member can jump UP into its full campaign context (the spine made two-way; do-now #5)."""
        try:
            field_path = Path(field_path).resolve()
        except Exception:                              # noqa: BLE001
            return (None, None, None)
        d = field_path.parent
        for _ in range(3):                             # the field's own dir, then up to 2 ancestors
            ct = d / "campaign.toml"
            if ct.is_file():
                try:
                    plan = C.load_campaign(ct)
                    for m in plan.members:
                        if (ct.parent / m.toml_rel).resolve() == field_path:
                            return (ct, m.name, plan.name)
                except Exception:                      # noqa: BLE001  -- a malformed campaign.toml just doesn't match
                    pass
            if d.parent == d:
                break
            d = d.parent
        return (None, None, None)

    def _open_parent_campaign(self):
        """The upward jump: promote the open loose field into its parent campaign -- open the campaign, then
        select THIS field within it, so you keep editing the same field but now WITH the Map / cross-refs /
        siblings (today journey->campaign is one-way; this makes field->campaign traversable too)."""
        ct, member, _name = self._loose_parent
        if ct is None:
            return
        if self.open_campaign(ct) and member in getattr(self, "_member_items", {}):
            self._select_member(member)
            self.tabs.setCurrentWidget(self.editor_page)   # you were editing the field -> its Editor, not the Map

    def _on_battle_open(self, path):
        """A battle.toml opened/forked on the Battle tab -> pre-aim Build & Deploy at it (do-now #6), so it's
        ready when you switch there. Mirrors how opening a field/campaign/journey pre-aims Build & Deploy."""
        self.build_deploy.set_target(path)
        self._refresh_deploy_btn()
        self.statusBar().showMessage(f"Build & Deploy aimed at {Path(path).name}", 4000)

    def _import_forked(self, out_dir):
        """An Import fork finished cleanly -> open the project it wrote (a campaign.toml, else a single
        field.toml), so the Import→author handoff is ONE step instead of 'now go open it on Build & Deploy'
        (do-now #6). open_campaign/open_field also pre-aim Build & Deploy, so it's immediately buildable."""
        out = Path(out_dir)
        if (out / "campaign.toml").is_file():
            self.open_campaign(out / "campaign.toml")
            return
        for pat in ("*.field.toml", "field.toml", "*/*.field.toml"):
            hits = sorted(out.glob(pat))
            if hits:
                self.open_field(hits[0])
                return
        self.statusBar().showMessage(f"Imported to {out} — no campaign.toml / field.toml found to open.", 6000)

    def open_campaign(self, path, *, keep_journey=False) -> bool:
        if not self._maybe_prompt_unsaved():
            return False
        self._thumbs_quiet()                       # a mid-churn worker must not tax this open for the GIL
        self._clear_doc()                          # drop the prior file's mounted form (stale _save_ctx)
        self.thumbs.invalidate()                   # member NAMES recur across projects (same-FBG forks) --
        path = Path(path)                          # never show the previous project's art; re-resolution is
        try:                                       # near-instant off the disk cache
            plan = C.load_campaign(path)
        except Exception as e:                     # noqa: BLE001
            self.statusBar().showMessage(f"Open failed: {e}")
            return False
        self._forget_cutscene_typing()             # the switch goes ahead: the question was asked
        if not keep_journey:                       # opening a campaign DIRECTLY leaves any journey context
            self.manifest = None
            self.journey_root = None
        self.plan = plan
        self._loose = None                         # leaving loose mode -> a real campaign is open
        self.campaign_path = path
        self.member_paths = {m.name: (path.parent / m.toml_rel).resolve() for m in plan.members}
        # drilling in from a journey KEEPS open_journey's label (stable + always present, so the back-row
        # never vanishes); a DIRECT campaign open reverse-searches for a nearby journeys.toml (display only).
        if not keep_journey:
            self.journey_name = self._journey_label()
        self._docs = {}
        self._clean = {}
        self._touched = set()
        self._drift_reset()        # a different project -> a different 'last deploy'
        self._logic_maps = {}                      # member NAMES recur across projects (same-FBG forks)
        self._reset_history()                      # a different campaign -> drop the old undo history
        self.build_deploy.set_target(path)         # pre-aim Build & Deploy at the open campaign
        self.act_check.setEnabled(True)
        self.act_lint_cli.setEnabled(True)
        self._populate()
        self.statusBar().showMessage(
            f"{plan.name} — {len(plan.members)} fields — mod folder {plan.mod_folder}")
        g = C.campaign_graph(plan)
        entry = g.entry or (plan.members[0].name if plan.members else None)
        self.map.render(g, entry)
        if entry:
            self._select_member(entry)
        self.tabs.setCurrentWidget(self.map)       # open a campaign -> land on its Map (its overview)
        self._refresh_flag_names()                 # re-annotate an already-open Story State save with this campaign
        self._prefetch_thumbs()                    # after map.render: warm cache answers kick the redraw
        if not keep_journey:                       # a journey drill-in isn't a project open -- the journey is
            prefs.add_recent("campaign", path)     # already the recent entry
        self._refresh_deploy_btn()
        return True

    def _journey_label(self):
        """A real journey from a journeys.toml beside the campaign or one level up (display only; mirrors
        the tkinter navigator -- see docs/JOURNEYS.md). None when none is defined."""
        self._journey_label_path = None
        if not self.campaign_path:
            return None
        folder = self.campaign_path.parent.name
        ids = {m.new_id for m in self.plan.members}
        for jt in (self.campaign_path.parent / "journeys.toml",
                   self.campaign_path.parent.parent / "journeys.toml"):
            try:
                if not jt.is_file():
                    continue
                import tomllib
                for j in tomllib.loads(jt.read_text(encoding="utf-8")).get("journey", []):
                    if j.get("name") and (folder in j.get("campaigns", []) or j.get("entry") in ids):
                        self._journey_label_path = jt      # so the journey row can open it (jump to journey)
                        return j["name"]
            except Exception:                      # noqa: BLE001
                continue
        return None

    def _populate(self):
        self.tree.clear()
        self._root_items = []
        g = C.campaign_graph(self.plan)
        parent = self.tree
        if self.journey_name:
            jr = self._mk("journey", self.journey_name, "@journey")
            jr.setForeground(0, QBrush(QColor(self._derived("accent_text"))))   # a name: the text rung
            self.tree.addTopLevelItem(jr)
            jr.setExpanded(True)
            parent = jr
            self._root_items.append(jr)
        camp = self._mk("campaign", self.plan.name, "@campaign")
        camp.setForeground(0, QBrush(QColor(self._derived("accent_text"))))
        (parent.addChild(camp) if isinstance(parent, QTreeWidgetItem) else self.tree.addTopLevelItem(camp))
        camp.setExpanded(True)
        self._root_items.append(camp)
        self._member_items = {}
        for node in g.nodes:
            mi = self._mk("field", node.name, node.name)
            col = _health(node, self.pal)             # the _badge glyph is gone; status now tints the field icon
            if col:                                   # (entry green / warn amber / error red) -- text + icon
                mi.setForeground(0, QBrush(QColor(col)))
                mi.setData(0, _TINT, col)             # remembered so _refresh_dirty_marks keeps the tint + adds the dot
            camp.addChild(mi)
            self._member_items[node.name] = mi
            mi.addChild(self._mk("__lazy__", "loading…"))   # placeholder -> lazy object load on expand
        self._refresh_dirty_marks()                         # reserve the icon slot from the first paint
        self._reapply_tree_filter()                         # the box's text still stands over the new rows

    # ---- lazy object load ----
    def _on_expand(self, item):
        kind = (self._payload(item) or (None,))[0]
        if kind == "field":
            if item.childCount() == 1 and (self._payload(item.child(0)) or (None,))[0] == "__lazy__":
                item.takeChild(0)
                self._load_objects(item)
                self._reapply_tree_filter()        # rows loaded under a typed filter are filtered too
        elif kind == "logic_root":
            if item.childCount() == 1 and (self._payload(item.child(0)) or (None,))[0] == "__lazy_logic__":
                item.takeChild(0)
                self._load_logic_map(item)
                self._reapply_tree_filter()

    def _load_logic_map(self, grp):
        """Populate a verbatim member's 'Script' group with a READ-ONLY logic map of its shipped ``.eb``:
        every entry/routine, the resolved call graph, and the dialogue/item/flag effects each routine
        performs (logic_map.build_logic_map). Built from the member's LOCAL ``verbatim_eb.bin`` -- no game
        install needed. The legible view of the entanglement the declarative editor can't express."""
        field_item = self._ancestor_field(grp)
        if field_item is None:
            return
        name = self._payload(field_item)[1]
        try:
            from .. import logic_map as LM
            eb, entries, _lang = self._member_logic_inputs(name)
            # Field() destinations get NAMES: campaign members first (a retargeted warp lands on a member),
            # then the dev manifest's real-field names (donor exits the retarget didn't touch); ids degrade.
            fnames = {}
            try:
                from ..extract import _manifest_field_names
                fnames.update(_manifest_field_names())
            except Exception:                           # noqa: BLE001 -- no dev manifest -> ids only
                pass
            if self.plan is not None:
                fnames.update({m.new_id: m.name for m in self.plan.members})
            lm = LM.build_logic_map(eb, entries=entries, field_names=fnames)
            self._logic_maps = getattr(self, "_logic_maps", {})
            self._logic_maps[name] = (self._eb_sig(eb), lm)   # cache for the edit panel's per-routine summary
        except Exception as e:                          # noqa: BLE001
            grp.addChild(self._mk("note", f"(could not build logic map: {e})"))
            return
        det = [
            f"{len([x for x in lm.entries if x.role != 'empty'])} entries, {len(lm.nodes)} routines",
            self._muted("ⓘ ") + self._link("concept:script-entries", "What are entries, tags and routines?"),
            self._muted("a read-only view of the shipped .eb — edit it by opening a routine below, not here"),
            self._muted("'?' marks a target chosen at runtime (computed / dynamic-caller) — unresolvable offline")]
        if any(b.get("selector") == "scenario" for n in lm.nodes if n.entry == 0 for b in n.branches):
            # the narrative-state lever, taught at the exact surface that shows the dispatch (Main_Init's
            # story-beat switch): a fork boots at beat 0 and plays the default arm until [startup] says otherwise
            det.insert(1, _STARTUP_BEAT_NOTE)
        grp.setData(0, _DETAIL, det)
        from .. import logic_map as LM
        try:                                            # a Hot & Cold forest fork -> a high-level authoring node
            from ..content import chocobo as _choco     # ABOVE the raw routine list (hidden on every other field)
            if _choco.scan(eb) is not None:
                cn = self._mk("chocobo_root", "Chocobo Hot & Cold — prizes & timer", "chocobo")   # 🐤 -> the feather icon
                cn.setData(0, _DETAIL, [
                    "Author the dig PRIZE POOL + the game TIMER for this forest.",
                    self._muted("35 prize slots + the timer, edited in place (a [chocobo] block) — the popup, the "
                                "award, and the end-tally all read one value, so they can't disagree.")])
                grp.addChild(cn)
        except Exception:                               # noqa: BLE001 -- scan never blocks the logic map
            pass
        by_entry = {}
        for n in lm.nodes:
            by_entry.setdefault(n.entry, []).append(n)
        shown = 0
        for e in lm.entries:
            if e.role == "empty":
                continue
            nodes = [n for n in by_entry.get(e.index, []) if not n.empty]
            if not nodes and e.role in ("logic",):       # a contentless region/seq entry -> skip the clutter
                continue
            model = f"  {e.model_name or ('model ' + str(e.model_id))}" if e.model_id is not None else ""
            # "defined, not spawned" was detail-only -- surface it on the ROW (a talk handler on an entry
            # NO init op ever arms is dormant content, worth seeing without a click). spawns counts all
            # THREE init ops across every routine (eventscan.scan_armed_entries), so the chip means
            # "nothing in this script ever activates it" -- not merely "Main_Init lacks an InitObject".
            dormant = "  · not spawned" if e.role in ("npc", "object") and not e.spawns else ""
            # entry_label, not e.role: a real fork shows a WALL of model-less 'logic' rows -- the split
            # (invisible trigger vs script helper) is what tells the player-facing ones from the plumbing
            ehdr = self._mk("logic_entry", f"entry {e.index}: {LM.entry_label(e)}{model}{dormant}",
                            f"logic_e:{e.index}")
            ehdr.setData(0, _DETAIL, [_esc(s) for s in self._logic_entry_detail(e)])
            for n in nodes:
                # the human name leads (Talk handler / Walk-in trigger / Field startup); the raw tag stays
                # because [[logic_edit]]/[[logic_add]] key on it
                rn = self._mk("logic_node", f"{LM.kind_label(n.kind)} · tag {n.tag}{LM.node_hint(n)}",
                              f"logic_n:{e.index}:{n.tag}")
                rn.setData(0, _DETAIL, [_esc(s) for s in LM.node_report(n)] or [self._muted("—")])
                ehdr.addChild(rn)
            grp.addChild(ehdr)
            shown += 1
        if not shown:
            grp.addChild(self._mk("note", "(no script content decoded)"))

    @staticmethod
    def _logic_entry_detail(e):
        from .. import logic_map as LM
        out = [f"role: {LM.entry_label(e)}"]
        if e.role == "logic":                       # say what a model-less slot IS, not just its word
            out.append("no model — " + ("an unseen spot the engine still dispatches (contact/action "
                                        "handlers fire when the player touches or examines it)"
                                        if any(t in (2, 3) for t in e.tags)
                                        else "script-only; other routines call into it"))
        if e.model_id is not None:
            out.append(f"model: {e.model_name or e.model_id}")
        if e.role not in ("main", "player"):
            out.append(f"spawned: {e.spawns}x (an InitObject/InitRegion/InitCode arms it — at startup "
                       "or from another routine)" if e.spawns
                       else "defined, not spawned — no init call in this script ever activates it")
        out.append(f"functions (tags): {LM.fmt_tags(e.tags) or '—'}")
        return out

    def _member_logic_inputs(self, member):
        """Load a verbatim member's ``.eb`` bytes AS THE BUILD EDITS THEM + parsed us ``.mes`` (line text) +
        ALL-language ``.mes`` bodies (for per-language text edits) from the LOCAL sidecars -- no game install.
        Shared by the read-only logic map and the in-place edit panel. Returns ``(eb_bytes, us_entries|None,
        {lang: body})``; raises on a missing/unreadable ``.bin``."""
        import json
        from .. import dialogue as _d
        spec = (self._doc(member).data.get("verbatim_eb") or {})
        base = Path(self.member_paths[member]).parent
        eb = self._composed_verbatim_eb(member, spec, base)
        entries, lang_bodies = None, {}
        tj = spec.get("text")
        if tj and (base / tj).exists():
            blocks = json.loads((base / tj).read_text(encoding="utf-8"))
            if isinstance(blocks, dict):
                lang_bodies = {k: v for k, v in blocks.items() if isinstance(v, str)}
                body = blocks.get("us") or next(iter(lang_bodies.values()), None)
                if body:
                    entries = _d.parse_mes(body)
        return eb, entries, lang_bodies

    def _composed_verbatim_eb(self, member, spec, base):
        """The member's verbatim ``.eb`` AS THE BUILD EDITS IT: the donor bytes with the ``retarget`` Field-remap
        + the ``[startup]``/``[party]``/``[[on_entry]]`` field-load inserts applied (``build.compose_verbatim_eb``,
        the SAME composition Check + the build run), so the panel's discovery + dry-run can't disagree with the
        build (a ``field`` warp's ``old`` and a flag/item ``nth`` are computed on the SAME stream). Built from the
        ON-DISK project -- the build also runs on saved files, and the GUI doesn't edit retarget/startup, only the
        ``[[logic_edit]]`` list (applied separately). Degrades to the retargeted donor, then the raw donor, if the
        project can't be composed, so the panel never breaks."""
        raw = (base / spec["bin"]).read_bytes()
        try:
            from .. import build as _build
            eb, _suffix = _build.compose_verbatim_eb(_build.FieldProject.load(self.member_paths[member]))
            if eb is not None:
                return eb
        except Exception:                              # noqa: BLE001 -- e.g. a jump-table donor -> degrade
            pass
        try:                                           # at least apply the Field() retarget (the common case)
            from ..content.verbatim import remap_fields
            rt = {int(k): int(v) for k, v in (spec.get("retarget") or {}).items()}
            if rt:
                return remap_fields(raw, rt)
        except Exception:                              # noqa: BLE001
            pass
        return raw

    def _doc(self, member):
        """The member's FieldDoc, loaded once and cached (the form edits this instance + saves it)."""
        if member not in self._docs:
            self._docs[member] = FieldDoc.load(self.member_paths[member])
            self._clean[member] = copy.deepcopy(self._docs[member].data)   # dirty baseline
            self._note_clean_rows(member)
            self._seed_undo_base(member)                                   # undo-history baseline (loaded state)
            self._say_scene_error(member, self._docs[member])              # a campaign member opens here
        return self._docs[member]

    def _mark_clean(self, member):
        """Snapshot a member's doc as the saved baseline (so _dirty_members no longer flags it)."""
        if member in self._docs:
            self._clean[member] = copy.deepcopy(self._docs[member].data)
            self._note_clean_rows(member)
        self._touched.discard(member)              # a save clears the in-progress flag too
        self._refresh_dirty_marks()
        bd = getattr(self, "behavior_doc", None)   # the Behavior doc's dirty flag is what its compile
        if (bd is not None and self.tabs.currentWidget() is bd   # report reads ("unsaved edits not
                and self._behavior_target() == member):          # included" / STALE): a save must reach it
            self._feed_behavior()

    def _note_clean_rows(self, member):
        """Remember WHICH live row each saved row is. Taken at the very instant the saved baseline
        is (a load, a save), when the two lists line up index for index; afterwards rows are added,
        removed and renamed, and only the row OBJECT still says which saved row it was."""
        doc = self._docs.get(member)
        self._clean_rows[member] = ({k: list(v) for k, v in doc.data.items() if isinstance(v, list)}
                                    if doc is not None else {})

    def _dirty_members(self):
        """Cached members whose in-memory doc differs from its load/last-save baseline."""
        return [m for m in self._docs if self._docs[m].data != self._clean.get(m)]

    def _touch(self, member):
        """Mark a member as having in-progress edits (a list/step mutation) + refresh the tree dots."""
        self._touched.add(member)
        self._refresh_dirty_marks()

    def _on_form_change(self, member):
        """A form WIDGET changed: dot the member only if the active form now DIFFERS from the saved
        baseline -- so reverting a value back to its original un-dots the row -- else clear it."""
        ctx = self._save_ctx
        extra_dirty = (ctx or {}).get("extra_dirty")
        if (ctx and ctx.get("member") == member and self._form_matches_baseline(ctx)
                and not (extra_dirty and extra_dirty())):
            self._touched.discard(member)
        else:
            self._touched.add(member)
        self._refresh_dirty_marks()

    def _form_matches_baseline(self, ctx) -> bool:
        """True if the mounted form's current values equal the saved baseline's section (normalized through
        build_entity both ways, so default-equal omissions don't count as a change). False on a bad value."""
        try:
            entity = forms.build_entity(ctx["spec"], read(ctx["getters"]))
        except ValueError:
            return False
        clean = self._clean.get(ctx["member"], {})
        if ctx["single"]:
            base = _single_block(clean, ctx["section"])      # a PLURAL section: compare against block 0
        else:
            i = self._ctx_idx(ctx)                 # the saved copy of THE ROW ON SCREEN (see _ctx_base_row)
            base = (self._ctx_base_row(ctx, i) if i is not None else None) or {}
        return self._normal_row(ctx["spec"], base) == entity

    @staticmethod
    def _normal_row(spec, row):
        """``row`` as a form built from ``spec`` would write it back (``build_entity`` of the values the
        form shows), so a compare ignores default-equal omissions -- or None when no form can show or
        re-read one of its values (another tab or a hand edit put it there). None equals no form's
        entity: such a row always reads as DIFFERENT. Every "does the form already hold this row"
        compare goes through here (the baseline dot, the resync, the navigate-away fold); each used
        to call ``entity_to_values`` bare, which raised out of its slot on such a value."""
        try:
            return forms.build_entity(spec, forms.entity_to_values(spec, row))
        except ValueError:
            return None

    def _unsaved(self):
        """Members to flag with the unsaved-dot: committed-but-unsaved OR typed-but-uncommitted."""
        return set(self._dirty_members()) | self._touched

    @staticmethod
    def _make_dot_icon(color):
        """A 16px QIcon: a filled circle in ``color``, or a TRANSPARENT same-size icon when ``color`` is None.
        The transparent form (``_blank_icon``) reserves the row's icon slot for kinds with no type icon, so a
        clean row and an iconed row line up. (Since Phase 8 the unsaved dot rides a type icon via
        :func:`icons.with_corner_dot`; this stays the slot-reserver.)"""
        pm = QPixmap(16, 16)                        # matches the tree iconSize so it isn't scaled/blurred
        pm.fill(QColor(0, 0, 0, 0))
        if color is not None:
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(3, 3, 10, 10)
            p.end()
        return QIcon(pm)

    def _derived(self, key):
        """A DERIVED palette token (`focus`, `text_subtle`, `selection_bg`, ...), from the shell.

        `self.pal` is the RAW palette -- `main()` does `Workspace(pick_palette(...))` and every test does
        the same, so a derived key is simply NOT in it. That is why the old icon code read
        `self.pal.get("text_subtle", self.pal["text"])`: a defensive get whose fallback silently fired
        every single time, in every palette, because the key never existed. The subtle tint it documents
        has never once been drawn.

        Derived on demand (the idiom already used at the log's error_text), cached per palette object so a
        tree of hundreds of rows derives once and a theme switch re-derives once. `derive` is idempotent,
        so handing it an already-derived palette is harmless.
        """
        if getattr(self, "_dpal_src", None) is not self.pal:
            self._dpal = derive(dict(self.pal))
            self._dpal_src = self.pal
        return self._dpal[key]

    def _type_icon(self, kind, *, key="", unsaved=False, tint=None, problem=False):
        """The tree-row icon for a node ``kind`` (Phase 8): its SVG type glyph tinted by ``tint`` (a field's
        _health colour), else accent for the spine kinds, else `muted`. Unmapped kinds keep the reserved
        transparent slot. ``unsaved`` composites the amber corner dot.

        KEYLINE, and both halves were invisible to `audit_contrast` BY CONSTRUCTION -- that tool reads ink
        via `w.palette().color(w.foregroundRole())`, a QLabel API, so it is structurally blind to a QPixmap.
        An icon tier can fail in every palette and no audit will ever say so. These are fenced as tests.

        THE LEAF TIER NEVER EXISTED. This read `self.pal.get("text_subtle", self.pal["text"])` -- and
        `text_subtle` is a DERIVED key while `self.pal` is the RAW palette (`main()` does
        `Workspace(pick_palette(...))`). So the fallback fired EVERY time, in EVERY palette, since the
        icons shipped: every leaf icon has been drawn in full `text` ink, and the subtle tier this
        docstring used to describe has never once reached a pixel. A defensive `.get` whose default is the
        real behaviour is not a default, it is the code.

        That also retires the analysis that sent us here: round 4 measured text_subtle at "2.96 in
        solarized-light -- FAILS" and proposed muted. It was measuring a colour the app does not draw.

        `muted` is the intent, finally delivered AND legible: 5.08-6.99 on the tree ground, and it clears
        the selected row everywhere. (text_subtle itself would have been 3.06-3.12 -- a hair over the 3.0
        non-text floor, and under it the moment the row is selected, failing 6 of 8. It is fenced for TEXT
        against the elevation ramp; nothing ever fenced it as ink for a drawing.) The leaves get quieter
        than they have ever actually been -- which is what "subtle body text" always meant to say.

        THE SELECTED-MODE PIXMAP IS EXPLICIT, so Qt never guesses. `QIcon(pm)` hands Qt ONE pixmap and lets
        `QCommonStyle::generatedIconPixmap` invent the selected state -- and its invention is "tint 30%
        toward Highlight", which is guaranteed to erase an icon whose colour IS near the highlight.
        (Round 4 measured accent-on-accent at 1.00-1.01 in all 8 -- byte-identically zero differing pixels
        in two palettes -- when the selection was a solid accent FILL. REGISTER P1's tint has since fixed
        six of those for free; accent now reads 1.57-4.64 and fails only nord + solarized-dark. So the
        headline is no longer true, and the fix is still right: an app should not depend on a style hook's
        guess to keep its icons visible.)
        On a selected row the text is `$text`, so the icon is `$text` -- it matches the label it sits
        beside, and reads 4.69-11.52 across all 8. `.pixmap()` still returns the Normal mode, so
        `is_dot()`'s round-trip test keeps working.
        """
        name = _section_icon(kind, key) or _KIND_ICON.get(kind)
        if not name:
            return self._blank_icon
        if tint:
            color = tint
        elif kind in _ACCENT_KINDS:
            # `accent_text` (batch 8): `focus` clears 3:1 on the tree's surface but NOT on the row's hover ground
            # -- nord 2.79, solarized-dark 2.66 -- where the pointer sits as it reads the row. The accent's text
            # rung clears 3.0 on surface and hover in all 8 (it is the crumb link's ink, and its icon's).
            # The history this replaced, kept for why the raw accent is never the answer:
            # `focus`, not `accent`. The token is literally "the accent, brightened toward white just
            # enough to clear the WCAG 3:1 non-text floor ON THE SURFACE" -- which is exactly what a mark
            # on the tree needs, and the raw accent is NOT it: nord's reads 2.47 there, under the floor.
            # Only the palettes that fail move (nord 2.47 -> 3.08); the other seven return unchanged.
            # NOT a new `accent_mark` token, though the name would read better here: it would be
            # _focus_token(accent, surface) -- identical to this BY CONSTRUCTION, i.e. a second name for
            # one value, which is the defect QUARTO P2 just deleted from the head rung.
            color = self._derived("accent_text")
        else:
            color = self.pal["muted"]
        # One render per screen ratio (icons.icon): the tree is drawn 1:1 on whichever monitor the window is on.
        # The dot (bottom-right, round) and the problem mark (top-right, a triangle) never share a corner.
        return icons.icon(name, color, 16, selected=self.pal["text"],
                          dot=self.pal["warn"] if unsaved else None,
                          mark=self.pal["warn"] if problem else None)

    def _type_icon_for(self, item, *, unsaved=False):
        """Build :meth:`_type_icon` for a tree ITEM, reading its kind + stored tint from the item data."""
        pl = self._payload(item)
        kind = pl[0] if pl else None
        return self._type_icon(kind, key=pl[2] if pl else "", unsaved=unsaved, tint=item.data(0, _TINT),
                               problem=bool(item.data(0, _PROBLEM)))

    def _retint_tree_icons(self):
        """Re-render every tree row's type icon under the current palette (a live theme switch). Member/root
        rows (which carry the unsaved dot) go through :meth:`_refresh_dirty_marks`; the rest re-tint here."""
        if getattr(self, "tree", None) is None:
            return
        skip = {id(x) for x in getattr(self, "_root_items", [])}
        skip |= {id(x) for x in getattr(self, "_member_items", {}).values()}
        it = QTreeWidgetItemIterator(self.tree)
        while it.value():
            item = it.value()
            if id(item) not in skip and self._payload(item):
                item.setIcon(0, self._type_icon_for(item))
                if item.data(0, _DIM):                 # a dim row's brush was baked from the OLD palette
                    self._set_dim(item, True)
                if self._payload(item)[0] == "undef_spatial":
                    self._set_warn_ink(item)           # ...and so was a "needs definition" row's
            it += 1
        self._refresh_dirty_marks()                    # member + root icons (compose the unsaved dot)

    def _refresh_dirty_marks(self):
        """Show the amber unsaved-dot icon on each member row with unsaved changes (committed or
        in-progress); roll it up to the campaign/journey root and the window title so unsaved work is
        visible even when the member rows are collapsed or scrolled away."""
        unsaved = self._unsaved()
        for name, mi in getattr(self, "_member_items", {}).items():
            mi.setIcon(0, self._type_icon_for(mi, unsaved=name in unsaved))   # type icon + (amber dot if unsaved)
        any_unsaved = bool(unsaved)
        for root in getattr(self, "_root_items", []):
            root.setIcon(0, self._type_icon_for(root, unsaved=any_unsaved))   # roots roll up the dot
        self.setWindowTitle("Dream World IX — Workspace" + ("  •" if any_unsaved else ""))
        self._queue_switcher()                         # the switcher wears the same unsaved dot
        self._refresh_save_button()
        self._refresh_spine()                          # dirty state feeds the cohesion spine's next action
        self._note_drift()                             # ...and the status-bar drift chip (coalesced)

    def _load_objects(self, member_item):
        name = self._payload(member_item)[1]
        try:
            data = self._doc(name).data
        except Exception as e:                     # noqa: BLE001
            member_item.addChild(self._mk("note", f"(could not load: {e})"))
            return
        member_item.addChild(self._mk("object", "Field", "field"))
        member_item.addChild(self._mk("object", "Camera (Blender)", "camera"))
        for key, label in _SINGLE:
            it = self._mk("object", label, key)
            if key not in data:                        # absent -> dim it (click to author; created on save)
                self._set_dim(it, True)
            member_item.addChild(it)
        for key, label in _LISTS:
            lst = data.get(key, []) or []
            # NPCs/markers are SPLIT field/scene by name: a Blender-placed (scene.toml) entity with no
            # matching field.toml definition silently ships a DEFAULT (a bare NPC clones the player, e.g.
            # Zidane). Surface each as a 'needs definition' node + badge the count so the gap shows in the
            # tree BEFORE build; double-click / right-click → Define authors its logic, joined by name.
            undef = self._undefined_spatial(name, key) if key in ("npc", "marker") else []
            glabel = f"{label} ({len(lst)})" + (f"  ·  +{len(undef)} spatial" if undef else "")
            grp = self._mk("group", glabel, key)        # key stays the section name (Add/refresh match on it)
            if not lst and not undef:                  # an EMPTY list reads like an absent single: dim. It
                self._set_dim(grp, True)               # stays in the tree -- the row is where you add one
            for i, e in enumerate(lst):
                grp.addChild(self._mk("object", self._row_label(key, i, e), f"{key}:{i}"))
            for nm in undef:
                un = self._mk("undef_spatial", f"{nm}  (needs definition)", f"{key}:{nm}")
                self._set_warn_ink(un)
                grp.addChild(un)
            member_item.addChild(grp)
        if data.get("verbatim_eb"):                    # a VERBATIM fork: the lists above are empty BY DESIGN --
            # the real content lives in the shipped .eb. Badge the row + add a read-only logic-map subtree.
            member_item.setText(0, member_item.text(0).split("  · ")[0] + "  · verbatim")
            member_item.setToolTip(0, "verbatim fork — ships the donor's whole .eb; the lists above are empty by "
                                      "design. Expand 'Script (verbatim .eb)' for its real content (read-only).")
            grp = self._mk("logic_root", "Script (verbatim .eb)", "logic")
            grp.addChild(self._mk("__lazy_logic__", "loading…"))
            member_item.addChild(grp)
        self._refresh_problem_marks(name)              # the rows exist now: mark the ones with a problem

    @staticmethod
    def _row_label(section, i, e):
        """What a list row is CALLED -- in the tree, as its form's title, and in a link to it. Owned by
        :func:`fieldrefs.row_label` (the Inspector's links name rows too, and must say the same)."""
        return fieldrefs.row_label(section, i, e)

    # ---- selection -> breadcrumb + inspector ----
    def _ancestor_field(self, item):
        node = item
        while node is not None:
            p = self._payload(node)
            if p and p[0] == "field":
                return node
            node = node.parent()
        return None

    def _restore_tree_selection(self, ref=None):
        """Put the tree's highlight back on the row whose form is still mounted, without re-selecting it.
        A refused switch used to leave the clicked row highlighted over the OLD form: a second click did
        nothing, and Delete removed the highlighted row and threw the open form's edits away. ``ref``: the
        ``(member, kind, key)`` row to put back instead, for a refusal that is not the form's (the Cutscene
        tab's: its door row mounts no form, and clearing the selection would feed it no field at all)."""
        def apply():
            ctx = self._save_ctx or {}
            member, kind, key = ref or (ctx.get("member"), "object", ctx.get("key"))
            it = None
            if member:                             # found by KEY: a remembered item goes stale on a rebuild
                it = (self._object_item(member, key, kind)
                      or getattr(self, "_member_items", {}).get(member))
            self.tree.blockSignals(True)
            try:
                self.tree.setCurrentItem(it)       # None clears current AND selection: Delete finds no row
            except RuntimeError:
                self.tree.setCurrentItem(None)
            finally:
                self.tree.blockSignals(False)
        apply()
        QTimer.singleShot(0, self.tree, apply)     # again once the click that moved it has finished

    def _on_select(self):
        items = self.tree.selectedItems()
        if not items:
            return
        item = items[0]
        if self.manifest is not None and self.plan is None:   # JOURNEY mode: no field forms, just overview/inspect
            self._on_select_journey(item, self._payload(item))
            self._sync_editor_room()
            return
        if self._cutscene_holds_switch():          # the Cutscene tab's unapplied typing is another field's
            return
        if not self._commit_active_ck():           # fold + checkpoint the leaving form; stay put on a bad value
            self._restore_tree_selection()         # ...and so does the highlight (Delete acts on it)
            return
        self._touched &= set(self._dirty_members())   # reconcile: a touched-but-reverted member is clean now
        self._refresh_dirty_marks()
        p = self._payload(item)
        field_item = self._ancestor_field(item)
        field = self._payload(field_item)[1] if field_item is not None else None
        self._sel_shown = (field, p[0], p[2]) if field and p else None   # where a refused switch returns
        obj_label = obj_key = None
        if field_item is not None and item is not field_item and p:
            obj_label, obj_key = p[1], p[2]
        self._content_crumbs = bc.trail(self.journey_name, self.plan.name if self.plan else None,
                                        field, obj_label, obj_key or "")
        self.crumb.set(self._content_crumbs)
        self._content_chip = self._chip_for_kind(p[0]) if p else None
        self._set_chip(self._content_chip)
        self._inspect(item, p, field)
        if field and getattr(self, "map", None) is not None:
            self.map.highlight(field)              # keep the Map in sync, but DON'T steal the active tab
        if (getattr(self, "behavior_doc", None) is not None
                and self.tabs.currentWidget() is self.behavior_doc):
            self._feed_behavior()                  # a field switch while Behavior is showing follows live
        if (getattr(self, "cutscene_doc", None) is not None
                and self.tabs.currentWidget() is self.cutscene_doc):
            self._feed_cutscene()                  # same live-follow for the Cutscene surface
        if (getattr(self, "trace_doc", None) is not None
                and self.tabs.currentWidget() is self.trace_doc):
            tgt = self._behavior_target()          # and Trace's "Load <field>" offer (T39)
            self.trace_doc.offer_project(self.member_paths.get(tgt) if tgt else None)
        self._queue_switcher()                     # the field switcher marks the field now showing
        if field_item is not None and p:
            member = self._payload(field_item)[1]
            if item is field_item:                 # the member row itself -> its Field form
                self._open_editor(member, "field", "field")
            elif p[0] == "logic_node":             # a verbatim routine -> the in-place [[logic_edit]] panel
                self._open_editor(member, "logic_node", p[2])
            elif p[0] == "chocobo_root":           # the Chocobo Hot & Cold prize/timer form (forest forks only)
                self._mount_chocobo(member)
            elif p[0] == "undef_spatial":          # a scene-placed entity with no field def -> inspect only
                pass                               # (the Inspector explains; double-click / context = Define)
            elif p[0] not in _LOGIC_KINDS:         # an object/group under it -> edit by its key
                self._open_editor(member, p[0], p[2])
            #                                        (logic_root / logic_entry are containers -> inspector only)
        self._sync_editor_room()                   # the room beside the form: this field, this row

    def _on_select_journey(self, item, p):
        """JOURNEY-mode selection: a journey/root row shows the plan overview; a campaign row prompts to open
        it. No field forms, no dirty tracking (nothing's editable until you drill into a campaign)."""
        if not p:
            return
        kind, label, _key = p
        self.insp_title.setText(label)
        self._sync_sketch(None, None, None)        # a journey row is not a room
        self.insp_body.setToolTip("")
        self._insp_empty = False                   # a card is mounting -- the empty-state's watch ends
        self._inspect_path = None
        self._content_crumbs = self._journey_crumbs(item)     # full hub▸journey▸campaign trail to THIS node
        self.crumb.set(self._content_crumbs)
        self._content_chip = self._chip_for_kind(kind)        # the chip names the SELECTED row's type
        self._set_chip(self._content_chip)
        if kind == "jcampaign":
            self.insp_body.setText("<br>".join([
                self._muted("a member campaign of this journey"),
                self._muted("double-click (or Enter) to open it for editing")]))
        elif kind == "jbare":
            self.insp_body.setText(self._muted("a bare single-field journey — the hub warps straight to this field"))
        else:                                      # jset / journey -> the resolved plan overview
            jid = _key.split(":", 1)[1] if kind == "journey" and _key and ":" in _key else None
            self._mount_journey_overview(selected_jid=jid)
            self.insp_body.setText("<br>".join([
                f"{len(self.manifest.journeys)} journey(s)",
                self._muted("Check lints the global id/flag namespace → Problems")]))

    # ---- do-now #1: the persistent edit-target indicator (breadcrumb + doc-mode chip), truthful per tab ----
    @staticmethod
    def _chip_for_kind(kind):
        """The chip MODE for a selected tree node's payload kind -- so the chip names the SELECTED thing's
        TYPE (HUB / JOURNEY / CAMPAIGN / FIELD), not just the open document. Objects/groups/logic nodes read
        as FIELD (you're editing within a field)."""
        return {"jset": "hub", "journey": "journey", "jcampaign": "campaign", "campaign": "campaign",
                "jbare": "field", "field": "field"}.get(kind, "field")

    def _set_chip(self, mode):
        """Drive the breadcrumb's left chip from a mode name (battle = warn-coloured to read as off-spine)."""
        self._chip_mode = mode                     # remembered so a live theme switch can re-tint the chip
        chips = {"hub": ("HUB", "accent"), "journey": ("JOURNEY", "accent"), "campaign": ("CAMPAIGN", "accent"),
                 "field": ("FIELD", "accent"), "battle": ("BATTLE", "warn"),
                 "save": ("SAVE", "accent"), "build": ("BUILD", "accent"), "model": ("MODEL", "accent")}
        spec = chips.get(mode)
        if spec is None:
            self.crumb.set_chip("")
            return
        label, ckey = spec
        # ONE key resolves BOTH hexes. `_derived` (not `self.pal`) because `self.pal` is RAW and `warn_fg`
        # is computed -- while `accent_fg` is authored and raw. derive() returns both kinds, so this call
        # site never has to know which is which, and adding a third chip colour cannot reintroduce the bug.
        # The old `self.pal.get(ckey, self.pal["accent"])` is gone: `ckey` comes from the literal above and
        # is only ever "accent" or "warn", so that default was unreachable -- a defensive get guarding a
        # case that cannot happen reads as caution and is really just noise.
        self.crumb.set_chip(label, self.pal[ckey], self._derived(f"{ckey}_fg"))

    def _journey_crumbs(self, item):
        """The full hub▸journey▸campaign/field trail to a selected JOURNEY-mode tree node (each crumb keyed by
        its payload so :meth:`_on_crumb` can navigate to it). The leaf is where you are; its ancestors are the
        containment chain -- so the breadcrumb tells the whole 'which is which' story, not just the hub name."""
        level_for = {"jset": bc.HUB, "journey": bc.JOURNEY, "jcampaign": bc.CAMPAIGN, "jbare": bc.FIELD}
        chain = []
        node = item
        while node is not None:
            pp = self._payload(node)
            if pp:
                chain.append(bc.Crumb(level_for.get(pp[0], bc.OBJECT), pp[1], pp[2]))
            node = node.parent()
        chain.reverse()
        return chain

    def _summons_changed(self):
        """The Summons tab showed another effect (or a state page): the breadcrumb names it. The tab
        reads its install on a worker, so its selection lands after the tab change that set the crumb."""
        if getattr(self, "crumb", None) is not None and self.tabs.currentWidget() is self.summons_doc:
            self.crumb.set([bc.Crumb("summon", self.summons_doc.crumb_label())])

    def _on_tab_changed(self, _idx=None):
        """Keep the breadcrumb + chip truthful on EVERY tab. Content tabs (Editor/Map) restore the cached
        tree-driven journey▸campaign▸field▸object trail + the selected node's chip; each self-contained doc tab
        (Battle/Save/Build) names what IT edits via its own ``crumb_label()``; Import/Welcome show the project
        context with no edit chip (they don't edit the open doc)."""
        if not hasattr(self, "tabs"):
            return
        w = self.tabs.currentWidget()
        # Behavior / Cutscene edit the SAME document an Editor form may still be holding
        # open. Fold that form in before one of them is shown: its typed values become an edit of
        # their own (one undo step), not something a later fold writes over what the tab changed --
        # or, with a row deleted there, into a different row altogether (review finding P1). A value
        # that will not fold keeps the user on the Editor, the tree's own rule (Problems says why).
        if (w is not None and w in (getattr(self, "behavior_doc", None),
                                    getattr(self, "cutscene_doc", None))
                and not self._commit_active_ck()):
            self.tabs.setCurrentWidget(self.editor_page)    # re-enters this handler for the Editor
            return
        self._refresh_undo_actions()                       # Trace/Floorplan Undo is their own (_local_undo_doc)
        # Direction C: the side panes are the tab's own (panes.TAB_SPECS) -- tree or field switcher on
        # the left; the card, the tab's instruments column, or nothing on the right -- each at the tab's
        # own size. (One tab's column in the Inspector at a time: _mount_tab_instruments unmounts all.)
        self._apply_panes(w)
        if w in (self.editor_page, self.map):
            self.crumb.set(self._content_crumbs)
            self._set_chip(self._content_chip)
            if w is self.editor_page:
                self._sync_editor_room()           # the room beside the form, re-fed on each show
        elif w is self.battle:
            self.crumb.set([bc.Crumb(bc.BATTLE, w.crumb_label())])
            self._set_chip("battle")
        elif w in (self.story_state, self.item_equip):
            self.crumb.set([bc.Crumb(bc.SAVE, w.crumb_label())])
            self._set_chip("save")
            if w is self.story_state:                  # re-read the open project's [[flag]] names on each view
                self._refresh_flag_names()             # so the annotation is current no matter the open/edit order
        elif w is self.build_deploy:
            w.refresh()                                 # re-read the target file on each view (parity with
            self.crumb.set([bc.Crumb("build", w.crumb_label())])   # story_state's _refresh_flag_names) --
            self._set_chip("build")                     # a field-id edit+Save must show up without re-Browse
        elif w is self.models_doc:
            self.crumb.set([bc.Crumb("model", w.crumb_label())])
            self._set_chip("model")
        elif w is self.sounds_doc:                 # the browser names its selection; nothing is edited
            self.crumb.set([bc.Crumb("sound", w.crumb_label())])
            self._set_chip(None)
        elif w is self.summons_doc:                # the browser names the effect it shows
            self.crumb.set([bc.Crumb("summon", w.crumb_label())])
            self._set_chip(None)
        elif w is self.world_doc:                  # the atlas names its scanned folder; no edit chip
            self.crumb.set([bc.Crumb("world", w.crumb_label())])
            self._set_chip(None)
        elif w is self.behavior_doc:               # read-only render of the open field -> no edit chip;
            self._feed_behavior()                  # re-fed on each show so it tracks the open doc
            self.crumb.set([bc.Crumb("behavior", w.crumb_label())])
            self._set_chip(None)
        elif w is getattr(self, "cutscene_doc", None):   # the cutscene doc: re-fed on each show
            self._feed_cutscene()
            self.crumb.set([bc.Crumb("cutscene", w.crumb_label())])
            self._set_chip(None)
        elif w is getattr(self, "floorplan_doc", None):   # self-contained: no _feed_*, no
            self.crumb.set(self._content_crumbs)          # _checkpoint (its undo is DOC-LOCAL),
            self._set_chip(None)                          # and NO disk touch on show
        elif w is getattr(self, "trace_doc", None):   # offer the OPEN field's project for a
            self.crumb.set(self._content_crumbs)      # one-click (or pristine-auto) reopen
            self._set_chip(None)
            tgt = self._behavior_target()
            self.trace_doc.offer_project(self.member_paths.get(tgt) if tgt else None)
        else:                                      # Import / Home -> project context, but no edit-target chip
            self.crumb.set(self._content_crumbs)
            self._set_chip(None)
            if w is self._welcome_tab:              # Home: refresh the 'Currently editing …' line on show
                self._refresh_home_status()
        if hasattr(self, "_rail_segs"):             # Phase 6: keep the rail pointed at the current tab's group
            self._sync_rail()
        self._refresh_insp_empty()                  # the untouched inspector's empty-state is tab-aware (#14)

    def _on_behavior_edit(self, member, label):
        """A Behavior-tab edit landed in the open doc (the doc mutated it in place through
        behaviorscan's pure ops): dirty-dot the member, record ONE undo step whose focus lands
        back on the Behavior tab, and re-feed so the compile note's dirty hint follows the
        real baseline."""
        self._touch(member)
        self._checkpoint(member, label, "behavior")
        self._resync_mounted_form(member)              # an Editor form over the same doc follows it
        self._feed_behavior()

    def _mount_behavior_instruments(self, on):
        """Dock the Behavior doc's Problems/Compile column into the INSPECTOR while that tab
        shows (owner's call -- a third in-doc column starved the ladder of width). The SAME
        widget moves, so a filled compile report survives the tab round-trip; the ordinary
        inspector card hides under it and returns when the tab changes away."""
        doc = getattr(self, "behavior_doc", None)
        if doc is None or getattr(self, "_insp_lay", None) is None:
            return
        w = doc.instruments
        mounted = w.parent() is not None
        if on and not mounted:
            self._card_visible(False)
            self._insp_lay.addWidget(w, 1)
            w.show()
        elif not on and mounted:
            w.hide()                               # hide BEFORE the reparent: a visible widget
            self._insp_lay.removeWidget(w)         # reparented to None flashes as its own OS
            w.setParent(None)                      # window (the ladder's phantom-window lesson);
            self._card_visible(True)               # kept alive by the doc's own reference

    def _on_cutscene_edit(self, member, label):
        """A Cutscene-tab edit landed in the open doc (the doc mutated it in place through
        cutscenescan's pure ops): dirty-dot the member, record ONE undo step whose focus lands
        back on the Cutscene tab (NOT the ``"cutscene"`` token — that is the Editor TREE node's,
        and _goto_focus would yank undo to the wrong surface), and re-feed."""
        self._touch(member)
        self._checkpoint(member, label, "cutscene_tab")
        self._resync_mounted_form(member)              # an Editor form over the same doc follows it
        self._feed_cutscene()

    def _mount_cutscene_instruments(self, on):
        """Dock the Cutscene doc's Problems/Staging column into the INSPECTOR while that tab
        shows — the Behavior contract exactly (the SAME widget moves, so a staging report
        survives the tab round-trip). Mutually exclusive with the behavior column by
        construction: only one of the two tabs can be current."""
        doc = getattr(self, "cutscene_doc", None)
        if doc is None or getattr(self, "_insp_lay", None) is None:
            return
        w = doc.instruments
        mounted = w.parent() is not None
        if on and not mounted:
            self._card_visible(False)
            self._insp_lay.addWidget(w, 1)
            w.show()
        elif not on and mounted:
            w.hide()                               # hide BEFORE the reparent: a visible widget
            self._insp_lay.removeWidget(w)         # reparented to None flashes as its own OS
            w.setParent(None)                      # window (the ladder's phantom-window lesson)
            self._card_visible(True)

    def _mount_trace_instruments(self, on):
        """Dock the Trace doc's session summary into the INSPECTOR while that tab shows (finding
        T41) -- the Cutscene contract exactly: the SAME widget moves, the ordinary inspector card
        hides under it and returns when the tab changes away (_on_tab_changed runs every
        unmount before the one mount, so the card never returns under another tab's column)."""
        doc = getattr(self, "trace_doc", None)
        if doc is None or getattr(self, "_insp_lay", None) is None:
            return
        w = doc.instruments
        mounted = w.parent() is not None
        if on and not mounted:
            self._card_visible(False)
            self._insp_lay.addWidget(w, 1)
            w.show()
        elif not on and mounted:
            w.hide()                               # hide BEFORE the reparent (phantom window)
            self._insp_lay.removeWidget(w)
            w.setParent(None)
            self._card_visible(True)

    def _feed_cutscene(self):
        """Push the OPEN field's parsed dict into the Cutscene doc — BY REFERENCE (the feed
        contract), plus the live ``merged`` lane so staging/storyboard see the scene.toml split."""
        doc = getattr(self, "cutscene_doc", None)
        if doc is None:
            return
        member = self._behavior_target()
        held = self._cutscene_unsaved()
        if held is not None and member != held.shown_field()[0]:
            # THE guard, at the feed: whatever moved the selection (a click _on_select refused, a
            # Ctrl+click that cleared it, a caller that selected with signals off), feeding another
            # field -- or none -- closes the panel holding the typing. The tab keeps its field.
            self._cutscene_holds_switch()
            member = held.shown_field()[0]
        fd = self._safe_doc(member) if member else None
        if fd is None:
            doc.show_none()
            return
        path = self.member_paths.get(member)
        doc.show_field(member, fd.data, path, dirty=member in set(self._dirty_members()),
                       merged_fn=fd.merged, readonly_reason=protected_reason(path) if path else None)

    # -- the Cutscene doc's unapplied typing: asked before a field switch, an undo, a project switch
    #    and a close (GUI audit: the shell never asked, and each of those closed the step editor) --
    def _cutscene_unsaved(self):
        """The Cutscene doc while it holds typing Apply has not committed (its step editor or its scene
        settings card), else None. Always a field of the project open here: every project switch
        (open_campaign / open_field / open_journey, _close_project) clears the doc once
        _maybe_prompt_unsaved has asked about the typing. A path test stood in for that and could not
        tell a REOPENED project from the one still open: its typing came back after the author agreed
        to lose it, and an Apply then went into a buffer no Save writes (GUI audit review)."""
        doc = getattr(self, "cutscene_doc", None)
        if doc is None or not doc.has_unsaved() or doc.shown_field()[0] is None:
            return None
        return doc

    def _forget_cutscene_typing(self):
        """A project switch went ahead: the field the Cutscene tab showed is closed, and its unapplied
        typing with it (the author answered _maybe_prompt_unsaved's question). Close project's rule."""
        doc = getattr(self, "cutscene_doc", None)
        if doc is not None:
            doc.show_none()

    def _cutscene_refuses(self, doing):
        """Say why ``doing`` waits: in the panel holding the typing, and on the status bar (any tab)."""
        doc = self.cutscene_doc
        doc.say_unsaved()
        what = doc.unsaved_what()
        self.statusBar().showMessage(
            f"{doing} waits: the Cutscene tab holds changes to {doc.shown_field()[0]} that are not "
            f"applied ({what}). Apply them there, or close {what} to drop them.", 10000)

    def _cutscene_holds_switch(self) -> bool:
        """A tree (or switcher) pick of ANOTHER field while the Cutscene tab holds unapplied typing: put
        the highlight back on the row it came from and say why. Any tab: a hidden Cutscene tab is fed
        the new field the moment it shows, which closed the step editor just the same."""
        doc = self._cutscene_unsaved()
        member = doc.shown_field()[0] if doc is not None else None
        if doc is None or self._behavior_target() == member:
            return False
        self._cutscene_refuses("Switching fields")
        ref = getattr(self, "_sel_shown", None)
        self._restore_tree_selection(ref if ref and ref[0] == member else (member, "field", None))
        return True

    def _cutscene_drops(self, member, data, doing, focus=None) -> bool:
        """An undo / redo restoring ``data`` into ``member`` would throw the Cutscene tab's unapplied
        typing away (the doc judges: another field, a step it cannot find again, a rebuilt settings
        card): refuse it and say why. A history step the typing survives goes ahead. ``focus``: the
        record's; only a Cutscene-tab edit's (``cutscene_tab``) moves the doc's scene (_goto_focus)."""
        if self._cutscene_would_drop(member, data, focus) is None:
            return False
        self._cutscene_refuses(doing)
        return True

    def _cutscene_would_drop(self, member, data, focus=None):
        """The question :meth:`_cutscene_drops` asks, without its answer: the Cutscene doc when putting
        ``data`` in ``member``'s place would throw its unapplied typing away, else None. For a gesture
        that already asks the author something (a delete), so the question can name the typing too."""
        doc = self._cutscene_unsaved()
        if doc is None or not doc.drops_unsaved(member, self.member_paths.get(member), data,
                                                follows=focus == "cutscene_tab"):
            return None
        return doc

    def _cutscene_drops_in_place(self, member, data):
        """:meth:`_cutscene_would_drop` for a gesture that rewrites ``member``'s buffer IN PLACE and
        moves no selection -- a reload from disk, a delete: the Cutscene doc when its unapplied typing
        is ``member``'s and ``data`` would throw it away, else None. Another field's typing is never
        touched by such a gesture (the tab keeps the field it holds, _feed_cutscene), and the doc's own
        answer for another field is the UNDO answer -- "always", because an undo selects that field --
        so it is not asked: a reload of TRAIL was refused, or asked about, for GLADE's typing, and a
        No left TRAIL's buffer stale but marked in sync with the file (GUI audit review)."""
        doc = self._cutscene_unsaved()
        if doc is None or doc.shown_field()[0] != member:
            return None
        return self._cutscene_would_drop(member, data)

    def _cutscene_reload_waits(self, member, data) -> bool:
        """A reload of ``member`` to ``data`` (the file as it is on disk now) would throw away the
        Cutscene tab's unapplied typing on that field: refuse it and say why (True)."""
        if self._cutscene_drops_in_place(member, data) is None:
            return False
        self._cutscene_refuses(f"Reloading {member} from disk")
        return True

    def _reload_waits_words(self, member) -> str:
        """A Problems row's reason for a save whose reload waited (:meth:`_save_member`'s ``"waits"``):
        what the author chose, and what holds it."""
        doc = self._cutscene_unsaved()
        what = doc.unsaved_what() if doc is not None else "the open step"
        return (f"its file changed on disk and was not reloaded: the Cutscene tab holds changes to "
                f"{member} that are not applied ({what}), and the reload would drop them. Apply them "
                f"there, or close {what} to drop them, then save again")

    def _open_member_toml(self, member):
        """The 'Open the .toml' door — every key a form doesn't reach is authorable there."""
        p = self.member_paths.get(member)
        if p is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    def _behavior_target(self):
        """The field member the Behavior tab renders: the tree selection's owning field, else the
        loose field. None => the doc shows its 'select a field' guide."""
        items = self.tree.selectedItems() if getattr(self, "tree", None) is not None else []
        if items:
            fi = self._ancestor_field(items[0])
            p = self._payload(fi) if fi is not None else None
            if p:
                return p[1]
        return self._loose

    def _feed_behavior(self):
        """Push the OPEN field's parsed dict into the Behavior doc. In-memory when the member is
        already open; a never-opened member loads through the Inspector's own `_safe_doc` lane
        (one toml, cached). The doc itself never reads files -- this is its only feed."""
        doc = getattr(self, "behavior_doc", None)
        if doc is None:
            return
        member = self._behavior_target()
        fd = self._safe_doc(member) if member else None
        if fd is None:
            doc.show_none()
            return
        path = self.member_paths.get(member)
        doc.show_field(member, fd.data, path, dirty=member in set(self._dirty_members()),
                       readonly_reason=protected_reason(path) if path else None)

    def _place_members_by_donor(self):
        """``{donor real-field id -> open member name}`` across the open project — which real rooms
        are already forked here. Feeds the field-card picker's 'Place content on this field'
        (click-authoring §5 call site 2); first fork of a donor wins on a duplicate."""
        out = {}
        from .. import build
        for member in (getattr(self, "member_paths", None) or {}):
            fd = self._safe_doc(member)
            if fd is None:
                continue
            d = build.donor_field_id(fd.data)
            if d is not None:
                out.setdefault(d, member)
        return out

    def open_place_for_member(self, member):
        """Open ``member`` on the Editor with its room in the PLACE tool -- the field cards' "Place
        content on this field" and Ctrl-K's "Place content". (It used to jump to the Place tab, which
        retired into the Editor's room: direction B rung 2.) Selects the member's tree row so the room
        is fed that field, then arms the tool."""
        node = getattr(self, "_member_items", {}).get(member)
        if node is not None and self.tree.currentItem() is not node:
            self.tree.setCurrentItem(node)
            if self._behavior_target() != member:  # the switch was refused (the Cutscene tab's unapplied
                return                             # typing, a bad form value) and said why: Place armed
        #                                            on the field still shown would drop content there
        self.tabs.setCurrentWidget(self.editor_page)   # fires _on_tab_changed -> _sync_editor_room
        self.editor_room.tools.set_current("place")
        self.statusBar().showMessage(f"Place — click {member}'s art to drop content", 4000)

    def _on_room_edit(self, member, label):
        """An edit made on the EDITOR's room: Place's whole contract (checkpoint, tree rebuild, the
        mounted form re-synced to its row, every room re-fed), but its undo lands back on the Editor,
        on the form that was open beside the room when the edit was made."""
        ctx = self._save_ctx
        focus = (ctx["key"] if ctx and ctx.get("member") == member and ctx.get("key")
                 else "editor_room")
        self._on_place_edit(member, label, focus=focus)

    def _place_on_current(self):
        """Ctrl-K's "Place content": the field showing, on the Editor, its room in the Place tool."""
        member = self._behavior_target()
        if member:
            self.open_place_for_member(member)
        else:
            self.tabs.setCurrentWidget(self.editor_page)

    def _on_place_edit(self, member, label, focus="editor_room"):
        """A Place-tab drop landed in the open doc (the doc mutated it in place through
        placedoc's pure ops): dirty-dot the member, record ONE undo step whose focus lands back
        on the Place tab, rebuild the member's object rows (a drop ADDS a tree row — the
        Behavior precedent never did), and re-feed so the new marker shows."""
        self._touch(member)
        self._checkpoint(member, label, focus)
        if member in getattr(self, "_member_items", {}):
            mi = self._member_items[member]
            cur = self.tree.currentItem()              # a CHILD row is about to be rebuilt away; the
            on_child = (cur is not None and cur is not mi          # member row itself survives, and a
                        and self._ancestor_field(cur) is mi)       # selection parked there must stay put
            self.tree.blockSignals(True)
            self._refresh_objects(member)
            had = self._save_ctx
            self._resync_mounted_form(member)          # the Editor form behind this tab follows its row
            ctx = self._save_ctx                       # ...and the tree lands back on that row (the
            if on_child and ctx and ctx.get("member") == member:   # rebuilt rows are NEW items; signals
                it = self._object_item(member, ctx["key"])   # are blocked, so nothing re-mounts or folds)
                if it is not None:
                    self.tree.setCurrentItem(it)
            self.tree.blockSignals(False)
            if on_child and had and had.get("member") == member and self._save_ctx is None:
                # its row was deleted on the art: land on that list's group row, UNblocked, so the
                # Inspector, breadcrumb and Editor stop describing a row that no longer exists
                node = (self._object_item(member, had["section"], kind="group")
                        or self._member_items.get(member))
                if node is not None:
                    self.tree.setCurrentItem(node)
        else:
            self._resync_mounted_form(member)
        self._feed_place()                             # (re-renders the Inspector too, P30)

    def _feed_place(self):
        """Re-feed the Editor's room from the OPEN field -- the one room since the Place tab retired into
        it (direction B rung 2) -- and re-render the Inspector card beside the tree over the same doc.
        The room's own feed contract is :meth:`_sync_editor_room` (in-memory when open; the
        Inspector's `_safe_doc` lane otherwise; the room itself reads no files to be fed)."""
        self._sync_editor_room()                       # the room, its Blender overlay (P2), its map
        member = self._behavior_target()
        if member is None or self._safe_doc(member) is None:
            return
        # the Inspector beside the tree re-reads the same doc (its CONTENTS tally said '1 NPC'
        # while the tree said 'Props (1)', finding P30). HERE, not in _on_place_edit: an undo of a
        # drop reaches Place only through this feed. Render-only, the _on_thumb_ready precedent:
        # _inspect rewrites the card and commits nothing.
        cur = self.tree.currentItem()
        fa = self._ancestor_field(cur) if cur is not None else None
        if fa is not None and self._payload(fa)[1] == member:
            self._inspect(cur, self._payload(cur), member)

    def _sync_editor_room(self):
        """DIRECTION B: the Editor's page shows the selected row's FIELD as its room, beside the form,
        with that row drawn selected. Fed like the Place tab (the open doc's dict by reference, the
        Blender scene overlay, no disk here); its art then loads ITSELF off the GUI thread (rung 1,
        PlaceDoc.autoload), and the field's top-down map stands in until it lands -- or for good, on a
        field Place refuses. Anything else this page mounts (a campaign, a journey, nothing selected, a
        field with nothing to draw) gets the whole width back."""
        room = getattr(self, "editor_room", None)
        if room is None:
            return
        member = self._behavior_target()
        fd = self._safe_doc(member) if member else None
        if fd is None:
            room.show_none()
            room.hide()
            return
        room.show_field(member, fd.data, self.member_paths.get(member),
                        dirty=member in set(self._dirty_members()),
                        scene=self._place_scene(member, fd))
        ctx = self._save_ctx
        key = ctx["key"] if ctx and ctx.get("member") == member else None
        room.select_key(key)
        drawn = self._feed_room_map(member, key)
        # a field Place refuses (a bundled example, an unsaved doc) still SHOWS where things stand -- its
        # map, with the refusal said above it; only a field with nothing to draw gives the form the page
        show = room._blocked is None or drawn
        room.setVisible(show)
        if show and not self._room_dragged:
            QTimer.singleShot(0, self._size_room_split)   # once the page (and the form) are laid out

    def _feed_room_map(self, member, key) -> bool:
        """The stand-in map's feed: the field's floor and every placed row, north up, with the open row
        picked -- from the document alone (the Inspector map's own inputs), so it needs neither the art
        nor the install. True when there is anything to draw. Never breaks the page: a field whose floor
        or camera cannot be read is drawn with what can be."""
        rm = getattr(self, "room_map", None)
        if rm is None:
            return False
        marks, floor, frame, crowds, reaches = [], [], None, [], {}
        try:
            doc = self._safe_doc(member)
            if doc is not None:
                marks = fieldrefs.sketch(doc.data, self._scene_positions(member))
                floor = list(self._floor_tris(member) or [])
                if marks or floor:
                    frame = self._screen_frame(member, self._room_middle(marks, floor))
                    crowds = self._crowds(member)
                    from .. import crowding
                    reaches = {s.key: s.reach for s in crowding.standers(
                        doc.data, self._scene_positions(member), self._member_dir(member)) if not s.player}
        except Exception:                               # noqa: BLE001 -- a map, never a broken page
            pass
        rm.set_room(marks, floor, frozenset(m.key for m in marks if key and m.key == key), "", frame,
                    crowds=crowds, reaches=reaches)
        return bool(marks or floor)

    def _size_room_split(self):
        """The form's share beside the room: ``panes.room_form_width`` in text units the first time the
        room shows, and never narrower than the form ON SCREEN -- the NPC and Player forms carry fixed
        parts (the dialogue window's preview) that cannot shrink, and a form cut under its floor scrolls
        sideways with its inputs clipped. So the column GROWS to each form that needs it and never
        shrinks on its own (the room would jump on every click). Once the author drags the divider it
        is theirs, and this never touches it again."""
        if self._room_dragged or self.editor_room.isHidden():
            return
        sizes = self._room_split.sizes()
        total = sum(sizes)
        if total < 200:                                   # not laid out yet: the next show will do it
            return
        ch = self.doc_scroll.fontMetrics().averageCharWidth()
        sc = self.doc_scroll
        over = sc.width() - sc.viewport().width()         # its frame, margins and bar, as laid out now
        if not sc.verticalScrollBar().isVisible():
            over += sc.verticalScrollBar().sizeHint().width()   # ...and the bar a longer form will show
        floor = self.doc_host.minimumSizeHint().width() + max(0, over)
        form = _panes.room_form_width(total, ch, floor)
        if self._room_sized and form <= sizes[1]:
            return                                        # it fits: never shrink under the author
        self._room_split.setSizes([max(0, total - form), form])
        self._room_sized = True

    def _fold_for_room(self) -> bool:
        """Fold the form beside the room before a gesture on the room reaches it. The form holds its
        row's values in text boxes; an unfolded edit there would be written back OVER whatever the room
        changes (a dragged position, a deleted row) by the next fold -- the P1 class, which the tabs
        cure by folding on the way in. Here the two share a page, so every gesture is that way in. A
        value that will not fold keeps the room waiting (Problems says why), never a lost edit."""
        ctx = self._save_ctx
        if not ctx or ("mounted" in ctx and read(ctx["getters"]) == ctx["mounted"]):
            return True                                # nothing typed: nothing to fold
        if self._commit_active_ck():
            self._sync_editor_room()                   # what was typed shows on the art first
            return True
        self.editor_room._refresh("Fix the form's invalid value first (see Problems) — the room "
                                  "would change a row the form still holds.", "warn")
        return False

    def _place_scene(self, member, fd):
        """The parsed scene.toml the build would overlay on ``member`` right now, or None. Found
        where the build finds it (``[scene] file``, else the sibling -- FieldDoc.load's resolver)
        and re-read when its mtime moves, like the Editor's scene banner: a Blender re-export
        reaches Place on its next feed, not only on reopen (``fd.scene_data`` is the open-time
        copy)."""
        from ..editor.model import _find_scene_path
        path = self.member_paths.get(member)
        sp = _find_scene_path(Path(path), fd.data) if path else None
        try:
            mtime = sp.stat().st_mtime
        except (OSError, AttributeError):
            return None
        cache = self.__dict__.setdefault("_place_scene_cache", {})
        hit = cache.get(str(sp))
        if hit is not None and hit[0] == mtime:
            return hit[1]
        try:
            import tomllib
            sd = tomllib.loads(sp.read_text(encoding="utf-8"))
        except Exception:                                   # noqa: BLE001 -- malformed: nothing to overlay
            sd = None
        cache[str(sp)] = (mtime, sd)
        return sd

    # ---- the Trace lane and the project that is OPEN here (review finding T38) ----
    # A Trace regenerate rewrites <name>.field.toml IN PLACE, merging with the file ON DISK, while
    # this window may hold that same file as an open, editable buffer. Two things must then be
    # true, and neither used to be: the merge must not run while the buffer has edits the disk has
    # not seen (they would be left out of the regenerate and later saved back OVER it), and the
    # buffer must not outlive the rewrite (Save All then writes the old file back -- the session's
    # new doors, events and camera gone, the regenerated walkmesh kept, so floor and camera no
    # longer agree).

    def _member_for_path(self, path):
        """The open member whose field.toml IS ``path``, or None when that file is not open here."""
        for member, p in (getattr(self, "member_paths", None) or {}).items():
            try:
                if os.path.samefile(p, path):
                    return member
            except OSError:
                if os.path.normcase(os.path.abspath(str(p))) == os.path.normcase(os.path.abspath(str(path))):
                    return member
        return None

    def _fold_form_of(self, member) -> bool:
        """Fold the mounted Editor form IF it is ``member``'s (a half-typed form is an edit of that
        field). False only when it is that member's and will not fold. A form on ANOTHER member is
        none of this field's business: folding it here blamed a clean field for someone else's
        bad value, and a "No" to the question that followed kept this field's stale buffer."""
        ctx = self._save_ctx
        if not ctx or ctx.get("member") != member:
            return True
        return self._commit_active_ck()

    def _trace_can_generate(self, toml):
        """Asked by the Trace tab before EVERY Generate: a refusal sentence, or None to proceed.
        Refuses while the target file is open here with edits the disk has not seen (its own
        pending form counts -- it is folded first, the way Save All and Check fold it). "Edits"
        means the buffer DIFFERS from the last save: a field merely touched and put back by hand
        is clean, and Save All (which writes only real differences) could never clear a refusal
        that counted it."""
        busy = (getattr(self, "proc", None) is not None
                and self.proc.state() != QProcess.ProcessState.NotRunning)
        if not busy:                               # a job in flight keeps ITS record: a second click
            self._trace_launch = None              # (which starts nothing) must not rewrite or drop it
        member = self._member_for_path(toml)
        if member is None or member not in self._docs:
            return None
        if not self._fold_form_of(member):
            return (f"{member} has an invalid value in its open Editor form — fix it (see Problems), "
                    f"then Generate.")
        if member in self._dirty_members():
            return (f"{member} has unsaved edits — Save All first (Ctrl+Shift+S). Generate merges "
                    f"with the file on disk, so unsaved edits would be left out of it and then "
                    f"saved back over it.")
        # what this window had saved when the job was let go: a save DURING the job moves it, and
        # then neither the file nor the buffer can be trusted to hold both writes (_trace_regenerated)
        if not busy:
            self._trace_launch = (member, copy.deepcopy(self._clean.get(member)))
        return None

    def _trace_regenerated(self, toml):
        """A Trace regenerate of ``toml`` FINISHED (clean or not -- the job writes before it
        reports, so the exit code does not say whether the file moved; the disk does). Reload it
        if it is open here and no longer what this window last read or wrote. Edits made while the
        job ran are never dropped without asking. Whatever happens to the buffer, every tab's
        view of that field is rebuilt: the job may have replaced walkmesh.obj and the art under a
        toml that came out identical, and Place's surface and the staging mesh are read from those."""
        launch, self._trace_launch = getattr(self, "_trace_launch", None), None
        if getattr(self, "editor_room", None) is not None:
            self.editor_room.forget_surface(toml)
        member = self._member_for_path(toml)
        if member is None or member not in self._docs:
            return                                     # not open (or never loaded): the next read is fresh
        try:
            on_disk = FieldDoc.load(self.member_paths[member]).data
        except Exception:                              # noqa: BLE001 -- unreadable: _reload_member says so
            on_disk = None
        saved_mid_job = (launch is not None and launch[0] == member
                         and launch[1] != self._clean.get(member))
        if on_disk is not None and on_disk == self._clean.get(member) and not saved_mid_job:
            self._docs[member].adopt_disk()            # the job rewrote the same data: not a hand edit
            self._forget_field_floor(member)           # the toml did not move; its floor and art may have
            return
        name = Path(toml).name
        dirty = not self._fold_form_of(member) or member in self._dirty_members()
        # the Cutscene tab's unapplied typing a reload would drop: named in the same question (it used
        # to go with the reload unasked -- GUI audit), never a second question after this one. Only
        # THIS field's typing: a reload of another field leaves the tab's field as it is
        held = self._cutscene_drops_in_place(member, on_disk) if on_disk is not None else None
        if dirty or held is not None:
            typing = (f"the Cutscene tab holds changes to {member} that are not applied "
                      f"({held.unsaved_what()})" if held is not None else "")
            if dirty and typing:
                why, drop = f"{member} had unsaved edits here, and {typing}", "drop both"
            elif dirty:
                why, drop = f"{member} had unsaved edits here", "drop those edits"
            else:
                why, drop = typing, "drop those changes"
            if not self._confirm(
                    "Regenerated on disk",
                    f"Trace regenerated {name} while {why}.\n\n"
                    f"Reload it from disk and {drop}?\n\n"
                    f"No keeps your edits — but saving them will overwrite the regenerated file."):
                self._docs[member].adopt_disk()        # the author chose: the next Save overwrites, as promised
                self._forget_field_floor(member)
                self._show_problems(
                    fb.Verdict(fb.WARN, f"{member}: kept your unsaved edits over a regenerated file",
                               f"{name} on disk is the regenerated one; Save All will overwrite it"), [])
                return
        if held is not None:
            self._reload_member(member, typing_settled=True)   # the question above named it: a Yes is consent
        else:
            self._reload_member(member)
        if saved_mid_job:                              # the two writers raced: say so, never guess
            self._show_problems(
                fb.Verdict(fb.WARN, f"{member} was saved while Trace was regenerating it",
                           f"one of the two may have overwritten the other — {name} was reloaded "
                           f"from disk; check it, then Regenerate again"), [])

    def _forget_field_floor(self, member):
        """The job may have replaced walkmesh.obj and the art while the DOCUMENT stayed as it was
        (the toml came out identical, the job failed, or the author kept their edits). Drop only
        what was read from those files -- Place's armed room, the Cutscene staging mesh, the
        Behavior sweep mesh. Nothing the author typed is touched: an open step editor, a
        selection and a simulation all describe a document that did not move."""
        pd = getattr(self, "editor_room", None)
        if pd is not None and getattr(pd, "_member", None) == member:
            pd.show_none()                             # (the room holds no typed text: just the old room)
        self._feed_place()
        cd = getattr(self, "cutscene_doc", None)
        if cd is not None and getattr(cd, "_member", None) == member:
            cd._reset_stage()
        bd = getattr(self, "behavior_doc", None)
        if bd is not None and getattr(bd, "_member", None) == member:
            bd._reset_sweep()

    def _refresh_field_tabs(self, member):
        """``member``'s buffer was REPLACED (a reload from disk): drop what the three tabs read
        from its old floor and art, then feed them the new buffer. The Cutscene and Behavior tabs
        are fed, not blanked: each rebinds what it has open against the new document by itself (a
        step editor whose step is still there keeps the line being typed; one whose step is gone
        closes). Cheap by contract (the feeds read no disk)."""
        self._forget_field_floor(member)
        self._feed_behavior()
        self._feed_cutscene()
        self._feed_place()

    def _reload_member(self, member, *, typing_settled=False) -> bool:
        """Replace ``member``'s buffer with its file AS IT IS ON DISK NOW (an out-of-band writer
        moved it), and make every surface that showed the old buffer follow: the mounted form, the
        tree rows, the three doc tabs' per-field state. The member's undo history goes too -- each
        step is a snapshot of the WHOLE pre-rewrite document, so one Undo and a Save All would
        write the old file back as surely as the stale buffer did. Stays on the current tab.

        The Cutscene tab's unapplied typing on THIS field is asked about like an undo's: a reload it
        could not follow (its step gone from the file, its settings card rebuilt) waits and says why --
        the file stays as it is on disk and the buffer as it was, so the next Save meets the
        changed-on-disk question. Another field's typing is not touched by this reload, so it is not
        asked about (:meth:`_cutscene_drops_in_place`). ``typing_settled``: the caller's own question
        already named the typing, so the author's Yes was consent to drop it."""
        try:
            doc = FieldDoc.load(self.member_paths[member])
        except Exception as e:                         # noqa: BLE001
            self._show_problems(fb.Verdict(fb.ERROR, f"Could not reload {member} from disk"),
                                [fb.Problem(fb.ERROR, str(e))])
            return False
        if not typing_settled and self._cutscene_reload_waits(member, doc.data):
            return False
        item = self.tree.currentItem()
        fa = self._ancestor_field(item) if item is not None else None
        on_member = fa is not None and (self._payload(fa) or (None, None))[1] == member
        sel = None
        if on_member and item is not fa:
            p = self._payload(item)
            if p and p[0] in ("object", "group"):
                sel = (p[0], p[2])                     # the row to land back on (rebuilt rows are NEW items)
        if self._save_ctx and self._save_ctx.get("member") == member:
            self._clear_doc()                          # its getters read a form built from the old rows
        self._docs[member] = doc
        self._clean[member] = copy.deepcopy(doc.data)
        self._note_clean_rows(member)
        self._touched.discard(member)
        self._undo_stack[:] = [r for r in self._undo_stack if r.member != member]
        self._redo_stack[:] = [r for r in self._redo_stack if r.member != member]
        self._seed_undo_base(member)
        self._logic_maps.pop(member, None)
        self._scene_names.pop(member, None)
        mi = getattr(self, "_member_items", {}).get(member)
        if mi is not None and not (mi.childCount()
                                   and (self._payload(mi.child(0)) or (None,))[0] == "__lazy__"):
            self.tree.blockSignals(True)               # (a never-expanded member reads fresh on expand)
            self._refresh_objects(member)
            self.tree.blockSignals(False)
        self._refresh_dirty_marks()
        self._refresh_undo_actions()
        if on_member and mi is not None:
            node = (self._object_item(member, sel[1], kind=sel[0]) if sel else None) or mi
            if self.tree.currentItem() is node:
                self._on_select()                      # selection unchanged -> remount manually
            else:
                self.tree.setCurrentItem(node)         # -> _on_select remounts + re-feeds the showing tab
        self._refresh_field_tabs(member)
        self.statusBar().showMessage(f"{member} reloaded from disk — Trace regenerated it", 5000)
        self._say_scene_error(member, doc)
        return True

    def _activate_group(self, gi, *, switch=True):
        """Show workspace group ``gi``'s tabs (hiding the rest) + check its rail segment. ``switch`` True (a
        rail click) moves to the group's first tab when the current tab isn't in it; ``switch`` False (a sync
        from a programmatic tab change) keeps the current tab. Guarded against re-entrancy."""
        if self._rail_busy or not (0 <= gi < len(self._rail_groups)):
            return
        self._rail_busy = True
        try:
            members = self._rail_groups[gi][1]
            for i in range(self.tabs.count()):
                self.tabs.setTabVisible(i, self.tabs.widget(i) in members)
            for j, seg in enumerate(self._rail_segs):
                seg.setChecked(j == gi)
            if switch and self.tabs.currentWidget() not in members:
                self.tabs.setCurrentWidget(members[0])
        finally:
            self._rail_busy = False

    def _group_of(self, widget):
        """The rail-group index containing ``widget`` (a tab page), or None."""
        for gi, (_name, members) in enumerate(self._rail_groups):
            if widget in members:
                return gi
        return None

    def _sync_rail(self):
        """Point the rail at whatever tab is now current -- so ANY setCurrentWidget (Ctrl-K, a cross-tab jump,
        Close→Home) reveals that tab's group + checks its segment. A no-op while a group activation is running."""
        if self._rail_busy or not hasattr(self, "_rail_segs"):
            return
        gi = self._group_of(self.tabs.currentWidget())
        if gi is not None:
            self._activate_group(gi, switch=False)

    def _on_tree_double(self, item, _col=0):
        """Double-click = explicit 'open': a field/object -> the Editor; a campaign/journey root -> the Map;
        a journey member campaign -> open it; the journey root row (when a journey is loaded) -> the overview."""
        p = self._payload(item)
        if not p:
            return
        kind = p[0]
        if kind == "undef_spatial":                # define a scene-placed entity: create its field.toml row
            fa = self._ancestor_field(item)
            if fa is not None:
                section, nm = p[2].split(":", 1)
                self._add_list_item(self._payload(fa)[1], section, name=nm)
            return
        if kind == "jcampaign":                    # drill from the journey into a member campaign (editable)
            self._open_member_campaign(p[2])
            return
        if kind == "journey" and self.plan is not None:   # the journey row above a drilled-in campaign -> back
            if self.manifest is not None:
                self._back_to_journey()
            elif self._journey_label_path is not None:    # opened the campaign directly -> jump UP to its journey
                self.open_journey(self._journey_label_path)
            return
        if kind in ("jset", "journey", "jbare"):   # journey-mode rows -> the overview doc
            self.tabs.setCurrentWidget(self.editor_page)
            return
        self.tabs.setCurrentWidget(self.map if kind == "campaign" else self.editor_page)

    def _open_current_tree_item(self):
        """Enter on the focused tree row = open it (the keyboard equivalent of a double-click)."""
        item = self.tree.currentItem()
        if item is not None:
            self._on_tree_double(item)

    # ---- command palette (Ctrl-K) ----
    def _command_index(self):
        """The palette's entries: named commands + every navigable node currently in the tree (members
        always; a field's objects once it's been expanded)."""
        cmds = [
            ("New Field…", "command", self.on_new_field),
            ("Trace a photo…", "command", lambda: self.tabs.setCurrentWidget(self.trace_doc)),
            ("New Campaign…", "command", self.on_new_campaign),
            ("New Journey…", "command", self.on_new_journey),
            ("Open Journey…", "command", self.on_open_journey),
            ("Open Campaign…", "command", self.on_open_campaign),
            ("Open Field…", "command", self.on_open_field),
            ("Open Save…", "command", self._open_save),
            ("Check", "command", self.on_check),
            ("Lint (CLI)", "command", self.run_cli_lint),
            ("Browse catalog (Info Hub)", "command", self._open_catalog),
            ("Fork FF9 regions…", "command", self._fork_ff9_regions),
            ("What changed since my last deploy?", "command", self._open_drift),
            ("Find in Output (Ctrl+F)", "command", lambda: self._open_find()),
            ("Copy the last job's output", "command", self._copy_last_job),
            ("Undo", "command", self._undo),
            ("Redo", "command", self._redo),
            ("Save All fields", "command", self._save_all),
            ("Go to Editor", "view", lambda: self.tabs.setCurrentWidget(self.editor_page)),
            ("Go to Map", "view", lambda: self.tabs.setCurrentWidget(self.map)),
            ("Go to Story State", "view", lambda: self.tabs.setCurrentWidget(self.story_state)),
            ("Go to Item & Equip", "view", lambda: self.tabs.setCurrentWidget(self.item_equip)),
            ("Go to Models", "view", lambda: self.tabs.setCurrentWidget(self.models_doc)),
            ("Go to Sounds (hear and name every sound)", "view",
             lambda: self.tabs.setCurrentWidget(self.sounds_doc)),
            ("Go to Summons (look inside a stock summon)", "view",
             lambda: self.tabs.setCurrentWidget(self.summons_doc)),
            ("Go to Build & Deploy", "view", lambda: self.tabs.setCurrentWidget(self.build_deploy)),
            ("Go to Import", "view", lambda: self.tabs.setCurrentWidget(self.import_field)),
            ("Go to Co-op", "view", lambda: self.tabs.setCurrentWidget(self.coop_doc)),
            ("Go to World (overworld atlas)", "view", lambda: self.tabs.setCurrentWidget(self.world_doc)),
            ("Go to Behavior (NPC AI ladders)", "view",
             lambda: self.tabs.setCurrentWidget(self.behavior_doc)),
            ("Go to Cutscene (scenes & storyboard)", "view",
             lambda: self.tabs.setCurrentWidget(self.cutscene_doc)),
            ("Place content on the art (the Editor's room)", "view", self._place_on_current),
            ("Go to Trace (turn a photo into a field)", "view",
             lambda: self.tabs.setCurrentWidget(self.trace_doc)),
            ("Go to Floorplan (draw a multi-room dungeon)", "view",
             lambda: self.tabs.setCurrentWidget(self.floorplan_doc)),
            ("Deploy now (F9)", "command", self._deploy_now),
            ("Toggle beginner mode (Guided / Full)", "command", self._toggle_guided),
            ("Toggle density (Comfortable / Compact)", "command", self._toggle_density),
            ("Toggle motion (animations on / off)", "command", self._toggle_motion),
            # One row per theme, generated from the registry -- an 8th palette costs nothing here. The
            # `m=mode` default arg is load-bearing: a bare `lambda: self._set_theme(mode)` closes over the
            # LOOP VARIABLE, so every row would apply the last theme.
            *[(f"Theme: {label}", "command", lambda m=mode: self._set_theme(m))
              for mode, label in THEME_CHOICES],
            ("Setup & health…", "command", self._open_setup),
            ("Preferences…", "command", self._open_preferences),
            ("Check for updates…", "command", self._open_update_dialog),
            ("About Dream World IX", "command", self._open_about),
        ]
        pt_member = self._paint_template_target()
        if pt_member:                              # only a field with a [camera] can be projected
            cmds.insert(8, (f"Paint template for {pt_member} (trace-over art layers)…", "command",
                            lambda m=pt_member: self._paint_template_member(m)))
        if self.plan is not None and self.campaign_path is not None:
            cmds.insert(2, ("Add field to campaign…", "command", self.on_add_field))
        if self.manifest is not None:
            cmds.insert(2, ("Add journey to hub…", "command", self.on_add_journey_row))
            if any(j.campaigns for j in self.manifest.journeys):
                cmds.insert(3, ("Add region to arc…", "command", self.on_add_region_to_arc))
                cmds.insert(4, ("Fill entry from forks…", "command", self.on_reconcile_journey))
        for e in prefs.recent():                       # 'Reopen X' rows -- the same list as Home's Recent
            cmds.append((f"Reopen {self._recent_display(e)} — {e['kind']} · {_snip(e['path'], 48)}",
                         "recent", lambda k=e["kind"], p=e["path"]: self._open_recent(k, p)))
        cmds.append(("Show the Get started guide", "learn", self._show_getstarted))
        cmds.append(("Hide the Get started guide", "learn", self._hide_getstarted))
        cmds.append(("How it all fits (concept map)", "learn", self._show_concept_map))
        for c in concepts.all_concepts():              # 'What is X?' -> a plain-language concept card (Phase 5)
            cmds.append((f"What is {c.title}?", "learn", lambda _c=c: self._show_concept(_c)))
        content = []

        def walk(item):
            p = self._payload(item)
            if p and p[0] in ("jset", "jcampaign", "journey", "campaign", "field", "object", "group"):
                content.append((self._palette_label(item, p), p[0], lambda it=item: self._goto_tree(it)))
            for i in range(item.childCount()):
                walk(item.child(i))
        for i in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(i))
        return cmds + content

    def _palette_label(self, item, p):
        fa = self._ancestor_field(item)
        if fa is not None and item is not fa:                # an object -> qualify it with its field
            parent = item.parent()
            pp = self._payload(parent) if parent is not None else None
            if pp and pp[0] == "group":                      # ...and its GROUP, else unnamed entries are
                grp = pp[1].split(" (")[0]                   # ambiguous ("#0" could be any list's row 0)
                return f"{self._payload(fa)[1]} ▸ {grp} ▸ {p[1]}"
            return f"{self._payload(fa)[1]} ▸ {p[1]}"
        return p[1]

    def _goto_tree(self, item):
        self.tree.setCurrentItem(item)
        fa = self._ancestor_field(item)
        if fa is not None and self._behavior_target() != self._payload(fa)[1]:
            return                                           # the pick was refused, and said why: an
        #                                                      "open" would act on the field still shown
        self.tree.scrollToItem(item)
        self._on_tree_double(item)                           # palette nav = explicit open -> switch tab

    def _open_palette(self):
        from .palette import CommandPalette
        self._exec_and_free(CommandPalette(self, self._command_index(), self.pal))   # its row runs inside exec

    def _open_catalog(self):
        """Open the Info Hub as a SECTIONED LIBRARY (`CatalogLibrary`): a category sidebar with counts, a
        per-section searchable list, and a rich detail pane (facts/animations/movement/parts/aliases + a
        ready field.toml snippet). Replaces the old all-in-one flat browse list; the in-form picker stays
        `CatalogPicker`.

        FREED when it closes, through :meth:`_exec_and_free` (the one freer; the form pickers spend the
        same :func:`widgets.exec_and_free`). It is parented to this window, so each open used to leave one
        more hub alive for the session, still wired to the catalogs and the battle index (GUI audit). It
        hands nothing back -- its Copy buttons answer on the clipboard -- so there is nothing to read
        before it goes."""
        from .forms_qt import CatalogLibrary
        self._exec_and_free(CatalogLibrary(self, self.plan, self.pal, sps_context=self._sps_context()))

    def _sps_context(self):
        """``{member: sps_dir}`` for every open field that carries a ``sps/`` sidecar (a native fork's particle
        effects) -- the install-free context the Info Hub's 'SPS effects' section browses. ``None`` if none."""
        from pathlib import Path
        ctx = {}
        try:
            for member, p in (getattr(self, "member_paths", None) or {}).items():
                d = Path(p).parent / "sps"
                if d.is_dir() and any(d.glob("*.sps.bytes")):
                    ctx[member] = d
        except Exception:                                  # noqa: BLE001 -- never block opening the catalog
            return None
        return ctx or None

    def _save_shortcut(self):
        """Ctrl-S: save the mounted form (the same as clicking its Save button)."""
        if self._active_save is not None:
            self._active_save()

    # ---- undo / redo (a per-field document history) ----
    # The model: each member's doc.data is the editing buffer; _undo_base[member] tracks its state as of the
    # last checkpoint. _checkpoint() diffs the buffer against that base and, on a real change, records one
    # _UndoRec (before/after whole-doc snapshots) + advances the base. Undo/redo rewrite the buffer IN MEMORY
    # only (never disk) -- the restored buffer is dirty-tracked vs _clean like any edit, so Save persists it.
    # In-field typing undo stays with the focused QLineEdit/QPlainTextEdit (see _undo_shortcut); this app-level
    # history covers COMMITTED edits (a folded form, an add/delete/reset, a cutscene/choice step).
    def _checkpoint(self, member, label, focus):
        """Record an undo step if ``member``'s doc changed since its last checkpoint; advance the baseline."""
        if member not in self._docs:
            return
        cur = self._docs[member].data
        base = self._undo_base.get(member)
        if base is None:                              # first sight of this member -> seed the baseline, no step
            self._undo_base[member] = copy.deepcopy(cur)
            return
        if base == cur:
            return                                    # no real change (a viewed-but-unedited form folds to a no-op)
        snap = copy.deepcopy(cur)
        self._undo_stack.append(_UndoRec(member, base, snap, label, focus))
        self._undo_base[member] = snap
        if len(self._undo_stack) > UNDO_LIMIT:
            self._undo_stack.pop(0)
        self._redo_stack.clear()                      # a fresh edit invalidates the redo branch
        self._refresh_undo_actions()

    def _seed_undo_base(self, member):
        """Seed a member's history baseline at its loaded state (so the FIRST edit is recordable)."""
        if member in self._docs:
            self._undo_base[member] = copy.deepcopy(self._docs[member].data)

    def _reset_history(self):
        """Drop all undo/redo history + baselines (on opening a different campaign/field)."""
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._undo_base.clear()
        self._refresh_undo_actions()

    def _commit_active_ck(self) -> bool:
        """``_commit_active`` + checkpoint the leaving form's edit (the nav / save / close boundary). Returns
        ``_commit_active``'s bool so callers still abort a switch on an invalid value."""
        prev = self._save_ctx
        if not self._commit_active():
            return False
        if prev:
            self._checkpoint(prev["member"], f"edit {prev['section']}", prev["key"])
        return True

    def _undo_shortcut(self):
        """Ctrl-Z: let a focused text widget undo its own typing first; otherwise undo a committed edit."""
        if not self._delegate_text_history(redo=False):
            self._undo()

    def _redo_shortcut(self):
        if not self._delegate_text_history(redo=True):
            self._redo()

    @staticmethod
    def _delegate_text_history(redo) -> bool:
        """If an EDITABLE text widget is focused AND has in-field history, route Ctrl-Z/Ctrl-Shift-Z to IT (so
        per-keystroke undo inside a field keeps working) and return True; else False (do app-level undo).
        A READ-ONLY box (the Output console / a wrap-preview / a save Inspect pane) is never an editing buffer
        -- setReadOnly doesn't disable its document's undo, so delegating there would wipe its shown text."""
        w = QApplication.focusWidget()
        if not isinstance(w, (QLineEdit, QPlainTextEdit, QTextEdit)) or w.isReadOnly():
            return False
        if isinstance(w, QLineEdit):
            avail = w.isRedoAvailable() if redo else w.isUndoAvailable()
        else:
            d = w.document()
            avail = d.isRedoAvailable() if redo else d.isUndoAvailable()
        if avail:
            (w.redo if redo else w.undo)()
            return True
        return False

    def _local_undo_doc(self):
        """The current tab when it keeps its OWN undo history and edits no open field (Trace, Floorplan,
        World), else None. There Undo means that doc's last gesture and Redo means that doc's redo (Trace and
        Floorplan keep their own redo stack; World's is its recipe bar's): the app-level stack would revert another tab's
        edit and jump there, leaving the wrong gesture in place (finding T26; on World, GUI audit :781)."""
        if not hasattr(self, "tabs"):
            return None
        w = self.tabs.currentWidget()
        for name in ("trace_doc", "floorplan_doc", "world_doc"):
            d = getattr(self, name, None)
            if d is not None and w is d:
                return d
        return None

    def _undo(self):
        local = self._local_undo_doc()
        if local is not None:
            said = local.on_undo()                 # (World says why nothing moved: a promote fences its undo)
            if said:
                self.statusBar().showMessage(said, 4000)
            return
        if not self._commit_active_ck():           # fold+checkpoint any pending edit FIRST (its own step) so a
            return                                 # typed-but-uncommitted change isn't lost; abort on a bad value
        if not self._undo_stack:
            return
        top = self._undo_stack[-1]
        if self._cutscene_drops(top.member, top.before, "Undo", top.focus):
            return
        rec = self._undo_stack.pop()
        self._redo_stack.append(rec)
        self._apply_history(rec.member, rec.before, rec.focus, f"Undo {rec.label}")

    def _redo(self):
        local = self._local_undo_doc()
        if local is not None:                      # the doc's own redo (World's is its recipe bar's)
            said = local.on_redo() if hasattr(local, "on_redo") else None
            if said:
                self.statusBar().showMessage(said, 4000)
            return
        if not self._commit_active_ck():           # (a pending edit is a divergence -> it commits + clears redo)
            return
        if not self._redo_stack:
            return
        top = self._redo_stack[-1]
        if self._cutscene_drops(top.member, top.after, "Redo", top.focus):
            return
        rec = self._redo_stack.pop()
        self._undo_stack.append(rec)
        self._apply_history(rec.member, rec.after, rec.focus, f"Redo {rec.label}")

    def _apply_history(self, member, data, focus, note):
        """Restore ``member``'s buffer to ``data`` (a whole-doc snapshot), refresh its tree + re-show the
        edited node. In-memory only -- the restored buffer is dirty-tracked vs the saved baseline."""
        if member not in self._docs:                  # the campaign/field was closed -> the snapshot is stale
            self.statusBar().showMessage(f"{note} — {member} is no longer open", 4000)
            self._refresh_undo_actions()
            return
        self._docs[member].data = copy.deepcopy(data)
        self._clean_rows.pop(member, None)            # every row is a NEW object now: identities are gone
        self._undo_base[member] = copy.deepcopy(data)   # the next edit diffs against the restored state
        self._touched.discard(member)
        self._clear_doc()                             # drop the stale form BEFORE refreshing (no spurious fold)
        if member in getattr(self, "_member_items", {}):
            self.tree.blockSignals(True)
            self._refresh_objects(member)             # rebuild object rows (an add/delete changed them)
            self.tree.blockSignals(False)
        self._refresh_dirty_marks()
        self._refresh_undo_actions()
        self._goto_focus(member, focus)               # select + mount the edited node from restored data
        self.statusBar().showMessage(note, 3000)

    def _select_logic_node(self, member, entry, tag):
        """Expand the member's Script subtree + select its ``(entry, tag)`` routine row so the edit panel and
        the tree highlight agree (after an undo/redo). Returns True if the row was found + selected."""
        mi = getattr(self, "_member_items", {}).get(member)
        if mi is None:
            return False
        grp = next((mi.child(i) for i in range(mi.childCount())
                    if (self._payload(mi.child(i)) or (None,))[0] == "logic_root"), None)
        if grp is None:
            return False
        self.tree.expandItem(grp)                      # triggers the lazy _load_logic_map if not yet built
        want = f"logic_n:{entry}:{tag}"
        for ei in range(grp.childCount()):
            en = grp.child(ei)
            for ri in range(en.childCount()):
                rn = en.child(ri)
                if (self._payload(rn) or (None, None, None))[2] == want:
                    self.tabs.setCurrentWidget(self.editor_page)
                    self.tree.setCurrentItem(rn)       # fires _on_select -> mounts the panel + breadcrumb
                    return True
        return False

    def _open_from_place(self, member, key):
        """Place's 'Open in the Editor': expand the member first, so a never-expanded campaign member
        builds its lazy rows and _goto_focus finds the marker's row instead of the member row."""
        mi = getattr(self, "_member_items", {}).get(member)
        if mi is not None:
            mi.setExpanded(True)                      # itemExpanded -> _on_expand loads the lazy rows
        self._goto_focus(member, key)

    def _goto_focus(self, member, key):
        """Select + mount the node ``(member, key)`` after an undo/redo (falls back to the member row)."""
        if key == "behavior":                        # a Behavior-tab edit -> land back on THAT tab, not the
            node = getattr(self, "_member_items", {}).get(member)    # Editor (the edit lives there)
            if getattr(self, "behavior_doc", None) is not None:
                self.tabs.setCurrentWidget(self.behavior_doc)        # fires _feed_behavior on show
            if node is not None and self.tree.currentItem() is not node:
                self.tree.setCurrentItem(node)       # _on_select re-feeds from the restored data
            else:
                self._feed_behavior()
            return
        if key == "cutscene_tab":                    # a Cutscene-DOC edit -> land back on that tab
            node = getattr(self, "_member_items", {}).get(member)    # (the bare "cutscene" token is
            if getattr(self, "cutscene_doc", None) is not None:      # the Editor TREE node's, below)
                fd = self._safe_doc(member)                          # select the scene this step
                if fd is not None:                                   # touched, BEFORE any feed
                    self.cutscene_doc.follow_history(member, self.member_paths.get(member), fd.data)
                self.tabs.setCurrentWidget(self.cutscene_doc)        # fires _feed_cutscene on show
            if node is not None and self.tree.currentItem() is not node:
                self.tree.setCurrentItem(node)       # _on_select re-feeds from the restored data
            else:
                self._feed_cutscene()
            return
        if key in ("editor_room", "place"):          # an Editor-room edit with no row form open (or a
            node = getattr(self, "_member_items", {}).get(member)   # Place-tab one, before that tab
            self.tabs.setCurrentWidget(self.editor_page)            # retired into the room) -> the
            if node is not None and self.tree.currentItem() is not node:   # Editor, on that field
                self.tree.setCurrentItem(node)       # _on_select re-feeds from the restored data
            else:
                self._feed_place()
            return
        if key in ("camera", "chocobo"):             # the Camera panel / the Chocobo Hot & Cold form: neither
            # is a _SINGLE or a list, so the generic walk below fell through to the MEMBER row and an
            # undo of "edit camera" / "edit chocobo" landed on the Field form, away from the edit.
            kind = "object" if key == "camera" else "chocobo_root"
            node = self._object_item(member, key, kind=kind)   # (the chocobo row is lazy: it may not exist)
            self.tabs.setCurrentWidget(self.editor_page)   # doc_scroll is not a tab: the Editor page is
            if node is not None and self.tree.currentItem() is not node:
                self.tree.setCurrentItem(node)       # _on_select mounts it from the restored data
            elif key == "camera":
                self._mount_camera(member)           # selection unchanged / row absent -> mount directly
            else:
                self._mount_chocobo(member)
            return
        if key and key.startswith("logic_n:"):       # a verbatim logic-node edit -> re-open its edit panel
            parts = key.split(":")
            if len(parts) == 3 and member in self._docs:
                e_, t_ = int(parts[1]), int(parts[2])
                if not self._select_logic_node(member, e_, t_):   # select the tree row (panel + highlight agree)
                    self.tabs.setCurrentWidget(self.editor_page)   # row gone (lazy/closed) -> mount directly
                    self._mount_logic_node(member, e_, t_)
                return
        node = None
        if key and ":" in key:                        # a list entity (npc:2) or a choice (choice:0)
            node = self._object_item(member, key, kind="object")
        elif key in dict(_SINGLE):                    # a single section node (dialogue/encounter/music/cutscene)
            node = self._object_item(member, key, kind="object")
        elif key in _LIST_DEFAULTS:                   # a list header (npc/gateway/...) -> its group row
            node = self._object_item(member, key, kind="group")
        if node is None:                              # field/camera/loose/deleted-entity -> the member row
            node = getattr(self, "_member_items", {}).get(member)
        if node is None:
            self._doc_placeholder("Change applied.")
            return
        self.tabs.setCurrentWidget(self.editor_page)
        if self.tree.currentItem() is node:
            self._on_select()                         # selection unchanged -> mount manually (no signal fires)
        else:
            self.tree.setCurrentItem(node)            # selection change -> _on_select mounts it

    def _refresh_undo_actions(self):
        """Enable/disable + label the toolbar Undo/Redo from the stacks (shows the next op's name)."""
        u = self._undo_stack[-1].label if self._undo_stack else None
        r = self._redo_stack[-1].label if self._redo_stack else None
        local = self._local_undo_doc()
        if local is not None and getattr(self, "act_undo", None) is not None \
                and local is getattr(self, "world_doc", None):   # the recipe bar's Undo/Redo (it says why not)
            self.act_undo.setEnabled(True)
            self.act_undo.setToolTip("Undo the recipe's last step (Ctrl+Z)")
            self.act_redo.setEnabled(True)
            self.act_redo.setToolTip("Redo the recipe's next undone step (Ctrl+Shift+Z)")
            return
        if local is not None and getattr(self, "act_undo", None) is not None:
            # the doc's OWN stacks, re-read whenever they move (its on_history hook)
            kind = "trace" if local is getattr(self, "trace_doc", None) else "floorplan"
            can_undo, can_redo = local.can_undo(), local.can_redo()
            self.act_undo.setEnabled(can_undo)
            self.act_undo.setToolTip(f"Undo the last {kind} gesture (Ctrl+Z)" if can_undo
                                     else f"Nothing to undo on {kind.capitalize()} yet")
            self.act_redo.setEnabled(can_redo)
            self.act_redo.setToolTip(f"Redo the {kind} gesture you undid (Ctrl+Shift+Z)" if can_redo
                                     else f"Nothing to redo on {kind.capitalize()}: Redo puts back "
                                          f"what Undo took, until your next gesture")
            return
        if getattr(self, "act_undo", None) is not None:
            self.act_undo.setEnabled(bool(u))
            self.act_undo.setToolTip(f"Undo {u} (Ctrl+Z)" if u else "Undo (Ctrl+Z)")
        if getattr(self, "act_redo", None) is not None:
            self.act_redo.setEnabled(bool(r))
            self.act_redo.setToolTip(f"Redo {r} (Ctrl+Shift+Z)" if r else "Redo (Ctrl+Shift+Z)")

    def _write_dirty(self, members, reloaded=None):
        """Write each member's doc. Returns ``(saved, [(member, why)])``: a protected path or a failed
        write is a FAILURE with its reason -- it used to be skipped in silence, and the caller then
        reported success (or closed the window) over an edit that never reached disk.

        Every write goes through :meth:`_save_member`, the changed-on-disk guard. A member RELOADED
        from disk instead of written is neither saved nor failed (its buffer IS the file now); it is
        appended to ``reloaded`` when the caller passes a list, so the caller can say so. A Cancel
        (the author kept the edits over a file that changed on disk) is a failure with its reason."""
        saved, failed = 0, []
        for m in members:
            path = self.member_paths.get(m)
            why = "it has no file to write to" if path is None else protected_reason(path)
            if why:
                failed.append((m, why))
                continue
            try:
                outcome = self._save_member(m)
            except Exception as e:                 # noqa: BLE001 -- a locked / read-only file: said, not raised
                failed.append((m, str(e) or type(e).__name__))
                continue
            if outcome == "reloaded":              # nothing written, nothing left unsaved
                if reloaded is not None:
                    reloaded.append(m)
                continue
            if outcome == "waits":                 # the author chose Reload; it waits for the typing
                failed.append((m, self._reload_waits_words(m)))
                continue
            if outcome != "saved":                 # "cancel": nothing written, the edits stay here
                failed.append((m, _KEPT_OVER_DISK))
                continue
            self._mark_clean(m)                    # clears the dot + the touch for m
            saved += 1
        self._refresh_dirty_marks()
        return saved, failed

    def _save_all(self, *, quiet=False) -> bool:
        """Ctrl-Shift-S / Save All: fold the active form in, then write every field with unsaved changes
        (and the Battle tab's battle.toml). Returns True only when nothing is left unsaved -- F9 and the
        Build tab refuse to deploy otherwise. An invalid open form and every failed write are named."""
        self._carry = []
        self._fold_error = []
        folded = self._commit_active_ck()          # the in-progress form counts as unsaved (+ checkpoint it)
        carried = self._take_carry()               # a rename the fold followed: said again under "Saved"
        reloaded = []
        saved, failed = self._write_dirty(list(self._dirty_members()), reloaded)
        battle_left = False
        battle_notes = []
        if self.battle.has_unsaved():              # the Battle tab's battle.toml is a document too (audit H3)
            if self.battle.save():
                saved += 1
                if self.battle.last_note:          # its comments went to a .bak: this summary replaces the
                    battle_notes.append(fb.Problem(fb.WARN, self.battle.last_note))   # doc's own post, so say it
            else:
                battle_left = True
                failed.append((self.battle.path.name,
                               self.battle.last_error or "an invalid value -- see the Battle tab"))
        form_member = (self._save_ctx or {}).get("member")
        self._save_left = {"members": [m for m, _ in failed if m in self.member_paths]
                           + ([form_member] if not folded and form_member else []),
                           "battle": battle_left}
        rows = []
        if not folded:
            rows.append(fb.Problem(fb.ERROR, "The open form has an invalid value -- fix it; "
                                             "its edits are not saved yet."))
            rows += self._fold_error               # ...and WHICH value, as the refused fold said it
        rows += [fb.Problem(fb.ERROR, f"{m}: {why}") for m, why in failed]
        # a reload is not a failure (nothing is left unsaved) but it did drop this window's buffer for the
        # file's: said, so a Save that wrote nothing does not read as "Nothing to save"
        reload_rows = [fb.Problem(fb.WARN, f"{m}: changed on disk -- reloaded") for m in reloaded]
        rows += reload_rows
        rows += carried
        rows += battle_notes
        if not saved and not rows:
            if not quiet:                          # an explicit Save All says so; a save-before-build does not
                self.statusBar().showMessage("Nothing to save.", 3000)
            return True
        bad = not folded or bool(failed)
        note = (f"Saved {saved} field(s)" + (f"; {len(failed)} could not be written" if failed else "")
                + (f"; {len(reloaded)} reloaded from disk" if reloaded else "")
                + ("; the open form was not saved" if not folded else ""))
        sev = fb.ERROR if bad else (fb.WARN if any(p.severity == fb.WARN
                                                   for p in carried + reload_rows + battle_notes)
                                    else fb.OK)
        self._show_problems(fb.Verdict(sev, note), rows)
        return not bad

    def _save_before_build(self, target=None) -> bool:
        """The Build tab's own Build / Deploy / Check go through here first, as F9 does: they read the
        file on disk, so an unsaved edit would be deployed STALE (and recorded so in the deploy snapshot).
        Saves everything unsaved, best effort; refuses (False) only when something the job READS is still
        unsaved -- an unrelated protected field must not block a build of another one."""
        if not (self._save_ctx or self._dirty_members() or self.battle.has_unsaved()):
            return True
        self._save_all_for_a_job()
        left = self._unsaved_in_target(target)
        if not left:
            return True                            # the job's own report says the save's comment notes
        self._kept_notes = []                      # skipped: the Save All summary said them, and it stays
        self.statusBar().showMessage(f"Build skipped -- {', '.join(left)} has unsaved changes "
                                     "(see Problems).", 6000)
        return False

    def _after_build_go(self):
        """The Build tab's Build / Deploy (F9's too) has ended its click. A job it started took the save's .bak
        notes with it (run_job); a click that started none -- a Cancel on a confirm, a refused start, no
        tools, no folder -- leaves them queued, and the next unrelated report showed them as a warning of its
        own (an OK verdict read as WARN) and the next unrelated job wrote them into its Output. The Save All
        summary already said them: they are dropped here."""
        self._kept_notes = []

    def _save_all_for_a_job(self):
        """Save All before a Check / Build / Deploy (the Build tab's, F9's). Its summary is replaced at once by
        the job's own report -- the Check verdict, or a deploy's RUNNING line and then its verdict -- so a
        "comments kept in <name>.bak" note it carries is HELD: shown in the summary, still queued for the
        report that stays (and written into the job's Output, run_job)."""
        self._notes_held += 1
        try:
            return self._save_all(quiet=True)
        finally:
            self._notes_held -= 1

    def _unsaved_in_target(self, target):
        """What the last Save All could not write that ``target`` reads: its own field, every member when it
        is the open campaign / journey, the battle.toml the Battle tab holds. None = everything left."""
        left = self._save_left
        names = list(left["members"]) + ([self.battle.path.name] if left["battle"] and self.battle.path else [])
        if target is None:
            return names

        def res(p):
            try:
                return Path(p).resolve()
            except (OSError, ValueError):
                return None
        t = res(target)
        out = []
        if left["battle"] and self.battle.path is not None and res(self.battle.path) == t:
            out.append(self.battle.path.name)
        whole = t in {res(p) for p in (self.campaign_path, getattr(self, "journey_root", None)) if p}
        for m in left["members"]:
            p = self.member_paths.get(m)
            if whole or (p is not None and res(p) == t):
                out.append(m)
        return out

    def _take_carry(self) -> list:
        """The rows the last fold reported (a rename that took other rows along, and what it could not
        follow), handed over ONCE to the action that folded the form and is about to write its own
        result line over them. Reset it to ``[]`` before the fold, so a row left by an earlier click
        away is never said twice."""
        rows, self._carry = list(self._carry or []), []
        return rows

    # ---- the document editor (Phase 4) ----
    def _set_editor_tab(self, suffix=None):
        """Say what the Editor holds -- in the tab's TOOLTIP, never its label.

        The label used to carry it ('Editor — Vivi', 'Editor — NPCs'), so every tree click resized the
        first tab and slid every tab after it along the strip: the one control a user aims at by position
        moved under the pointer. And it was the fourth place the same name was printed (breadcrumb, tree
        row, the form's own crown). The label is now just 'Editor'; the subject rides the tooltip and the
        accessible description, where a screen reader still announces it."""
        idx = self.tabs.indexOf(self.editor_page)
        if idx >= 0:
            self.tabs.setTabText(idx, "Editor")
            self.tabs.setTabToolTip(idx, f"Editor — {suffix}" if suffix else "Editor")
            self.editor_page.setAccessibleDescription(f"Editing {suffix}" if suffix else "")

    def _editor_tab_subject(self):
        """What the Editor holds, as its tooltip says it ('' when it holds nothing)."""
        tip = self.tabs.tabToolTip(self.tabs.indexOf(self.editor_page))
        return tip.partition(" — ")[2]

    def _refresh_save_button(self):
        """Enable the mounted form's Save + Reset only when its field has something to save (clean -> grey),
        and say WHICH field that is: Save writes the field's whole file, so it can be lit by an edit made
        on another form of the same field."""
        if not self._save_ctx:
            return
        member = self._save_ctx.get("member")
        enabled = member in self._unsaved()
        for btn in (getattr(self, "_save_btn", None), getattr(self, "_reset_btn", None)):
            if btn is not None:
                btn.setEnabled(enabled)
        save = getattr(self, "_save_btn", None)
        if save is not None:
            path = self.member_paths.get(member)
            fname = path.name if path is not None else f"{member}'s file"
            save.setToolTip(f"Write {fname} (Ctrl+S) — every unsaved change in this field, not only this form")
        state = getattr(self, "_save_state", None)
        if enabled:
            self._save_said = None                 # what the last save reported is over once there is more to save
        if state is not None:
            said = self._save_said
            state.setText(f"Unsaved changes in {member}" if enabled
                          else said[1] if said and said[0] == member else "")

    def _reset_active(self):
        """Reset = the opposite of Save: discard this form's unsaved edits by restoring its section/entity
        from the saved baseline, then re-mount it. (Greyed when there's nothing to reset.)"""
        ctx = self._save_ctx
        if not ctx:
            return
        member, section = ctx["member"], ctx["section"]
        clean = self._clean.get(member, {})
        doc = self._doc(member)
        if ctx["single"]:
            if section in clean:
                doc.data[section] = copy.deepcopy(clean[section])
            else:
                doc.data.pop(section, None)                    # it didn't exist at last save -> drop it
        else:
            i = self._ctx_idx(ctx)                             # the row on screen (heals ctx["key"])
            if i is None:
                self._row_gone(_LIST_SINGULAR.get(section, section))
                return
            src = self._ctx_base_row(ctx, i)
            if src is None:                                    # never paste a neighbour's values
                self._show_problems(
                    fb.Verdict(fb.WARN, "Nothing to reset this to",
                               "it has no saved copy that can be told apart (added since the last "
                               "save, or changed under an Undo) — use Undo (Ctrl+Z) instead"), [])
                return
            row = doc.data[section][i]                         # ITS saved copy -- not whatever row now
            row.clear()                                        # sits at the index it was mounted at.
            row.update(copy.deepcopy(src))                     # In place: the row keeps its identity
        key = ctx["key"]
        self._touched.discard(member)
        self._checkpoint(member, f"reset {section}", key)     # a Reset is itself an undoable change
        self._open_editor(member, "object", key)              # re-mount from the restored data
        self._refresh_dirty_marks()

    def _clear_doc(self):
        self._save_ctx = None                      # the about-to-be-removed form is no longer the active one
        self._active_save = None                   # ...and Ctrl-S has nothing to save until a form mounts
        self._save_btn = None
        self._reset_btn = None
        self._save_state = None                    # the save bar's "what is unsaved" line
        self._save_said = None                     # ...and what the last save reported on it
        self._form_name = None                     # the mounted form's title label (re-pointed on a rename)
        self._doc_labels = []                      # the leaving panel's live labels (_live_label) go with it
        self.doc_scroll.set_footer(None)           # the save bar belongs to the form that is leaving
        self._cap_doc(False)                       # ...and so does the form's column width
        self._clear_layout(self.doc_host_lay)

    def _cap_doc(self, on):
        """Hold the Editor page to a readable COLUMN while a form is mounted (off for every other page).

        A form's inputs grow with the pane, so with the side panes shut a four-digit field id sat in a
        text box nearly the width of the window, its hint a third of the way across beneath it. The
        column is the sheet's (the docHost rule), so the text-size dial moves it with the type; only the
        forms take it -- the script panels and the journey overview mounted in this same host use the
        width they are given."""
        if bool(self.doc_host.property("column")) == bool(on):
            return
        self.doc_host.setProperty("column", bool(on))
        repolish(self.doc_host)

    def _clear_layout(self, lay):
        """Empty a layout, deleting its widgets AND recursing into nested sub-layouts. ``takeAt`` pops a nested
        layout (e.g. the journey overview's button row, added via ``addLayout``) off the parent, but its child
        widgets stay PARENTED to the host widget and keep painting -- the 'journey buttons leak into the Script /
        marker / gateway panels' bug -- unless we descend and delete them too. Spacer items (``addStretch``) are
        neither widget nor layout, so ``takeAt`` removing them is enough."""
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()
                continue
            sub = it.layout()
            if sub is not None:
                self._clear_layout(sub)
                sub.deleteLater()

    def _doc_placeholder(self, text):
        self._clear_doc()
        self._set_editor_tab(None)
        lbl = QLabel(text)
        lbl.setProperty("role", "muted")
        lbl.setWordWrap(True)
        self.doc_host_lay.addWidget(lbl)
        self.doc_host_lay.addStretch(1)
        self._save_ctx = None

    def _open_editor(self, member, kind, key):
        """Mount the form for the selected node into the Editor tab. ``kind`` is the item kind
        ('field'|'object'|'group'|...); ``key`` is the section/object key ('field', 'npc:2', ...)."""
        try:
            doc = self._doc(member)
        except Exception as e:                     # noqa: BLE001
            self._doc_placeholder(f"Could not load {member}: {e}")
            return
        if key == "camera":
            self._mount_camera(member)
            return
        if kind == "logic_node":                   # a verbatim routine -> the in-place [[logic_edit]] panel
            parts = key.split(":")                  # key = "logic_n:<entry>:<tag>"
            if len(parts) == 3:
                self._mount_logic_node(member, int(parts[1]), int(parts[2]))
            return
        if key in _SINGLES:                        # a single table (field/encounter/music/dialogue)
            if key == "music":
                self._prewarm_songs()              # so the song Browse… picker doesn't extract on the GUI thread
            spec = _SECTION_SPEC[key]
            self._mount_form(member, key, spec, doc.data.get(key, {}) or {}, single=True, section=key)
            return
        if key == "cutscene":                      # a summary + the door to the Cutscene tab
            self._mount_cutscene_summary(member)
            return
        if ":" in key and key.split(":")[0] == "choice":        # a choice + its options (sub-editor)
            self._mount_choice(member, int(key.split(":")[1]))
            return
        if ":" in key and key.split(":")[0] in _SECTION_SPEC:   # a list entity (npc:2, gateway:0, ...)
            k, idx = key.split(":")
            idx = int(idx)
            lst = doc.data.get(k, []) or []
            if idx < len(lst):
                self._mount_form(member, key, _SECTION_SPEC[k], lst[idx], single=False, section=k, idx=idx)
            return
        if kind == "group" and key in _LIST_DEFAULTS:   # a list header (NPCs (n)) -> an Add button + count
            self._mount_group(member, key)
            return
        self._doc_placeholder(f"'{key}' isn't editable in the Workspace yet.")

    def _mount_camera(self, member):
        """The Camera node: the SPATIAL keys (pitch/fov/walkmesh/layers/positions) stay Blender's -- but
        the camera carries ONE logic key, ``[camera] entry_settle`` (frames held black on entry so the
        engine's smooth-cam converges unseen), and that is editable here. Writes go to the FIELD.toml;
        the build's scene merge preserves the settle when a Blender scene owns the spatial camera. A
        multicam ``[[camera]]`` field edits the block the build reads (the first carrying the key, else
        block 0). On a verbatim fork the key is dead weight (lint says so) -- shown read-only."""
        self._clear_doc()
        self._set_editor_tab("Camera")
        self._header(f"{member}  ·  Camera", forms.SECTION_HELP.get("camera"))
        doc = self._doc(member)
        if doc.data.get("verbatim_eb"):
            self._doc_placeholder("A verbatim fork ships the donor's whole .eb — its real entry sequence "
                                  "(and camera) is carried, so entry_settle does not apply here.")
            return
        from .. import build as _b
        cur = _b._camera_entry_settle(doc.data.get("camera"))
        note = QLabel("Spatial camera (pitch / FOV / walkmesh / layers) is authored in Blender. The one "
                      "logic key lives here:\n\nEntry settle — frames the screen holds BLACK on entry so "
                      "the engine's smooth camera settles unseen (hides the warp-in drift). 0/blank = off; "
                      "~45 is the proven starting value; \"auto\" computes it from the spawn's warp-in "
                      "delta at build time. Needs the arriving transition to fade (gateways do); a bare "
                      "debug-menu warp can't be hidden.")
        note.setWordWrap(True)
        self.doc_host_lay.addWidget(note)
        row = QHBoxLayout()
        row.addWidget(QLabel("Entry settle (frames):"))
        edit = QLineEdit("" if cur is None else str(cur))
        edit.setMaximumWidth(120)
        row.addWidget(edit)
        row.addStretch(1)
        host = QWidget()
        host.setLayout(row)
        self.doc_host_lay.addWidget(host)

        btn = QPushButton("Apply")
        btn.setObjectName("accent")
        btn.setToolTip("Apply the value to the field (unsaved until you save). Enter applies too; "
                       "Ctrl+S applies and saves the field.")
        btn.clicked.connect(lambda _=False: self._apply_entry_settle(member, edit.text()))
        # Enter and Ctrl+S, the keys every other panel answers (GUI audit: this one answered neither,
        # and Apply only ever staged the value). Both go through the SAME guarded apply as the button:
        # a bad value is refused and said, and Ctrl+S then saves only what that apply accepted.
        edit.returnPressed.connect(lambda: self._apply_entry_settle(member, edit.text()))
        self._active_save = lambda m=member, e=edit: self._save_camera(m, e.text())
        self.doc_host_lay.addWidget(btn, alignment=Qt.AlignLeft)
        self.doc_host_lay.addStretch(1)

    def _save_camera(self, member, raw):
        """Ctrl+S on the Camera panel: apply the typed entry_settle (:meth:`_apply_entry_settle` -- the
        button's own guarded apply, so a bad value is refused and nothing is written), then write the
        field the way every panel's Save does: never into a bundled example, and through
        :meth:`_save_member`'s changed-on-disk guard."""
        reason = protected_reason(self.member_paths[member])
        if reason:                                         # said first: a save that cannot happen stages nothing
            self._show_problems(fb.Verdict(fb.ERROR, "Can't save here"),
                                [fb.Problem(fb.ERROR, f"{reason}. Save a copy in a folder of your own.")])
            return
        if not self._apply_entry_settle(member, raw):
            return
        if member not in self._dirty_members():            # nothing differs from the file: no rewrite
            self._touched.discard(member)                  # (and no dot left saying otherwise)
            self._refresh_dirty_marks()
            self._show_problems(fb.Verdict(fb.OK, f"{member} · camera — nothing to save"), [])
            return
        try:
            if self._save_member(member) != "saved":       # reloaded from disk / kept: nothing written
                return
        except Exception as e:                             # noqa: BLE001
            self._show_problems(fb.Verdict(fb.ERROR, "Save failed"), [fb.Problem(fb.ERROR, str(e))])
            return
        self._mark_clean(member)
        self._checkpoint(member, "save camera", "camera")
        self._show_problems(fb.Verdict(fb.OK, f"Saved {member} · camera",
                                       f"wrote {self.member_paths[member].name}"), [])

    def _apply_entry_settle(self, member, raw) -> bool:
        """Write the Camera panel's entry_settle into the member's FIELD.toml camera (blank/0 = off,
        dropping the key; "auto" = the build-time computed hold; a multicam list keeps ONE field-wide
        value; a field with no [camera] table -- the scene owns the spatial camera -- gets a settle-only
        table the build merge grafts on). Returns False (with the reason shown) on a bad value."""
        doc = self._doc(member)
        raw_s = str(raw).strip()
        try:
            v = None if not raw_s else "auto" if raw_s.lower() == "auto" else int(raw_s)
            if isinstance(v, int) and v < 0:
                raise ValueError("negative")
        except ValueError:
            self._show_problems(fb.Verdict(fb.ERROR, 'Entry settle must be a whole frame count, "auto", '
                                                     'or blank'), [])
            return False
        cam = doc.data.get("camera")
        before = copy.deepcopy(("camera" in doc.data, cam))   # what an apply that changes nothing leaves
        if v is None or v == 0:                         # blank/0 = off -> drop the key everywhere
            if isinstance(cam, dict):
                cam.pop("entry_settle", None)
                if not cam:                             # a settle-only [camera] emptied -> remove the table
                    doc.data.pop("camera", None)
            elif isinstance(cam, list):
                for c in cam:
                    if isinstance(c, dict):
                        c.pop("entry_settle", None)
        elif isinstance(cam, dict):
            cam["entry_settle"] = v
        elif isinstance(cam, list) and cam and isinstance(cam[0], dict):
            tgt = next((c for c in cam if isinstance(c, dict) and c.get("entry_settle")), cam[0])
            for c in cam:                               # one field-wide hold: never leave disagreeing blocks
                if isinstance(c, dict) and c is not tgt:
                    c.pop("entry_settle", None)
            tgt["entry_settle"] = v
        else:                                           # no [camera] in the field.toml (scene-owned camera):
            doc.data["camera"] = {"entry_settle": v}    # the build merge grafts it onto the scene camera
        if ("camera" in doc.data, doc.data.get("camera")) == before:
            # the value it already had: no unsaved dot (Enter on an untouched box is a reflex key, and
            # a dot with nothing behind it would ask to be saved -- GUI audit review), no undo step
            self._show_problems(fb.Verdict(fb.OK, f"{member}: entry_settle is already "
                                                  f"{v if v else 'off'} (nothing changed)"), [])
            return True
        if doc.data != self._clean.get(member):
            self._touch(member)
        else:                                           # back to what the file holds: no dot (the
            self._touched.discard(member)               # reconcile _on_select does on a selection)
            self._refresh_dirty_marks()
        self._checkpoint(member, "edit camera", "camera")
        self._show_problems(fb.Verdict(fb.OK, f"{member}: entry_settle → {v if v else 'off'} (unsaved)"), [])
        return True

    def _mount_group(self, member, kind):
        """The list-header view: an 'Add <kind>' button + the count. (Selecting an item under it edits it;
        this header is where you create a new one.)"""
        self._clear_doc()
        sing = _LIST_SINGULAR.get(kind, kind)
        self._set_editor_tab(f"{sing}s")            # so the tab reflects the group, not the prior leaf's name
        n = len(self._doc(member).data.get(kind, []) or [])
        self._header(f"{member}  ·  {sing}s",
                     f"{_count_noun(kind, n)} on this field. Add one below."
                     if n else f"No {_list_noun(kind, 0)} on this field yet. Add one below.")
        btn = QPushButton(f"Add {sing}")
        btn.setObjectName("accent")
        btn.setIcon(icons.icon("plus", self.pal["accent_fg"], 15))
        btn.clicked.connect(lambda _=False: self._add_list_item(member, kind))
        self.doc_host_lay.addWidget(btn, alignment=Qt.AlignLeft)
        self.doc_host_lay.addStretch(1)

    # ---- in-place edits of a verbatim fork's .eb (the "Script" subtree -> [[logic_edit]] authoring) ----
    @staticmethod
    def _eb_sig(eb):
        """A cheap content signature (len + hash) for a composed ``.eb`` byte stream -- enough to tell the
        ``_logic_maps`` cache its member's bytes changed (a same-named member in a different project, or a
        save elsewhere in this session that altered ``[startup]``/``[party]``/``[[on_entry]]``) without
        rebuilding the logic map on every lookup just to compare it."""
        return (len(eb), hash(eb))

    def _logic_node(self, member, entry, tag, eb, entries):
        """The logic_map :class:`Node` for (entry, tag) -- reused for the panel's one-line summary + the
        collapsible 'what this routine does' transcript. Cached from the tree build, keyed on member name
        AND the eb signature above; a mismatch (stale member, or a different project's same-named member)
        rebuilds instead of returning the old map. ``None`` if unavailable (the summary/report is
        best-effort, never fatal)."""
        from .. import logic_map as LM
        sig = self._eb_sig(eb)
        cached = getattr(self, "_logic_maps", {}).get(member)
        lm = cached[1] if cached and cached[0] == sig else None
        if lm is None:
            try:
                lm = LM.build_logic_map(eb, entries=entries)
            except Exception:                              # noqa: BLE001 -- best-effort context, never fatal
                return None
            self._logic_maps = getattr(self, "_logic_maps", {})
            self._logic_maps[member] = (sig, lm)
        return next((x for x in lm.nodes if x.entry == entry and x.tag == tag), None)

    def _logic_node_summary(self, member, entry, tag, eb, entries):
        """The one-line 'what this routine does' (logic_map.node_summary), or '' -- used by the smoke + tests."""
        from .. import logic_map as LM
        n = self._logic_node(member, entry, tag, eb, entries)
        return LM.node_summary(n) if n is not None else ""

    def _mount_logic_node(self, member, entry, tag):
        """The in-place edit panel for one verbatim routine: each editable value (item reward, gil, warp,
        story flag, dialogue line) as a row with an 'Edit…' affordance that authors a ``[[logic_edit]]`` into
        the member's field.toml (the amber-dot/Save flow). Sidesteps dead-end #14 -- edit the shipped ``.eb``
        IN PLACE rather than extract a routine. Each commit is dry-run-validated (build's verbatim pass)."""
        from .. import logic_edit as LE
        self._clear_doc()
        self._set_editor_tab(f"Script · entry {entry}")
        try:
            eb, entries, lang_bodies = self._member_logic_inputs(member)
            sites = LE.editable_effects(eb, entry, tag, entries=entries, lang_bodies=lang_bodies)
        except Exception as e:                          # noqa: BLE001
            self._doc_placeholder(f"Could not load the script for {member}: {e}")
            return
        from .. import logic_map as LM                  # context: WHAT this routine does, not just editable values
        node = self._logic_node(member, entry, tag, eb, entries)
        # single-spaced '·' INSIDE the name half: _header rpartitions on the wide '  ·  ' separator, so the
        # member stays the kicker and 'Talk handler · entry 2 / tag 3' is the panel's crown
        klabel = f"{LM.kind_label(node.kind)} · " if node is not None else ""
        self._header(f"{member}  ·  {klabel}entry {entry} / tag {tag}",
                     "In-place edits to the shipped .eb / .mes. Changing a value authors a [[logic_edit]] — "
                     "length-preserving + old-guarded; the read-only tree above still shows the donor's "
                     "original. Run Check, then Build & Deploy.")
        concept_row = QLabel(self._muted("ⓘ ")
                             + self._link("concept:script-entries", "What are entries, tags and routines?"))
        concept_row.setProperty("role", "muted")        # the wave2 cross-link pattern: quiet + keyboard-reachable
        concept_row.setTextFormat(Qt.TextFormat.RichText)
        concept_row.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                            | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
        concept_row.linkActivated.connect(lambda _h: self._show_concept("script-entries"))
        self.doc_host_lay.addWidget(concept_row)
        if node is not None:
            report = LM.node_report(node)
            summary = LM.node_summary(node)
            if report:                                  # the transcript IS the explanation -- open by default
                self.doc_host_lay.addWidget(self._collapsible(
                    f"This routine {summary}" if summary else "What this routine does", report, open_=True))
            elif summary:
                self.doc_host_lay.addWidget(self._muted_label(f"This routine {summary}."))
        reason = protected_reason(self.member_paths[member])
        if reason:
            self.doc_host_lay.addWidget(self._warn_label(
                f"⚠ {reason}. Save a copy in a folder of your own to author edits."))
        existing = self._doc(member).data.get("logic_edit") or []
        if sites:
            nedit = sum(1 for s in sites if self._logic_pending(s, existing))
            self.doc_host_lay.addWidget(self._muted_label(
                f"{len(sites)} editable value{'' if len(sites) == 1 else 's'}"
                + (f" · {nedit} edited" if nedit else "")))
            for site in sites:
                self.doc_host_lay.addWidget(self._logic_site_row(member, entry, tag, site, existing))
        else:
            self.doc_host_lay.addWidget(self._muted_label(
                "No editable values in this routine — its rewards/warps/flags aren't literal operands. "
                "You can still ADD an effect below."))
        self._mount_logic_add_section(member, entry, tag, eb)       # [[logic_add]] authoring (length-changing)
        self._active_save = lambda m=member, e=entry, t=tag: self._save_logic(m, e, t)
        row = QHBoxLayout()
        row.setContentsMargins(0, 8, 0, 0)
        save = QPushButton("Save")
        save.setObjectName("accent")
        save.clicked.connect(lambda _=False: self._save_logic(member, entry, tag))
        row.addWidget(save)
        rst = QPushButton("Reset")
        rst.setToolTip("Discard ALL unsaved logic edits + added effects on this field (revert to the last save)")
        rst.clicked.connect(lambda _=False: self._reset_logic(member, entry, tag))
        row.addWidget(rst)
        row.addStretch(1)
        holder = QWidget()
        holder.setLayout(row)
        self.doc_host_lay.addWidget(holder)
        self.doc_host_lay.addStretch(1)

    def _muted_label(self, text):
        lbl = QLabel(text)
        lbl.setProperty("role", "muted")
        lbl.setWordWrap(True)
        return lbl

    def _warn_label(self, text):
        lbl = QLabel(text)
        lbl.setProperty("role", "muted")
        lbl.setProperty("state", "warn")
        lbl.setWordWrap(True)
        return lbl

    def _collapsible(self, title, lines, *, open_=False):
        """A disclosure section: a clickable header (``title``) that shows/hides a body of muted ``lines``.
        Used for the read-only 'What this routine does' transcript so a big routine doesn't flood the panel."""
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(2)
        btn = QToolButton()
        btn.setText(title)
        btn.setCheckable(True)
        btn.setChecked(open_)
        btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        btn.setArrowType(Qt.ArrowType.DownArrow if open_ else Qt.ArrowType.RightArrow)
        btn.setProperty("role", "link")
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(16, 0, 0, 0)
        bl.setSpacing(1)
        for ln in lines:
            lab = self._muted_label(ln)                 # RAW + PlainText: _esc here rendered '&quot;' LITERALLY
            lab.setTextFormat(Qt.TextFormat.PlainText)  # (QLabel AutoText saw no markup) -- game text is DATA
            bl.addWidget(lab)
        body.setVisible(open_)

        def _toggle(checked):
            body.setVisible(checked)
            btn.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)
        btn.toggled.connect(_toggle)
        lay.addWidget(btn)
        lay.addWidget(body)
        return box

    @staticmethod
    def _logic_pending(site, edits):
        """The authored edits on ``site`` (coords in its footprint) within ``edits``, or []."""
        from .. import logic_edit as LE
        foot = LE.site_footprint(site)
        return [e for e in (edits or []) if LE.edit_coord(e) in foot]

    def _logic_site_row(self, member, entry, tag, site, existing):
        """One editable-value row: 'gives Potion  →  Elixir (unsaved)'  [Edit…] [Revert]. '(unsaved)' vs
        '(saved)' is decided by comparing this site's edits against the saved baseline -- so a fork opened with
        edits already in its toml reads '(saved)', not a false '(unsaved)'."""
        pend = self._logic_pending(site, existing)
        saved = self._logic_pending(site, (self._clean.get(member) or {}).get("logic_edit") or [])
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 2)
        cur = self._logic_value_str(site, site.old)

        def txt():                                 # built again on a theme switch: the ink is inline
            if pend:
                return (f'{site.label}  →  <b>{_esc(self._logic_pending_str(site, pend))}</b>  '
                        + self._edit_state(pend == saved))
            return f"{site.label}" + (f"  <span style='color:{self.pal['muted']};'>= {_esc(cur)}</span>"
                                      if site.value_kind in ("int", "field", "flag") else "")
        lbl = self._live_label(txt)
        lbl.setWordWrap(True)
        if site.note and not pend:
            lbl.setToolTip(site.note)
        h.addWidget(lbl, 1)
        edit = QPushButton("Edit…")
        edit.clicked.connect(lambda _=False, s=site: self._edit_logic_site(member, entry, tag, s))
        h.addWidget(edit)
        if pend:
            rv = QPushButton("Revert")
            rv.clicked.connect(lambda _=False, s=site: self._revert_logic_site(member, entry, tag, s))
            h.addWidget(rv)
        return w

    def _logic_value_str(self, site, v):
        """A friendly rendering of a site value: an item name, a truncated string, else the number."""
        if site.value_kind == "item":
            from .. import items
            return items.name_of(v) or f"item #{v}"
        if site.value_kind == "string":
            s = " ".join(str(v).split())
            return '"' + (s[:44] + "…" if len(s) > 44 else s) + '"'
        return str(v)

    def _logic_pending_str(self, site, pend):
        """The new value to show on a row with a pending edit. An item shows item + quantity (either of which
        may be unchanged), so a count-only or id-only edit reads correctly."""
        if site.group == "item":
            id_edit = next((e for e in pend if e.get("kind") in ("item", "item_display")), None)
            cnt_edit = next((e for e in pend if e.get("kind") == "item_count"), None)
            new_id = id_edit["new"] if id_edit else site.old
            new_cnt = cnt_edit["new"] if cnt_edit else site.count_old
            return self._logic_value_str(site, new_id) + (f" ×{new_cnt}" if new_cnt is not None else "")
        return self._logic_value_str(site, pend[0].get(site.new_key))

    def _resolve_logic_value(self, site, text):
        """Parse the dialog text into a NEW value for ``site`` (an item name/id, a number, or a string).
        Raises ValueError with a hint on a bad value."""
        if site.value_kind == "string":
            return text
        text = (text or "").strip()
        if not text:
            raise ValueError("enter a value")
        if site.value_kind == "item":
            from .. import items
            try:
                return items.resolve(text)             # a name, or a 0–255 regular item id
            except ValueError:
                if text.isdigit():                     # allow a raw pool-encoded id beyond the named 0–255 space
                    return int(text)
                raise
        if not text.lstrip("-").isdigit():
            raise ValueError("enter a whole number")
        return int(text)

    def _logic_value_dialog(self, site):
        """Modal editor for one site's value; returns the NEW value (int, or str for a dialogue line) or None."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Edit value")
        form = QFormLayout(dlg)
        form.addRow(QLabel(site.label))
        if site.value_kind == "string":
            ed = QPlainTextEdit(str(site.old))
            ed.setMinimumSize(QSize(380, 96))
            form.addRow("New line", ed)
            msg = "This replaces the line in every language."
            if site.note:
                msg = site.note + " — " + msg
            form.addRow(self._muted_label(msg))
            form.addRow(self._ok_cancel(dlg))
            return self._exec_and_free(dlg, ed.toPlainText)
        prefill = self._logic_value_str(site, site.old) if site.value_kind == "item" else str(site.old)
        ed = QLineEdit(prefill)
        ed.setMinimumWidth(260)
        form.addRow("New value", ed)
        hint = self._muted_label(site.note or "")
        form.addRow(hint)
        if site.value_kind == "item":
            def on_change(*_):
                try:
                    v = self._resolve_logic_value(site, ed.text())
                    hint.setText(f"→ {self._logic_value_str(site, v)}  (#{v})")
                except ValueError as e:
                    hint.setText(f"⚠ {e}")
            ed.textChanged.connect(on_change)
            ed.selectAll()
            on_change()
        form.addRow(self._ok_cancel(dlg))
        text = self._exec_and_free(dlg, ed.text)
        if text is None:
            return None
        try:
            return self._resolve_logic_value(site, text)
        except ValueError as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Bad value"), [fb.Problem(fb.ERROR, str(e))])
            return None

    def _edit_logic_site(self, member, entry, tag, site):
        if site.group == "item":                                # an item reward: edit BOTH the item + quantity
            picked = self._logic_item_dialog(site)
            if picked is None:
                return
            self._commit_item_edit(member, entry, tag, site, *picked)
            return
        new = self._logic_value_dialog(site)
        if new is None:
            return
        if site.group != "text" and new == site.old:            # back to the donor value -> just clear the edit
            self._revert_logic_site(member, entry, tag, site)
            return
        self._commit_logic_edit(member, entry, tag, site, new)

    def _logic_item_dialog(self, site):
        """Modal editor for an item reward: pick a new item (name or id, live-resolved) AND, when the quantity
        is uniform across the give-paths, a quantity. Returns ``(new_id, new_count)`` or None."""
        from .. import items
        dlg = QDialog(self)
        dlg.setWindowTitle("Edit item reward")
        form = QFormLayout(dlg)
        form.addRow(QLabel(site.label))
        item_ed = QLineEdit(self._logic_value_str(site, site.old))
        item_ed.setMinimumWidth(260)
        form.addRow("New item", item_ed)
        hint = self._muted_label("")
        form.addRow(hint)

        def on_change(*_):
            try:
                v = self._resolve_logic_value(site, item_ed.text())
                hint.setText(f"→ {self._logic_value_str(site, v)}  (#{v})")
            except ValueError as e:
                hint.setText(f"⚠ {e}")
        item_ed.textChanged.connect(on_change)
        item_ed.selectAll()
        on_change()
        qty_ed = None
        if site.count_old is not None:
            qty_ed = QLineEdit(str(site.count_old))
            form.addRow("Quantity", qty_ed)
        elif site.note:
            form.addRow(self._muted_label(site.note))
        form.addRow(self._ok_cancel(dlg))
        got = self._exec_and_free(dlg, lambda: (item_ed.text(), qty_ed.text() if qty_ed is not None else None))
        if got is None:
            return None
        item_text, qty_text = got
        try:
            new_id = self._resolve_logic_value(site, item_text)
            new_count = site.count_old
            if qty_text is not None:
                txt = qty_text.strip()
                if not txt.isdigit():
                    raise ValueError("quantity must be a whole number")
                new_count = int(txt)
                if not (1 <= new_count <= 255):
                    raise ValueError("quantity must be 1–255 (the AddItem count is one byte)")
        except ValueError as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Bad value"), [fb.Problem(fb.ERROR, str(e))])
            return None
        return new_id, new_count

    def _commit_item_edit(self, member, entry, tag, site, new_id, new_count):
        """Author an item reward edit (give + paired display + quantity), dry-run-validated, into the member's
        logic_edit list. No change (same id + count) clears the site's edits."""
        from .. import logic_edit as LE
        doc = self._doc(member)
        edits = LE.synth_item_edits(site, new_id, new_count)
        cand = LE.upsert_edits(doc.data.get("logic_edit"), edits, drop=LE.site_footprint(site))
        err = self._validate_logic_candidate(member, cand)
        if err:
            self._show_problems(fb.Verdict(fb.ERROR, "Edit not applied — it wouldn't build"),
                                [fb.Problem(fb.ERROR, err)])
            return
        self._set_logic_edits(member, cand)
        self._reconcile_logic_dirty(member)
        self._checkpoint(member, "edit item", f"logic_n:{entry}:{tag}")
        self._mount_logic_node(member, entry, tag)
        qty = f" ×{new_count}" if new_count is not None else ""
        self._show_problems(fb.Verdict(fb.OK,
                            f"{member}: {site.label} → {self._logic_value_str(site, new_id)}{qty}"), [])

    def _commit_logic_edit(self, member, entry, tag, site, new):
        """Author (or replace) ``site``'s edit -> the member's ``logic_edit`` list, AFTER a clean offline
        dry-run (build's verbatim pass). On a validation error nothing is written + the reason is shown."""
        from .. import logic_edit as LE
        doc = self._doc(member)
        cand = LE.upsert_edits(doc.data.get("logic_edit"), LE.synth_edits(site, new),
                               drop=LE.site_footprint(site))
        err = self._validate_logic_candidate(member, cand)
        if err:
            self._show_problems(fb.Verdict(fb.ERROR, "Edit not applied — it wouldn't build"),
                                [fb.Problem(fb.ERROR, err)])
            return
        self._set_logic_edits(member, cand)
        self._touch(member)
        self._checkpoint(member, f"edit {site.group}", f"logic_n:{entry}:{tag}")
        self._mount_logic_node(member, entry, tag)              # re-render with the pending state
        notes = []
        try:                                                   # best-effort text-shadow pre-flight (never blocks)
            from .. import build as _build
            _fld = doc.data.get("field") or {}
            tb = _fld.get("text_block")
            if tb is None and _fld.get("id") is not None:       # resolve the derived default (= the field id)
                tb = _build.default_text_block(_fld["id"])
            hint = _build.shared_text_block_hint_for(cand, tb)
            if hint:
                notes = [fb.Problem(fb.WARN, hint)]
        except Exception:                                      # noqa: BLE001
            notes = []
        self._show_problems(fb.Verdict(fb.OK,
                            f"{member}: {site.label} → {self._logic_value_str(site, new)} (unsaved)"), notes)

    def _revert_logic_site(self, member, entry, tag, site):
        from .. import logic_edit as LE
        doc = self._doc(member)
        self._set_logic_edits(member, LE.upsert_edits(doc.data.get("logic_edit"), [],
                                                      drop=LE.site_footprint(site)))
        self._reconcile_logic_dirty(member)
        self._checkpoint(member, f"revert {site.group}", f"logic_n:{entry}:{tag}")
        self._mount_logic_node(member, entry, tag)

    def _set_logic_edits(self, member, cand):
        """Write the member's ``logic_edit`` list (or drop the key entirely when empty, so a fully-reverted
        field stays byte-identical to the donor and the toml has no empty ``[[logic_edit]]`` noise)."""
        doc = self._doc(member)
        if cand:
            doc.data["logic_edit"] = cand
        else:
            doc.data.pop("logic_edit", None)

    def _validate_logic_candidate(self, member, cand):
        """Dry-run ``cand`` against the member's LOCAL .eb/.mes (mirrors build._validate_logic_edits). Returns
        an error string, or None if every edit applies cleanly + the composed .eb lints clean."""
        from .. import logic_edit as LE
        from .. import eblint
        try:
            eb, _entries, lang_bodies = self._member_logic_inputs(member)
            errs = eblint.errors(eblint.lint_eb(LE.apply_logic_edits(eb, cand)))
            if errs:
                return f"composed .eb: {errs[0]}"            # EbIssue.__str__ (str+EbIssue would TypeError)
            for lang, body in lang_bodies.items():
                LE.apply_logic_text_edits(body, cand, lang)
        except LE.LogicEditError as ex:
            return str(ex)
        except Exception as ex:                                  # noqa: BLE001
            return f"{type(ex).__name__}: {ex}"
        return None

    def _reconcile_logic_dirty(self, member):
        """After a revert, drop the touch flag iff the doc is back to its saved baseline."""
        if member in self._docs and self._docs[member].data == self._clean.get(member):
            self._touched.discard(member)
        else:
            self._touched.add(member)
        self._refresh_dirty_marks()

    def _save_logic(self, member, entry, tag):
        """Persist the member's doc (its authored logic_edit list) to disk + clear the dot."""
        reason = protected_reason(self.member_paths[member])
        if reason:
            self._show_problems(fb.Verdict(fb.ERROR, "Can't save here"),
                                [fb.Problem(fb.ERROR, f"{reason}. Save a copy in a folder of your own.")])
            return
        try:
            self._doc(member)                                    # (loads it if this is the first touch)
            if self._save_member(member) != "saved":             # reloaded from disk / kept: nothing written
                return
        except Exception as e:                                   # noqa: BLE001
            self._show_problems(fb.Verdict(fb.ERROR, "Save failed"), [fb.Problem(fb.ERROR, str(e))])
            return
        self._mark_clean(member)
        self._checkpoint(member, "save logic edits", f"logic_n:{entry}:{tag}")
        self._mount_logic_node(member, entry, tag)          # re-render so the rows flip "(unsaved)" -> "(saved)"
        self._show_problems(fb.Verdict(fb.OK, f"Saved {member} · logic edits",
                                       f"wrote {self.member_paths[member].name}"), [])

    def _reset_logic(self, member, entry, tag):
        """Reset = discard ALL unsaved logic edits AND added effects on this field (restore the saved baseline)."""
        clean = self._clean.get(member, {})
        doc = self._doc(member)
        for key in ("logic_edit", "logic_add"):
            if key in clean:
                doc.data[key] = copy.deepcopy(clean[key])
            else:
                doc.data.pop(key, None)
        self._reconcile_logic_dirty(member)
        self._checkpoint(member, "reset logic edits", f"logic_n:{entry}:{tag}")
        self._mount_logic_node(member, entry, tag)

    # ---- Chocobo Hot & Cold: the dig prize-pool / timer form (a [chocobo] block on a forest fork) ----
    def _mount_chocobo(self, member):
        """The Chocobo Hot & Cold authoring panel: the game TIMER + the 35 dig-prize slots (grouped by RNG
        tier), each editable to an item / gil / nothing. Writes a ``[chocobo]`` block into the member's
        field.toml; every commit is dry-run-validated (resolve → apply → eblint) exactly like the build's
        ``_validate_chocobo``. Only reachable on a verbatim forest fork (the tree node is scan-gated)."""
        from ..content import chocobo as CH
        self._clear_doc()
        self._set_editor_tab("Chocobo Hot & Cold")
        try:
            eb, _entries, _lang = self._member_logic_inputs(member)
            sc = CH.scan(eb)
        except Exception as e:                          # noqa: BLE001
            self._doc_placeholder(f"Could not load the script for {member}: {e}")
            return
        if sc is None:
            self._doc_placeholder("This field has no Chocobo Hot & Cold dig-prize pool "
                                  "(only the forest forks 2950 / 2951 / 2952 do).")
            return
        self._chocobo_scan = getattr(self, "_chocobo_scan", {})
        self._chocobo_scan[member] = sc                 # cache the scan for the row/dialog handlers
        self._header(f"{member}  ·  Chocobo Hot & Cold",
                     "The dig PRIZE POOL + the game TIMER for this forest. Editing a slot authors a [chocobo] "
                     "block; the popup, the award, and the end-tally all read one value, so they always agree. "
                     "Slots you leave alone stay vanilla. Run Check, then Build & Deploy.")
        reason = protected_reason(self.member_paths[member])
        if reason:
            self.doc_host_lay.addWidget(self._warn_label(
                f"⚠ {reason}. Save a copy in a folder of your own to author edits."))
        cfg = self._doc(member).data.get("chocobo") or {}
        # Timer row (always one).
        self.doc_host_lay.addWidget(self._chocobo_timer_row(member, sc, cfg))
        # Prize slots, grouped by RNG tier (5 = rarest → 1 = common), each tier a collapsed disclosure so the
        # panel opens compact (35 rows would be a wall). The tier's edited-count shows on its header.
        edited = sum(1 for s in sc.slots if CH.prize_entry(cfg, s.index) is not None)
        self.doc_host_lay.addWidget(self._muted_label(
            f"{len(sc.slots)} prize slots" + (f" · {edited} edited" if edited else "")))
        tiers = sorted({s.tier for s in sc.slots}, key=lambda t: (t is None, -(t or 0)))
        for tier in tiers:
            slots = [s for s in sc.slots if s.tier == tier]
            ne = sum(1 for s in slots if CH.prize_entry(cfg, s.index) is not None)
            title = (f"Tier {tier}" if tier is not None else "Prizes") + f" — {len(slots)} slot(s)" \
                + (f", {ne} edited" if ne else "")
            rows = [self._chocobo_slot_row(member, sc, s, cfg) for s in slots]
            self.doc_host_lay.addWidget(self._collapsible_rows(title, rows, open_=bool(ne)))
        self._active_save = lambda m=member: self._save_chocobo(m)
        row = QHBoxLayout()
        row.setContentsMargins(0, 8, 0, 0)
        save = QPushButton("Save")
        save.setObjectName("accent")
        save.clicked.connect(lambda _=False: self._save_chocobo(member))
        row.addWidget(save)
        rst = QPushButton("Reset")
        rst.setToolTip("Discard ALL unsaved Chocobo edits on this field (revert to the last save)")
        rst.clicked.connect(lambda _=False: self._reset_chocobo(member))
        row.addWidget(rst)
        row.addStretch(1)
        holder = QWidget()
        holder.setLayout(row)
        self.doc_host_lay.addWidget(holder)
        self.doc_host_lay.addStretch(1)

    def _collapsible_rows(self, title, rows, *, open_=False):
        """A disclosure section holding interactive WIDGET rows (vs :meth:`_collapsible`, which holds text).
        Used to fold the 35 chocobo prize slots into per-tier groups."""
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(2)
        btn = QToolButton()
        btn.setText(title)
        btn.setCheckable(True)
        btn.setChecked(open_)
        btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        btn.setArrowType(Qt.ArrowType.DownArrow if open_ else Qt.ArrowType.RightArrow)
        btn.setProperty("role", "link")
        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(12, 0, 0, 0)
        bl.setSpacing(1)
        for r in rows:
            bl.addWidget(r)
        body.setVisible(open_)

        def _toggle(checked):
            body.setVisible(checked)
            btn.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)
        btn.toggled.connect(_toggle)
        lay.addWidget(btn)
        lay.addWidget(body)
        return box

    def _chocobo_value_str(self, value):
        """Friendly rendering of a raw prize value: an item name, N gil, 'nothing', else a raw id."""
        from ..content import chocobo as CH
        from .. import items
        if value == CH.NOTHING:
            return "nothing"
        if value >= CH.GIL_BASE:
            return f"{value - CH.GIL_BASE} gil"
        return items.name_of(value) or f"item #{value}"

    def _chocobo_entry_value(self, entry):
        """The integer a pending prize entry resolves to, or None if it can't (shown as-is then)."""
        from ..content import chocobo as CH
        try:
            return CH.resolved_value(entry)
        except CH.ChocoboError:
            return None

    def _chocobo_timer_row(self, member, sc, cfg):
        from ..content import chocobo as CH
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 6)
        clean = (self._clean.get(member) or {}).get("chocobo") or {}
        authored = (cfg.get("tuning") or {}).get("timer")
        saved = (clean.get("tuning") or {}).get("timer")
        vanilla = sc.timer.value if sc.timer is not None else None

        def txt():                                 # built again on a theme switch: the ink is inline
            if authored is not None and authored != vanilla:
                secs = authored + 1
                return (f"Timer  →  <b>{authored}</b> (~{secs // 60}:{secs % 60:02d})  "
                        + self._edit_state(authored == saved))
            if vanilla is not None:
                secs = vanilla + 1
                return (f"Timer  <span style='color:{self.pal['muted']};'>= {vanilla} "
                        f"(~{secs // 60}:{secs % 60:02d})</span>")
            return "Timer  <span style='color:%s;'>(none in this field)</span>" % self.pal["muted"]
        lbl = self._live_label(txt)
        lbl.setWordWrap(True)
        h.addWidget(lbl, 1)
        if sc.timer is not None:
            edit = QPushButton("Edit…")
            edit.clicked.connect(lambda _=False: self._edit_chocobo_timer(member))
            h.addWidget(edit)
            if authored is not None:
                rv = QPushButton("Revert")
                rv.clicked.connect(lambda _=False: self._commit_chocobo(
                    member, CH.set_timer(self._doc(member).data.get("chocobo"), None)))
                h.addWidget(rv)
        return w

    def _chocobo_slot_row(self, member, sc, slot, cfg):
        from ..content import chocobo as CH
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 1, 0, 1)
        clean = (self._clean.get(member) or {}).get("chocobo") or {}
        entry = CH.prize_entry(cfg, slot.index)
        saved_entry = CH.prize_entry(clean, slot.index)
        if entry is not None:
            v = self._chocobo_entry_value(entry)
            shown = self._chocobo_value_str(v) if v is not None else "?"
        else:
            shown = self._chocobo_value_str(slot.value)

        def txt():                                 # built again on a theme switch: the ink is inline
            if entry is not None:
                return f"slot {slot.index}  →  <b>{_esc(shown)}</b>  " + self._edit_state(entry == saved_entry)
            return f"slot {slot.index}  <span style='color:{self.pal['muted']};'>= {_esc(shown)}</span>"
        lbl = self._live_label(txt)
        lbl.setWordWrap(True)
        h.addWidget(lbl, 1)
        edit = QPushButton("Edit…")
        edit.clicked.connect(lambda _=False, s=slot: self._edit_chocobo_slot(member, s))
        h.addWidget(edit)
        if entry is not None:
            rv = QPushButton("Revert")
            rv.clicked.connect(lambda _=False, s=slot: self._commit_chocobo(
                member, CH.set_prize(self._doc(member).data.get("chocobo"), s.index, None)))
            h.addWidget(rv)
        return w

    def _edit_chocobo_timer(self, member):
        from ..content import chocobo as CH
        sc = self._chocobo_scan.get(member)
        cur = (self._doc(member).data.get("chocobo", {}).get("tuning") or {}).get("timer")
        vanilla = sc.timer.value if sc and sc.timer else 60
        dlg = QDialog(self)
        dlg.setWindowTitle("Chocobo timer")
        form = QFormLayout(dlg)
        form.addRow(QLabel("Game timer seed (in-game seconds = seed × difficulty + 1)"))
        ed = QLineEdit(str(cur if cur is not None else vanilla))
        ed.setMinimumWidth(120)
        form.addRow("Seconds", ed)
        form.addRow(self._muted_label("Difficulty is a runtime multiplier (≥1); the preview shows the "
                                      "shortest time (difficulty 1)."))
        hint = self._muted_label("")
        form.addRow(hint)

        def on_change(*_):
            t = ed.text().strip()
            if t.isdigit() and 1 <= int(t) <= 0xFFFF:
                secs = int(t) + 1
                hint.setText(f"→ ~{secs // 60}:{secs % 60:02d} on the clock at difficulty 1")
            else:
                hint.setText("⚠ enter a whole number 1–65535")
        ed.textChanged.connect(on_change)
        ed.selectAll()
        on_change()
        form.addRow(self._ok_cancel(dlg))
        t = self._exec_and_free(dlg, lambda: ed.text().strip())
        if t is None:
            return
        if not (t.isdigit() and 1 <= int(t) <= 0xFFFF):
            self._show_problems(fb.Verdict(fb.ERROR, "Bad timer"),
                                [fb.Problem(fb.ERROR, "timer must be a whole number 1–65535")])
            return
        val = None if (sc and sc.timer and int(t) == sc.timer.value) else int(t)
        self._commit_chocobo(member, CH.set_timer(self._doc(member).data.get("chocobo"), val))

    def _edit_chocobo_slot(self, member, slot):
        from ..content import chocobo as CH
        cur = CH.prize_entry(self._doc(member).data.get("chocobo"), slot.index)
        entry = self._chocobo_prize_dialog(slot, cur)
        if entry is None:                                # cancel
            return
        if entry == "__revert__":                        # back to vanilla
            self._commit_chocobo(member, CH.set_prize(self._doc(member).data.get("chocobo"), slot.index, None))
            return
        # a set that resolves back to the vanilla value -> just clear the override (keeps the block clean)
        try:
            if CH.resolved_value(entry) == slot.value:
                self._commit_chocobo(member, CH.set_prize(self._doc(member).data.get("chocobo"), slot.index, None))
                return
        except CH.ChocoboError:
            pass
        self._commit_chocobo(member, CH.set_prize(self._doc(member).data.get("chocobo"), slot.index, entry))

    def _chocobo_prize_dialog(self, slot, current=None):
        """Modal editor for one prize slot: Item / Gil / Nothing (+ Vanilla to revert). ``current`` is the
        slot's existing override (prefilled), if any. Returns an entry dict
        ({"item":…}|{"gil":…}|{"nothing":True}), the string ``"__revert__"``, or None on cancel."""
        from ..content import chocobo as CH
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Prize — slot {slot.index}")
        form = QFormLayout(dlg)
        form.addRow(QLabel(f"Slot {slot.index} · vanilla = {self._chocobo_value_str(slot.value)}"
                           + (f" · tier {slot.tier}" if slot.tier is not None else "")))
        kind = QComboBox()
        kind.addItems(["Item", "Gil", "Nothing", "Vanilla (revert)"])
        form.addRow("Award", kind)
        ed = QLineEdit()
        ed.setMinimumWidth(220)
        form.addRow("Value", ed)
        hint = self._muted_label("")
        form.addRow(hint)

        def build_entry():
            k = kind.currentIndex()
            if k == 0:
                return {"item": ed.text().strip()}
            if k == 1:
                t = ed.text().strip()
                return {"gil": int(t)} if t.lstrip("-").isdigit() else {"gil": t}
            if k == 2:
                return {"nothing": True}
            return "__revert__"

        def on_change(*_):
            k = kind.currentIndex()
            ed.setEnabled(k in (0, 1))
            ed.setPlaceholderText({0: "item name or id", 1: "gil amount"}.get(k, ""))
            if k == 2:
                hint.setText("→ the dig finds nothing")
                return
            if k == 3:
                hint.setText(f"→ vanilla ({self._chocobo_value_str(slot.value)})")
                return
            try:
                v = CH.resolved_value(build_entry())
                hint.setText(f"→ {self._chocobo_value_str(v)}")
            except CH.ChocoboError as e:
                hint.setText(f"⚠ {e}")
        kind.currentIndexChanged.connect(on_change)
        ed.textChanged.connect(on_change)
        if current:                                      # prefill from the slot's existing override
            if "item" in current:
                kind.setCurrentIndex(0); ed.setText(str(current["item"]))
            elif "gil" in current:
                kind.setCurrentIndex(1); ed.setText(str(current["gil"]))
            elif "nothing" in current:
                kind.setCurrentIndex(2)
            elif "value" in current:
                kind.setCurrentIndex(1); ed.setText(str(current["value"]))
        on_change()
        form.addRow(self._ok_cancel(dlg))
        entry = self._exec_and_free(dlg, build_entry)
        if entry is None:
            return None
        if entry == "__revert__":
            return "__revert__"
        try:
            CH.resolved_value(entry)                     # validate before returning
        except CH.ChocoboError as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Bad prize"), [fb.Problem(fb.ERROR, str(e))])
            return None
        return entry

    def _commit_chocobo(self, member, cfg):
        """Write ``cfg`` (a [chocobo] block) into the member's doc AFTER a clean dry-run (resolve → apply →
        eblint against the LOCAL .eb, mirroring build._validate_chocobo). Nothing written on a bad value."""
        err = self._validate_chocobo_candidate(member, cfg)
        if err:
            self._show_problems(fb.Verdict(fb.ERROR, "Edit not applied — it wouldn't build"),
                                [fb.Problem(fb.ERROR, err)])
            return
        doc = self._doc(member)
        if cfg and (cfg.get("prize") or cfg.get("tuning")):
            doc.data["chocobo"] = cfg
        else:
            doc.data.pop("chocobo", None)
        self._reconcile_logic_dirty(member)              # kind-agnostic: touch iff doc != saved baseline
        self._checkpoint(member, "edit chocobo", "chocobo")
        self._mount_chocobo(member)

    def _validate_chocobo_candidate(self, member, cfg):
        """Dry-run a [chocobo] cfg against the member's LOCAL .eb (mirrors build._validate_chocobo). Returns an
        error string, or None if it resolves + the composed .eb lints clean."""
        from ..content import chocobo as CH
        from .. import logic_edit as LE
        from .. import eblint
        try:
            eb, _entries, _lang = self._member_logic_inputs(member)
            edits = CH.resolve_edits(eb, cfg)
            errs = eblint.errors(eblint.lint_eb(LE.apply_logic_edits(eb, edits)))
            if errs:
                return f"composed .eb: {errs[0]}"
        except (CH.ChocoboError, LE.LogicEditError) as ex:
            return str(ex)
        except Exception as ex:                          # noqa: BLE001
            return f"{type(ex).__name__}: {ex}"
        return None

    def _save_chocobo(self, member):
        reason = protected_reason(self.member_paths[member])
        if reason:
            self._show_problems(fb.Verdict(fb.ERROR, "Can't save here"),
                                [fb.Problem(fb.ERROR, f"{reason}. Save a copy in a folder of your own.")])
            return
        try:
            self._doc(member)                            # (loads it if this is the first touch)
            if self._save_member(member) != "saved":     # reloaded from disk / kept: nothing written
                return
        except Exception as e:                           # noqa: BLE001
            self._show_problems(fb.Verdict(fb.ERROR, "Save failed"), [fb.Problem(fb.ERROR, str(e))])
            return
        self._mark_clean(member)
        self._checkpoint(member, "save chocobo", "chocobo")
        self._mount_chocobo(member)
        self._show_problems(fb.Verdict(fb.OK, f"Saved {member} · Chocobo Hot & Cold",
                                       f"wrote {self.member_paths[member].name}"), [])

    def _reset_chocobo(self, member):
        clean = self._clean.get(member, {})
        doc = self._doc(member)
        if "chocobo" in clean:
            doc.data["chocobo"] = copy.deepcopy(clean["chocobo"])
        else:
            doc.data.pop("chocobo", None)
        self._reconcile_logic_dirty(member)
        self._checkpoint(member, "reset chocobo", "chocobo")
        self._mount_chocobo(member)

    # ---- [[logic_add]] authoring: length-changing effects (give item/gil, set flag, show line) ----
    def _routine_adds(self, member, entry, tag):
        """``[(list_index, add)]`` for the doc's ``[[logic_add]]`` entries that target this (entry, tag)."""
        out = []
        for i, a in enumerate(self._doc(member).data.get("logic_add") or []):
            if isinstance(a, dict) and a.get("entry") == entry and a.get("tag") == tag:
                out.append((i, a))
        return out

    def _effect_phrase(self, kind, add):
        """The 'what it does' phrase for an effect kind (give item/gil, set flag, show line) -- shared by the
        ``[[logic_add]]`` row label and the ``menu_row`` label (whose ``effect`` names the same payload)."""
        if kind == "give_item":
            from .. import items
            it = add.get("item")
            nm = items.name_of(it) if isinstance(it, int) else str(it)
            return f"give {nm} ×{add.get('count', 1)}"
        if kind == "give_gil":
            return f"give {add.get('amount')} gil"
        if kind == "set_flag":
            return f"set flag {add.get('flag')} = {add.get('value', 1)}"
        if kind == "show_line":
            return f'show "{self._short(add.get("message", ""))}"'
        return str(kind)

    def _logic_add_label(self, add):
        """A friendly one-line rendering of a ``[[logic_add]]`` (what it does + where it's inserted)."""
        from ..eb import disasm
        kind = add.get("kind")
        if kind == "menu_row":                                     # a new choice-menu row (no prepend/after place)
            eff = add.get("effect")
            extra = (f' + “{self._short(add.get("message"))}”'
                     if (add.get("message") and eff != "show_line") else "")
            return (f'menu row “{self._short(add.get("label", ""))}” → {self._effect_phrase(eff, add)}{extra} '
                    f'(txid {add.get("menu_txid")})')
        where = add.get("where", "prepend")
        place = ("at start" if where != "after"
                 else f"after {disasm.op_name(add.get('after_op'))} #{add.get('after_nth', 0)}")
        body = self._effect_phrase(kind, add)
        msg = add.get("message")
        extra = f' + “{self._short(msg)}”' if (msg and kind != "show_line") else ""
        return f"{body}{extra} ({place})"

    @staticmethod
    def _short(s, n=40):
        s = " ".join(str(s or "").split())
        return s if len(s) <= n else s[:n] + "…"

    def _mount_logic_add_section(self, member, entry, tag, eb):
        """The ``[[logic_add]]`` block for this routine: a header + 'Add effect…' button, then each existing
        added effect (with Remove). Adds are length-CHANGING (give item/gil, set flag, show line), guarded so
        they fire once; the read-only tree above still shows the donor's original bytecode."""
        adds = self._routine_adds(member, entry, tag)
        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 12, 0, 0)
        title = QLabel(f"Added effects{f' · {len(adds)}' if adds else ''}")
        title.setProperty("role", "strong")
        hdr.addWidget(title)
        hdr.addStretch(1)
        addbtn = QPushButton("Add effect…")
        addbtn.setToolTip("Insert a give-item / give-gil / set-flag / show-line effect into this routine "
                          "(a length-changing [[logic_add]], guarded so it fires once)")
        addbtn.clicked.connect(lambda _=False: self._add_logic_effect(member, entry, tag, eb))
        hdr.addWidget(addbtn)
        if self._menu_txid_hint(eb, entry, tag) is not None:    # only where this routine HAS a choice menu
            rowbtn = QPushButton("Add menu row…")
            rowbtn.setToolTip("Add a NEW selectable row to the choice menu in this routine (a [[logic_add]] "
                              "menu_row: the row label + its dispatch arm + the availability mask, at once)")
            rowbtn.clicked.connect(lambda _=False: self._add_menu_row(member, entry, tag, eb))
            hdr.addWidget(rowbtn)
        hw = QWidget()
        hw.setLayout(hdr)
        self.doc_host_lay.addWidget(hw)
        for idx, add in adds:
            self.doc_host_lay.addWidget(self._logic_add_row(member, entry, tag, idx, add))

    def _logic_add_row(self, member, entry, tag, idx, add):
        """One added-effect row: 'give Phoenix Down ×1 (after AddItem #0)  (unsaved)'  [Remove]."""
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 2)
        # POSITION-aware: this exact add is "(saved)" iff the saved baseline holds an equal dict at the SAME
        # list index (a plain `in` would mislabel a value-identical NEW duplicate as already-saved).
        baseline = (self._clean.get(member) or {}).get("logic_add") or []
        saved = idx < len(baseline) and baseline[idx] == add
        what = _esc(self._logic_add_label(add))
        lbl = self._live_label(lambda: f"{what}  " + self._edit_state(saved))   # re-built on a theme switch
        lbl.setWordWrap(True)
        h.addWidget(lbl, 1)
        rm = QPushButton("Remove")
        rm.clicked.connect(lambda _=False, i=idx: self._revert_logic_add(member, entry, tag, i))
        h.addWidget(rm)
        return w

    def _add_logic_effect(self, member, entry, tag, eb):
        reason = protected_reason(self.member_paths[member])
        if reason:
            self._show_problems(fb.Verdict(fb.ERROR, "Can't author here"),
                                [fb.Problem(fb.ERROR, f"{reason}. Save a copy in a folder of your own.")])
            return
        add = self._logic_add_dialog(member, entry, tag, eb)
        if add is not None:
            self._commit_logic_add(member, entry, tag, add)

    def _routine_anchors(self, eb, entry, tag):
        """``[(after_op, after_nth, label)]`` for each instruction in the routine -- the 'after' placement
        choices (anchor the insert after the after_nth-th occurrence of after_op)."""
        from ..eb.model import EbScript
        from ..eb import disasm
        try:
            s = EbScript.from_bytes(eb)
            e = s.entry(entry)
            f = None if e.empty else e.func_by_tag(tag)
        except Exception:                                          # noqa: BLE001
            return []
        if f is None:
            return []
        out, seen = [], {}
        for k, i in enumerate(s.instrs(f)):
            nth = seen.get(i.op, 0)
            seen[i.op] = nth + 1
            arg = ""
            try:
                if i.imm(0) is not None:
                    arg = f"({i.imm(0)})"
            except Exception:                                      # noqa: BLE001
                arg = ""
            out.append((i.op, nth, f"#{k}: {disasm.op_name(i.op)}{arg}"))
        return out

    def _logic_add_dialog(self, member, entry, tag, eb):
        """Author one ``[[logic_add]]`` for this routine: pick a kind (give item/gil, set flag, show line), a
        placement (at start, or after an instruction), and an optional/required message. Returns the add dict
        or None. The heavy validation happens at commit (build.dry_run_logic_adds)."""
        from .. import flags as _flags
        dlg = QDialog(self)
        dlg.setWindowTitle("Add effect")
        outer = QVBoxLayout(dlg)
        form = QFormLayout()
        outer.addLayout(form)

        kind = QComboBox()
        for label, data in (("Give item", "give_item"), ("Give gil", "give_gil"),
                            ("Set story flag", "set_flag"), ("Show line", "show_line")):
            kind.addItem(label, data)
        form.addRow("Effect", kind)

        stack = QStackedWidget()
        gi = QWidget(); gif = QFormLayout(gi); gif.setContentsMargins(0, 0, 0, 0)
        item_ed = QLineEdit("Potion"); gi_count = QLineEdit("1")
        gif.addRow("Item", item_ed); gif.addRow("Count", gi_count)
        gi_hint = self._muted_label(""); gif.addRow(gi_hint)
        gg = QWidget(); ggf = QFormLayout(gg); ggf.setContentsMargins(0, 0, 0, 0)
        gil_ed = QLineEdit("1000"); ggf.addRow("Amount", gil_ed)
        sf = QWidget(); sff = QFormLayout(sf); sff.setContentsMargins(0, 0, 0, 0)
        flag_ed = QLineEdit(str(_flags.FIRST_SAFE_FLAG)); val_ed = QLineEdit("1")
        sff.addRow("Flag index", flag_ed); sff.addRow("Value (0/1)", val_ed)
        sff.addRow(self._muted_label(f"An explicit safe-band index ≥ {_flags.FIRST_SAFE_FLAG}."))
        sl = QWidget(); slf = QFormLayout(sl); slf.setContentsMargins(0, 0, 0, 0)
        slf.addRow(self._muted_label("The message below IS the effect (a dialogue window)."))
        for w in (gi, gg, sf, sl):
            stack.addWidget(w)
        form.addRow(stack)

        msg_ed = QPlainTextEdit("")
        msg_ed.setMinimumSize(QSize(360, 60))
        msg_lbl = QLabel("Message")
        form.addRow(msg_lbl, msg_ed)
        msg_hint = self._muted_label("")
        form.addRow(msg_hint)

        place = QComboBox()
        place.addItem("At start of routine", "prepend")
        place.addItem("After an instruction…", "after")
        form.addRow("Where", place)
        anchors = self._routine_anchors(eb, entry, tag)
        anchor = QComboBox()
        for op, nth, label in anchors:
            anchor.addItem(label, (op, nth))
        anchor_lbl = QLabel("Anchor")
        form.addRow(anchor_lbl, anchor)

        def sync(*_):
            k = kind.currentData()
            stack.setCurrentIndex({"give_item": 0, "give_gil": 1, "set_flag": 2, "show_line": 3}[k])
            is_show = (k == "show_line")
            msg_lbl.setText("Message (required)" if is_show else "Message")
            after = (place.currentData() == "after")
            anchor.setVisible(after and bool(anchors))
            anchor_lbl.setVisible(after and bool(anchors))
            if after and not anchors:
                msg_hint.setText("⚠ this routine has no instructions to anchor after — use 'At start'.")
            elif is_show:
                msg_hint.setText("Shown in a dialogue window when this fires (once-guarded).")
            else:
                msg_hint.setText("Optional — pops a “Received…” style window when the effect fires.")

        def on_item(*_):
            from .. import items
            t = item_ed.text().strip()
            try:
                v = int(t) if t.isdigit() else items.resolve(t)
                gi_hint.setText(f"→ {items.name_of(v) or ('item #' + str(v))}  (#{v})")
            except ValueError as ex:
                gi_hint.setText(f"⚠ {ex}")

        kind.currentIndexChanged.connect(sync)
        place.currentIndexChanged.connect(sync)
        item_ed.textChanged.connect(on_item)
        on_item()
        sync()
        outer.addWidget(self._ok_cancel(dlg))
        got = self._exec_and_free(dlg, lambda: (
            kind.currentData(), place.currentData(), anchor.currentData() if anchors else None,
            item_ed.text(), gi_count.text(), gil_ed.text(), flag_ed.text(), val_ed.text(), msg_ed.toPlainText()))
        if got is None:
            return None
        k, where, anchored, *texts = got
        try:
            return self._build_logic_add(k, entry, tag, where, anchored, anchors, *texts)
        except ValueError as ex:
            self._show_problems(fb.Verdict(fb.ERROR, "Bad value"), [fb.Problem(fb.ERROR, str(ex))])
            return None

    def _build_logic_add(self, kind, entry, tag, placement, anchor_data, anchors,
                         item_text, count_text, gil_text, flag_text, val_text, message):
        """Assemble + light-validate a ``[[logic_add]]`` dict from the dialog inputs (raises ValueError on a
        bad field; the full build dry-run runs at commit)."""
        from .. import items
        add = {"kind": kind, "entry": entry, "tag": tag}
        if placement == "after":
            if not anchors:
                raise ValueError("no instruction to anchor after — use 'At start of routine'")
            op, nth = anchor_data
            add["where"] = "after"
            add["after_op"] = int(op)
            add["after_nth"] = int(nth)
        if kind == "give_item":
            t = item_text.strip()
            (int(t) if t.isdigit() else items.resolve(t))          # validate it resolves
            add["item"] = int(t) if t.isdigit() else t
            cnt = self._pos_int(count_text, "count", 1, 255)
            if cnt != 1:
                add["count"] = cnt
        elif kind == "give_gil":
            add["amount"] = self._pos_int(gil_text, "amount", 1, 9_999_999)
        elif kind == "set_flag":
            add["flag"] = self._pos_int(flag_text, "flag index", 0, 65535)
            v = self._pos_int(val_text, "value", 0, 1) if (val_text or "").strip() else 1
            if v != 1:
                add["value"] = v
        msg = (message or "").strip()
        if kind == "show_line":
            if not msg:
                raise ValueError("a show-line needs a message")
            add["message"] = msg
        elif msg:
            add["message"] = msg
        return add

    @staticmethod
    def _pos_int(text, label, lo, hi):
        try:
            v = int((text or "").strip())                       # int() rejects "--5"/"5-3"/"" cleanly
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a whole number")
        if not (lo <= v <= hi):
            raise ValueError(f"{label} must be {lo}–{hi}")
        return v

    # ---- menu_row authoring: a NEW selectable+labelled choice-menu row ------------------------------
    def _menu_txid_hint(self, eb, entry, tag):
        """Best-effort: the ``.mes`` txid of a choice menu in this routine (the WindowSync just before a base-0
        contiguous GetChoose switch), to PRE-FILL the dialog. None if the routine has no such menu."""
        from ..eb import disasm
        from ..eb.model import EbScript
        window_ops = {0x1F: 2, 0x20: 2, 0x95: 3, 0x96: 3}
        try:
            s = EbScript.from_bytes(eb)
            e = s.entry(entry)
            f = None if e.empty else e.func_by_tag(tag)
            if f is None:
                return None
            ins = list(s.instrs(f))
        except Exception:                                          # noqa: BLE001
            return None
        for sw in ins:
            if sw.op not in (0x0B, 0x0D):
                continue
            si = disasm.decode_switch(sw)
            if si is None or si.base != 0:
                continue
            wins = [i for i in ins if i.op in window_ops and i.off < sw.off]
            if wins:
                t = wins[-1].imm(window_ops[wins[-1].op])
                if t is not None:
                    return t
        return None

    def _build_menu_row(self, entry, tag, menu_txid_text, label, effect_kind,
                        item_text, count_text, gil_text, flag_text, val_text, message):
        """Assemble a ``[[logic_add]] kind="menu_row"`` dict from the dialog inputs (raises ValueError on a bad
        field; the full build dry-run runs at commit). Reuses :meth:`_build_logic_add` for the row's effect
        payload, then drops the prepend/after placement keys a dispatch row doesn't use."""
        lbl = (label or "").strip()
        if not lbl:
            raise ValueError("a menu row needs a label (the option text shown in the menu)")
        if "\n" in lbl:
            raise ValueError("a menu row label can't contain a newline")
        txid = self._pos_int(menu_txid_text, "menu text id", 0, 65535)
        eff = self._build_logic_add(effect_kind, entry, tag, "prepend", None, [],
                                    item_text, count_text, gil_text, flag_text, val_text, message)
        payload = {k: v for k, v in eff.items() if k not in ("kind", "entry", "tag")}
        return {"kind": "menu_row", "entry": entry, "tag": tag, "menu_txid": txid,
                "label": lbl, "effect": effect_kind, **payload}

    def _add_menu_row(self, member, entry, tag, eb):
        reason = protected_reason(self.member_paths[member])
        if reason:
            self._show_problems(fb.Verdict(fb.ERROR, "Can't author here"),
                                [fb.Problem(fb.ERROR, f"{reason}. Save a copy in a folder of your own.")])
            return
        add = self._menu_row_dialog(member, entry, tag, eb)
        if add is not None:
            self._commit_logic_add(member, entry, tag, add)

    def _menu_row_dialog(self, member, entry, tag, eb):
        """Author a ``[[logic_add]] kind="menu_row"``: the menu's text id + the new row label, the row's effect
        (give item/gil, set flag, show line), and an optional announce. Returns the add dict or None. The heavy
        validation (1:1 menu, [PCHM] reject, row alignment) happens at commit (build.dry_run_logic_adds)."""
        from .. import flags as _flags
        dlg = QDialog(self)
        dlg.setWindowTitle("Add menu row")
        outer = QVBoxLayout(dlg)
        form = QFormLayout()
        outer.addLayout(form)
        form.addRow(self._muted_label(
            "Adds a new selectable row to an existing choice menu in this routine. "
            "Picking the row runs the effect below; the row appears last."))

        hint = self._menu_txid_hint(eb, entry, tag)
        txid_ed = QLineEdit("" if hint is None else str(hint))
        form.addRow("Menu text id", txid_ed)
        form.addRow(self._muted_label("The .mes entry holding the menu's prompt + rows (the WindowSync txid)"
                                      + ("." if hint is None else " — pre-filled from this routine's menu.")))
        label_ed = QLineEdit("Get a free Potion!")
        form.addRow("Row label", label_ed)

        kind = QComboBox()
        for label, data in (("Give item", "give_item"), ("Give gil", "give_gil"),
                            ("Set story flag", "set_flag"), ("Show line", "show_line")):
            kind.addItem(label, data)
        form.addRow("When picked", kind)

        stack = QStackedWidget()
        gi = QWidget(); gif = QFormLayout(gi); gif.setContentsMargins(0, 0, 0, 0)
        item_ed = QLineEdit("Potion"); count_ed = QLineEdit("1")
        gif.addRow("Item", item_ed); gif.addRow("Count", count_ed)
        gi_hint = self._muted_label(""); gif.addRow(gi_hint)
        gg = QWidget(); ggf = QFormLayout(gg); ggf.setContentsMargins(0, 0, 0, 0)
        gil_ed = QLineEdit("1000"); ggf.addRow("Amount", gil_ed)
        sf = QWidget(); sff = QFormLayout(sf); sff.setContentsMargins(0, 0, 0, 0)
        flag_ed = QLineEdit(str(_flags.FIRST_SAFE_FLAG)); val_ed = QLineEdit("1")
        sff.addRow("Flag index", flag_ed); sff.addRow("Value (0/1)", val_ed)
        sff.addRow(self._muted_label(f"An explicit safe-band index ≥ {_flags.FIRST_SAFE_FLAG}."))
        sl = QWidget(); slf = QFormLayout(sl); slf.setContentsMargins(0, 0, 0, 0)
        slf.addRow(self._muted_label("The message below IS the effect (a dialogue window)."))
        for w in (gi, gg, sf, sl):
            stack.addWidget(w)
        form.addRow(stack)

        msg_ed = QPlainTextEdit("")
        msg_ed.setMinimumSize(QSize(360, 56))
        msg_lbl = QLabel("Message")
        form.addRow(msg_lbl, msg_ed)
        msg_hint = self._muted_label("")
        form.addRow(msg_hint)

        def sync(*_):
            k = kind.currentData()
            stack.setCurrentIndex({"give_item": 0, "give_gil": 1, "set_flag": 2, "show_line": 3}[k])
            msg_lbl.setText("Message (required)" if k == "show_line" else "Message")
            msg_hint.setText("Shown in a dialogue window when this row is picked (once-guarded)."
                             if k == "show_line"
                             else "Optional — pops a “Received…” style window when the row's effect fires.")

        def on_item(*_):
            from .. import items
            t = item_ed.text().strip()
            try:
                v = int(t) if t.isdigit() else items.resolve(t)
                gi_hint.setText(f"→ {items.name_of(v) or ('item #' + str(v))}  (#{v})")
            except ValueError as ex:
                gi_hint.setText(f"⚠ {ex}")

        kind.currentIndexChanged.connect(sync)
        item_ed.textChanged.connect(on_item)
        on_item()
        sync()
        outer.addWidget(self._ok_cancel(dlg))
        got = self._exec_and_free(dlg, lambda: (
            txid_ed.text(), label_ed.text(), kind.currentData(), item_ed.text(), count_ed.text(), gil_ed.text(),
            flag_ed.text(), val_ed.text(), msg_ed.toPlainText()))
        if got is None:
            return None
        try:
            return self._build_menu_row(entry, tag, *got)
        except ValueError as ex:
            self._show_problems(fb.Verdict(fb.ERROR, "Bad value"), [fb.Problem(fb.ERROR, str(ex))])
            return None

    def _set_logic_adds(self, member, cand):
        """Write the member's ``logic_add`` list (or drop the key when empty, so a fully-reverted field stays
        byte-identical to the donor)."""
        doc = self._doc(member)
        if cand:
            doc.data["logic_add"] = cand
        else:
            doc.data.pop("logic_add", None)

    def _validate_logic_add_candidate(self, member, cand_adds):
        """Dry-run ``cand_adds`` (+ the member's CURRENT, possibly-unsaved logic_edit) against its LOCAL
        .eb/.mes via build.dry_run_logic_adds -- the EXACT build path. Returns an error string, or None."""
        from .. import build as _build
        try:
            proj = _build.FieldProject.load(self.member_paths[member])
        except Exception as ex:                                    # noqa: BLE001
            return f"{type(ex).__name__}: {ex}"
        proj.raw["logic_edit"] = self._doc(member).data.get("logic_edit") or []
        proj.raw["logic_add"] = cand_adds
        return _build.dry_run_logic_adds(proj)

    def _commit_logic_add(self, member, entry, tag, add):
        """Append a new ``[[logic_add]]`` after a clean offline dry-run (build's verbatim add pass). On a
        validation error nothing is written + the reason is shown."""
        doc = self._doc(member)
        cand = (doc.data.get("logic_add") or []) + [add]
        err = self._validate_logic_add_candidate(member, cand)
        if err:
            self._show_problems(fb.Verdict(fb.ERROR, "Effect not added — it wouldn't build"),
                                [fb.Problem(fb.ERROR, err)])
            return
        self._set_logic_adds(member, cand)
        self._touch(member)
        self._checkpoint(member, f"add {add.get('kind')}", f"logic_n:{entry}:{tag}")
        self._mount_logic_node(member, entry, tag)
        self._show_problems(fb.Verdict(fb.OK, f"{member}: + {self._logic_add_label(add)} (unsaved)"), [])

    def _revert_logic_add(self, member, entry, tag, idx):
        doc = self._doc(member)
        lst = list(doc.data.get("logic_add") or [])
        if 0 <= idx < len(lst):
            lst.pop(idx)
        self._set_logic_adds(member, lst)
        self._reconcile_logic_dirty(member)
        self._checkpoint(member, "remove effect", f"logic_n:{entry}:{tag}")
        self._mount_logic_node(member, entry, tag)

    # ---- tree right-click / Delete-key: Add to a group, Delete an entity, Remove a single section ----
    def _context_actions(self, item):
        """``[(label, callback), ...]`` for a right-click / Delete on a tree node: add to a list group,
        delete a list entity, or remove an existing single section. Empty for field / camera / an absent
        single (nothing to do there)."""
        p = self._payload(item)
        if p and p[0] in ("jset", "journey") and self.manifest is not None:
            acts = [("Add journey…", self.on_add_journey_row)]   # the hub root: add a menu row (selector builder)
            if p[0] == "jset":                                   # the hub ROOT: edit journey-GLOBAL shared flags
                acts.append(("Shared flags…", self.on_journey_shared_flags))
            if self._has_multi_arc():                            # a multi-campaign arc -> grow it region-by-region
                acts.append(("Add region to arc…", self.on_add_region_to_arc))
            if p[0] == "journey" and ":" in (p[2] or ""):        # a journey row: seed it + offer Remove (Delete-key)
                jid = p[2].split(":", 1)[1]
                acts.append(("Set base party / seed…", lambda j=jid: self.on_set_journey_seed(j)))
                acts.append(("Set tuning (player stats)…", lambda j=jid: self.on_set_journey_tuning(j)))
                acts.append((f"Remove journey '{jid}'", lambda j=jid: self.on_remove_journey_row(j)))
            return acts
        if p and p[0] == "campaign" and self.plan is not None and self.campaign_path is not None:
            return [("Add field…", self.on_add_field),      # the campaign root: scaffold a new member
                    ("Shared flags…", self.on_campaign_shared_flags)]   # cross-field named story flags
        fa = self._ancestor_field(item)
        if not p or fa is None:
            return []
        kind, _label, key = p
        member = self._payload(fa)[1]
        if kind == "group" and key in _LIST_DEFAULTS:                        # NPCs (n) -> Add NPC
            sing = _LIST_SINGULAR.get(key, key)
            return [(f"Add {sing}", lambda: self._add_list_item(member, key))]
        if kind == "undef_spatial":                                          # scene-placed, no field def -> Define
            section, nm = key.split(":", 1)
            sing = _LIST_SINGULAR.get(section, section)
            return [(f"Define {sing} '{nm}'", lambda: self._add_list_item(member, section, name=nm))]
        if kind == "object" and ":" in key:                                  # npc:2 / choice:0 -> Delete
            section, idx = key.split(":")
            sing = _LIST_SINGULAR.get(section, section)
            return [(f"Delete {sing}",
                     lambda: self._delete_object(member, section, single=False, idx=int(idx), label=sing))]
        if kind == "object" and key in dict(_SINGLE) and key in self._doc(member).data:  # an existing single
            noun = _single_noun(key)
            return [(f"Remove {noun}", lambda: self._delete_object(member, key, single=True, label=noun))]
        return []

    def _tree_menu(self, pos):
        item = self.tree.itemAt(pos)
        actions = self._context_actions(item) if item is not None else []
        if not actions:
            return
        menu = QMenu(self)
        for label, cb in actions:
            menu.addAction(label, cb)
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _delete_selected(self):
        """Delete-key on the focused tree: run the selected node's Delete/Remove action (if any)."""
        item = self.tree.currentItem()
        if item is None:
            return
        for label, cb in self._context_actions(item):
            if label.startswith(("Delete", "Remove")):
                cb()
                return

    def _add_list_item(self, member, kind, name=None):
        """Append a default entity to ``member``'s ``kind`` list, refresh the tree, and open the new item's
        editor (so you land straight in the form to fill it in). ``name`` overrides the default name -- used
        by 'Define' on a scene-placed (Blender) entity, so the new logic row joins the scene position BY
        NAME (the field/scene merge key)."""
        if not self._commit_active_ck():             # fold+checkpoint any pending edit first (its own step);
            return                                   # an invalid open form blocks adding (fix it first)
        doc = self._doc(member)
        lst = doc.data.setdefault(kind, [])
        new = copy.deepcopy(_LIST_DEFAULTS[kind])
        if name is not None:                          # 'Define' a scene-placed entity -> match its name
            new["name"] = name
        elif kind == "npc":                           # never a field of twins named "NPC" — names are
            new["name"] = names.fresh_npc_name(       # load-bearing (behavior units + the scene merge
                n.get("name") for n in lst)           # bind by name); playtest-asked FF9 flavour
        if kind == "flag":                            # a flag IS a save bit: it gets one nothing else uses.
            free = self._free_flag(member, doc.data)  # None = nothing free -> 0, which Problems refuses
            new["index"] = free if free is not None else 0   # out loud (never a guess that looks valid)
        elif kind == "chest":                         # ...and so does a chest's opened-flag. It is WRITTEN
            free = self._free_flag(member, doc.data)  # IN THE ROW, which is what lets it be automatic: a
            if free is not None:                      # stored number does not move when rows are added or
                new["flag"] = free                    # reordered (a number worked out at build time does)
        elif kind == "event":                         # an event's once-flag, for the same reason: left to
            free = self._free_flag(member, doc.data, kind="event")   # the build it is numbered by its
            if free is not None:                      # place among the events, and deleting an earlier one
                new["flag"] = free                    # makes a saved game remember the wrong event as fired
        lst.append(new)
        idx = len(lst) - 1
        self._touch(member)                           # the new default entity is an unsaved change
        self._checkpoint(member, f"add {_LIST_SINGULAR.get(kind, kind)}", f"{kind}:{idx}")  # the add = one step
        self.tree.blockSignals(True)                 # rebuild the object subtree without spurious selections
        self._refresh_objects(member)
        self.tree.blockSignals(False)
        self._select_object(member, f"{kind}:{idx}")  # fires _on_select -> mounts the new item's form (no-op fold)
        self.tabs.setCurrentWidget(self.editor_page)   # adding is an explicit edit -> show the Editor

    def _free_flag(self, member, data, *, kind=None, skip=None) -> "int | None":
        """A free story-flag index for a NEW flag in ``member``'s field, or None when nothing is free.

        "The next number after this field's own flags" was the old pick, and every field counts from the
        same place: each field's first flag was save bit 8712 -- which in a campaign is ALSO the first
        member's automatic cutscene flag. So a campaign member is given the top free bit of its OWN flag
        block (:func:`ff9mapkit.campaign.pick_member_flag`); a field in no campaign keeps the lowest free
        index. Either way the pick steps around every number the file writes down, not just its [[flag]]
        list (a chest's raw `flag = 8713` is as taken as a named one), and around a journey's flags.

        ``kind`` = "event" / "cutscene" / "choice": the flag is a new row's ONCE-flag, which the build
        would otherwise number itself. In a field in no campaign it stays in that row type's own band
        (:func:`ff9mapkit.build.stored_once_flag` -- where the build would have put it, so nothing moves
        into the lane a campaign's blocks live in); a band that is full falls back to the plain pick.
        ``skip`` = that row's ``(kind, index)`` when it is already in ``data``."""
        from .. import flags as _flags
        journey = {f.get("index") for f in (getattr(getattr(self, "manifest", None), "flags", None) or [])
                   if isinstance(f, dict)}
        plan = getattr(self, "plan", None)
        if plan is not None and any(m.name == member for m in plan.members):
            own = C.pick_member_flag(plan, member, data, also_taken=journey)
            k = max(1, int(plan.flags_per_field or 1))
            lo = plan.flag_base + k * next(n for n, m in enumerate(plan.members) if m.name == member)
            if own is not None and not lo <= own < lo + k:
                # THE BLOCK IS FULL: this number is from the range above every block, and that range is
                # every field's fallback -- two full fields were handed the same first number. There the
                # pick must also be clear of what the OTHER fields write down.
                own = C.pick_member_flag(plan, member, data,
                                         also_taken=journey | self._other_members_flags(member))
            return own
        if kind is not None:
            from .. import build as _build
            own = _build.stored_once_flag(data, kind, also_taken=journey, skip=skip)
            if own is not None:
                return own
        return _flags.pick_free_flag(_flags.authored_flag_indices(data) | journey)

    def _other_members_flags(self, member) -> set:
        """Every flag number the OTHER fields of the open campaign write down: an open field's buffer
        (its unsaved rows count), else its file. A file that will not read contributes nothing."""
        from .. import flags as _flags
        out = set()
        for name, path in (getattr(self, "member_paths", None) or {}).items():
            if name == member:
                continue
            doc = self._docs.get(name)
            try:
                raw = doc.data if doc is not None else tomllib.loads(Path(path).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            out |= _flags.authored_flag_indices(raw)
        return out

    def _new_once_flag(self, member, data, kind, skip=None) -> "int | None":
        """The seam the Cutscene and Place tabs call for the once-flag of a row THEY add (a scene, a
        drawn event zone): :meth:`_free_flag`, by the row's kind."""
        return self._free_flag(member, data, kind=kind, skip=skip)

    @staticmethod
    def _is_walk_choice(row) -> bool:
        """A [[choice]] the build gives a once-flag: it has its own zone and fires when walked into."""
        return isinstance(row, dict) and "zone" in row and (row.get("trigger") or "action") == "walk"

    def _store_walk_choice_flag(self, member, section, data, row, was_walk) -> None:
        """A choice that has just BECOME a walk trigger gets its once-flag written into the row, as a new
        event does. The Workspace adds every choice as a talk choice; the edit that gives it a zone and
        `trigger = walk` is where it starts to need a flag. Only on that change: a row that already was
        a walk trigger keeps the number it has (an automatic one included), and a flag the author blanks
        afterwards stays blank. The mounted form is shown the number, or its next fold would write the
        empty box back over it."""
        if section != "choice" or was_walk or not self._is_walk_choice(row) or "flag" in row:
            return
        rows = data.get("choice") or []
        j = next((i for i, r in enumerate(rows) if r is row), None)
        free = self._free_flag(member, data, kind="choice", skip=None if j is None else ("choice", j))
        if free is None:
            return
        row["flag"] = free
        label = next((f.label for f in forms.CHOICE_SPEC if f.key == "flag"), None)
        for box in self.doc_host.findChildren(QLineEdit):
            if label and box.accessibleName() == label:
                box.blockSignals(True)                # this is the fold's own write, not a new edit
                box.setText(str(free))
                box.blockSignals(False)

    def _refresh_objects(self, member):
        """Rebuild a member's object subtree in place (after an add) so the new item + updated count show."""
        mi = getattr(self, "_member_items", {}).get(member)
        if mi is None:
            return
        mi.takeChildren()
        self._load_objects(mi)
        mi.setExpanded(True)
        self._reapply_tree_filter()                    # the rebuilt rows answer the typed filter too

    def on_refresh_scene(self):
        """Re-read the Blender-owned scene.toml(s) from disk and rebuild the affected object subtree(s), so a
        re-export from Blender updates the dependent GUI state -- the 'needs definition' nodes + counts, the
        choice/cutscene name-resolution, the Inspector -- WITHOUT re-opening the field. The editable field.toml
        docs are NOT reloaded, so unsaved GUI edits are preserved (only the scene side is re-read from disk)."""
        if not self._commit_active_ck():               # fold a pending edit first; a bad open form blocks refresh
            return
        self.thumbs.invalidate()                       # a repaint/re-import may have changed the art...
        self._prefetch_thumbs()                        # ...and someone must actually RE-RESOLVE it: without
        # this line the invalidate stranded the map -- the next redraw probed an empty in-memory cache,
        # found nothing, and nobody was left to request (the invalidate comment said "re-resolve" and no
        # call site spent it -- a law in a comment is a wish).
        item = self.tree.currentItem()
        fa = self._ancestor_field(item) if item is not None else None
        sel = None
        if fa is not None:                             # a field (or a node under it) is selected -> just that field
            targets = [self._payload(fa)[1]]
            p = self._payload(item)
            if item is not fa and p and p[0] in ("object", "group", "undef_spatial"):
                sel = (p[0], p[2])                     # remember the row to re-select after the rebuild
        elif self._loose:
            targets = [self._loose]
        else:                                          # campaign/journey root (or nothing) -> every loaded member
            targets = list(getattr(self, "_member_items", {}).keys())
        refreshed = 0
        mended, reread, broken = [], [], []
        for m in targets:
            self._scene_names.pop(m, None)             # force a fresh scene.toml read (don't trust mtime alone)
            doc = self._docs.get(m)
            if doc is not None:                        # ...and the open doc's own copy: its merged view and
                was = doc.scene_error                  # the "could not be read" notice are read from it, and
                doc.reload_scene()                     # used to stay as they were when the field opened
                if doc.scene_error:
                    broken.append((m, doc))            # still (or newly) broken: said below, all in ONE report
                elif was and doc.scene_path is not None:
                    mended.append(doc.scene_path.name)
                reread.append(m)
            mi = getattr(self, "_member_items", {}).get(m)
            if mi is None:
                continue
            if mi.childCount() and (self._payload(mi.child(0)) or (None,))[0] == "__lazy__":
                continue                               # never expanded -> nothing built; it reads fresh on expand
            self.tree.blockSignals(True)               # rebuild without spurious selection churn
            self._refresh_objects(m)
            self.tree.blockSignals(False)
            refreshed += 1
        if fa is not None and refreshed:               # restore the selection (the rebuilt nodes are NEW items)
            m = targets[0]
            it = self._object_item(m, sel[1], kind=sel[0]) if sel else None
            self.tree.setCurrentItem(it or getattr(self, "_member_items", {}).get(m))
        for m in reread:                               # the card names the scene file only while it is broken
            self._reinspect(m)                         # (a reselect above may not redraw it: same item)
        if broken:
            self._say_refreshed_scene_errors(broken)
        if refreshed:
            said = f"refreshed {refreshed} field(s) from disk — Blender scene.toml re-read"
        elif reread:                                   # docs were re-read and judged, though no subtree was built
            said = f"re-read the Blender scene.toml of {len(reread)} open field(s) from disk"
        else:
            said = "nothing to refresh (no loaded field on screen)"
        if mended:                                     # a scene file that could not be read now can
            said = f"{', '.join(mended)} can be read again — " + said
        self.statusBar().showMessage(said)
        self._refresh_spine()                          # a scene file broken or mended moves the spine's word

    def _say_refreshed_scene_errors(self, broken):
        """F5's report on the scene files it re-read and still cannot read: EVERY one in one report. One report
        per member replaced the last, so a campaign F5 named only the last broken file and the author found the
        next one only after fixing that one. Worded for a refresh -- nothing was opened."""
        if len(broken) == 1:
            m, doc = broken[0]
            head = f"{doc.scene_path.name} could not be read — {m} is shown without it"
        else:
            head = (f"{len(broken)} scene files could not be read — "
                    f"{', '.join(m for m, _ in broken)} are shown without them")
        pending, self._kept_notes = self._kept_notes, []   # the save's notes are not this report's (as in
        self._show_problems(fb.Verdict(fb.WARN, head),      # _say_scene_error)
                            [fb.Problem(fb.WARN, doc.scene_notice()) for _, doc in broken])
        self._kept_notes = pending + self._kept_notes

    def _object_item(self, member, key, kind="object"):
        """The QTreeWidgetItem of ``kind`` ('object'|'group') with ``key`` under ``member``, or None (walks
        the member's loaded subtree). Locates a row by key -- never assume it's the selection."""
        mi = getattr(self, "_member_items", {}).get(member)
        if mi is None:
            return None
        stack = [mi.child(i) for i in range(mi.childCount())]
        while stack:
            it = stack.pop()
            p = self._payload(it)
            if p and p[0] == kind and p[2] == key:
                return it
            stack += [it.child(i) for i in range(it.childCount())]
        return None

    def _select_object(self, member, key):
        """Select the object node ``key`` (e.g. 'npc:2') under ``member``."""
        it = self._object_item(member, key)
        if it is not None:
            self.tree.setCurrentItem(it)
            self.tree.scrollToItem(it)

    def _refresh_single_dim(self, member, section):
        """Re-colour a single section's tree node after a save: dim while the section is ABSENT from the doc,
        normal once it's authored. Saving a single edits the doc in place WITHOUT rebuilding the subtree
        (unlike delete -> _refresh_objects), so its node would otherwise keep the stale 'absent' grey."""
        it = self._object_item(member, section)
        if it is None:
            return
        self._set_dim(it, section not in self._doc(member).data)

    def _confirm(self, title, text):
        """A yes/no confirm (the smoke stubs this). Destructive actions gate on it."""
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    @staticmethod
    def _drop_rows(data, section, *, single, idx=None) -> bool:
        """What :meth:`_delete_object` removes, done to ``data`` in place: block 0 of a plural single
        section (the ``[[cutscene]]`` dispatch), a whole single section, or list row ``idx``. False (and
        nothing done) when ``idx`` names no row. One owner, so the buffer the Cutscene tab is asked
        about is the buffer the delete leaves."""
        if single:
            cur = data.get(section)
            if isinstance(cur, list):          # a PLURAL section: drop ONLY the block the form edits
                if cur:
                    cur.pop(0)
                if not cur:
                    data.pop(section, None)            # an emptied dispatch leaves no bare [[cutscene]]
            else:
                data.pop(section, None)
            return True
        lst = data.get(section, [])
        if idx is None or idx >= len(lst):
            return False
        lst.pop(idx)
        if not lst:
            data.pop(section, None)                    # drop an emptied list (no bare [[npc]])
        return True

    def _delete_object(self, member, section, *, single, idx=None, label="item"):
        """Remove a list entity (``single=False``, by ``idx``) or a whole single section (``single=True``)
        from ``member``, write the file, refresh the tree, and land on the parent group/section.

        A SINGLE section the toml stores PLURALLY (the ``[[cutscene]]`` dispatch) deletes only the block
        the form edits -- block 0 -- never the whole array. It used to pop the section: three authored
        scenes gone to one click, behind a confirm that said "this cutscene", written to disk at once.
        The form edits ONE scene, so the delete removes one scene."""
        n_blocks = 0
        if single:
            _cur = self._doc(member).data.get(section)
            n_blocks = len(_cur) if isinstance(_cur, list) else 0
        if n_blocks > 1:                       # name what is really going, and what SURVIVES
            label = f"{label} scene #0"
            extra = f" The other {n_blocks - 1} scene{'' if n_blocks == 2 else 's'} stay."
        else:
            extra = ""
        if not single and idx is not None:             # the rows that NAME this one, and would name nothing
            deps = fieldrefs.dependents(self._doc(member).data, f"{section}:{idx}")
            if deps:
                who = list(dict.fromkeys(r.label or self._block_name(r.key) for r in deps))
                extra += (f" {len(who)} other row{'' if len(who) == 1 else 's'} "
                          f"{'names' if len(who) == 1 else 'name'} it and will be left naming nothing: "
                          f"{', '.join(who)}.")
        # THE CUTSCENE TAB'S UNAPPLIED TYPING. The delete edits the buffer that tab shows IN PLACE, so
        # removing the scene its open step or its settings card sits on (or moving that scene's index)
        # closed the step or rebuilt the card, and the typing went with no word (GUI audit). The doc
        # judges it on the buffer as it would be after the delete; this gesture already asks, so the
        # question names the typing and a Yes is consent to both.
        if self._cutscene_unsaved() is not None:           # (a copy only while there is typing to judge)
            after = copy.deepcopy(self._doc(member).data)
            self._drop_rows(after, section, single=single, idx=idx)
            held = self._cutscene_drops_in_place(member, after)   # another field's typing is not touched
            if held is not None:
                extra += (f" The Cutscene tab holds changes to {member} that are not applied "
                          f"({held.unsaved_what()}); deleting drops them.")
        if not self._confirm(f"Delete {label}",
                             f"Delete this {label} from {member}?{extra} "
                             f"This writes {self.member_paths[member].name}."):
            return
        reason = protected_reason(self.member_paths[member])      # don't delete out of a bundled/golden file
        if reason:
            self._show_problems(fb.Verdict(fb.ERROR, "Can't delete here"),
                                [fb.Problem(fb.ERROR, f"{reason}. Edit a copy in a folder of your own.")])
            return
        if not self._drop_rows(self._doc(member).data, section, single=single, idx=idx):
            return
        try:
            outcome = self._save_member(member)
        except Exception as e:                                     # noqa: BLE001
            self._show_problems(fb.Verdict(fb.ERROR, "Delete failed"), [fb.Problem(fb.ERROR, str(e))])
            return
        if outcome == "reloaded":                                 # the buffer is the file again: the
            return                                                # delete went with the dropped edits
        if outcome == "saved":                                    # ("cancel": the file changed on disk
            self._mark_clean(member)                              # and was kept -- the delete stays an
        self._refresh_dirty_marks()                               # unsaved, undoable edit here)
        self._checkpoint(member, f"delete {label}", section)      # the delete is one undo step
        self._save_ctx = None                                     # the deleted thing's form is gone
        self.tree.blockSignals(True)
        self._refresh_objects(member)
        self.tree.blockSignals(False)
        # land on the parent: the list's group (updated count) or the single's (now-dim) section node
        node = self._object_item(member, section, kind="group") if not single \
            else self._object_item(member, section)
        if node is not None:
            self.tree.setCurrentItem(node)                        # fires _on_select -> mounts that view
        else:
            self._doc_placeholder(f"Deleted {label}.")
        self._show_problems(fb.Verdict(fb.OK, f"Deleted {label} from {member}",
                                       f"wrote {self.member_paths[member].name}") if outcome == "saved"
                            else fb.Verdict(fb.WARN, f"Deleted {label} from {member} (unsaved)",
                                            f"{self.member_paths[member].name} changed on disk and was "
                                            f"not overwritten"), [])

    def _pick(self, catalog, current, want_id=False, model_hint=None):
        """``build_form``'s picker: open the Qt catalog picker over the open campaign's context. For the
        ``flag`` catalog it ALSO surfaces the OPEN FIELD's own ``[[flag]]`` table (so Browse isn't empty on a
        standalone field); for the ``sps`` catalog it surfaces the open field's OWN carried effects (so the
        Effects form's "Clone carried effect" Browse shows 42/43 with previews). ``want_id`` returns the picked
        entry's numeric id (e.g. an encounter battle scene, or a carried effect).

        The ANIMATION kinds return EARLY, before ``pick_catalog``: they are not Info Hub kinds at all (an
        unknown kind reaching ``CatalogPicker`` opens a "0 matches" list), and their picker needs one thing
        the Hub has no notion of -- WHICH RIG the block wears, which ``model_hint`` carries as the same
        :class:`~ff9mapkit.blockmodel.BlockModel` the build resolves."""
        kinds = [k.strip() for k in catalog.split(",")] if catalog else []
        if "anim" in kinds or "animset" in kinds:
            return animpicker.pick_animation(self, self.pal, kinds=kinds, current=current,
                                             model_hint=model_hint, anim_frames=self.anim_frames)
        ctx = self._flag_pick_context() if "flag" in kinds else self.plan
        sps_ctx = self._current_field_sps_context() if "sps" in kinds else None
        return pick_catalog(self, catalog, current, ctx, self.pal, want_id=want_id, sps_context=sps_ctx,
                            model_thumbs=self.model_thumbs)

    def _current_field_sps_context(self):
        """``{member: sps_dir}`` for the field whose form is OPEN, if it carries a ``sps/`` sidecar -- so the
        Effects form's carried-effect Browse lists THIS field's effects. ``None`` if none/unknown."""
        from pathlib import Path
        member = (self._save_ctx or {}).get("member")
        p = self.member_paths.get(member) if member else None
        if not p:
            return None
        d = Path(p).parent / "sps"
        return {member: d} if d.is_dir() and any(d.glob("*.sps.bytes")) else None

    def _actor_model_hint(self, member, who, cast=()):
        """Which MODEL a cutscene step's actor wears -- the scope an animation picker needs, resolved the
        three ways a step names an actor:

        * a named cast member -> that ``[[npc]]``'s block (archetype/preset/model precedence);
        * ``"player"`` -> the field's ``[player]`` block (no ``model =`` -> the stock avatar, Zidane);
        * BLANK -> the sole cast member, exactly as the build's own sole-actor default reads it.

        Anything else answers ``model=None`` with a ``reason``: the picker then opens unscoped and says
        why, instead of showing an empty list."""
        from ..blockmodel import BlockModel, resolve_block_model
        doc = self._safe_doc(member) if member else None
        data = doc.data if doc is not None else {}
        name = str(who or "").strip()
        if not name:
            names = [str(a).strip() for a in (cast or []) if str(a).strip()]
            if len(names) == 1:                      # a cast of ONE fills an untagged actor step (build.py)
                name = names[0]
        if not name:
            return BlockModel(None, "none", "none", None, None,
                              "this step has no actor and the cast isn't a single member, so there is no "
                              "rig to scope the clips to")
        if name == "player":
            return resolve_block_model(data.get("player") or {}, kind="player", strict=False)
        for n in data.get("npc", []) or []:
            if str(n.get("name") or "") == name:
                return resolve_block_model(n, strict=False)
        return BlockModel(None, "none", "none", None, None,
                          f"actor {name!r} is not an [[npc]] in this field (or \"player\")")

    def _story_flag_names(self) -> dict:
        """``{bit: name}`` -- the open project's named flags (field, campaign, journey: :meth:`_flag_pick_context`),
        for the World tab's story card (rung C30: its Flags... menu names the flags it lists)."""
        out = {}
        for f in self._flag_pick_context().flags:
            idx = f.get("index") if isinstance(f, dict) else None
            if isinstance(idx, int) and not isinstance(idx, bool):
                out.setdefault(idx, str(f.get("name")))
        return out

    def _flag_pick_context(self):
        """A picker context whose ``.flags`` covers the WHOLE flag hierarchy in scope: the OPEN FIELD's own
        ``[[flag]]`` defs + the open campaign's shared flags + the open journey's GLOBAL flags
        (``self.manifest.flags``, set in journey mode where ``self.plan`` is None), deduped by name. ``.members``
        from the campaign. Duck-typed for ``infohub.browse`` so the flag Browse lists everything a field can
        legitimately gate on, not just one tier."""
        from types import SimpleNamespace
        flags, seen = [], set()
        member = (self._save_ctx or {}).get("member")
        doc = self._safe_doc(member) if member else None
        for src in (((doc.data.get("flag") if doc else None) or []),     # field-local
                    (getattr(self.plan, "flags", None) or []),            # campaign-shared
                    (getattr(self.manifest, "flags", None) or [])):       # journey-global (whole game)
            for f in src:
                nm = f.get("name") if isinstance(f, dict) else None
                if nm and nm not in seen:
                    seen.add(nm)
                    flags.append(f)
        return SimpleNamespace(flags=flags, members=(getattr(self.plan, "members", None) or []))

    def _header(self, title, note=None, *, kicker=None):
        """The panel's CROWN: a quiet kicker (where you are) over the subject's name (what this is).

        Every caller already passes both halves, as "<member>  ·  <what>" -- and the app stamped the whole
        compound as ONE 15px h3, which is 1.15x the body text beneath it. So the panel's title was
        effectively the same size as its own content: a screen with no crown. At 26px the name reads at
        1.76x, and the breadcrumb half drops to an 11px overline where a breadcrumb belongs.

        The split is `rpartition` on the separator ALREADY IN THE DATA, so no call site changes -- and the
        journey site, which passes a bare name with no separator, falls out correctly as kicker="".

        A caller whose NAME is free text passes ``kicker`` itself: a row's name is whatever its author
        typed, and one that happened to hold the separator would lose its first half to the overline.
        Returns the name label, so a rename can re-point it without a re-mount.
        """
        if kicker is None:
            kicker, _, name = title.rpartition("  ·  ")
        else:
            name = title
        plate, lab = nameplate(kicker, name, note or "")
        self.doc_host_lay.addWidget(plate)
        return lab

    def _wrap_width(self, member):
        """The FF9-window wrap width for this field's dialogue preview, from its ``[dialogue] wrap`` (a
        number, default 28), or None when ``wrap = false`` (author wraps by hand -> preview shows raw)."""
        from ..content.text import DEFAULT_WRAP_WIDTH
        doc = self._docs.get(member)
        w = (doc.data.get("dialogue", {}) or {}).get("wrap") if doc else None
        if w is False:
            return None
        if w is None:
            return DEFAULT_WRAP_WIDTH
        try:
            return float(w)
        except (TypeError, ValueError):
            return DEFAULT_WRAP_WIDTH

    def _mount_form(self, member, key, spec, entity, *, single, section, idx=None):
        self._clear_doc()
        # THE TITLE IS THE ROW'S NAME, the same words the tree shows -- not its storage key. "npc:0"
        # is an address: it told the author nothing the tree had not, and it CHANGED under them when
        # an earlier row was deleted. What kind of thing this is goes in the overline beside the field.
        if single:
            title = "Field" if section == "field" else dict(_SINGLE).get(section, section.title())
            kicker = member
        else:
            title = self._row_label(section, idx or 0, entity)
            kicker = f"{member}  ·  {_LIST_SINGULAR.get(section, section)}"
        self._cap_doc(True)
        self._form_name = self._header(title, forms.SECTION_HELP.get(section), kicker=kicker)
        tab = (entity.get("name") if not single else None) or _LIST_SINGULAR.get(section) or section.title()
        self._set_editor_tab(str(tab))
        self._scene_pos_banner(member, section, entity, single=single)
        values = self._form_values(member, section, single, spec, entity)
        if values is None:
            return
        form, getters = build_form(spec, values, self.pal, pick=self._pick,
                                   wrap_width=self._wrap_width(member), on_change=lambda m=member: self._on_form_change(m),
                                   short_numbers=True, screen=self._screen_frame(member),
                                   base_dir=self._member_dir(member), project_root=self._project_root(member))
        self._flush_form(form)
        self.doc_host_lay.addWidget(form)
        self._save_ctx = {"member": member, "key": key, "spec": spec, "getters": getters,
                          "single": single, "section": section, "idx": idx,
                          # WHICH row a list form edits is this OBJECT, not ``idx``: another tab can
                          # delete an earlier row of the same list and every index after it moves
                          # (see _ctx_idx -- idx/key are only its last-known position)
                          "row": None if single else entity,
                          "mounted_key": key,           # what the form's own header + buttons were built for
                          "mounted": read(getters)}     # at-mount baseline -> an UNCHANGED form needs no fold
        delete = None
        if not single:                                         # a list entity (npc/gateway/event/marker)
            lbl = _LIST_SINGULAR.get(section, section)
            delete = (f"Delete {lbl}", lambda: self._delete_mounted_row(member, section, lbl))
        elif section != "field" and section in self._doc(member).data:   # an OPTIONAL single that exists
            noun = _single_noun(section)
            delete = (f"Remove {noun}",
                      lambda: self._delete_object(member, section, single=True, label=noun),
                      f"Delete the [{section}] section from {self.member_paths[member].name}")
        self._add_save(self._save, delete)

    def _form_values(self, member, section, single, spec, entity, *, lay=None, what=None):
        """``forms.entity_to_values`` for a form about to mount -- or None, with the page that says why
        mounted in its place (:meth:`_unshowable_form`), when the file holds a value no box can show.
        Every form the Editor page mounts asks through here: a row's form (``_mount_form``), a Choice's
        header and each of its options (``_mount_choice``). A bare call raised out of the slot, which
        pythonw swallows: the page kept its title and showed no fields and no reason. NO form is built
        around such a value -- it would write a guess back on Save."""
        try:
            return forms.entity_to_values(spec, entity)
        except (ValueError, TypeError) as e:
            self._unshowable_form(member, section, single, e, lay=lay, what=what)
            return None

    def _unshowable_form(self, member, section, single, err, *, lay=None, what=None):
        """The page for a row holding a value no form widget can show (:meth:`_form_values`): the title
        stays, then which value and what to do. No form and no Save -- nothing here can write the row
        back. It does not call the value WRONG: the build may take a value this form cannot show (an
        Event's ``give_item = ["Potion", 1]`` once read as an id pair), so it only says the form cannot
        show it and points at the file. ``lay`` (default: the page) and ``what`` (default: the row's
        noun) let a sub-form -- a Choice's option -- say it in its own slot."""
        lay = self.doc_host_lay if lay is None else lay
        what = what or (_single_noun(section) if single else _LIST_SINGULAR.get(section, section)) or section
        p = self.member_paths.get(member)
        fname = Path(p).name if p else "the field.toml"
        note = widgets.notice(f"The form cannot show this {what} -- {err}. Nothing was changed. Edit this "
                              f"{what} in {fname} by hand.", kind="error")
        note.setObjectName("unshowableForm")
        lay.addWidget(note)
        if p:
            b = QPushButton("Open the .toml")
            b.setToolTip(f"Open {fname} in your default editor")
            b.clicked.connect(lambda _=False, m=member: self._open_member_toml(m))
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(b)
            row.addStretch(1)
            if lay is self.doc_host_lay:
                lay.addLayout(row)
            else:                                  # a sub-form's slot is cleared widget by widget: one host
                host = QWidget()
                host.setLayout(row)
                lay.addWidget(host)
        if lay is self.doc_host_lay:
            lay.addStretch(1)

    @staticmethod
    def _flush_form(form):
        """Take the side margins off a form mounted on the Editor page, so its rows start and end on the
        page's own edges: the title's rule above, the section rules inside the form, and the save bar
        below then share one left edge and one right edge. (A form layout's default margin set every
        row ~10px inside the title -- invisible while the labels were the only thing in that column,
        a visible step once a section rule ran the width.)"""
        lay = form.layout()
        if lay is not None:
            m = lay.contentsMargins()
            lay.setContentsMargins(0, m.top(), 0, m.bottom())

    def _placed_note(self, text):
        """A muted 'placed in Blender' note: a pin icon (was the 📍 emoji) + a wrapped muted label."""
        row = QWidget()
        row.setStyleSheet(_TRANSPARENT)
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        ic = QLabel()
        icons.set_label_icon(ic, "pin", self.pal["muted"], 14)
        ic.setFixedWidth(18)
        ic.setAlignment(Qt.AlignmentFlag.AlignTop)
        rl.addWidget(ic)
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setProperty("role", "muted")
        rl.addWidget(lab, 1)
        return row

    def _scene_pos_banner(self, member, section, entity, *, single):
        """When an NPC/marker/gateway/event is placed in BLENDER, its position/zone lives in the scene.toml
        (the build overlays it, scene wins) -- so the field-only form would show a blank Position even though
        it IS placed. Surface that scene-owned value read-only so it isn't invisible. (Positions are authored
        in Blender; F5 re-reads the scene.toml after a re-export.)"""
        if single and section == "player":                 # the scene-owned [player] keys override this form's
            sp = self._scene_positions(member).get(("player", None)) or {}
            owned = [k for k in ("spawn", "face", "arrival") if k in sp]
            if owned:
                self.doc_host_lay.addWidget(self._placed_note(
                    f"Placed in Blender — {', '.join(owned)} come(s) from the scene.toml (scene wins per key; "
                    f"edit in Blender / F5 to refresh). Keys the scene doesn't set still apply from this form."))
            return
        if single or section not in ("npc", "marker", "gateway", "event"):
            return
        spatial = self._scene_positions(member).get((section, entity.get("name")))
        if spatial is None:
            return
        fld = "zone" if section in ("gateway", "event") else "position"
        msg = f"Placed in Blender — {fld} {spatial} comes from the scene.toml (edit it there; F5 to refresh)."
        if entity.get("zone" if section in ("gateway", "event") else "pos"):
            msg += f" This OVERRIDES the {fld} field below (scene wins)."
        self.doc_host_lay.addWidget(self._placed_note(msg))

    def _add_save(self, handler, delete=None):
        """The mounted form's SAVE BAR, pinned under the page (see widgets.FooterScrollArea).

        Three things this row got wrong while it was the last widget of the scrolled form:

        * it was off screen for most of an edit -- the forms run to twice the viewport's height;
        * Delete sat beside Save at the same weight, one mis-click from the button you press all day.
          It is now alone at the far end, in the quiet (outline) style;
        * Save lights up when the FIELD has unsaved changes, because it writes the field's whole file --
          so on a form you had not touched it lit up with nothing on screen to say why. The line
          between the buttons now says what is unsaved, and the tooltip says what Save writes.
        """
        self._active_save = handler                            # Ctrl-S saves the mounted form
        bar = QWidget()
        bar.setObjectName("saveBar")
        col = QVBoxLayout(bar)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        rule = QFrame(bar)                                     # the page scrolls UNDER this line
        rule.setFrameShape(QFrame.Shape.HLine)
        rule.setFixedHeight(1)
        col.addWidget(rule)
        inner = QWidget(bar)
        inner.setObjectName("saveBarRow")                      # held to the form's own column (the sheet)
        row = QHBoxLayout(inner)
        m = self.doc_host_lay.contentsMargins()                # Save lines up with the form's left edge
        row.setContentsMargins(m.left(), space("space_2"), m.right(), space("space_2"))
        row.setSpacing(space("space_2"))
        save = QPushButton("Save")
        save.setObjectName("accent")
        save.clicked.connect(lambda _=False: handler())
        row.addWidget(save)
        self._save_btn = save                                  # so it can grey out when there's nothing to save
        reset = QPushButton("Reset")
        reset.setToolTip("Discard this form's unsaved changes (revert to the last save)")
        reset.clicked.connect(lambda _=False: self._reset_active())
        row.addWidget(reset)
        self._reset_btn = reset
        state = widgets.ElideLabel("", "caption")              # elides: a long field name never pushes
        row.addWidget(state, 1)                                # Delete out of the bar
        self._save_state = state
        if delete is not None:                                 # (label, callback[, tooltip]) -> Delete/Remove
            db = QPushButton(delete[0])
            db.setProperty("role", "quiet")
            if len(delete) > 2 and delete[2]:
                db.setToolTip(delete[2])
            db.clicked.connect(lambda _=False, cb=delete[1]: cb())
            row.addWidget(db)
        # The row is held to the form's column and kept LEFT. A bare addWidget would CENTRE a widget
        # that hits its maximum, and an alignment flag would shrink it to its size hint; a stretch
        # beside it does neither -- the row takes the width up to its cap and the stretch the rest.
        wrap = QHBoxLayout()
        wrap.setContentsMargins(0, 0, 0, 0)
        wrap.setSpacing(0)
        wrap.addWidget(inner, 1)
        wrap.addStretch(0)
        col.addLayout(wrap)
        self.doc_scroll.set_footer(bar)
        self.doc_host_lay.addStretch(1)
        self._refresh_save_button()                            # initial enabled/grey state
        # NB: mounting a form no longer steals the active tab -- single-click selection stays put
        # (you reach the Editor via the tab or a double-click; see _on_tree_double).

    # ---- the mounted list form and ITS row (review finding P1) ----
    # A list form used to know its row only as the index it was mounted at. Switching to the Place
    # tab neither committed the form nor told it anything, and Place deletes and reshapes rows of
    # the same lists: the next fold then wrote the form's values into list[old index] -- with an
    # earlier row deleted, a DIFFERENT row (one gateway destroyed, another doubled). Save, Delete
    # and Reset carried the same index. The row is now the OBJECT the form was mounted on.

    def _ctx_idx(self, ctx):
        """Where a mounted LIST form's row is NOW, found by identity -- or None when it is gone
        (or the form is a single section's). Heals the ctx's last-known ``idx``/``key`` on the
        way, so labels, undo focus and the tree-row lookup follow the row too. A sub-editor
        mounted without a row object (a choice) is still addressed by its index."""
        if not ctx or ctx.get("single"):
            return None
        doc = self._docs.get(ctx["member"])
        lst = (doc.data.get(ctx["section"]) or []) if doc is not None else []
        row = ctx.get("row")
        if row is None:
            i = ctx.get("idx")
            return i if i is not None and 0 <= i < len(lst) else None
        i = next((n for n, r in enumerate(lst) if r is row), None)
        if i is not None and i != ctx.get("idx"):
            ctx["idx"] = i
            ctx["key"] = f"{ctx['section']}:{i}"
        return i

    def _ctx_base_row(self, ctx, i):
        """The LAST-SAVED copy of the row a list form is mounted on (live index ``i``), or None
        when there is none that can be told apart.

        Neither an index nor a name can say which saved row a live row was: a Place delete shifts
        every index after it, a delete followed by a draw gives back a same-LENGTH list that is
        shifted, and a row's name is one of the things Reset is there to put back. What does say
        is the row OBJECT -- ``_note_clean_rows`` recorded, at the instant of the save, which live
        object each saved row was. A row that is not among them was added since (no saved copy).
        After an undo or redo the whole document is a fresh copy and those identities are gone;
        then only a name that is unique on both sides will do, and failing that, None -- Reset
        says so rather than paste a neighbour's values."""
        member, section = ctx["member"], ctx["section"]
        base = self._clean.get(member, {}).get(section, []) or []
        cur = self._docs[member].data.get(section, []) or []
        known = self._clean_rows.get(member)
        if known is not None:
            j = next((n for n, r in enumerate(known.get(section, [])) if r is cur[i]), None)
            return base[j] if j is not None and j < len(base) else None
        name = cur[i].get("name") if isinstance(cur[i], dict) else None
        if name is None or sum(1 for r in cur if isinstance(r, dict) and r.get("name") == name) != 1:
            return None
        hits = [r for r in base if isinstance(r, dict) and r.get("name") == name]
        return hits[0] if len(hits) == 1 else None

    def _row_gone(self, what="item"):
        self._show_problems(
            fb.Verdict(fb.ERROR, f"This {what} no longer exists"),
            [fb.Problem(fb.ERROR, "It was removed in another tab. Pick a row in the tree.")])

    def _delete_mounted_row(self, member, section, label):
        """The mounted list form's Delete button: delete the row ON SCREEN, wherever it now sits."""
        ctx = self._save_ctx
        idx = (self._ctx_idx(ctx) if ctx and ctx.get("member") == member
               and ctx.get("section") == section else None)
        if idx is None:
            self._row_gone(label)
            return
        self._delete_object(member, section, single=False, idx=idx, label=label)

    def _resync_mounted_form(self, member):
        """A tab other than the Editor just changed ``member``'s document while an Editor form for
        it is still mounted behind that tab. Rebuild the form when what it shows is no longer what
        the doc holds (its row moved, or its values changed), and replace it when its row is gone
        -- a form left showing stale values writes them back the next time it is edited. Never
        rebuilds over typed-but-unfolded text (entering those tabs folds the form first, so there
        is none; this is the belt)."""
        ctx = self._save_ctx
        if not ctx or ctx.get("member") != member or "mounted" not in ctx:
            return
        doc = self._docs.get(member)
        if doc is None:
            return
        try:
            now = read(ctx["getters"])
            if now != ctx["mounted"]:
                return
            shown = forms.build_entity(ctx["spec"], now)
        except (ValueError, RuntimeError):             # unparseable text / a form already torn down
            return
        if ctx["single"]:
            target, moved = _single_block(doc.data, ctx["section"]), False
        else:
            i = self._ctx_idx(ctx)                     # heals ctx["key"] to where the row is now
            if i is None:
                what = _LIST_SINGULAR.get(ctx["section"], ctx["section"])
                self._doc_placeholder(f"That {what} was removed on another tab.")
                return
            target = doc.data[ctx["section"]][i]
            moved = ctx["key"] != ctx.get("mounted_key", ctx["key"])   # its header names the old slot
        if not moved and self._normal_row(ctx["spec"], target) == shown:
            return                                     # the form already shows the doc: leave it be
        self._open_editor(member, "object", ctx["key"])

    def _save(self):
        ctx = self._save_ctx
        if not ctx:
            return
        idx = None
        if not ctx["single"]:
            idx = self._ctx_idx(ctx)                   # the row on screen, wherever it now sits
            if idx is None:
                self._row_gone(_LIST_SINGULAR.get(ctx["section"], ctx["section"]))
                return
        self._commit(ctx["member"], ctx["section"], ctx["spec"], ctx["getters"],
                     single=ctx["single"], idx=idx, key=ctx["key"])

    def _commit(self, member, section, spec, getters, *, single, idx=None, key=None) -> bool:
        """Apply a form's values to the doc (clear the spec's keys, keep scene/unknown ones) + save.
        Shared by the simple forms and the cutscene/choice sub-editors. Returns True on success."""
        try:
            entity = forms.build_entity(spec, read(getters))
        except ValueError as e:
            self._show_problems(fb.Verdict(fb.ERROR, "Invalid value — not saved"),
                                [fb.Problem(fb.ERROR, str(e))])
            return False
        reason = protected_reason(self.member_paths[member])      # don't overwrite a bundled/golden file
        if reason:
            self._show_problems(fb.Verdict(fb.ERROR, "Can't save here"),
                                [fb.Problem(fb.ERROR, f"{reason}. Save a copy in a folder of your own.")])
            return False
        doc = self._doc(member)
        if single and section not in doc.data and not entity:
            # Saving an EMPTY, not-yet-created single section (e.g. an untouched Cutscene/Music) -> nothing
            # to write; don't materialize an empty [section]. (Cutscene steps add via ensure_cs first.)
            self._show_problems(fb.Verdict(fb.OK, f"{member} · {key or section} — nothing to save (empty)"), [])
            return True
        target = (_single_block(doc.data, section, create=True) if single
                  else doc.data.get(section, [])[idx])
        was = target.get("name") if not single else None
        was_walk = self._is_walk_choice(target)
        for k in forms.owned_keys(spec):           # the fields' keys + a sibling one FOLDS (a chest's count)
            target.pop(k, None)
        target.update(entity)
        self._store_walk_choice_flag(member, section, doc.data, target, was_walk)
        renamed, cautions = ([], []) if single else self._follow_rename(member, section, was, target)
        try:
            outcome = self._save_member(member)
        except Exception as e:                     # noqa: BLE001
            self._show_problems(fb.Verdict(fb.ERROR, "Save failed"), [fb.Problem(fb.ERROR, str(e))])
            return False
        if outcome == "reloaded":                  # the buffer is the file again (the edit was dropped)
            return False
        if outcome != "saved":                     # the file changed on disk and was kept: the edit stays
            self._refresh_dirty_marks()            # here, unsaved and undoable, until the author decides
            self._checkpoint(member, f"edit {key or section}", key or section)
            waits = ("; the reload waits for the Cutscene tab's changes that are not applied"
                     if outcome == "waits" else "")
            self._show_problems(fb.Verdict(fb.WARN, f"{member} · {key or section} — not saved",
                                           f"{self.member_paths[member].name} changed on disk{waits}; "
                                           f"your edit is kept here unsaved"), [])
            return False
        # ...and beside the Save button that was just pressed, which is where the author is looking
        said = [renamed[0]] if renamed else []
        if self._last_kept is not None:            # the write kept the commented original in a .bak
            said.append(f"its comments are kept in {self._last_kept.name}")
        self._save_said = (member, "Saved — " + "; ".join(said)) if said else None
        self._mark_clean(member)
        self._checkpoint(member, f"edit {key or section}", key or section)   # the saved fold is one undo step
        self._show_problems(fb.Verdict(fb.WARN if cautions else fb.OK, f"Saved {member} · {key or section}",
                                       f"wrote {self.member_paths[member].name}"),
                            [fb.Problem(fb.OK, r) for r in renamed] + [fb.Problem(fb.WARN, c) for c in cautions])
        if single and section in dict(_SINGLE):     # un-dim a just-authored optional single's tree node
            self._refresh_single_dim(member, section)
        if not single:                             # the row may be CALLED something else now (a rename,
            lbl = self._row_label(section, idx, target)   # or a surface/effect whose label is its values)
            it = self._object_item(member, key)     # located by key, NOT the selection -- a save needn't
            if it is not None and it.text(0) != lbl:   # be selected
                it.setText(0, lbl)
                it.setData(0, _ROLE, ("object", lbl, key))
                if it is self.tree.currentItem():   # the breadcrumb is this row's name as well
                    self._content_crumbs = bc.trail(self.journey_name, self.plan.name if self.plan else None,
                                                    member, lbl, key)
                    if self.tabs.currentWidget() is self.editor_page:
                        self.crumb.set(self._content_crumbs)
            ctx = self._save_ctx
            if (self._form_name is not None and ctx and ctx.get("member") == member
                    and ctx.get("key") == key):
                self._form_name.setFullText(lbl)    # ...and the form's own title says the same
                tab = target.get("name") or _LIST_SINGULAR.get(section) or section.title()
                self._set_editor_tab(str(tab))  # ...and so does the Editor tab
        self._refresh_problem_marks(member)         # a save can fix a problem, or make one
        self._reinspect(member)                     # the card and its room map show what was just saved
        return True

    def _follow_rename(self, member, section, was, row):
        """A row's NAME just changed (``was`` -> ``row["name"]``), in a fold or a save: point the rows
        that named it at the new name, relabel their tree rows, and report. Returns ``(done, cautions)``
        -- what was changed, in words, and what could NOT be followed and now needs the author:

        * a block this app does not model (``[behavior]`` routes, ``[[mechanism]]`` ...) that still
          holds the old name;
        * a Blender scene beside the field that places the row BY its old name -- that file is
          Blender's, and the join is by name, so the row would lose its place.

        Nothing is touched when another row still answers to the old name (:func:`fieldrefs.rename_refs`).
        The edit is part of the same undo step as the rename itself."""
        if section not in fieldrefs.RENAMABLE or not isinstance(row, dict):
            return [], []
        new = row.get("name")
        if not (isinstance(was, str) and was and isinstance(new, str) and new) or was == new:
            return [], []
        doc = self._docs.get(member)
        if doc is None:
            return [], []
        done, cautions = [], []
        try:
            changed = fieldrefs.rename_refs(doc.data, section, was, new)
        except Exception:                               # noqa: BLE001 -- a rename must never block a save
            changed = []
        if changed:
            names = []
            for key in changed:
                self._relabel_row(member, key)
                sect, i = fieldrefs.split_key(key)
                rows = doc.data.get(sect)
                names.append(self._row_label(sect, i, rows[i]) if i is not None and isinstance(rows, list)
                             and i < len(rows) else self._block_name(key))
            n = len(changed)
            done.append(f"renamed in {n} other row{'' if n == 1 else 's'} that named “{was}”: {', '.join(names)}")
        stray = fieldrefs.stray_mentions(doc.data, was)
        if stray:
            cautions.append(f"“{was}” is still written in {', '.join('[' + s + ']' for s in stray)} — that "
                            f"part of the file is not followed by a rename; check it by hand")
        if section in ("npc", "marker") and (section, was) in self._scene_positions(member):
            cautions.append(f"the Blender scene beside this field still places “{was}” by name — rename it "
                            f"there too, or “{new}” loses its place")
        return done, cautions

    def _relabel_row(self, member, key):
        """Re-read one list row's tree label from the file (a choice is labelled with its NPC's name,
        so renaming the NPC changes what the choice is called)."""
        it = self._object_item(member, key)
        section, idx = fieldrefs.split_key(key)
        doc = self._docs.get(member)
        if it is None or idx is None or doc is None:
            return
        rows = doc.data.get(section)
        if isinstance(rows, list) and idx < len(rows):
            lbl = self._row_label(section, idx, rows[idx])
            if it.text(0) != lbl:
                it.setText(0, lbl)
                it.setData(0, _ROLE, ("object", lbl, key))

    def _commit_active(self) -> bool:
        """Fold the currently-mounted form back into the IN-MEMORY doc (NO disk write), so navigating to
        another node doesn't silently lose edits (parity with the tkinter editor's _commit_active before
        _show). Returns False (+ surfaces the error) on an invalid value so the caller can keep the user
        on the form. Cutscene steps / choice options are already mutated live; this covers the header form."""
        ctx = self._save_ctx
        if not ctx:
            return True
        extra = ctx.get("fold_extra")              # a sub-form the page owns (a Choice's open option)
        if extra is not None and not extra():
            return False
        # UNCHANGED form -> nothing to fold. Compared getter-to-getter against the at-mount baseline (no
        # build_entity, so no parse), this lets you navigate AWAY from a form you never touched even if a
        # REQUIRED field is blank/invalid on disk -- the soft-lock that trapped you on an untouched Field
        # form (blank id) when you clicked another section. A real edit still validates + blocks below.
        if "mounted" in ctx and read(ctx["getters"]) == ctx["mounted"]:
            return True
        try:
            entity = forms.build_entity(ctx["spec"], read(ctx["getters"]))
        except ValueError as e:
            self._fold_error = [fb.Problem(fb.ERROR, str(e))]
            self._show_problems(fb.Verdict(fb.ERROR, "Invalid value — fix it before leaving this form"),
                                list(self._fold_error))
            return False
        doc = self._docs.get(ctx["member"])
        if doc is None:
            return True
        if ctx["single"]:
            if ctx["section"] not in doc.data and not entity:
                return True                # untouched/empty new single section -> don't materialize it (dirty)
            target = _single_block(doc.data, ctx["section"], create=True)   # a PLURAL section: block 0
        else:
            lst = doc.data.get(ctx["section"], []) or []
            i = self._ctx_idx(ctx)                 # by IDENTITY: the index it was mounted at may now
            if i is None:                          # be another row (a Place delete) -- or none at all,
                return True                        # in which case the form's edits have nowhere to go
            target = lst[i]
        # No-op fold guard: if the form's entity matches the target's NORMALIZED content, writing would only
        # drop default-equal BOOLs (build_entity omits e.g. once=true) and falsely dirty a merely-VIEWED node.
        if self._normal_row(ctx["spec"], target) != entity:
            was = target.get("name") if not ctx["single"] else None
            was_walk = self._is_walk_choice(target)
            for k in forms.owned_keys(ctx["spec"]):   # the fields' keys + a sibling one FOLDS (a chest's count)
                target.pop(k, None)
            target.update(entity)
            self._store_walk_choice_flag(ctx["member"], ctx["section"], doc.data, target, was_walk)
            if not ctx["single"]:                  # a new NAME takes the rows that named it along -- here
                renamed, cautions = self._follow_rename(ctx["member"], ctx["section"], was, target)   # too,
                if renamed or cautions:            # not only on Save: a fold is where most edits land
                    rows = ([fb.Problem(fb.OK, r) for r in renamed]
                            + [fb.Problem(fb.WARN, c) for c in cautions])
                    self._show_problems(
                        fb.Verdict(fb.WARN if cautions else fb.OK,
                                   f"Renamed “{was}” to “{target.get('name')}”", "not saved yet"), rows)
                    self._carry = rows             # Save All / Check fold this form and then report OVER
                    #                                the line above: they take these rows along (_take_carry)
            self._refresh_problem_marks(ctx["member"])
        if "mounted" in ctx:
            # FOLDED: the form now holds nothing the doc lacks, so it is "unchanged" again. A form that
            # STAYS mounted after a fold (a tab switch, Save All, Check) must not write these same
            # values a second time over whatever another tab changes in the meantime.
            ctx["mounted"] = read(ctx["getters"])
        return True

    def _ask_disk_conflict(self, member) -> str:
        """``member`` has unsaved edits here AND its file changed on disk since this window read or wrote
        it: ``"reload"`` (drop the edits, take the file), ``"overwrite"`` (write the edits over it) or
        ``"cancel"`` (write nothing, keep both). An INSTANCE seam -- tests and the smoke replace it on the
        window, never on QMessageBox. Offscreen answers "overwrite", the behaviour before this guard
        existed, so a headless run never blocks on a modal."""
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return "overwrite"
        path = self.member_paths.get(member)
        name = Path(path).name if path is not None else member
        box = QMessageBox(self)
        box.setWindowTitle("Changed on disk")
        box.setText(f"{name} was changed outside the Workspace since {member} was opened here.")
        box.setInformativeText("Reload it from disk and drop your unsaved edits here, or overwrite the "
                               "file with your edits?")
        reload_btn = box.addButton("Reload from disk", QMessageBox.ButtonRole.DestructiveRole)
        over_btn = box.addButton("Overwrite", QMessageBox.ButtonRole.AcceptRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        clicked = widgets.exec_and_free(box, box.clickedButton, always=True)
        if clicked is reload_btn:
            return "reload"
        if clicked is over_btn:
            return "overwrite"
        return "cancel"

    def _save_member(self, member) -> str:
        """THE write path for a member's field.toml: every Save / Save All / delete / Check-save goes
        through here. Returns ``"saved"``, ``"reloaded"`` (nothing written -- the buffer now IS the file),
        ``"cancel"`` (nothing written, the buffer kept) or ``"waits"`` (nothing written, the buffer kept:
        the reload the file needed waits for the Cutscene tab's unapplied typing on this field, said on
        the status bar); a failed write still raises. A caller treats anything but "saved" and
        "reloaded" as nothing written and the edits kept.

        The guard: the doc is cached for the whole session, and the app itself offers "Open the .toml"
        in another editor. If that file moved since this window last read or wrote it, a clean buffer
        is RELOADED instead of written (there is nothing here to keep, and writing would silently revert
        the hand edit -- Check did exactly that on a doc nobody had touched), and a dirty one asks.

        A report made INSIDE this (a reload that fails, a scene notice) shows the comment notes the save run
        has collected but leaves them queued (``_notes_held``), so the run's own report still says them."""
        self._last_kept = None                     # FIRST: a path below that writes nothing must not leave the
        self._notes_held += 1                      # last save's .bak for _commit to name as this one's
        try:
            return self._save_member_held(member)
        finally:
            self._notes_held -= 1

    def _save_member_held(self, member) -> str:
        doc = self._docs[member]
        if doc.changed_on_disk():
            dirty = member in self._touched or doc.data != self._clean.get(member)
            if dirty:
                try:                               # touched but not CHANGED (a job rewrote the same data):
                    same = FieldDoc.load(doc.path).data == self._clean.get(member)   # nothing to lose
                except Exception:                  # noqa: BLE001 -- unparseable now: someone is mid-edit
                    same = False
                choice = "overwrite" if same else self._ask_disk_conflict(member)
            else:
                try:                               # only the TIMESTAMP moved (a job rewrote the same data,
                    same = FieldDoc.load(doc.path).data == doc.data   # an editor re-saved it unchanged):
                except Exception:                  # noqa: BLE001 -- nothing to reload, and a reload would
                    same = False                   # throw this field's undo history away for nothing
                if same:
                    doc.adopt_disk()
                    return "saved"
                choice = "reload"
            if choice == "cancel":
                self.statusBar().showMessage(f"{member}: not saved — its file changed on disk", 6000)
                return "cancel"
            if choice == "reload":
                # the Cutscene tab's unapplied typing on this field, which the reload would drop: it
                # waits, and says so -- an outcome of its own, so Save All reports THIS and not "kept
                # your edits", which the author did not choose (GUI audit review)
                try:
                    on_disk = FieldDoc.load(doc.path).data
                except Exception:                  # noqa: BLE001 -- unreadable: _reload_member says why
                    on_disk = None
                if on_disk is not None and self._cutscene_reload_waits(member, on_disk):
                    return "waits"
                if not self._reload_member(member):   # (its own guard agrees: the typing survives it)
                    return "cancel"                # unreadable on disk: _reload_member said why
                self.statusBar().showMessage(
                    f"{member} changed on disk — reloaded it instead of writing over it", 6000)
                return "reloaded"
        kept = doc.save()                          # refuses (SaveRefused, said by the caller) before any write
        self._last_kept = kept
        if kept is not None:
            # the rewrite dropped the file's comments; they are in <name>.bak. EVERY save path says so: the
            # note rides into the next SETTLED Problems report (_show_problems drains it -- each caller reports
            # after this write; a build's save keeps it for the job's verdict), and the save bar beside the
            # Save button says it for the mounted form
            note = _model.comments_kept_note(doc.path, kept)
            self._kept_notes.append(note)
            self._save_said = (member, f"Saved — its comments are kept in {kept.name}")
            self.statusBar().showMessage(note, 10000)
        return "saved"

    def _ensure_saved(self) -> bool:
        """Commit the active form + write its doc to disk so Check validates the CURRENT edits, not stale
        bytes (parity with the tkinter editor's _ensure_saved). Skips a protected file. A file changed
        on disk under a clean buffer is reloaded, not overwritten (:meth:`_save_member`)."""
        if not self._commit_active_ck():
            return False
        member = (self._save_ctx or {}).get("member") or self._loose
        if not member or member not in self._docs:
            return True
        path = self.member_paths.get(member)
        if path is None or protected_reason(path):
            return True
        try:
            outcome = self._save_member(member)
            if outcome == "reloaded":
                return True                        # the buffer IS the file now: nothing to mark clean
            if outcome != "saved":                 # kept over a moved file, or a reload that waits
                return False
        except Exception as e:                     # noqa: BLE001
            self._show_problems(fb.Verdict(fb.ERROR, "Couldn't save before Check"),
                                [fb.Problem(fb.ERROR, str(e))])
            return False
        self._mark_clean(member)
        return True

    def _ask_unsaved_fields(self, dirty) -> str:
        """``"save"`` / ``"discard"`` / ``"cancel"`` for the fields with unsaved edits (an instance dialog
        behind a seam, so a test answers it without patching a Qt class)."""
        box = QMessageBox(self)
        box.setWindowTitle("Unsaved changes")
        box.setText(f"{len(dirty)} field(s) have unsaved changes: {', '.join(dirty)}.")
        box.setInformativeText("Save them before continuing?")
        box.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                               | QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(QMessageBox.StandardButton.Save)
        choice = widgets.exec_and_free(box)
        return {QMessageBox.StandardButton.Save: "save",
                QMessageBox.StandardButton.Discard: "discard"}.get(choice, "cancel")

    def _maybe_prompt_unsaved(self, *, closing=False) -> bool:
        """Before a file switch / window close: fold the active form in, and if any cached field has
        unsaved edits, offer Save / Discard / Cancel. Returns False ONLY on Cancel (caller aborts).
        ``closing`` (the app is going away) also asks about a Trace session the last Generate has
        not written -- it lives only in memory (finding T25); a file switch leaves it alone.
        Headless/offscreen never blocks (returns True). An invalid open form, or a Save that could not
        write everything, asks before going on -- it used to go on as if saved."""
        folded = self._commit_active_ck()          # the in-progress form's edits count toward dirty (+ checkpoint)
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return True
        if not folded and not self._confirm(
                "The open form has an invalid value",
                "Its edits cannot be saved until the value is fixed (see Problems).\n\n"
                "Continue anyway and lose those edits?"):
            return False
        if closing and self.trace_doc.has_unsaved() and not self._confirm(
                "Discard the traced session?",
                "The Trace tab has work the last Generate has not written. Close anyway?"):
            return False
        if closing and self.floorplan_doc.has_unsaved() and not self._confirm(
                "Discard the floorplan?",
                "The Floorplan tab has a drawing no Compose has written. Close anyway?"):
            return False
        if closing and self.summons_doc.has_unsaved() and not self._confirm(
                "Discard the recolour?",
                "The Summons tab has recolour changes no Save spec has written (%s). Close anyway?"
                % ", ".join(self.summons_doc.unsaved_effects())):
            return False
        cut = self._cutscene_unsaved()             # the Cutscene tab's unapplied step / settings typing: a
        if cut is not None and not self._confirm(  # project switch drops it as surely as a close does
                "Discard the unapplied cutscene changes?",
                f"The Cutscene tab holds changes to {cut.shown_field()[0]} that are not applied "
                f"({cut.unsaved_what()}). Continue anyway and lose them?"):
            return False
        if closing and not self.battle.resolve_unsaved():   # Save / Discard / Cancel on the open battle.toml
            return False
        dirty = self._dirty_members()
        if not dirty:
            return True
        choice = self._ask_unsaved_fields(dirty)
        if choice == "cancel":
            return False
        if choice == "save":
            _saved, failed = self._write_dirty(dirty)
            if self._kept_notes and not failed:    # say where the comments went before the switch goes on
                self._show_problems(fb.Verdict(fb.OK, f"Saved {_saved} field(s)"), [])
            if failed:
                self._show_problems(fb.Verdict(fb.ERROR, f"{len(failed)} field(s) could not be saved"),
                                    [fb.Problem(fb.ERROR, f"{m}: {why}") for m, why in failed])
                if any(why == _KEPT_OVER_DISK for _m, why in failed):
                    # the author just pressed Cancel on "changed on disk" to KEEP those edits: going on
                    # would drop them, so stop here (the Problems rows say which) -- no second question
                    return False
                lines = "\n".join(f"  {m}: {why}" for m, why in failed)
                if not self._confirm("Some changes could not be saved",
                                     f"These were not written:\n\n{lines}\n\nContinue anyway and lose them?"):
                    return False
        return True

    # ---- drag-and-drop open ----
    _IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".bmp", ".webp")   # a photo -> Trace (T35)
    _DROP_SUFFIXES = (".toml", ".dat", ".json", ".glb", ".gltf") + _IMAGE_SUFFIXES

    def dragEnterEvent(self, event):               # noqa: N802 (Qt override)
        urls = event.mimeData().urls() if event.mimeData() else []
        if any(u.isLocalFile() and u.toLocalFile().lower().endswith(self._DROP_SUFFIXES) for u in urls):
            event.acceptProposedAction()

    def dropEvent(self, event):                    # noqa: N802 (Qt override)
        for u in (event.mimeData().urls() if event.mimeData() else []):
            if u.isLocalFile() and self._open_dropped(Path(u.toLocalFile())):
                event.acceptProposedAction()
                return

    def _open_dropped(self, p) -> bool:
        """Open a dropped file by what it IS: journeys/campaign/battle/field .toml (the Build tab's exact
        discriminators), a save (.dat / save JSON), or a Blender .glb (pre-fills the Import tab's Custom
        models box). Returns True when the drop was handled."""
        s = p.suffix.lower()
        if not p.is_file() or s not in self._DROP_SUFFIXES:
            return False
        if s == ".toml":
            kind, payload = jobs.detect_kind(p)
            if kind == "invalid":                  # a broken campaign / journey / unparseable file: say why,
                self._show_problems(fb.Verdict(fb.ERROR, f"Could not open {p.name}"),   # never open it as
                                    [fb.Problem(fb.ERROR, payload)])                    # a field.toml
                return False
            if kind == "journey":
                return self.open_journey(p)
            if kind == "campaign":
                return self.open_campaign(p)
            if kind == "battle":
                if self.battle.load(str(p)):
                    self.tabs.setCurrentWidget(self.battle)
                    return True
                return False
            return self.open_field(p)
        if s in (".glb", ".gltf"):
            self.models_doc.set_glb(p)
            self.tabs.setCurrentWidget(self.models_doc)
            self.statusBar().showMessage(f"{p.name} → Models (pick a mod folder, then Import model)", 8000)
            return True
        if s in self._IMAGE_SUFFIXES:              # a photo: Trace's own Open path, its unsaved
            self.tabs.setCurrentWidget(self.trace_doc)   # question included
            self.trace_doc.open_path(str(p))
            return True
        return self.open_save(str(p))              # .dat / save JSON

    def _job_running(self) -> bool:
        p = getattr(self, "proc", None)
        return p is not None and p.state() != QProcess.ProcessState.NotRunning

    def _ask_job_close(self) -> str:
        """The close-during-a-job question: ``"wait"`` (close once it finishes), ``"stop"`` (kill it now and
        close) or ``"cancel"``. The job's QProcess is the window's child, so closing without asking KILLED a
        deploy mid-write -- the slot half-written and its revert script possibly never written. Headless
        answers "stop" (the old behaviour) so no test can block on a modal."""
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return "stop"
        subject = (getattr(self, "_job", None) or ("A job",))[0]
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("A job is still running")
        box.setText(f"{subject} is still running.")
        box.setInformativeText("Stopping it now can leave the game's mod folder half-written. "
                               "Close the app when it finishes instead?")
        wait = box.addButton("Close when it finishes", QMessageBox.ButtonRole.AcceptRole)
        stop = box.addButton("Stop it and close", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(wait)
        clicked = widgets.exec_and_free(box, box.clickedButton, always=True)
        return "wait" if clicked is wait else "stop" if clicked is stop else "cancel"

    def _ask_coop_close(self) -> bool:
        """True = close over a live co-op session (a game connected through the bridge). The bridge runs in this
        app, so closing it drops the friend; the embedded Co-op tab's own closeEvent never runs, so nothing used to
        ask. Headless answers True (the old behaviour) so no test can block on a modal."""
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Co-op is still connected")
        box.setText("A co-op session is live; closing ends it for your friend too.")
        box.setInformativeText("This app carries the connection to the relay. Close it and end the session?")
        end = box.addButton("End co-op and close", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        return widgets.exec_and_free(box, box.clickedButton, always=True) is end

    def closeEvent(self, event):                   # noqa: N802 (Qt override)
        coop_ok, self._coop_close_ok = self._coop_close_ok, False   # consumed here: any Cancel below forgets it
        if self.coop_doc.live_sessions() and not coop_ok:
            if not self._ask_coop_close():
                event.ignore()                     # a friend is relayed through this app: keep it up
                return
            coop_ok = True
        if self._job_running():
            ans = self._ask_job_close()
            if ans == "cancel":
                event.ignore()
                return
            if ans == "wait":
                self._close_after_job = True       # _proc_done re-closes once the job has ended
                self._coop_close_ok = coop_ok      # ...without asking the co-op question a second time
                self.statusBar().showMessage("The app will close when the running job finishes.")
                event.ignore()
                return
            self._stopped = True                   # "stop": the verdict reads Stopped, then the close goes on
            # cleared BEFORE the kill: Qt emits finished() inside waitForFinished, so _proc_done runs right
            # here -- and an earlier "Close when it finishes" still set made it queue a SECOND close, which
            # re-asked the co-op and unsaved questions just after the author cancelled this one
            self._close_after_job = False
            self.proc.kill()
            self.proc.waitForFinished(3000)
        self._close_after_job = False
        if self._maybe_prompt_unsaved(closing=True):
            self._save_layout()                    # window/splitters/console come back next launch
            self.world_doc.shutdown()              # a live-folder write runs to its end; an in-game edit goes back
            self.sounds_doc.shutdown()             # silence the preview: release the device / end ffplay
            self.coop_doc.shutdown()               # end the friend's session, then the bridge, then its log
            event.accept()
        else:
            event.ignore()

    # ---- cutscene + choice sub-editors (Phase 4b) ----
    def _list_buttons(self, pairs):
        """A horizontal row of buttons from (label, callback) pairs, returned as a QWidget."""
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        for label, cb in pairs:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cb: c())
            h.addWidget(b)
        h.addStretch(1)
        return w

    def _pick_cutscene_anim(self, member, actor, cast, current):
        """The Cutscene doc's animation-Browse seam: a gesture's legal values depend on WHICH
        RIG the actor wears, so the picker is scoped through the same `_actor_model_hint`
        resolution the old form used. Returns the picked value or None."""
        hint_block = self._actor_model_hint(member, actor, cast)
        return animpicker.pick_animation(self, self.pal, kinds=["anim"], current=current,
                                         model_hint=hint_block, anim_frames=self.anim_frames,
                                         label="actor")

    def _mount_cutscene_summary(self, member):
        """The Editor tree's Cutscene node: a READ-ONLY summary + the door to the Cutscene tab.

        The tab is the ONE write surface (the redesign) — keeping a second full form here is
        how two editors drift, and the [[cutscene]] deadlock family was exactly that disease.
        Reads via forms.all_blocks only; browsing must never materialize a section (the
        smoke's own law), so there is no _save_ctx and nothing here folds. Remove stays: the
        tree's context action and this button share `_delete_object`'s scene-#0 semantics."""
        doc = self._doc(member)
        self._clear_doc()
        self._header(f"{member}  ·  Cutscene", forms.SECTION_HELP.get("cutscene"))
        self._set_editor_tab("Cutscene")
        rows = cutscenescan.scene_rows(doc.data)
        if not rows:
            self.doc_host_lay.addWidget(widgets.caption(
                "No [[cutscene]] scene yet — author one in the Cutscene tab."))
        for r in rows:
            kind = "narration" if r["narration"] else "cast: " + ", ".join(r["cast"])
            self.doc_host_lay.addWidget(widgets.caption(
                f"{r['label']} — {r['gate']} · {kind} · {r['steps']} "
                f"step{'s' if r['steps'] != 1 else ''}"))
        open_btn = QPushButton("Open the Cutscene tab")
        open_btn.setObjectName("accent")           # the one next action this page has
        open_btn.setToolTip("Scenes, steps, staging, and the beat storyboard — the cutscene "
                            "authoring surface.")
        open_btn.clicked.connect(lambda: self.tabs.setCurrentWidget(self.cutscene_doc))
        row = QHBoxLayout()
        row.addWidget(open_btn)
        if "cutscene" in doc.data:
            rm = QPushButton("Remove cutscene")
            rm.setProperty("role", "quiet")
            rm.setToolTip("Remove scene #0 (a dispatch keeps its other scenes; the Cutscene "
                          "tab's − Scene removes any one of them).")
            rm.clicked.connect(lambda: self._delete_object(member, "cutscene", single=True,
                                                           label="cutscene"))
            row.addWidget(rm)
        row.addStretch(1)
        host = QWidget()
        host.setLayout(row)
        self.doc_host_lay.addWidget(host)
        self.doc_host_lay.addStretch(1)            # spare height goes BELOW the page, never between
        #                                            its widgets (every other mount ends the same way)

    def _mount_choice(self, member, idx):
        doc = self._doc(member)
        lst = doc.data.get("choice", [])
        if idx >= len(lst):
            self._doc_placeholder("choice not found")
            return
        ch = lst[idx]
        # Don't materialize an empty `options` just by BROWSING -- that would dirty the field with no edit
        # (the lazy-materialize idiom). Read via opts(); the closures that mutate call ensure_opts().
        def opts():
            return ch.get("options") or []

        def ensure_opts():
            return ch.setdefault("options", [])
        self._clear_doc()
        self._cap_doc(True)                         # a form page: the readable column (see _cap_doc)
        self._form_name = self._header(forms.choice_summary(ch), forms.SECTION_HELP.get("choice"),
                                       kicker=f"{member}  ·  Choice")
        self._set_editor_tab(f"Choice {idx + 1}")
        header = self._form_values(member, "choice", False, forms.CHOICE_SPEC, ch)
        if header is None:                         # a value no box can show: the page says so (no form, no Save)
            return
        form, getters = build_form(forms.CHOICE_SPEC, header,
                                   self.pal, pick=self._pick, wrap_width=self._wrap_width(member),
                                   on_change=lambda m=member: self._on_form_change(m), short_numbers=True)
        self._flush_form(form)
        self.doc_host_lay.addWidget(form)
        self.doc_host_lay.addWidget(QLabel("Options (top-to-bottom; Cancel/B picks the last):"))
        opts_list = QListWidget()
        self.doc_host_lay.addWidget(opts_list)
        opt_host = QWidget()
        opt_lay = QVBoxLayout(opt_host)
        opt_lay.setContentsMargins(0, 0, 0, 0)
        self.doc_host_lay.addWidget(opt_host)
        st = {"getters": None, "row": None, "mounted": None}   # the OPEN option form: its row + at-mount values

        def reload_opts(select=None):
            opts_list.blockSignals(True)
            opts_list.clear()
            for o in opts():
                opts_list.addItem(forms.option_summary(o))
            opts_list.blockSignals(False)
            if select is not None and 0 <= select < opts_list.count():
                opts_list.setCurrentRow(select)

        def show_opt(r):
            while opt_lay.count():
                w = opt_lay.takeAt(0).widget()
                if w:
                    w.deleteLater()
            o = opts()[r]
            vals = self._form_values(member, "choice", False, forms.CHOICE_OPTION_SPEC, o, lay=opt_lay,
                                     what="choice option")
            if vals is None:                       # said in the option's slot; no form, so nothing to fold
                st.update(getters=None, row=None, mounted=None)
                return
            # on_change only DOTS the field: _on_form_change compares the HEADER form against its
            # baseline, so typing in an option used to clear the unsaved dot it should have set.
            f, g = build_form(forms.CHOICE_OPTION_SPEC, vals,
                              self.pal, pick=self._pick, wrap_width=self._wrap_width(member),
                              on_change=lambda m=member: self._touch(m))
            opt_lay.addWidget(f)
            st.update(getters=g, row=r, mounted=read(g))

        def fold_opt():
            """Fold the open option form into its option. True when there was nothing to fold or it
            folded; False (said in Problems) on an invalid value. The form used to persist ONLY through
            its Update button: another option, another tree row, Save or close dropped the typing."""
            g, r = st["getters"], st["row"]
            if not g or r is None or not 0 <= r < len(opts()):
                return True
            vals = read(g)
            if vals == st["mounted"]:
                return True
            try:
                opt = forms.build_entity(forms.CHOICE_OPTION_SPEC, vals)
            except ValueError as e:
                self._fold_error = [fb.Problem(fb.ERROR, str(e))]
                self._show_problems(fb.Verdict(fb.ERROR, "Bad option"), list(self._fold_error))
                return False
            if not opt.get("text"):
                self._fold_error = [fb.Problem(fb.ERROR, "An option needs text (the menu row shown).")]
                self._show_problems(fb.Verdict(fb.ERROR, "Bad option"), list(self._fold_error))
                return False
            tgt = ensure_opts()[r]                 # IN PLACE: keys the form does not show (a warp, an
            for f in forms.CHOICE_OPTION_SPEC:     # entrance, a party add) stay, as the header fold keeps
                tgt.pop(f.key, None)               # its own -- replacing the dict dropped them
            tgt.update(opt)
            st["mounted"] = vals
            it = opts_list.item(r)
            if it is not None:
                it.setText(forms.option_summary(opt))
            self._touch(member)
            self._checkpoint(member, "edit choice option", f"choice:{idx}")
            return True

        def hold_row(row):
            def apply():
                opts_list.blockSignals(True)       # stay on the option whose typing is still unfolded
                opts_list.setCurrentRow(row)
                opts_list.blockSignals(False)
            apply()
            QTimer.singleShot(0, opts_list, apply)   # a mouse press selects AFTER this slot: hold it again

        def clear_opt():
            while opt_lay.count():
                w = opt_lay.takeAt(0).widget()
                if w:
                    w.deleteLater()
            st.update(getters=None, row=None, mounted=None)

        def opt_pending():
            try:
                return bool(st["getters"]) and st["row"] is not None and read(st["getters"]) != st["mounted"]
            except RuntimeError:                   # the page was torn down under it
                return False

        def on_select(r):
            prev = st["row"]
            if prev is not None and prev != r and not fold_opt():
                hold_row(prev)
                return
            if 0 <= r < len(opts()):
                show_opt(r)
        opts_list.currentRowChanged.connect(on_select)

        def settle():
            """Fold the open option, then forget its row: the list is about to change under it."""
            if not fold_opt():
                return False
            st["row"] = None
            return True

        def add_new():
            if not settle():
                return
            ensure_opts().append({"text": "New"})
            reload_opts(len(opts()) - 1)
            self._touch(member)
            self._checkpoint(member, "add choice option", f"choice:{idx}")

        def update_sel():
            fold_opt()                             # the explicit button; every boundary folds the same way

        def remove():
            r = opts_list.currentRow()
            if 0 <= r < len(opts()):
                st["row"] = None                   # the open form's option is the one going
                ensure_opts().pop(r)
                clear_opt()                        # no orphan form for an option that is gone
                reload_opts(min(r, len(opts()) - 1) if opts() else None)
                self._touch(member)
                self._checkpoint(member, "remove choice option", f"choice:{idx}")

        def move(d):
            r = opts_list.currentRow()
            j = r + d
            o = opts()
            if 0 <= r < len(o) and 0 <= j < len(o):
                if not settle():
                    return
                o[r], o[j] = o[j], o[r]
                reload_opts(j)
                self._touch(member)
                self._checkpoint(member, "reorder choice options", f"choice:{idx}")

        self.doc_host_lay.addWidget(self._list_buttons(
            [("Add new", add_new), ("Update", update_sel), ("Remove", remove),
             ("Up", lambda: move(-1)), ("Down", lambda: move(1))]))
        reload_opts(0 if opts() else None)
        self._save_ctx = {"member": member, "key": f"choice:{idx}", "spec": forms.CHOICE_SPEC,
                          "getters": getters, "single": False, "section": "choice", "idx": idx,
                          "fold_extra": fold_opt, "extra_dirty": opt_pending}
        self._add_save(lambda: fold_opt() and self._commit(member, "choice", forms.CHOICE_SPEC, getters,
                                                           single=False, idx=idx, key=f"choice:{idx}"),
                       ("Delete choice", lambda: self._delete_object(member, "choice", single=False,
                                                                     idx=idx, label="choice")))

    def _copy_inspect_path(self, _href):
        """Click the inspector's file link -> copy the full path to the clipboard (with a status note)."""
        if self._inspect_path:
            QApplication.clipboard().setText(self._inspect_path)
            self.statusBar().showMessage(f"Copied path: {self._inspect_path}", 4000)

    def _insp_empty_text(self):
        """The inspector's EMPTY-state line, tab-aware (ask-user #14 -- the chair's low-risk half).
        'Select something on the left.' is an instruction, and it is only TRUE where following it keeps
        you in place: the tree-driven Editor tab with a populated tree. On a self-contained tab
        (Build/Import/Battle/Save/Co-op/...) a tree click JUMPS you to the Editor, and over an empty
        tree there is nothing to select -- both showed a FALSE instruction. Those get a thin muted
        rule instead: presence, not advice. (The full per-tab context card stays an owner decision --
        studies/gui-ux/PROPOSALS.md ASK #14.)"""
        if self.tree.topLevelItemCount() and self.tabs.currentWidget() is self.editor_page:
            return "Select something on the left."
        return self._muted("⸻")

    def _reset_inspector(self):
        """Put the Inspector back to its empty state: no card, no room map, no file to copy. For a switch
        that selects nothing (opening a journey), so the last selection's card cannot outlive it. The
        empty-state watch is re-armed, so the line it shows stays tab-aware (:meth:`_insp_empty_text`)."""
        self.insp_title.setText("Inspector")
        self.insp_body.setToolTip("")
        self._inspect_path = None                  # the copy-path link pointed at the last card's file
        self._sync_sketch(None, None, None)        # the last field's room map must not stay clickable
        self._insp_empty = True
        self._refresh_insp_empty()

    def _refresh_insp_empty(self):
        """Re-derive the empty-state (construction + every tab change) -- only while nothing has ever
        been inspected. A mounted card is CONTENT and stays put across tabs, as it always has; this
        exists solely so the never-touched inspector cannot show its instruction where it is false.
        getattr, not attribute reads: the rail's construction-time setTabVisible can fire a tab change
        before the inspector block has built either attribute."""
        if getattr(self, "_insp_empty", False) and getattr(self, "insp_body", None) is not None:
            self.insp_body.setText(self._insp_empty_text())

    def _goto_tree_section(self, member, sect):
        """A CONTENTS-rollup tally -> its own tree row (ask-user #7, the tree half -- the call-site law:
        the jump mechanism existed in _reveal_after_undo and the rollup named content without spending
        it). Lists land their group header (NPCs (3)); singles (music/encounter/cutscene) their section
        node; a row the lazy tree hasn't built falls back to the member row -- never a dead click."""
        node = None
        if sect in _LIST_DEFAULTS:
            node = self._object_item(member, sect, kind="group")
        elif sect in dict(_SINGLE):
            node = self._object_item(member, sect, kind="object")
        if node is None:
            node = getattr(self, "_member_items", {}).get(member)
        if node is None:
            return
        self.tabs.setCurrentWidget(self.editor_page)
        if self.tree.currentItem() is node:
            self._on_select()                         # selection unchanged -> mount manually (no signal fires)
        else:
            self.tree.setCurrentItem(node)

    def _inspect_link(self, href):
        """Inspector hyperlink dispatch: 'copy' -> copy the file path; 'goto:battle:<id>' -> jump to the
        Battle tab for an encounter's scene; 'goto:tree:<member>:<sect>' -> that section's tree row (the
        rollup tallies); 'goto:obj:<member>:<key>' -> ONE row of that field (a connection, a row with a
        problem); 'goto:<member>' -> select that field; 'jseed:'/'jtuning:<id>' -> the journey
        seed / tuning editors (the same callbacks the journey button row + right-click bind)."""
        if href == "copy":
            self._copy_inspect_path("copy")
        elif href.startswith("goto:battle:"):
            self._goto_battle_scene(href[len("goto:battle:"):])
        elif href.startswith("goto:tree:"):
            member, _, sect = href[len("goto:tree:"):].rpartition(":")   # member names carry no ':' (validated)
            self._goto_tree_section(member, sect)
        elif href.startswith("goto:obj:"):
            member, _, key = href[len("goto:obj:"):].partition(":")      # the key may hold a ':' (npc:2)
            self._goto_row(member, key)
        elif href.startswith("goto:"):
            self._select_member(href[len("goto:"):])
        elif href.startswith("jseed:"):
            self.on_set_journey_seed(href[len("jseed:"):])
        elif href.startswith("jtuning:"):
            self.on_set_journey_tuning(href[len("jtuning:"):])
        elif href == "openparent":
            self._open_parent_campaign()
        elif href.startswith("concept:"):
            self._show_concept(href[len("concept:"):])       # the Inspector 'About this…' -> a plain-language card

    def _concept_for_payload(self, kind, key):
        """The plain-language concept card (if any) for a selected tree node -- so the Inspector can offer an
        'About this…' link. Fields/campaigns/journeys map by kind; an object/group maps by its section name
        (via the concept registry's alias/substring resolve, so gateway/encounter/prop/save-point land)."""
        if kind in ("field", "campaign", "journey"):
            return concepts.get(kind)
        if kind in ("object", "group") and key:
            return concepts.resolve(str(key).split(":")[0])
        return None

    def _goto_battle_scene(self, sid_text):
        """Cross-tab jump from a field's [[encounter]] to the Battle tab. battle.toml is a standalone SIBLING
        with no on-disk back-link from the field, so we can't reliably locate the authoring file -- switch to
        the Battle tab and, if it already has that scene open, confirm it; else nudge toward Fork battle…
        (fail-soft: never block, never guess a file)."""
        self.tabs.setCurrentWidget(self.battle)
        try:
            sid = int(sid_text)
        except (TypeError, ValueError):
            return
        open_sid = self.battle.open_scene_id() if hasattr(self.battle, "open_scene_id") else None
        if open_sid == sid:
            self.statusBar().showMessage(f"Battle tab — scene {sid} (this battle.toml authors it).", 5000)
        else:
            self.statusBar().showMessage(
                f"Battle tab — scene {sid} isn't open here. Open its battle.toml, or use Fork battle… to "
                f"author it.", 7000)

    def _goto_link(self, member):
        return self._link(f"goto:{member}", member)

    def _link(self, href, label):
        """An inspector hyperlink (no underline) routed through :meth:`_inspect_link`, in the accent's TEXT
        rung: the raw accent was 2.47:1 on nord's panel, under the 4.5 text floor."""
        return (f'<a href="{_esc(href)}" style="color:{self._derived("accent_text")};'
                f'text-decoration:none;">{_esc(label)}</a>')

    def _muted(self, s):
        return f'<span style="color:{self.pal["muted"]};">{s}</span>'

    def _safe_doc(self, member):
        """The member's FieldDoc, loading+caching it if needed (the Inspector runs BEFORE the editor mounts,
        so a never-opened field would otherwise have no data to roll up). None on a load error."""
        if member in self._docs:
            return self._docs[member]
        try:
            return self._doc(member)
        except Exception:                              # noqa: BLE001
            return None

    def _inspect(self, item, payload, field):
        if payload is None:
            return
        kind, label, key = payload
        self.insp_title.setText(label)
        self.insp_body.setToolTip("")                       # full path (if any) goes on hover, not inline
        self._insp_empty = False                            # a card is mounting -- the empty-state's watch ends
        self._inspect_path = None
        self._sync_sketch(kind, key, field)                 # the room map follows the same selection
        if kind in _LOGIC_KINDS or kind == "chocobo_root":  # a logic-map node / the chocobo entry -> its detail
            detail = item.data(0, _DETAIL) or []
            self.insp_body.setText("<br>".join(detail) if detail else self._muted("— (no decoded detail)"))
            return
        try:                                                # a single bad node must never blank/break the panel
            lines = self._inspect_build(kind, key, field)
        except Exception:                                   # noqa: BLE001
            lines = [self._muted("— (could not inspect this node)")]
        about = None                                        # an 'About this…' link when the node maps to a concept
        concept = self._concept_for_payload(kind, key)
        if concept is not None:
            about = self._muted("ⓘ ") + self._link(f"concept:{concept.term}", f"What's a {concept.title.lower()}?")
        self.insp_body.setText(self._sketch_caption() + self._render_sections(lines, about))

    def _sketch_caption(self):
        """The room map's one line of words -- why a row that has no place of its own is shown where
        it is -- printed at the top of the card, where text wraps. Never painted on the map: at a
        large text size in a narrow pane a painted line was cut to "Shown where S…"."""
        if not getattr(self, "_sketch_wanted", False):
            return ""
        lines = [s for s in (getattr(self, "_sketch_note", ""), getattr(self, "_sketch_screen", "")) if s]
        return "".join(f'<div style="margin-bottom:4px;">{self._muted(_esc(s))}</div>' for s in lines)

    def _section_header(self, text):
        """A small muted overline that labels an Inspector section (Identity / Contents / Connections).
        Inline HTML because the panel is ONE rich-text QLabel -- it reads ``self.pal`` so it re-tints on the
        next selection after a retheme, exactly like :meth:`_muted` / :meth:`_link`."""
        # 10px was the SMALLEST TEXT IN THE APP -- two pixels under the Windows default, and a full rung
        # under role="overline" (12px), which is the same thing this is: an uppercase tag over a section.
        # It never joined the ramp because it is HTML inside a rich-text QLabel, where no QSS role reaches
        # it -- the tier was invisible to every fence and every sweep. Substituting the rung fixes both the
        # floor and the dial: an inline size cannot hear CALIBRE either.
        return (f'<div style="color:{self.pal["muted"]};font-weight:600;'
                f'font-size:{type_px("type_caption", self._text_scale)}px;'
                f'margin-top:12px;margin-bottom:1px;">{_esc(text).upper()}</div>')

    def _render_sections(self, groups, about=None):
        """Render the Inspector body. ``groups`` is either a flat ``list[str]`` (rendered as one block, the
        legacy path) or an ordered ``list[(header, list[str])]``. Section headers show only when ≥2 sections
        carry content, so a short single-section card (an NPC, a marker) stays clean while a rich field card
        reads as labelled groups (Identity / Contents / Connections). ``about`` (optional) is an 'About this…'
        concept link appended below everything as a muted ABOUT section."""
        body = self._render_body(groups)
        if about:
            tail = self._section_header("About") + f'<div>{about}</div>'
            body = tail if body == "—" else body + tail
        return body

    def _render_body(self, groups):
        if not groups:
            return "—"
        if isinstance(groups[0], str):                      # flat list -> the legacy single block
            return "<br>".join(groups)
        nonempty = [(h, ls) for (h, ls) in groups if ls]
        if not nonempty:
            return "—"
        if len(nonempty) == 1:                              # one group -> no header noise
            return "<br>".join(nonempty[0][1])
        # each body in its OWN block so the (block) header can't glue to the first inline body line
        return "".join(self._section_header(h) + f'<div>{"<br>".join(ls)}</div>' for h, ls in nonempty)

    def _inspect_build(self, kind, key, field):
        if kind == "field":
            return self._inspect_field(field)
        if kind == "undef_spatial":
            section, nm = key.split(":", 1)
            sing = _LIST_SINGULAR.get(section, section)
            return [f"<b>{_esc(nm)}</b> is placed in the scene.toml (Blender) but has no "
                    f"<code>[[{section}]]</code> definition here.",
                    self._muted("It builds with a DEFAULT — a bare NPC clones the player model (e.g. Zidane)."),
                    self._muted(f"Double-click (or right-click → Define {sing}) to author its model + "
                                f"dialogue; it joins this marker by name.")]
        if kind == "campaign" and self.plan is not None:
            g = C.campaign_graph(self.plan)
            return [f"{len(self.plan.members)} fields", f"entry: {g.entry or '(none)'}",
                    f"mod folder: {self.plan.mod_folder}",
                    f"unreachable: {len(g.unreachable)} · dead-ends: {len(g.dead_ends)}"]
        if kind == "journey":
            back = (self.manifest is not None) or (self._journey_label_path is not None)
            lines = ["a playable arc (see docs/JOURNEYS.md)"]
            j = None
            if self.manifest is not None and key and ":" in key:     # a specific [[journey]] row (not the hub root)
                j = next((x for x in self.manifest.journeys if x.id == key.split(":", 1)[1]), None)
            if j is not None:
                lines.append(self._muted("single-field journey" if j.is_bare
                                         else f"{len(j.campaigns)}-campaign arc"))
                if j.seed.party:
                    lines.append(f"base party: {', '.join(j.seed.party)}")
                if j.tuning:
                    nrows = sum(len(v) for v in j.tuning.values() if isinstance(v, list))
                    lines.append(self._muted(f"tuning: {nrows} player-CSV row(s)"))
                if j.hub_scenario is not None:
                    lines.append(self._muted(f"start beat: {j.hub_scenario}"))
                lines.append(self._link(f"jseed:{j.id}", "Set base party / seed…") + self._muted(" · ")
                             + self._link(f"jtuning:{j.id}", "Set tuning…"))
            else:
                lines.append(self._muted("double-click to open the whole journey" if back
                                         else "authoring is the overworld / World-Hub lane"))
            return lines
        if kind == "group" and field:
            return self._inspect_group(field, key)
        if kind == "object" and field:
            return self._inspect_object(field, key)
        return [self._muted(f"in field: {field}")] if field else []

    def _member_real_id(self, name):
        """The donor REAL field id behind a member (campaign mode), for the install-side thumbnail
        composite. None for a loose field / an unknown member (its project background.png still works)."""
        if self.plan is not None:
            m = next((mm for mm in self.plan.members if mm.name == name), None)
            if m is not None:
                return m.real_id
        return None

    # ---- session continuity ----
    def _filter_tree(self, text):
        """Filter the project tree by substring. A row shows when it matches, when a row below it
        matches (it is expanded to show it), or when a row ABOVE it matches: a match keeps its own rows,
        so finding a field by name and opening it shows the field (it used to expand to nothing once the
        filter ran over rows built on expand -- GUI audit review). The current row and its ancestors
        stay shown, because the form beside the tree is that row's.

        The 'loading…' placeholder of a row not built yet is never a match and never expands its row:
        it is not a row of the project. A filter that is a substring of 'loading…' ('a', 'in', 'lo')
        used to match it, and the expand built that member, which ran the filter again from the top --
        nested once per member, every member built at once, Python's recursion limit on a large
        campaign; with the tree's signals blocked it left a row open on a placeholder nothing loads.
        So the walk expands only rows already built, and no expand it does builds anything. Only what
        is loaded filters; rows built later are filtered as they arrive (:meth:`_reapply_tree_filter`)."""
        q = (text or "").strip().lower()
        keep = []                                  # the current row and its ancestors
        node = self.tree.currentItem()
        while node is not None:
            keep.append(node)
            node = node.parent()

        def walk(item, under_hit) -> bool:
            if (self._payload(item) or (None,))[0] in _LAZY_KINDS:
                item.setHidden(False)              # its row decides: shown, it keeps the expand arrow
                return False
            hit = bool(q) and q in item.text(0).lower()
            child_hit = False
            for i in range(item.childCount()):
                if walk(item.child(i), under_hit or hit):
                    child_hit = True
            show = not q or hit or child_hit or under_hit or any(item is k for k in keep)
            item.setHidden(not show)
            if child_hit:
                item.setExpanded(True)             # a built row's match below it: never a lazy load
            return hit or child_hit

        for i in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(i), False)

    def _reapply_tree_filter(self):
        """Run the filter box's text over rows that were just built. A populate (open a campaign, a
        journey, a field), a lazy expand and a rebuilt subtree all arrive UNFILTERED, and the box kept
        its text -- so it said one thing while the tree showed another (GUI audit). Only while something
        is typed: an empty box shows every row, which is how rows are built, so the walk is skipped (a
        cost, not a rule -- a campaign of hundreds of rows is walked once per expand otherwise)."""
        box = getattr(self, "tree_filter", None)
        if box is not None and box.text().strip():
            self._filter_tree(box.text())

    def _sync_nav_stack(self, *args):
        """Swap the navigator between the tree and its empty-state on the open/close path. With no project the
        tree renders as a blank void, so show the teaching empty-state instead; a filter box over that void is
        misleading, so hide it too. Wired to the tree model's row-change signals -- every populate/clear fires it."""
        if not hasattr(self, "_nav_stack"):
            return
        empty = self.tree.topLevelItemCount() == 0
        self._nav_stack.setCurrentWidget(self._nav_empty if empty else self.tree)
        self.tree_filter.setVisible(not empty)
        self._queue_switcher()                     # a project opened, closed or rebuilt its rows

    def _collapsible_pane(self, body):
        """Wrap an OUTER pane of the central splitter so dragging it shut takes it off the keyboard too.

        QSplitter collapses a pane by parking it off-screen at 0 px (`QSplitterPrivate::setGeo`) and never
        hide()s it, so `isVisible()` stays True and every widget inside stays in the Tab chain. Measured from
        a real layout ([0, 1918, 0]): Tab walked into the 0x675 Inspector scroll area on every tab, and into
        the navigator's filter and tree, and the focus ring went with it where nobody could see it. Hiding
        the PANE is not the fix: QSplitter hides the handle of a hidden pane, and a pane whose handle is
        gone can never be dragged open again.

        So the splitter gets this wrapper, which it never sees hidden, and only the BODY hides -- while the
        wrapper is 0 px wide (`eventFilter`), which covers a drag, `setSizes`, and the restore at launch
        alike. `retainSizeWhenHidden` keeps the wrapper's size hints the body's own while it is hidden, and
        that is load-bearing twice: setGeo marks a pane collapsed only while its minimum is > 0, and
        `_repair_central_split` reads the same minimum as its squeeze floor."""
        pane = QWidget()
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(body)
        pol = body.sizePolicy()
        pol.setRetainSizeWhenHidden(True)
        body.setSizePolicy(pol)
        self._pane_bodies[pane] = body
        pane.installEventFilter(self)
        return pane

    def _repair_central_split(self, sizes, *, default=None):
        """A SQUEEZE IS NOT A PREFERENCE. Return the saved sizes, or the default when they are the fossil
        of a too-narrow window rather than anything the user chose.

        THE BUG THIS EXISTS FOR (measured, real platform -- offscreen lies about all of these widths):
        the document column has a hard minimum (542px at 100%, 796 at 150%), so when the window is narrower
        than the layout needs, the ONLY panes that can give are the outer two, and they clamp to their own
        minimums (78 / 66). `_save_layout` then persists that as if it were a choice. On the next launch
        `setStretchFactor(1, 1)` hands the ENTIRE surplus to the middle pane -- so [90, 542, 66] saved at
        700px reopens at 1280 as [90, 1122, 66], and the panels never come back AT ANY WINDOW WIDTH. One
        narrow session, ever, was permanent. (The user's own prefs read [76, 1138, 64]; reproduced exactly.)

        Note this is NOT reproducible inside one session -- a live splitter still holds its original
        setSizes() request and re-derives from it on every resize, which is why an in-session probe
        "falsified" the ratchet. It takes a restart to lose that memory.

        WHY *AT THE MINIMUM* IS THE RIGHT TELL, and where it deliberately stops: a pane pinned to within a
        pixel or two of its minimumSizeHint is what a clamp leaves behind -- there is no width there to
        have chosen. A pane at EXACTLY 0 is the opposite: childrenCollapsible is on, so 0 means the user
        dragged it shut on purpose. Hence `0 < size <= floor + 2` -- collapsed stays collapsed, forced
        gets healed.

        Since direction C the floors are those of whatever the CURRENT tab mounted (the switcher's, not
        the tree's, on Behavior), so `_apply_panes` mounts first and repairs second, and the fallback is
        that tab's own ``default`` (the classic one when none is given). The rule itself is
        `panes.repair`, shared with nothing else so it cannot drift."""
        sp = self._central_split
        default = list(_DEFAULT_CENTRAL_SPLIT) if default is None else list(default)
        if len(sizes) != sp.count():                       # arity is fenced in prefs.layout(), belt-and-braces
            return default
        floors = (sp.widget(0).minimumSizeHint().width(), sp.widget(2).minimumSizeHint().width())
        return _panes.repair(sizes, floors, default)

    # ---- direction C: each tab owns its side panes ----
    def _pane_spec(self, w=None):
        """The current (or ``w``'s) tab's declared panes -- panes.TAB_SPECS by tab id. An unknown page
        (none ships; the fence in test_workspace_panes holds that) reads as the classic layout."""
        if w is None:
            w = self.tabs.currentWidget() if getattr(self, "tabs", None) is not None else None
        return _panes.TAB_SPECS.get(getattr(self, "_tab_ids", {}).get(w), _panes.CLASSIC)

    def _apply_panes(self, w):
        """Swap the outer panes to what tab ``w`` declares, then size them: its own drag record (healed
        if it is a squeeze) or its default, fitted to what the window can afford. Called on EVERY tab
        change and once by the restore -- the one place a tab's panes are decided."""
        if getattr(self, "_central_split", None) is None:  # construction: the rail's setTabVisible
            return                                         # can fire a tab change before the splitter
        spec = self._pane_spec(w)
        switcher = spec.left == _panes.SWITCHER
        self._tree_col.setVisible(not switcher)            # (a shut pane keeps the classic content
        self._switcher_col.setVisible(switcher)            # behind its handle -- None shows the tree)
        if switcher:
            self._refresh_switcher()
        self._mount_tab_instruments(w if spec.right == _panes.INSTRUMENTS else None)
        self.tabs.updateGeometry()                         # the documents' floor is THIS tab's now
        self._pane_key = spec.key
        self._central_split.setSizes(self._pane_request(spec))

    def _pane_request(self, spec):
        """``spec``'s sizes to ask for right now: the user's own record when it is a choice, the
        default when it is a squeeze (the record is then FORGOTTEN, so a fossil is not re-saved), and
        either one fitted to the budget."""
        default = self._pane_default(spec)
        rec = self._pane_records.get(spec.key)
        sizes = default
        if rec is not None:
            sizes = self._repair_central_split(rec, default=default)
            if sizes == default and list(rec) != default:
                self._pane_records.pop(spec.key, None)     # a squeeze is not a preference: drop it
        return self._fit_panes(sizes)

    def _pane_default(self, spec):
        """The px default of a tab nobody dragged. The switcher and instruments are sized in TEXT units
        through the live font (the dial moves them); the tree and card keep the classic px."""
        ch, row = self._switcher_measure()
        return _panes.default_sizes(spec, ch, row)

    def _switcher_measure(self):
        """``(char px, widest row px)`` of the field switcher -- the list's OWN measure of its rows (name,
        icon, the style's padding), never a geometry. Row is 0 for an empty list."""
        sw = self.switcher
        ch = sw.fontMetrics().averageCharWidth()
        row = sw.sizeHintForColumn(0) + 2 * sw.frameWidth() + ch if sw.count() else 0
        return ch, row

    def _pane_floors(self):
        """``(left, right)`` -- the widths under which the mounted CONTENT stops working, read live (they
        are font-dependent). The right pane's scroll host reports 66 whatever it holds, so its content's
        own floor (a button's width, an instrument's label) plus the v-bar is the honest one."""
        sp = self._central_split
        left = sp.widget(0).minimumSizeHint().width()
        if not self._switcher_col.isHidden():              # a switcher must stay READABLE (panes.switcher_floor)
            ch, row = self._switcher_measure()
            left = max(left, _panes.switcher_floor(row, ch))
        inner = self._insp_scroll.widget()
        vbar = self._insp_scroll.verticalScrollBar().sizeHint().width()
        right = max(sp.widget(2).minimumSizeHint().width(), inner.minimumSizeHint().width() + vbar)
        return left, right

    def _fit_panes(self, sizes):
        """Clamp a request to the window (panes.fit): the documents pane keeps its floor, and the outer
        two share what is left in proportion to what each holds above its own floor. Before the first
        layout there is no width to fit against, so the request passes through and Qt places it."""
        sp = self._central_split
        if not sp.isVisible() or sp.width() <= 0:
            return list(sizes)
        handles = sum(sp.handleWidth() for i in range(1, sp.count()) if sp.handle(i).isVisible())
        avail = sp.width() - handles
        budget = avail - sp.widget(1).minimumSizeHint().width()
        left, right = _panes.fit(int(sizes[0]), int(sizes[2]), budget, self._pane_floors())
        return [left, max(0, avail - left - right), right]

    def _refit_panes(self):
        """The window was resized: ask again for the current tab's request. Its inputs are the record,
        the default and the budget -- none of them a size this call sets -- so it cannot ratchet, and a
        window grown back after a squeeze gets the user's own sizes back in the same session."""
        sp = getattr(self, "_central_split", None)
        if sp is None or not sp.isVisible():
            return
        sp.setSizes(self._pane_request(self._pane_spec()))

    def _on_central_drag(self, _pos, _index):
        """A REAL drag of a central handle (splitterMoved fires for nothing else): the only way a
        layout becomes a preference. Recorded under the current tab's key."""
        self._pane_records[self._pane_key] = [int(x) for x in self._central_split.sizes()]

    def _mount_tab_instruments(self, target):
        """Dock ``target``'s instruments column into the right pane (None = the ordinary card). EVERY
        unmount runs before the one mount: going straight from Cutscene to Behavior in a fixed order
        once mounted Behavior's column and then put the card back under it."""
        mounts = {}
        for name, mount in (("behavior_doc", self._mount_behavior_instruments),
                            ("cutscene_doc", self._mount_cutscene_instruments),
                            ("trace_doc", self._mount_trace_instruments)):
            doc = getattr(self, name, None)
            if doc is not None:
                mounts[doc] = mount
        for doc, mount in mounts.items():
            if doc is not target:
                mount(False)
        if target in mounts:
            mounts[target](True)

    def _build_field_switcher(self):
        """The LEFT pane of a field-rendering tab: the open project's fields, one row each, and nothing
        else. Picking a row selects that field's tree row -- the one lane every tab already follows
        (`_behavior_target`) -- so the switcher adds no second idea of "the open field"."""
        col = QWidget()
        v = QVBoxLayout(col)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        head = widgets.role_label("Fields", "subtle")
        head.setContentsMargins(8, 6, 8, 0)
        v.addWidget(head)
        self.switcher = QListWidget()
        self.switcher.setAccessibleName("Field switcher")
        self.switcher.setAccessibleDescription("The open project's fields -- pick the one this tab shows")
        self.switcher.setIconSize(QSize(16, 16))
        self.switcher.setUniformItemSizes(True)
        self.switcher.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.switcher.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)   # names elide
        self.switcher.itemSelectionChanged.connect(self._on_switcher_pick)
        v.addWidget(self.switcher, 1)
        self._switcher_empty = widgets.caption("Open a field or a campaign, then pick a field here.")
        self._switcher_empty.setWordWrap(True)
        self._switcher_empty.setContentsMargins(8, 0, 8, 0)
        v.addWidget(self._switcher_empty)
        v.addStretch(0)
        self._switcher_timer = QTimer(self)        # the tree populates row by row: refresh once after
        self._switcher_timer.setSingleShot(True)
        self._switcher_timer.setInterval(0)
        self._switcher_timer.timeout.connect(self._refresh_switcher)
        return col

    def _queue_switcher(self):
        """Refresh the switcher once the current burst settles -- only while it is SHOWN. The tree fills
        row by row (every row is a model signal), and a hidden switcher is refreshed by _apply_panes when
        its tab comes up, so a classic tab pays nothing for it."""
        col = getattr(self, "_switcher_col", None)
        if col is not None and not col.isHidden():
            self._switcher_timer.start()

    def _refresh_switcher(self):
        """Refill the switcher from the tree's own field rows (same names, same icons, same unsaved dot)
        and select the field the tab is showing. Cheap: one row per field."""
        sw = getattr(self, "switcher", None)
        if sw is None:
            return
        items = dict(getattr(self, "_member_items", {}) or {})
        if self.manifest is not None and self.plan is None:
            items = {}                                     # a journey overview has no field to show
        unsaved = self._unsaved() if items else set()
        cur = self._behavior_target() if items else None
        sw.blockSignals(True)
        try:
            sw.clear()
            for name, mi in items.items():
                it = QListWidgetItem(self._type_icon_for(mi, unsaved=name in unsaved), name)
                it.setData(Qt.ItemDataRole.UserRole, name)
                it.setToolTip(f"Show {name} on this tab" + (" — unsaved changes" if name in unsaved else ""))
                sw.addItem(it)
                if name == cur:
                    sw.setCurrentItem(it)
        finally:
            sw.blockSignals(False)
        sw.setVisible(bool(items))
        self._switcher_empty.setVisible(not items)

    def _on_switcher_pick(self):
        """A switcher row picked: select that field's tree row, which is what feeds the current tab (and
        the Editor behind it) -- exactly a tree click on the member row."""
        it = self.switcher.currentItem()
        name = it.data(Qt.ItemDataRole.UserRole) if it is not None else None
        mi = getattr(self, "_member_items", {}).get(name)
        if mi is not None and self._behavior_target() != name:
            self.tree.setCurrentItem(mi)
        self._refresh_switcher()                           # a refused switch (a bad Editor value) snaps back

    def _restore_layout(self):
        """Apply the persisted window geometry / toolbar state / splitter sizes + console collapse
        (best-effort; a stale or corrupt value falls back to the built-in defaults)."""
        lay = prefs.layout()
        try:
            from PySide6.QtCore import QByteArray
            if lay.get("geometry"):
                self.restoreGeometry(QByteArray.fromBase64(lay["geometry"].encode("ascii")))
            if lay.get("state"):
                # version 2 == the post-dock layout; a v1 blob (which named the old QDockWidget)
                # is REFUSED by Qt rather than half-applied.
                self.restoreState(QByteArray.fromBase64(lay["state"].encode("ascii")), _LAYOUT_VERSION)
            # Each tab's own panes (direction C). The classic tabs' layout keeps its old key, so a layout
            # saved before per-tab panes still means what it meant; the others ride `tab_splits`. They
            # are RECORDS, kept raw and healed when applied (_apply_panes -> _repair_central_split): a
            # tab's floors are only readable while its own content is mounted.
            if lay.get("central_split"):
                self._pane_records[_panes.CLASSIC.key] = list(lay["central_split"])
            _live = {s.key for s in _panes.TAB_SPECS.values()}   # a RETIRED tab's record (the Place
            for _key, _sizes in (lay.get("tab_splits") or {}).items():   # tab's, since direction B rung 2)
                if _key != _panes.CLASSIC.key and _key in _live:          # is dropped, not carried forever
                    self._pane_records[_key] = list(_sizes)
            # The Floorplan tab's chart/findings rail. The doc owns both the repair and the floors
            # (they are read from its own canvas chips and list font, so only it can know them); the
            # shell owns the one layout pref, so this is the call site that spends them.
            if lay.get("floorplan_split") and getattr(self, "floorplan_doc", None) is not None:
                self.floorplan_doc.restore_split(lay["floorplan_split"])
            csplit = lay.get("console_split")
            collapsed = bool(lay.get("console_collapsed", False))
            if csplit:
                # Seed the re-expand memory ALWAYS; push it into the live splitter only when the console
                # comes back OPEN. A collapsed console pins the panel's maximumHeight, and that pin clamps
                # only the WIDGET -- the splitter rail keeps whatever span setSizes() asked for. So a
                # collapsed restore that setSizes()'d the saved EXPANDED split left the header strip atop
                # a dead void the exact height of the remembered body ("fake-maximized" until first click).
                self._console_sizes = list(csplit)
                if not collapsed:
                    self._vsplit.setSizes(self._console_sizes)
            # A saved session's console state wins over the collapsed-by-default (both directions). The
            # prefs layer only persists console_collapsed when it's TRUE (an OPEN console drops the key),
            # so a saved layout (console_split present) with NO flag == the user had it OPEN -> expand;
            # a stored TRUE flag -> collapse. No saved layout at all -> the cold-start collapse stands.
            if csplit or collapsed:
                self._toggle_console(expand=not collapsed)
        except Exception:   # noqa: BLE001  (never let a bad layout block launch)
            pass
        # The first tab's own panes, OUTSIDE the try above: a corrupt saved layout must not leave the
        # opening tab in someone else's layout (Home declares none; the restore's catch-all would skip it).
        try:
            self._apply_panes(self.tabs.currentWidget())
        except Exception:   # noqa: BLE001  (never let a pane decision block launch)
            pass

    def _save_layout(self):
        try:
            collapsed = not self._console_open
            sizes = self._console_sizes if collapsed else self._vsplit.sizes()
            out = {
                "geometry": bytes(self.saveGeometry().toBase64()).decode("ascii"),
                "state": bytes(self.saveState(_LAYOUT_VERSION).toBase64()).decode("ascii"),
                "console_split": [int(x) for x in (sizes or [])],
                "console_collapsed": collapsed,
            }
            # The central panes, per tab: ONLY what a drag recorded (or a record restored and still a
            # choice). The live sizes are never written -- they are whatever the last tab and the window
            # left, which is how one narrow session once became permanent (round 7), and how the tab
            # showing at close would otherwise hand its layout to every other tab.
            recs = {k: [int(x) for x in v] for k, v in self._pane_records.items()}
            if _panes.CLASSIC.key in recs:
                out["central_split"] = recs.pop(_panes.CLASSIC.key)
            if recs:
                out["tab_splits"] = recs
            # `split_sizes()` is None until the author actually drags the rail, and the key is then
            # ABSENT rather than written -- a value the app computed is not a preference, so the next
            # launch re-derives it from the live font and window instead of inheriting our arithmetic.
            fp = (self.floorplan_doc.split_sizes()
                  if getattr(self, "floorplan_doc", None) is not None else None)
            if fp:
                out["floorplan_split"] = [int(x) for x in fp]
            prefs.set_layout(out)
        except Exception:   # noqa: BLE001
            pass

    def restore_last_session(self) -> bool:
        """Reopen the most recent project (the opt-in launch behavior). True when something opened."""
        for e in prefs.recent():
            if Path(e["path"]).exists():
                return bool(self._open_recent(e["kind"], e["path"]))
        return False

    def _deploy_target(self) -> str:
        """What F9 would deploy: the Build & Deploy tab's aimed project file (pre-aimed on every open),
        or '' when nothing is open."""
        if getattr(self, "build_deploy", None) is None:
            return ""
        t = self.build_deploy.path.text().strip().strip('"')
        return t if t and Path(t).is_file() else ""

    def _refresh_deploy_btn(self):
        """Enable + caption the crumb-row Deploy button for the current target (called on every open/
        close/tab change — cheap: one line-edit read + one stat)."""
        if getattr(self, "deploy_btn", None) is None:
            return
        if getattr(self, "_busy", False):
            # a job is running: the crumb button mirrors it (disabled + subject + muted hourglass) so the
            # always-visible chrome shows the running state, not a live-looking button whose click no-ops.
            subject = (getattr(self, "_job", None) or ("Working",))[0]
            self.deploy_btn.setText(f"{subject}…")
            self.deploy_btn.setEnabled(False)
            self.deploy_btn.setIcon(icons.icon("hourglass", self.pal["muted"], 16))
            self.deploy_btn.setToolTip("A job is running — its output streams in the console below.")
            self._refresh_spine()
            return
        self.deploy_btn.setText("Deploy   F9")         # restore after a busy relabel
        t = self._deploy_target()
        self.deploy_btn.setEnabled(bool(t))
        # the rocket follows the button's foreground: accent_fg when live, muted when disabled/greyed
        self.deploy_btn.setIcon(icons.icon("rocket", self.pal["accent_fg"] if t else self.pal["muted"], 16))
        self.deploy_btn.setToolTip(
            f"Save everything, then Build / Deploy {Path(t).name} exactly as the Build & Deploy tab is "
            f"configured (F9). Output streams below." if t
            else "Open a field / campaign / journey / battle first (F9)")
        self._refresh_spine()                          # the same state changes drive the cohesion spine

    def _next_actions(self):
        """``(guidance, [(label, callback, is_primary)])`` for the cohesion spine -- the single 'what do I do
        next' for the current shell state. Empty actions + empty guidance -> the strip hides.

        THE SPINE ONLY SPEAKS WHEN IT HAS SOMETHING THE SCREEN DOES NOT ALREADY SAY. It costs 43px of
        height on every tab, permanently, and two of its four states were spending that on a restatement:

        * EMPTY said "New here? Fork a real field from your own game to get started." + [Fork a field] --
          while Home's LEDE, 100px below it on the same screen, said "Fork your first field from the game"
          + [Go to Import]. Same message, same destination, stacked. Measured live, not inferred.
        * READY said "press Deploy (F9, top-right)" -- pointing at a button that is, in fact, visible in
          the top right. The spine's own charter was to point at that button "rather than duplicating it",
          and a full-width strip describing an on-screen control is duplication with extra steps.

        What survives is what is genuinely absent from the screen: UNSAVED (Save all -- reachable from any
        tab, and Home's lede never shows it) and JUST-DEPLOYED (press ~ -> Reload field -- the only thing
        the spine says that appears nowhere else in the UI, because it happens in the GAME, not the app;
        it also carries a Copy-warp receipt for the deployed id so the field is reached without a hand-retype).

        READY is restored for ONE audience only: a newcomer who has never deployed (``prefs.has_deployed()``
        False) has never met the top-right Deploy chip, so the spine points at it once. The instant the first
        deploy lands the marker sticks and this branch is silent forever after -- a veteran sees ("", []).
        """
        if self._current_target()[0] is None:           # EMPTY -- Home's lede already says exactly this
            return ("", [])
        if self._dirty_members():                       # UNSAVED edits
            return ("You have unsaved edits — save them, then press Deploy (F9, top-right) to try it.",
                    [("Save all", self._save_all, True)])
        t = self._deploy_target()
        if not t:                                       # a journey overview / save doc -- nothing to deploy
            return ("", [])
        bd = getattr(self, "build_deploy", None)
        if self._deployed_target == t and (             # JUST DEPLOYED -- the next step is in the GAME...
                self._deployed_dest is None or bd is None
                or self._deployed_dest == bd.deploy_dest_key()):  # ...and the deploy's destination is still selected
            acts = []
            fid = self._deployed_field_id
            if fid is not None:                         # a one-click warp-id receipt: no hand-retype into ~ -> Warp
                acts.append((f"Copy warp: {fid}", lambda f=fid: self._copy_warp(f), False))
            # ...and the take-it-back affordance, right where the deploy just landed: the actual Revert button
            # scrolls below the fold on the Build tab. This quiet tuple runs the SAME revert (_undo_last_deploy
            # -> BuildDoc.on_revert), so there is one owner of 'undo a deploy'. Offered only when that deploy
            # WROTE a revert script (_deployed_revertible) -- an Undo that then reports "nothing to revert"
            # contradicts the deploy's own receipt. Quiet,
            # not accent -- the crumb Deploy chip owns the surface's single accent; undo is never the loud step.
            if self._deployed_revertible:
                acts.append(("Undo this deploy", self._undo_last_deploy, False))
            return ("Deployed to your test slot — in your game, press ~ → Reload field (or Warp to it).", acts)
        bad = self._unreadable_scene(t)
        if bad is not None:                             # NOT READY: the build cannot read its scene file -- said
            # in every tier, as the Problems banner says it on open (its "ready -- press Deploy" sent a newcomer
            # into a deploy that fails, and the banner it contradicted is replaced by the next report)
            # short enough to stand whole on the crumb row at 150% (it elides past "press F5" at 1280 px)
            return (f"{bad.scene_path.name} could not be read — fix it or export it from Blender again, then "
                    f"press F5.", [])
        if not prefs.has_deployed():                    # FIRST-RUN -- name the Deploy step for a newcomer once
            # quiet, NOT accent: the always-visible crumb Deploy chip (top-right) is this surface's single
            # accent, and it is enabled+accent in exactly this state -- a second gold Deploy one row below it
            # would be two accents on one surface. The spine names the step; the chip carries the accent.
            return ("Your field is ready — press Deploy to put it in your game.",   # forked or not
                    [("Deploy", self._deploy_now, False)])
        return ("", [])                                 # READY (veteran) -- the Deploy button is already right there

    def _unreadable_scene(self, target):
        """The open field doc whose scene file the build of ``target`` cannot read (FieldDoc.scene_error), or
        None: the doc of that field.toml, or -- the open campaign as the target -- any open member's."""
        # asked per keystroke (_refresh_spine), so no stat and no resolve: and with no scene file broken -- the
        # common case -- it ends here
        bad = [d for d in (getattr(self, "_docs", None) or {}).values()
               if getattr(d, "scene_error", None) and getattr(d, "scene_path", None) is not None]
        if not bad:
            return None
        try:
            want = Path(target).absolute()
            camp = getattr(self, "campaign_path", None)
            if camp is not None and Path(camp).absolute() == want:
                return bad[0]
            return next((d for d in bad if Path(d.path).absolute() == want), None)
        except (OSError, TypeError, ValueError):
            return None

    def _refresh_spine(self):
        """Rebuild the cohesion spine from the live state. State-cached: a no-op when the state key is
        unchanged, so it's free to call per keystroke / tab change."""
        if not hasattr(self, "_spine_row"):
            return
        guidance, actions = self._next_actions()
        key = (guidance, tuple(a[0] for a in actions))
        if key == getattr(self, "_spine_key", None):
            return
        self._spine_key = key
        self._clear_layout(self._spine_btns_lay)
        self._spine_text.setText(guidance)
        for label, cb, primary in actions:
            b = QPushButton(label)
            if primary:
                b.setObjectName("accent")
            b.clicked.connect(lambda _=False, c=cb: c())
            self._spine_btns_lay.addWidget(b)
        speaks = bool(guidance or actions)
        self._spine_row.setVisible(speaks)
        # the trail takes the row's slack only while the spine is silent; speaking, the spine takes it,
        # so its sentence starts right after the trail instead of half way along the row
        self._crumb_lay.setStretchFactor(self.crumb, 0 if speaks else 1)

    def _deploy_now(self):
        """F9 — the dev loop in one keystroke: fold + save every unsaved edit, then run the Build tab's
        configured deploy for the open target. Refuses (rather than deploys stale files) if a save failed;
        the stream lands in Output and the verdict in Problems, whatever tab you're on."""
        t = self._deploy_target()
        if not t:
            self.statusBar().showMessage("Nothing to deploy — open a field / campaign / journey / battle "
                                         "first.", 5000)
            return
        if self._job_running():                    # said BEFORE any save or confirm -- the job would refuse
            running = (getattr(self, "_job", None) or ("A job",))[0]
            self.statusBar().showMessage(f"{running} is still running -- deploy after it finishes.", 6000)
            return
        self._save_all_for_a_job()                 # its comment notes wait for the deploy's own report
        if self._unsaved_in_target(t):             # a form failed validation / a file couldn't be written --
            self._kept_notes = []                  # (the Save All summary said them, and it stays on screen)
            self.statusBar().showMessage("Deploy skipped — unsaved changes remain (see Problems).", 6000)
            return                                 # deploying the stale on-disk state would mislead
        self.statusBar().showMessage(f"Deploying {Path(t).name}…", 4000)
        self.build_deploy.on_go()

    def _copy_warp(self, field_id):
        """Put the bare deployed field id on the clipboard — paste straight into ~ → Warp to field (no
        hand-retype, where a mistype warps to the wrong field: own-id / campaign ids vary)."""
        QApplication.clipboard().setText(str(field_id))
        self.statusBar().showMessage(
            f"Copied field id {field_id} — in your game, ~ → Warp to field, then paste it.", 5000)

    def _undo_last_deploy(self):
        """The spine's 'Undo this deploy' — roll back what was just deployed through the SAME revert path
        the Build tab's Revert button uses (its argv builders + its confirm), so there is one owner of
        'undo a deploy'. The JUST-DEPLOYED spine state only offers this while the Build tab is still aimed at
        this target AND its destination radio still matches the deploy (_next_actions' dest-key gate), so
        :meth:`BuildDoc.on_revert` picks exactly what was deployed. On a successful revert the callback
        collapses the JUST-DEPLOYED strip — a stale 'press ~ → Reload' + Undo for an already-undone deploy is
        the defect that closes."""
        if getattr(self, "build_deploy", None) is None:
            return
        self.build_deploy.on_revert(then=self._clear_deployed_state)

    def _clear_deployed_state(self, *_):
        """Drop the JUST-DEPLOYED spine state (called on a successful spine Undo). The strip collapses
        instead of restating ~-Reload + Undo for a deploy that no longer exists."""
        self._deployed_target = None
        self._deployed_field_id = None
        self._deployed_dest = None
        self._deployed_revertible = False
        self._refresh_spine()

    def _setup_changed(self):
        """Setup & Health changed the install (a game path saved, a setup step run): the animation-frame
        service forgets the misses and the install memo it built against the OLD install, so a clip that
        could not render before the game path was set renders now, without a restart. The song catalog
        forgets a failed read too: memoized for the process, every song picker said "none was found on
        this PC" over an empty list after Setup had found it (review of the merged batch 7)."""
        from .. import infohub
        infohub.forget_songs()
        self.anim_frames.invalidate()
        md = getattr(self, "models_doc", None)
        if md is not None:                         # invalidate() cancelled a fill the Models tab still
            md.resume()                            # shows (Setup is modal: no hide/show to re-arm it)
        self._refresh_home_status()

    def _open_setup(self):
        """The Setup & Health dialog — the onboarding front door (⚙ menu / Ctrl-K / the Home banner).
        ONE instance, reused: a per-open instance would let a closed dialog's setup process run on
        invisibly while a fresh instance's busy-guard knows nothing about it (two concurrent setups)."""
        from .setupdialog import SetupHealthDialog
        dlg = getattr(self, "_setup_dlg", None)
        if dlg is None:
            # KEPT ON PURPOSE, never freed (on the D1 census's allow-list, tests/test_workspace_dialogs_b9.py):
            # it is re-shown on every open, and it owns the setup process that may still run after a close.
            dlg = SetupHealthDialog(self, self.pal, kit_cwd=KIT, on_change=self._setup_changed)
            self._setup_dlg = dlg
        dlg.refresh()
        dlg.exec()

    def _prewarm_songs(self):
        """Warm the song-manifest disk cache in the background (the first-ever extraction reads the
        install's 590 MB resources.assets) so the music form's Browse… picker opens instantly instead of
        freezing the GUI thread. Once-per-process; failures are the picker's empty-list case anyway."""
        if getattr(self, "_songs_warmed", False) or not _thumbs.enabled():
            return                                 # the NO_THUMBS flag doubles as 'no background readers'
        self._songs_warmed = True

        def _warm():
            try:
                from .. import sound
                sound.read_manifest("music")
            except Exception:   # noqa: BLE001  (no install / no UnityPy) -> the picker shows no songs
                pass
        threading.Thread(target=_warm, name="ff9-songwarm", daemon=True).start()

    def _thumbs_quiet(self, ms=_THUMB_QUIET_MS):
        """Pause BOTH thumb workers' builds until the current GUI-thread interval settles (a single-shot
        timer releases them ``ms`` after the event loop next idles -- it cannot fire while an open still
        runs, because opens are synchronous on the GUI thread). The cold-cache sibling of the a13acf8
        startup fix: requests still answer warm cache hits instantly and cold members still QUEUE, but
        the workers' UnityPy import + bundle loads no longer race a journey/campaign open for the GIL
        (measured: a ~0.9s warm open inflated to ~3-4s cold). Called at construction (with the long
        startup grace -- see ``_THUMB_QUIET_STARTUP_MS``) and at the top of every project open;
        re-arming while already held replaces the remaining grace with ``ms``."""
        t = getattr(self, "_thumb_quiet_timer", None)
        if t is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self._thumbs_resume)
            self._thumb_quiet_timer = t
        if not t.isActive():                       # one hold per armed timer -- timeout releases it
            self.thumbs.hold()
            self.model_thumbs.hold()
        t.setInterval(ms)
        t.start()                                  # (re)arm: every open gets the full settle grace

    def _thumbs_resume(self):
        self.thumbs.release()
        self.model_thumbs.release()

    def _prefetch_thumbs(self):
        """Request every open member's background thumbnail. Warm disk answers land in-memory INSTANTLY
        but emit no ready() -- so any Map render that ran before this loop would stay artless without the
        coalesced-redraw kick here (the REOPEN-HOLE class: a consumer of a thumb service must handle the
        warm SYNCHRONOUS answer itself). Cold members stream through the worker and arrive via ready().
        The ONE owner of the request loop: open_campaign, add-field, and the F5 scene refresh all spend
        it, so an invalidate can never again strand the map with nobody re-resolving."""
        if self.plan is None:
            return
        warm = False
        for m in self.plan.members:
            if self.thumbs.request(m.name, self.member_paths.get(m.name), m.real_id):
                warm = True
        if warm:
            self._thumb_rerender.start()

    def _on_thumb_ready(self, member, _png):
        """A background thumbnail landed (queued from the worker): refresh the Inspector if that field is
        the one being inspected, and coalesce a Map redraw (many arrive in a burst on campaign open).
        INSPECTOR-ONLY refresh -- a full _on_select would re-mount (and commit) the actively edited form,
        yanking focus mid-typing."""
        cur = self.tree.currentItem()
        fa = self._ancestor_field(cur) if cur is not None else None
        if fa is not None and self._payload(fa)[1] == member and cur is not None:
            self._inspect(cur, self._payload(cur), member)   # rewrites insp_title/body only
        self._thumb_rerender.start()

    @staticmethod
    def _thumb_img_attr(w, h, avail):
        """The Inspector thumbnail's size attribute, fitted to the pane it will render in.

        A rich-text ``<img>`` is ATOMIC: whatever width it declares becomes the label's minimum, and the
        widgetResizable host then lays the WHOLE card out at that width -- past the viewport it does not
        scroll (the h-bar is off), it CLIPS, text and all. That was the shipped defect: a fixed
        ``width="300"`` in the 240px default pane clipped every long line of the card (the rollup read
        '2 cutscenes (8 ste'). Landscape rooms cap by WIDTH (≤300 and ≤avail); tall scrolling rooms cap
        by HEIGHT (≤380) with the rendered width still fenced to ``avail`` through the aspect ratio."""
        if w <= 0 or h <= 0:                        # a null/failed pixmap: fall back to the width cap
            return f'width="{min(300, avail)}"'
        if h > w * 1.4:                             # tall scrolling room: height-capped, width-fenced
            return f'height="{min(380, (avail * h) // w)}"'
        return f'width="{min(300, avail)}"'

    def _insp_avail(self):
        """The width the Inspector card actually renders in: the scroll viewport minus ``insp``'s own
        margins (10+10) and a little slack. Before the first layout (viewport ~0 wide) fall back to the
        historical 300 cap rather than baking a nonsense width."""
        sc = getattr(self, "_insp_scroll", None)
        vp = sc.viewport().width() if sc is not None else 0
        if vp < 60:
            return 300
        return max(160, vp - 24)

    def _refit_inspector(self):
        """Re-bake the mounted card after a pane resize moved its render width materially (>16px).
        Render-only: ``_inspect`` rewrites insp_title/body and commits nothing (the _on_thumb_ready
        precedent), so a refit can never touch the actively edited form."""
        baked = getattr(self, "_insp_avail_baked", None)
        if baked is None or abs(self._insp_avail() - baked) <= 16:
            return
        cur = self.tree.currentItem()
        fa = self._ancestor_field(cur) if cur is not None else None
        if fa is None:
            return
        self._inspect(cur, self._payload(cur), self._payload(fa)[1])

    def eventFilter(self, obj, ev):
        room = getattr(self, "editor_room", None)
        if (room is not None and ev.type() in _ROOM_GESTURES
                and (obj is room.canvas or obj is room.canvas.viewport()
                     or obj is getattr(self, "room_map", None))   # the map is edited too (rung 3)
                and not self._fold_for_room()):
            return True                             # a form that will not fold: the room waits
        if ev.type() == QEvent.Type.Resize:
            body = getattr(self, "_pane_bodies", {}).get(obj)
            if body is not None:                    # a central pane dragged shut (0 px) or open again
                body.setVisible(obj.width() > 0)    # -- see _collapsible_pane
            if obj is getattr(self, "_central_split", None):
                self._pane_refit.start()            # the window moved: re-fit the tab's request
        sc = getattr(self, "_insp_scroll", None)
        if sc is not None and obj is sc.viewport() and ev.type() == QEvent.Type.Resize:
            self._fit_sketch()                      # cheap, and keyed on the pane's outer width
            t = getattr(self, "_insp_refit", None)
            if t is not None:
                t.start()                           # coalesced -- a splitter drag streams resize events
        return super().eventFilter(obj, ev)

    def _inspect_field(self, name):
        """A campaign member (or a loose field), grouped as a data card:
          * **Identity** — the background THUMBNAIL (the art, finally visible), id / source / mode, the
            owning-campaign jump, and the file-path link (where it lives on disk).
          * **Contents** — the CONTENT rollup, the read-only battle/party/startup summary, and the field
            health badge (verbatim forks explain their empty rollup here).
          * **Connections** — the live cross-references (exits to / reached from -- clickable member links
            + reachability flags), the SAME edges the Map draws.
        Returns the ordered ``[(header, lines)]`` groups; :meth:`_render_sections` labels them only when ≥2
        carry content."""
        ident, contents, conn = [], [], []
        doc = self._safe_doc(name)
        png = self.thumbs.request(name, self.member_paths.get(name), self._member_real_id(name))
        if png:                                     # rich text renders the file:/// img, sized to the PANE
            pm = QPixmap(png)                       # (see _thumb_img_attr for why a fixed 300 clipped).
            avail = self._insp_avail()
            self._insp_avail_baked = avail
            ident.append(f'<img src="file:///{Path(png).as_posix()}" '
                         f'{self._thumb_img_attr(pm.width(), pm.height(), avail)}>')
        else:
            self._insp_avail_baked = None           # no img baked -> nothing for a pane resize to re-fit
        if self.plan is not None:
            m = next((mm for mm in self.plan.members if mm.name == name), None)
            if m:
                ident += [f"field id: {m.new_id}",
                          self._muted(f"source: real field {m.real_id} · mode: {m.mode}")]
        elif doc is not None:
            ident.append(f"field id: {(doc.data.get('field') or {}).get('id')}")
        if self.plan is None and name == self._loose and self._loose_parent[0] is not None:
            cname = self._loose_parent[2] or self._loose_parent[0].parent.name   # the upward jump (do-now #5)
            ident.append(f'▣ part of campaign <b>{_esc(str(cname))}</b> — '
                         + self._link("openparent", "Open the campaign (full context)"))
        if doc is not None:                         # a scene file fixed (or broken) since the last read: read it
            doc.reload_scene(only_if_moved=True)    # again, so the card never names a file that reads fine now
        if doc is not None and doc.scene_error:     # opened WITHOUT its scene file: said while it is open
            contents.append(_esc(doc.scene_notice()))
        if doc is not None:
            contents.append(self._rollup(doc.data, name))
            contents += self._battle_party_lines(doc.data)  # encounter scene / [party] / [startup] read-only detail
            if doc.data.get("verbatim_eb"):             # explain the empty rollup BEFORE it confuses (the orig. Q)
                contents.append(self._muted("verbatim fork — content is in the shipped .eb, not these lists; "
                                            "see 'Script (verbatim .eb)'"))
            contents += self._problem_links(name, self._problem_rows(name))   # the field's health, row by row
        if self.plan is not None:
            conn += self._field_xrefs(name)
        path = self.member_paths.get(name)
        if path:
            self._inspect_path = str(path)
            self.insp_body.setToolTip(str(path))            # a long absolute path mustn't force the panel wide
            ident.append(f'<a href="copy" style="color:{self._derived("accent_text")};text-decoration:none;">'
                         f'file: {Path(path).name}  ⧉ copy</a>')
        return [("Identity", ident), ("Contents", contents), ("Connections", conn)]

    def _rollup(self, data, member):
        """A one-line 'what's in this field' tally -- the content the tree groups hide behind their counts.
        Every tally is a LINK to its own tree row (ask-user #7, the tree half): the jump mechanism existed
        (_reveal_after_undo's node resolve) and this line named the content without spending it -- the
        call-site law, again. 'encounter' got a goto:battle link while 'BGM' sat inert beside it."""
        def seg(sect, label):
            return self._link(f"goto:tree:{member}:{sect}", label)
        bits = []
        for sect, sing in (("npc", "NPC"), ("prop", "prop"), ("gateway", "gateway"), ("event", "event"),
                           ("surface", "surface"), ("chest", "chest"), ("marker", "marker"),
                           ("choice", "choice")):
            n = len(data.get(sect, []) or [])
            if n:
                bits.append(seg(sect, f"{n} {sing}{'' if n == 1 else 's'}"))
        if data.get("cutscene"):
            _c = data.get("cutscene")
            _blocks = _c if isinstance(_c, list) else [_c]     # [[cutscene]] dispatch or the legacy singleton
            steps = sum(len(b.get("steps", []) or []) for b in _blocks if isinstance(b, dict))
            n_cs = sum(1 for b in _blocks if isinstance(b, dict))
            head = "cutscene" if n_cs <= 1 else f"{n_cs} cutscenes"
            bits.append(seg("cutscene", f"{head} ({steps} step{'' if steps == 1 else 's'})"))
        if data.get("encounter"):
            bits.append(seg("encounter", "encounters"))
        if data.get("music"):
            bits.append(seg("music", "BGM"))
        # no "contents:" lead-in -- this sits under the Inspector's CONTENTS section header; the muted
        # separators keep the LINE quiet while each tally carries the link tier
        return self._muted(", ").join(bits) if bits else self._muted("empty")

    def _battle_party_lines(self, data):
        """Read-only battle/party summary lines for a field's Inspector card: the encounter scene (id + its
        resolved BSC_ name, so a debug-bucket id like BSC_B3_* is visible at a glance), the [party] add/remove
        roster, and the [startup] beat. All offline -- no install, no battle-scene DATA read."""
        from .. import catalog as _cat
        from ..content import party as _party
        lines = []
        enc = data.get("encounter")
        if isinstance(enc, dict) and enc.get("scene") is not None:
            authored = enc.get("scene")
            # a BSC_ NAME is as legal as an id here (build.resolve_encounter_scenes), so RESOLVE one instead of
            # bailing to plain text -- the field that authors a name would otherwise lose both the gloss and
            # its Battle-tab jump, the very thing this row exists for. Offline: the BSC_ table is baked.
            try:
                sid = _cat.resolve_scene(authored)
            except (ValueError, TypeError):
                sid = None                             # an unknown name -- _node_problems already warns on it
            gloss = (_cat.scene_name(sid) if isinstance(authored, int) else f"#{sid}") if sid is not None \
                else None
            scene_txt = f"scene {authored}" + (f" — {gloss}" if gloss else "")
            # the resolved scene is the field's one cross-edge to a battle.toml -> make it a Battle-tab jump
            scene_seg = self._link(f"goto:battle:{sid}", scene_txt) if sid is not None else _esc(scene_txt)
            lines.append(self._muted("encounter: ") + scene_seg
                         + self._muted(f" · freq {enc.get('freq', 255)}"))
        pty = data.get("party")
        if isinstance(pty, dict) and (pty.get("add") or pty.get("remove")):
            def _who(m):
                return _party.CHAR_OLD_INDEX.get(m, str(m)) if isinstance(m, int) else str(m)
            roster = ([f"+{_who(m)}" for m in pty.get("add", []) or []]
                      + [f"−{_who(m)}" for m in pty.get("remove", []) or []])
            lines.append(self._muted("party: " + ", ".join(roster)))
        su = data.get("startup")
        if isinstance(su, dict) and (su.get("scenario") is not None or su.get("flags")):
            bits = []
            sc = su.get("scenario")
            if sc is not None:
                from .. import flags as _flags
                beat = getattr(_flags, "SCENARIO_MILESTONES", {}).get(sc) if isinstance(sc, int) else None
                bits.append(f"scenario {sc}" + (f" ({beat})" if beat else ""))
            nf = len(su.get("flags", []) or [])
            if nf:
                bits.append(f"{nf} flag{'' if nf == 1 else 's'}")
            lines.append(self._muted("startup: " + " · ".join(bits)))
        return lines

    def _field_xrefs(self, name):
        """The member's doors as clickable cross-references -- the SAME edges the Map draws, resolved from the
        campaign manifest as loaded (plan.edges). NOTE: these reflect the campaign AS OPENED -- a gateway edit
        isn't mirrored here until the campaign is reopened (the rollup/destination lines above DO read the live
        doc), so we flag it when the field has unsaved edits."""
        try:
            node = C.campaign_graph(self.plan).by_name.get(name)
        except Exception:                              # noqa: BLE001
            return []
        if node is None:
            return []
        lines = []
        if node.out_edges:
            lines.append("→ exits to: " + ", ".join(
                self._goto_link(oe["to"]) + (" (gated)" if oe["gated"] else "") for oe in node.out_edges))
        if node.in_edges:
            lines.append("← reached from: " + ", ".join(
                self._goto_link(ie["frm"]) + (" (gated)" if ie.get("gated") else "") for ie in node.in_edges))
        for s in node.seams:
            tgt = s.get("to_member") or s.get("to_real") or "?"
            lines.append(f"⇢ seam ({_esc(s.get('kind', ''))}): "
                         + (self._goto_link(tgt) if s.get("to_member") else _esc(tgt)))
        if not node.reachable and not node.is_entry:
            lines.append(f'<span style="color:{self.pal["error"]};">⚠ unreachable from the entry</span>')
        elif node.dead_end:
            lines.append(self._muted("○ dead end — no exits"))
        if name in self._unsaved():                    # the doors above are as-of-open; warn that edits aren't live
            lines.append(self._muted("↻ doors as of campaign open — reopen to refresh after gateway edits"))
        return lines

    def _inspect_group(self, member, key):
        doc = self._safe_doc(member)
        n = len(doc.data.get(key, []) or []) if doc else 0
        bad = [(k, lbl) for (k, lbl) in self._problem_rows(member) if k.split(":")[0] == key and ":" in k]
        return [("Problems", self._problem_links(member, bad)),
                ("Summary", [f"in field: {self._goto_link(member)}",
                             self._muted(f"{_count_noun(key, n)} — pick one to edit, or add a new one")])]

    def _inspect_object(self, member, key):
        """One row's card, in the order it is worth reading: what is WRONG with it, what it is, and
        which other rows of the field it is tied to (each a link to that row). ``_render_sections``
        prints the headings only when two of the three have something to say, so a plain row with no
        problem and no ties is still the short card it always was."""
        if key == "field":                             # the 'Field' child node -> the SAME rich view as the row
            return self._inspect_field(member)
        doc = self._safe_doc(member)
        if doc is None:
            return [self._muted(f"in field: {member}")]
        head = [f"in field: {self._goto_link(member)}"]
        if key == "camera":                            # spatial -- Blender-only (mirror the editor's own note)
            return head + [self._muted("camera / walkmesh / layers are SPATIAL — authored in Blender (the sibling scene.toml), "
                                       "read-only here."),
                           self._muted("ⓘ ") + self._link("concept:field-toml", "What's a scene.toml?")]
        ties = self._connection_lines(member, doc.data, key)
        if ":" in key:                                 # a list entity (npc:2, gateway:0, ...)
            section, idx = key.split(":")
            lst = doc.data.get(section, []) or []
            idx = int(idx)
            if idx >= len(lst):
                return head
            e = lst[idx]
            if not isinstance(e, dict):                 # a malformed inline entry (e.g. npc = ["foo"])
                return head + [f'<span style="color:{self.pal["warn"]};">⚠ malformed entry (not a table)</span>']
            summary = self._inspect_entity(section, e, doc.data, member)
            if section == "flag" and not ties:
                summary.append(self._muted("nothing in this field sets or reads it yet"))
            return [("Problems", self._node_problems(section, e, member)),
                    ("Summary", head + summary), ("Connections", ties)]
        data = doc.data.get(key)                        # a single section
        return [("Problems", self._node_problems(key, data or {}, member)),
                ("Summary", head + self._inspect_single(key, data, member)), ("Connections", ties),
                ("Doors that arrive here", self._door_lines(member, doc.data) if key == "player" else [])]

    def _door_lines(self, member, data):
        """On the Player card: which doors of the campaign land here, and WHERE each one lands -- the
        reverse of a gateway's "lands at" line. A door's ``entrance`` picks one of this field's arrival
        rows; a door with no row for its entrance lands on the spawn. From the campaign's own door list
        (the edges the Map draws), in the campaign check's words, so this never says more than it does."""
        if self.plan is None:
            return []
        try:
            node = C.campaign_graph(self.plan).by_name.get(member)
        except Exception:                              # noqa: BLE001
            node = None
        me = next((mm for mm in self.plan.members if mm.name == member), None)
        if node is None or me is None:
            return []
        inbound = {}                                   # entrance -> the fields whose door writes it
        for ie in node.in_edges:
            inbound.setdefault(int(ie.get("entrance") or 0), []).append(ie["frm"])
        if self.plan.entry_name == member:             # the campaign itself ENTERS through its entry field
            inbound.setdefault(int(self.plan.entry_entrance or 0), []).append(None)
        player = data.get("player") if isinstance(data.get("player"), dict) else {}
        scene = self._scene_positions(member).get(("player", None))
        if isinstance(scene, dict):
            player = {**player, **scene}
        rows = {}
        for r in (player.get("arrival") or []):
            if isinstance(r, dict) and str(r.get("entrance", "")).lstrip("-").isdigit():
                rows[int(r["entrance"])] = r.get("pos")
        if not inbound and not rows:
            return []
        m = self._muted
        lines = []
        for ent in sorted(inbound):
            who = ", ".join(self._door_link(frm, me.new_id, ent) if frm else "the campaign's start"
                            for frm in dict.fromkeys(inbound[ent]))
            pos = rows.get(ent)
            if "verbatim_eb" in data:
                where = m("lands where the real game's door does")
            elif isinstance(pos, (list, tuple)) and len(pos) >= 2:
                where = f"lands at arrival {ent} " + m(f"({_esc(pos[0])}, {_esc(pos[1])})")
            else:
                where = "lands on the spawn" + (m(f" — no arrival row for entrance {ent}") if rows else "")
            lines.append(f"from {who} " + m(f"(entrance {ent})") + f": {where}")
        for ent in sorted(set(rows) - set(inbound)):
            lines.append(m(f"arrival {ent}: no door in this campaign arrives with entrance {ent}"))
        if self._unsaved():                            # the door list is the campaign's AS OPENED
            lines.append(m("↻ doors as of campaign open — reopen to refresh after gateway edits"))
        return lines

    def _door_link(self, frm, to_id, entrance):
        """A link to the gateway in field ``frm`` that leads to ``to_id`` through ``entrance`` -- the row
        itself when that field's file names it, the field otherwise."""
        doc = self._safe_doc(frm)
        gates = (doc.data.get("gateway") or []) if doc is not None else []
        for i, g in enumerate(gates):
            if isinstance(g, dict) and str(g.get("to")) == str(to_id) \
                    and str(g.get("entrance", 0) or 0) == str(entrance):
                lbl = self._row_label("gateway", i, g)
                if not g.get("name"):                  # the tree calls an unnamed row "#0", under its
                    lbl = f"gateway {lbl}"             # list's heading; out here the bare number says nothing
                return self._link(f"goto:obj:{frm}:gateway:{i}", f"{frm} · {lbl}")
        return self._goto_link(frm)

    @staticmethod
    def _block_name(key):
        """What a link or a sentence calls a block that is not a list row: a single section by its
        tree label ("Cutscene"), a block with no tree row by the tab that edits it."""
        return dict(_SINGLE).get(key) or _OTHER_BLOCKS.get(key, f"[{key}]")

    def _connection_lines(self, member, data, key):
        """The other rows of the SAME field this row is tied to, each a link to that row (who holds
        this prop, which choice this NPC opens, what sets this flag). ``fieldrefs`` owns the reading;
        a name it cannot find in this file is simply not a tie, so this never contradicts Check."""
        out = []
        for r in fieldrefs.connections(data, key):
            name = r.label or self._block_name(r.key)
            line = f"{_esc(r.verb)}: " + self._link(f"goto:obj:{member}:{r.key}", name)
            if r.note:
                line += " " + self._muted(f"({_esc(r.note)})")
            out.append(line)
        return out

    def _problem_rows(self, member):
        """``[(tree key, label)]`` of every row of a field whose own card shows a problem -- by the SAME
        predicate (:meth:`_node_problems`), so the field's tally, these links and the row's card cannot
        disagree."""
        doc = self._safe_doc(member)
        data = doc.data if doc else {}
        out = []
        for sect in _PROBLEM_LISTS:
            for i, e in enumerate(data.get(sect, []) or []):
                if isinstance(e, dict) and self._node_problems(sect, e, member):
                    out.append((f"{sect}:{i}", self._row_label(sect, i, e)))
        singles = dict(_SINGLE)
        for single in _PROBLEM_SINGLES:
            if data.get(single) and self._node_problems(single, data[single], member):
                out.append((single, singles.get(single, single)))
        return out

    def _problem_links(self, member, rows):
        """One warning line naming every row in ``rows``, each a link to it -- or nothing."""
        if not rows:
            return []
        n = len(rows)
        return [f'<span style="color:{self.pal["warn"]};">⚠ {n} row{"" if n == 1 else "s"} with a problem:</span> '
                + ", ".join(self._link(f"goto:obj:{member}:{k}", lbl) for k, lbl in rows)]

    def _goto_row(self, member, key, *, switch=True):
        """A link to ONE row -> that row in the tree (a tie, a row with a problem, a click on the room
        map). A row the tree has not built falls back to its list, then its field -- never a dead
        click. ``switch`` brings the Editor forward (a link is a request to go there; a map click
        while Place is showing is not)."""
        mi = getattr(self, "_member_items", {}).get(member)
        if mi is not None:
            self._on_expand(mi)                       # a never-expanded field has no rows yet: build them
        if key == "behavior" and getattr(self, "behavior_doc", None) is not None:
            self._select_member(member)               # no tree row edits [behavior]: its tab does
            self.tabs.setCurrentWidget(self.behavior_doc)
            return
        it = self._object_item(member, key)
        if it is None:
            self._goto_tree_section(member, key.split(":")[0])
            return
        if switch:
            self.tabs.setCurrentWidget(self.editor_page)
        if self.tree.currentItem() is it:
            self._on_select()                         # selection unchanged -> mount manually (no signal fires)
        else:
            self.tree.setCurrentItem(it)
            self.tree.scrollToItem(it)

    # ---- the Inspector's room map ----
    def _card_visible(self, on):
        """Show or hide the ordinary card as ONE thing -- its text and its room map -- while another
        tab docks its own column in this pane."""
        self.insp_body.setVisible(on)
        self.insp_sketch.setVisible(bool(on and self._sketch_wanted))

    def _sync_sketch(self, kind, key, member):
        """Feed the room map from the selection, or hide it. It shows for a field, and for a row or a
        list of a kind that has a place on the floor -- never for music, dialogue or a logic node --
        and only when the field has something placed. Render-only, and it never breaks the card."""
        sk = getattr(self, "insp_sketch", None)
        if sk is None:
            return
        marks, picked, note, frame = [], frozenset(), "", None
        try:
            section = str(key or "").split(":")[0]
            on_field = kind == "field" or (kind == "object" and section == "field")
            if member and (on_field or (kind in ("object", "group") and section in _SKETCH_SECTIONS)):
                doc = self._safe_doc(member)
                if doc is not None:
                    marks = fieldrefs.sketch(doc.data, self._scene_positions(member))
                    if kind == "group":
                        picked = frozenset(m.key for m in marks if m.key.split(":")[0] == section)
                        note = "" if picked else "None of these is placed yet."
                    elif not on_field:
                        picked = frozenset(m.key for m in marks if m.key == key)
                        if not picked:                  # no place of its own: a held prop, a choice an
                            placed = {m.key for m in marks}                   # NPC asks -- it is WHERE
                            via = next((r for r in fieldrefs.connections(doc.data, key)   # that NPC is
                                        if r.verb in _SKETCH_VIA and r.key in placed), None)
                            if via is not None:
                                picked = frozenset({via.key})
                                note = f"No place of its own — the map shows {via.label}."
                            else:
                                note = "Not placed on the floor yet."
            if marks:
                self._fit_sketch()
                floor = self._floor_tris(member)
                frame = self._screen_frame(member, self._room_middle(marks, floor))
                crowds, reaches = self._crowds(member), {}
                try:                                    # each solid row's ring at its own collision reach
                    from .. import crowding
                    reaches = {s.key: s.reach for s in crowding.standers(
                        self._safe_doc(member).data, self._scene_positions(member),
                        self._member_dir(member)) if not s.player}
                except Exception:                       # noqa: BLE001 -- the ring falls back to the player's
                    reaches = {}
                sk.set_room(marks, floor, picked, note, frame, crowds=crowds, reaches=reaches)
        except Exception:                               # noqa: BLE001 -- a sketch, never a broken card
            marks = []
        self._sketch_wanted = bool(marks)
        self._sketch_note = note if marks else ""       # _inspect prints it at the top of the card
        self._sketch_screen = roomsketch.screen_words(frame) if marks else ""     # ...and this under it
        sk.setVisible(self._sketch_wanted and not self.insp_body.isHidden())

    def _fit_sketch(self):
        """Tell the room map how wide its pane is -- the scroll area's OUTER width less the card's
        margins, which does not move when the pane's own scrollbar comes or goes."""
        sc, sk = getattr(self, "_insp_scroll", None), getattr(self, "insp_sketch", None)
        if sc is not None and sk is not None:
            m = self._insp_lay.contentsMargins()
            sk.fit_width(sc.width() - m.left() - m.right())

    # ---- which way is up on screen (editor.screenframe) ----
    def _field_cams(self, member) -> list:
        """The field's cameras, resolved the way the build resolves them -- once per camera table
        (and per borrowed camera file's mtime, so a re-extract is picked up). A Blender scene beside
        the field owns the spatial camera at build time, so it wins here too. ``[]`` when there is
        no camera this machine can read: the caller then says nothing about the screen."""
        path = self.member_paths.get(member)
        doc = self._safe_doc(member)
        if not path or doc is None:
            return []
        data = doc.data
        try:
            scene = self._place_scene(member, doc)
        except Exception:                               # noqa: BLE001
            scene = None
        if isinstance(scene, dict) and scene.get("camera"):
            data = {"camera": scene["camera"]}
        base = Path(path).parent
        sig = screenframe.camera_signature(data, base)
        hit = self._cam_cache.get(member)
        if hit and hit[0] == sig:
            return hit[1]
        cams = screenframe.field_cameras(data, base)
        self._cam_cache[member] = (sig, cams)
        return cams

    def _screen_frame(self, member, middle=None):
        """How directions on ``member``'s floor land on the picture -- ONE frame for the field
        (``screenframe.field_frame``: under the picture's centre line, nearest the middle of the
        room), or None with no camera to read. The same for every row, on purpose: measured at a
        row's own spot, perspective turns the compass 13 degrees at the side of a plain room, and
        a click on "down" then hands out 9 where the author meant 0."""
        try:
            cams = self._field_cams(member) if member else []
            if not cams:
                return None
            if middle is None:
                middle = self._member_middle(member)
            return screenframe.field_frame(cams[0], middle, cameras=len(cams))
        except Exception:                               # noqa: BLE001 -- unknown, never a broken card
            return None

    @staticmethod
    def _room_middle(marks, floor=()):
        """The middle of everything placed and the floor under it -- where the room map's frame is
        measured (perspective bends the mapping a little across a room)."""
        b = fieldrefs.bounds(marks, floor)
        return None if b is None else ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)

    def _member_middle(self, member):
        doc = self._safe_doc(member)
        marks = fieldrefs.sketch(doc.data, self._scene_positions(member)) if doc is not None else []
        return self._room_middle(marks, self._floor_tris(member))

    def _facing_said(self, face, frame) -> str:
        """``facing south-west (down-left on screen)`` -- the second half only when the camera reads."""
        said = f"facing {fieldrefs.facing_word(face)}"
        on_screen = frame.facing_word(face) if frame is not None else None
        return said + (f" ({on_screen} on screen)" if on_screen else "")

    def _floor_tris(self, member):
        """The field's floor triangles for the room map, read ONCE per file (the signature is which
        table it came from plus that file's mtime, so a Blender re-export is picked up). Empty when
        the floor is framed from the camera, or its file cannot be read."""
        path = self.member_paths.get(member)
        doc = self._safe_doc(member)
        if not path or doc is None:
            return ()
        wm = self._scene_positions(member).get(("walkmesh", None)) or doc.data.get("walkmesh")
        if not isinstance(wm, dict):
            return ()
        base = Path(path).parent
        ref = wm.get("bgi") or wm.get("obj")
        if ref:                                         # the FILE, not its name: a copied project keeps
            try:                                        # both the name and the mtime
                sig = (str(base / str(ref)), (base / str(ref)).stat().st_mtime)
            except OSError:
                sig = (str(base / str(ref)), None)
        else:
            sig = ("quad", repr(wm.get("quad")))
        cached = self._floor_cache.get(member)
        if cached and cached[0] == sig:
            return cached[1]
        extra = None
        if ref:                                         # the build's second trusted root, for a shared file
            try:
                extra = provision.cache_dir() / "fields"
            except Exception:                           # noqa: BLE001
                extra = None
        tris = tuple(fieldrefs.floor_triangles(wm, base, extra))
        self._floor_cache[member] = (sig, tris)
        return tris

    def _on_sketch_pick(self, key):
        """A mark on the room map was clicked -> select the row that owns it, in the field showing. A
        carried stock object (``object:<i>``) has no tree row: the room says what it is instead."""
        if str(key).startswith("object:"):
            return
        cur = self.tree.currentItem()
        fa = self._ancestor_field(cur) if cur is not None else None
        if fa is not None:
            self._goto_row(self._payload(fa)[1], key, switch=False)

    def _reinspect(self, member=None):
        """Re-draw the card for the row already selected -- after a save moved or renamed it.
        Render-only (the _on_thumb_ready precedent: _inspect rewrites the card and commits nothing).
        ``member`` limits it to a selection inside that field."""
        cur = self.tree.currentItem()
        fa = self._ancestor_field(cur) if cur is not None else None
        if fa is None:
            return
        field = self._payload(fa)[1]
        if member is None or field == member:
            self._inspect(cur, self._payload(cur), field)

    def _inspect_entity(self, section, e, data=None, member=None):
        """What a list row IS, in a few lines. With ``data`` (the field it lives in) a value that names
        another row of the field is left out here -- :meth:`_connection_lines` shows it as a link --
        and a value that names nothing in this file is still printed as written."""
        m = self._muted
        if section == "npc":
            mid = e.get("model")                        # an id OR an exact GEO name (build.resolve_npc_model)
            model = e.get("preset") or ("?" if mid is None else
                                        (f"model #{mid}" if isinstance(mid, int) else str(mid)))
            out = [f"NPC: {_esc(e.get('name', '?'))}", m(f"looks like: {_esc(model)}")]
            out += self._place_lines(section, e, member)
            if e.get("dialogue"):
                out.append(m(f"“{_esc(_snip(e['dialogue']))}”"))
            return out + self._gate_lines(e, data)
        if section == "gateway":
            dest, broken = self._resolve_dest(e.get("to"))
            out = ["gateway → " + dest]
            if e.get("entrance") is not None:
                out.append(m(f"entrance: {_esc(e['entrance'])}"))
            out += self._arrival_lines(e)
            if e.get("zone"):
                out.append(m(f"zone: {len(e['zone'])} pts"))
            if broken:
                out.append(f'<span style="color:{self.pal["warn"]};">⚠ destination not in this campaign</span>')
            return out + self._gate_lines(e, data)
        if section == "event":
            eff = []                                   # an event can do several things -> show ALL, not just one
            if e.get("give_item"):
                eff.append("item")
            if e.get("gil") is not None:
                eff.append("gil")
            if e.get("set_flag"):
                eff.append("flag")
            if e.get("message"):
                eff.append("message")
            out = [f"event: {_esc(e.get('name', 'event'))} ({'+'.join(eff) if eff else 'trigger'})"]
            if e.get("message"):
                out.append(m(f"“{_esc(_snip(e['message']))}”"))
            sf = e.get("set_flag")
            if sf and not self._is_flag_row(data, sf[0] if isinstance(sf, (list, tuple)) else None):
                out.append(m(f"sets flag: {_esc(sf)}"))
            out.append(m(f"once: {str(e.get('once', True)).lower()}"))
            return out + self._gate_lines(e, data)
        if section == "chest":
            if e.get("item") is not None:
                reward = f"item {_esc(e['item'])}"
            elif e.get("gil") is not None:
                reward = f"{_esc(e['gil'])} gil"
            else:
                reward = "?"
            out = [f"chest → {reward}"]
            if e.get("model"):
                out.append(m(f"model: {_esc(e['model'])}"))
            out += self._place_lines(section, e, member)
            if e.get("flag") is not None and not self._is_flag_row(data, e["flag"]):
                out.append(m(f"opened-flag: {_esc(e['flag'])}"))
            return out + self._gate_lines(e, data)
        if section == "prop":
            what = e.get("prop") or e.get("model") or "?"
            out = [f"prop: {_esc(e.get('name') or what)}", m(f"model: {_esc(what)}")]
            out += self._place_lines(section, e, member)
            if e.get("attach_to") and not (data is not None
                                           and fieldrefs.row_named(data, "npc", e["attach_to"]) is not None):
                out.append(m(f"held by: {_esc(e['attach_to'])}"))
            if e.get("collision") is False:
                out.append(m("walk-through"))
            return out + self._gate_lines(e, data)
        if section == "surface":
            return [f"surface: {_esc(forms.surface_what(e))}",
                    m(f"marks: {_esc(forms.surface_where(e))}"),
                    m("draw or reshape its zone in Place (Regions, Surface)")]
        if section == "marker":
            return [f"marker: {_esc(e.get('name', '?'))}"] + self._place_lines(section, e, member)
        if section == "choice":
            out = [f"choice: “{_esc(_snip(e.get('prompt', '')))}”",
                   m(f"{len(e.get('options', []) or [])} option(s)")]
            if e.get("npc"):
                if not (data is not None and fieldrefs.row_named(data, "npc", e["npc"]) is not None):
                    out.append(m(f"on NPC: {_esc(e['npc'])}"))
            elif e.get("zone"):
                out.append(m(f"zone trigger: {len(e['zone'])} pts"))
            return out
        if section == "flag":
            out = [f"flag: {_esc(e.get('name', '?'))}"]
            if e.get("index") is not None:
                out.append(m(f"save bit: {_esc(e['index'])}"))
            return out
        if section == "sps":
            return [f"effect: {_esc(self._row_label('sps', 0, e))}"] + self._place_lines(section, e, member)
        return [m(f"kind: {section}")]

    @staticmethod
    def _is_flag_row(data, ref) -> bool:
        """Is this flag reference one of THIS field's ``[[flag]]`` rows (so it is shown as a link)?"""
        return data is not None and fieldrefs.flag_row(data, ref) is not None

    def _place_lines(self, section, e, member=None):
        """Where a row stands and which way it faces, in words: ``at 120, -1400 · facing south``. The
        place is the one the BUILD will use -- a Blender scene beside the field wins, and says so."""
        pos, src = e.get("pos"), ""
        if member and e.get("name") and section in ("npc", "marker"):
            scene = self._scene_positions(member).get((section, e["name"]))
            if scene is not None:
                pos, src = scene, " (placed in Blender)"
        bits = []
        if isinstance(pos, (list, tuple)) and len(pos) >= 2:
            bits.append(f"at {_esc(pos[0])}, {_esc(pos[1])}{src}")
        face = e.get("face")
        if isinstance(face, int) and not isinstance(face, bool):
            bits.append(_esc(self._facing_said(face, self._screen_frame(member) if member else None)))
        return [self._muted(" · ".join(bits))] if bits else []

    def _arrival_lines(self, e):
        """Where a gateway's player LANDS in the field it leads to -- the other half of its
        ``entrance``, which lives in that field's file. Only for a field of this campaign (its file is
        here to read). Says what the campaign check says: a door with no arrival row for its entrance
        lands on the one spawn; a verbatim field keeps the real game's own arrivals."""
        if self.plan is None:
            return []
        try:
            to = int(e.get("to"))
            ent = int(e.get("entrance", 0) or 0)
        except (TypeError, ValueError):
            return []
        tm = next((mm for mm in self.plan.members if mm.new_id == to), None)
        doc = self._safe_doc(tm.name) if tm is not None else None
        if doc is None:
            return []
        if "verbatim_eb" in doc.data:
            return [self._muted("lands where the real game's door does (a verbatim field keeps its own arrivals)")]
        player = doc.data.get("player") if isinstance(doc.data.get("player"), dict) else {}
        scene = self._scene_positions(tm.name).get(("player", None))
        if isinstance(scene, dict):
            player = {**player, **scene}
        row = next((r for r in (player.get("arrival") or [])
                    if isinstance(r, dict) and str(r.get("entrance")) == str(ent)), None)
        pos = row.get("pos") if row else None
        if isinstance(pos, (list, tuple)) and len(pos) >= 2:
            return [self._muted("lands at ") + self._link(f"goto:obj:{tm.name}:player", f"its arrival {ent}")
                    + self._muted(f" ({_esc(pos[0])}, {_esc(pos[1])})")]
        return [self._muted("lands on ") + self._link(f"goto:obj:{tm.name}:player", "its spawn")
                + self._muted(f" — it has no arrival for entrance {ent}")]

    def _gate_lines(self, e, data=None):
        out = []
        for key, words in (("requires_flag", "shows when flag set"),
                           ("requires_flag_clear", "shows when flag clear")):
            v = e.get(key)
            if v and not self._is_flag_row(data, v):       # one of this field's flags is a LINK instead
                out.append(self._muted(f"{words}: {_esc(v)}"))
        return out

    def _inspect_single(self, key, data, member=None):
        if not data:
            return [self._muted(f"{key}: not set — select it to author")]
        if key == "cutscene":
            # a [[cutscene]] DISPATCH summarizes EVERY scene -- this used to be handed the raw list, hit
            # `.get` on it and degrade the whole card to "could not inspect this node". It also read the
            # singular `actor`, which the #13 v3 redesign REPLACED with the `actors` cast list.
            blocks = forms.all_blocks(data)
            out = []
            if len(blocks) > 1:
                out.append(f"cutscene: {len(blocks)} scenes (this form edits #0)")
            for k, b in enumerate(blocks):
                steps = b.get("steps", []) or []
                cast = b.get("actors") or []
                who = ", ".join(str(a) for a in cast) if cast else "narration"
                head = f"scene #{k}: " if len(blocks) > 1 else "cutscene: "   # 0-based, like validate()
                out.append(f"{head}{len(steps)} step{'' if len(steps) == 1 else 's'}")
                out.append(self._muted(f"cast: {_esc(who)}"))
                gate = b.get("requires_scenario", b.get("requires_flag"))
                if gate is not None:
                    out.append(self._muted(f"plays at: {_esc(gate)}"))
                out.append(self._muted(f"once: {str(b.get('once', True)).lower()}"))
                if steps:
                    out.append(self._muted(f"first: {_esc(forms.step_summary(steps[0]))}"))
            return out
        if key == "player" and isinstance(data, dict):
            return self._player_lines(data, member)
        return [self._muted(f"{_esc(k)}: {_esc(_snip(v))}") for k, v in (data or {}).items()]

    def _player_lines(self, data, member=None):
        """The Player card in words: where the player starts, then one line per arrival row. The
        generic ``key: value`` line printed the arrival list as a Python literal cut off mid-row --
        on the one card whose subject IS those rows."""
        def where(pos, face):
            bits = []
            if isinstance(pos, (list, tuple)) and len(pos) >= 2:
                bits.append(f"at {_esc(pos[0])}, {_esc(pos[1])}")
            if isinstance(face, int) and not isinstance(face, bool):
                bits.append(_esc(self._facing_said(face, frame)))
            return " · ".join(bits)

        out = []
        frame = self._screen_frame(member) if member else None
        spawn = where(data.get("spawn"), data.get("face"))
        if spawn:
            out.append(self._muted(f"spawn: {spawn}"))
        rows = data.get("arrival")
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                out.append(self._muted("arrival: malformed row (not a table)"))
                continue
            said = where(row.get("pos"), row.get("face")) or "no position"
            out.append(self._muted(f"arrival {_esc(row.get('entrance', '?'))}: {said}"))
        shown = {"arrival"} | ({"spawn", "face"} if spawn else set())
        return out + [self._muted(f"{_esc(k)}: {_esc(_snip(v))}") for k, v in data.items() if k not in shown]

    # ---- Tier-3: cheap, EXACT per-node validation (the inline lint signal) ----
    def _name_ok(self, cat, value):
        """Memoized 'is this catalog value valid?', MIRRORING the build's own resolvers so the Inspector and
        Check agree. The catalogs are STATIC, so (cat, value) -> bool never changes in-session and is cached
        forever -- this bounds the resolvers' near-miss difflib cost to once per distinct value (the field
        health badge re-scans every object on each tree click). On any predicate error -> True (don't cry wolf)."""
        key = (cat, value if isinstance(value, (str, int, float)) else repr(value))
        if key in self._name_valid:
            return self._name_valid[key]
        ok = True
        try:
            from .. import archetypes, catalog, items
            if cat == "archetype":                         # build: archetypes.resolve ONLY (a GEO name errors too)
                try:
                    archetypes.resolve(value)
                except ValueError:
                    ok = False
            elif cat == "model":                           # a GEO model NAME (a raw int id passes the build)
                ok = catalog.model(value) is not None
            elif cat == "item":
                try:
                    items.resolve(value)
                except (ValueError, TypeError):
                    ok = False
            elif cat == "prop":                            # build: prop_archetypes (single OR composite)
                from .. import prop_archetypes
                ok = prop_archetypes.is_prop_archetype(value) or prop_archetypes.is_composite(value)
            elif cat == "scene":                           # a BSC_ battle-scene NAME (a raw id passes the build)
                try:
                    catalog.resolve_scene(value)
                except ValueError:
                    ok = False
        except Exception:                                  # noqa: BLE001 -- predicate import/quirk: stay silent
            ok = True
        self._name_valid[key] = ok
        return ok

    def _scene_entity_names(self, member):
        """``(npc names, marker names)`` from the sibling ``<stem>.scene.toml`` (the Blender-owned spatial
        file -- entity lists are SPLIT field/scene by name, so an NPC/marker can be scene-ONLY)."""
        npc, mk, _pos = self._read_scene(member)
        return npc, mk

    def _scene_positions(self, member):
        """``{(section, name): spatial}`` -- the Blender-owned position (npc/marker ``pos``) or zone
        (gateway/event ``zone``) for each named scene entity. The build OVERLAYS these onto the field.toml
        entity (scene wins per-key, :func:`build._merge_entities`), so the editor surfaces them read-only --
        otherwise a Blender-placed entity's Position shows blank in the form even though it IS placed."""
        return self._read_scene(member)[2]

    def _read_scene(self, member):
        """Read + cache the sibling ``<stem>.scene.toml`` -> ``(npc_names, marker_names, {(sec,name): spatial})``.
        Cached by the file's mtime so a Blender re-export is picked up; a missing sibling -> empties (uncached)."""
        path = self.member_paths.get(member)
        if not path:
            return frozenset(), frozenset(), {}
        name = Path(path).name                              # <x>.field.toml -> <x>.scene.toml (build's convention)
        stem = name[:-len(".field.toml")] if name.endswith(".field.toml") else Path(path).stem
        sib = Path(path).parent / f"{stem}.scene.toml"
        try:
            mtime = sib.stat().st_mtime
        except OSError:
            return frozenset(), frozenset(), {}             # no sibling -> don't cache (a later export is seen)
        cached = self._scene_names.get(member)
        if cached and cached[0] == mtime:
            return cached[1], cached[2], cached[3]
        try:
            import tomllib
            sd = tomllib.loads(sib.read_text(encoding="utf-8"))
        except Exception:                                   # noqa: BLE001 -- a malformed scene -> no names
            sd = {}
        npc = frozenset(n.get("name") for n in (sd.get("npc", []) or [])
                        if isinstance(n, dict) and n.get("name"))
        mk = frozenset(n.get("name") for n in (sd.get("marker", []) or [])
                       if isinstance(n, dict) and n.get("name"))
        posmap = {}                                          # the Blender-owned spatial value per named entity
        for sec in ("npc", "gateway", "event", "marker"):
            spatial_key = "zone" if sec in ("gateway", "event") else "pos"
            for n in (sd.get(sec, []) or []):
                if isinstance(n, dict) and n.get("name") and n.get(spatial_key) is not None:
                    posmap[(sec, n["name"])] = n[spatial_key]
        if isinstance(sd.get("player"), dict):               # the scene-owned [player] keys (spawn/face/arrival)
            posmap[("player", None)] = sd["player"]
        if isinstance(sd.get("walkmesh"), dict):             # ...and its floor, which REPLACES the field's
            posmap[("walkmesh", None)] = sd["walkmesh"]      # at build time (build._SCENE_SCALAR)
        self._scene_names[member] = (mtime, npc, mk, posmap)
        return npc, mk, posmap

    def _field_entity_names(self, member):
        """``{'npc': set, 'marker': set}`` of entity NAMES for a field, MERGED from its live field.toml
        (doc.data) AND its sibling scene.toml -- so a choice/cutscene reference to a scene-placed NPC/marker
        isn't falsely flagged (the false positive that got these checks dropped in Tier-3)."""
        doc = self._safe_doc(member)
        data = doc.data if doc else {}
        s_npc, s_mk = self._scene_entity_names(member)

        def field(sec):
            return {n.get("name") for n in (data.get(sec, []) or []) if isinstance(n, dict) and n.get("name")}
        return {"npc": field("npc") | s_npc, "marker": field("marker") | s_mk}

    def _undefined_spatial(self, member, section):
        """Names placed in the sibling scene.toml (Blender) for ``section`` (npc|marker) with NO matching
        ``[[section]]`` definition in the field.toml -- they build with a DEFAULT (a bare NPC clones the
        player model, e.g. Zidane). The tree surfaces them so you author the model/dialogue HERE, joined by
        name. Sorted; empty when there's no sibling scene.toml or every scene entity is already defined."""
        s_npc, s_mk = self._scene_entity_names(member)
        scene = s_npc if section == "npc" else (s_mk if section == "marker" else frozenset())
        if not scene:
            return []
        doc = self._safe_doc(member)
        data = doc.data if doc else {}
        defined = {e.get("name") for e in (data.get(section, []) or [])
                   if isinstance(e, dict) and e.get("name")}
        return sorted(scene - defined)

    def _node_problems(self, kind, obj, member):
        """Per-node problems computed DIRECTLY from the kit's pure predicates, MIRRORING what the build
        actually accepts (so the Inspector never contradicts Check): an unknown archetype/preset (or, when
        no archetype, an unknown GEO model NAME -- a raw model id passes); an unknown give/remove item; an
        UNRESOLVABLE battle scene name (a raw id AND a known BSC_ name both pass -- the build resolves names
        via build.resolve_encounter_scenes); a set_flag into a reserved gEventGlobal bit;
        and a choice/cutscene reference to an NPC/marker that exists in NEITHER the field.toml NOR the
        sibling scene.toml; and a solid row (or the player's spawn / arrival) standing too close to
        another -- Check's own rule, :mod:`ff9mapkit.crowding`, which the room map draws too. The rest of
        the geometric/structural lint (off-walkmesh, seams, dialogue overflow) stays with Check. Never
        raises. Returns colored ⚠ lines."""
        # a maybe-plural single (the [[cutscene]] dispatch) arrives as a LIST -- bailing here is how a
        # whole dispatch went un-linted and the health badge scored 0.
        if not isinstance(obj, dict) and not (kind == "cutscene" and isinstance(obj, list)):
            return []
        out = []
        warn = lambda msg: out.append(f'<span style="color:{self.pal["warn"]};">⚠ {_esc(msg)}</span>')  # noqa: E731
        try:
            for line in self._crowd_lines(kind, obj, member):    # too close to another row (Check's rule)
                warn(line)
            if kind == "npc":
                arch = obj.get("archetype") or obj.get("preset")
                if arch is not None and not isinstance(arch, bool):
                    if not self._name_ok("archetype", arch):
                        warn(f"unknown archetype '{arch}'")
                else:                                      # model is used ONLY when there's no archetype/preset
                    mid = obj.get("model")
                    if isinstance(mid, str) and mid.strip() and not mid.strip().isdigit() \
                            and not self._name_ok("model", mid):    # a raw int id passes (the build accepts it)
                        warn(f"unknown model '{mid}'")
            elif kind == "event":
                from ..content import event as _ev
                for fld in ("give_item", "remove_item"):
                    if fld not in obj:
                        continue
                    try:                                   # Check's own shape reader: a bare value is refused
                        it = _ev.item_pair(obj[fld])[0]    # there, so it must not read here as a valid item
                    except ValueError as e:
                        warn(f"{fld} {e}")
                        continue
                    if not self._name_ok("item", it):
                        warn(f"unknown item '{it}'")
                sf = obj.get("set_flag")
                if isinstance(sf, (list, tuple)) and sf:
                    f0 = sf[0]
                    if (isinstance(f0, int) and not isinstance(f0, bool)) or (isinstance(f0, str) and f0.isdigit()):
                        from .. import flags
                        if flags.is_reserved(int(f0)):
                            warn(f"set_flag writes a reserved bit ({f0})")
            elif kind == "prop":                           # mirror the prop builder's own reads
                has_arch, has_model = obj.get("prop") is not None, obj.get("model") is not None
                if not has_arch and not has_model:
                    warn("a prop needs a prop archetype or a model")
                elif has_arch and has_model:
                    warn("prop AND model are both set — the archetype wins and model is ignored")
                if has_arch and not self._name_ok("prop", obj["prop"]):
                    warn(f"unknown prop archetype '{obj['prop']}'")
                if not has_arch and has_model:
                    mid = obj["model"]
                    if isinstance(mid, str) and mid.strip() and not mid.strip().isdigit() \
                            and not self._name_ok("model", mid):    # a raw int id passes (the build accepts it)
                        warn(f"unknown model '{mid}'")
                if len(obj.get("pos", []) or []) < 2 and not obj.get("attach_to"):
                    warn("a prop needs a pos = [x, z] (or an attach_to NPC)")
            elif kind == "chest":                          # mirror build.validate's [[chest]] checks
                has_item, has_gil = obj.get("item") is not None, obj.get("gil") is not None
                if has_item == has_gil:
                    warn("a chest needs exactly one of item or gil")
                if has_item:
                    it = obj["item"][0] if isinstance(obj["item"], (list, tuple)) and obj["item"] else obj["item"]
                    if not self._name_ok("item", it):
                        warn(f"unknown item '{it}'")
                if len(obj.get("pos", []) or []) < 2:
                    warn("a chest needs a pos = [x, z]")
                if "model" in obj:                          # the F0..F3 variant (or a raw TBX id) must be known
                    from ..content import chest as _chest
                    try:
                        _chest.resolve_chest_variant(obj["model"])
                    except ValueError:
                        warn(f"unknown chest model '{obj['model']}' (use F0..F3 or 75/91/701/702)")
                fl = obj.get("flag")                        # the opened-flag is REQUIRED + must be safe-band
                if fl is None or (isinstance(fl, str) and not fl.strip()):
                    warn("a chest needs a flag (a [[flag]] name or safe-band index) for its opened state")
                elif (isinstance(fl, int) and not isinstance(fl, bool)) or (isinstance(fl, str) and fl.strip().lstrip("-").isdigit()):
                    from .. import flags
                    if not (flags.FIRST_SAFE_FLAG <= int(fl) < flags.CHOICE_SCRATCH_FLOOR):
                        warn(f"chest flag {fl} is outside the safe band [{flags.FIRST_SAFE_FLAG}, "
                             f"{flags.SAFE_CUSTOM_END}) -- use a name or a safe index")
                    elif flags.is_reserved(int(fl)):         # in the band, but a region the kit keeps
                        _r = flags.bit_region(int(fl))       # (build.validate refuses the same number)
                        warn(f"chest flag {fl} is inside '{_r.name}' ({_r.lo}-{_r.hi}), which the kit "
                             f"keeps for itself -- pick a free index below {flags.KIT_STANDING_FLOOR}")
            elif kind == "flag":                           # mirror collect_flag_defs: the index must be in-band
                from .. import flags
                idx = obj.get("index")
                if isinstance(idx, (int, str)) and str(idx).lstrip("-").isdigit():
                    n = int(idx)
                    if not (flags.FIRST_SAFE_FLAG <= n < flags.CHOICE_SCRATCH_FLOOR):
                        warn(f"flag index {n} is outside the safe custom band "
                             f"[{flags.FIRST_SAFE_FLAG}, {flags.SAFE_CUSTOM_END})")
                    elif flags.is_reserved(n):               # in the band, but a region the kit keeps
                        _r = flags.bit_region(n)             # (collect_flag_defs refuses it at the build)
                        warn(f"flag index {n} is inside '{_r.name}' ({_r.lo}-{_r.hi}), which the kit "
                             f"keeps for itself -- pick a free index below {flags.KIT_STANDING_FLOOR}")
            elif kind == "surface":                        # the build's own judges, through Place's one
                from .placedoc import surface_row_problems   # owner of a row's words (its canvas says
                doc = self._safe_doc(member)                 # the same)
                for msg in surface_row_problems(doc.data if doc else {}, obj):
                    warn(msg)
            elif kind == "encounter":
                # the build resolves a BSC_ NAME as well as an id (build.resolve_encounter_scenes), so only
                # an UNRESOLVABLE name is a problem -- warning on every name would contradict Check, which
                # this predicate exists to mirror. Both keys, since the pool resolves slot by slot.
                for _lbl, _v in ([("battle scene", obj.get("scene"))]
                                 + [(f"battle scene pool slot {_i}", _s)
                                    for _i, _s in enumerate(obj.get("scenes") or [])]):
                    if _v is None:
                        continue
                    if isinstance(_v, bool) or not isinstance(_v, (int, str)):
                        warn(f"{_lbl} must be a numeric id or a BSC_ name (got '{_v}')")
                    elif not self._name_ok("scene", _v):
                        warn(f"unknown {_lbl} '{_v}'")
            elif kind == "music":                          # mirror content.music.mint_field_theme's precedence
                f = obj.get("file")
                if f and obj.get("song") is not None:      # both set -> the build silently ignores file
                    warn("both song and file are set — song wins and the custom track is IGNORED "
                         "(clear the song id to mint the file)")
                elif isinstance(f, str) and f.strip():
                    base = self.member_paths.get(member)
                    if base is not None and not (Path(f).is_absolute() and Path(f).exists()) \
                            and not (base.parent / f).exists():
                        warn(f"[music] file not found beside the field.toml: {f}")
            elif kind == "choice":
                ref = obj.get("npc")                       # talk-triggered: must name an existing NPC
                if isinstance(ref, str) and ref.strip() and ref not in self._field_entity_names(member)["npc"]:
                    warn(f"no NPC named '{ref}' in this field")
            elif kind == "cutscene":
                seen = self._field_entity_names(member)
                # a movement target resolves against markers + NPCs + player/spawn (build's _resolve_point
                # registry; a leading @ is optional, a [x, z] list / "x, z" coords pass). Applies to a single
                # walk/teleport target AND every string waypoint of a path route (build.py:1097-1111).
                targets = seen["marker"] | seen["npc"] | {"player", "spawn"}

                def bad_target(tgt):
                    if not (isinstance(tgt, str) and tgt.strip()) or _coord_like(tgt):
                        return False                   # a coord [x,z] / "x, z" or a non-string passes
                    nm = tgt.strip()
                    return (nm[1:] if nm.startswith("@") else nm) not in targets

                # EVERY scene of a [[cutscene]] dispatch, not just the one the form edits -- this used to
                # return [] for a list, so a whole dispatch was un-linted and the health badge scored 0.
                blocks = forms.all_blocks(obj)
                for k, b in enumerate(blocks):
                    tag = f"scene #{k} " if len(blocks) > 1 else ""      # 0-based, like validate()
                    if "actor" in b:                   # the #13 v3 redesign replaced the singular key;
                        warn(f"{tag}`actor` was replaced by `actors` (a list -- the cast). "   # validate()
                             f"Write actors = [\"<npc name>\"].")            # reports this too (build.py)
                    cast = b.get("actors")             # build: a cast name must be a defined [[npc]] or
                    if isinstance(cast, list):         # "player" (build.py:6733) -- the #13 v3 `actors` list
                        for a in cast:
                            if isinstance(a, str) and a.strip() and a != "player" \
                                    and a not in seen["npc"]:
                                warn(f"{tag}cast member '{a}' isn't an NPC in this field")
                    for j, st in enumerate(b.get("steps", []) or []):
                        if not isinstance(st, dict):
                            continue
                        # the build addresses steps positionally and 0-based (build.py:6744)
                        at = f"{tag}step {j} "
                        for skey in ("walk", "teleport"):   # a single movement target
                            if bad_target(st.get(skey)):
                                warn(f"{at}{skey} target '{st[skey]}' isn't a marker/NPC in this field")
                        if isinstance(st.get("path"), list):   # a route: every string waypoint resolves too
                            for elem in st["path"]:
                                if bad_target(elem):
                                    warn(f"{at}path waypoint '{elem}' isn't a marker/NPC in this field")
                        actor = st.get("actor")        # a step's actor must be in THIS scene's cast
                        if isinstance(actor, str) and actor.strip() and actor != "player" \
                                and isinstance(cast, list) and cast and actor not in cast:
                            warn(f"{at}actor '{actor}' isn't in this scene's cast")
        except Exception:                              # noqa: BLE001 -- a predicate quirk must never break inspect
            return out
        return out

    def _crowds(self, member) -> list:
        """The field's rows standing too close -- :func:`ff9mapkit.crowding.crowded` over the open buffer
        with the Blender scene's positions laid on it, the same pairs Check reports. ``[]`` on any error:
        a card or a map never breaks over it."""
        doc = self._safe_doc(member) if member else None
        if doc is None:
            return []
        try:
            from .. import crowding
            return crowding.crowded(doc.data, self._scene_positions(member), self._member_dir(member))
        except Exception:                              # noqa: BLE001
            return []

    def _member_dir(self, member):
        """The folder of ``member``'s field file -- where its carried objects' scripts sit -- or None."""
        path = self.member_paths.get(member) if member else None
        return Path(path).parent if path else None

    def _project_root(self, member):
        """The open CAMPAIGN's folder when ``member`` is one of its fields, else None. Each member sits in
        a subfolder of it, so a file the members share (a song in the campaign's own music folder) is
        outside the member's folder but inside the project: a file Browse writes it as ``../...``
        relative to the member's toml (``forms.file_ref``), which moves with the campaign, instead of an
        absolute path that names the Windows user and breaks on the first move."""
        if self.plan is None or self.campaign_path is None or member not in self.member_paths:
            return None
        return Path(self.campaign_path).parent

    def _crowd_lines(self, kind, obj, member) -> list:
        """One line per pair a row is part of -- an NPC, prop or chest, or the player's card (its spawn
        and its arrivals). The row is matched by IDENTITY: ``obj`` is the buffer's own dict, as the
        crowding rule holds it."""
        if kind not in ("npc", "prop", "chest", "player") or not isinstance(obj, dict):
            return []
        from .. import crowding
        mine = [obj]
        if kind == "player":
            mine += [r for r in (obj.get("arrival") or []) if isinstance(r, dict)]
        out = []
        for c in self._crowds(member):
            for row in mine:
                other = c.other(row)
                if other is None:
                    continue
                said = crowding.row_words(c, other)
                if kind == "player":                   # one card holds several placements: say which
                    own = c.a if c.a.row is row else c.b
                    said = f"{own.label[:1].upper()}{own.label[1:]} is {said}"
                out.append(said)
                break
        return out

    def _count_node_problems(self, member):
        """How many rows of a field have a per-node problem (:meth:`_problem_rows` names them)."""
        return len(self._problem_rows(member))

    def _resolve_dest(self, to):
        """A gateway's destination id -> (display html, broken?). A campaign member -> a clickable name; a
        real FF9 field -> its (shortened) FBG folder; otherwise it's dangling (⚠). Coerces ``to`` to an int
        once so the member / real-field / dangling branches agree (a hand-edited toml may hold a string)."""
        raw = to
        try:
            to = int(to)
        except (TypeError, ValueError):
            to = None
        if to is None:                                 # unset, or a non-numeric value -> dangling (escaped)
            return (self._muted("(unset)") if raw is None else f"field {_esc(raw)}", raw is not None)
        if self.plan is not None:
            m = next((mm for mm in self.plan.members if mm.new_id == to), None)
            if m:
                return (self._goto_link(m.name) + " " + self._muted(f"(field {to})"), False)
        folder = self._real_field_name(to)
        if folder:
            return (f"{_esc(_snip(folder, 28))} " + self._muted(f"(real field {to})"), False)
        return (f"field {to}", True)

    @staticmethod
    def _real_field_name(fid):
        try:
            from .. import extract
            return extract.ID_TO_FBG.get(int(fid))
        except Exception:                              # noqa: BLE001
            return None

    def _select_member(self, name):
        mi = getattr(self, "_member_items", {}).get(name)
        if mi is not None:
            self.tree.setCurrentItem(mi)
            self.tree.scrollToItem(mi)

    def _on_crumb(self, crumb):
        if crumb.level == bc.FIELD and self.manifest is None:    # a campaign-mode field crumb -> select the member
            self._select_member(crumb.key)
        elif crumb.level in (bc.JOURNEY, bc.CAMPAIGN, bc.HUB) or crumb.level == bc.FIELD:
            # select the matching root row
            root = self.tree.topLevelItem(0)
            target = crumb.key
            stack = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
            while stack:
                it = stack.pop()
                p = self._payload(it)
                if p and p[2] == target:
                    self.tree.setCurrentItem(it)
                    return
                stack += [it.child(i) for i in range(it.childCount())]

    # ---- check (in-process) + lint (QProcess) ----
    def on_check(self):
        if self.manifest is not None and self.plan is None:   # journey mode -> lint the manifest
            self._lint_journey()
            return
        self._carry = []
        if not self._ensure_saved():               # validate the CURRENT edits, not stale on-disk bytes
            return
        carried = self._take_carry()               # a rename that fold followed, kept above the lint's rows
        if self.plan is None:
            if self._loose:
                self._check_loose(carried)
            return
        try:
            errs, warns = C.lint_campaign(self.plan, self.campaign_path.parent)
        except Exception as e:                     # noqa: BLE001
            errs, warns = [f"lint failed: {e}"], []
        v = fb.classify(errs, warns, subject=f"Campaign lint ({self.plan.name})",
                        clean_headline=f"{self.plan.name} — no problems")
        self._show_problems(v, carried + fb.problems(errs, warns))
        first = next((n.name for n in C.campaign_graph(self.plan).nodes
                      if not n.reachable or n.needs_export), None)
        if first:
            self._select_member(first)

    def _check_loose(self, carried=()):
        """Validate + lint the open standalone field (no campaign), via the same build-layer checks the
        tkinter editor uses. ``carried``: rows the fold before this check reported (see _take_carry)."""
        from ..build import FieldProject, lint_logic, validate
        try:
            p = FieldProject.load(self.member_paths[self._loose])
            errs, warns = validate(p), lint_logic(p)
        except Exception as e:                     # noqa: BLE001
            errs, warns = [f"check failed: {e}"], []
        v = fb.classify(errs, warns, subject=f"Check {self._loose}",
                        clean_headline=f"{self._loose} — no problems")
        self._show_problems(v, list(carried) + fb.problems(errs, warns))

    def _show_problems(self, verdict, problems):
        kept = list(getattr(self, "_kept_notes", None) or [])
        if verdict.level != fb.RUNNING and not getattr(self, "_notes_held", 0):
            # SETTLED: this report is the last word of whatever wrote. A RUNNING report (a job starting) is
            # replaced by its own verdict, and a report made inside a save (_notes_held) by the save's own
            # summary -- each shows the notes and leaves them for the report that stays on screen
            self._kept_notes = []
        if kept:
            # a field.toml write just moved its comments into a .bak (_save_member). Every save path reports
            # through here after it writes, each with its own verdict and rows, so the note joins THAT
            # report -- said by whichever path wrote -- instead of each of six callers remembering it
            said = {p.message for p in problems}
            problems = list(problems) + [fb.Problem(fb.WARN, n) for n in kept if n not in said]
            if verdict.level == fb.OK:             # a report carrying a warning row does not read as clean
                verdict = fb.Verdict(fb.WARN, verdict.headline, verdict.next_action)
        glyph = {fb.OK: "✓", fb.WARN: "⚠", fb.ERROR: "✕", fb.RUNNING: "…"}.get(verdict.level, "")
        # The banner shows the verdict's own next_action when it has one. When it does NOT, fall back to
        # the humanised first error -- feedback.py carries hand-written plain-language rules producing a
        # (friendly, next_step) pair, and every one of them was reachable ONLY by hovering a Problems row.
        # Nobody hovers a log row to find out what to do. This is the cheapest legibility win in the app:
        # the advice already exists, written, and was posted somewhere nobody looks.
        nxt = verdict.next_action
        if not nxt:
            first_err = next((p for p in problems if p.severity == fb.ERROR), None)
            help_ = fb.humanize(first_err.message) if first_err else None
            if help_:
                nxt = help_[1]
        tail = f"   —   {nxt}" if nxt else ""
        self.banner.setText(f"  {glyph}  {verdict.headline}{tail}")
        self.banner.setProperty("state",             # the QLabel[role=banner][state] stripe colour
                                {fb.OK: "ok", fb.WARN: "warn", fb.ERROR: "error", fb.RUNNING: "running"}
                                .get(verdict.level, "running"))
        repolish(self.banner)
        self.banner.setVisible(True)
        self.problems.clear()
        for p in problems:
            err = p.severity == fb.ERROR
            if p.severity == fb.OK:
                # A NOTE: something the app DID on the author's behalf (a rename that took other rows
                # along), not something wrong. It is a row and not a longer banner because the banner
                # is one line tall in a console of the default height -- a result written there past
                # the first few words was cut off, and this one is the only notice of a change the
                # author did not type. Its own shape (a ringed tick) in the quiet ink. No tooltip: the
                # row wraps (widgets.wrap_rows), so the whole sentence is already on screen.
                it = QListWidgetItem(icons.icon("alert-ok", self.pal["muted"], 16), p.message)
                self.problems.addItem(it)
                continue
            # severity by a distinct-SHAPE icon (circle-x vs triangle-!) tinted the status hue -- NOT by
            # colouring the message text (which would fail 4.5:1 text contrast on some themes). WCAG 1.4.1.
            it = QListWidgetItem(icons.icon("alert-error" if err else "alert-warn",
                                            self.pal["error"] if err else self.pal["warn"], 16), p.message)
            help_ = fb.humanize(p.message)             # plain-language layer: enrich (never replace) the raw row
            if help_:
                friendly, step = help_
                it.setToolTip(f"{friendly}\n\n→ {step}")           # hover the row for the plain explanation
                it.setStatusTip(f"{friendly}   →   {step}")        # + the status bar as you arrow through
            self.problems.addItem(it)
        self._raise_console()

    def _set_busy(self, on):
        """Toggle the console 'Working…' loading state (shown while a subprocess job runs). The text label
        always shows (with an elapsed clock + stall note); the animated indeterminate bar shows only when
        motion is on (reduced-motion-safe). The Stop button + clock are fenced OFF whenever no job runs."""
        if getattr(self, "_busy_label", None) is None:
            return
        on = bool(on)
        self._busy = on
        self._busy_label.setVisible(on)
        self._busy_bar.setVisible(on and anim.enabled())
        self._stop_btn.setVisible(on)
        if on:
            self._elapsed.start()
            self._last_output_ms = 0
            self._busy_label.setText("Working…")
            self._job_timer.start()
        else:
            self._job_timer.stop()
        self._sync_console_btn()                        # mirror the running state to the collapsed toggle
        self._refresh_deploy_btn()                      # ... and to the always-visible crumb Deploy button

    def _tick_job(self):
        """Once a second while a job runs: refresh the elapsed clock and, after a stdout silence, say so.
        Text only (reduced-motion-safe). Only ever active between _set_busy(True) and (False)."""
        if not self._busy or getattr(self, "_busy_label", None) is None:
            return
        ms = self._elapsed.elapsed()
        secs = ms // 1000
        label = f"Working… {secs // 60}:{secs % 60:02d}"
        silence = (ms - self._last_output_ms) // 1000
        if silence >= 20:                               # a slow bundle read reads identically to a hang --
            label += f" · no output for {silence}s (still running)"   # say it is alive rather than frozen
        self._busy_label.setText(label)
        self._sync_console_btn()

    def _stop_job(self):
        """Kill the running subprocess. _proc_done then posts the normal ERROR verdict with 'Stopped.'."""
        p = getattr(self, "proc", None)
        if p is not None and p.state() != QProcess.ProcessState.NotRunning:
            self._stopped = True
            p.kill()                                    # -> finished(non-zero) -> _proc_done

    @staticmethod
    def _is_deploy_job(subject) -> bool:
        """Does this job WRITE a deploy into the game? Read from its subject, minus the subjects that only
        mention one: a revert ("Revert campaign deploy") undoes a deploy, and a dry-run writes nothing --
        either one used to set the just-deployed spine, the drift baseline and the game raise."""
        s = str(subject).lower()
        if s.startswith(("revert", "undo")) or "dry-run" in s:
            return False
        return "deploy" in s or "install to game" in s

    def run_job(self, argv, *, cwd=None, subject="Job", ok_headline=None, ok_next="",
                fail_hint="See the Output panel.", on_finished=None, field_id=None, deploy=None):
        """Run ONE streaming subprocess job (lint / build / deploy / import): stream its stdout into the
        Output panel, then post a returncode verdict to Problems. ``argv[0]`` is the program. Returns
        ``False`` (and starts nothing) if a job is already running, else ``True``; ``on_finished(code)``
        fires after the verdict. The shell owns the single QProcess + the console plumbing -- the Build /
        Import docs only build the argv (the Qt analogue of the tkinter apps' thread+queue)."""
        if getattr(self, "proc", None) and self.proc.state() != QProcess.ProcessState.NotRunning:
            running = (getattr(self, "_job", None) or ("A job",))[0]
            self.statusBar().showMessage(f"{running} is still running -- wait for it (or Stop it), "
                                         f"then try {subject} again.", 8000)
            return False                            # a refused start used to say nothing at all
        self._stopped = False                           # fresh job -> not a Stop until the button says so
        self._job_is_deploy = self._is_deploy_job(subject) if deploy is None else bool(deploy)
        self._job_tail = ""                             # a line the pipe split mid-way, until its newline
        self._job = (subject, ok_headline, ok_next, fail_hint, on_finished, field_id)
        self._job_out = []                              # THIS job's stdout, verbatim -> post-hoc failure anchor
        # No clear(). The header is a SEPARATOR, and a separator with nothing above it separates nothing --
        # wiping the console on every job meant the log only ever held one job and the timestamp was
        # decoration. It accumulates now, capped by setMaximumBlockCount (see _build_console), and the
        # Clear button still exists for when you actually want it.
        # A deploy's project state is captured HERE, at launch, from disk -- see _capture_deploy_snapshot
        # for why on-success would be wrong. Same subject test _proc_done's success branch uses.
        self._job_deploy = None
        if self._job_is_deploy:
            self._capture_deploy_snapshot()
            # WHERE it goes is read NOW, at launch: a project opened mid-run moves the Build tab, and the
            # finish used to read the moved tab -- a wrong Copy-warp, an Undo that reverts another field.
            bd = getattr(self, "build_deploy", None)
            self._job_deploy = {"target": self._deploy_target(),
                                "dest": bd.deploy_dest_key() if bd is not None else None}
        stamp = time.strftime("%H:%M:%S")
        head = f"[{stamp}] {subject}"
        # ...and THAT accumulation is what the Jobs menu indexes. Recorded here, at the one site that writes a
        # head line, so the index cannot drift from the document: same string, same moment. The head TEXT is
        # the locator (never a block number -- the 5000-block cap shifts those; see logfind's docstring).
        self._job_row = {"head": head, "time": stamp, "subject": subject, "code": None, "stopped": False}
        self._job_index = (getattr(self, "_job_index", []) + [self._job_row])[-200:]
        self._log(head, "head")
        self._log(f"$ {' '.join(str(a) for a in argv[1:])}", "echo")
        # The save just before this job moved comments into a .bak: the notes are THIS job's now, taken off the
        # window-wide queue as it starts -- said in its Output and its RUNNING report, and handed back for its
        # own verdict (_proc_done). Left on the queue, a report made while the job ran took them, and the
        # deploy's verdict said nothing of the .bak.
        notes, self._kept_notes = list(getattr(self, "_kept_notes", None) or []), []
        self._job_notes = notes
        for note in notes:
            self._log(f"Note: {note}", "body")
        self._show_problems(fb.Verdict(fb.RUNNING, f"{subject}…"), [fb.Problem(fb.WARN, n) for n in notes])
        self._raise_console()
        self._set_busy(True)                            # loading state: 'Working…' until _proc_done clears it
        self.act_lint_cli.setEnabled(False)
        prev = getattr(self, "proc", None)
        self.proc = QProcess(self)
        if prev is not None:
            # The previous job's QProcess is parented to the window, so rebinding the attribute does not
            # free it: every job used to leave one behind for the life of the session. It is finished (the
            # guard above) and _proc_done already flushed it (_flush_job_output reads self.proc, which is
            # why only a proc that is NO LONGER the current one is released, and only here, once the new
            # one has taken its place). Signals blocked: nothing it could still say may reach the handlers,
            # which all read self.proc. deleteLater, not delete: this may run inside its own finished()
            # chain (an on_finished that starts the next job).
            prev.blockSignals(True)
            prev.deleteLater()
        # The child writes UTF-8 because _drain_proc reads UTF-8. Left to the locale (cp1252 on a Western
        # Windows), any arrow / CJK / non-Latin path in a report raised UnicodeEncodeError AFTER the work was
        # done, and a finished job read as "failed" (E10). PYTHONIOENCODING touches only the std streams.
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        env.insert("PYTHONUNBUFFERED", "1")             # lines as they happen, not 8 KB bursts (stall note, order)
        self.proc.setProcessEnvironment(env)
        self._job_dec = codecs.getincrementaldecoder("utf-8")("replace")   # a read may end mid-character
        self.proc.setProgram(str(argv[0]))
        self.proc.setArguments([str(a) for a in argv[1:]])
        self.proc.setWorkingDirectory(str(cwd or KIT))
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._drain_proc)
        self.proc.finished.connect(self._proc_done)
        # A program that cannot START (argv[0] missing, not executable, a vanished interpreter) emits ONLY
        # errorOccurred(FailedToStart) -- never finished. Unheard, the job never ended: 'Working…', Stop and
        # every tab's busy state stayed up until a restart, and on_finished never fired.
        self.proc.errorOccurred.connect(self._proc_error)
        self.proc.start()
        return True

    def _proc_error(self, err):
        """End a job whose program could not start, the way any failed job ends (exit -1), naming why.
        Every other QProcess error -- a crash, the Stop kill -- is followed by finished(), which
        _proc_done handles; answering those here too would end the job twice."""
        if err != QProcess.ProcessError.FailedToStart:
            return
        p = self.proc
        why = f"Could not start {p.program()} — {p.errorString()}"
        self._log(why, "body")
        subject, ok_headline, ok_next, _hint, on_finished, field_id = self._job
        self._job = (subject, ok_headline, ok_next, why, on_finished, field_id)
        self._proc_done(-1, QProcess.ExitStatus.CrashExit)

    def _world_teleport(self, x, z):
        """The World tab's "Teleport game here": dev checkout only (tools/world_teleport.py drives the test
        harness, which the shipped package never imports) -- the Build tab's deploy_field.py precedent."""
        if not self.run_job([sys.executable, str(WORLD_TELEPORT), f"{x:.2f}", f"{z:.2f}"], cwd=REPO,
                            subject=f"Teleport the game to x {x:.2f}, z {z:.2f}",
                            ok_headline="Teleported — the party stands at the picked point",
                            fail_hint="The game must be running and on the world map; see the Output panel."):
            self.statusBar().showMessage("Another job is running — teleport after it finishes.", 4000)

    def _world_reload(self, x, z, flag=None, world=None):
        """The forest card's "Show in game" after a Promote: the running game re-reads the world map's files where it
        stands (the ~ menu's in-place world reload, memoria-patch s170; rung C27 retired the bench-6603 round trip) and the
        party lands at the edit. ``flag`` = ``(bit, on)``: the story card's Show before / Show after sets or clears that
        story flag in the running game first (rung C28). Dev checkout only, like the teleport."""
        argv = [sys.executable, str(WORLD_RELOAD), f"{x:.2f}", f"{z:.2f}"]
        if world is not None:                       # a blank world's edit (rung C31): only in that world
            argv += ["--world", str(int(world))]
        story = ""
        if flag is not None:
            argv += ["--flag", str(int(flag[0])), "1" if flag[1] else "0"]
            story = f" with story flag {int(flag[0])} {'set' if flag[1] else 'cleared'}"
        if not self.run_job(argv, cwd=REPO,
                            subject=f"Reload the world in the game{story}, then go to x {x:.2f}, z {z:.2f}",
                            ok_headline="The game re-read the world map — the party stands at the edit",
                            fail_hint="The game must be running, on the world map, on foot; see the Output panel."):
            self.statusBar().showMessage("Another job is running — show it in game after it finishes.", 4000)

    def run_cli_lint(self):
        if self.campaign_path is None:
            return
        self.run_job([sys.executable, "-m", "ff9mapkit", "lint-campaign", str(self.campaign_path)],
                     cwd=KIT, subject="Lint (CLI)", ok_headline="Lint (CLI) — done")

    def _paint_template_target(self):
        """The member the Editor context is aimed at — the tree's selected field, else the
        mounted form's member, else the loose field — IF its field.toml carries a ``[camera]``
        (`paint-template`'s own gate: without one the verb refuses, so no row is offered).
        ``None`` gates the Ctrl-K row off entirely."""
        fa = self._ancestor_field(self.tree.currentItem())
        member = ((self._payload(fa)[2] if fa is not None else None)
                  or (self._save_ctx or {}).get("member") or self._loose)
        if not member or member not in (getattr(self, "member_paths", None) or {}):
            return None
        try:
            if not (self._doc(member).data.get("camera") or {}):
                return None
        except Exception:                          # noqa: BLE001 -- an unloadable member has no row
            return None
        return member

    def _paint_template_member(self, member):
        """Run ``paint-template`` on one open member — the 'how do I paint art for this room'
        answer, surfaced (the verb had zero Workspace call sites; the owner had to ask). It
        projects the field's solved camera + walkmesh + every content marker onto per-layer
        trace-over PNGs with a legend, next to the field.toml."""
        path = (getattr(self, "member_paths", None) or {}).get(member)
        if path is None:
            return
        out_dir = Path(path).parent
        self.run_job(
            [sys.executable, "-m", "ff9mapkit", "paint-template", str(path)],
            cwd=KIT, subject=f"Paint template — {member}",
            ok_headline=f"{member} — paint templates → {out_dir}",
            ok_next=("Open the paint_template.*.png files as trace-over layers "
                     "(paint_template.import.jsx loads them all in Photoshop; "
                     "paint_template.legend.json names each marker and how tall to paint it). "
                     "Paint over them, then save your art under the field's own art files "
                     "(a composed room's art/back.png + art/floor.png — same size, same "
                     "filenames — survives recompose)."),
            fail_hint="See the Output panel — paint-template names what it refused on.")

    def _log(self, text, kind="body"):
        """Append to the console in one of four REGISTERS, keyed on PROVENANCE.

        A build log is a flat grey wall in which a traceback and forty lines of `wrote ...` are the
        identical ink. These four tiers are not sniffed -- three of them are things the GUI writes ITSELF
        and therefore knows with certainty (the job header, the command echo, the process's own stdout),
        and the fourth keys on the interpreter's fixed traceback anchor.

        THE REGISTER IS WEIGHT, NOT A THIRD GREY, and that is forced rather than chosen: `text`, `log_fg`
        and `muted` were each authored per-palette from their own scheme's canon with no relationship to
        one another, so they are not a ladder. Measured: dracula's `text` and `log_fg` are BYTE-IDENTICAL
        (#f8f8f2), and both Solarizeds have the order INVERTED (muted is brighter than log_fg). A tonal
        register would silently collapse in three of eight palettes. Weight costs zero contrast headroom,
        which is exactly why it survives in the palettes that have none.

        600, not 550. The cut list is PER-FAMILY and the console is not the app's face: on Cascadia Code
        550 is a real SemiBold, but on CONSOLAS -- the clean-Windows fallback, which ships Regular+Bold
        only -- 550 renders byte-identical to 400 and 600 is the first weight that reaches Bold. A weight
        that works in one family is a no-op in another.

        QTextCursor + setCharFormat, NEVER appendHtml: appendHtml switches the document to rich text, and
        every subsequent line of raw stdout containing a `<` would be eaten as markup.
        """
        fmt = QTextCharFormat()
        pal = self.pal
        if kind == "head":
            fmt.setForeground(QColor(pal["text"]))
            fmt.setFontWeight(600)
        elif kind == "echo":
            fmt.setForeground(QColor(pal["log_fg"]))
            fmt.setFontWeight(600)
        elif kind == "trace":
            fmt.setForeground(QColor(derive(dict(pal))["error_text"]))
        else:
            fmt.setForeground(QColor(pal["log_fg"]))
        cur = self.output.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        cur.setCharFormat(fmt)
        cur.insertText(("" if self.output.document().isEmpty() else "\n") + text)
        self.output.setTextCursor(cur)
        self.output.ensureCursorVisible()

    def _drain_proc(self):
        raw = self._job_dec.decode(bytes(self.proc.readAllStandardOutput()))
        self._job_out.append(raw)                        # accumulate VERBATIM (unrstripped) so a chunk boundary
        if raw:                                          # mid-line doesn't corrupt the joined anchor scan
            self._last_output_ms = self._elapsed.elapsed()   # reset the stall clock: real output arrived
        # Log WHOLE lines only. A pipe read ends wherever it ends; logging each read as a line split a line
        # in two (and coloured a traceback by halves). The tail waits for its newline -- or the job's end.
        buf = getattr(self, "_job_tail", "") + raw
        done, nl, tail = buf.rpartition("\n")
        if not nl:
            done, tail = None, buf                       # no line ended in this read: nothing to log yet
        if len(tail) > 4096:                             # a newline-less stream (a progress bar): show it anyway
            done, tail = buf, ""
        self._job_tail = tail
        # None, never "": to the per-line trace rule an empty string is a BLANK LINE, and a blank line closes a
        # traceback -- so a read that only extended the tail (a frame's indent, written apart from its text, as
        # 3.11/3.12 do) took the error ink off every line of the traceback after it. "" with a newline IS one.
        if done is not None:
            self._log_job_text(done)

    def _log_job_text(self, text):
        """Log whole lines of the job's output, each line in its OWN register.

        The trace ink used to be decided per CHUNK -- one pipe read, whatever lines it held -- so a read that
        carried the traceback anchor painted every line beside it in the error ink: forty ``wrote ...`` lines
        before it, the next step's output after it (GUI audit batch 8, O1). ``logfind.trace_registers`` decides
        per line, and ``_job_trace`` carries an open traceback from one read to the next, since an unbuffered
        child writes a frame per read. Lines of one register are still written in one ``_log`` call.

        CRLF is folded first. A Python child on Windows writes ``\\r\\n``, and QTextCursor.insertText reads a
        LONE ``\\r`` as a paragraph break: a run of lines cut at a register change would end in one, and the
        console grew a blank line at every edge of a traceback. Inside one insert the pair was one break, which
        is why the per-chunk writer never showed it."""
        lines = text.replace("\r\n", "\n").split("\n")
        marks, self._job_trace = logfind.trace_registers(lines, getattr(self, "_job_trace", False))
        while lines and not lines[-1].strip():          # the old text.rstrip(), AFTER the registers have
            lines.pop()                                  # read it: a trailing blank line still closes a trace
            marks.pop()
        if not lines:
            return
        lines[-1] = lines[-1].rstrip()
        run = 0
        for i in range(1, len(lines) + 1):
            if i == len(lines) or marks[i] != marks[run]:
                self._log("\n".join(lines[run:i]), "trace" if marks[run] else "body")
                run = i

    def _flush_job_output(self):
        """At the job's end: read what the pipe still holds, then log the last, newline-less line -- and close
        any traceback the job left open, so the NEXT job's first line starts in the body register."""
        p = getattr(self, "proc", None)
        if p is not None and getattr(self, "_job_dec", None) is not None:
            try:
                if p.bytesAvailable():
                    self._drain_proc()
            except RuntimeError:                         # the process object is already gone
                pass
        tail, self._job_tail = getattr(self, "_job_tail", ""), ""
        self._log_job_text(tail)
        self._job_trace = False

    def _celebrate_first_deploy(self, field_id):
        """The first-ever deploy is the milestone the whole edit -> deploy -> ~ loop exists to reach --
        and it used to surface as a Problems verdict line visually identical to a lint pass (ask-user
        #19 / MERGE A, the restraint-safe vehicle). One small card, ONCE per install: the gate is the
        has_deployed latch itself, read pre-latch in _proc_done -- no second pref to drift out of sync.
        Non-blocking (``open()``, never ``exec()``): a modal wait here would hang the smoke and every
        headless _proc_done test (the round-8 modal law). Palette-only, no gold: SIGNET keeps the
        signature off everything that is not the front door."""
        dlg = QDialog(self)
        dlg.setWindowTitle("It's in your game")
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        lay = QVBoxLayout(dlg)
        head = QLabel("Your first deploy is in.")
        head.setProperty("role", "head")
        lay.addWidget(head)
        walk = (f"press ~ (tilde) → Warp to field → {field_id}" if field_id is not None
                else "press ~ (tilde) → Reload field")
        body = QLabel(f"In the game, {walk} to walk it. From here the loop is edit → Deploy (F9) → ~. "
                      "Revert on Build & Deploy undoes a test deploy in one click.")
        body.setWordWrap(True)
        lay.addWidget(body)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        bb.accepted.connect(dlg.accept)
        lay.addWidget(bb)
        widgets.fit_dialog(dlg, ch=52)
        dlg.open()

    def _proc_done(self, code, _status):
        self._flush_job_output()                        # the last line, before the verdict is written under it
        self._set_busy(False)                           # clear the 'Working…' loading state
        self.act_lint_cli.setEnabled(self.campaign_path is not None)
        if getattr(self, "_job_index", None):           # stamp the verdict onto the Jobs-menu row (✓ / ✗ / ⏹)
            # THIS job's row, by identity: a Save editor row may have been appended while it ran
            row = getattr(self, "_job_row", None)
            if row is None or not any(r is row for r in self._job_index):
                row = self._job_index[-1]
            row["code"] = code
            row["stopped"] = bool(self._stopped)
        self._job_row = None
        subject, ok_headline, ok_next, fail_hint, on_finished, field_id = getattr(
            self, "_job", ("Job", None, "", "See the Output panel.", None, None))
        if self._stopped:                               # a Stop kill -> the verdict names it plainly
            fail_hint = "Stopped."
        v = fb.from_returncode(code, subject=subject, ok_headline=ok_headline, ok_next=ok_next,
                               fail_hint=fail_hint)
        # Structured failure: on a non-zero exit, pull the ONE tightest failure line out of THIS job's
        # captured stdout (feedback.failure_anchor -- pure, tk-free, "don't cry wolf": exit!=0 + a tight
        # anchor only) and post it as a clickable Problems row. A Stop kill is user-intended, not a failure
        # to surface, so it carries no anchor. Exit 0 / no anchor -> the empty list, exactly as before.
        anchor = None
        if code != 0 and not self._stopped:
            anchor = fb.failure_anchor("".join(getattr(self, "_job_out", [])), code)
        # the .bak notes this job took as it started (run_job) go back on the queue for ITS verdict, which drains it
        mine, self._job_notes = list(getattr(self, "_job_notes", None) or []), []
        if mine:
            self._kept_notes = mine + [n for n in self._kept_notes if n not in mine]
        self._show_problems(v, [fb.Problem(fb.ERROR, anchor.text)] if anchor else [])
        if anchor:
            self._attach_anchor_jump(anchor.text)
        # a REAL deploy only: a dry-run subject ("Journey deploy playbook (dry-run)") contains "deploy" but
        # writes nothing to the game, so it must not fake a just-deployed state nor latch the first-run marker.
        is_deploy = getattr(self, "_job_is_deploy", None)   # set by run_job; None -> judged from the subject
        if is_deploy is None:
            is_deploy = self._is_deploy_job(subject)
        self._job_is_deploy = None
        if code == 0 and is_deploy:
            jd = getattr(self, "_job_deploy", None) or {}
            self._job_deploy = None
            # a capture is final, even an EMPTY one (a deploy launched with nothing aimed, e.g. a Models
            # reskin): falling back to the live tab handed a project opened mid-run this deploy and its Undo
            self._deployed_target = (jd.get("target") or None) if jd else self._deploy_target()
            self._deployed_field_id = field_id              # -> the spine's Copy-warp receipt (None => no receipt)
            # WHERE this went was captured at LAUNCH (run_job). Whether it can be undone is read now -- the
            # deploy writes its own revert script -- but only while the Build tab still aims at that same
            # target + destination; a project opened mid-run must not get this deploy's Undo.
            bd = getattr(self, "build_deploy", None)
            self._deployed_dest = jd.get("dest") if jd else (bd.deploy_dest_key() if bd is not None else None)
            self._deployed_revertible = bool(
                self._deployed_target and bd is not None and bd.deploy_dest_key() == self._deployed_dest
                and self._deploy_target() == self._deployed_target and bd.revert_available())
            self._commit_deploy_snapshot()                  # "since the last deploy" now means THIS deploy
            first_ever = not prefs.has_deployed()           # read BEFORE the latch below eats the fact
            prefs.set_has_deployed(True)                    # the sticky first-run marker -> READY spine silent hereafter
            self._refresh_spine()
            if first_ever:
                # ASK #19 via MERGE A's restraint-safe vehicle: a once-EVER card, keyed off the same
                # latch read at the same site (no second pref to drift), palette-only -- never gold on a
                # work surface. It replaces the game-raise this one time: the card needs the focus.
                self._celebrate_first_deploy(field_id)
            elif prefs.raise_game_after_deploy():
                # ASK #16 (opt-in, default OFF): the F9 -> ~ loop's alt-tab, raised for the user. Lazy
                # import + fail-soft -- a convenience must never break the deploy verdict it decorates.
                from . import gamewin
                gamewin.raise_game()
        if on_finished:
            on_finished(code)
        if getattr(self, "_close_after_job", False):   # the user asked to close once this job ended
            self._close_after_job = False
            QTimer.singleShot(0, self.close)           # after the finished() emit unwinds; asks unsaved again

    def _attach_anchor_jump(self, line):
        """Tag the just-posted anchor row (the sole ERROR row _proc_done added) with the offending ``line``
        in UserRole so clicking it reveals that line in Output, and note the jump affordance in its tooltip
        (additive -- humanize()'s plain-language tooltip, if any, is kept)."""
        for i in range(self.problems.count()):
            it = self.problems.item(i)
            if it.text() == line:
                it.setData(Qt.ItemDataRole.UserRole, line)   # the exact line to reveal in the Output console
                tip = it.toolTip()
                it.setToolTip((tip + "\n\n" if tip else "") + "Click to reveal this line in the Output panel.")
                break

    def _jump_to_anchor(self, item):
        """Reveal a clicked/activated anchor row's line in the Output console. No-op on rows with no anchor
        (validation errors etc. carry no UserRole). Searches the document BACKWARD from the end so the match
        is THIS job's occurrence -- the log accumulates across jobs, so an earlier identical line loses."""
        line = item.data(Qt.ItemDataRole.UserRole)
        if not line:
            return
        self._raise_console()                            # a collapsed console can't show the line
        cur = self.output.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        found = self.output.document().find(line, cur, QTextDocument.FindFlag.FindBackward)
        if not found.isNull():
            self.output.setTextCursor(found)             # selecting the match highlights + scrolls to it
            self.output.ensureCursorVisible()


# --------------------------------------------------------------------------- entry point + smoke
def _smoke(win):
    """Offline self-test: build a 3-member campaign (one unreachable + a dangling edge), open it, and
    check the tree, the breadcrumb, lazy object load, and the Problems panel -- the Qt analogue of the
    tkinter campaign-editor smoke. Runs under QT_QPA_PLATFORM=offscreen."""
    import tempfile
    # THE SMOKE CONTROLS ITS OWN STATE -- and it already half-did. `main()` builds this run's palette as
    # `pick_palette("dark" if smoke else prefs.theme())`, and the recent-store is stubbed below so a run
    # never WRITES the developer's prefs. Beginner-mode was the gap: the shell seeds it from prefs, and
    # nothing pinned it here.
    #
    # So on a machine whose owner has turned Guided off (`"guided": false`) this run tested a different
    # product and failed on their preference. THREE asserts down-file depend on Guided: the mode check, the
    # toggle round-trip, and the Battle "Advanced drawer" -- which only EXISTS in Guided, so it reported
    # "no Battle Advanced drawer" as a defect when the drawer was correctly absent.
    #
    #   A TEST THAT READS THE DEVELOPER'S PREFS IS A REPORT ON THE DEVELOPER.
    #
    # That is the poison test_the_sheet_never_reads_the_developers_own_accessibility_slider fences for the
    # type dial -- here in the one surface that had no fence, and it is why this smoke was RED on the
    # user's own machine while its commits reported it green.
    # No restore: `main()` does `_smoke(win); return` and the process exits, so a "then put it back" line
    # would be decoration -- and a claim in a comment that the code does not keep is the exact defect this
    # round has been paying for.
    # Pin Guided AND re-default the UI to it. `set_guided` alone flips the module global, but the doc
    # drawers were already CONSTRUCTED under the machine's real mode (the cross-tab lever, ASK #12, reads
    # forms_qt._GUIDED at construction) -- so on a `guided:false` box builddoc/coop/import would boot with
    # their expert drawers OPEN, and the down-file 'More ways to import is collapsed by default' assert
    # would read the hostile prefs, not the product. `_apply_guided(True)` sets the global AND re-collapses
    # every drawer to Guided, so the smoke measures Guided regardless of the box it runs on.
    win._apply_guided(True)
    # The smoke opens real projects, which records MRU entries -- stub the prefs recent-store IN MEMORY so
    # a smoke run never writes temp paths into the developer's real prefs.json.
    _rec = []

    def _stub_add_recent(kind, path):
        p = str(Path(path).resolve())
        _rec[:] = [{"kind": kind, "path": p}] + [e for e in _rec if e["path"] != p]
        del _rec[prefs.RECENT_LIMIT:]

    def _stub_remove_recent(path):
        _rec[:] = [e for e in _rec if e["path"] != str(path)]

    prefs.add_recent = _stub_add_recent
    prefs.recent = lambda: list(_rec)
    prefs.remove_recent = _stub_remove_recent
    # The GOES-AWAY block below round-trips Hide/Show -- stub the dismissal the SAME in-memory way, so the
    # smoke neither READS the developer's real dismissal (a red smoke on any machine whose owner clicked
    # Hide) nor WRITES one back. The first cut of that block did both -- with its cleanup INSIDE the try
    # and hard-coded to False (a reset is not a restore) -- i.e. the exact developer's-prefs disease the
    # comment above narrates, recommitted while citing it. Caught by the round's adversarial review.
    _gs_hidden = {"v": False}
    prefs.getstarted_hidden = lambda: _gs_hidden["v"]
    prefs.set_getstarted_hidden = lambda on: _gs_hidden.__setitem__("v", bool(on))
    d = Path(tempfile.mkdtemp())
    M = C.Member
    members = [M(300, 30100, "IC_ENT", "borrow", 11, "", "IC_ENT/IC_ENT.field.toml", False),
               M(301, 30101, "IC_COR", "borrow", 11, "", "IC_COR/IC_COR.field.toml", False),
               M(302, 30102, "IC_LOST", "borrow", 11, "", "IC_LOST/IC_LOST.field.toml", False)]
    plan = C.CampaignPlan(name="ICE", mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="IC_ENT", entry_entrance=0, members=members,
                          edges=[{"frm": "IC_ENT", "to": "IC_COR", "entrance": 2},
                                 {"frm": "IC_ENT", "to": "GHOST", "entrance": 0}], seams=[])
    (d / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for m in members:
        (d / m.name).mkdir(parents=True, exist_ok=True)
        (d / m.toml_rel).write_text(
            f'[field]\nid = {m.new_id}\nname = "{m.name}"\narea = 11\n\n[[npc]]\nname = "Guard"\n',
            encoding="utf-8")
    # IC_COR gets a Blender-placed (scene.toml) NPC with NO field.toml [[npc]] def -> the GUI must surface
    # 'Patrol' as 'needs definition' (else build silently ships a player-clone). 'Guard' IS defined.
    (d / "IC_COR" / "IC_COR.scene.toml").write_text('[[npc]]\nname = "Patrol"\npos = [120, 60]\n',
                                                     encoding="utf-8")

    assert win.open_campaign(d / "campaign.toml")
    camp = win.tree.topLevelItem(0)                       # no journeys.toml -> campaign is the root
    assert win._payload(camp)[0] == "campaign"
    names = [win._payload(camp.child(i))[1] for i in range(camp.childCount())]
    assert names == ["IC_ENT", "IC_COR", "IC_LOST"], names
    # MRU: the successful open recorded a recent entry; Home renders it as a row; Ctrl-K offers Reopen;
    # _open_recent round-trips back into the campaign; a vanished path prunes instead of erroring.
    assert _rec and _rec[0]["kind"] == "campaign" and _rec[0]["path"].endswith("campaign.toml"), _rec
    win._refresh_recent()
    assert win._recent_lay.count() == 1, win._recent_lay.count()
    assert any(lbl.startswith("Reopen ") for lbl, _k, _cb in win._command_index()), "no Reopen palette row"
    # DENSITY toggle: Comfortable is the default; the Ctrl-K command flips it live (re-renders the QSS with the
    # tighter padding profile) and the stylesheet visibly changes -- no palette/theme change.
    # ROUND-TRIP FROM WHATEVER THIS MACHINE IS SET TO. This asserted `_density == "comfortable"` -- the
    # factory default -- but density is a PREF, so on a Compact user's machine the smoke failed on their
    # setting. The promise is not "you are in Comfortable"; it is "the toggle flips the profile and
    # re-renders the sheet, and flipping back restores it exactly". That is true from either end.
    _d0, _qss0 = win._density, win.styleSheet()
    assert any("density" in lbl.lower() for lbl, _k, _cb in win._command_index())
    win._toggle_density()
    assert win._density != _d0 and win.styleSheet() != _qss0, "toggling density re-renders the QSS"
    win._toggle_density()
    assert win._density == _d0 and win.styleSheet() == _qss0, "toggling density back restores the sheet"
    # Phase 7: the Guided/Full beginner mode -- the Ctrl-K toggle flips forms_qt's global mode (Guided tucks
    # expert form fields into an Advanced drawer; Full shows all inline). Default Guided; nothing removed.
    from . import forms_qt as _fqm
    # THE TOGGLE IS THE MECHANISM; THE DEFAULT IS THE USER'S. This asserted `_GUIDED is True` -- the
    # factory default -- but the shell seeds the mode from PREFS at startup, so on any machine whose owner
    # has turned Guided off (`"guided": false`) the smoke failed on their own preference. It is the poison
    # test_the_sheet_never_reads_the_developers_own_accessibility_slider fences for the type dial, in the
    # one check that had no fence: A TEST THAT READS THE DEVELOPER'S PREFS IS A REPORT ON THE DEVELOPER.
    # Round-trip from whatever mode this machine is in: the toggle must FLIP and RESTORE. That is the
    # behaviour the feature promises, and it is true for both starting states.
    _g0 = _fqm._GUIDED
    assert any("beginner mode" in lbl.lower() for lbl, _k, _cb in win._command_index())
    win._toggle_guided()
    assert _fqm._GUIDED is (not _g0), "the beginner-mode toggle does not flip"
    win._toggle_guided()
    assert _fqm._GUIDED is _g0, "the beginner-mode toggle does not flip back"
    # CONCEPT CARDS (Phase 5): Ctrl-K carries a 'What is X?' row per domain term (fuzzy-searchable, so typing
    # 'walkmesh' surfaces its card), and _show_concept resolves a free-text term to a card without raising.
    _concept_rows = [lbl for lbl, k, _cb in win._command_index() if k == "learn"]
    assert any("Walkmesh" in lbl for lbl in _concept_rows) and len(_concept_rows) >= 20, len(_concept_rows)
    assert concepts.resolve("gEventGlobal").term == "story-flag"   # an engine-term alias -> the right card
    win._show_concept("no-such-term")                     # a miss returns before any dialog -> a silent no-op
    # Phase 7: the 'How it all fits' concept map -- a Ctrl-K row + a diagram whose boxes open concept cards.
    assert any("How it all fits" in lbl for lbl, _k, _cb in win._command_index()), "no concept-map palette row"
    from .conceptmap import ConceptMapView
    _cmv = ConceptMapView(win.pal, lambda _t: None)       # builds the diagram (nodes + arrows) without raising
    assert len([t for _x, _y, t in _cmv._boxes if t]) >= 8, "the concept map is under-populated"
    # PLAIN-LANGUAGE ERROR LAYER: a Problems row whose raw message matches a rewrite rule gets a friendly
    # tooltip (raw text stays visible for the expert; the plain explanation + next step ride the tooltip).
    win._show_problems(fb.Verdict(fb.ERROR, "Check — 1 problem to fix"),
                       [fb.Problem(fb.ERROR, "area must be >= 10 (got 4)")])
    _prow = win.problems.item(0)
    assert _prow is not None and "area must be" in _prow.text(), "the raw message stays visible"
    assert "10 or higher" in _prow.toolTip(), _prow.toolTip()      # the humanized help rides the tooltip
    assert win._open_recent("campaign", _rec[0]["path"]) is True
    prefs.add_recent("field", d / "GONE" / "missing.field.toml")      # a dead path (never created)
    assert win._open_recent("field", str(d / "GONE" / "missing.field.toml")) is False
    assert all(not e["path"].endswith("missing.field.toml") for e in _rec), "dead entry not pruned"
    camp = win.tree.topLevelItem(0)                       # the Reopen round-trip rebuilt the tree -> re-fetch
    # Setup & Health: the command is in the palette, the Home banner widget exists, and the pure report
    # engine renders rows without raising even on this (possibly game-less) machine.
    assert any(lbl == "Setup & health…" for lbl, _k, _cb in win._command_index()), "no Setup palette row"
    assert hasattr(win, "_home_setup")
    from .. import health as _health
    assert _health.worst_level(_health.health_report()) in ("ok", "warn", "bad")
    # the Models tab: browser populated from the catalog, filters narrow it, selection fills the detail
    # pane (offline facts only -- FF9MAPKIT_NO_THUMBS gates every render), the four actions are wired,
    # the palette + Import-tab pointer reach it
    md = win.models_doc
    assert md.listw.count() > 500, f"model browser under-populated: {md.listw.count()}"
    md.search.setText("GEO_MAIN_F0_VIV")
    assert md.listw.count() == 1
    md.listw.setCurrentRow(0)
    assert md._current is not None and md._current.id == 8
    assert "id 8" in md.d_title.text()
    # the model->animation join is a CLIP LIST now (it arms the frame player), not a comma blob: the
    # five movement slots come first, then the model's own gestures, every row carrying the id it fills
    _clips = [md.clip_list.item(i).text() for i in range(md.clip_list.count())]
    assert len(_clips) > 5, f"clip list under-populated for Vivi: {_clips[:5]}"
    assert _clips[0].startswith("stand") and "id 148" in _clips[0], _clips[0]
    assert any(c.startswith("idle") for c in _clips), "the model's own gestures are missing"
    assert md.clip_list.item(0).data(Qt.ItemDataRole.UserRole) == 148, "a row must carry its anim id"
    assert md._armed is None, "a refill must not arm the player by itself"
    md.clip_list.setCurrentRow(0)                              # arms it -- NO_THUMBS keeps it inert
    assert md._armed == ("GEO_MAIN_F0_VIV", 148)
    md._copy_anims()
    assert QApplication.clipboard().text().startswith("anims = { stand = 148,")
    md.search.setText("")
    md.group.setCurrentIndex(5)                                # Weapons (WEP)
    assert 0 < md.listw.count() < 120
    assert all(it.text().startswith("GEO_WEP") for it in [md.listw.item(i) for i in range(3)])
    md.group.setCurrentIndex(0)
    for _btn in (md.mdl_gltf_btn, md.mdl_anim_btn, md.mdl_import_btn, md.mdl_mint_btn,
                 md.mdl_tex_btn, md.mdl_reskin_btn):
        assert _btn is not None
    assert any(lbl == "Go to Models" for lbl, _k, _cb in win._command_index())
    assert win.import_field.models_tab_btn.isEnabled(), "Import-tab pointer to Models not wired"
    # the Co-op tab: built + palette-reachable; status refresh runs headless (game may be absent);
    # the setup argv keeps the bridge OUT of the subprocess (the GUI runs it in-process); a join with
    # no code refuses locally instead of launching a job
    assert any(lbl == "Go to Co-op" for lbl, _k, _cb in win._command_index())
    cd = win.coop_doc
    cd.refresh_status()
    assert cd.lbl_bridge.text() in ("not connected", "direct, on the home network (no relay needed)"), \
        cd.lbl_bridge.text()
    from ..editor.jobs import coop_setup_argv as _csa
    assert "--no-bridge" in _csa("host") and _csa("join", "ff9-X", lan="1.2.3.4")[-1] == "1.2.3.4"
    cd.rb_join.setChecked(True)
    cd.rb_relay.setChecked(True)
    cd.code.setText("")
    cd.start_coop()
    assert "session code" in cd.lbl_session.text(), cd.lbl_session.text()
    assert cd._role_style() == {"ghost_as": "off", "follow_host": True}   # a guest always follows
    cd.rb_host.setChecked(True)
    # the host's battle settings (s37): widgets -> the same human values the CLI flags take -> valid ini keys
    # Set EVERY slot checkbox, not just the one under test: refresh_status ran _load_playstyle
    # against THIS machine's real Memoria.ini, so any slot bit a past co-op session left there
    # rides into the tuple. The old `cb_slots[1].setChecked(True)`-only line was green for weeks,
    # then the ini gained slot 3 and the smoke went red with zero code change — the same
    # environment-keyed rot as reading the dev's prefs.
    for _i, _cb in enumerate(cd.cb_slots):
        _cb.setChecked(_i == 1)
    cd.spin_wait.setValue(30)
    cd.combo_ghost.setCurrentIndex(cd.combo_ghost.findData("auto"))
    cd.host_box.setEnabled(True)
    _pstate = cd._playstyle_state()
    assert _pstate == ("2", 30, "auto"), _pstate
    assert cd._role_style()["follow_host"] is False                       # a host never follows
    _argv = _csa("host", guest_slots="2", guest_wait=30, ghost_as="auto", follow_host=False)
    assert "--guest-slots" in _argv and _argv[_argv.index("--follow-host") + 1] == "off"
    assert "--diorama" not in _argv          # the knob is GONE (s42) -- never emitted
    from .. import coop as _coop
    assert _coop.playstyle_updates("2", 30, "auto", True) == {
        "GuestSlots": "2", "GuestWaitMs": "30000", "GhostAs": "auto", "FollowHost": "1"}
    for cb in cd.cb_slots:
        cb.setChecked(False)
    assert cd._playstyle_state()[0] == "none" and _coop.parse_guest_slots("none") == 0
    # the deployed-overrides panel: scan a fake mod folder, rows classified, backend revert works
    _fm = d / "fakemod"
    _fmv = _fm / "StreamingAssets" / "Assets" / "Resources" / "Models" / "2" / "8"
    _fmv.mkdir(parents=True)
    (_fmv / "8_0.png").write_bytes(b"x")
    (_fm / "DictionaryPatch.txt").write_text("3DModel 9999 GEO_NPC_F9_SMK\n", encoding="utf-8")
    md.mdl_mod.setText(str(_fm))
    md.on_deployed_refresh()
    assert md.dep_list.count() == 2, f"deployed scan rows: {md.dep_list.count()}"
    _texts = [md.dep_list.item(i).text() for i in range(2)]
    assert any("texture reskin" in t and "GEO_MAIN_F0_VIV" in t for t in _texts), _texts
    assert any("DANGLING" in t for t in _texts), _texts
    from ..models import deployed as _dep
    _dangling = next(e for e in _dep.scan_mod(_fm) if e["kind"] == "mint-directive")
    _dep.revert_entry(_fm, _dangling)
    md.on_deployed_refresh()
    assert md.dep_list.count() == 1
    # pre-fork study + archive + find-rooms: the round-5 widgets built + wired
    for _w in (win.import_field.explain_chk, win.import_field.study_btn, win.import_field.rooms_btn,
               win.import_field.arc_out, win.import_field.arc_pattern, win.import_field.arc_btn):
        assert _w is not None
    # F9 deploy: the crumb-row button is enabled + aimed at the open campaign (pre-aimed by open_campaign);
    # the palette carries the command
    assert win.deploy_btn.isEnabled(), "Deploy button dead with a campaign open"
    assert win._deploy_target().endswith("campaign.toml"), win._deploy_target()
    assert any(lbl == "Deploy now (F9)" for lbl, _k, _cb in win._command_index())
    # drag-and-drop dispatch: a campaign.toml re-opens the campaign; a field.toml opens loose; a .glb
    # pre-fills the Models tab's import row; garbage is refused
    assert win._open_dropped(d / "campaign.toml") is True and win.plan is not None
    assert win._open_dropped(d / "IC_COR" / "IC_COR.field.toml") is True and win._loose
    _glb = d / "edit.glb"
    _glb.write_bytes(b"glTF")
    assert win._open_dropped(_glb) is True
    assert win.models_doc.mdl_glb.text() == str(_glb)
    assert win.tabs.currentWidget() is win.models_doc
    assert win._open_dropped(d / "IC_ENT") is False           # a directory is not a droppable file
    assert win.open_campaign(d / "campaign.toml")             # restore campaign mode for the sections below
    camp = win.tree.topLevelItem(0)
    # the campaign Map document renders the same graph (compute_layout core) -- 3 nodes, 1 edge
    assert win.map._layout is not None and len(win.map._layout.nodes) == 3
    assert len(win.map._layout.edges) == 1
    assert win.map._scene.items()                       # the scene actually drew something
    # 6a: the command palette indexes commands + content; fuzzy filter + run-to-navigate (campaign loaded)
    from .palette import CommandPalette, fuzzy
    assert fuzzy("opncmp", "open campaign…") and not fuzzy("zzz", "open campaign")
    entries = win._command_index()
    labels = [e[0] for e in entries]
    assert "Open Campaign…" in labels and "IC_ENT" in labels, labels[:8]
    pal = CommandPalette(win, entries, win.pal)
    pal.q.setText("iccor")                              # subsequence -> IC_COR
    assert any("IC_COR" in e[0] for e in pal._filtered), [e[0] for e in pal._filtered]
    pal.q.setText("opncmp")                             # subsequence -> Open Campaign ranks first
    assert pal._filtered and "Open Campaign" in pal._filtered[0][0], [e[0] for e in pal._filtered[:3]]
    next(e for e in entries if e[0] == "IC_COR")[2]()   # run the content entry -> selects IC_COR in the tree
    assert win._payload(win.tree.currentItem())[1] == "IC_COR"
    # lazy object load: expand IC_ENT -> it gains object groups (incl. the NPC we wrote)
    ent = camp.child(0)
    win.tree.expandItem(ent)
    groups = [win._payload(ent.child(i))[1] for i in range(ent.childCount())]
    assert any(g.startswith("NPCs") for g in groups), groups
    # the single sections ALWAYS show (so an absent one is authorable) even though IC_ENT has none yet
    assert {"Dialogue", "Encounter", "Music", "Cutscene"} <= set(groups), groups
    # lazy: BROWSING an absent single must NOT materialize it (that would dirty the field). Only a real edit
    # (add a cutscene step / Save a filled form) creates the [section].
    assert "cutscene" not in win._doc("IC_ENT").data
    win._open_editor("IC_ENT", "object", "cutscene")        # mount the empty cutscene editor
    assert "cutscene" not in win._doc("IC_ENT").data, "mounting an absent Cutscene must not create it"
    assert win._commit_active() is True                     # navigate-away folds the empty header...
    assert "cutscene" not in win._doc("IC_ENT").data, "an empty Cutscene is not materialized on leave"
    # breadcrumb resolved campaign > field (no journey, no object yet)
    win.tree.setCurrentItem(ent)
    trail = bc.trail(win.journey_name, win.plan.name,
                     win._payload(win._ancestor_field(ent))[1], None, "")
    assert [c.level for c in trail] == ["campaign", "field"], trail
    # Phase 4: the document editor -- open the NPC form, Save (round-trip), confirm it persisted to disk
    import tomllib
    win._open_editor("IC_ENT", "object", "npc:0")
    assert win._save_ctx and win._save_ctx["section"] == "npc"
    win._save()
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert saved["npc"][0]["name"] == "Guard", saved
    win._open_editor("IC_ENT", "field", "field")       # a single-table section
    assert win._save_ctx["single"] and win._save_ctx["section"] == "field"
    win._save()
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert saved["field"]["id"] == 30100 and saved["field"]["name"] == "IC_ENT", saved
    # [party] mounts via the SAME single-table path (registered in _SINGLES); STRLIST add/remove -> a real list
    pnode = win._object_item("IC_ENT", "party")
    assert pnode is not None and pnode.foreground(0).color().name().lower() == \
        QColor(win.pal["muted"]).name().lower(), "an unauthored [party] node is dimmed"
    win._open_editor("IC_ENT", "object", "party")
    assert win._save_ctx["single"] and win._save_ctx["section"] == "party"
    win._save_ctx["getters"]["add"] = lambda: "Steiner, Beatrix"      # as if typed into the add field
    win._save()
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert saved["party"]["add"] == ["Steiner", "Beatrix"], saved
    assert pnode.foreground(0).color().name().lower() == QColor(win.pal["text"]).name().lower(), \
        "saving [party] un-dims its tree node (no full subtree rebuild on save)"
    # [startup] mounts the same single-table way; SCENARIOREF -> a beat int, FLAGDICTLIST -> a {flag,value} list
    win._open_editor("IC_ENT", "object", "startup")
    assert win._save_ctx["section"] == "startup"
    win._save_ctx["getters"]["scenario"] = lambda: "2600"
    win._save_ctx["getters"]["flags"] = lambda: "boss_dead, 1"
    win._save()
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert saved["startup"]["scenario"] == 2600 and \
        saved["startup"]["flags"] == [{"flag": "boss_dead", "value": 1}], saved
    # [player] mounts the same single-table way; ARRIVALLIST -> the per-door {entrance, pos[, face]} rows
    win._open_editor("IC_ENT", "object", "player")
    assert win._save_ctx["single"] and win._save_ctx["section"] == "player"
    win._save_ctx["getters"]["spawn"] = lambda: "0, -500"
    win._save_ctx["getters"]["face"] = lambda: "64"
    win._save_ctx["getters"]["arrival"] = lambda: "1, 400, -900, 128; 2, -350, -1500"
    win._save()
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert saved["player"]["spawn"] == [0, -500] and saved["player"]["face"] == 64, saved
    assert saved["player"]["arrival"] == [{"entrance": 1, "pos": [400, -900], "face": 128},
                                          {"entrance": 2, "pos": [-350, -1500]}], saved
    # the Camera node is no longer a dead-end: its ONE logic key (entry_settle) edits + round-trips
    win._mount_camera("IC_ENT")
    assert win._apply_entry_settle("IC_ENT", "45") and not win._apply_entry_settle("IC_ENT", "x")
    win._save_all()                                 # entry_settle commits in-memory; flush to disk
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert saved["camera"]["entry_settle"] == 45, saved
    assert win._apply_entry_settle("IC_ENT", "Auto")   # "auto" = the build-time computed hold (rung 7)
    win._save_all()
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert saved["camera"]["entry_settle"] == "auto", saved
    assert win._apply_entry_settle("IC_ENT", "")    # blank = off -> the settle-only [camera] table drops
    win._save_all()
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert "camera" not in saved, saved
    # [[playable]] is a LIST section: add one, form-edit a flat key, save -- and a NESTED table
    # (an ability kit authored in TOML) survives the form save untouched (_commit pops spec keys only)
    win._add_list_item("IC_ENT", "playable")
    _pd = win._doc("IC_ENT")
    assert _pd.data["playable"][0]["name"] == "Newhero"
    _pd.data["playable"][0]["abilities"] = {"preset": 20, "learn": ["AA:12"]}
    win._open_editor("IC_ENT", "object", "playable:0")
    assert win._save_ctx["section"] == "playable" and not win._save_ctx["single"]
    win._save_ctx["getters"]["custom_battle_model"] = lambda: True
    win._save()
    saved = tomllib.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))
    assert saved["playable"][0]["custom_battle_model"] is True, saved
    assert saved["playable"][0]["abilities"] == {"preset": 20, "learn": ["AA:12"]}, \
        "the nested ability kit must survive a form save"
    assert saved["playable"][0]["name"] == "Newhero"
    # H1: commit-on-switch keeps uncommitted form edits (no Save) -- simulate a widget edit, then switch
    win._open_editor("IC_ENT", "object", "npc:0")
    win._save_ctx["getters"]["dialogue"] = lambda: "EDITED ON SWITCH"   # as if the user typed it
    assert win._commit_active() is True                # what _on_select runs before mounting the next node
    assert win._doc("IC_ENT").data["npc"][0]["dialogue"] == "EDITED ON SWITCH"
    # H1: an INVALID value blocks the switch (returns False), mirroring tkinter's _commit_active
    win._open_editor("IC_ENT", "field", "field")
    win._save_ctx["getters"]["id"] = lambda: "not-a-number"
    assert win._commit_active() is False
    win._open_editor("IC_ENT", "field", "field")       # re-mount clears the simulated bad value
    # H1b REGRESSION (the Music/Encounter/Party soft-lock, general form): navigating AWAY from an UNTOUCHED
    # form must NOT block even when a REQUIRED field is blank on disk -- you never edited it, so there's
    # nothing to fold. (Edited-to-invalid above still blocks; this is the don't-trap-the-bystander case.)
    win._save_ctx["getters"]["id"] = lambda: ""        # as if this field's id were blank on disk...
    win._save_ctx["mounted"]["id"] = ""                # ...and the form was MOUNTED that way (untouched)
    assert win._commit_active() is True                # no soft-lock: the switch proceeds
    win._open_editor("IC_ENT", "field", "field")       # re-mount to a clean state
    # ADD list items: the group header's Add button appends a default entity, refreshes the tree, and opens
    # the new item's form (so authoring a brand-new NPC/gateway/choice works, not just editing existing ones)
    nbefore = len(win._doc("IC_ENT").data.get("npc", []))
    win._add_list_item("IC_ENT", "npc")
    npcs = win._doc("IC_ENT").data["npc"]
    minted = npcs[-1]["name"]                          # a fresh FF9-flavoured compound, not "NPC"
    assert len(npcs) == nbefore + 1 and minted != "NPC", npcs
    assert [n.get("name") for n in npcs].count(minted) == 1, npcs   # never a twin
    from ..editor import names as _names               # the smoke fn has a local `names` list
    flav, _, role = minted.partition("_")
    assert flav in _names.FLAVOR and role.split("_")[0] in _names.ROLES, minted
    assert win._save_ctx["section"] == "npc" and win._save_ctx["idx"] == nbefore   # new item's form is mounted
    assert "dialogue" not in npcs[-1]                  # THE DEFAULT-VALUE LAW: no "..." placeholder --
    #                                                    the silent-talk channel owns a wordless NPC
    assert win._payload(win.tree.currentItem()) == ("object", minted, f"npc:{nbefore}")   # tree refreshed+selected
    win._add_list_item("IC_ENT", "gateway")            # a different list kind
    # to == 0 on purpose (THE DEFAULT-VALUE LAW): loudly invalid -- the Field(0) validate error +
    # the canvas NO TARGET warn own it. The old default 100 was a REAL field id nobody chose,
    # silently warping there.
    assert win._doc("IC_ENT").data["gateway"][-1]["to"] == 0 and win._save_ctx["section"] == "gateway"
    win._add_list_item("IC_ENT", "choice")             # a choice routes to the choice sub-editor
    assert win._doc("IC_ENT").data["choice"][-1]["prompt"] == "What'll it be?"
    win._add_list_item("IC_ENT", "flag")               # the [[flag]] section (audit #7 -> story flags are GUI-authorable)
    # IC_ENT is member 0 of a campaign whose blocks start at 8712 (64 wide): its new flag is the TOP free
    # bit of its own block, 8775 -- not 8712, which is that member's automatic cutscene flag and was every
    # other field's first flag too.
    assert win._doc("IC_ENT").data["flag"][-1] == {"name": "flag", "index": 8775} and win._save_ctx["section"] == "flag"
    # the flag Browse picker surfaces the OPEN FIELD's own [[flag]] (not just a campaign's shared flags)
    assert any(f.get("name") == "flag" for f in win._flag_pick_context().flags), "a field's [[flag]] reaches the flag picker"
    assert forms.build_entity(forms.FLAG_SPEC, {"name": "got_sword", "index": "8720"}) == {"name": "got_sword", "index": 8720}
    assert win._node_problems("flag", {"name": "x", "index": 8720}, "IC_ENT") == []   # in-band: clean
    assert win._node_problems("flag", {"name": "x", "index": 100}, "IC_ENT")          # out-of-band: warns
    win._add_list_item("IC_ENT", "flag")               # a SECOND flag mints the NEXT free save bit --
    assert win._doc("IC_ENT").data["flag"][-1]["index"] == 8774   # a fixed default would alias one bit
    win._confirm = lambda *a: True
    win._delete_object("IC_ENT", "flag", single=False, idx=len(win._doc("IC_ENT").data["flag"]) - 1, label="Flag")
    win._delete_object("IC_ENT", "flag", single=False, idx=len(win._doc("IC_ENT").data["flag"]) - 1, label="Flag")
    assert "flag" not in win._doc("IC_ENT").data                                       # cleaned up
    # DELETE a list entity: removes it, writes the file, refreshes the tree, lands on the group
    win._confirm = lambda *a: True                     # stub the destructive confirm (headless)
    n_after_add = len(win._doc("IC_ENT").data["npc"])
    win._delete_object("IC_ENT", "npc", single=False, idx=n_after_add - 1, label="NPC")
    assert len(win._doc("IC_ENT").data["npc"]) == n_after_add - 1, "the NPC was removed"
    assert win._payload(win.tree.currentItem())[0] == "group"            # landed on the NPCs group
    win._delete_object("IC_ENT", "gateway", single=False, idx=0, label="Gateway")
    assert "gateway" not in win._doc("IC_ENT").data, "an emptied list drops its key"
    win._confirm = lambda *a: False                    # a declined confirm deletes nothing
    keep = len(win._doc("IC_ENT").data["npc"])
    win._delete_object("IC_ENT", "npc", single=False, idx=0, label="NPC")
    assert len(win._doc("IC_ENT").data["npc"]) == keep, "a declined delete leaves the list intact"
    win._confirm = lambda *a: True
    # tree right-click / Delete-key context actions: Add on a group, Delete on an entity, Remove a single
    grp = win._object_item("IC_ENT", "npc", kind="group")
    assert [lb for lb, _ in win._context_actions(grp)] == ["Add NPC"], win._context_actions(grp)
    # the campaign ROOT offers 'Add field…' + 'Shared flags…'; the Delete key ignores them (not Delete/Remove)
    assert [lb for lb, _ in win._context_actions(win._root_items[0])] == ["Add field…", "Shared flags…"]
    # campaign shared [[flag]] are GUI-editable (campaign.set_shared_flags): the cross-field named-flag tier
    C.set_shared_flags(win.plan, win.campaign_path.parent, [{"name": "arc_flag", "index": 8730}])
    assert {"name": "arc_flag", "index": 8730} in win.plan.flags, "campaign shared flag saved"
    ent_item = win._object_item("IC_ENT", "npc:0")
    assert ent_item and win._context_actions(ent_item)[0][0] == "Delete NPC"
    cs_item = win._object_item("IC_ENT", "cutscene")                     # the (always-shown) Cutscene node
    assert win._context_actions(cs_item) == []                           # absent single -> nothing to remove
    win._doc("IC_ENT").data["cutscene"] = {"steps": [{"say": "x"}]}      # ...but an EXISTING single is removable
    assert win._context_actions(cs_item)[0][0] == "Remove cutscene"
    win._doc("IC_ENT").data.pop("cutscene", None)                        # clean up (Phase 4b sets it fresh)
    before_del = len(win._doc("IC_ENT").data.get("npc", []))
    win.tree.setCurrentItem(ent_item)                                   # select the NPC, then press Delete
    win._delete_selected()
    assert len(win._doc("IC_ENT").data.get("npc", [])) == before_del - 1, "the Delete key removed the NPC"
    # EDITING POLISH -- (1) unsaved dot: touching a member composites the amber corner dot onto its type
    # icon; saving clears it back to the plain type icon. (Since Phase 8 the dot rides the SVG type icon,
    # so 'dotted' = the row's icon differs from the freshly-built clean type icon for that same row.)
    def is_dot(it):
        cur = it.icon(0).pixmap(QSize(16, 16)).toImage()
        clean = win._type_icon_for(it, unsaved=False).pixmap(QSize(16, 16)).toImage()
        return cur != clean
    win._mark_clean("IC_ENT")                          # known-clean baseline
    mi_ic = win._member_items["IC_ENT"]
    assert not mi_ic.icon(0).isNull() and not is_dot(mi_ic), "a clean member shows its plain type icon"
    win._touch("IC_ENT")
    assert is_dot(mi_ic), "an edited member composites the unsaved dot onto its type icon"
    # roll-up: the campaign root + the window title also reflect unsaved work (visible when collapsed)
    assert win._root_items and is_dot(win._root_items[0]), "the campaign root rolls up the dot"
    assert win.windowTitle().endswith("•"), "the window title marks unsaved work"
    win._mark_clean("IC_ENT")
    assert not is_dot(mi_ic), "saving clears the unsaved-dot (back to the blank icon)"
    assert not is_dot(win._root_items[0]) and not win.windowTitle().endswith("•"), "root + title clear"
    # (2) reverting a value to its original clears the in-progress dot (no save needed)
    win._open_editor("IC_ENT", "field", "field")
    id_w = win._save_ctx["getters"]["id"].__self__     # the id QLineEdit behind the field form
    orig = id_w.text()
    id_w.setText(orig + "9")                            # edit -> on_field_change -> _on_form_change -> touched
    assert "IC_ENT" in win._touched, "editing a field marks it touched"
    id_w.setText(orig)                                 # revert -> matches baseline -> un-touched
    assert "IC_ENT" not in win._touched, "reverting a value clears the in-progress dot"
    # (3) Ctrl-S runs the mounted form's Save handler
    saved_calls = []
    win._active_save = lambda: saved_calls.append(True)
    win._save_shortcut()
    assert saved_calls, "Ctrl-S runs the active form's Save handler"
    # (3b) Save All writes every dirty field + clears the dots
    import tomllib as _tl_sa
    win._save_ctx = None                               # no active form to fold over the direct edit
    win._doc("IC_ENT").data.setdefault("field", {})["area"] = 12
    assert "IC_ENT" in win._dirty_members()
    win._save_all()
    assert "IC_ENT" not in win._dirty_members() and not is_dot(win._member_items["IC_ENT"]), \
        "Save All wrote the field + cleared its dot"
    assert _tl_sa.loads((d / "IC_ENT" / "IC_ENT.field.toml").read_text(encoding="utf-8"))["field"]["area"] == 12
    assert "Save All fields" in [e[0] for e in win._command_index()]
    # small wins -- (a) Enter on a tree row opens it (Editor for a field, Map for the campaign root)
    win.tabs.setCurrentWidget(win.map)
    win.tree.setCurrentItem(win._member_items["IC_ENT"])
    win._open_current_tree_item()
    assert win.tabs.currentWidget() is win.editor_page, "Enter on a field opens the Editor"
    win.tree.setCurrentItem(win._root_items[0])
    win._open_current_tree_item()
    assert win.tabs.currentWidget() is win.map, "Enter on the campaign root opens the Map"
    # (a2) the inspector shows the FILE NAME inline as a copy-to-clipboard link; the full path is on the
    # tooltip + copied on click (so a long absolute path can't balloon the panel)
    win.tree.setCurrentItem(win._member_items["IC_ENT"])
    mp = str(win.member_paths["IC_ENT"])
    assert "file: IC_ENT.field.toml" in win.insp_body.text() and 'href="copy"' in win.insp_body.text()
    assert mp not in win.insp_body.text(), "the full path is not shown inline"
    assert win.insp_body.toolTip() == mp and win._inspect_path == mp
    win._copy_inspect_path("copy")
    assert QApplication.clipboard().text() == mp, "the file link copies the full path"
    # FULLER INSPECTOR -- a field node shows a content ROLLUP + clickable CROSS-REFERENCES (the live doors,
    # same edges the Map draws). IC_ENT -> IC_COR is a stable plan edge.
    win.tree.setCurrentItem(win._member_items["IC_ENT"])
    ib = win.insp_body.text()
    # the field card is grouped into labelled sections (Identity / Contents / Connections)
    assert "IDENTITY" in ib and "CONTENTS" in ib and "CONNECTIONS" in ib, ib
    assert "party:" in ib and "Steiner" in ib, ib                  # read-only [party] roster (saved earlier)
    assert "exits to:" in ib and 'href="goto:IC_COR"' in ib, ib    # clickable member link
    # the goto link navigates: feeding it to the link dispatch selects that member in the tree
    win._inspect_link("goto:IC_COR")
    assert win._payload(win.tree.currentItem())[1] == "IC_COR", "a cross-ref link selects the field"
    # IC_COR is reached-from IC_ENT (the reverse edge), also clickable
    assert "reached from:" in win.insp_body.text() and 'href="goto:IC_ENT"' in win.insp_body.text()
    # CROSS-TAB (do-now #2): a field's [[encounter]] scene is the field's ONE edge to a battle.toml -- the
    # resolved scene line is a clickable jump to the Battle tab (fail-soft: switches the tab, nudges if no
    # battle.toml authoring it is open).
    pdoc0 = win._doc("IC_ENT")
    pdoc0.data["encounter"] = {"scene": 67, "freq": 64}
    win.tree.setCurrentItem(win._member_items["IC_ENT"])
    eb = win.insp_body.text()
    assert 'href="goto:battle:67"' in eb and "BSC_EF_R007" in eb, eb
    win._inspect_link("goto:battle:67")
    assert win.tabs.currentWidget() is win.battle, "the encounter scene link jumps to the Battle tab"
    win.tabs.setCurrentWidget(win.editor_page)                 # restore for the rest of the inspector smoke
    # a scene authored as a BSC_ NAME is as legal as the id (build.resolve_encounter_scenes) -> the row keeps
    # BOTH the gloss and the Battle-tab jump. It used to fall back to plain text, so the field that authored
    # the friendlier value silently lost the one cross-edge this row exists to offer.
    pdoc0.data["encounter"] = {"scene": "BSC_EF_R007", "freq": 64}
    win.tree.setCurrentItem(win._member_items["IC_COR"])      # off and back, so the Inspector really re-renders
    win.tree.setCurrentItem(win._member_items["IC_ENT"])
    eb = win.insp_body.text()
    assert 'href="goto:battle:67"' in eb and "BSC_EF_R007" in eb and "#67" in eb, eb
    del pdoc0.data["encounter"]
    win.tree.setCurrentItem(win._member_items["IC_ENT"])      # re-select with the probe encounter removed
    # do-now #1: the persistent doc-mode CHIP + breadcrumb stay truthful on EVERY tab (the indicator used to
    # update only on tree selection -> it lied on the 5 self-contained doc tabs). A campaign is open here.
    assert not win.crumb._chip.isHidden() and win.crumb._chip.text() == "FIELD", win.crumb._chip.text()
    _field_trail = list(win._content_crumbs)
    win.tabs.setCurrentWidget(win.battle)
    assert win.crumb._chip.text() == "BATTLE", "the Battle tab names itself as the edit target"
    win.tabs.setCurrentWidget(win.story_state)
    assert win.crumb._chip.text() == "SAVE", "the Save tab names itself"
    win.tabs.setCurrentWidget(win.build_deploy)
    assert win.crumb._chip.text() == "BUILD", "the Build & Deploy tab names itself"
    win.tabs.setCurrentWidget(win.import_field)
    assert win.crumb._chip.isHidden(), "Import shows project context but NO edit-target chip"
    win.tabs.setCurrentWidget(win.editor_page)                 # back to the Editor -> the field trail is RESTORED
    assert win.crumb._chip.text() == "FIELD" and win._content_crumbs == _field_trail, "content trail restored"
    # Phase 6: the workspace RAIL swaps tab sets -- switching to a tab reveals its group + checks the rail
    # segment, and hides the OTHER groups' tabs (so the strip never overflows). Every setCurrentWidget above
    # self-healed through it; assert the mechanism directly.
    win.tabs.setCurrentWidget(win.battle)                     # Battle is in the Battles group
    _seg = {b.text(): b for b in win._rail_segs}
    assert _seg["Battles"].isChecked() and not _seg["Play"].isChecked(), "the rail follows the current tab"
    assert win.tabs.isTabVisible(win.tabs.indexOf(win.summons_doc)), "the group's sibling tabs are shown"
    assert not win.tabs.isTabVisible(win.tabs.indexOf(win.story_state)), "another group's tab is hidden"
    win._activate_group([b.text() for b in win._rail_segs].index("Play"))   # click the Play rail segment
    assert win.tabs.currentWidget() is win.build_deploy, "a rail click opens that group's FIRST tab"
    assert _seg["Play"].isChecked() and not _seg["Battles"].isChecked(), "the clicked segment is the active one"
    win.tabs.setCurrentWidget(win.editor_page)                 # restore the Editor for the rest of the smoke
    # per-ENTITY summaries: probe an NPC (with an HTML-ish name for the escaping path) + a member gateway,
    # a real-FF9 gateway, and an out-of-campaign gateway, then clean up
    pdoc = win._doc("IC_ENT")
    pdoc.data.setdefault("npc", []).append({"name": "<b>Probe</b>", "preset": "vivi", "dialogue": "Hi, friend!"})
    pdoc.data.setdefault("gateway", []).extend([{"name": "door", "to": 30101, "entrance": 2},
                                                {"name": "real", "to": 100},      # a real FF9 field id
                                                {"name": "oob", "to": 99999}])
    win.tree.blockSignals(True)
    win._refresh_objects("IC_ENT")
    win.tree.blockSignals(False)
    win._select_object("IC_ENT", f"npc:{len(pdoc.data['npc']) - 1}")
    ni = win.insp_body.text()
    assert "vivi" in ni and "Hi, friend" in ni, ni
    assert "&lt;b&gt;Probe&lt;/b&gt;" in ni and "<b>Probe</b>" not in ni, "the body ESCAPES HTML in a name"
    assert win.insp_title.text() == "<b>Probe</b>", "the title is PLAIN text (literal name, not rendered)"
    assert win.insp_title.textFormat() == Qt.TextFormat.PlainText
    win._select_object("IC_ENT", "gateway:0")          # to=30101 == IC_COR's new_id -> resolves to the member
    assert 'href="goto:IC_COR"' in win.insp_body.text(), win.insp_body.text()
    win._select_object("IC_ENT", "gateway:1")          # to=100 -> a real FF9 field: named, NOT clickable, NOT broken
    gr = win.insp_body.text()
    assert "real field 100" in gr and "not in this campaign" not in gr, gr
    assert "goto:" not in gr.split("gateway")[-1], "a real-field destination is plain text, not a member link"
    win._select_object("IC_ENT", "gateway:2")          # to=99999 -> neither a member nor a real field
    assert "not in this campaign" in win.insp_body.text(), win.insp_body.text()
    # TIER-3: per-node validation from pure predicates, MIRRORING the build (so the Inspector never
    # contradicts Check). A VALID npc (vivi) is clean; an unknown archetype warns. (3rd arg = the member.)
    assert win._node_problems("npc", {"preset": "vivi"}, "IC_ENT") == [], "a known archetype is clean"
    assert win._node_problems("npc", {"preset": "vivvi"}, "IC_ENT"), "an unknown archetype warns"
    # a raw model id passes (resolve_npc_model accepts raw ints); model is IGNORED when a preset is set
    assert win._node_problems("npc", {"model": 999999}, "IC_ENT") == [], "a raw model id passes (build accepts it)"
    assert win._node_problems("npc", {"preset": "vivi", "model": 999999}, "IC_ENT") == [], "model ignored w/ preset"
    assert win._node_problems("event", {"give_item": ["NoSuchItem", 1]}, "IC_ENT"), "an unknown give_item warns"
    assert win._node_problems("event", {"remove_item": ["NoSuchItem", 1]}, "IC_ENT"), "an unknown remove_item warns"
    from ..flags import MOGNET_LOCK_LO as _CFLO
    assert win._node_problems("event", {"set_flag": [_CFLO, 1]}, "IC_ENT"), "a reserved set_flag bit warns"
    assert win._node_problems("event", {"set_flag": [8720, 1]}, "IC_ENT") == [], "a safe-band flag is clean"
    # [[chest]]: exactly one of item|gil, a known item, a pos, a DEFINED safe-band flag -- mirrors build.validate
    assert win._node_problems("chest", {"pos": [0, 0], "item": ["Potion", 1], "flag": 8720}, "IC_ENT") == [], "a valid item chest is clean"
    assert win._node_problems("chest", {"pos": [0, 0], "gil": 100, "flag": "loot"}, "IC_ENT") == [], "a named-flag gil chest is clean"
    assert win._node_problems("chest", {"pos": [0, 0], "item": ["NoSuchItem", 1], "flag": 8720}, "IC_ENT"), "an unknown chest item warns"
    assert win._node_problems("chest", {"pos": [0, 0], "flag": 8720}, "IC_ENT"), "a chest with no payload warns"
    assert win._node_problems("chest", {"pos": [0, 0], "item": ["Potion", 1], "gil": 5, "flag": 8720}, "IC_ENT"), "item+gil warns"
    assert win._node_problems("chest", {"item": ["Potion", 1], "flag": 8720}, "IC_ENT"), "a chest with no pos warns"
    assert win._node_problems("chest", {"pos": [0, 0], "item": ["Potion", 1]}, "IC_ENT"), "a chest with no flag warns"
    assert win._node_problems("chest", {"pos": [0, 0], "item": ["Potion", 1], "flag": 8400}, "IC_ENT"), "an out-of-band chest flag warns"
    # the build resolves a BSC_ NAME as well as an id, so ONLY an unresolvable one warns -- warning on every
    # name would make the Inspector contradict Check (which is what this predicate exists to mirror).
    assert win._node_problems("encounter", {"scene": "NoSuchScene"}, "IC_ENT"), "an unknown scene name warns"
    assert win._node_problems("encounter", {"scene": 67}, "IC_ENT") == [], "a numeric scene id passes"
    assert win._node_problems("encounter", {"scene": "BSC_EF_R007"}, "IC_ENT") == [], "a KNOWN BSC_ name passes"
    assert win._node_problems("encounter", {"scene": 67, "scenes": [67, "BSC_EF_R007"]},
                              "IC_ENT") == [], "known names in the pool pass"
    assert win._node_problems("encounter", {"scene": 67, "scenes": [67, "NoSuchScene"]},
                              "IC_ENT"), "an unknown name in the pool warns"
    # [music]: song+file together -> file silently loses at build, so the GUI warns; a missing file warns;
    # a real file beside the field.toml is clean (mirrors content.music.mint_field_theme's precedence)
    assert win._node_problems("music", {"song": 9}, "IC_ENT") == [], "a plain song id is clean"
    assert win._node_problems("music", {"song": 9, "file": "t.ogg"}, "IC_ENT"), "song+file warns (file ignored)"
    assert win._node_problems("music", {"file": "no_such.ogg"}, "IC_ENT"), "a missing [music] file warns"
    (d / "IC_ENT" / "theme.ogg").write_bytes(b"OggS")
    assert win._node_problems("music", {"file": "theme.ogg"}, "IC_ENT") == [], "an existing [music] file is clean"
    # SCENE.TOML-AWARE reference checks: a choice/cutscene reference resolves against BOTH the field.toml
    # NPCs/markers AND the sibling scene.toml (Blender-owned) -- so a scene-placed entity isn't falsely flagged.
    pdoc.data["npc"].append({"name": "Ref", "preset": "vivi"})       # a field.toml NPC
    (d / "IC_ENT" / "IC_ENT.scene.toml").write_text(                 # a scene-ONLY NPC + marker, with positions
        '[[npc]]\nname = "SceneGuy"\npos = [123, -45]\n[[marker]]\nname = "spot1"\npos = [10, 20]\n', encoding="utf-8")
    # the Blender-owned scene.toml POSITIONS surface read-only (a Blender-placed entity isn't a blank Position)
    assert win._scene_positions("IC_ENT").get(("npc", "SceneGuy")) == [123, -45], "scene NPC pos read"
    win._scene_pos_banner("IC_ENT", "npc", {"name": "SceneGuy"}, single=False)   # no raise; adds a read-only note
    assert any(isinstance(w, QLabel) and "Placed in Blender" in w.text()
               for w in win.doc_host.findChildren(QLabel)), "the scene-position banner is shown"
    assert win._node_problems("choice", {"npc": "Ref"}, "IC_ENT") == [], "a field.toml NPC reference is clean"
    assert win._node_problems("choice", {"npc": "SceneGuy"}, "IC_ENT") == [], "a scene.toml NPC reference is clean"
    assert win._node_problems("choice", {"npc": "Nope"}, "IC_ENT"), "a missing NPC reference warns"
    # the CAST is `actors = [...]` (the #13 v3 redesign); the singular `actor` is a migration ERROR that
    # validate() reports, so the Inspector must say the same thing rather than resolve it as a name.
    assert win._node_problems("cutscene", {"actors": ["SceneGuy"]}, "IC_ENT") == [], "a scene.toml cast is clean"
    assert win._node_problems("cutscene", {"actors": ["Ghost"]}, "IC_ENT"), "a missing cast member warns"
    assert any("replaced by `actors`" in p
               for p in win._node_problems("cutscene", {"actor": "SceneGuy"}, "IC_ENT")), \
        "the removed singular `actor` key is named as a migration, not resolved as a cast"
    # a DISPATCH is linted per scene, and each warning says which one (a bare 'step 0' is ambiguous)
    assert any("scene #1" in p for p in win._node_problems(
        "cutscene", [{"actors": ["Ref"]}, {"actors": ["Ghost"]}], "IC_ENT")), "dispatch warnings are numbered"
    assert win._node_problems("cutscene", {"steps": [{"walk": "spot1"}]}, "IC_ENT") == [], "a scene marker walk is clean"
    # a walk/teleport target resolves against markers + NPCs + player/spawn (matching the build's _resolve_point)
    assert win._node_problems("cutscene", {"steps": [{"walk": "Ref"}]}, "IC_ENT") == [], "a walk to an NPC is clean"
    assert win._node_problems("cutscene", {"steps": [{"teleport": "@player"}]}, "IC_ENT") == [], "@player target clean"
    assert win._node_problems("cutscene", {"steps": [{"walk": "nomarker"}]}, "IC_ENT"), "an unknown walk target warns"
    assert win._node_problems("cutscene", {"steps": [{"walk": "10, -20"}]}, "IC_ENT") == [], "coords aren't a name ref"
    # a 'path' route validates EACH string waypoint the same way (mirrors build.py:1103); coord elems pass
    assert win._node_problems("cutscene", {"steps": [{"path": ["spot1", "Ref", [10, -20]]}]}, "IC_ENT") == [], \
        "a path of known waypoints + coords is clean"
    assert win._node_problems("cutscene", {"steps": [{"path": ["spot1", "sopt2"]}]}, "IC_ENT"), "a typo'd waypoint warns"
    (d / "IC_ENT" / "IC_ENT.scene.toml").unlink()                    # clean up the scene sibling
    pdoc.data["npc"].pop()                                           # drop the Ref NPC
    # a malformed inline entry (a bare string where a table is expected) inspects safely, no crash
    pdoc.data.setdefault("npc", []).append("not-a-table")
    ml = win._inspect_object("IC_ENT", f"npc:{len(pdoc.data['npc']) - 1}")
    assert any("malformed" in s for s in ml), ml
    pdoc.data["npc"].pop()
    # the per-node warning surfaces in the live Inspector body, and the field rolls up a health badge
    pdoc.data["npc"].append({"name": "Typo", "preset": "vivvi"})
    win.tree.blockSignals(True)
    win._refresh_objects("IC_ENT")
    win.tree.blockSignals(False)
    win._select_object("IC_ENT", f"npc:{len(pdoc.data['npc']) - 1}")
    assert "unknown archetype" in win.insp_body.text(), win.insp_body.text()
    assert win._count_node_problems("IC_ENT") >= 1
    win.tree.setCurrentItem(win._member_items["IC_ENT"])
    # the badge NAMES the row and links to it (it used to say "select one to see" and not which one)
    _typo = f"npc:{len(pdoc.data['npc']) - 1}"
    assert "with a problem" in win.insp_body.text(), win.insp_body.text()
    assert f'href="goto:obj:IC_ENT:{_typo}"' in win.insp_body.text(), win.insp_body.text()
    win._inspect_link(f"goto:obj:IC_ENT:{_typo}")
    assert win._payload(win.tree.currentItem())[2] == _typo, "a problem link selects the row it names"
    assert "unknown archetype" in win.insp_body.text(), "...and that row's card says what is wrong"
    pdoc.data["npc"].pop()                             # drop the Typo probe
    pdoc.data["npc"].pop()                             # clean up the probes (and re-baseline)
    pdoc.data.pop("gateway", None)
    win.tree.blockSignals(True)
    win._refresh_objects("IC_ENT")
    win.tree.blockSignals(False)
    win._mark_clean("IC_ENT")
    win.tree.setCurrentItem(win._member_items["IC_ENT"])
    # do-now: undefined SPATIAL entity surfacing. IC_COR's scene.toml places 'Patrol' (no [[npc]] def) ->
    # its NPCs group gains a 'needs definition' node + a count badge; Define creates the field.toml row so
    # the model/dialogue is authored (joined by name) instead of silently shipping a player-clone.
    win._refresh_objects("IC_COR")                         # deterministic fresh object subtree (sees the scene.toml)
    assert win._undefined_spatial("IC_COR", "npc") == ["Patrol"]
    cor_grp = win._object_item("IC_COR", "npc", kind="group")
    assert "+1 spatial" in win._payload(cor_grp)[1], win._payload(cor_grp)[1]
    undef = next((cor_grp.child(i) for i in range(cor_grp.childCount())
                  if win._payload(cor_grp.child(i))[0] == "undef_spatial"), None)
    assert undef is not None and win._payload(undef)[2] == "npc:Patrol"
    assert win._context_actions(undef)[0][0] == "Define NPC 'Patrol'"
    win.tree.setCurrentItem(undef)                          # selecting it EXPLAINS in the Inspector (no editor)
    assert "Patrol" in win.insp_title.text() and "definition" in win.insp_body.text()
    n0 = len(win._doc("IC_COR").data.get("npc", []))
    win._add_list_item("IC_COR", "npc", name="Patrol")     # Define -> a real [[npc]] 'Patrol' (joins by name)
    assert win._doc("IC_COR").data["npc"][-1]["name"] == "Patrol"
    assert len(win._doc("IC_COR").data["npc"]) == n0 + 1
    assert win._undefined_spatial("IC_COR", "npc") == []   # now defined -> the 'needs definition' node is gone
    win._mark_clean("IC_COR")
    # Refresh (F5): a Blender re-export rewrites the scene.toml -> Refresh re-reads it + rebuilds the tree
    # WITHOUT re-opening the field (forcing a fresh read even if the mtime is unchanged within the second).
    (Path(win.member_paths["IC_COR"]).parent / "IC_COR.scene.toml").write_text(
        '[[npc]]\nname = "Patrol"\npos = [120, 60]\n[[npc]]\nname = "Sentinel"\npos = [40, 40]\n',
        encoding="utf-8")
    win.tree.setCurrentItem(win._member_items["IC_COR"])   # select IC_COR so Refresh targets it
    win.on_refresh_scene()
    assert win._undefined_spatial("IC_COR", "npc") == ["Sentinel"]   # Patrol stays defined; Sentinel is new
    cor_grp2 = win._object_item("IC_COR", "npc", kind="group")
    assert "+1 spatial" in win._payload(cor_grp2)[1], win._payload(cor_grp2)[1]
    assert any(win._payload(cor_grp2.child(i))[2] == "npc:Sentinel"
               for i in range(cor_grp2.childCount())), "Refresh surfaced the re-exported NPC"
    win._mark_clean("IC_COR")
    # the type icon + unsaved dot must not resize tree rows (uniform height + fixed 16px icon slot)
    assert win.tree.uniformRowHeights() and win.tree.iconSize() == QSize(16, 16)
    # (b) the Editor tab says what's open (its tooltip -- the LABEL stays put); placeholder resets it
    et = win._editor_tab_subject
    win._open_editor("IC_ENT", "field", "field")
    assert et() == "Field", et()
    win._open_editor("IC_ENT", "object", "cutscene")
    assert et() == "Cutscene", et()
    assert win.tabs.tabText(win.tabs.indexOf(win.editor_page)) == "Editor", "the Editor tab label moved"
    win._doc_placeholder("nothing")
    assert et() == "", "placeholder resets the Editor tab's subject"
    # (c) the Save button greys out when there's nothing to save, enables on edit
    win._mark_clean("IC_ENT")
    win._open_editor("IC_ENT", "field", "field")
    assert win._save_btn is not None and not win._save_btn.isEnabled(), "Save is greyed on a clean form"
    win._touch("IC_ENT")
    assert win._save_btn.isEnabled(), "Save enables when there are unsaved changes"
    win._mark_clean("IC_ENT")
    assert not win._save_btn.isEnabled(), "Save greys again after saving"
    # (c2) Reset (opposite of Save): greyed when clean; reverts the form's unsaved edits to the last save
    win._mark_clean("IC_ENT")
    win._open_editor("IC_ENT", "field", "field")
    assert win._reset_btn is not None and not win._reset_btn.isEnabled(), "Reset is greyed on a clean form"
    saved_id = win._doc("IC_ENT").data["field"]["id"]
    win._save_ctx["getters"]["id"].__self__.setText("999777")   # a widget edit -> touched -> Reset enables
    assert win._reset_btn.isEnabled() and "IC_ENT" in win._touched
    win._reset_active()
    assert win._save_ctx["getters"]["id"]() == str(saved_id), "Reset re-mounted with the saved id"
    assert "IC_ENT" not in win._touched, "Reset cleared the in-progress flag"
    win._mark_clean("IC_ENT")                          # reset a COMMITTED-but-unsaved (in-doc) change too
    win._doc("IC_ENT").data["field"]["area"] = 99
    win._open_editor("IC_ENT", "field", "field")
    win._reset_active()
    assert win._doc("IC_ENT").data["field"]["area"] != 99, "Reset reverted the committed-unsaved change"
    # (4) live validation: a bad value flags its field (validate() returns the invalid count); also proves
    # the hint is parented before setVisible (no parentless top-level flash -- the build-time flicker fix)
    from PySide6.QtWidgets import QLineEdit as _QLE2
    fw2, fg2 = build_form(forms.FIELD_SPEC,
                          forms.entity_to_values(forms.FIELD_SPEC, {"id": 4003, "name": "R", "area": 11}), win.pal)
    assert fw2.validate() == 0, "loaded values are valid"
    id_edit = fg2["id"].__self__                       # the QLineEdit behind the id getter
    assert isinstance(id_edit, _QLE2)
    id_edit.setText("abc")                             # type a non-numeric id -> live validate flags it
    assert fw2.validate() == 1, "a non-numeric id is flagged invalid"
    # review fix 1: merely VIEWING a node whose BOOL equals its default (once=true) must NOT dirty the doc
    win._doc("IC_ENT").data["event"] = [{"name": "chest", "message": "hi", "once": True}]
    win._mark_clean("IC_ENT")
    win._open_editor("IC_ENT", "object", "event:0")    # view the event (no edit)
    assert win._commit_active() is True                # navigate-away folds it...
    assert win._doc("IC_ENT").data["event"][0].get("once") is True, "viewing kept the explicit once=true"
    assert "IC_ENT" not in win._dirty_members(), "viewing an event with once=true did not dirty the field"
    win._doc("IC_ENT").data.pop("event", None)
    win._mark_clean("IC_ENT")
    # the Qt form renderer round-trips through build_entity (the SAME parser as the tkinter editor)
    sample = {"name": "Vivi", "preset": "vivi", "dialogue": "hi"}
    _w, _g = build_form(forms.NPC_SPEC, forms.entity_to_values(forms.NPC_SPEC, sample), win.pal)
    assert forms.build_entity(forms.NPC_SPEC, read(_g)) == sample, read(_g)
    # the live dialogue wrap-preview: an NPC's dialogue field renders the kit's FF9-window break points
    from .. import dialogue as _dlg
    from PySide6.QtWidgets import QPlainTextEdit as _PTE
    longnpc = {"name": "Vivi", "dialogue": "this is a fairly long dialogue line that must wrap"}
    pw, _pg = build_form(forms.NPC_SPEC, forms.entity_to_values(forms.NPC_SPEC, longnpc), win.pal, wrap_width=12)
    prev_box = [pte for pte in pw.findChildren(_PTE) if pte.isReadOnly()]    # the PREVIEW (read-only) box
    assert prev_box and prev_box[0].toPlainText() == _dlg.wrap_preview(longnpc["dialogue"], 12), \
        (prev_box and prev_box[0].toPlainText())
    assert "\n" in prev_box[0].toPlainText(), "a long line pre-breaks in the preview"
    # The overflow note is FIXED-height (always in the layout, not visibility-toggled) so flipping
    # warn<->fits can't reflow/clip the preview box (the reported resize bug).
    #
    # ASSERT THE LAW, NOT THE NUMBER. This read `maximumHeight() == 16` -- and QUARTO P1 re-pinned the note
    # to 18 to fit the 12px caption rung, so the filter matched NOTHING, `note` was [], and the smoke has
    # been RED since that round while its commit reported it green. The law here was never "16": the
    # comment above says it in words -- the note must not REFLOW. min == max is that law, and it survives
    # the next re-pin, which is the whole reason the number was the wrong thing to assert.
    note = [lb for lb in prev_box[0].parent().findChildren(QLabel)
            if lb.minimumHeight() == lb.maximumHeight() > 0]
    assert note, "the wrap-preview note is fixed-height (no reflow)"
    # MULTI-LINE dialogue: the EDITABLE dialogue widget is a QPlainTextEdit that holds real newlines, and
    # an interior \n survives build_entity (only edges are stripped) -> FF9's native in-window line break
    edit_box = [pte for pte in pw.findChildren(_PTE) if not pte.isReadOnly()]
    assert edit_box, "the dialogue field is a multi-line text box (not a single-line edit)"
    edit_box[0].setPlainText("Line one\nLine two")
    assert _pg["dialogue"]() == "Line one\nLine two"                         # getter returns the real newline
    assert forms.build_entity(forms.NPC_SPEC, read(_pg))["dialogue"] == "Line one\nLine two"  # \n kept by build
    assert prev_box[0].toPlainText() == _dlg.wrap_preview("Line one\nLine two", 12)  # preview honors the break
    edit_box[0].setPlainText("a\\nb")                                        # a typed LITERAL backslash-n...
    assert _pg["dialogue"]() == "a\nb"                                       # ...is normalized to a real newline

    # The redesign: the Cutscene TREE node mounts a SUMMARY + the door; the DOC TAB owns the steps
    edoc = win._doc("IC_ENT")
    edoc.data["cutscene"] = {"once": True, "steps": [{"say": "Hello"}, {"wait": 30}]}
    edoc.data["choice"] = [{"npc": "Guard", "prompt": "Well?", "options": [{"text": "Yes"}, {"text": "No"}]}]
    win._mount_cutscene_summary("IC_ENT")
    from PySide6.QtWidgets import QPushButton as _QPBs
    assert any(b.text() == "Open the Cutscene tab" for b in win.doc_host.findChildren(_QPBs)), \
        "the summary must offer the door to the Cutscene tab"
    assert win._save_ctx is None, "a summary has nothing to fold (ONE write surface)"
    win.cutscene_doc.show_field("IC_ENT", edoc.data, win.member_paths.get("IC_ENT"),
                                merged_fn=edoc.merged)
    assert win.cutscene_doc.rail.count() == 1, "the doc renders the singleton as one scene"
    assert len(win.cutscene_doc.ladder._idx_chips) == 2, "…with both steps on the ladder"
    win._mount_choice("IC_ENT", 0)
    opt_lists = win.doc_host.findChildren(QListWidget)
    assert any(lst.count() == 2 for lst in opt_lists), "choice options list shows both options"
    # the catalog picker reuses the infohub spine (archetype search finds 'vivi') -- no exec(), just _refresh
    from .forms_qt import CatalogPicker
    pk = CatalogPicker(win, ["archetype", "creature"], "vivi", win.plan, win.pal)
    assert "vivi" in [e.name for e in pk._entries], [e.name for e in pk._entries]
    # the encounter battle-scene picker: a 'scene' catalog over an INT field returns the entry's ID (want_id),
    # so a picked scene lands an INT-parseable scene id in the form (not its name)
    sk = CatalogPicker(win, ["scene"], "", win.plan, win.pal, want_id=True)
    assert sk._entries and all(e.kind == "scene" for e in sk._entries), "scene catalog lists battle scenes"
    sk.lst.setCurrentRow(0)
    sk._ok()
    assert sk.result == str(sk._entries[0].ident) and int(sk.result) == sk._entries[0].ident, sk.result
    # the Info Hub LIBRARY (sectioned, replacing the all-in-one flat browse): a category sidebar with
    # counts, a per-section searchable list, and a rich detail pane (infohub.detail, not just the summary)
    from .forms_qt import CatalogLibrary
    lib = CatalogLibrary(win, win.plan, win.pal)
    cat_labels = [lib.cats.item(i).text() for i in range(lib.cats.count())]
    assert cat_labels[0].startswith("All  ("), cat_labels
    assert any(l.startswith("Archetypes") for l in cat_labels) and any(l.startswith("Items") for l in cat_labels)
    assert any(l.startswith("Campaign fields") for l in cat_labels), "campaign sections show when one is open"
    # row 0 = 'All' -> the whole catalog (the old >300 floor; no cap)
    assert lib._kind is None and len(lib._entries) > 300, len(lib._entries)
    # selecting the Archetypes section filters to that ONE kind; the search box narrows WITHIN it
    arch = next(i for i in range(lib.cats.count()) if lib.cats.item(i).text().startswith("Archetypes"))
    lib.cats.setCurrentRow(arch)
    assert lib._entries and all(e.kind == "archetype" for e in lib._entries), "a section is one kind"
    nfull = len(lib._entries)
    lib.q.setText("vivi")
    assert lib._entries and len(lib._entries) < nfull and any(e.name == "vivi" for e in lib._entries)
    # the detail pane renders the RICH record (facts + animations), not just the one-line summary
    lib.lst.setCurrentRow(next(i for i, e in enumerate(lib._entries) if e.name == "vivi"))
    dt = lib.detail.toPlainText().lower()
    assert "vivi" in dt and "model" in dt and "anim" in dt, dt[:200]
    # Copy name + Copy snippet reach the clipboard (snippet = a ready [[npc]] block)
    lib._copy_name()
    assert QApplication.clipboard().text() == "vivi"
    lib._copy_snippet()
    snip = QApplication.clipboard().text()
    assert "[[npc]]" in snip and "vivi" in snip, snip
    # the detail pane renders EVERY kind without error (item stats / storyflag registry / a campaign field)
    for sect_label in ("Items", "Story flags", "Campaign fields"):
        srow = next((i for i in range(lib.cats.count()) if lib.cats.item(i).text().startswith(sect_label)), None)
        if srow is None:
            continue
        lib.cats.setCurrentRow(srow)
        if lib._entries:
            lib.lst.setCurrentRow(0)
            assert lib.detail.toPlainText().strip(), f"{sect_label} detail rendered empty"
    # the Help button's glossary explains every section (so 'archetype' etc. is self-explanatory in-app)
    from .forms_qt import _hub_help_html
    hh = _hub_help_html()
    assert "Archetypes" in hh and "[[npc]] archetype" in hh and "Props" in hh and "Copy snippet" in hh, hh[:120]
    assert hasattr(lib, "_show_help")
    # with NO campaign open: the campaign-own sections are absent, the static catalogs remain
    lib2 = CatalogLibrary(win, None, win.pal)
    nolabels = [lib2.cats.item(i).text() for i in range(lib2.cats.count())]
    assert not any(l.startswith("Campaign") for l in nolabels), nolabels
    assert any(l.startswith("Archetypes") for l in nolabels) and lib2.cats.count() >= 5, nolabels
    assert "Browse catalog (Info Hub)" in [e[0] for e in win._command_index()]
    # the toolbar Info Hub button is tinted the violet 'info' hue via the QToolButton#hub id-rule (Phase 2:
    # moved out of an inline stylesheet so it re-tints on a live theme switch), so the catalog popup stands out
    assert win._hub_btn is not None and win._hub_btn.objectName() == "hub"
    assert "QToolButton#hub" in win.styleSheet() and win.pal["help"] in win.styleSheet()

    # Check surfaces the dangling GHOST edge as a problem
    win.on_check()
    assert win.problems.count() >= 1
    assert any("GHOST" in win.problems.item(i).text() for i in range(win.problems.count()))
    nprob = win.problems.count()

    # The console is a COLLAPSIBLE splitter pane, not a dock: collapsing pins the panel to its header
    # strip and hands the pixels to the documents; _raise_console (what a job start calls) re-expands it.
    from PySide6.QtWidgets import QDockWidget
    assert not win.findChildren(QDockWidget)   # zero docks == zero dock-drag artifacts (the phantom band)
    # isVisibleTo(parent), not isVisible(): the smoke never show()s the window.
    def _body_shown():
        return win.console_body.isVisibleTo(win.console_panel)
    assert win._console_open and _body_shown()
    win._toggle_console()                      # click the header caret
    assert not win._console_open and not _body_shown()
    assert win.console_panel.maximumHeight() == win._console_head_h()
    win._raise_console()                       # a starting job must never stream into a hidden console
    assert win._console_open and _body_shown()
    console_ok = "collapse/expand + re-expand-on-job"

    # Open Field: a STANDALONE authored field (cutscene + choice) -- no campaign needed
    af = d / "AUTHORED.field.toml"
    af.write_text('[field]\nid = 4321\nname = "AUTHORED"\narea = 11\n\n'
                  '[cutscene]\nonce = true\n[[cutscene.steps]]\nsay = "Hi"\n\n'
                  '[[choice]]\nnpc = "Vivi"\nprompt = "Well?"\n'
                  '[[choice.options]]\ntext = "Yes"\n[[choice.options]]\ntext = "No"\n\n'
                  '[[npc]]\nname = "Vivi"\npreset = "vivi"\n', encoding="utf-8")
    assert win.open_field(af)
    assert win.plan is None and win._loose == "AUTHORED"
    assert win.map._layout is None                     # a loose field has no campaign map
    lf = win.tree.topLevelItem(0)
    assert win._payload(lf)[1] == "AUTHORED"
    win.tree.expandItem(lf)
    lgroups = [win._payload(lf.child(i))[1] for i in range(lf.childCount())]
    assert "Cutscene" in lgroups and any(g.startswith("Choices") for g in lgroups), lgroups
    # L1: dirty tracking -- a fresh open is clean; an in-memory edit is detected; baseline clears it
    assert win._dirty_members() == []
    win._doc("AUTHORED").data.setdefault("field", {})["title"] = "Dirty!"
    assert win._dirty_members() == ["AUTHORED"]
    win._mark_clean("AUTHORED")
    assert win._dirty_members() == []
    win._open_editor("AUTHORED", "object", "cutscene")     # cutscene sub-editor over a loose field
    win._open_editor("AUTHORED", "object", "choice:0")     # choice sub-editor over a loose field
    win.on_check()                                          # loose validate+lint runs (no campaign, no crash)
    # review fix 2: reopening a DIFFERENT file that shares a [field] name must not carry the old form's values
    da = d / "DUP_A.field.toml"
    da.write_text('[field]\nid = 4400\nname = "DUP"\narea = 11\n\n[[npc]]\nname = "Alpha"\n', encoding="utf-8")
    db = d / "DUP_B.field.toml"
    db.write_text('[field]\nid = 4401\nname = "DUP"\narea = 11\n\n[[npc]]\nname = "Beta"\n', encoding="utf-8")
    assert win.open_field(da)
    win._open_editor("DUP", "object", "npc:0")             # mount A's NPC form (stale _save_ctx if not cleared)
    assert win.open_field(db)                              # open B (same field name 'DUP')
    assert win._doc("DUP").data["npc"][0]["name"] == "Beta", "B's NPC is intact (no stale write from A)"
    assert "DUP" not in win._dirty_members(), "a fresh open of B (same name) is clean"

    # 5b-i: the Story State save document inspects a crypto-free JSON save (gEventGlobal)
    import base64 as _b64
    import json as _json
    g = bytearray(2048)
    g[0], g[1] = 2500 & 0xFF, 2500 >> 8
    g[8720 >> 3] |= 1 << (8720 & 7)
    sj = d / "save.json"
    sj.write_text(_json.dumps({"profile": {"gEventGlobal": _b64.b64encode(bytes(g)).decode()}}), encoding="utf-8")
    assert win.story_state.load(str(sj))
    assert win.story_state.reports and win.story_state.reports[0][1].scenario_counter == 2500
    win.story_state.slots.setCurrentRow(0)
    win.story_state._on_slot()
    assert "Ice Cavern" in win.story_state.inspect.toPlainText(), "Inspect renders the beat name"
    # 5b-ii: the Item & Equip save document inspects a Memoria extra-save (gil / items / equipment)
    from .. import sjbinary as _sj
    def _i(x):
        return _sj.SJData(_sj.INT, x)
    rootc = _sj.SJClass()
    rootc.add("95000_Setting", _sj.SJClass())
    common = _sj.SJClass()
    pc = _sj.SJClass()
    pc.add("name", _sj.SJData(_sj.VALUE, "Zidane"))
    pinfo = _sj.SJClass()
    pinfo.add("slot_no", _i(0))
    pinfo.add("menu_type", _i(0))
    pc.add("info", pinfo)
    pc.add("equip", _sj.SJArray([_i(x) for x in (1, 112, 88, 149, 255)]))
    common.add("players", _sj.SJArray([pc]))
    common.add("gil", _i(4321))
    item0 = _sj.SJClass()
    item0.add("id", _i(236))
    item0.add("count", _i(7))
    common.add("items", _sj.SJArray([item0]))
    rootc.add("40000_Common", common)
    esp = d / "x_Memoria_0_2.dat"
    esp.write_bytes(_sj.dumps(rootc))
    assert win.item_equip.load(str(esp))
    win.item_equip.slots.setCurrentRow(0)
    win.item_equip._on_slot()
    assert "4,321" in win.item_equip.inspect.toPlainText(), win.item_equip.inspect.toPlainText()[:120]
    assert win.item_equip.targets[0]["report"].gil == 4321
    # the write path: stub the confirm gate -> Yes, Apply a gil edit, verify it landed + the slot stays
    from .. import save_items as _si2
    win.item_equip._confirm = lambda _detail: True
    win.item_equip.gil_var.setText("99999")
    win.item_equip._edit("gil", True)
    assert _si2.inspect(str(esp))[0][1].gil == 99999, "gil Apply wrote the extra-save"
    assert win.item_equip.slots.currentRow() == 0, "the edited slot stays selected after Apply"
    win.item_equip._confirm = lambda _detail: False              # and a declined confirm does NOT write
    win.item_equip.gil_var.setText("1")
    win.item_equip._edit("gil", True)
    assert _si2.inspect(str(esp))[0][1].gil == 99999, "a declined Apply leaves the save untouched"

    # BATTLE DOCUMENT (Phase 3): open a battle.toml, edit the encounter-first nodes, save round-trips
    import tomllib as _tl
    bdir = d / "fight"
    bdir.mkdir()
    (bdir / "BBG_B013.fbx").write_text("dummy", encoding="utf-8")          # so validate_battle's fbx check passes
    btoml = bdir / "battle.toml"
    btoml.write_text('[battlemap]\nbbg = "BBG_B013"\nfbx = "BBG_B013.fbx"\n\n'
                     '[scene]\nmonster_count = 2\n\n[[scene.enemy]]\nslot = 0\nhp = 500\n', encoding="utf-8")
    assert win.battle.load(str(btoml))
    # do-now #6: opening a battle.toml on the Battle tab PRE-AIMS Build & Deploy at it (cross-tab handoff)
    assert Path(win.build_deploy.path.text()) == btoml, win.build_deploy.path.text()
    assert win.battle._nodes[0][0] == "battlemap" and win.battle._nodes[1][0] == "scene"
    assert any(k == "enemy" for k, _ in win.battle._nodes), win.battle._nodes
    win.battle.nodes.setCurrentRow(0)                                      # the Map form mounts
    assert win.battle._ctx["kind"] == "battlemap"
    erow = next(i for i, (k, _) in enumerate(win.battle._nodes) if k == "enemy")
    win.battle.nodes.setCurrentRow(erow)                                  # drill into the enemy slot
    assert win.battle._ctx["kind"] == "enemy"
    win.battle._ctx["getters"]["hp"] = lambda: "777"                      # as if typed into HP
    win.battle._save()
    assert _tl.loads(btoml.read_text(encoding="utf-8"))["scene"]["enemy"][0]["hp"] == 777   # round-trips to disk
    assert win.battle.nodes.currentRow() == erow and win.battle.del_btn.isEnabled()   # Save keeps the row + Remove armed
    win.battle._add_enemy()                                               # a new [[scene.enemy]] at the next slot
    assert len(win.battle._enemies()) == 2 and win.battle._enemies()[1]["slot"] == 1
    # Formation form: the encounter-rules STRLIST + a FLOAT camera tweak round-trip (keeping the enemy list)
    srow = next(i for i, (k, _) in enumerate(win.battle._nodes) if k == "scene")
    win.battle.nodes.setCurrentRow(srow)
    assert win.battle._ctx["kind"] == "scene"
    win.battle._ctx["getters"]["flags"] = lambda: "no_escape"
    win.battle._ctx["getters"]["camera_zoom"] = lambda: "1.5"             # a FLOAT field
    win.battle._save()
    _bscene = _tl.loads(btoml.read_text(encoding="utf-8"))["scene"]
    assert _bscene["flags"] == ["no_escape"] and _bscene["camera_zoom"] == 1.5
    assert len(_bscene["enemy"]) == 2                                     # the enemy list survived the scene save
    # AI phase (boss enrage): add a [[scene.ai_phase]], edit an attack index, save round-trips (note the 'else' key)
    win.battle._add_ai_phase()
    assert any(k == "ai_phase" for k, _ in win.battle._nodes) and win.battle._ctx["kind"] == "ai_phase"
    win.battle._ctx["getters"]["then"] = lambda: "3"
    win.battle._save()
    _bap = _tl.loads(btoml.read_text(encoding="utf-8"))["scene"]["ai_phase"][0]
    assert _bap == {"entry": 1, "tag": 5, "stat": "hp", "below": 0.5, "then": 3, "else": 0}, _bap
    win.battle._check()                                                   # validate_battle -> Problems (no crash)
    # Same-length patches (cite-an-offset): add an [[scene.ai_patch]] + a [[scene.seq_patch]], round-trip to disk
    win.battle._pick_patch_kind = lambda: "ai_patch"                      # stub the AI/seq chooser dialog
    win.battle._add_patch()
    assert any(k == "ai_patch" for k, _ in win.battle._nodes) and win.battle._ctx["kind"] == "ai_patch"
    # Phase 7: Guided mode tucks the Battle byte-level donor-site picker into an Advanced drawer below the form.
    from PySide6.QtWidgets import QToolButton as _QTB_bd
    _bt_draw = [b.text() for b in win.battle.findChildren(_QTB_bd) if b.objectName() == "disclosureToggle"]
    assert any("donor sites" in t.lower() for t in _bt_draw), ("no Battle Advanced drawer", _bt_draw)
    win.battle._ctx["getters"].update(at=lambda: "1234", old=lambda: "50", new=lambda: "80")
    win.battle._save()
    assert _tl.loads(btoml.read_text(encoding="utf-8"))["scene"]["ai_patch"][0] == {"at": 1234, "old": 50, "new": 80}
    win.battle._pick_patch_kind = lambda: "seq_patch"
    win.battle._add_patch()
    assert win.battle._ctx["kind"] == "seq_patch"
    win.battle._ctx["getters"].update(at=lambda: "88", old=lambda: "10", new=lambda: "20", seq=lambda: "3")
    win.battle._save()
    assert _tl.loads(btoml.read_text(encoding="utf-8"))["scene"]["seq_patch"][0] == \
        {"at": 88, "old": 10, "new": 20, "seq": 3}
    # this battle.toml is a bare-BBG OVERRIDE (no forked scene/), so the Browse-sites picker degrades to None
    assert win.battle._donor_patch_sites("ai_patch") is None and win.battle._donor_patch_sites("seq_patch") is None
    # Browse-sites glue: a picked donor site fills Offset (at) + the OLD guard, KEEPING the user's typed `new`
    # (the commit-before-remount path that must not let the stale form widgets clobber the filled offset)
    win.battle._donor_patch_sites = lambda kind: [(1000, 42, "entry1/tag5 Wait arg0", 0, 255)]   # stub the donor read
    win.battle._choose = lambda _title, rows: rows[0]                     # stub the picker dialog -> first site
    arow = next(i for i, (k, _) in enumerate(win.battle._nodes) if k == "ai_patch")
    win.battle.nodes.setCurrentRow(arow)                                  # mount the ai_patch form
    win.battle._ctx["getters"]["new"] = lambda: "80"                      # the user's typed value to preserve
    win.battle._browse_sites("ai_patch")
    assert win.battle.data["scene"]["ai_patch"][0] == {"at": 1000, "old": 42, "new": 80}
    assert win.battle._ctx["kind"] == "ai_patch"                          # remounted on the same patch form
    # Player/ability tuning branch (mod-global): add a [[character]] row, edit a stat, save round-trips
    win.battle._pick_player_table = lambda: "character"                   # stub the picker dialog
    win.battle._add_player()
    assert win.battle.data["character"][-1] == {"character": "Zidane"}
    assert any(k == "character" for k, _ in win.battle._nodes), win.battle._nodes
    assert win.battle._ctx["kind"] == "character"                         # landed on the new row's form
    win.battle._ctx["getters"]["strength"] = lambda: "99"                 # as if typed into Strength
    win.battle._save()
    _bsaved = _tl.loads(btoml.read_text(encoding="utf-8"))
    assert _bsaved["character"][0] == {"character": "Zidane", "strength": 99}, _bsaved.get("character")
    # the saved battle.toml uses REAL sections (not the field.toml inline `scene = {...}` collision) — readable + round-trips
    _btext = btoml.read_text(encoding="utf-8")
    assert "[scene]" in _btext and "[[scene.enemy]]" in _btext and "[[scene.ai_phase]]" in _btext
    assert "scene = {" not in _btext, _btext[:200]
    # Check must NOT persist: add an enemy in-memory, Check, the on-disk enemy count is unchanged (Save is the only writer)
    _disk_before = len(_tl.loads(_btext)["scene"]["enemy"])
    win.battle._add_enemy()
    win.battle._check()
    assert len(_tl.loads(btoml.read_text(encoding="utf-8"))["scene"]["enemy"]) == _disk_before, "Check wrote an unsaved Add"
    win.battle._enemies().pop()                                          # drop the unsaved scratch enemy before the delete tests
    win.battle._rebuild_nodes()
    # Remove selected: every list row (player / scene sub-table / enemy) is deletable; Map/Formation are not.
    win.battle._confirm_delete = lambda _label: True                     # stub the confirm dialog -> Yes
    win.battle.nodes.setCurrentRow(0)                                    # Map (a singleton) — not removable
    assert not win.battle.del_btn.isEnabled()
    crow = next(i for i, (k, _) in enumerate(win.battle._nodes) if k == "character")
    win.battle.nodes.setCurrentRow(crow)
    assert win.battle.del_btn.isEnabled()                               # a list row arms Remove
    win.battle._delete_selected()
    assert "character" not in win.battle.data                           # the emptied top-level [[character]] is popped
    assert not any(k == "character" for k, _ in win.battle._nodes)
    assert not win.battle.del_btn.isEnabled()                           # landed on Map (no sibling left) -> disabled
    prow = next(i for i, (k, _) in enumerate(win.battle._nodes) if k == "ai_patch")
    win.battle.nodes.setCurrentRow(prow)
    win.battle._delete_selected()
    assert "ai_patch" not in win.battle.data["scene"]                   # the emptied [scene] sub-table is popped
    e0 = next(i for i, (k, _) in enumerate(win.battle._nodes) if k == "enemy")
    win.battle.nodes.setCurrentRow(e0)
    win.battle._delete_selected()
    assert len(win.battle._enemies()) == 1                              # a non-empty list keeps its remaining rows
    win.battle._save()                                                  # the removals persist to disk
    _adel = _tl.loads(btoml.read_text(encoding="utf-8"))
    assert "character" not in _adel and "ai_patch" not in _adel.get("scene", {})
    assert len(_adel["scene"]["enemy"]) == 1
    # Fork battle: the battle-import argv + auto-open wiring (stub the runner -> no subprocess / install)
    forked = {}

    def _fake_battle_run(argv, *, cwd=None, on_finished=None, **_kw):
        forked["argv"] = list(argv)
        fout = Path(argv[argv.index("--out") + 1])
        fout.mkdir(parents=True, exist_ok=True)
        (fout / "battle.toml").write_text('[battlemap]\nbbg = "BBG_B042"\n', encoding="utf-8")
        if on_finished:
            on_finished(0)                                               # a clean battle-import -> auto-open
        return True

    win.battle._run, win.battle.kit = _fake_battle_run, d
    win.battle._run_fork("BBG_B042", str(d / "forked_fight"), fork_scene="EF_R007")
    assert forked["argv"][3:] == ["battle-import", "BBG_B042", "--out", str(d / "forked_fight"),
                                  "--fork-scene", "EF_R007"], forked["argv"]
    assert win.battle.path == (d / "forked_fight" / "battle.toml")        # auto-opened the forked result
    assert win.battle.data["battlemap"]["bbg"] == "BBG_B042"
    assert Path(win.build_deploy.path.text()) == d / "forked_fight" / "battle.toml", "fork pre-aims Build & Deploy"
    # Phase 6: Build & Deploy fences the niche battle target + the New-Game footgun behind an Advanced drawer
    # (collapsed by default, keeping field/campaign/journey as the routine deploy). Aiming at a battle.toml
    # auto-reveals the drawer, since the battle deploy box lives inside it.
    assert win.build_deploy._advanced.toggle_button.isChecked(), "a battle target reveals the Advanced drawer"
    # Fork-dialog Browse: an install-gated list -> _choose -> fills the field; read once, then CACHED
    from PySide6.QtWidgets import QLineEdit as _QLE
    _calls = []

    def _bbg_loader():
        _calls.append(1)
        return ["BBG_B013", "BBG_B042"]

    win.battle._choose = lambda _title, rows: rows[0] if rows else None
    win.battle._spawn = lambda work: work()   # the read runs inline here (its worker thread has its own fence)
    _bbg_edit = _QLE()
    win.battle._pick_install_list("Battle backgrounds", _bbg_loader, _bbg_edit, "bbg")
    win.battle._pick_install_list("Battle backgrounds", _bbg_loader, _bbg_edit, "bbg")   # cached: loader NOT re-run
    assert _bbg_edit.text() == "BBG_B013" and len(_calls) == 1, (_bbg_edit.text(), _calls)

    # 6b: Build & Deploy + Import documents -- argv-building + in-process Check (no real subprocess launched)
    assert win.tabs.indexOf(win.build_deploy) >= 0 and win.tabs.indexOf(win.import_field) >= 0
    bd = win.build_deploy
    launched = []
    bd._run = lambda argv, **kw: (launched.append(list(map(str, argv))) or True)   # capture, don't launch
    bd._confirm = lambda *a: True
    bd.set_target(d / "campaign.toml")                           # auto-detect -> campaign kind
    assert bd.kind == "campaign" and bd.plan is not None
    bd._check_campaign(str(d / "campaign.toml"))                 # in-process Check -> Problems (dangling GHOST)
    assert any("GHOST" in win.problems.item(i).text() for i in range(win.problems.count()))
    bd.rb_camp_deploy.setChecked(True)
    bd.on_go()
    assert launched and any("deploy_campaign.py" in a for a in launched[-1]), launched[-1]
    bd.set_target(d / "IC_ENT" / "IC_ENT.field.toml")           # auto-detect -> field kind, id from [field]
    assert bd.kind == "field" and bd.field_id == 30100
    bd.rb_test.setChecked(True)
    bd.on_go()
    assert any("deploy_field.py" in a for a in launched[-1]), launched[-1]
    bd._check_field(str(d / "IC_ENT" / "IC_ENT.field.toml"))    # in-process field Check (no crash)
    # journey kind: a bare journeys.toml auto-detects -> the deploy_journey.py orchestrator (slice 2). The
    # default is a SAFE dry-run (playbook only); --apply / --wire-newgame / --apply-links are opt-in radios.
    jbd = d / "bd_journey.toml"
    jbd.write_text('[hub]\nname = "BD Hub"\nid = 4600\n\n[[journey]]\nid = "solo"\nentry = 4100\n', encoding="utf-8")
    bd.set_target(jbd)
    assert bd.kind == "journey" and bd.manifest is not None
    # isHidden() reflects the explicit setVisible() state (the window isn't shown in headless smoke, so
    # isVisible() is False for every child) -> the journey panel is the one un-hidden by _render_kind.
    assert not bd.journey_box.isHidden() and bd.field_box.isHidden(), "the journey panel shows for a journeys.toml"
    bd.rb_jour_preview.setChecked(True)
    bd.on_go()
    assert any("deploy_journey.py" in a for a in launched[-1]) and "--apply" not in launched[-1], launched[-1]
    bd.rb_jour_apply.setChecked(True)
    bd._update_journey_hint()
    # New-Game landing = a 3-way radio (none / hub / opening entry), enabled only for the one-shot deploy
    assert bd.ng_group.isEnabled(), "New-Game radios enable only for the one-shot deploy"
    assert bd.rb_ng_entry.isEnabled(), "single-journey manifest -> 'straight into the opening' is available"
    bd.rb_ng_hub.setChecked(True)                              # wire -> hub menu
    bd.on_go()
    assert "--apply" in launched[-1] and launched[-1][-2:] == ["--newgame", "hub"], launched[-1]
    bd.rb_ng_entry.setChecked(True)                            # wire -> straight into the opening
    bd.on_go()
    assert launched[-1][-2:] == ["--newgame", "entry"], launched[-1]
    bd.rb_ng_none.setChecked(True)                             # no wiring
    bd.on_go()
    assert "--apply" in launched[-1] and "--newgame" not in launched[-1], launched[-1]
    bd.rb_jour_links.setChecked(True)
    bd._update_journey_hint()
    assert not bd.ng_group.isEnabled(), "New-Game radios grey out for links-only"
    bd.on_go()
    assert "--apply-links" in launched[-1] and "--apply" not in launched[-1], launched[-1]
    # a MULTI-journey manifest -> 'straight into the opening' is disabled (no single opening to land in)
    jbd2 = d / "bd_journey2.toml"
    jbd2.write_text('[hub]\nname = "H2"\nid = 4600\n\n[[journey]]\nid = "a"\nentry = 4100\n\n'
                    '[[journey]]\nid = "b"\nentry = 4200\n', encoding="utf-8")
    bd.set_target(jbd2)
    bd.rb_jour_apply.setChecked(True)
    bd._update_journey_hint()
    assert bd.ng_group.isEnabled() and not bd.rb_ng_entry.isEnabled(), "multi-journey -> entry-wiring disabled"
    bd.set_target(jbd)                                         # restore the single-journey target for later steps
    bd._check_journey(str(jbd))                                 # in-process journey lint (no crash)
    # the journey revert resolves the MOST RECENT of revert_journey.py / revert_journey_links.py (or None) --
    # robust to whatever real reverts the repo happens to have; exercise the on_revert journey branch headless.
    rj = jobs.revert_journey_argv(REPO)
    assert rj is None or rj[-1].replace("\\", "/").endswith(("scroll_out/revert_journey.py",
                                                             "scroll_out/revert_journey_links.py")), rj
    bd._info = lambda *a: None                                   # don't pop a modal box in headless
    bd.on_revert()                                              # journey revert branch: no-op or captured argv, no crash
    # NEW GAME ENTRY (hub-less): CREATE the field-70 override from stock (works on a clean install / fresh fork)
    bd.newgame_id.setText("4100")
    bd.on_set_newgame()
    assert any("wire_newgame_from_stock.py" in a for a in launched[-1]) and "4100" in launched[-1], launched[-1]
    bd.newgame_id.setText("not-a-number")                        # a bad id is refused (warn, no launch)
    _before = list(launched[-1])
    bd._warn = lambda *a: None
    bd.on_set_newgame()
    assert launched[-1] == _before, "a non-numeric New-Game id launches nothing"
    bd.on_revert_newgame()                                       # revert branch: no-op (no retarget) or captured

    imp = win.import_field
    # Phase 6: the Import tab FOREGROUNDS the simple-fork path; the four other jobs (region/catalog/repaint/
    # models/read) sit behind a collapsed disclosure by default (they still work while hidden -- exercised below).
    assert not imp._more_import.toggle_button.isChecked(), "the 'More ways to import' drawer is collapsed by default"
    icap = []
    imp._run = lambda argv, **kw: (icap.append(list(map(str, argv))) or True)
    imp.field.setText("100")
    imp.fid.setText("4003")
    imp.name.setText("MYFORK")                                   # the one field that flows to argv in both modes
    imp.out.setText(str(d / "imp_out"))                          # a temp out folder (don't touch the repo)
    # DEFAULT mode = verbatim (the recommended fork): the scene/carry boxes are HIDDEN (irrelevant), art pinned Native
    assert imp.art_box.isHidden() and imp.carry_box.isHidden() and imp.art_native.isChecked(), "verbatim default"
    imp.on_import()
    assert icap[-1][:5] == [sys.executable, "-m", "ff9mapkit", "import", "100"], icap[-1]
    assert "--verbatim" in icap[-1] and "--graft-player-funcs" not in icap[-1], icap[-1]
    assert "VERBATIM" in imp.mode_chip.text(), imp.mode_chip.text()  # the live resolved-mode chip names what runs
    _ni = icap[-1].index("--name")
    assert icap[-1][_ni:_ni + 2] == ["--name", "MYFORK"], icap[-1]   # Name field -> argv passthrough
    imp.mode_authorable.setChecked(True)                         # RE-AUTHORABLE: the boxes appear
    assert not imp.art_box.isHidden() and not imp.carry_box.isHidden(), "authorable shows scene/carry"
    assert "RE-AUTHORABLE" in imp.mode_chip.text(), imp.mode_chip.text()
    imp.art_editable.setChecked(True)
    imp.carry_text.setChecked(True)
    imp.on_import()
    assert "--verbatim" not in icap[-1] and "--editable" in icap[-1] and "--carry-text" in icap[-1], icap[-1]
    # import-verbatim-bug fix: a 'Walk as' swap FORCES verbatim even in Re-authorable mode -> the editable
    # scene / carry boxes HIDE (you can't pick 'Editable scene' and silently get verbatim) + the chip says so.
    imp.swap_player.setCurrentText("vivi")
    assert imp.art_box.isHidden() and imp.carry_box.isHidden(), "a Walk-as hides the editable/carry options"
    assert "VERBATIM" in imp.mode_chip.text() and "Walk as" in imp.mode_chip.text(), imp.mode_chip.text()
    imp.on_import()
    assert "--verbatim" in icap[-1] and "--swap-player" in icap[-1] and "--editable" not in icap[-1], icap[-1]
    imp.swap_player.setCurrentText("")                           # clearing Walk-as restores the editable options
    assert not imp.art_box.isHidden() and "RE-AUTHORABLE" in imp.mode_chip.text(), imp.mode_chip.text()
    imp.mode_verbatim.setChecked(True)                           # back to verbatim: re-hide + re-pin Native
    assert imp.art_box.isHidden() and imp.art_native.isChecked(), "verbatim re-pins Native"
    # REPAINT a native fork (the atlas<->layers round-trip): the native imports above pre-aimed the box
    assert imp.rp_unpack_btn in imp._buttons and imp.rp_pack_btn in imp._buttons   # _busy disables them
    assert imp.rp_proj.text() == str((d / "imp_out").resolve()), "a native import pre-aims the repaint box"
    _rp_warn, _rw0 = [], imp._warn
    imp._warn = lambda *a: _rp_warn.append(a)
    imp.rp_proj.setText("")
    _m = len(icap)
    imp.on_repaint_unpack()                                      # empty-project GUARD: warn, start no job
    assert _rp_warn and len(icap) == _m, "empty repaint project starts no job"
    imp._warn = _rw0
    imp.rp_proj.setText(str(d / "nat_proj"))
    imp.on_repaint_unpack()
    assert icap[-1][3:] == ["repaint-native", str((d / "nat_proj").resolve())], icap[-1]
    imp.on_repaint_pack()
    assert icap[-1][3:] == ["repaint-native", str((d / "nat_proj").resolve()), "--pack"], icap[-1]
    # FORK A REGION (import-chain, the disc-1 workflow)
    assert imp.dryrun_btn in imp._buttons and imp.fork_region_btn in imp._buttons   # _busy disables them
    imp.seeds.setText("")                                        # empty-seeds GUARD: no job may start
    _rw, _warned = imp._warn, []
    imp._warn = lambda *a: _warned.append(a)
    _n = len(icap)
    imp.on_region_dryrun()
    assert _warned and len(icap) == _n, "blank seeds must not launch a job"
    imp._warn = _rw
    imp.seeds.setText("300")                                     # dry-run (no --out)
    imp.on_region_dryrun()
    assert icap[-1][3] == "import-chain" and icap[-1][4] == "300", icap[-1]
    assert "--out" not in icap[-1] and "--whole-zone" in icap[-1] and "--verbatim" in icap[-1], icap[-1]
    imp.rg_out.setText(str(d / "rg_out"))                        # fork (with --out + explicit id-base/prefix)
    imp.rg_idbase.setText("6500")
    imp.rg_prefix.setText("RG")
    imp.on_fork_region()
    assert "--out" in icap[-1] and "--fresh-ids" not in icap[-1], icap[-1]
    assert icap[-1][icap[-1].index("--name-prefix") + 1] == "RG", icap[-1]
    assert icap[-1][icap[-1].index("--id-base") + 1] == "6500", icap[-1]
    # CLUSTER SCOPE: picking a catalog region forks just THAT story-state visit (--ids), not the whole zone;
    # a hand-edit of the Seeds box drops the cluster -> whole-zone fallback for the typed seeds.
    from .. import refarc as _RA
    _cat = _RA.load_region_catalog()
    _clk = next((a.key for a in _cat.arcs if a.members), None)
    if _clk:
        imp._apply_region_selection(_cat, [_clk])
        assert imp._region_ids, "catalog pick sets cluster ids"
        imp.on_region_dryrun()
        assert "--ids" in icap[-1] and "--whole-zone" not in icap[-1], icap[-1]
        imp.seeds.setText("999"); imp.seeds.textEdited.emit("999")   # a hand-edit fires textEdited -> clears cluster
        assert imp._region_ids is None, "textEdited wiring must drop the cluster"
        imp.on_region_dryrun()
        assert "--whole-zone" in icap[-1] and "--ids" not in icap[-1], icap[-1]
    # Find… no longer dumps `list-fields` -- it opens the realfield CatalogPicker and fills the source id.
    # Offscreen there is no user to dismiss a modal, so swap forms_qt.CatalogPicker (the name on_find's
    # _pick_realfield imports at call time) for a subclass whose exec() accepts the first row (the
    # headless analogue of a double-click, exactly as test_import_pickfill._accept_first_row does) around
    # the ONE on_find call, then restore the name -- a bare `imp.on_find()` here HANGS to the subprocess
    # timeout. Never patch the live QDialog class itself: the shiboken override-cache poison
    # (studies/pyside-gc-crash, THE CLASS-PATCH FLAVOR).
    from . import forms_qt as _fq

    class _PickFirstRow(_fq.CatalogPicker):
        def exec(self):
            if getattr(self, "lst", None) is not None and self.lst.count():
                self.lst.setCurrentRow(0)
                self._ok()                           # want_id -> the id string lands in self.result
            return QDialog.DialogCode.Accepted
    _real_picker = _fq.CatalogPicker
    _fq.CatalogPicker = _PickFirstRow
    try:
        imp.field.setText("")                        # so the assertion below proves the PICK filled it
        imp.on_find()
    finally:
        _fq.CatalogPicker = _real_picker
    assert imp.field.text().isdigit(), imp.field.text()   # the picked real-field id filled the source box

    # UNDO / REDO -- a fresh loose field gives a clean history to exercise the stacks
    uf = d / "UNDOTEST.field.toml"
    uf.write_text('[field]\nid = 4700\nname = "U1"\narea = 11\n\n'
                  '[[npc]]\nname = "Aaa"\npreset = "vivi"\n[[npc]]\nname = "Bbb"\npreset = "vivi"\n',
                  encoding="utf-8")
    assert win.open_field(uf)
    assert win._undo_stack == [] and win._redo_stack == [], "a fresh open clears the undo history"
    assert not win.act_undo.isEnabled() and not win.act_redo.isEnabled()
    ulabels = [e[0] for e in win._command_index()]
    assert "Undo" in ulabels and "Redo" in ulabels, ulabels
    # (1) edit a form value + cross the nav/save boundary -> one undo step; undo reverts, redo re-applies
    win._open_editor("U1", "field", "field")
    idw = win._save_ctx["getters"]["id"].__self__                  # the id QLineEdit behind the field form
    assert idw.text() == "4700"
    idw.setText("4999")
    assert win._commit_active_ck() is True                         # the nav/save boundary folds + checkpoints
    assert win._doc("U1").data["field"]["id"] == 4999 and len(win._undo_stack) == 1
    assert win.act_undo.isEnabled() and win.act_undo.toolTip().startswith("Undo edit field")
    win._undo()
    assert win._doc("U1").data["field"]["id"] == 4700, "undo reverted the field id"
    assert win._redo_stack and win.act_redo.isEnabled() and not win.act_undo.isEnabled()
    win._redo()
    assert win._doc("U1").data["field"]["id"] == 4999 and not win._redo_stack, "redo re-applied the id"
    # (1b) review fix: a PENDING (uncommitted) form edit is folded into history by Undo, not silently lost
    win._open_editor("U1", "field", "field")
    win._save_ctx["getters"]["id"].__self__.setText("4321")       # typed, NOT committed (no nav/save)
    win._undo()                                                   # Undo commits the pending edit, then undoes it
    assert win._doc("U1").data["field"]["id"] == 4999, "Undo reverted the just-typed (uncommitted) id"
    win._redo()
    assert win._doc("U1").data["field"]["id"] == 4321, "the folded pending edit is recoverable via Redo"
    win._undo()                                                   # leave the id back at 4999 for the next steps
    assert win._doc("U1").data["field"]["id"] == 4999
    # (2) add an entity -> undo removes it, redo re-adds (the structural ops are checkpointed)
    n0 = len(win._doc("U1").data["npc"])
    win._add_list_item("U1", "npc")
    assert len(win._doc("U1").data["npc"]) == n0 + 1
    win._undo()
    assert len(win._doc("U1").data.get("npc", [])) == n0, "undo removed the added NPC"
    win._redo()
    assert len(win._doc("U1").data["npc"]) == n0 + 1, "redo restored the added NPC"
    # (3) delete an entity -> undo restores it (a delete writes disk + marks clean; undo makes it dirty again)
    win._confirm = lambda *a: True
    nd = len(win._doc("U1").data["npc"])
    win._delete_object("U1", "npc", single=False, idx=nd - 1, label="NPC")
    assert len(win._doc("U1").data["npc"]) == nd - 1
    win._undo()
    assert len(win._doc("U1").data["npc"]) == nd, "undo restored the deleted NPC"
    assert "U1" in win._dirty_members(), "an undone delete is dirty vs the saved file (Save persists it)"
    # (4) redo INVALIDATION: a fresh edit after an undo clears the redo branch
    assert win._redo_stack, "the undone delete is redoable"
    win._add_list_item("U1", "marker")                            # a NEW edit...
    assert win._redo_stack == [], "a new edit invalidates the redo branch"
    # (5) a cutscene edit through the DOC's op channel records undo steps (the redesign's write lane)
    cdoc = win.cutscene_doc
    cdoc.show_field("U1", win._doc("U1").data, win.member_paths.get("U1"))
    nU = len(win._undo_stack)
    cdoc._add_scene()
    assert win._doc("U1").data.get("cutscene"), "the scene landed in the OPEN doc (by reference)"
    assert len(win._undo_stack) == nU + 1, "adding a scene recorded one undo step"
    cdoc.show_field("U1", win._doc("U1").data, win.member_paths.get("U1"))   # re-pin (the edit refeed
    cdoc._add_step()                                                          # may retarget the doc)
    cdoc.editor.value_text.setPlainText("A cutscene line")
    cdoc._apply_step()
    _steps5 = win._doc("U1").data["cutscene"][0]["steps"]
    assert any(s.get("say") == "A cutscene line" for s in _steps5), "the cutscene step was added"
    assert len(win._undo_stack) == nU + 2, "adding a cutscene step recorded an undo step"
    win._undo()
    win._undo()
    assert not win._doc("U1").data.get("cutscene"), "undo unwound the step AND the scene"
    # (6) closed-member guard: applying history for a no-longer-open member is a graceful no-op (no crash)
    win._apply_history("GONE", {"field": {}}, "field", "Undo x")
    # (7) focus-aware shortcut: with no text widget focused, Ctrl-Z routes to app-level undo; and the
    # read-only console/preview boxes that the delegate must REFUSE (else Ctrl-Z wipes their shown text)
    assert win._delegate_text_history(redo=False) is False
    assert win.output.isReadOnly(), "the Output console is read-only -> _delegate_text_history must skip it"
    # review fix: a list-group header retitles the Editor tab (no stale prior-leaf name)
    win._open_editor("U1", "group", "npc")
    assert win._editor_tab_subject() == "NPCs", win._editor_tab_subject()
    # review fix: viewing a [[choice]] with NO `options` key must not materialize it (dirty-on-view)
    win._doc("U1").data["choice"] = [{"npc": "Z", "prompt": "Hm?"}]
    win._mark_clean("U1")
    win._mount_choice("U1", 0)
    assert "options" not in win._doc("U1").data["choice"][0], "viewing a choice must not inject options"
    assert "U1" not in win._dirty_members(), "viewing an options-less choice did not dirty the field"
    win._doc("U1").data.pop("choice", None)
    win._mark_clean("U1")

    # PLACE (click-authoring rung 3c, on the Editor's room since direction B rung 2 retired the Place tab):
    # a fork member feeds the room, a drop is ONE undo step whose focus lands back on the Editor, the tree
    # grows the new row and its form opens (the synthetic bundle stands in for the donor surface -- the
    # load path needs the install, and the smoke turns the room's own read off).
    pfld = d / "PLACETEST.field.toml"
    pfld.write_text('[field]\nid = 4701\nname = "PLC"\narea = 11\nsource_field = 351\n', encoding="utf-8")
    assert win.open_field(pfld)
    win.tabs.setCurrentWidget(win.editor_page)             # fires _sync_editor_room on show
    pd = win.editor_room
    assert pd._member == "PLC" and pd._donor == 351 and pd._blocked is None, (pd._member, pd._donor,
                                                                              pd._blocked)
    from ..scene import guide as _guide
    _quad = [((-1000.0, 0.0, 500.0), (1000.0, 0.0, 500.0), (1000.0, 0.0, 2500.0)),
             ((-1000.0, 0.0, 500.0), (1000.0, 0.0, 2500.0), (-1000.0, 0.0, 2500.0))]
    _psrc = ("real", 351)                                 # Place keys surfaces by SOURCE, not by a
    #                                                       donor int: a novel field's is
    #                                                       ("project", <toml path>). See placedoc.
    pd._bundles[(_psrc, 0)] = {"donor": 351, "source": _psrc, "cam_index": 0, "n_cams": 1,
                               "cam": _guide.make_camera(26.0, 3000.0, fov_x_deg=42.0),
                               "png": None, "tris": _quad, "floors": [0, 0]}
    pd._apply_bundle(pd._bundles[(_psrc, 0)], refit=True)
    pd.tools.set_current("place")
    nP = len(win._undo_stack)
    pd._on_surface_clicked({"xz": (12.0, 900.0), "pos": (12.0, 0.0, 900.0), "floor": 0,
                            "stacked": [{"xz": (12.0, 900.0), "pos": (12.0, 0.0, 900.0),
                                         "floor": 0, "tri": 0, "s": 1.0}]})
    assert win._doc("PLC").data["npc"][0]["pos"] == [12, 900], "the drop landed in the OPEN doc"
    assert len(win._undo_stack) == nP + 1, "a drop is one undo step"
    _pgrp = win._object_item("PLC", "npc", kind="group")
    assert _pgrp is not None and _pgrp.childCount() == 1, "the tree grew the placed NPC's row"
    assert win._save_ctx and win._save_ctx["key"] == "npc:0", "the placed NPC's form opened beside it"
    assert len(pd.canvas._markers) == 1, "the re-feed drew the placed NPC's marker"
    win.tabs.setCurrentWidget(win.map)                     # leave the Editor, then undo -> land back on it
    win._undo()
    assert not win._doc("PLC").data.get("npc"), "undo removed the placed NPC"
    assert win.tabs.currentWidget() is win.editor_page, "undoing a room edit lands back on the Editor"
    assert pd.canvas._markers == [], "the undone drop's marker is gone"
    assert "Prop" in [b.text() for b in pd.mode_btns.values()], "props are placeable"
    assert not hasattr(win, "place_doc") and "Place" not in [win.tabs.tabText(i) for i in range(
        win.tabs.count())], "the Place tab retired into the Editor's room"

    # ★ RUNG 7d: a NOVEL field (no donor) is SERVED by Place, not refused. It used to block on
    # `donor_field_id(data) is None` and send the author to Blender; a surface only ever needed a
    # camera and a walkmesh, which a novel field has exactly -- and that one predicate blocked the
    # floorplan composer, `ff9mapkit new` and the Trace lane at once. The refusal that REMAINS is
    # about having a file to resolve from. Checked here because this is the only test that drives
    # the live shell. Placed after the undo sequence above: opening a second field mid-way through
    # it disturbs the focus the undo checks assert on.
    nfld = d / "NOVELPLACE.field.toml"
    nfld.write_text('[field]\nid = 4702\nname = "NVL"\narea = 11\n', encoding="utf-8")
    assert win.open_field(nfld)
    win.tabs.setCurrentWidget(win.editor_page)
    win._sync_editor_room()
    assert pd._blocked is None, f"a novel field was refused by Place: {pd._blocked}"
    assert pd._donor is None and pd._source[0] == "project", (pd._donor, pd._source)

    # CREATE NEW (the pure actions; the dialogs are modal so the smoke drives the actions directly) --
    # New Field scaffolds a standalone project + opens it (loose mode)
    nf = win._new_field("NEWROOM", d, field_id=4555, area=12, pitch=40)
    assert nf.exists() and win._loose == "NEWROOM" and win.plan is None
    assert win._doc("NEWROOM").data["field"]["id"] == 4555, win._doc("NEWROOM").data["field"]
    assert (d / "NEWROOM" / "art").is_dir(), "placeholder art folder scaffolded"
    try:                                                # clobber guard: same name+folder is refused
        win._new_field("NEWROOM", d)
        assert False, "creating over an existing field.toml should raise"
    except ValueError:
        pass
    try:                                                # a bad name token is rejected
        win._new_field("bad/name", d)
        assert False, "a path-separator name should raise"
    except ValueError:
        pass
    for bad in (dict(area=9), dict(field_id=50)):       # area<10 + an out-of-band id are refused up front
        try:
            win._new_field("GUARDROOM", d, **bad)
            assert False, f"{bad} should raise"
        except ValueError:
            pass
    # New Campaign creates an EMPTY campaign + opens it; Add field scaffolds blank members into it
    cdir = d / "newcamp"
    nc = win._new_campaign("My Camp", cdir, mod_folder="FF9CustomMap", id_base=4600)
    assert nc.exists() and win.plan is not None and win.plan.name == "My Camp"
    assert win.plan.members == [] and win._loose is None, "a fresh campaign opens empty"
    m1 = win._add_field_to_campaign("ROOM1")
    assert m1 and m1.name == "ROOM1" and len(win.plan.members) == 1 and win.plan.entry_name == "ROOM1"
    assert (cdir / "ROOM1" / "room1.field.toml").exists()
    assert "ROOM1" in win.member_paths and win._member_items.get("ROOM1") is not None
    assert win._payload(win.tree.currentItem())[1] == "ROOM1", "the new member is selected"
    m2 = win._add_field_to_campaign("ROOM2")
    assert len(win.plan.members) == 2 and m2.new_id == m1.new_id + 1, (m1.new_id, m2.new_id)
    # the two new members are registered in the on-disk campaign.toml (add_field re-saved it)
    import tomllib as _tl_nc
    ondisk = _tl_nc.loads((cdir / "campaign.toml").read_text(encoding="utf-8"))
    assert {f["name"] for f in ondisk.get("field", [])} == {"ROOM1", "ROOM2"}, ondisk
    try:                                                # clobber guard: an existing campaign folder is refused
        win._new_campaign("Again", cdir)
        assert False, "creating over an existing campaign.toml should raise"
    except ValueError:
        pass
    # the new commands are in the palette (+ Add field appears only while a campaign is open)
    plabels = [e[0] for e in win._command_index()]
    assert {"New Field…", "New Campaign…", "Add field to campaign…"} <= set(plabels), plabels
    _newcamp_members = len(win.plan.members)               # captured for the summary (journey mode clears win.plan)
    # New Journey -- BARE = a COMPLETE ready file (hub warps to one field); MULTI = hub + journey with the
    # entry/links/seed left to fill in. Both open into journey mode; the dialog's choices become real values.
    jbare = win._new_journey("My Hub", d / "jnew", kind="bare", hub_id=4600, entry=4100)
    assert jbare.exists() and win.manifest is not None and win.journey_name == "My_Hub"  # hub name -> EVT/FBG token
    bt = jbare.read_text(encoding="utf-8")
    assert "[hub]" in bt and 'id = "intro"' in bt and "entry = 4100" in bt and "campaigns" not in bt, bt
    jmulti = win._new_journey("Arc Hub", d / "jmulti", kind="multi", campaigns=["dali", "outside"])
    assert jmulti.exists() and win.manifest is not None and win.journey_name == "Arc_Hub"  # hub name -> token
    mt = jmulti.read_text(encoding="utf-8")
    assert 'campaigns = ["dali", "outside"]' in mt and 'campaign = "dali"' in mt, mt
    assert "[[journey.link]]" in mt and "import-chain" in mt, "the multi file shows the links + the fork-first step"
    # FF9 REFERENCE ARC -- scaffolds the disc-1 story spine as a chained journey + the per-arc fork playbook
    jref = win._new_journey("FF9 Disc 1", d / "jref", kind="refarc")
    assert jref.exists() and win.manifest is not None, "the reference-arc journey opened in journey mode"
    rt = jref.read_text(encoding="utf-8")
    assert "import-chain 300" in rt and "ice_cavern" in rt and "--name-prefix" in rt, "the fork playbook is in the header"
    assert win.manifest.journeys[0].campaigns[:2] == ["alexandria", "evil_forest"], win.manifest.journeys[0].campaigns
    # FF9 REGION CATALOG: "Browse FF9 regions…" (Import) + Ctrl-K "Fork FF9 regions" compose catalog regions
    # into the Fork-a-region box -- one region alone (its seed + a suggested prefix), or several composed into ONE.
    from .. import refarc as _RAcat
    _aset = _RAcat.load_region_catalog()
    _imp = win.import_field
    s1 = _imp._apply_region_selection(_aset, [_aset.arcs[0].key])
    assert "," not in s1 and _imp.rg_prefix.text(), s1         # one region -> single seed + a suggested prefix
    s2 = _imp._apply_region_selection(_aset, [_aset.arcs[0].key, _aset.arcs[1].key])
    assert "," in s2 and _imp.seeds.text() == s2, s2           # several -> composed seeds fill the box
    assert _imp.rg_prefix.text() == "", "a composed multi-region fork CLEARS the stale single-region prefix"
    _imp.open_region_catalog = lambda: None                    # stub the modal so the route is headless-testable
    win._fork_ff9_regions()                                    # Ctrl-K "Fork FF9 regions" -> Import tab + catalog
    assert win.tabs.currentWidget() is _imp, "Fork FF9 regions switches to the Import tab"
    # the journey overview's Step-1 FORK panel: per-arc commands parsed from the header, none forked yet, and a
    # Fork button that runs import-chain (--out rewritten beside the manifest) right in the GUI (slice 3).
    assert "ice_cavern" in win._fork_cmds and win._fork_cmds["ice_cavern"].seed == 300, "fork commands parsed"
    assert not win._campaign_forked("ice_cavern"), "no arc is forked in a fresh scaffold"
    _real_run_job = win.run_job
    fcap = []
    win.run_job = lambda argv, **kw: (fcap.append(list(map(str, argv))) or True)  # capture, don't launch
    win._fork_campaign("ice_cavern")
    assert fcap and "import-chain" in fcap[-1] and "300" in fcap[-1], fcap[-1]
    iout = fcap[-1][fcap[-1].index("--out") + 1]
    assert iout.replace("\\", "/").endswith("jref/ice_cavern"), iout       # forked beside the journeys.toml
    # in-progress feedback: the active arc shows 'Forking…' + EVERY fork control disables (no silent run)
    assert win._fork_buttons["ice_cavern"].text() == "Forking…", win._fork_buttons["ice_cavern"].text()
    assert all(not b.isEnabled() for b in win._fork_buttons.values()), "all fork buttons disable during a fork"
    assert not win._fork_all_btn.isEnabled(), "Fork-all disables during a fork too"
    win._fork_all_missing()                                                 # the chain runs the first, queues the rest
    assert win._fork_queue and "import-chain" in fcap[-1], "Fork-all started the chain"
    # busy-rejection: a rejected launch (a job already running) must keep the WHOLE queue (no arc dropped)
    win.run_job = lambda argv, **kw: False
    win._fork_all_missing()
    assert win._fork_queue == [f for f in win._fork_order if not win._campaign_forked(f)], "rejected launch loses no arc"
    # navigation guard: once we've left the journey overview (a campaign drilled in), the chain bails + clears
    win.plan = object()
    win._fork_next_in_queue()
    assert win._fork_queue == [], "the fork chain stops when off the journey overview"
    win.plan = None
    win._fork_queue = []                                                    # stop the (stubbed) chain
    win.run_job = _real_run_job
    # CATALOG-DRIVEN MULTI ARC + 'Add region to arc' (the bottom-up fork-a-region loop): a Multi journey whose
    # campaigns are FF9 catalog regions renders the FAITHFUL fork playbook; _apply_add_region grows the chain.
    _k0, _k1, _k2 = _aset.arcs[0].key, _aset.arcs[1].key, _aset.arcs[2].key
    assert win._all_catalog_regions([_k0, _k1]) and not win._all_catalog_regions([_k0, "made_up_folder"])
    jarc = win._new_journey("Region Arc", d / "jarc", kind="multi", campaigns=[_k0, _k1])
    at = jarc.read_text(encoding="utf-8")
    assert "import-chain" in at and "--id-base" in at and "--name-prefix" in at, "catalog multi -> a fork playbook"
    assert win.manifest.journeys[0].campaigns == [_k0, _k1] and win._has_multi_arc()
    assert win._apply_add_region([_k2]) is True, "added a region to the arc"
    assert win.manifest.journeys[0].campaigns == [_k0, _k1, _k2], win.manifest.journeys[0].campaigns
    assert f"--out {_k2}" in jarc.read_text(encoding="utf-8"), "the added region got a fork command"
    assert win._apply_add_region([_k2]) is False, "re-adding the same region is a no-op (idempotent)"
    # the action is reachable: context menu on the journey root + the Ctrl-K palette
    assert any(lbl == "Add region to arc…" for lbl, _ in win._context_actions(win.tree.topLevelItem(0)))
    assert "Add region to arc…" in [e[0] for e in win._command_index()]
    # WORLD HUB (the journey selector): create an empty hub, then add menu rows pointing at installed slices.
    jhub = win._new_journey("My World Hub", d / "jhub", kind="hub")
    assert jhub.exists() and win.manifest is not None and len(win.manifest.journeys) == 0, "empty selector hub"
    ht = jhub.read_text(encoding="utf-8")
    assert win.manifest.hub.get("borrow_field") == 3100 and "[hub]" in ht, "hub defaults to Mognet Central"
    assert win.manifest.hub.get("name") == "My_World_Hub", "hub name coerced to an EVT/FBG token (no spaces)"
    # an empty selector hub is a WARNING (a fill-me-in scaffold), NOT a red error (the original UX complaint)
    from .. import journey as _Jh
    _he, _hw = _Jh.lint_manifest(win.manifest)
    assert _he == [] and any("add a journey" in w for w in _hw), (_he, _hw)
    assert win.on_add_journey_row.__self__ is win                          # the action exists
    assert win._append_journey_row("dali", "Dali", "4100", "2600") is True, "added a journey row"
    assert win._append_journey_row("treno", "Treno", "4501", "") is True
    assert [j.id for j in win.manifest.journeys] == ["dali", "treno"], [j.id for j in win.manifest.journeys]
    assert win.manifest.journeys[0].entry.field == 4100 and win.manifest.journeys[0].hub_scenario == 2600
    assert not win._append_journey_row("dali", "Dup", "4102", ""), "a duplicate journey id is refused"
    assert not win._append_journey_row(" dali ", "Dup", "4102", ""), "a whitespace-padded duplicate is refused too"
    assert not win._append_journey_row("bad slug!", "X", "4103", ""), "a bad slug is refused"
    assert not win._append_journey_row("ok", "X", "not-an-int", ""), "a non-numeric entry is refused"
    assert [j.id for j in win.manifest.journeys] == ["dali", "treno"], "rejected rows didn't land"
    # two rows -> the SAME field warn (the copy-paste mistake); removing one clears it
    assert win._append_journey_row("dup", "Dup", "4100", "") is True     # 4100 == dali's entry
    _de, _dw = _Jh.lint_manifest(win.manifest)
    assert any("both warp to field 4100" in w for w in _dw), _dw
    assert win._remove_journey_row("dup") is True and [j.id for j in win.manifest.journeys] == ["dali", "treno"]
    assert not any("both warp" in w for w in _Jh.lint_manifest(win.manifest)[1]), "dup-entry warning cleared"
    assert win._remove_journey_row("nope") is False, "removing a missing journey fails gracefully"
    # 'Add journey…' on the hub root + 'Remove journey' on a journey row (context menu) + the palette
    assert any(lbl == "Add journey…" for lbl, _ in win._context_actions(win.tree.topLevelItem(0)))
    _jrow = win.tree.topLevelItem(0).child(0)                            # the first [[journey]] node
    assert any(lbl.startswith("Remove journey") for lbl, _ in win._context_actions(_jrow)), win._payload(_jrow)
    assert any(lbl == "Set base party / seed…" for lbl, _ in win._context_actions(_jrow)), "seed action offered"
    # Set base party / seed: upsert [journey.seed], round-trips; bare-journey party warns; Inspector + clear work
    assert win._apply_journey_seed("dali", "2600", "Zidane, Vivi") is True
    _dj = next(j for j in win.manifest.journeys if j.id == "dali")
    assert _dj.seed.party == ["Zidane", "Vivi"] and _dj.seed.scenario == 2600
    assert any("BARE single-field journey" in w for w in _Jh.lint_manifest(win.manifest)[1]), "bare-party warns"
    assert any("base party: Zidane, Vivi" in s for s in win._inspect_build("journey", "@journey:dali", None))
    # do-now #3: the journey-tier authoring is now a VISIBLE compartment, not right-click-only -- the Inspector
    # card carries clickable seed/tuning links (routed through _inspect_link) + the overview mounts a per-journey
    # action button row when a [[journey]] row is selected.
    _jcard = "<br>".join(win._inspect_build("journey", "@journey:dali", None))
    assert 'href="jseed:dali"' in _jcard and 'href="jtuning:dali"' in _jcard, _jcard
    assert "right-click" not in _jcard, "seed/tuning are clickable now, not a right-click hint"
    win._mount_journey_overview(selected_jid="dali")                      # mounts _mount_journey_row_actions (no crash)
    assert win._apply_journey_seed("dali", "", "") is True                # clearing both removes the [journey.seed]
    assert next(j for j in win.manifest.journeys if j.id == "dali").seed.is_empty
    assert win._apply_journey_seed("nope", "", "Vivi") is False           # a missing journey fails gracefully
    # Set tuning (player stats): the TuningDialog add/fold/accept logic + the apply round-trip (reuses PLAYER_TABLES)
    from .tuningdialog import TuningDialog as _TD

    def _td_type(dlg, label, text):
        # TYPE into the mounted form's box, as the author does. The dialog folds only a form that was
        # EDITED (its widgets' change signals mark it), so swapping a getter is not an edit: the smoke
        # did that, the fold never ran, and OK returned the untouched default row.
        form = dlg.host_lay.itemAt(0).widget()
        box = next(w for w in form.findChildren(QLineEdit) if w.accessibleName() == label)
        box.setText(text)

    _td = _TD(win, win.pal, "dali", {}, is_bare=True)
    _td._pick_table = lambda: "character"                                # stub the table chooser
    _td._add()
    assert _td._ctx["block"] == "character"                              # landed on the new row's form
    _td_type(_td, "Character", "Vivi")
    _td_type(_td, "Magic", "55")
    _td._accept()
    assert _td.result_tuning == {"character": [{"character": "Vivi", "magic": 55}]}, _td.result_tuning
    # the dialog edits only the 7 form tables but must CARRY THROUGH the nested hand-authored blocks (learn / ...)
    _td3 = _TD(win, win.pal, "dali", {"learn": [{"character": "Vivi", "abilities": ["Fire"]}]}, is_bare=True)
    _td3._pick_table = lambda: "character"
    _td3._add()
    _td_type(_td3, "Character", "Dagger")
    _td3._accept()
    assert _td3.result_tuning["learn"] == [{"character": "Vivi", "abilities": ["Fire"]}], "nested block preserved"
    assert _td3.result_tuning["character"] == [{"character": "Dagger"}]
    _jrow2 = win.tree.topLevelItem(0).child(0)                           # re-fetch (re-opens rebuilt the tree)
    assert any(lbl == "Set tuning (player stats)…" for lbl, _ in win._context_actions(_jrow2)), "tuning action offered"
    assert win._apply_journey_tuning("dali", _td.result_tuning) is True
    assert next(j for j in win.manifest.journeys if j.id == "dali").tuning["character"] == [{"character": "Vivi", "magic": 55}]
    assert any("[journey.tuning] writes MOD-GLOBAL" in w for w in _Jh.lint_manifest(win.manifest)[1])
    assert any("tuning: 1 player-CSV row" in s for s in win._inspect_build("journey", "@journey:dali", None))
    assert win._apply_journey_tuning("dali", {}) is True                 # empty clears every [[journey.tuning.*]]
    assert next(j for j in win.manifest.journeys if j.id == "dali").tuning == {}
    assert "Add journey to hub…" in [e[0] for e in win._command_index()]
    try:                                                   # clobber guard: an existing manifest is refused
        win._new_journey("Again", d / "jnew")
        assert False, "an existing journeys.toml should be refused"
    except ValueError:
        pass
    assert "New Journey…" in [e[0] for e in win._command_index()]
    # the toolbar folds New/Open into 3 hierarchy DROPDOWNS (Field / Campaign / Journey), each with both actions
    for btn, want in ((win._field_btn, ("New Field", "Open Field")),
                      (win._campaign_btn, ("New Campaign", "Open Campaign")),
                      (win._journey_btn, ("New Journey", "Open Journey"))):
        acts = [a.text() for a in btn.menu().actions()]
        assert all(any(lbl in a for a in acts) for lbl in want), (btn.text(), acts)

    # JOURNEY MODE: open a journeys.toml as the FRONT DOOR (load + lint + tree + overview + drill into a campaign)
    jdir = d / "jtest"
    (jdir / "camp1").mkdir(parents=True, exist_ok=True)
    jcm = [C.Member(0, 5000, "ROOMA", "editable", 11, "", "ROOMA/ROOMA.field.toml", False)]
    jcplan = C.CampaignPlan(name="Camp1", mod_folder="M", id_base=5000, flag_base=C.FIRST_SAFE_FLAG,
                            flags_per_field=64, entry_name="ROOMA", entry_entrance=0, members=jcm, edges=[], seams=[])
    (jdir / "camp1" / "campaign.toml").write_text(C.render_campaign_toml(jcplan), encoding="utf-8")
    (jdir / "camp1" / "ROOMA").mkdir(parents=True, exist_ok=True)
    (jdir / "camp1" / "ROOMA" / "ROOMA.field.toml").write_text(
        '[field]\nid = 5000\nname = "ROOMA"\narea = 11\n\n[[npc]]\nname = "Host"\n', encoding="utf-8")
    # NB: named arc.toml (NOT journeys.toml) on purpose -- the reverse-search _journey_label only finds a file
    # literally named journeys.toml, so this exercises the drill-in regression (the journey label must be KEPT
    # from open_journey, not re-derived, or the back-to-journey row would vanish -- the HIGH review finding).
    (jdir / "arc.toml").write_text(
        '[hub]\nname = "Test Hub"\nid = 4600\n\n'
        '[[journey]]\nid = "alpha"\nname = "Alpha Arc"\ncampaigns = ["camp1"]\n'
        'entry = { campaign = "camp1", field = "ROOMA" }\n', encoding="utf-8")
    assert win.open_journey(jdir / "arc.toml")
    assert win.manifest is not None and win.plan is None and win.journey_name == "Test Hub"
    jroot = win.tree.topLevelItem(0)                       # journeys-manifest root -> journey -> member campaign
    assert win._payload(jroot)[0] == "jset"
    # the journey hub ROOT edits journey-GLOBAL [[flag]] (the whole-game shared tier) -- action + backend round-trip
    assert "Shared flags…" in [lb for lb, _ in win._context_actions(jroot)], win._context_actions(jroot)
    from .. import journey as _J
    # THE GUI'S OWN PATH, not the library writer it no longer calls: the menu action's handler, with only its
    # modal editor answered (it would block an offline run). It saves through the one guarded hub writer and
    # reloads the in-session manifest itself.
    win._edit_shared_flags = lambda *a, **k: [{"name": "met_quina", "index": 12000}]
    try:
        win.on_journey_shared_flags()
    finally:
        del win._edit_shared_flags
    assert win.manifest.flags == [{"name": "met_quina", "index": 12000}], win.manifest.flags
    assert "met_quina" in (jdir / "arc.toml").read_text(encoding="utf-8"), "the flags never reached the hub file"
    # journey-GLOBAL flags also reach the flag Browse picker (so a member field can gate on a cross-campaign flag)
    assert any(f.get("name") == "met_quina" for f in win._flag_pick_context().flags), "journey flag in the picker"
    jnode = jroot.child(0)
    assert win._payload(jnode) == ("journey", "Alpha Arc", "@journey:alpha"), win._payload(jnode)
    cnode = jnode.child(0)
    assert win._payload(cnode) == ("jcampaign", "camp1", "camp1"), win._payload(cnode)
    # drilling into a journey's campaign keeps BOTH contexts (open_campaign keep_journey=True sets self.plan AND
    # keeps self.manifest) -> the flag picker spans ALL THREE tiers there. Set self.plan directly (no tree churn,
    # so jroot/jnode stay valid) to mirror that state and assert campaign-shared + journey-global both show.
    _saved_plan = win.plan
    win.plan = C.load_campaign(jdir / "camp1" / "campaign.toml")
    win.plan.flags = [{"name": "camp_flag", "index": 8730}]
    _picker = {f.get("name") for f in win._flag_pick_context().flags}
    assert "camp_flag" in _picker and "met_quina" in _picker, _picker   # campaign-shared AND journey-global both show
    win.plan = _saved_plan
    # ITERATION 2 + Phase 8: the hub/journey/campaign rows must read DISTINCTLY -- now via distinct SVG TYPE
    # ICONS (the unicode glyph prefix is gone; the icon isn't the only cue -- every row also has a TYPE tooltip).
    assert not jroot.text(0).startswith("⌂") and jroot.text(0).strip(), jroot.text(0)  # no unicode glyph in the text
    assert not jroot.icon(0).isNull() and not jnode.icon(0).isNull(), "hub + journey rows carry type icons"
    assert (jroot.icon(0).pixmap(QSize(16, 16)).toImage()
            != jnode.icon(0).pixmap(QSize(16, 16)).toImage()), "the hub + journey type icons are distinct"
    assert "Hub" in jroot.toolTip(0) and "Journey" in jnode.toolTip(0) and "Campaign" in cnode.toolTip(0)
    # the CHIP names the SELECTED row's type (not just the open document), and the breadcrumb deepens to it
    win.tree.setCurrentItem(jroot)
    assert win.crumb._chip.text() == "HUB", win.crumb._chip.text()
    win.tree.setCurrentItem(jnode)
    assert win.crumb._chip.text() == "JOURNEY"
    win.tree.setCurrentItem(cnode)
    assert win.crumb._chip.text() == "CAMPAIGN"
    assert [c.label for c in win._content_crumbs] == ["Test Hub", "Alpha Arc", "camp1"], \
        "the breadcrumb shows the full hub▸journey▸campaign trail to the selected row"
    # selecting the root mounts the resolved-plan overview in the doc area (read-only)
    win.tree.setCurrentItem(jroot)
    ov = [w for w in win.doc_host.findChildren(QPlainTextEdit) if w.isReadOnly()]
    assert any("Alpha Arc" in w.toPlainText() and "5000" in w.toPlainText() for w in ov), "overview renders the plan"
    # REGRESSION (nested-layout leak): the overview's action buttons live in a NESTED QHBoxLayout (addLayout),
    # so _clear_doc must delete THOSE widgets too -- else 'Add journey…' etc. leak into the next panel (the
    # Script / marker / gateway leak the user hit). Capture them while the overview is up...
    from PySide6.QtCore import QEvent
    _JLABELS = {"Add journey…", "Add region to arc…", "Fill entry from forks"}
    _jbuttons = [b for b in win.doc_host.findChildren(QPushButton) if b.text() in _JLABELS]
    assert _jbuttons, "overview shows its journey-action buttons"
    win.on_check()                                         # Check lints the manifest -> Problems (no crash)
    # DRILL IN: opening the campaign node loads it (single-campaign editor); the journey stays remembered
    win._on_tree_double(cnode)
    assert win.plan is not None and win.plan.name == "Camp1" and win.manifest is not None, "drilled into the campaign"
    assert "ROOMA" in win.member_paths
    # _clear_doc deleteLater()'d the journey buttons; flush EACH one's DeferredDelete (processEvents alone won't
    # run it) -- per-receiver so we don't disturb other pending deletions -- then assert none survive in doc_host.
    for _b in _jbuttons:
        QApplication.sendPostedEvents(_b, QEvent.Type.DeferredDelete)
    assert not ({b.text() for b in win.doc_host.findChildren(QPushButton)} & _JLABELS), \
        "journey buttons must NOT leak into the drilled-in campaign panel (nested-layout clear)"
    assert win.journey_name == "Test Hub", "drill-in KEEPS the journey label (no reverse-search rename/loss)"
    # the journey row (always present -- the label is kept) sits above the campaign; it returns to the overview
    jrow = win._root_items[0]
    assert win._payload(jrow)[0] == "journey", "the back-to-journey row exists after drilling in"
    win._on_tree_double(jrow)
    assert win.plan is None and win.manifest is not None, "back to the journey overview"
    # opening a plain field afterwards drops the journey context
    assert win.open_field(af) and win.manifest is None, "a standalone field leaves journey mode"
    assert "Open Journey…" in [e[0] for e in win._command_index()]
    # ITERATION 2 (playtest feedback): the user's exact stuck-state -- Open Field from a DRILLED-IN
    # (journey+campaign) state must escape, AND the toolbar Close returns to the empty Workspace from any mode.
    assert win.open_journey(jdir / "arc.toml") and win.manifest is not None
    win._on_tree_double(win.tree.topLevelItem(0).child(0).child(0))     # drill into camp1 (plan+manifest set)
    assert win.plan is not None and win.manifest is not None, "drilled into journey+campaign"
    assert win.open_field(af) and win.manifest is None and win.plan is None, "Open Field escapes a drilled-in journey"
    win._refresh_home_status()                                          # do-now #4: Home reflects what's open
    assert "Currently editing" in win._hero._status and "Field" in win._hero._status
    win._close_project()
    assert win.manifest is None and win.plan is None and win._loose is None and win.tree.topLevelItemCount() == 0, \
        "Close returns to the empty Workspace"
    assert win.crumb._chip.isHidden(), "Close clears the doc-mode chip"
    # do-now #4: the 'Start here' Home resets its status after Close + names every entry point as a real button
    assert "Nothing open" in win._hero._status, "Home resets its status after Close"
    # The cohesion SPINE answers 'what do I do next' -- but ONLY when the screen does not already say it.
    # EMPTY is SILENT: Home's own lede, 100px below on the same screen, already says "fork your first field
    # from the game" and points at the same destination, so the spine was spending 43px on a restatement.
    # UNSAVED and JUST-DEPLOYED still speak (see _next_actions' docstring for the full receipt).
    #
    # THIS ASSERT WAS STALE AND SO WAS ITS COMMENT. Both described the OLD spine ("EMPTY -> a fork/open
    # nudge") -- the exact behaviour the round that changed it deliberately removed. So the smoke was RED
    # from that commit onward while the commit reported it green: a test asserting a design decision that
    # had been reversed, with a comment above it still teaching the reversed design to the next reader.
    _g_empty, _a_empty = win._next_actions()
    assert (_g_empty, _a_empty) == ("", []), \
        f"the spine must stay SILENT on EMPTY -- Home's lede already says it: {(_g_empty, _a_empty)}"
    _home_btns = {b.text() for b in win._welcome_tab.findChildren(QPushButton)}
    assert {"Open…", "New…", "Go to Battle", "Go to Import", "Open Save…"} <= _home_btns, _home_btns
    # Phase 4 + the GOES-AWAY LAW. The guide's visibility now depends on machine state (game found?
    # templates?), history (prefs.recent) AND the dismissal (prefs.getstarted_hidden, stubbed in-memory
    # at the top of _smoke with the recent-store) -- so the smoke PINS all three rather than reading this
    # machine (a test that reads the developer's machine is a report on the developer). Newcomer state
    # -> 4 live steps (setup x2, fork, deploy-and-play) and the lede stays out of the guide's way (the
    # one-accent law); veteran state -> the guide is GONE and the lede leads with the user's history.
    from .. import health as _health, provision as _prov
    _orig_state = (_health.find_game, _prov.templates_present, prefs.recent)
    try:
        _health.find_game = lambda: (None, "not located")            # NEWCOMER: nothing set up, no history
        _prov.templates_present = lambda: False
        prefs.recent = lambda: []
        win._refresh_home_status()
        assert win._start_lay.count() == 4, win._start_lay.count()   # setup x2 + fork + deploy-and-play
        assert win._start_box.isVisibleTo(win._welcome_tab), "the guide must show for a newcomer"
        assert not win._lede.isVisibleTo(win._welcome_tab), \
            "the lede mirrors the guide's primary step -- showing both is the same row twice (one-accent law)"
        _home_labels = " ".join(l.text() for l in win._welcome_tab.findChildren(QLabel))
        assert "FINAL FANTASY IX content" in _home_labels, "the provenance note is missing"
        assert "Fork your first field" in _home_labels, "the checklist must end on forking a real field"
        assert "Go to Import" in {b.text() for b in win._start_box.findChildren(QPushButton)}, "no fork action"
        _health.find_game = lambda: (Path("C:/FF9"), None)           # VETERAN: set up + real history
        _prov.templates_present = lambda: True
        _hist = Path(tempfile.mkdtemp()) / "old_room.field.toml"     # the lede prunes non-existent paths,
        _hist.write_text("", encoding="utf-8")                       # so the history entry must be real
        prefs.recent = lambda: [{"kind": "field", "path": str(_hist)}]
        win._refresh_home_status()
        assert not win._start_box.isVisibleTo(win._welcome_tab), "the guide must GO AWAY once done"
        assert win._lede.isVisibleTo(win._welcome_tab), "the veteran's lede leads with their history"
        assert win._lede_title.text().startswith("Pick up "), win._lede_title.text()
        win._show_getstarted()                                       # Ctrl-K forces it back, session-only
        assert win._start_box.isVisibleTo(win._welcome_tab), "Show the Get started guide must SHOW it"
        win._hide_getstarted()                                       # the Hide link wins over the force
        assert not win._start_box.isVisibleTo(win._welcome_tab), "Hide must hide it"
        assert prefs.getstarted_hidden(), "Hide persists"            # via the in-memory stub, never the disk
        prefs.set_getstarted_hidden(False)                           # in-memory: reset the stub for what follows
        win._getstarted_forced = False
    finally:
        _health.find_game, _prov.templates_present, prefs.recent = _orig_state
    win._refresh_home_status()                                       # back to the smoke's stubbed state

    # RECONCILE (STEP 2): a reference-arc scaffold's ENTRY_MEMBER + link placeholders fill from the forked
    # campaigns beside it -- camp_a/A2 has a scripted Field() seam to 200 (== camp_b/B1's source) -> PRECISE.
    from .. import refarc as _RA
    rdir = Path(tempfile.mkdtemp())
    for key, ent, mem, sm in (("camp_a", "A1", [("A1", 100, 6000), ("A2", 101, 6001)], [("A2", 200, "scripted")]),
                              ("camp_b", "B1", [("B1", 200, 6100)], [])):
        rp = C.CampaignPlan(name=key, mod_folder=f"FF9CustomMap-{key}", id_base=mem[0][2],
                            flag_base=C.FIRST_SAFE_FLAG, flags_per_field=16, entry_name=ent, entry_entrance=0,
                            members=[C.Member(s, n, nm, "native", 11, "", f"{nm}/{nm}.field.toml", False)
                                     for (nm, s, n) in mem],
                            seams=[{"frm": f, "to_real": tr, "kind": k, "note": "", "to_member": None}
                                   for (f, tr, k) in sm], verbatim=True)
        (rdir / key).mkdir(parents=True, exist_ok=True)
        (rdir / key / "campaign.toml").write_text(C.render_campaign_toml(rp), encoding="utf-8", newline="\n")
        for (nm, *_rest) in mem:                                   # member field.tomls (so the campaign lints)
            (rdir / key / nm).mkdir(parents=True, exist_ok=True)
            (rdir / key / nm / f"{nm}.field.toml").write_text(
                f'[field]\nid = {dict((m[0], m[2]) for m in mem)[nm]}\nname = "{nm}"\narea = 11\n', encoding="utf-8")
    aset = _RA.ReferenceArcSet(title="Recon", arcs=[_RA.ReferenceArc(key="camp_a", name="A", seed=100, beat=0),
                                                    _RA.ReferenceArc(key="camp_b", name="B", seed=200)])
    (rdir / "journeys.toml").write_text(_RA.render_arc_journey_toml(aset), encoding="utf-8", newline="\n")
    assert win.open_journey(rdir / "journeys.toml")
    assert win._needs_reconcile(), "the scaffold still has ENTRY_MEMBER/link placeholders"
    assert win._reconcile_journey() is True, "reconcile filled the placeholders"
    assert not win._needs_reconcile(), "placeholders gone after reconcile"
    j0 = win.manifest.journeys[0]
    assert j0.entry.field == "A1", j0.entry.field
    assert j0.links == [], "(i): reconcile writes NO link rows -- cross-campaign warps auto-wire at deploy"
    from .. import journey as _J                                            # the wiring lives in resolve, not the toml
    rj = _J.resolve_journey(j0, _J.load_campaign_plans(win.manifest))
    assert ("camp_a", "A2", "camp_b", "B1") in {
        (l["src_campaign"], l["src_field"], l["dst_campaign"], l["dst_field"]) for l in rj.links}, rj.links
    assert win._reconcile_journey() is False, "reconcile is idempotent (entry set, nothing left to fill)"
    assert win.open_field(af) and win.manifest is None                    # leave journey mode for the rest

    # PHASE 0 -- VERBATIM logic-map surfacing: a [verbatim_eb] member badges its row, shows a read-only
    # "Script" subtree (built from the LOCAL .bin -- no install), and the field rollup explains the empty lists.
    vb_ok = False
    add_ok = False
    _fix = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "alex100-us.eb.bytes"
    if _fix.exists():                                       # needs the extracted fixture (skipped on a clean clone)
        vd = Path(tempfile.mkdtemp())
        vmem = [C.Member(100, 30100, "ALEXFORK", "borrow", 11, "", "ALEXFORK/ALEXFORK.field.toml", False)]
        vplan = C.CampaignPlan(name="VB", mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                               flags_per_field=64, entry_name="ALEXFORK", entry_entrance=0,
                               members=vmem, edges=[], seams=[])
        (vd / "campaign.toml").write_text(C.render_campaign_toml(vplan), encoding="utf-8")
        (vd / "ALEXFORK").mkdir(parents=True, exist_ok=True)
        (vd / "ALEXFORK" / "ALEXFORK.field.toml").write_text(
            '[field]\nid = 30100\nname = "ALEXFORK"\narea = 11\n\n'
            '[verbatim_eb]\nbin = "ALEXFORK.verbatim_eb.bin"\n', encoding="utf-8")
        (vd / "ALEXFORK" / "ALEXFORK.verbatim_eb.bin").write_bytes(_fix.read_bytes())
        assert win.open_campaign(vd / "campaign.toml")
        vitem = win.tree.topLevelItem(0).child(0)
        win.tree.expandItem(vitem)                          # lazy _load_objects -> badge + Script group
        assert "· verbatim" in vitem.text(0), vitem.text(0)
        sgrp = next(vitem.child(i) for i in range(vitem.childCount())
                    if win._payload(vitem.child(i))[0] == "logic_root")
        win.tree.expandItem(sgrp)                           # lazy _load_logic_map from the local .bin
        ekinds = [win._payload(sgrp.child(i))[0] for i in range(sgrp.childCount())]
        assert ekinds and all(k in ("logic_entry", "note") for k in ekinds), ekinds
        eitem = next(sgrp.child(i) for i in range(sgrp.childCount())
                     if win._payload(sgrp.child(i))[0] == "logic_entry")
        assert eitem.childCount() >= 1, "the entry has decoded routines"
        rnode = eitem.child(0)
        win.tree.setCurrentItem(rnode)                      # read-only inspect: detail shown in the inspector
        assert win._payload(rnode)[0] == "logic_node" and win.insp_body.text(), "routine detail in the inspector"
        win.tree.setCurrentItem(vitem)
        assert "verbatim fork" in win.insp_body.text(), win.insp_body.text()

        # PHASE 2b -- editable logic node: selecting a routine mounts the in-place edit panel; authoring a
        # value writes a [[logic_edit]] into the member field.toml (the amber-dot flow), a revert clears it.
        from .. import logic_edit as _LE
        win._open_editor("ALEXFORK", "logic_node", win._payload(rnode)[2])   # mount the panel (sites or empty)
        assert win.doc_host_lay.count() > 0, "logic-node edit panel mounted"
        eb_b, ents, langs = win._member_logic_inputs("ALEXFORK")
        _SAFE = {"text": "Smoke edit!", "item": 233, "gil": 7, "field": 6300}   # safe NEW per editable kind
        edit_ok = False
        for ei in range(sgrp.childCount()):
            en = sgrp.child(ei)
            if win._payload(en)[0] != "logic_entry":
                continue
            for ri in range(en.childCount()):
                rkey = win._payload(en.child(ri))[2]
                e_, t_ = int(rkey.split(":")[1]), int(rkey.split(":")[2])
                site = next((s for s in _LE.editable_effects(eb_b, e_, t_, entries=ents, lang_bodies=langs)
                             if s.group in _SAFE), None)
                if site is None:
                    continue
                win._open_editor("ALEXFORK", "logic_node", rkey)
                if site.group == "item":                        # the new item path: retarget id (+ display + qty)
                    win._commit_item_edit("ALEXFORK", e_, t_, site, _SAFE["item"], site.count_old)
                else:
                    win._commit_logic_edit("ALEXFORK", e_, t_, site, _SAFE[site.group])
                assert win._doc("ALEXFORK").data.get("logic_edit"), "authored a [[logic_edit]]"
                assert "ALEXFORK" in win._unsaved(), "authoring dirtied the member"
                win._undo()                                     # undo re-opens the panel + clears the edit
                assert not win._doc("ALEXFORK").data.get("logic_edit"), "undo removed the edit"
                assert win.doc_host_lay.count() > 0, "undo re-mounted the logic panel (not the field form)"
                win._redo()
                assert win._doc("ALEXFORK").data.get("logic_edit"), "redo restored the edit"
                win._save_logic("ALEXFORK", e_, t_)             # persist -> the row should now read "(saved)"
                assert "ALEXFORK" not in win._unsaved(), "save cleared the dot"
                assert (win._logic_pending(site, win._doc("ALEXFORK").data.get("logic_edit"))
                        == win._logic_pending(site, (win._clean.get("ALEXFORK") or {}).get("logic_edit"))), \
                    "a saved edit matches the baseline -> labeled (saved), not (unsaved)"
                win._revert_logic_site("ALEXFORK", e_, t_, site)
                win._save_logic("ALEXFORK", e_, t_)             # leave the fixture's toml clean again
                assert not win._doc("ALEXFORK").data.get("logic_edit"), "revert cleared the edit"
                edit_ok = True
                break
            if edit_ok:
                break
        vb_ok = "edited" if edit_ok else "shown"

        # PHASE 4 GUI -- author a [[logic_add]] from the Script panel: add a give_item + a show_line (both
        # dry-run-validated via build.dry_run_logic_adds), the anchor builder, revert/undo/redo, save clean.
        add_ok = False
        rkey0 = win._payload(rnode)[2]
        e0, t0 = int(rkey0.split(":")[1]), int(rkey0.split(":")[2])
        win._open_editor("ALEXFORK", "logic_node", rkey0)
        # the panel + tree now carry a per-routine 'what it does' summary / single-category hint (read-only)
        from ff9mapkit import logic_map as _LM2
        assert isinstance(win._logic_node_summary("ALEXFORK", e0, t0, eb_b, ents), str), "node summary builds"
        _lm0 = win._logic_maps.get("ALEXFORK")
        assert _lm0 and any(_LM2.node_summary(n) for n in _lm0[1].nodes), "a routine summarizes"
        assert any(_LM2.node_report(n) for n in _lm0[1].nodes), "a routine has a friendly transcript"
        # a cached map whose signature no longer matches the eb just handed in (a same-named member from a
        # DIFFERENT project, or this member's own composed .eb changing after a save elsewhere) is rebuilt,
        # not trusted -- planting an impossible signature must not survive the next lookup
        win._logic_maps["ALEXFORK"] = ((-1, -1), _LM2.LogicMap())
        assert win._logic_node("ALEXFORK", e0, t0, eb_b, ents) is not None, "a stale-signature entry was rebuilt"
        assert win._logic_maps["ALEXFORK"][0] == win._eb_sig(eb_b), "the cache now holds THIS eb's signature"
        assert win._collapsible("hdr", ["line one", "line two"]) is not None, "the disclosure widget builds"
        gi = win._build_logic_add("give_item", e0, t0, "prepend", None, [], "Potion", "1", "", "", "", "")
        assert gi == {"kind": "give_item", "entry": e0, "tag": t0, "item": "Potion"}, gi
        win._commit_logic_add("ALEXFORK", e0, t0, gi)
        assert (win._doc("ALEXFORK").data.get("logic_add") or [])[-1]["kind"] == "give_item", "authored a give_item"
        assert "ALEXFORK" in win._unsaved() and win._routine_adds("ALEXFORK", e0, t0), "dirtied + shows in rows"
        sl = win._build_logic_add("show_line", e0, t0, "prepend", None, [], "", "", "", "", "", "Bonus line!")
        assert sl["kind"] == "show_line" and sl["message"] == "Bonus line!", sl
        win._commit_logic_add("ALEXFORK", e0, t0, sl)
        assert sum(a["kind"] == "show_line" for a in win._doc("ALEXFORK").data["logic_add"]) == 1, "authored show_line"
        # the anchor builder resolves an 'after' placement to (after_op, after_nth)
        anchors = win._routine_anchors(eb_b, e0, t0)
        assert anchors, "the routine exposes anchorable instructions"
        aft = win._build_logic_add("give_gil", e0, t0, "after", anchors[0][:2], anchors, "", "", "500", "", "", "")
        assert aft["where"] == "after" and aft["after_op"] == anchors[0][0] and aft["amount"] == 500, aft
        # menu_row: the build helper assembles a dispatch-row dict (the effect payload reused, no placement keys)
        mr = win._build_menu_row(e0, t0, "118", "Get a free Potion!", "give_item", "Potion", "1", "", "", "", "")
        assert mr == {"kind": "menu_row", "entry": e0, "tag": t0, "menu_txid": 118,
                      "label": "Get a free Potion!", "effect": "give_item", "item": "Potion"}, mr
        mrm = win._build_menu_row(e0, t0, "118", "Lore", "show_line", "", "", "", "", "", "An old tale...")
        assert mrm["effect"] == "show_line" and mrm["message"] == "An old tale..." and "where" not in mrm, mrm
        assert "menu row" in win._logic_add_label(mr) and "txid 118" in win._logic_add_label(mr)
        win._undo(); win._redo()                                # checkpoint round-trips the add history
        while win._routine_adds("ALEXFORK", e0, t0):            # remove every added effect
            win._revert_logic_add("ALEXFORK", e0, t0, win._routine_adds("ALEXFORK", e0, t0)[0][0])
        assert not win._doc("ALEXFORK").data.get("logic_add"), "removed all added effects"
        win._save_logic("ALEXFORK", e0, t0)                     # leave the fixture clean
        assert "ALEXFORK" not in win._unsaved(), "save cleared the dot"
        add_ok = True

    # do-now #5: a loosely-opened campaign MEMBER detects its parent + can jump UP into the full campaign
    # (the spine made two-way). Re-open the early IC campaign (still on disk) to grab a real member path.
    assert win.open_campaign(d / "campaign.toml")
    _memberp = win.member_paths["IC_ENT"]
    assert win.open_field(_memberp) and win._loose, "opened a campaign member as a standalone field"
    assert win._loose_parent[0] is not None and win._loose_parent[1] == "IC_ENT", win._loose_parent
    win.tree.setCurrentItem(win._member_items[win._loose])             # select it -> the Inspector offers the jump
    assert 'href="openparent"' in win.insp_body.text(), win.insp_body.text()
    win._open_parent_campaign()
    assert win.plan is not None and win._loose is None, "the upward jump opened the parent campaign"
    assert win._payload(win.tree.currentItem())[1] == "IC_ENT", "and kept us on the same field"
    # a TRULY standalone field (no parent campaign) shows no jump
    assert win.open_field(af) and win._loose_parent[0] is None, "a standalone field has no parent campaign"
    # do-now #6: an Import fork auto-opens the project it wrote (here, the dir holding the IC campaign.toml) --
    # the Import->author handoff in one step instead of 'now go open it on Build & Deploy'.
    win._close_project()
    win._import_forked(d)
    assert win.plan is not None and win.campaign_path == d / "campaign.toml", "an Import fork auto-opens its campaign"
    # do-now #7: Story State annotates custom-band bits with the OPEN project's authored [[flag]] names. A
    # named [[flag]] index is an ABSOLUTE bit (no flag-window offset), so the resolver is a pure identity map.
    _fdir = Path(tempfile.mkdtemp())
    _ff = _fdir / "FLAGFIELD.field.toml"
    _ff.write_text('[field]\nid = 4055\nname = "FLAGFIELD"\narea = 12\n\n[[flag]]\nname = "got_sword"\nindex = 8720\n',
                   encoding="utf-8")
    assert win.open_field(_ff) and win._project_flag_names() == {8720: "got_sword"}, win._project_flag_names()
    from .. import flags as _flags
    _fb = bytearray(2048); _fb[8720 >> 3] |= 1 << (8720 & 7)
    _frep = _flags.decode_gEventGlobal(bytes(_fb))
    assert "8720=got_sword" in _flags.render_report(_frep, names=win._project_flag_names())
    # robustness: just VIEWING Story State re-reads the open project's flags (no open/edit-order dependence)
    win.tabs.setCurrentWidget(win.story_state)
    assert win.story_state.flag_names == {8720: "got_sword"}, win.story_state.flag_names
    win.tabs.setCurrentWidget(win.editor_page)
    win._close_project()
    assert win.story_state.flag_names == {}, "Close drops the authored-flag annotation"

    # live re-theming: every palette swaps in without error + re-tints the chrome; the settings commands exist
    from ..editor.theme import THEMES as _THEMES
    for _mode in _THEMES:
        win.retheme(pick_palette(_mode))
        assert win.pal is _THEMES[_mode], _mode
    win.retheme(pick_palette("auto"))                  # back to the OS-derived default
    _labels = {c[0] for c in win._command_index()}
    assert {"Preferences…", "About Dream World IX", "Check for updates…"} <= _labels, _labels

    print(f"workspace shell smoke ok: campaign>field tree ({len(names)} members) + Map document, lazy "
          f"objects, breadcrumb, EDITOR forms (NPC+field+party+startup+player round-trip, camera entry_settle "
          f"apply/off) + cutscene/choice sub-editors + "
          f"catalog picker (+ scene-id) + Open Field (standalone authored) + Save docs (Story State SC "
          f"{win.story_state.reports[0][1].scenario_counter} + Item/Equip gil "
          f"{win.item_equip.targets[0]['report'].gil}) + Battle doc (encounter/enemy + save round-trip + "
          f"ai_phase/ai_patch/seq_patch forms + Browse-sites fill + Remove-selected + fork-battle auto-open + "
          f"install-list browse) + ADD list items (NPC/gateway/choice/FLAG section + band-lint) + UNDO/REDO "
          f"(form/add/delete/cutscene + redo-invalidation) + New Field/Campaign + Add-field "
          f"({_newcamp_members} blank members) + Build/Deploy + Import docs (verbatim default + re-authorable + region-fork dry-run/fork + FF9-region catalog, argv-built) + Info Hub "
          f"LIBRARY (sectioned + detail pane) + INSPECTOR (rollup + clickable cross-refs + encounter->Battle jump) + "
          f"persistent CHIP names the SELECTED node's type (hub/journey/campaign/field) + breadcrumb truthful "
          f"per-tab (content/battle/save/build) + distinct hub/journey SVG type icons + type tooltips + Close-to-empty + "
          f"drilled-in Open-Field escape + 'Start here' HOME (entry points as buttons + 'currently editing' + "
          f"provenance-clean Get-started checklist -> fork your own field, goes-away law + Hide/Show + "
          f"one-accent lede handoff) + "
          f"loose-field->parent-campaign upward jump + battle.toml/Import fork pre-aim+auto-open Build&Deploy + JOURNEY mode "
          f"(open/lint/overview/drill-in/RECONCILE entry+links from forks/ADD region to arc/base-party seed/player tuning + VISIBLE per-journey action row + clickable seed/tuning) + VERBATIM logic-map subtree + in-place edit panel "
          f"({vb_ok or 'fixture-skipped'}) + [[logic_add]] authoring "
          f"({'add/show_line/anchor/menu_row/revert' if (_fix.exists() and add_ok) else 'fixture-skipped'}) "
          f"+ MODELS tab (catalog browser + filters + detail + glb/anim/mint/reskin actions + deployed "
          f"inventory + .glb drop) + [[playable]] form (flat keys; nested ability kit survives a save) "
          f"+ CO-OP tab (host/join/bridge + PLAY STYLE group: battle slots/wait cap/ghost outfit/"
          f"follow-host -> the CLI's flags + valid ini keys) "
          f"+ Ctrl-K palette, Problems panel ({nprob} rows) + CONSOLE {console_ok} (no docks); QProcess wired "
          f"+ live theme switch ({len(_THEMES)} palettes) + Preferences/About commands")


def _pin_smoke_config():
    """Point every per-user CONFIG file (prefs.json, update_check.json, ...) at a scratch COPY for the
    --smoke run, and return the undo. The smoke writes prefs as it goes -- it flips Guided on, aims Build &
    Deploy at "test", records MRU rows -- and each of those landed in the developer's real prefs.json.

    A COPY of the real files, not an empty dir: an empty config dir falls through to factory defaults,
    and then the smoke can no longer prove it does not depend on the machine it runs on (the fence in
    test_workspace_smoke builds a hostile prefs.json for exactly that). Read the user's state, write none.
    The pin is the ONE seam every config path resolves through (`provision._user_dir("config")`, the same
    one the root conftest and tools/gui_snap pin), set before anything reads a pref."""
    import shutil
    import tempfile
    real = provision._user_dir
    scratch = Path(tempfile.mkdtemp(prefix="ff9ws_smoke_config_"))
    try:
        src = real("config")
        if src.is_dir():
            for f in src.glob("*.json"):
                shutil.copy2(f, scratch / f.name)
    except OSError:
        pass                                           # unreadable real config: the smoke runs on defaults
    provision._user_dir = lambda sub: scratch if sub == "config" else real(sub)

    def undo():
        provision._user_dir = real
        shutil.rmtree(scratch, ignore_errors=True)
    return undo


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    smoke = "--smoke" in argv
    if smoke:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")     # deterministic: no worker threads headless
        os.environ.setdefault("FF9MAPKIT_NO_ROOM_AUTOLOAD", "1")   # ...and no room read off the install
        undo = _pin_smoke_config()                           # BEFORE anything below reads a pref
        try:
            _main(argv, smoke)
        finally:
            undo()
        return
    _main(argv, smoke)


def _main(argv, smoke):
    app = QApplication.instance() or QApplication([])
    app.setWindowIcon(_app_icon())                 # so dialogs/taskbar inherit our icon, not Qt's default
    pal = pick_palette("dark" if smoke else prefs.theme())
    _apply_app_theme(app, pal)                     # Fusion + a theme QPalette, BEFORE any widget exists
    win = Workspace(pal)
    if smoke:
        _smoke(win)
        return
    # BEFORE show(), not after. Motion is opt-in and every helper is a synchronous no-op-to-end-state while
    # it is off -- so anything that animates ON FIRST PAINT (the hero's signet drawing itself) would have
    # silently snapped to its end state for every user, forever, and looked exactly like a bug that wasn't
    # there. The --smoke path returns above and never reaches this, so it still gets instant end-states.
    anim.configure(prefs.motion())                 # motion is opt-in: OFF everywhere until this production line
    win.show()
    app.processEvents()                            # deliver the expose/paint NOW: restoring a big journey
                                                   # below can take seconds, and until exec() nothing else
                                                   # paints -- the app must LOOK started before it loads
    win.startup_update_flow()                      # first-run opt-in + quiet once-a-day PyPI check (not under --smoke)
    if prefs.restore_session():                    # default ON: pick up where the last session left off
        app.setOverrideCursor(Qt.CursorShape.WaitCursor)   # the painted-but-frozen restore window is WORKING
        try:
            win.restore_last_session()             # no-ops on an empty recent list -> newcomers untouched
        except Exception:                          # noqa: BLE001  (a broken project must not block launch)
            pass
        finally:
            app.restoreOverrideCursor()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
