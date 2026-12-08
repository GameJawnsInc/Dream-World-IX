"""The stage zoom hint's oracle (GUI audit batch 9, S1): where the Behavior / Cutscene stage's idle zoom hint
('Ctrl+scroll zooms · Ctrl+0 fits') stands and what it covers, judged from the PAINTED stage -- each item's own
device transform -- never from the label pass's registries and never from the stage's own predicate
(``StageCanvas._hint_corners``), so a fence that asks it can fail where the stage judged wrong.

Shared by tests/test_workspace_stage_toml_b9.py (which owns the law), the batch-7 label fence
(tests/test_workspace_behavior_cutscene_b7.py) and their native children (``from _stage_hint_oracle import ...``
with tests/ on sys.path). PySide6 is imported inside the functions: importing this module needs no Qt.
"""
from __future__ import annotations

#: the corners the hint may stand in, in the order it tries them (behaviordoc._HINT_CORNERS, restated here)
HINT_ORDER = ("bottom-right", "bottom-left", "top-right", "top-left")
#: px the stage's chips keep between them (behaviordoc._CHIP_GAP, restated here)
CHIP_GAP = 8


def hint_verdict(c):
    """Where the zoom hint stands and what it covers, judged from the painted stage: every marker dot (an
    ellipse child of a screen-fixed anchor) with the house's breathing room (the stage's own ``_k(2)``), every
    name (a text child of a label anchor) where it paints, every placard (a text that is no anchor's child --
    the Cutscene stage's 'N movement targets unresolved' line) where it paints, and the chips the author can
    see (the compass, a drag's chip) with the 8 px the chips keep between them. The hint's four corners are
    placed at its live size: 10 px in from a side, 8 px from the top or the bottom."""
    from PySide6.QtCore import QRectF
    from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsSimpleTextItem
    vw, vh = c.viewport().width(), c.viewport().height()
    vt = c.viewportTransform()
    gap = c._k(2)
    dots, names, placards = [], [], []
    for it in c.scene().items():
        if it.data(2) is None:                     # no anchor's child (_child stamps slot 2): a placard, if text
            if isinstance(it, QGraphicsSimpleTextItem) and it.isVisible():
                placards.append((it.text(), it.deviceTransform(vt).mapRect(it.boundingRect())))
            continue
        if isinstance(it, QGraphicsEllipseItem):
            r = it.rect().width() / 2
            p = it.deviceTransform(vt).map(it.rect().center())
            dots.append(QRectF(p.x() - r - gap, p.y() - r - gap, 2 * (r + gap), 2 * (r + gap)))
        elif isinstance(it, QGraphicsSimpleTextItem) and it.data(2) == "label":
            names.append((it.text(), it.deviceTransform(vt).mapRect(it.boundingRect())))
    chips = [QRectF(ch.geometry()).adjusted(-CHIP_GAP, -CHIP_GAP, CHIP_GAP, CHIP_GAP)
             for ch in (c._compass, c._coords) if not ch.isHidden()]
    h = c._hint
    w, hh = h.width(), h.height()
    spots = {"bottom-right": (vw - w - 10, vh - hh - 8), "bottom-left": (10, vh - hh - 8),
             "top-right": (vw - w - 10, 8), "top-left": (10, 8)}

    def under(rect, slack):
        """What ``rect`` grown by ``slack`` px meets (a hundredth of a pixel either way absorbs the float noise
        between two exact mappings, never a real overlap)."""
        rect = rect.adjusted(-slack, -slack, slack, slack)
        return ([f"a dot at ({d.center().x():.0f}, {d.center().y():.0f})" for d in dots if rect.intersects(d)]
                + [f"the name {n!r}" for n, r in names if rect.intersects(r)]
                + [f"the placard {t[:28]!r}" for t, r in placards if rect.intersects(r)]
                + ["another chip" for ch in chips if rect.intersects(ch)])
    clear = [k for k, (x, y) in spots.items() if not under(QRectF(x, y, w, hh), 0.01)]
    home = QRectF(*spots["bottom-right"], w, hh)
    return {"shown": not h.isHidden(), "wanted": c._chip_wanted(h),
            "at": next((k for k, (x, y) in spots.items() if (x, y) == (h.x(), h.y())), None),
            "clear": clear, "covers": under(QRectF(h.geometry()), -0.01) if not h.isHidden() else [],
            "home_dots": sum(home.intersects(d) for d in dots),
            "home_names": [n for n, r in names if home.intersects(r)], "dots": len(dots), "names": len(names),
            "placards": [t for t, _r in placards],
            "placard_spots": [k for k, (x, y) in spots.items()
                              if any(QRectF(x, y, w, hh).intersects(r) for _t, r in placards)]}


def hint_faults(c):
    """What is wrong with where the hint stands, in words (empty: nothing), and the verdict."""
    v = hint_verdict(c)
    out = []
    if v["shown"]:
        if v["at"] is None:
            out.append("the hint stands off its four corners")
        elif v["covers"]:
            out.append(f"the hint stands {v['at']} and covers " + ", ".join(v["covers"]))
        elif v["clear"] and HINT_ORDER.index(v["at"]) > HINT_ORDER.index(v["clear"][0]):
            out.append(f"the hint stands {v['at']}, past the clear {v['clear'][0]}")
    elif v["wanted"] and v["clear"]:
        out.append(f"the hint gave way with {v['clear']} clear")
    return out, v


def placard_faults(c, *, edges=True):
    """What is wrong with the stage's placards (the Cutscene stage's 'N movement targets unresolved' line: a
    text that is no anchor's child), in words, judged where each PAINTS: a name painted across one, and -- with
    ``edges``, for a stage at its fit (a zoom or a pan may carry the scene's corner off the stage) -- a placard
    painted past the stage's edge. Returns (faults, {"placards": their texts, "names": how many})."""
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    vw, vh = c.viewport().width(), c.viewport().height()
    vt = c.viewportTransform()
    placards, names = [], []
    for it in c.scene().items():
        if not isinstance(it, QGraphicsSimpleTextItem) or not it.isVisible():
            continue
        r = it.deviceTransform(vt).mapRect(it.boundingRect())
        if it.data(2) is None:
            placards.append((it.text(), r))
        elif it.data(2) == "label":
            names.append((it.text(), r))
    out = []
    for t, r in placards:
        said = repr(t.replace("\n", " ")[:28])
        if edges and (r.left() < 0 or r.top() < 0 or r.right() > vw or r.bottom() > vh):
            out.append(f"the placard {said} paints at ({r.left():.0f}, {r.top():.0f})-({r.right():.0f}, "
                       f"{r.bottom():.0f}), past the {vw}x{vh} stage")
        out += [f"the name {n!r} paints across the placard {said}" for n, nr in names
                if nr.adjusted(0.01, 0.01, -0.01, -0.01).intersects(r)]
    return out, {"placards": [t for t, _r in placards], "names": len(names)}


def placard_texts(c):
    """Every placard on the stage -- a visible text that is no anchor's child: an empty stage's message, the Cutscene
    stage's 'N movement targets unresolved' line -- as ``{"item", "text", "tip", "rect"}``: the item, its text as it
    paints (with its line breaks), its tooltip, and the viewport-px rect it paints in. Read from the scene itself
    (each item's own device transform), never from the stage's registry of placards."""
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    vt = c.viewportTransform()
    return [{"item": it, "text": it.text(), "tip": it.toolTip(),
             "rect": it.deviceTransform(vt).mapRect(it.boundingRect())}
            for it in c.scene().items()
            if isinstance(it, QGraphicsSimpleTextItem) and it.data(2) is None and it.isVisible()]


def names_alone(c):
    """Where the names stand, and where they stand when the stage wants no zoom hint at all: the same places
    when the hint moved no name. The stage is judged again as it was afterwards."""
    def places():
        return [(round(lab["item"].pos().x(), 2), round(lab["item"].pos().y(), 2)) for lab in c._labels]
    now = places()
    c._hint_wanted = lambda: False                 # an instance attribute over the Python method, put back
    try:
        c._decollide_labels()
        alone = places()
    finally:
        del c._hint_wanted
        c._decollide_labels()
    return now, alone
