"""The monochrome SVG icon family (Phase 8 — iconography).

A small, self-authored ("dwix") icon set drawn in the Lucide idiom: a 24×24 viewBox,
2px round-capped / round-joined strokes, geometric shapes. It is authored here (not
vendored) on purpose:

* **Zero license/attribution burden** — nothing is copied from an external set, so there
  is no third-party notice to ship or path data to keep in sync.
* **Guaranteed-correct geometry** — the shapes are primitives we control, not coordinates
  transcribed from a font/atlas that could drift or mis-copy.
* **Every criterion the icon question (Q5) asked for** — a *real* vector set that tints
  uniformly from the theme tokens, stays crisp at any DPI, and survives high-contrast mode,
  rather than the ASCII/unicode/emoji glyphs it replaces.

**Rendering.** Each entry is the inner SVG markup; the family is drawn ``fill="none"
stroke="currentColor"`` (2px round) with individual *filled* shapes overriding to
``fill="currentColor" stroke="none"``. The literal token ``currentColor`` is substituted
with the requested hex before the markup reaches :class:`QSvgRenderer` (QtSvg does not
resolve ``currentColor`` itself), so one source drawing paints in any token colour. The
result is painted onto a device-pixel-ratio-aware :class:`QPixmap` and cached per
``(name, hex, px, dpr)`` — a tree of hundreds of rows shares a handful of pixmaps, and a
live theme switch simply renders a fresh set under the new colours.

**Which ratio.** Never the PRIMARY screen's: on a mixed-DPI desktop that is the wrong ratio
for every window on the other monitor (blurred if it is denser, wasted if it is not).
:func:`icon` carries one render per ratio among the connected screens (:func:`screen_dprs`),
so Qt hands each widget the exact one for the screen it is on, and a move between monitors
costs nothing. A label's pixmap is a single render, so :func:`set_label_icon` draws it at the
LABEL's own ratio and re-draws it when the label is shown or its window's ratio changes.
:func:`pixmap` takes the ratio from ``widget=`` (or ``dpr=``); without either it falls back
to Qt's documented "target unknown" answer, the highest ratio on the system.

The module is import-safe without a running ``QApplication`` (the render functions need
one, like any Qt pixmap work, but importing/enumerating the set does not).
"""

from __future__ import annotations

import math
from typing import NamedTuple

import shiboken6
from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QObject, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QGraphicsItem

_VIEW = 24  # the shared viewBox all drawings use

# name -> inner SVG markup. Outlines inherit the root stroke; filled shapes opt in with
# fill="currentColor" stroke="none". Keep every drawing inside the 24×24 box with ~2u of
# optical padding so nothing clips when scaled down to 12–16px.
_ICONS: dict[str, str] = {
    # ---- domain TYPES (tree nodes / Home rows / breadcrumb) ----
    # journey — the whole arc / the front door: a start flag.
    "journey": '<path d="M6 21V4"/><path d="M6 4h11l-2 4 2 4H6"/>',
    # campaign — a connected chain of fields: stacked layers.
    "campaign": '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/>',
    # field — one pre-rendered screen: a framed picture.
    "field": '<rect x="3" y="4" width="18" height="16" rx="2"/>'
             '<circle cx="8.5" cy="9.5" r="1.6"/><path d="M21 15l-5-4-8 6"/>',
    # hub — the World-Hub / journeys root: a grid of slots.
    "hub": '<rect x="3" y="3" width="7" height="7" rx="1.3"/>'
           '<rect x="14" y="3" width="7" height="7" rx="1.3"/>'
           '<rect x="3" y="14" width="7" height="7" rx="1.3"/>'
           '<rect x="14" y="14" width="7" height="7" rx="1.3"/>',
    # bare — a single-field journey leaf (warps straight to a field): a target.
    "bare": '<circle cx="12" cy="12" r="8"/>'
            '<circle cx="12" cy="12" r="2.4" fill="currentColor" stroke="none"/>',
    # save — a game save file: a floppy disk.
    "save": '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>'
            '<path d="M17 21v-8H7v8"/><path d="M7 3v5h7"/>',
    # battle — a referenced fight scene: a shield.
    "battle": '<path d="M12 3l7 3v5c0 4.2-3 7.4-7 9-4-1.6-7-4.8-7-9V6l7-3z"/>',
    # object — a generic thing inside a field (NPC / gateway / marker): a neutral rounded node.
    "object": '<rect x="5" y="5" width="14" height="14" rx="3.5"/>',
    # script — the verbatim .eb logic subtree: a lined document.
    "script": '<rect x="5" y="3" width="14" height="18" rx="2"/>'
              '<path d="M9 8h6M9 12h6M9 16h3"/>',
    # ---- extra domain glyphs ----
    # chocobo — the Hot & Cold minigame (was a color emoji): a feather.
    "chocobo": '<path d="M20 4C11 4 6 9 6 15v3l-2 2"/><path d="M16 8L4 20"/><path d="M17 15H9"/>',
    # a Blender-placed spatial object (was a color pin emoji): a map pin.
    "pin": '<path d="M12 21s7-6.3 7-11a7 7 0 1 0-14 0c0 4.7 7 11 7 11z"/>'
           '<circle cx="12" cy="10" r="2.4"/>',
    # ---- toolbar / chrome ----
    "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/>',
    # settings / preferences: three sliders.
    "settings": '<path d="M4 7h16"/><path d="M4 12h16"/><path d="M4 17h16"/>'
                '<circle cx="8" cy="7" r="2.3" fill="currentColor" stroke="none"/>'
                '<circle cx="16" cy="12" r="2.3" fill="currentColor" stroke="none"/>'
                '<circle cx="10" cy="17" r="2.3" fill="currentColor" stroke="none"/>',
    # deploy / ship: a rocket.
    "rocket": '<path d="M12 3c3 2.2 5 5.8 5 9.5L14.5 15h-5L7 12.5C7 8.8 9 5.2 12 3z"/>'
              '<circle cx="12" cy="10" r="1.6" fill="currentColor" stroke="none"/>'
              '<path d="M9.5 15L7.5 20l3-1.4M14.5 15l2 5-3-1.4"/>',
    # status marks -- DISTINCT SHAPES (not colour-alone): error=circle-x, warn=triangle-!, ok=circle-check,
    # info=circle-i, so severity is legible in greyscale / to a colour-blind user (WCAG 1.4.1).
    "alert-error": '<circle cx="12" cy="12" r="9"/><path d="M15 9l-6 6M9 9l6 6"/>',
    "alert-warn": '<path d="M12 3.5l9 15.5H3z"/><path d="M12 9.5v4.5"/><path d="M12 17.2v.3"/>',
    "alert-ok": '<circle cx="12" cy="12" r="9"/><path d="M8 12.4l2.6 2.6L16 9.2"/>',
    "alert-info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.2"/><path d="M12 7.8v.3"/>',
    # a job is running (the busy crumb-Deploy button wears this, muted): an hourglass.
    "hourglass": '<path d="M6 3h12"/><path d="M6 21h12"/>'
                 '<path d="M8 3v3l4 6 4-6V3"/><path d="M8 21v-3l4-6 4 6v3"/>',
    "chevron-right": '<path d="M9 6l6 6-6 6"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
    # ---- workspace RAIL groups ----
    "home": '<path d="M3 11l9-8 9 8"/><path d="M5 9.4V20h14V9.4"/>',
    # (the rail now wears field / pin / battle / assets / play; author + state are kept for
    # their old call sites' sake and the icon fence.)
    # author: a pencil.
    "author": '<path d="M4 20l1-4L16 5l3 3L8 19l-4 1z"/><path d="M14 7l3 3"/>',
    # assets (Models / Sounds): a package.
    "assets": '<path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><path d="M3.3 7.5l8.7 5 8.7-5"/>'
              '<path d="M12 12.5V21"/><path d="M7.5 4.5l9 5"/>',
    # state (the save layer): a database.
    "state": '<ellipse cx="12" cy="5.5" rx="8" ry="3"/>'
             '<path d="M4 5.5v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>'
             '<path d="M4 11.5v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    "download": '<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M5 20h14"/>',
    # The transport family (the Behavior tab's tick-stepper) — SVG, never the unicode
    # media glyphs: U+23F1/U+23F8 fall back to the Windows EMOJI face and render as
    # dark colour blobs (snap-caught on the sim strip's timer readout).
    "play": '<path d="M8 5.5l11 6.5-11 6.5V5.5z"/>',
    "pause": '<path d="M8 5v14"/><path d="M16 5v14"/>',
    "reset": '<path d="M5.5 9A8 8 0 1 1 4 13"/><path d="M5.5 4v5H10"/>',
    # stop (the Sounds tab's audio transport — Reset is "rewind to the still", this is "silence").
    "stop": '<rect x="6.5" y="6.5" width="11" height="11" rx="1.5"/>',
    # stopped — a job the author STOPPED (the Jobs menu's verdict row, beside alert-ok / alert-error): the
    # status family's ring around the transport's square, filled so it holds at 16px. Was U+23F9, which
    # painted as a colour emoji deaf to the menu's ink.
    "stopped": '<circle cx="12" cy="12" r="9"/>'
               '<rect x="8.6" y="8.6" width="6.8" height="6.8" rx="1" fill="currentColor" stroke="none"/>',
    # sound (the Sounds tab): a beamed pair of notes.
    "sound": '<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/>'
             '<circle cx="16.5" cy="16" r="2.5"/>',
    # summon (the Summons tab): a four-point star, the flash a summon arrives in.
    "summon": '<path d="M12 3l2.2 6.6 6.3 2.4-6.3 2.4L12 21l-2.2-6.6L3.5 12l6.3-2.4L12 3z"/>',
    # edit (the Cutscene accordion's unfold affordance) — SVG, never U+270E: the pencil
    # codepoint falls back to a legacy bitmap-ish font on Windows and renders as a pixelly
    # smudge (playtest-caught on the Settings toggle).
    "pencil": '<path d="M17 3.5a2.6 2.6 0 0 1 3.7 3.7L8 19.9 3.5 21l1.1-4.5L17 3.5z"/>'
              '<path d="M14.5 6l3.7 3.7"/>',

    # ---- THE FIELD'S OWN ROWS: one glyph per KIND of thing in a field (the project tree) ----
    # Every row under a field used to wear "object" -- a rounded square, which at 16px beside a label
    # reads as an UNTICKED CHECKBOX, twenty times over. A glyph per kind makes the column a set of
    # landmarks instead: you find "Gateways" by its door before you read the word. Drawn to survive
    # 16px: one silhouette each, no detail finer than the 2px stroke.
    # identity (the Field row): a tag.
    "tag": '<path d="M3.5 12.3V4.5h7.8l9.2 9.2-7.8 7.8-9.2-9.2z"/>'
           '<circle cx="8" cy="9" r="1.3" fill="currentColor" stroke="none"/>',
    # camera: a body, a lens.
    "camera": '<path d="M4 8h3.2l1.6-2.5h6.4L16.8 8H20v11H4V8z"/><circle cx="12" cy="13.3" r="3.2"/>',
    # dialogue: a speech bubble with its tail.
    "speech": '<path d="M4 5h16v11h-9l-5 4v-4H4V5z"/>',
    # cutscene: a clapperboard.
    "clapper": '<path d="M4 10h16v9.5H4V10z"/><path d="M4 10l1.6-5 14.2 1.7L20 10"/>'
               '<path d="M9.2 5.5L10 9.6"/><path d="M14.4 6.1l.8 3.7"/>',
    # party: two people.
    "people": '<circle cx="9" cy="8.5" r="3"/><path d="M3 19.5c0-3.3 2.7-6 6-6s6 2.7 6 6"/>'
              '<path d="M15.5 6a2.7 2.7 0 0 1 0 5.2"/><path d="M17.5 13.8c2 .8 3.5 2.9 3.5 5.7"/>',
    # startup beat: a bookmark (the story's place, asserted at load).
    "bookmark": '<path d="M7 3.5h10V21l-5-4.2L7 21V3.5z"/>',
    # NPC: one person.
    "person": '<circle cx="12" cy="8" r="3.6"/><path d="M4.8 20.5c0-4 3.2-7.2 7.2-7.2s7.2 3.2 7.2 7.2"/>',
    # prop: a crate.
    "crate": '<rect x="4" y="5" width="16" height="14" rx="1.5"/><path d="M4 9.7h16"/><path d="M4 14.3h16"/>',
    # gateway: a door in its frame, with a knob.
    "door": '<path d="M6.5 20.5V4h11v16.5"/><path d="M3.5 20.5h17"/>'
            '<circle cx="14.3" cy="12.6" r="1" fill="currentColor" stroke="none"/>',
    # event: a bolt (something fires when you step in).
    "bolt": '<path d="M13 3L5.5 13.5H11L10 21l8.5-10.5H13L13 3z"/>',
    # surface: floor tiles. (Two footprints were tried first: at 16px they read as a percent sign.)
    "tiles": '<rect x="4" y="4" width="16" height="16" rx="1.5"/><path d="M4 12h16"/><path d="M12 4v16"/>',
    # chest: a domed lid over a box, with its clasp.
    "chest": '<path d="M4 11V9a4 4 0 0 1 4-4h8a4 4 0 0 1 4 4v2"/>'
             '<rect x="4" y="11" width="16" height="8.5" rx="1"/><path d="M12 11v3.2"/>',
    # story flag: a pennant (NOT the journey's swallow-tail flag, which is a different thing).
    "pennant": '<path d="M6 21V3.5"/><path d="M6 4.5l12.5 4.3L6 13.2"/>',
    # marker: a crosshair (a named spot on the floor).
    "crosshair": '<circle cx="12" cy="12" r="3.4"/><path d="M12 3v4"/><path d="M12 17v4"/>'
                 '<path d="M3 12h4"/><path d="M17 12h4"/>',
    # choice: a short menu of options.
    "options": '<circle cx="5.5" cy="7" r="1.4" fill="currentColor" stroke="none"/><path d="M10 7h10"/>'
               '<circle cx="5.5" cy="12" r="1.4" fill="currentColor" stroke="none"/><path d="M10 12h10"/>'
               '<circle cx="5.5" cy="17" r="1.4" fill="currentColor" stroke="none"/><path d="M10 17h10"/>',
    # effect (a particle effect): a burst.
    "burst": '<path d="M12 3.5v4.2"/><path d="M12 16.3v4.2"/><path d="M3.5 12h4.2"/><path d="M16.3 12h4.2"/>'
             '<path d="M6 6l2.9 2.9"/><path d="M15.1 15.1L18 18"/><path d="M18 6l-2.9 2.9"/>'
             '<path d="M8.9 15.1L6 18"/>',
    # playable character: a person, plus.
    "person-plus": '<circle cx="9.5" cy="8" r="3.4"/><path d="M3 20c0-3.6 2.9-6.6 6.5-6.6 1.5 0 2.8.5 3.9 1.3"/>'
                   '<path d="M18 14v6"/><path d="M15 17h6"/>',
}


def names() -> list[str]:
    """Every icon name in the family (used by the parity test)."""
    return sorted(_ICONS)


def _svg_bytes(name: str, hex_color: str) -> bytes:
    body = _ICONS[name]
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_VIEW} {_VIEW}" '
        f'fill="none" stroke="currentColor" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    return svg.replace("currentColor", hex_color).encode("utf-8")


def screen_dprs() -> tuple[float, ...]:
    """Every distinct device pixel ratio among the connected screens, ascending -- the renders an
    :func:`icon` carries. ``(1.0,)`` without an application or a screen."""
    app = QApplication.instance()
    try:
        got = {round(float(s.devicePixelRatio()), 4) for s in app.screens()} if app is not None else set()
    except Exception:  # noqa: BLE001 -- a headless/offscreen probe must never raise
        got = set()
    return tuple(sorted(got)) or (1.0,)


def _dpr(widget=None) -> float:
    """The ratio to render at: ``widget``'s own (the screen its window is on) when one is given; else
    the highest ratio on the system -- Qt's answer when the target window is unknown, and the one that
    is never upscaled into blur."""
    if widget is not None:
        try:
            return float(widget.devicePixelRatioF())
        except Exception:  # noqa: BLE001 -- a dying widget must not take the caller down with it
            pass
    app = QApplication.instance()
    try:
        return float(app.devicePixelRatio()) if app is not None else 1.0
    except Exception:  # noqa: BLE001 -- a headless/offscreen probe must never raise
        return 1.0


_PIX_CACHE: dict[tuple, QPixmap] = {}


def pixmap(name: str, color: str, size: int = 16, *, widget=None, dpr: float | None = None) -> QPixmap:
    """Render ``name`` tinted ``color`` (``#rrggbb``) at a logical ``size`` px, crisp at the device
    pixel ratio of ``widget``'s screen (or the explicit ``dpr``). Cached per ratio; safe to call per
    row. A pixmap is ONE ratio: a QLabel should take :func:`set_label_icon` instead, which follows its
    label across screens, and a button :func:`icon`, which carries every screen's ratio."""
    d = float(dpr) if dpr is not None else _dpr(widget)
    key = (name, color.lower(), size, d)
    cached = _PIX_CACHE.get(key)
    if cached is not None:
        return cached
    phys = max(1, round(size * d))
    img = QImage(phys, phys, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(_svg_bytes(name, color))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(p)
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(d)
    _PIX_CACHE[key] = pm
    return pm


def icon(name: str, color: str, size: int = 16, *, selected: str | None = None, active: str | None = None,
         dot: str | None = None, mark: str | None = None) -> QIcon:
    """A :class:`QIcon` of ``name`` tinted ``color`` at ``size`` px, carrying one render per screen
    ratio (:func:`screen_dprs`): Qt picks the one for the screen the widget is on, so a toolbar on a
    150% monitor and a dialog on a 100% one are both drawn 1:1. ``selected`` adds a Selected-mode tint
    (the tree's highlighted row); ``active`` an Active-mode tint (a QMenu draws the row under the pointer
    in Active mode, on the accent: the Jobs menu's verdict shapes); ``dot`` / ``mark`` composite
    :func:`with_corner_dot` / :func:`with_corner_mark` in that colour onto every render."""
    ic = QIcon()
    for d in screen_dprs():
        ic.addPixmap(_marked(name, color, size, d, dot, mark), QIcon.Mode.Normal)
        if selected is not None:
            ic.addPixmap(_marked(name, selected, size, d, dot, mark), QIcon.Mode.Selected)
        if active is not None:
            ic.addPixmap(_marked(name, active, size, d, dot, mark), QIcon.Mode.Active)
    return ic


def _marked(name, color, size, dpr, dot, mark) -> QPixmap:
    pm = pixmap(name, color, size, dpr=dpr)
    if dot:
        pm = with_corner_dot(pm, dot)
    if mark:                                    # top-right and a triangle: never the unsaved dot
        pm = with_corner_mark(pm, mark)
    return pm


class Glyph(NamedTuple):
    """An icon not yet rendered: what a host that builds the LABEL itself is handed instead of a pixmap
    (``widgets.empty_state``), so the render can happen at that label's own ratio."""
    name: str
    color: str
    size: int = 16


def _event_type(name: str, qevent=QEvent):
    """``qevent.Type.<name>``, or None when this Qt has no such event type. An event handler that names
    a NEWER type directly raises on EVERY event it is handed -- including the ones a widget gets while
    it is being built -- so a member that is newer than the oldest supported Qt is looked up here, once."""
    return getattr(qevent.Type, name, None)


# QEvent.DevicePixelRatioChange arrived in Qt 6.6, and the gui extra allows PySide6 6.5. On 6.5 this is
# None and nothing matches it: icons then follow a ratio only when their label is shown (the Show path).
DPR_CHANGE = _event_type("DevicePixelRatioChange")


def is_dpr_change(event) -> bool:
    """True for a widget's DevicePixelRatioChange (its window moved to a monitor of another ratio, or that
    monitor's scale changed); always False on a Qt that has no such event. The ONE place an event handler
    asks this -- never ``QEvent.Type.DevicePixelRatioChange`` itself (a fence holds every module to it)."""
    return DPR_CHANGE is not None and event.type() == DPR_CHANGE


_LABEL_SPEC = "dwixIconSpec"                   # dynamic properties on a label that set_label_icon keeps
_LABEL_DPR = "dwixIconDpr"


class _LabelRatioKeeper(QObject):
    """One shared event filter: re-renders a kept label's icon when the label is shown (its window, and
    so its screen, may differ from when the pixmap was made) and when its window's ratio changes."""

    def eventFilter(self, obj, event):           # noqa: N802 (Qt override)
        if event.type() == QEvent.Type.Show or is_dpr_change(event):
            _sync_label(obj)
        return False


_KEEPER: _LabelRatioKeeper | None = None


def _keeper() -> _LabelRatioKeeper:
    global _KEEPER
    if _KEEPER is None or not shiboken6.isValid(_KEEPER):
        _KEEPER = _LabelRatioKeeper(QApplication.instance())   # the app owns it: it outlives every label
    return _KEEPER


def set_label_icon(label, name: str, color: str, size: int = 16) -> None:
    """Show icon ``name`` (tinted ``color``, ``size`` logical px) on ``label`` at the LABEL's own device
    pixel ratio, and keep it so: shown on another screen, or its window moved to a monitor of another
    ratio, the label renders again (the cache keys on the ratio, so that is a new entry, never a stale
    one). Calling it again with a new colour is a live re-tint."""
    label.setProperty(_LABEL_SPEC, f"{name}\n{color}\n{int(size)}")
    label.installEventFilter(_keeper())         # installing twice keeps one filter (Qt de-duplicates)
    _sync_label(label, force=True)


def _sync_label(label, force: bool = False) -> None:
    spec = label.property(_LABEL_SPEC)
    if not spec:
        return
    name, color, size = str(spec).split("\n")
    d = _dpr(label)
    if not force and label.property(_LABEL_DPR) == d:
        return
    label.setProperty(_LABEL_DPR, d)
    label.setPixmap(pixmap(name, color, int(size), dpr=d))


_DOT_K = 0.19          # the dot's radius as a fraction of the icon's logical width
_DOT_PAD = 1.0         # the transparent halo around it, so it reads ON the glyph rather than IN it


def with_corner_dot(base: QPixmap, dot_color: str) -> QPixmap:
    """Return a copy of ``base`` with a small filled status dot in the bottom-right corner
    (a transparent halo keeps it legible over the glyph). Used to fold the tree's unsaved-changes
    indicator onto a type icon without stealing the icon slot.

    KEYLINE. This was `r = w * 0.30` with an `int()`-truncated 1px halo, and it did not annotate the glyph
    -- it ATE it. At w=16 the dot plus its halo spanned 11.6px of a 16px icon: **72% of the icon's width**,
    punched out of the bottom-right corner. `field` became an amber blob with a fragment of a frame
    attached; `hub` lost two of its four squares; `chocobo`'s feather was bisected. On the row you are
    editing -- the indicator destroyed the identity of the thing it was reporting on.

    0.19 puts the dot at 6.1px across at w=16 and keeps the glyph readable underneath it.

    THE `int()` IS NOT A ROUNDING DETAIL, IT IS THE BUG'S OTHER HALF. `int(cx - r - 1)` truncates toward
    zero on the origin and `int((r + 1) * 2)` truncates the extent, so the halo lost up to a pixel on each
    side and landed asymmetrically -- and at 0.19 the pad is the whole margin, so truncation would eat it
    outright. QRectF keeps the sub-pixel geometry the antialiaser needs, and is what makes the halo a
    clean 1px ring at w=16 AND w=24 at any dpr rather than a ragged edge that happens to look fine at one.

    ONLY THE RENDER CAUGHT THIS, and it is worth knowing why the obvious measurement cannot: the punch-out
    CLEARS and the dot then FILLS, so every destroyed pixel comes back with alpha 255. An "is this pixel
    still ink?" test therefore counts the amber dot as surviving glyph and reports 98% kept. Ask what
    COLOUR survived, or look at it at 10x. (evidence/keyline_dot_before.png / _after.png.)
    """
    pm = QPixmap(base.size())
    pm.setDevicePixelRatio(base.devicePixelRatio())
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.drawPixmap(0, 0, base)
    w = base.width() / base.devicePixelRatio()
    r = w * _DOT_K
    cx = cy = w - r
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 0))     # transparent punch-out ring so the dot reads on any glyph
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    p.drawEllipse(QRectF(cx - r - _DOT_PAD, cy - r - _DOT_PAD,
                         (r + _DOT_PAD) * 2, (r + _DOT_PAD) * 2))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    p.setBrush(QColor(dot_color))
    p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
    p.end()
    return pm


_MARK_K = 0.44          # the problem mark's side, as a share of the icon: 7px of a 16px icon


def with_corner_mark(base: QPixmap, color: str) -> QPixmap:
    """Return a copy of ``base`` with a small filled TRIANGLE in the TOP-right corner: "this row has a
    problem". The unsaved dot owns the BOTTOM-right corner and is round, so the two are told apart by
    place and by shape as well as by what they sit on, and one row can wear both. The keyline rules are
    :func:`with_corner_dot`'s: a punched transparent halo so it reads over any glyph, and sub-pixel
    geometry (no ``int()``), so the halo is one clean ring at any size and dpr."""
    pm = QPixmap(base.size())
    pm.setDevicePixelRatio(base.devicePixelRatio())
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.drawPixmap(0, 0, base)
    w = base.width() / base.devicePixelRatio()
    s = w * _MARK_K
    tri = QPolygonF([QPointF(w - s / 2.0, 0.0), QPointF(w, s * 0.9), QPointF(w - s, s * 0.9)])
    halo = QPen(QColor(0, 0, 0, 0), _DOT_PAD * 2.0)
    halo.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(halo)
    p.setBrush(QColor(0, 0, 0, 0))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    p.drawPolygon(tri)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawPolygon(tri)
    p.end()
    return pm


def clear_cache() -> None:
    """Drop the pixmap cache. Spent by the Workspace when the SET of screen ratios changes (a monitor
    plugged in mid-session, a monitor's scale changed): the renders at ratios no screen has any more
    are garbage, and every icon is then rebuilt for the new set. A move between existing monitors needs
    none of this (the ratio is part of the key), and nor does a theme switch (a new colour is a new key)."""
    _PIX_CACHE.clear()
    _URI_CACHE.clear()


# ======================================================================== PICTOGRAMS IN TEXT
# THE NO-EMOJI RULE (memory feedback-no-emoji-glyphs-svg-icons): a character Windows draws from Segoe UI
# Emoji -- the warning sign U+26A0 above all, then U+23F9, U+2328, U+2694 -- paints as a COLOUR BITMAP that
# ignores the text's ink: an orange-and-black triangle on every ground, unreadable on dark ones. A native
# census of the app's own literals found exactly those (tests/test_gui_no_emoji.py holds them there). The
# cure is never a different glyph; it is one of these three mechanisms, by where the text lives:
#
#   * RICH TEXT (a QLabel/QTextEdit fed HTML)        -> inline_img(name, ink, widget): an <img> of the shape.
#   * PLAIN-TEXT status line / notice / hint (QLabel) -> widgets.state_mark(label): the label's own `state`
#     ("warn" / "error") puts the mark before its first line, so the WORDS stay plain (screen readers read
#     the live text). widgets.notice / LineNote / ClampLabel wear it from birth; widgets.set_state installs it on
#     every QLabel it drives (widgets.no_state_mark opts one out).
#   * CANVAS text (QGraphicsSimpleTextItem)          -> mark_text_item(item, name): a mark beside the label.
#
# All three size the mark from the TEXT's own font (so it follows the CALIBRE dial) with the one rule below,
# and draw it at the device pixel ratio it lands on.


def text_icon_px(font) -> int:
    """The logical px of a pictogram that sits IN a line of ``font``'s text: the CAPITALS' band, centred.

    One rule for every text mark (inline <img>, a label's state mark, a canvas label's mark): the box runs
    from one descent above the cap line to one descent below the baseline -- ``capHeight + 2 * descent``.
    Bottom-aligned on the line (where the line's own descent ends), its centre then lands ON the capitals'
    centre, and it is shorter than the line, so an inline image never grows the line it sits in (capped at
    the line height for a font whose capitals plus descent outrun its ascent). Measured natively, Segoe UI
    14/18/21 px (the 100/125/150 rungs): 17/22/25 px, the warning triangle inside (the 24-box drawings carry
    ~2u of optical padding) a little taller than the capitals and on their centre to a pixel. The first cut
    was the whole line box (18/23/27): it sat the triangle 2px HIGH at 150%, because a line box is centred
    on ascent+descent, not on the capitals the eye reads."""
    fm = QFontMetricsF(font)
    return max(8, min(int(fm.height()), round(fm.capHeight() + 2 * fm.descent())))


def text_icon_gap(px: int) -> int:
    """The air between a mark and the words after it: ~0.3 of the mark, never under 3px."""
    return max(3, round(px * 0.3))


_URI_CACHE: dict[tuple, str] = {}


def png_uri(name: str, color: str, size: int, dpr: float) -> str:
    """``data:image/png;base64,...`` of :func:`pixmap` (physical pixels: ``size * dpr``). Cached per key."""
    key = (name, color.lower(), int(size), round(float(dpr), 4))
    got = _URI_CACHE.get(key)
    if got is None:
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        pixmap(name, color, int(size), dpr=dpr).toImage().save(buf, "PNG")
        buf.close()
        got = "data:image/png;base64," + bytes(ba.toBase64()).decode("ascii")
        _URI_CACHE[key] = got
    return got


def inline_img(name: str, color: str, widget, *, font=None) -> str:
    """THE way a RICH-TEXT sink shows a pictogram: an ``<img>`` tag of icon ``name`` tinted ``color``, sized
    to the text it sits in, for the HTML of ``widget`` (a QLabel, a QTextEdit -- whatever renders it).

    * SIZE: :func:`text_icon_px` of ``widget``'s font (after polish, so the app sheet's rung at the current
      CALIBRE step) -- or of ``font``, for a span set in its own face (a header at another size).
    * RATIO: rendered at ``widget``'s device pixel ratio (as :func:`set_label_icon` is) and given the
      LOGICAL width/height, so Qt draws it 1:1 in device pixels: crisp at 150%, never upscaled.
    * PLACE: ``vertical-align: bottom`` -- the box ends where the line's descent ends, and :func:`text_icon_px`
      is sized so that puts its centre on the capitals' centre while staying shorter than the line, so the
      line never grows (measured natively: ``middle`` grew every line by 4px and sat low, ``top`` sat high).
    * INK: ``color`` is the caller's -- a warning's is the derived ``warn_text`` (the 4.5 text rung), never
      the raw ``warn`` hue.

    It is a STRING, so it cannot hear a theme switch or a dial step by itself: build it where the HTML is
    built, and rebuild that HTML on ``retheme`` / a text-scale change (the Inspector card's ``_redraw_card``
    is the shape). The picture carries no words -- a screen reader reads U+FFFC there -- so the sentence must
    still SAY what is wrong; the mark is the glance, the words are the meaning."""
    widget.ensurePolished()
    px = text_icon_px(font if font is not None else widget.font())
    d = _dpr(widget)
    return (f'<img src="{png_uri(name, color, px, d)}" width="{px}" height="{px}" '
            f'style="vertical-align: bottom">')


class TextItemMark(QGraphicsItem):
    """A pictogram BESIDE a canvas label (a ``QGraphicsSimpleTextItem`` or ``QGraphicsTextItem``): what a
    graphics canvas uses where a status line would say "warning" with a glyph.

    A CHILD of the text item, so it moves, hides and is deleted with it, and ignores the view's
    transformations exactly when the label does (an ``ItemIgnoresTransformations`` label or anchor above
    it). It sits left of the first line, inside ``[-room(), 0)`` of the label's own coordinates: the CALLER
    moves the label right by :meth:`room` and widens whatever plate it draws (``backdrop._label`` is the
    reference). Everything it draws is read LIVE from the label at paint time -- the label's font (so the
    canvas's own dial), the label's ink (its brush: a re-tinted label re-tints its mark), and the ratio of
    the device it is painted on times the item's world scale (crisp at every screen ratio and zoom)."""

    def __init__(self, host, name: str):
        super().__init__()
        self._host = host                          # never parentItem(): the poison call (studies/pyside-gc-crash)
        self._name = name

    def name(self) -> str:
        return self._name

    def _geom(self):
        f = self._host.font()
        px = text_icon_px(f)
        return px, text_icon_gap(px), QFontMetricsF(f).height()

    def room(self) -> float:
        """How far the label must move right to make room for the mark (mark + air), in its own units."""
        px, gap, _h = self._geom()
        return float(px + gap)

    def boundingRect(self):                        # noqa: N802 (Qt override)
        px, gap, h = self._geom()
        return QRectF(-(px + gap), h - px, px, px)   # bottom where the first line's descent ends: inline_img's place

    def ink(self) -> str:
        """The label's own ink, now: a simple text item's brush, a rich one's default text colour."""
        h = self._host
        c = h.brush().color() if hasattr(h, "brush") else h.defaultTextColor()
        return c.name()

    def paint(self, painter, option, widget=None):  # noqa: ARG002 (Qt override)
        px, gap, h = self._geom()
        dev = painter.device()
        d = float(dev.devicePixelRatioF()) if dev is not None else 1.0
        t = painter.worldTransform()
        d *= math.hypot(t.m11(), t.m12()) or 1.0     # a zoomed (non-ignoring) label: render at its scale
        painter.drawPixmap(QPointF(-(px + gap), h - px), pixmap(self._name, self.ink(), px, dpr=round(d, 2)))


def mark_text_item(item, name: str) -> TextItemMark:
    """Set icon ``name`` beside canvas label ``item`` (see :class:`TextItemMark`) and return the mark.

    THE GC-CHILD LAW: the mark is handed to the SCENE before it is parented (an item constructed with a
    parent is Python-owned to shiboken and dies with its wrapper), and the caller keeps the returned wrapper
    alive beside its other child items (``backdrop``'s ``_kids``). The caller then moves ``item`` right by
    ``mark.room()``; copy any press-resolution tags and the tooltip from ``item`` onto the mark, so a press
    on the mark resolves exactly as one on the words."""
    mark = TextItemMark(item, name)
    sc = item.scene()
    if sc is not None:
        sc.addItem(mark)
    mark.setParentItem(item)
    return mark
