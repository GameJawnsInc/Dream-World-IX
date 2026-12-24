"""The Editor's ROOM — born as click-authoring Rung 3's Place tab (studies/click-authoring/PLAN.md),
and since direction B ("the room is the editor") the field drawn beside the open row's form: a
Select tool picks a row to edit, Place and Regions add to the field, and the same three tools work
on its art and on its top-down map (the Art | Map switch). The Place tab is gone; so is every
branch that served it alone.

Content placement on ANY forked real field, on the art: the shell PUSHES the open field.toml
(the BehaviorDoc feed contract — this doc reads no files at construction or on show), and a read
off the GUI thread builds the donor surface -- by itself, a beat after a field is shown, or on
**Load the room** -- the composited
background (``extract.compose_background``, per-camera, disk-cached under the provision cache),
the donor's real camera (``extract.cache_field`` → ``camera.bgx``), and its real walkmesh in
RENDER-frame triangles (``imagefield.mesh_world_tris`` — the y-flip lives there, never here).
:class:`~.backdrop.BackdropCanvas` in place mode then raycasts every click against the mesh
(you click what you SEE; a stacked-floor pixel disambiguates through a menu, never a guess).

Rung 4 adds the REGIONS tool (a :class:`~.widgets.ToolStrip` — one click semantic at a
time, explicit): gateway / walk-in-event trigger quads drawn as four clicks on the art,
reshaped by corner or whole-quad drags, the walk-out edge rotated from the quad's own menu —
with both region laws RENDERED, not just accepted (the TREADQUAD overlap starvation and the
IsInQuad engine-fan audit, judged in :func:`region_rows`). Its third kind draws a
``[[surface]]`` zone (footstep surfaces and door strips): no trigger, so neither law applies —
the triangles it marks are painted instead, picked by the build's own
``build.surface_picks`` (:func:`surface_rows`).

Writes land in the OPEN doc through PURE ops (:func:`place_npc` / :func:`place_prop` /
:func:`set_spawn` / :func:`set_arrival` / :func:`place_gateway` / :func:`place_event` /
:func:`move_zone` / :func:`delete_region`) + exactly ONE ``on_edit(member, label)`` per drop —
the shell records the undo step and Save persists through the ordinary editor path, so Place
can never grow a private writer. Refusals are hard and honest: a bundled example / installed
copy (``editor.model.protected_reason``) refuses the whole surface; a VERBATIM fork refuses
spawn/arrival (the donor's own entry sequence runs) while npc/prop stay live — the build seats
them below the donor's party-character band.

★ **A NOVEL FIELD PLACES HERE TOO** (click-authoring Rung 7d). This doc used to refuse anything
without a donor real room and send the author to Blender or the Editor forms — but that was a test
of PROVENANCE, and a surface only needs a CAMERA and a WALKMESH. A composed floorplan room, an
``ff9mapkit new`` scaffold and a traced photo field all have both, exactly; a composed room's
camera is in fact better known than a forked one's, because the composer solved it. The one
predicate blocked all three from-scratch lanes at once. :func:`build_surface_from_project` resolves
them through the ordinary build resolvers (so ``[camera.scroll]`` and ``[[camera]]`` are honoured
and the surface matches what the build ships) and touches no game install.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QCursor, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QHBoxLayout, QLabel, QMenu, QPushButton, QRadioButton,
    QSpinBox, QVBoxLayout, QWidget,
)

from .. import imagefield
from ..editor import forms as _forms
from ..editor import names as _names
from ..editor.model import protected_reason
from . import roomsketch, widgets
from .backdrop import BackdropCanvas, MenuAnswers

_DEFAULT_PROP = "barrel"          # neutral set-dressing (NOT "chest" — a real openable is [[chest]])


# --------------------------------------------------------------------- pure placement ops
# Each op mutates the OPEN doc's dict and returns the undo label the shell records. One op per
# drop — the StageCanvas/behaviorscan discipline, so a place gesture is exactly one undo step.
def place_npc(data: dict, x, z, taken=()) -> str:
    # No dialogue by default (THE DEFAULT-VALUE LAW, rung-4 playtests): a hand-rolled "..."
    # placeholder ships a fake window; dialogue-less, the build's silent-talk channel emits
    # the CANONICAL FF9 silent line on both lanes (word it in the Editor when it should speak).
    # ``taken``: names the scene.toml already uses -- the build merges rows BY NAME (finding P2).
    lst = data.setdefault("npc", [])
    nm = _names.fresh_npc_name([n.get("name") for n in lst if isinstance(n, dict)] + list(taken))
    lst.append({"name": nm, "preset": "vivi",
                "pos": [int(round(x)), int(round(z))]})
    return f"place NPC {nm}"


def place_prop(data: dict, x, z) -> str:
    lst = data.setdefault("prop", [])
    nm = _fresh_name("prop", lst)                   # never len(): after a delete that is a live name
    lst.append({"name": nm, "prop": _DEFAULT_PROP,
                "pos": [int(round(x)), int(round(z))]})
    return f"place prop {nm}"


def set_spawn(data: dict, x, z) -> str:
    data.setdefault("player", {})["spawn"] = [int(round(x)), int(round(z))]
    return "move spawn"


def set_arrival(data: dict, entrance, x, z) -> str:
    """Upsert the ``[[player.arrival]]`` row for ``entrance`` (one row per entrance — the
    schema's own key)."""
    rows = data.setdefault("player", {}).setdefault("arrival", [])
    pos = [int(round(x)), int(round(z))]
    for r in rows:
        if isinstance(r, dict) and r.get("entrance", 0) == int(entrance):
            r["pos"] = pos
            return f"move arrival {int(entrance)}"
    rows.append({"entrance": int(entrance), "pos": pos})
    return f"place arrival {int(entrance)}"


def _fresh_name(prefix, rows, taken=()) -> str:
    names = {e.get("name") for e in rows if isinstance(e, dict)} | set(taken)
    n = 0
    while f"{prefix}{n}" in names:
        n += 1
    return f"{prefix}{n}"


def _zone_ints(quad) -> list:
    return [[int(round(x)), int(round(z))] for x, z in quad]


def place_gateway(data: dict, quad, to, entrance=0, taken=()) -> str:
    """Append a ``[[gateway]]`` from a drawn quad. Corner ORDER is authored geometry — the
    canvas emits the click order, and corners 0→1 become the walk-out edge the exit walks
    the player across (rotate via the canvas menu). ``taken``: the scene.toml's names."""
    lst = data.setdefault("gateway", [])
    nm = _fresh_name("door", lst, taken)
    row = {"name": nm, "to": int(to), "zone": _zone_ints(quad)}
    if int(entrance):
        row["entrance"] = int(entrance)
    lst.append(row)
    return f"draw gateway {nm} -> {int(to)}"


def place_event(data: dict, quad, taken=(), flag=None) -> str:
    """Append a walk-in ``[[event]]`` zone from a drawn quad (message placeholder — the
    Editor form owns the words). ``taken``: the scene.toml's names. ``flag``: the once-flag to
    write into the row (the shell's pick -- a stored number does not move when another zone is
    drawn or deleted); None leaves it to the build."""
    lst = data.setdefault("event", [])
    nm = _fresh_name("zone", lst, taken)
    row = {"name": nm, "message": "...", "zone": _zone_ints(quad)}
    if flag is not None:
        row["flag"] = int(flag)
    lst.append(row)
    return f"draw event {nm}"


def set_event_message(data: dict, index, text) -> str:
    """Reword a drawn event zone in place (the quad menu's Set message — the drawn-zone
    placeholder '...' otherwise ships as a literal popup). Raises ValueError on a blank line: it
    builds clean and shows nothing in-game (finding P10) -- the one owner of that rule, for the
    menu and for the ask right after a draw."""
    if not str(text).strip():
        raise ValueError("an empty line shows nothing when the player walks in")
    ev = data.get("event", [])[index]
    ev["message"] = str(text)
    return f"reword event {ev.get('name') or index}"


def set_gateway_target(data: dict, index, to) -> str:
    """Retarget a drawn door (the canvas menu's Set gateway target — the 'to field' box only
    feeds NEW draws, the in-game lesson of the Field(0) black screen)."""
    gw = data.get("gateway", [])[index]
    gw["to"] = int(to)
    return f"retarget {gw.get('name') or 'gateway'} -> {int(to)}"


def move_zone(data: dict, kind, index, quad) -> str:
    """Rewrite one row's zone from a canvas gesture (corner drag / whole-quad drag /
    walk-out rotate). Writes exactly the corners the canvas holds — a doubled 5th point
    was normalized away at feed time and the build re-doubles (``quad_zone``)."""
    row = data.get(kind, [])[index]
    old = [tuple(p) for p in row.get("zone") or []]
    if len(old) == 5 and old[-1] == old[-2]:           # the stored doubled form, as the canvas saw it
        old = old[:4]
    row["zone"] = _zone_ints(quad)
    name = _row_words(kind, index, row)
    if len(old) >= 3 and row["zone"] == _zone_ints(old[1:] + old[:1]):   # the menu's rotate: the
        return f"rotate walk-out edge of {name}"          # same corners, order turned by one
    return f"reshape {kind} {name} zone"


def _row_words(kind, index, row) -> str:
    """How an undo label names a region row: its name, a surface by its place in the list (rows
    apply in file order and carry no name), else ``kind index``."""
    if kind == "surface":
        return f"#{int(index) + 1}"
    return row.get("name") or f"{kind} {index}"


def delete_region(data: dict, kind, index) -> str:
    rows = data.get(kind, [])
    label = _row_words(kind, index, rows[index])
    del rows[index]
    return f"delete {kind} {label}"


# What a drawn [[surface]] zone marks -- the Surface kind's picker, most-asked first. Each entry is the
# ONE key = value the new row gets (its floor, or a second mark, are the Editor form's); the words are
# forms.surface_what's, the values the build's own (fenced in test_workspace_place).
SURFACE_MARKS = (("footstep", "alt"), ("blocks", "player"), ("blocks", "npc"), ("blocks", "both"),
                 ("blocks", "none"), ("footstep", "normal"))


def place_surface(data: dict, quad, key, value) -> str:
    """Append a ``[[surface]]`` row from a drawn outline, marking ``key = value`` (one of
    :data:`SURFACE_MARKS`). No name: the build reads none, and a row is its place in the list."""
    if (key, value) not in SURFACE_MARKS:
        raise ValueError(f"a surface marks one of {SURFACE_MARKS}, not {key} = {value!r}")
    lst = data.setdefault("surface", [])
    lst.append({key: value, "zone": _zone_ints(quad)})
    return f"draw surface #{len(lst)} ({_forms.surface_what(lst[-1])})"


def surface_row_problems(data: dict, row) -> list:
    """What is wrong with one ``[[surface]]`` row of field ``data``, in the author's words -- from the
    build's own judges, never a copy: its shape (``build._surface_problems``), a field with no walkmesh
    of its own to mark (``build.surface_home_problem``), and an alternate footstep that plays the
    floor's own sound (``build.alt_footstep_inaudible``). The Editor tree's badge and the Place canvas
    both ask here."""
    from .. import build                            # lazy: the judges, not the builder
    if not isinstance(row, dict):
        return ["must be a table"]
    out = [p.split(": ", 1)[-1] for p in build._surface_problems(row, 0)]
    home = build.surface_home_problem(data)
    if home:
        out.append(home.removeprefix("[[surface]]: "))
    elif row.get("footstep") == "alt":
        same = build.alt_footstep_inaudible(data)
        if same is not None:
            out.append(f"inaudible: the alternate footstep is sound {same}, the floor's own -- set "
                       f"Alternate footstep sound (Player & entry)")
    return out


def surface_rows(data: dict, tris, floors, floor_names=None, *, refusal=None, judge=None) -> list:
    """The canvas feed for ``[[surface]]`` rows: ``[{"kind": "surface", "index", "quad" (the
    zone's outline, or None for a row held to a floor alone), "picked" (render-frame triangles),
    "label", "warn"}]``.

    ``picked`` is what the BUILD marks: :func:`build.surface_picks`, the build's own pick, over the
    loaded walkmesh (``tris`` / ``floors`` from ``imagefield.mesh_world_tris``; ``floor_names``: the
    ``.obj``'s ``o`` names, when the walkmesh is built from one). ``refusal``: why this canvas cannot
    show what the rows mark (the field has no walkmesh of its own, or the canvas is a donor's room)
    -- nothing is picked and every row is drawn ``locked`` with that reason. ``judge``: the field
    as the build sees it (the scene overlaid), for the row problems; ``data`` by default."""
    from .. import build                            # lazy: the judge, not the builder
    judge = data if judge is None else judge
    names = list(floor_names) if floor_names is not None else None
    n_floors = 1 + max((f for f in floors or () if f is not None), default=-1)
    out = []
    for idx, row in enumerate(data.get("surface") or []):
        if not isinstance(row, dict):
            continue
        zone, quad = row.get("zone"), None
        if isinstance(zone, (list, tuple)) and len(zone) >= 3:
            try:
                quad = [(float(p[0]), float(p[1])) for p in zone]
            except (TypeError, ValueError, IndexError):
                quad = None
        warns = surface_row_problems(judge, row)
        picked = []
        if refusal is None and not build._surface_problems(row, idx):
            fl = row.get("floor")
            if isinstance(fl, str):                 # an `o` name: the build resolves it the same way
                if names is None or fl not in names:
                    known = ", ".join(repr(n) for n in names or () if n)
                    warns.append(f"floor {fl!r} names no floor of this walkmesh (its floors: "
                                 f"{known or 'unnamed -- use a number'})")
                    fl = False
                else:
                    fl = names.index(fl)
            if fl is not False and fl is not None and fl >= n_floors:
                warns.append(f"floor {fl}, but this walkmesh has {n_floors} floor(s)")
                fl = False
            if fl is not False:
                ix, cut = build.surface_picks(fl, quad, tris, floors)
                picked = [tris[t] for t in ix]
                if not ix:
                    warns.append("picks no triangle: no triangle's centre is inside its zone"
                                 + (" on that floor" if fl is not None else "")
                                 + " -- it changes nothing")
                elif cut:
                    warns.append(f"cuts through {cut} triangle(s): each is marked whole (its centre "
                                 f"is inside) -- the fill shows exactly what is marked")
        r = {"kind": "surface", "index": idx, "quad": quad, "picked": picked,
             "label": f"#{idx + 1} {_forms.surface_what(row)}", "warn": "; ".join(warns) or None}
        if refusal is not None:
            r["locked"] = refusal
        out.append(r)
    return out


def region_rows(data: dict) -> list:
    """The canvas feed: every ``[[gateway]]``/``[[event]]`` row with a plottable zone —
    ``[{"i", "kind", "index", "quad", "label", "warn"}]``. A doubled trailing vertex (the
    IsInQuad-safe stored form) is dropped for display; a 5-DISTINCT-point zone keeps all
    five corners (its fan is judged verbatim, dead zones included). ``warn`` carries the two
    region laws: the TREADQUAD overlap judge (``build.region_overlap_pairs`` — one owner
    with the lint) and the engine-fan audit (``imagefield.zone_fan_audit``)."""
    from .. import build                            # lazy: the judge, not the builder
    from .. import hometoml                         # the words for a place without a field id
    from .. import pack                             # the one owner of the id bands
    rows = []
    for kind in ("gateway", "event"):
        for idx, e in enumerate(data.get(kind, []) or []):
            z = e.get("zone")
            if not isinstance(z, (list, tuple)) or len(z) not in (4, 5):
                continue
            try:
                pts = [(float(p[0]), float(p[1])) for p in z]
            except (TypeError, ValueError, IndexError):
                continue
            if len(pts) == 5 and pts[-1] == pts[-2]:
                pts = pts[:4]
            if kind == "gateway":
                label = f"{e.get('name') or 'gateway'} → {hometoml.place_said(e.get('to')) or e.get('to', '?')}"
                if e.get("entrance"):
                    label += f" e{e['entrance']}"
            else:
                label = e.get("name") or f"event {idx}"
            rows.append({"i": len(rows), "kind": kind, "index": idx, "quad": pts,
                         "label": label, "warn": None})
    overlaps = {}
    for ka, kb in build.region_overlap_pairs(data):
        overlaps.setdefault((ka[0], ka[1]), []).append(kb[2])
        overlaps.setdefault((kb[0], kb[1]), []).append(ka[2])
    for r in rows:
        warns = []
        if r["kind"] == "gateway":
            to = (data.get("gateway", []) or [])[r["index"]].get("to")
            if isinstance(to, bool) or (isinstance(to, int) and to <= 0) or to is None:
                warns.append("NO TARGET — this door compiles to Field(0), a guaranteed black "
                             "screen; right-click it → Set gateway target")
            elif isinstance(to, int) and to >= pack.CUSTOM_ID_MIN:
                try:                                 # the band owner judges a custom id (a REAL
                    pack.check_custom_id(to, "target")   # field id below the band is a legal target)
                except ValueError as e:
                    why = str(e).split(" -- ")[0].split(" (")[0]   # the band, not the engine's
                    warns.append(f"{why} — the door black-screens in-game; "   # own table names
                                 "right-click it → Set gateway target")
        else:
            ev = (data.get("event", []) or [])[r["index"]]
            if ev.get("message") == "..." and not (ev.get("received") and "give_item" in ev):
                warns.append("placeholder message — it ships as a literal '...' popup; "
                             "right-click → Set message (or add a reward in the Editor)")
        warns += [f"overlaps {other} — the engine fires ONE tread region per frame, the "
                  f"later-armed one silently starves" for other in
                  overlaps.get((r["kind"], r["index"]), [])]
        audit = imagefield.zone_fan_audit(r["quad"])
        if not imagefield.fan_triangles(r["quad"]):   # the audit has no interior to judge (P11)
            warns.append("no area — its corners lie in a line or on one spot, so it can never "
                         "fire; drag a corner out")
        if audit["gap"] > 0.02:
            warns.append(f"dead zone ~{audit['gap']:.0%} — part of the drawn area never fires")
        if audit["spill"] > 0.02:
            warns.append(f"over-trigger ~{audit['spill']:.0%} — fires outside the drawn outline")
        r["warn"] = "; ".join(warns) or None
    return rows


# --------------------------------------------------------------------- pure marker derivation
def content_markers(data: dict) -> list:
    """Every placed thing with a floor position -> ``[{"xz", "label", "kind", "index"}]``
    (world (x, z); the doc resolves height against the loaded walkmesh — :func:`floor_y_at`).
    ``index``: the row's place in ``data``'s own list (None for the spawn), read once, when the
    doc resolves the ROW a marker gesture will write. A fork's carried ``[[object]]`` NPCs and props
    come last, ``"stock": True`` (``index`` into ``object``): drawn where the import recorded them,
    and never moved -- their own script places them."""
    out = []

    def rows(section, kind, label_of):
        for i, e in enumerate(data.get(section, []) or []):
            if isinstance(e, dict) and isinstance(e.get("pos"), (list, tuple)) and len(e["pos"]) >= 2:
                out.append({"xz": (float(e["pos"][0]), float(e["pos"][1])),
                            "label": label_of(e, i), "kind": kind, "index": i})

    rows("npc", "npc", lambda e, i: e.get("name") or f"npc {i}")
    rows("prop", "prop", lambda e, i: e.get("name") or e.get("prop") or f"prop {i}")
    rows("chest", "chest", lambda e, i: f"chest {i}")
    rows("marker", "marker", lambda e, i: e.get("name") or f"marker {i}")   # a cutscene's named spot
    player = data.get("player") or {}
    sp = player.get("spawn")
    if isinstance(sp, (list, tuple)) and len(sp) >= 2:
        out.append({"xz": (float(sp[0]), float(sp[1])), "label": "spawn", "kind": "spawn",
                    "index": None})
    for i, r in enumerate(player.get("arrival", []) or []):
        p = r.get("pos") if isinstance(r, dict) else None
        if isinstance(p, (list, tuple)) and len(p) >= 2:
            out.append({"xz": (float(p[0]), float(p[1])),
                        "label": f"arrival {r.get('entrance', 0)}", "kind": "arrival", "index": i})
    from .. import crowding                         # the one owner of where a carried object stands
    for i, row, _inst, xz in crowding.carried_rows(data):
        word = "NPC" if row.get("kind") == "npc" else "prop"
        idx = row.get("donor_idx")
        out.append({"xz": xz, "label": f"stock {word}" + (f" {idx}" if idx is not None else ""),
                    "kind": row.get("kind"), "index": i, "stock": True})
    return out


def move_placed(row: dict, key, x, z, what) -> str:
    """A marker drag: rewrite the ``key`` position (``pos``, or ``spawn`` on ``[player]``) of
    the row the marker was drawn from -- the row OBJECT, never a list index."""
    row[key] = [int(round(x)), int(round(z))]
    return f"move {what}"


def delete_placed(rows: list, row, what) -> str:
    """Remove ``row`` from ``rows`` by IDENTITY: two rows may share a name, a position, or the
    index the other had before an Editor delete."""
    del rows[next(k for k, r in enumerate(rows) if r is row)]
    return f"delete {what}"


# The render-frame height resolver moved to the pure home (the canvas needs it too, for
# projecting zone corners); the name stays importable here — call sites and fences hold.
floor_y_at = imagefield.floor_y_at


# --------------------------------------------------------------------- the async surface load
class _SurfaceLoader(QObject):
    """One background build of a donor room's place surface (camera + mesh + composited art).
    The thumbs idiom: pure worker logic behind a queued signal; every failure lands as a
    ``failed`` message instead of a crash (a machine without the install degrades honestly).
    Both signals carry the REQUEST key ``(source, cam_index)``: the doc acts only on the load it
    is waiting for, and a request's camera may come back clamped in the bundle."""

    loaded = Signal(object, dict)
    failed = Signal(object, str)

    def start(self, source, cam_index):
        t = threading.Thread(target=self._work, args=(source, int(cam_index)),
                             name="ff9-place-surface", daemon=True)
        t.start()

    def _work(self, source, cam_index):
        try:
            kind, ref = source
            self.loaded.emit((source, cam_index),
                             build_surface(int(ref), cam_index) if kind == "real"
                             else build_surface_from_project(ref, cam_index))
        except Exception as e:                         # noqa: BLE001 -- no install / bad art / anything
            try:
                self.failed.emit((source, cam_index), f"{type(e).__name__}: {e}")
            except RuntimeError:                       # the C++ half died (app exit) -- stop quietly
                pass


def build_surface_from_project(toml_path, cam_index: int = 0) -> dict:
    """The same surface bundle as :func:`build_surface`, for a field that has NO donor real room --
    a composed floorplan room, an ``ff9mapkit new`` scaffold, a traced photo field.

    ★ PLACE'S REFUSAL WAS ABOUT PROVENANCE, NOT GEOMETRY. It blocked on
    ``build.donor_field_id(data) is None`` and told the author "a novel field places content in
    Blender or the Editor forms" -- but everything the surface actually needs is a CAMERA and a
    WALKMESH, and a novel field has both, exactly and by construction. A composed room's camera is
    not merely available, it is *better known* than a forked one's: the composer solved it.

    ★ AND IT UNBLOCKS ALL THREE FROM-SCRATCH LANES AT ONCE, because they failed on the same
    predicate: the floorplan composer, ``pack.new_project`` (File > New Field), and the Trace lane.

    Everything here goes through the ordinary build resolvers -- ``resolve_cameras`` honours
    ``[camera.scroll]`` and ``[[camera]]``, ``resolve_walkmesh`` is already uniform across
    ``obj`` / ``bgi`` / ``quad`` / ``auto`` -- so the surface the author clicks on is the one the
    build ships. No game install is touched."""
    from pathlib import Path as _Path
    from .. import build as _build
    from ..scene import bgi as _bgi

    project = _build.FieldProject.load(str(toml_path))
    # Place reads the GEOMETRY. resolve_walkmesh also applies the [[surface]] rows and raises on one the
    # build would refuse (an empty new row "sets nothing", a floor name the .obj lacks), which cost the
    # author the whole room; the rows are judged on the canvas instead (surface_rows).
    project.raw.pop("surface", None)
    cams = _build.resolve_cameras(project)
    if not cams:
        raise imagefield.ImageFieldError(f"{_Path(toml_path).name}: no camera to place against")
    ci = max(0, min(int(cam_index), len(cams) - 1))
    # The FLOOR is camera 0's under every camera, as the build frames it (an auto walkmesh differs
    # per camera); the selected camera only draws it and casts the clicks (review finding E4).
    mesh = _bgi.BgiWalkmesh.from_bytes(_build.resolve_walkmesh(project, cams[0]))
    tris, floors = imagefield.mesh_world_tris(mesh)
    wm = project.raw.get("walkmesh") or {}
    names = (_bgi.obj_floor_names(str(project.path(wm["obj"])))    # what a [[surface]] floor = "name"
             if wm.get("obj") and not wm.get("bgi") else None)      # resolves through (resolve_walkmesh)
    png, art_note, art_state = _compose_project_backdrop(project, cams[ci], ci)
    return {"donor": None, "source": ("project", str(toml_path)), "cam_index": ci,
            "n_cams": len(cams), "cam": cams[ci],
            "png": png, "tris": tris, "floors": floors,
            "floor_names": names, "art_note": art_note, "art_state": art_state}


# ★ A CACHED PNG IS WRITTEN WHOLE OR NOT AT ALL (audit :54). The backdrops were saved straight onto
# their fixed cache path, and a donor room's is reused forever once it exists -- so a process killed
# mid-compose left a cut-off file that every later load took as the room's art, and the room loaded
# with no art for good. A write goes to a temp file of its own beside the cache entry (two writers
# never share one), which then replaces it; and a cached file that does not read back as a whole PNG
# is treated as absent and composed again.
def _png_readable(path) -> bool:
    """True when ``path`` holds a whole PNG. A file cut short, junk, or one that cannot be opened is
    not one: the caller composes the art again."""
    p = Path(path)
    if not p.is_file():
        return False
    try:
        from PIL import Image
    except ImportError:                                # no Pillow, no check: a non-empty file stands
        try:
            return p.stat().st_size > 0
        except OSError:
            return False
    try:
        with Image.open(p) as im:
            im.verify()                                # reads every chunk to the end, CRCs checked
    except Exception:                                  # noqa: BLE001 -- truncated, junk, unreadable
        return False
    return True


_STALE_TMP_S = 600       # a temp this old belongs to no live compose (one takes seconds): an orphan


def _sweep_stale_tmps(folder, now=None):
    """Remove the ``*.tmp.png`` a killed compose left in ``folder`` -- each is uniquely named, so
    nothing ever overwrites it, and a kill skips the writer's own clean-up. Only temps older than
    :data:`_STALE_TMP_S`: a younger one may be another writer's, mid-compose."""
    import time
    now = time.time() if now is None else now
    try:
        stale = [p for p in Path(folder).glob("*.tmp.png")
                 if now - p.stat().st_mtime > _STALE_TMP_S]
    except OSError:
        return
    for p in stale:
        try:
            p.unlink()
        except OSError:                                # held open (a writer on Windows), gone: leave it
            pass


def _atomic_png(dest, write):
    """Write the PNG at ``dest`` through a temp file: ``write(tmp)`` writes it there and returns a
    false value when it wrote nothing (no art to compose -- ``dest`` is then left as it was). The
    temp then replaces ``dest`` in one step, so no reader ever sees half a file. Returns what
    ``write`` returned. A process killed mid-write skips its own clean-up, so each write first
    clears the orphans earlier ones left (:func:`_sweep_stale_tmps`)."""
    import tempfile
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _sweep_stale_tmps(dest.parent)
    fd, tmp = tempfile.mkstemp(prefix=f"{dest.stem}.", suffix=".tmp.png", dir=str(dest.parent))
    os.close(fd)                                       # (the writer opens it by name: Windows)
    try:
        got = write(tmp)
        if got:
            os.replace(tmp, dest)
        return got
    finally:
        try:
            os.unlink(tmp)                             # replaced (gone already), unused, or failed
        except OSError:
            pass


def _project_backdrop(project, camera, cam_index: int = 0):
    """The picked camera's composited ``[[layers]]`` PNG, or None (:func:`_compose_project_backdrop`
    says why)."""
    return _compose_project_backdrop(project, camera, cam_index)[0]


def _compose_project_backdrop(project, camera, cam_index: int = 0):
    """``(png, art_note, art_state)``: the picked camera's ``[[layers]]`` composited back-to-front
    into one PNG -- or ``png`` None with ``art_note`` saying why the room has no art (the room said
    nothing, audit :212), ``art_state`` "warn" unless the field simply has no art yet.

    Laid out the way the build ships them: :func:`build.build_overlays` owns each layer's
    ``position``, ``size`` (default: the camera's whole frame), ``camera`` and ``shader``, so
    only ``cam_index``'s layers are drawn, each scaled to its size at its position on a canvas
    the size of the camera frame -- never the accumulator resized to a later layer (review
    finding P3: an ``import --editable`` fork's tight depth crops each became the whole room).
    A blend-shader layer (light, glow) is left out: the floor reads without it, and painted
    opaque it would hide the room.

    ★ BACK TO FRONT IS DESCENDING z: FF9 sorts by OT depth with SMALLER IN FRONT, so the largest z
    is the furthest layer and must be painted first. Getting this backwards puts the floor under
    the backdrop and the author places content against a slab of flat colour.

    Written to the kit's cache, keyed per file and camera -- never into the author's project
    folder (finding P9)."""
    import hashlib
    layers = project.raw.get("layers") or []
    if not layers:
        # The art may live where Place does not draw it -- said as it is, never as "no art": a
        # BG-borrow runs a real room's background by name (the World Hub, journeys, the continent's
        # rooms), and a native scene ships its own .bgs; the game draws both. build_field's order:
        # bgs wins over a borrow.
        fld = project.field if isinstance(project.field, dict) else {}
        if fld.get("bgs"):
            return None, (f"its art is a native scene ({Path(str(fld['bgs'])).name}), which only "
                          "the game draws"), ""
        if fld.get("borrow_bg"):
            return None, (f"its art is borrowed from {fld['borrow_bg']}, which only the game "
                          "draws"), ""
        return None, "this field has no art yet (no [[layers]])", ""   # a scaffold, a room not
        #                                                                 painted yet: its normal state
    try:
        from PIL import Image
    except ImportError:
        return None, "Pillow is not installed, so its [[layers]] art cannot be put together", "warn"
    from .. import build as _build, provision
    from ..scene import bgx as _bgx
    fw, fh = (int(v) for v in (camera.range or (imagefield.CANVAS_W, imagefield.CANVAS_H)))
    try:
        overlays = _build.build_overlays(project, range_wh=(fw, fh))
    except (KeyError, TypeError, ValueError, IndexError) as e:   # a malformed layer: the mesh still places
        return None, f"a [[layers]] row cannot be laid out ({type(e).__name__}: {e})", "warn"
    picked, mine, missing = [], 0, []
    for spec, ov in zip(layers, overlays):
        if ov.camera_id != int(cam_index):
            continue
        mine += 1
        if ov.shader != _bgx.DEFAULT_SHADER:
            continue
        try:
            p = project.path(spec["image"])
        except Exception:                              # noqa: BLE001 -- a bad ref is not fatal here
            missing.append(str((spec.get("image") if isinstance(spec, dict) else None)
                               or "(a layer with no image)"))
            continue
        if p.is_file():
            picked.append((ov, p))
        else:
            missing.append(p.name)
    if not picked:
        if not mine:
            return None, f"none of its [[layers]] belongs to camera {int(cam_index)}", "warn"
        if missing:
            return None, (f"its art file{'' if len(missing) == 1 else 's'} "
                          f"{', '.join(missing[:3])}{' …' if len(missing) > 3 else ''} "
                          f"{'is' if len(missing) == 1 else 'are'} missing"), "warn"
        return None, (f"camera {int(cam_index)}'s layers are all light or glow layers, which the "
                      "room leaves out"), "warn"
    picked.sort(key=lambda t: -t[0].position[2])
    ims = [(ov, Image.open(p).convert("RGBA")) for ov, p in picked]
    # the art's own resolution: a full-cover painting larger than the frame keeps its detail
    k = max(1.0, min(4.0, max(im.width / max(1, ov.size[0]) for ov, im in ims)))
    out = Image.new("RGBA", (round(fw * k), round(fh * k)), (0, 0, 0, 0))
    for ov, im in ims:
        w, h = max(1, round(ov.size[0] * k)), max(1, round(ov.size[1] * k))
        layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
        layer.paste(im.resize((w, h)) if im.size != (w, h) else im,
                    (round(ov.position[0] * k), round(ov.position[1] * k)))
        out = Image.alpha_composite(out, layer)
    src = str(project.toml_path or project.path("."))
    key = hashlib.sha1(os.path.normcase(os.path.abspath(src)).encode("utf-8")).hexdigest()[:12]
    dest = provision.cache_dir() / "place" / f"project_{key}_cam{int(cam_index)}.png"

    def _save(tmp):
        out.save(tmp, format="PNG")
        return True
    _atomic_png(dest, _save)                           # whole or not at all (audit :54)
    return str(dest), None, ""


def donor_art_note(donor, cam_index: int = 0, n_cams: int = 1) -> str:
    """Why a donor room loaded without its art: compose_background found none to read (the one
    wording -- tools/gui_snap's place:noart shows it too)."""
    return (f"donor field #{donor}'s art could not be read from your install"
            + (f" (camera {int(cam_index)})" if n_cams > 1 else ""))


def build_surface(donor: int, cam_index: int = 0) -> dict:
    """Worker body (Qt-free, testable): the donor's cameras + render-frame walkmesh triangles +
    the per-camera composited background PNG (disk-cached — the game art is static, so the key
    is (field, camera) alone). ``env_lock`` serializes the UnityPy env against every other
    reader (the thumbs discipline)."""
    from .. import extract, provision
    from ..scene import bgi as _bgi
    from ..scene import cam as _cam

    with extract.env_lock:
        info = extract.cache_field(donor)
    cams = _cam.parse_bgx_cameras(info["camera"])
    if not cams:
        raise imagefield.ImageFieldError(f"field {donor}: no camera in its .bgx")
    ci = max(0, min(int(cam_index), len(cams) - 1))
    if info.get("walkmesh") is None:
        raise imagefield.ImageFieldError(
            f"field {donor}: no walkmesh — there is no surface to place content on")
    mesh = _bgi.BgiWalkmesh.from_bytes(Path(info["walkmesh"]).read_bytes())
    tris, floors = imagefield.mesh_world_tris(mesh)
    png = provision.cache_dir() / "place" / f"real_{donor}_cam{ci}.png"
    art_note = None
    if not _png_readable(png):                         # absent, or cut short (audit :54): compose it

        def _compose(tmp):
            with extract.env_lock:
                return extract.compose_background(str(donor), tmp, draw_footprint=False,
                                                  camera_index=ci)
        if not _atomic_png(png, _compose):             # no readable art: the mesh alone still places
            png = None                                 # (a cut-off file left at the path is never read:
            art_note = donor_art_note(donor, ci, len(cams))   # every load re-checks it whole first)
    return {"donor": donor, "source": ("real", donor), "cam_index": ci, "n_cams": len(cams),
            "cam": cams[ci], "png": str(png) if png else None, "tris": tris, "floors": floors,
            "floor_names": None, "art_note": art_note, "art_state": "warn" if art_note else ""}


# --------------------------------------------------------------------- the document
class PlaceDoc(QWidget):
    """The Editor's room: one field, on its own art or its top-down map, beside the open row's form.
    ``on_edit(member, label)`` is the ONE write channel — the shell checkpoints the mutation this
    doc made in the open doc's dict. ``on_open(member, key)``: the shell's way to a row's form
    (``key`` as the tree has it, ``npc:2`` or ``player``); without one, no marker offers it.

    A Select tool leads the strip and is the one it starts in -- a click on a placed thing or a
    zone opens that row's form beside the room (``on_open``), and the bare floor takes nothing. The
    row whose form is open is drawn selected (:meth:`select_key`). ``on_placed(member, key)``: a
    placement or a drawn zone just made row ``key`` -- the Editor opens its form at once.
    :attr:`room_map` is the field seen from above; the host feeds it, this doc arms it."""

    MODES = (("npc", "NPC"), ("prop", "Prop"), ("spawn", "Spawn"), ("arrival", "Arrival"))
    RKIND_TIPS = {
        "gateway": "An exit: walking into the zone sends the player to another field.",
        "event": "A walk-in trigger: a message, an item or a story flag when the player steps in.",
        "surface": "Footstep surfaces and door strips: the walkmesh triangles whose centre falls "
                   "inside the zone take what 'marks' says -- painted in, so you see exactly which.",
    }
    MODE_TIPS = {
        "npc": "Click the floor to stand an NPC there, drawn as a circle. It starts as a silent "
               "Vivi; give it a model and words in the Editor (NPCs).",
        "prop": "Click the floor to set a prop there, drawn as a square. It starts as a barrel; "
                "pick its model in the Editor (Props).",
        "spawn": "Where the player stands when the field loads without coming through a door "
                 "(New Game, a warp): the default entry point. Drawn as a triangle.",
        "arrival": "Where the player lands coming in through a door: one spot per entrance "
                   "number, the number the source field's gateway sends. Drawn as a diamond.",
    }

    # What the room is for, said ONCE -- as its accessible description, not as a display title over the
    # work: a crown (title + this line + a rule) cost the canvas ~80px (the owner, of the Place tab it
    # grew from: the work area was a "tiny section").
    TAGLINE = ("The field's room: click a thing to edit it, or place and draw on its own art or on its "
               "top-down map.")

    def __init__(self, pal, *, on_edit, on_open=None, scale=100, flag_fn=None, on_placed=None):
        super().__init__()
        self.pal = pal
        self.on_placed = on_placed
        self._sel_key = None                    # the tree key of the row shown selected (select_key)
        # The room loads ITSELF (direction B rung 1), off the GUI thread, a beat after a field is shown --
        # no Load click. A beat, because clicking down the tree feeds this doc once per row; only the field
        # still showing when the clicks stop is read. A load that failed is not retried on its own (a
        # missing install would otherwise be re-read on every click); Load retries it.
        # FF9MAPKIT_NO_ROOM_AUTOLOAD turns it off -- the suite sets it, so no test reads the developer's
        # install from a background thread.
        self._failed = set()                    # (source, camera) loads that failed: wait for a Load click
        self._auto = QTimer(self)
        self._auto.setSingleShot(True)
        self._auto.setInterval(250)
        self._auto.timeout.connect(self.maybe_autoload)
        self.setAccessibleDescription(self.TAGLINE)
        self.on_edit = on_edit
        self.on_open = on_open
        self.flag_fn = flag_fn                  # (member, data, kind) -> a once-flag to store | None
        self._member = None
        self._data = None                       # the OPEN doc's dict (the shell's reference)
        self._path = None
        self._donor = None
        self._blocked = None                    # protected_reason / no-donor text (placement refused)
        self._verbatim = False
        self._bundles = {}                      # (donor, cam_index) -> build_surface dict
        self._cam_pick = {}                     # surface source -> its chosen camera index
        self._region_rows_cache = []            # the last region_rows derivation (canvas feed)
        self._marker_rows_cache = []            # per fed marker: the row object it was drawn from
        self._loading = None                   # (source, ci) in flight, else None
        self._resume = set()                    # project sources the author loaded this session:
        #                                         re-read, unasked, on the way back (_resume_room)
        self._loader = _SurfaceLoader()
        self._loader.loaded.connect(self._on_loaded)
        self._loader.failed.connect(self._on_load_failed)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 10)
        root.setSpacing(8)

        # The control row is a SpillRow (the Cutscene scene bar's cure, finding P17): one
        # non-wrapping row floored the whole window at its SUM (1391px at 150% with a fork open,
        # over a 1280 window; at 1024/125% it crushed Load and the tool strip to '…'). Art | Map,
        # Load and camera LEAD; the tool strip and its cluster TAIL, dropping to a second line
        # only when the column cannot hold both. No field name: the breadcrumb and the form's own
        # overline name the field, and a name label's floor was the width the form beside the room
        # needed (the NPC form scrolled sideways at 1280 / 125 %); whose art Load brings is in its
        # tooltip and the room's note.
        lead = QWidget()
        row = QHBoxLayout(lead)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        # Art | Map (direction B rung 3): which view of the room the tools act on. The map stands in on
        # its own while there is no art (loading, failed, refused); the author can also CHOOSE it with the
        # art here -- true distances and the crowding rings, laid out from above. Art is off while there
        # is no art to show.
        self.view_strip = widgets.ToolStrip([
            ("art", "Art", "The room's own art: every click finds the real walkmesh under it."),
            ("map", "Map", "The room seen from straight above, north up, at true distances: place, "
                           "drag and draw zones here too.")])
        self.view_strip.button("art").setAccessibleName("Show the room's art")
        self.view_strip.button("map").setAccessibleName("Show the room's map")
        self.view_strip.changed.connect(self._on_view_changed)
        self._want_map = False                      # the author's own pick (the strip); the art else
        row.addWidget(self.view_strip)
        self.load_btn = QPushButton("Load the room")
        self.load_btn.clicked.connect(self._load_clicked)
        row.addWidget(self.load_btn)
        self.cam_label = QLabel("Camera")
        row.addWidget(self.cam_label)
        self.cam_box = QComboBox()
        self.cam_box.setAccessibleName("Camera")
        self.cam_box.setToolTip("A multi-camera field composites per camera — pick the angle "
                                "to place under.")
        self.cam_box.currentIndexChanged.connect(self._on_cam_changed)
        self.cam_label.setBuddy(self.cam_box)
        row.addWidget(self.cam_box)
        self.cam_box.setVisible(False)             # shown by _sync_cam_box on a multi-camera field
        self.cam_label.setVisible(False)
        row.addStretch(1)
        # The tail is itself a SpillRow: the tool strip LEADS, the active tool's cluster (the NPC/Prop/
        # Spawn/Arrival choice, or the zone kinds) TAILS. As one row the two were the room's width floor
        # -- ~560 px with Place's cluster -- and beside the Editor's form that floor pushed the form into a
        # sideways scroll (snap-caught, rung 2). Nested SpillRows cannot oscillate: each reads its
        # children's hints, never its own direction. The cluster spills ONCE MORE, its kinds leading and
        # their settings (an arrival's entrance, a door's target and entrance, a surface's mark) tailing:
        # Regions' one row -- Gateway, Event, Surface, to field, entrance -- floored the room at ~590 px
        # and the form beside it scrolled sideways again (snap-caught, rung 3).
        strip = QWidget()
        srow = QHBoxLayout(strip)
        srow.setContentsMargins(0, 0, 0, 0)
        srow.setSpacing(8)
        kinds = QWidget()
        row = QHBoxLayout(kinds)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        params = QWidget()
        prow = QHBoxLayout(params)
        prow.setContentsMargins(0, 0, 0, 0)
        prow.setSpacing(8)
        more = QWidget()                            # a door's second setting, which spills under its first
        mrow = QHBoxLayout(more)
        mrow.setContentsMargins(0, 0, 0, 0)
        mrow.setSpacing(8)
        # the room starts by PICKING (Select, the first tool), not by adding
        tools = [("select", "Select", "Click a placed thing or a zone to edit it beside the room; "
                                      "drag one to move it. The floor itself takes nothing."),
                 ("place", "Place", "Click the walkable footprint to place content — NPCs, "
                                    "props, spawn, arrival."),
                 ("regions", "Regions", "Draw zones on the art or the map — gateways, walk-in "
                                        "events, and surfaces (footstep surfaces and door strips) — "
                                        "4 clicks = one zone; Esc cancels a half-drawn one.")]
        self.tools = widgets.ToolStrip(tools)
        self.tools.changed.connect(lambda _k: self._apply_tool())
        srow.addWidget(self.tools)
        srow.addStretch(1)                          # packed left: the strip is not a ruler across the room
        self.mode_group = QButtonGroup(self)
        self.mode_btns = {}
        for key, label in self.MODES:
            rb = QRadioButton(label)
            rb.setAccessibleName(f"Place {label}")
            rb.setToolTip(self.MODE_TIPS[key])
            rb.toggled.connect(self._on_mode_toggled)
            rb.toggled.connect(self._on_place_what)
            self.mode_group.addButton(rb)
            self.mode_btns[key] = rb
            row.addWidget(rb)
        self.mode_btns["npc"].setChecked(True)
        self.ent_label = QLabel("entrance")
        prow.addWidget(self.ent_label)
        self.ent_box = QSpinBox()
        self.ent_box.setRange(0, 255)
        self.ent_box.valueChanged.connect(lambda _v: self._on_place_what(True))
        self.ent_box.setAccessibleName("Arrival entrance")
        self.ent_box.setToolTip("Which entrance index this arrival row serves — the value the "
                                "source door writes.")
        self.ent_label.setBuddy(self.ent_box)
        prow.addWidget(self.ent_box)
        # the Regions tool's own cluster (visible only while it is the active tool)
        self.rkind_group = QButtonGroup(self)
        self.rkind_btns = {}
        for key, label in (("gateway", "Gateway"), ("event", "Event"), ("surface", "Surface")):
            rb = QRadioButton(label)
            rb.setAccessibleName(f"Draw {label} zones")
            rb.setToolTip(self.RKIND_TIPS[key])
            rb.toggled.connect(self._on_rkind_toggled)
            self.rkind_group.addButton(rb)
            self.rkind_btns[key] = rb
            row.addWidget(rb)
        self.rkind_btns["gateway"].setChecked(True)
        self.gw_to_label = QLabel("to field")
        prow.addWidget(self.gw_to_label)
        self.gw_to = QSpinBox()
        self.gw_to.setRange(0, 32767)
        self.gw_to.setSpecialValueText("?")
        self.gw_to.setAccessibleName("Gateway target field id")
        self.gw_to.setToolTip("The field id this door sends the player to (a real field or "
                              "one of yours) — set it before or after drawing; the Editor "
                              "form edits it too.")
        self.gw_to_label.setBuddy(self.gw_to)
        prow.addWidget(self.gw_to)
        self.gw_ent_label = QLabel("entrance")
        mrow.addWidget(self.gw_ent_label)
        self.gw_ent = QSpinBox()
        self.gw_ent.setRange(0, 255)
        self.gw_ent.setAccessibleName("Gateway arrival entrance")
        self.gw_ent.setToolTip("Which entrance of the destination room this door arrives at: the "
                               "row it uses in that room's Per-door arrivals.")
        self.gw_ent_label.setBuddy(self.gw_ent)
        mrow.addWidget(self.gw_ent)
        self.sf_label = QLabel("marks")
        prow.addWidget(self.sf_label)
        self.sf_marks = QComboBox()
        for key, value in SURFACE_MARKS:              # item data is "key=value": a str survives
            self.sf_marks.addItem(_forms.surface_what({key: value}), f"{key}={value}")   # findData
        self.sf_marks.setAccessibleName("What a drawn surface marks")
        self.sf_marks.setToolTip("What the next surface you draw marks on the triangles inside it. "
                                 "The Editor form (Surfaces) holds a floor, or a second mark.")
        self.sf_label.setBuddy(self.sf_marks)
        prow.addWidget(self.sf_marks)
        for r in (row, prow, mrow):                 # every half packed left when spilled
            r.addStretch(1)
        cluster = widgets.SpillRow(kinds, widgets.SpillRow(params, more, margins=(0, 0, 0, 0)),
                                   margins=(0, 0, 0, 0))
        self.tool_row = widgets.SpillRow(strip, cluster, margins=(0, 0, 0, 0))
        self.control_row = widgets.SpillRow(lead, self.tool_row, margins=(0, 0, 0, 0))
        root.addWidget(self.control_row)

        self.canvas = BackdropCanvas(pal, scale=scale)
        self.canvas.surface_clicked.connect(self._on_surface_clicked)
        self.canvas.region_drawn.connect(self._on_region_drawn)
        self.canvas.region_changed.connect(self._on_region_changed)
        self.canvas.region_deleted.connect(self._on_region_deleted)
        self.canvas.region_retarget.connect(self._on_region_retarget)
        self.canvas.region_reword.connect(self._on_region_reword)
        self.canvas.region_opened.connect(self._on_region_opened)
        self.canvas.region_clicked.connect(self._on_region_clicked)
        self.canvas.marker_moved.connect(self._on_marker_moved)
        self.canvas.marker_clicked.connect(self._on_marker_clicked)
        self.canvas.marker_deleted.connect(self._on_marker_deleted)
        self.canvas.marker_opened.connect(self._on_marker_opened)
        # a canvas menu's answer is judged against what it was opened on (:101; one judge, Trace's too)
        self._menu_answers = MenuAnswers(self.canvas, row_at=self._menu_row,
                                         label_at=self._menu_label,
                                         say=lambda m: self._refresh(m, "warn"))
        self.canvas.click_refused.connect(lambda m: self._refresh(m, "warn"))
        root.addWidget(self.canvas, 1)
        # With no art to click -- loading, failed, refused (a bundled example, an installed copy, an
        # unsaved doc) -- or by the author's own pick (Art | Map), the field's TOP-DOWN MAP stands in, with
        # this doc's note above it (the canvas that carries the note is hidden then). The host FEEDS the
        # map -- the floor and every row, from the document alone (shell._feed_room_map) -- and this doc
        # ARMS it: the same tools as the art, its gestures in world (x, z) through the same ops (rung 3).
        self.room_map = roomsketch.RoomSketch(pal, scale, fill=True)
        self.room_map.setAccessibleName("Room map")
        self.room_map.floor_clicked.connect(self._on_map_floor)
        self.room_map.mark_moved.connect(self._on_map_moved)
        self.room_map.quad_drawn.connect(self._on_map_quad)
        self.room_map.refused.connect(lambda m: self._refresh(m, "warn"))
        self.room_map.picked.connect(self._on_map_picked)
        self._fb = QWidget()
        fb = QVBoxLayout(self._fb)
        fb.setContentsMargins(0, 0, 0, 0)
        fb.setSpacing(6)
        self.fallback_note = QLabel("")
        self.fallback_note.setProperty("role", "muted")
        self.fallback_note.setWordWrap(True)
        fb.addWidget(self.fallback_note)
        fb.addWidget(self.room_map, 1)
        self._fb.setVisible(False)
        root.addWidget(self._fb, 1)

        # the status line is the CANVAS's note (pinned over its top-left), not a row under it: the row
        # cost the canvas its height. Same QLabel contract -- text() reads what it says.
        self.status = self.canvas.note
        self.status.setProperty("role", "muted")
        self.show_none()

    # ---------------------------------------------------------------- the shell feed
    def show_none(self):
        self._member = self._data = self._path = self._donor = self._source = None
        self._scene = {}
        self._blocked = None
        self._verbatim = False
        self._region_rows_cache = []
        self._marker_rows_cache = []
        self.canvas.set_place_mode(False)
        self.canvas.set_region_mode(False)
        self.canvas.set_surface([])
        self.canvas.set_markers([])
        self.canvas.set_regions([])
        self.canvas.set_backdrop(None, None)
        self._sync_cam_box(1)
        self._sync_modes()
        # the constructor ends HERE, so this is the clusters' first sync: without it both tools'
        # controls showed until a field was fed, and their sum (~1140px) became the window floor
        self._sync_tool_clusters()
        self._sync_load_tip()
        self._refresh()

    def show_field(self, member, data, path, *, dirty=False, scene=None):
        """The one feed: the OPEN doc's parsed dict (by reference — the ops mutate exactly the
        buffer the Editor and Save see). Cheap by design: no disk here (the startup-spend law);
        the donor surface loads on the user's own Load click.

        ``scene``: the parsed Blender ``scene.toml`` the build overlays on this field (scene wins
        per key, rows merged by name -- ``build._merge_scene``). Place SHOWS what it places where
        the build puts it, marked as Blender's, and refuses to move, retarget or delete it or to
        set a [player] key it sets: those writes would land in the field.toml and the build would
        ship the scene's value anyway (finding P2). Never written."""
        from .. import build                        # lazy: the resolver, not the builder
        # "The same field" is the same SURFACE SOURCE (a project's own file, or a donor room), never
        # just the same name: every traced project is called PICTURE, and a name match kept the
        # previous room's art and walkmesh armed while clicks wrote into the new doc (finding P5).
        old = (self._member, self._source)
        self._member, self._data = member, data
        self._scene = scene if isinstance(scene, dict) else {}
        self._path = Path(path) if path else None
        self._donor = build.donor_field_id(data)
        self._verbatim = bool(data.get("verbatim_eb"))
        self._blocked = protected_reason(self._path) if self._path else None
        # ★ THE SURFACE'S SOURCE, NOT THE FIELD'S PROVENANCE. Place used to refuse anything without
        # a donor real room -- "a novel field places content in Blender or the Editor forms" -- but
        # what a surface actually needs is a CAMERA and a WALKMESH, and a novel field has both, by
        # construction and exactly. A composed room's camera is better known than a forked one's:
        # the composer solved it. One predicate blocked the floorplan composer, `ff9mapkit new` and
        # the Trace lane all at once, and it was about where the field came from, not about
        # geometry.
        # A fork that ships its OWN scene art ([[layers]]: an `import --editable` fork) is placed on
        # its own surface even though it records its donor: its walkmesh.obj may be reshaped and its
        # layers repainted, and the donor's real room would not show either.
        own_scene = bool(data.get("layers") or self._scene.get("layers"))   # (the scene's win)
        self._source = (("real", self._donor) if self._donor is not None and not own_scene
                        else ("project", str(self._path)) if self._path else None)
        same = old == (self._member, self._source)
        if self._blocked is None and self._source is None:
            self._blocked = ("this field has not been saved to disk yet — Place needs a file to "
                             "resolve its camera and walkmesh from")
        self._sync_load_tip()
        if not same:                                # (a late load of the old room never lands here:
            #                                         _on_loaded applies only the request it waits for)
            if self._loading is None or self._loading != getattr(self, "_stale_load", None):
                self._loading = None                # ...but a load already marked stale STAYS "in
            #                                         flight": were it forgotten, a second Load of the
            #                                         same room could start beside it, and whichever
            #                                         of the two landed LAST would be the one cached
            self._drop_project_surfaces()           # coming back to a project room re-reads it (P4)
            self._clear_surface()
        bundle = self._bundle()
        if bundle is not None and self._blocked is None:
            self._apply_bundle(bundle, refit=not same)
        else:
            self._sync_modes()
            self._refresh()
            self._resume_room()
            self._auto.start()                      # (re)started per feed: only the last field is read

    # ★ A PROJECT SURFACE IS KEPT ONLY WHILE THE AUTHOR STAYS HERE, ON THAT ROOM (review finding P4).
    # Its files can be rewritten whenever the author is elsewhere (a Blender re-export, a Floorplan
    # recompose, a hand edit), and a cached one re-armed on the way back let clicks raycast a floor
    # that no longer exists. Leaving the tab or the room drops it; Load reads the files again. The
    # edit re-feeds (one per placed click) happen while staying, so they keep it. A donor room's
    # surface is the install's and stays cached for the session.
    def hideEvent(self, e):
        if not e.spontaneous():                    # the author LEFT the tab. (A minimised window is a
            #                                        spontaneous hide: nobody went anywhere, and
            #                                        dropping the room there threw away a half-drawn
            #                                        region quad for nothing.)
            self._drop_project_surfaces()
            if self._loading is not None and self._loading[0][0] == "project":
                self._stale_load = self._loading   # ...and a read still in flight lands on a hidden
            #                                        tab: it must not be cached and re-armed on return
            if self._source is not None and self._source[0] == "project":
                self._clear_surface(keep_view=True)
        super().hideEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._resume_room)    # after the shell's own re-feed, whichever is first
        self._auto.start()                         # back on the room: read what is missing

    def _resume_room(self):
        """Dropping a project room on the way out is what keeps a stale floor from being clicked;
        making the author press Load again on every return would be the price. So a room they had
        loaded is read again, unasked and off the GUI thread, when they are back on it -- always
        from disk, never from the cache. Only while this tab is SHOWING (a hidden tab reads no
        disk), and never again after a load of it failed (that one waits for a real click)."""
        key = (self._source, self._cam_index())
        if (self.isVisible() and self._blocked is None and self._data is not None
                and self._source is not None and self._source in self._resume
                and key not in self._bundles and self._loading != key):
            self._resumed = key                        # the same room again: keep the author's view
            self.on_load()

    def _drop_project_surfaces(self):
        for key in [k for k in self._bundles if k[0][0] == "project"]:
            del self._bundles[key]

    def _clear_surface(self, *, keep_view=False):
        """Nothing drawn and nothing clickable: no floor stays armed that this doc cannot vouch for.
        ``keep_view``: the same room is about to be read again (a tab round trip), so the author's
        zoom and pan stay where they were."""
        self.canvas.set_backdrop(None, None, refit=not keep_view)
        self.canvas.set_surface([])
        self.canvas.set_markers([])
        self.canvas.set_regions([])
        # ...and the rows those indices stood for go with them: a cache left behind paired an index
        # the canvas emitted for the OLD field's zone with the NEW field's dict (audit :101)
        self._region_rows_cache = []
        self._marker_rows_cache = []
        self.canvas.set_selection()
        self.canvas.set_place_mode(False)
        self.canvas.set_region_mode(False)
        self.canvas.set_select_mode(False)

    @staticmethod
    def _is_file(a, b) -> bool:
        """One file under two spellings (a junction, a subst drive, another case) is still one."""
        try:
            return os.path.samefile(a, b)
        except (OSError, ValueError):
            return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))

    def forget_surface(self, path):
        """Drop every cached surface built from the PROJECT file ``path``: its walkmesh, camera
        or art changed on disk (a Trace regenerate), and a cached project surface is re-applied
        on every re-feed while the author stays on it — so the art and the floor the clicks
        raycast would stay the OLD ones until the next Load click. A load of it still
        IN FLIGHT read the old files too: its result is thrown away when it lands. A donor
        room's surface (``("real", id)``) is the install's, not this file's, and stays."""
        def ours(source):
            return source is not None and source[0] == "project" and self._is_file(source[1], path)
        for key in [k for k in self._bundles if ours(k[0])]:
            del self._bundles[key]
        if self._loading is not None and ours(self._loading[0]):
            self._stale_load = self._loading

    # ---------------------------------------------------------------- surface load
    def _room_words(self):
        """Whose art Load brings: a donor room's, or this field's own (novel, traced, composed,
        an editable fork) -- Place serves every lane, and says which one it is on."""
        if self._source is not None and self._source[0] == "real":
            return f"donor field #{self._source[1]}'s"
        return "this field's own"

    def _sync_load_tip(self):
        if self._source is None:
            tip = "Open a field first: Load reads its camera, walkmesh and art."
        elif self._source[0] == "real":
            tip = (f"Extract donor field #{self._source[1]}'s camera and walkmesh and composite its "
                   "background (cached after the first load).")
        else:
            tip = ("Read this field's own camera, walkmesh and art from its files (read again on "
                   "every Load, so a re-export shows).")
        self.load_btn.setToolTip(tip)

    def _cam_index(self):
        # by SOURCE, not by name: another file called PICTURE has its own cameras (finding P29)
        return self._cam_pick.get(self._source, 0)

    def _bundle(self):
        if self._source is None:
            return None
        return self._bundles.get((self._source, self._cam_index()))

    def _load_clicked(self):
        """The author's own Load: it always asks, even for a room whose last read failed."""
        if self._source is not None:
            self._failed.discard((self._source, self._cam_index()))
        self.on_load()

    def maybe_autoload(self) -> bool:
        """Start reading the room ON ITS OWN, when the Editor shows a field whose room is not here yet --
        True when a read was started. Never for a refused field, one already loaded or loading, one whose
        last read failed (Load asks again), a doc that is not on screen, or with
        FF9MAPKIT_NO_ROOM_AUTOLOAD set."""
        if os.environ.get("FF9MAPKIT_NO_ROOM_AUTOLOAD"):
            return False
        if self._blocked is not None or self._source is None or self._data is None or not self.isVisible():
            return False
        key = (self._source, self._cam_index())
        if key in self._bundles or self._loading == key or key in self._failed:
            return False
        self.on_load()
        return True

    def on_load(self):
        if self._blocked is not None or self._source is None or self._data is None:
            self._refresh()
            return
        key = (self._source, self._cam_index())
        # A donor room is the install's and never changes; a PROJECT room is read from files the
        # author can rewrite at any time (a Blender re-export, a Floorplan recompose, a hand edit),
        # so an explicit Load of one always goes back to disk -- it is cheap. (Review finding P4.)
        if key in self._bundles and key[0][0] == "real":
            self._apply_bundle(self._bundles[key], refit=True)
            return
        if self._loading == key:
            return
        if key[0][0] == "project":
            self._resume.add(key[0])                # the author wants THIS room on the canvas
        self._loading = key
        self.load_btn.setEnabled(False)
        angle = f" (camera {key[1]})" if self.cam_box.count() > 1 else ""
        if key[0][0] == "real":
            self._refresh(f"Loading donor field #{key[0][1]}{angle} — extracting its art, camera "
                          "and walkmesh…")
        else:
            self._refresh(f"Loading {self._member}{angle} — reading its camera, walkmesh and art…")
        self._loader.start(*key)

    def _settle(self, key) -> bool:
        """A load ``key`` ended: True when it is the room and camera on screen, so its outcome is
        shown. Only the load being waited for clears the wait and re-enables Load; any other (the
        previous room's, another camera's) never touches either (finding P6). A result for the
        room on screen is shown even when the wait was forgotten on the way: Load on A, a glance
        at B, back on A -- it is still the one asked for."""
        if getattr(self, "_stale_load", None) == key:
            self._stale_load = None
        if key == self._loading:
            self._loading = None
            self.load_btn.setEnabled(self._blocked is None and self._data is not None)
        return key == (self._source, self._cam_index())

    def _on_loaded(self, key, bundle):
        stale = getattr(self, "_stale_load", None) == key   # forget_surface ran while this one
        mine = self._settle(key)                             # was reading the OLD files
        if stale:
            if mine:
                self._refresh("The room changed on disk while it was loading — press Load the "
                              "room again.", "warn")
            self._resume_room()                     # (a room the author had loaded is simply read again)
            return                                  # never cached
        self._bundles[(bundle["source"], bundle["cam_index"])] = bundle
        if mine:                                    # (any other: cached, not applied)
            # a pick the room no longer has came back clamped: the pick follows it
            self._cam_pick[self._source] = bundle["cam_index"]
            resumed, self._resumed = getattr(self, "_resumed", None) == key, None
            self._apply_bundle(bundle, refit=not resumed)

    def _on_load_failed(self, key, msg):
        self._resume.discard(key[0])               # do not retry a failing read on every re-feed
        self._failed.add(key)                      # ...nor on its own (autoload): Load asks again
        if self._settle(key):
            # a failed re-read leaves no floor behind: the old one is not what is on disk (P4)
            self._bundles.pop(key, None)
            self._clear_surface()
            self._refresh(f"Could not load the room: {msg}", "error")

    def _apply_bundle(self, bundle, *, refit):
        # the art is decoded ONCE per bundle: a bundle is re-applied on every feed, and the Editor's room
        # is fed on every tree click (a Load makes a new bundle, so a re-read art is never this one)
        pm = bundle.get("_pixmap")
        if pm is None:
            pm = QPixmap(bundle["png"]) if bundle["png"] else None
            if pm is not None and pm.isNull():
                pm = None                           # the art is there and will not decode: said (:212)
                bundle["art_note"] = bundle.get("art_note") or (
                    f"its art {Path(bundle['png']).name} could not be read")
                bundle["art_state"] = "warn"
            bundle["_pixmap"] = pm if pm is not None else False
        pm = pm or None
        self.canvas.set_backdrop(pm, bundle["cam"], refit=refit)
        self.canvas.set_surface(bundle["tris"], bundle["floors"])
        self._sync_cam_box(bundle["n_cams"])
        self._sync_modes()
        self._refresh_markers()
        self._refresh_regions()
        self._apply_tool()                          # activates the current tool's click mode

    def _sync_cam_box(self, n_cams):
        self.cam_box.blockSignals(True)
        self.cam_box.clear()
        for i in range(max(1, n_cams)):
            self.cam_box.addItem(f"camera {i}")
        self.cam_box.setCurrentIndex(min(self._cam_index(), max(1, n_cams) - 1))
        self.cam_box.blockSignals(False)
        multi = n_cams > 1
        self.cam_box.setVisible(multi)
        self.cam_label.setVisible(multi)

    def _on_cam_changed(self, i):
        if self._source is None or i < 0 or i == self._cam_index():
            return
        self._cam_pick[self._source] = int(i)
        self.on_load()                              # cached per (donor, camera) -> instant when warm

    # ---------------------------------------------------------------- placement
    def _mode(self):
        for key, _label in self.MODES:
            if self.mode_btns[key].isChecked():
                return key
        return "npc"

    def _on_mode_toggled(self, _on=False):
        """The entrance spinner belongs to the ARRIVAL mode alone — visible only while it is the
        selected (and permitted) placement, under the Place tool."""
        if getattr(self, "ent_box", None) is None:
            return                               # construction order: the radios exist before the spinner
        placing = getattr(self, "tools", None) is None or self.tools.current() == "place"
        arrival = (placing and self.mode_btns["arrival"].isChecked()
                   and self.mode_btns["arrival"].isEnabled())
        self.ent_box.setVisible(arrival)
        self.ent_label.setVisible(arrival)

    # ---------------------------------------------------------------- rung 4: the tool strip
    def _apply_tool(self):
        """ONE owner of tool -> canvas click semantics: Place raycasts, Regions draws quads —
        and neither arms without a loaded surface (the camera is the conversion)."""
        loaded = self._bundle() is not None and self._blocked is None and self._data is not None
        tool = self.tools.current()
        if loaded and tool == "regions":
            self.canvas.set_region_mode(True)
        elif loaded and tool == "select":
            self.canvas.set_select_mode(True)
        elif loaded:
            self.canvas.set_place_mode(True)
        else:
            self.canvas.set_place_mode(False)
            self.canvas.set_region_mode(False)
            self.canvas.set_select_mode(False)
        self._sync_tool_clusters()
        self._refresh()

    def _sync_tool_clusters(self):
        """The control row shows exactly the active tool's cluster (a strip that grows on
        selection shrinks the canvas out from under itself — visibility swaps, never adds)."""
        if getattr(self, "sf_marks", None) is None:
            return                               # construction order: radios fire before the boxes
        placing = self.tools.current() == "place"
        drawing = self.tools.current() == "regions"   # (Select has no cluster: it adds nothing)
        gw = drawing and self.rkind_btns["gateway"].isChecked()
        sf = drawing and self.rkind_btns["surface"].isChecked()
        arrival = (placing and self.mode_btns["arrival"].isChecked()
                   and self.mode_btns["arrival"].isEnabled())
        want = {**{b: placing for b in self.mode_btns.values()},
                **{b: drawing for b in self.rkind_btns.values()},
                **{w: gw for w in (self.gw_to_label, self.gw_to, self.gw_ent_label, self.gw_ent)},
                **{w: sf for w in (self.sf_label, self.sf_marks)},
                **{w: arrival for w in (self.ent_label, self.ent_box)}}
        # the outgoing cluster is HIDDEN before the incoming one shows: showing a widget activates every
        # ancestor's layout on the spot, so for a moment both clusters stood in one row -- and that SUM was
        # cached as the room's width floor (672 px offscreen, Regions -> Place) until something else
        # happened to re-measure it
        for w, on in want.items():
            if not on:
                w.setVisible(False)
        for w, on in want.items():
            if on:
                w.setVisible(True)
        self._on_mode_toggled()

    # ---------------------------------------------------------------- the Blender scene (P2)
    def _view(self) -> dict:
        """The field as the build sees it: the open doc with its scene.toml overlaid. Read-only --
        every write goes to ``self._data``."""
        if not self._scene or self._data is None:
            return self._data or {}
        from .. import build
        return build._merge_scene(self._data, self._scene)

    def _scene_names(self, kind) -> set:
        return {e.get("name") for e in self._scene.get(kind, []) or []
                if isinstance(e, dict) and e.get("name")}

    def _scene_twin(self, kind, i):
        """The scene.toml row the BUILD joins to field row ``i`` of ``kind``, else None -- the one join
        (:func:`..scene.entityjoin.merge_entities`): ``row = i`` first, then the name, then the legacy
        in-order pairing. A name-only match missed every unnamed imported door the add-on carries by
        ``row``: deleting door 0 here shifted every later door onto the wrong scene row (the build then
        failed "needs a 'to'"), and a corner drag wrote a zone the scene's own overrode."""
        from ..scene.entityjoin import row_key
        own = [b for b in (self._data or {}).get(kind) or [] if isinstance(b, dict)]
        scene = [s for s in self._scene.get(kind) or [] if isinstance(s, dict)]
        if not 0 <= i < len(own):
            return None
        twin = None
        for s in scene:
            if row_key(s) == i:
                twin = s                              # a repeated key: the last wins, as the build's
        if twin is not None:
            return twin
        name = own[i].get("name")
        if name is not None:
            for s in scene:
                if row_key(s) is None and s.get("name") == name:
                    twin = s
            return twin
        keyless = [s for s in scene if row_key(s) is None and s.get("name") is None]
        unnamed = [k for k, b in enumerate(own) if b.get("name") is None]
        if keyless and not any("row" in s for s in scene) and len(keyless) == len(unnamed):
            return keyless[unnamed.index(i)]
        return None

    def _scene_player(self, key) -> bool:
        pl = self._scene.get("player")
        return isinstance(pl, dict) and key in pl

    # the author's words for what a scene.toml key sets (never the key itself)
    _SCENE_WORDS = {"to": "target", "zone": "zone", "message": "message", "entrance": "entrance",
                    "pos": "position"}
    # why a verbatim fork takes no spawn/arrival: the radios' tooltip and a marker drag's refusal
    _VERBATIM_ENTRY = ("a verbatim fork runs the donor's own entry sequence — spawn/arrival rows "
                       "are ignored on it (the donor's real per-door arrivals carry)")
    _PLAYER_WORDS = {"spawn": "the spawn point", "arrival": "the arrival points"}
    _FIELD_ID_PROMPT = "Destination field id (a stock field or one of yours):"

    @staticmethod
    def _blender_says(what):
        return (f"Placed in Blender — the scene.toml sets {what}, so a change here would not "
                "ship. Change it in Blender and re-export, then press F5.")

    def _shift_refusal(self, kind, i):
        """Why deleting field row ``i`` of ``kind`` would break the scene join, else None. A scene.toml row
        joined by ``row = k`` (the add-on's way for unnamed imported rows) is matched by POSITION: deleting
        any field row before it shifts it onto the next field row -- even when the deleted row has no twin
        of its own -- and the build then fails ("needs a 'to'") or ships a zone on the wrong door."""
        from ..scene.entityjoin import row_key
        later = [s for s in self._scene.get(kind) or []
                 if isinstance(s, dict) and isinstance(row_key(s), int) and row_key(s) > i]
        if not later:
            return None
        return (f"Placed in Blender — {len(later)} later {kind} row(s) in the scene.toml are joined to this "
                "field by position, so deleting this one here would move them onto the wrong rows. Delete "
                "it in Blender and re-export, then press F5.")

    def _scene_refusal(self, r, key, thing="this zone"):
        """Why Place must not write ``key`` of canvas row ``r`` (None = delete it), else None.
        ``thing``: what to call a scene-only row the add-on wrote without a name."""
        srow = r.get("scene")
        # No field.toml row to write, named or NOT: the add-on writes no name= for an unnamed
        # gateway or event, so a scene-only row need not match a scene name (review of P2).
        if r.get("data_index") is None:
            name = (srow or {}).get("name") or thing
            return (f"Placed in Blender — {name} lives only in the scene.toml; change or delete "
                    "it in Blender and re-export, then press F5.")
        if srow is None:
            return self._shift_refusal(r["kind"], r["data_index"]) if key is None else None
        name = srow.get("name") or thing            # an unnamed twin (joined by row =)
        if key is None:
            return (f"Placed in Blender — {name} is in the scene.toml too, so deleting it "
                    "here would still ship the scene's one. Delete it in Blender and re-export, "
                    "then press F5.")
        if key in srow:
            return self._blender_says(f"{name}'s {self._SCENE_WORDS.get(key, key)}")
        return None

    def _refuse_for_scene(self, r, key) -> bool:
        why = self._scene_refusal(r, key)
        if why is None:
            return False
        self._refresh_regions()                     # a dragged quad snaps back to where it ships
        self._refresh(why, "warn")
        return True

    def _on_rkind_toggled(self, on=False):
        self._sync_tool_clusters()
        if on and getattr(self, "status", None) is not None:   # (construction checks one first)
            self._refresh()                       # the status names the kind being drawn

    def _refresh_regions(self):
        """Re-derive the canvas's region feed from the OPEN doc (both region laws judged in
        ``region_rows`` — the overlap starvation and the engine-fan audit)."""
        if self._data is None or self._blocked is not None or self._bundle() is None:
            self._region_rows_cache = []
            self.canvas.set_regions([])
            self._apply_selection()
            return
        view = self._view()
        rows = region_rows(view)                     # judged as the build ships them
        for r in rows:
            # the merge keeps the field's rows in order and appends scene-only ones, so a row
            # below the field list's length IS that field row; past it, there is none to write
            n_own = len(self._data.get(r["kind"], []) or [])
            r["data_index"] = r["index"] if r["index"] < n_own else None
            if r["data_index"] is not None:
                r["scene"] = self._scene_twin(r["kind"], r["data_index"])
            else:                                    # a scene-only row: its own scene entry, if named
                name = (view.get(r["kind"]) or [])[r["index"]].get("name")
                r["scene"] = next((e for e in self._scene.get(r["kind"], []) or []
                                   if isinstance(e, dict) and name and e.get("name") == name), None)
            if r["scene"] is not None or r["data_index"] is None:
                r["label"] += " (Blender)"
            if r["data_index"] is None:
                # no field.toml row at all: EVERY gesture is refused (_scene_refusal), so the
                # canvas must not offer one -- no grab cursor, no handles, no menu, no Delete
                r["locked"] = self._scene_refusal(r, None)
        bundle = self._bundle()
        for r in surface_rows(self._data, bundle["tris"], bundle["floors"], bundle.get("floor_names"),
                              refusal=self._surface_refusal(), judge=view):
            r["i"] = len(rows)
            r["data_index"] = r["index"]           # rows live in the field.toml alone (no scene twin)
            r["scene"] = None
            r["open"] = self.on_open is not None
            rows.append(r)
        self._region_rows_cache = rows
        self.canvas.set_regions(self._region_rows_cache)
        self._apply_selection()                     # the indices are this feed's

    def _surface_refusal(self):
        """Why the Surface kind cannot draw here, else None: the field has no walkmesh of its own to
        mark (the build's judge), or the canvas is a donor's room -- its triangles are not the ones
        this field builds, so a highlight on them would be a guess."""
        from .. import build                        # lazy: the judge, not the builder
        if self._data is None:
            return None
        home = build.surface_home_problem(self._view())
        if home:
            return home.removeprefix("[[surface]]: ")
        if self._source is not None and self._source[0] == "real":
            return (f"this canvas is donor field #{self._source[1]}'s own walkmesh, not one this "
                    "field builds -- a surface marks the walkmesh built from this field's own files")
        return None

    # ★ AN ANSWER BELONGS TO THE FIELD IT WAS ASKED FOR (audit :101). Every prompt here -- the
    # stacked-floor menu on a click or a marker drag, a door's target, an event's words, and the
    # canvas's right-click menus (judged by backdrop.MenuAnswers, below) -- runs a nested event
    # loop, and the shell can re-feed this doc under it: a Trace regenerate drops the surface and
    # reloads the field, a first Generate opens another one. The spot the author chose was found on
    # the OLD floor, and the row it would write may be the old dict's. So each of this doc's own
    # prompts takes a snapshot before it asks and writes nothing when the field moved while the
    # author answered.
    def _snapshot(self):
        """What a prompt's answer is for: the open doc's dict, its name, its surface source and the
        surface (the bundle) the gesture was made on."""
        return (self._data, self._member, self._source, self._bundle())

    def _moved_under(self, snap) -> bool:
        """True when the field changed since ``snap`` (:meth:`_snapshot`): another dict (a reload, or
        another field), another member or surface source, or the surface the gesture was made on
        dropped or replaced. A surface that ARRIVED (a load landing under a map gesture, made with
        no surface) moves nothing the gesture used."""
        data, member, source, bundle = snap
        return (self._data is not data or self._member != member or self._source != source
                or (bundle is not None and self._bundle() is not bundle))

    # ...and the canvas's own right-click menus are prompts too. Their answer is a bare INDEX into
    # this doc's last feed, emitted after the menu's event loop: a reload under it re-feeds the rows,
    # and the index then names another zone or marker -- or one of another field (a Delete chosen on
    # door0 deleted the next field's door). So the canvas says when a menu opens; the row it was
    # opened on (the object below) and its words are held (backdrop.MenuAnswers, this doc's
    # self._menu_answers), and an answer whose row moved under it writes nothing. The row is all
    # those answers act on, so a snapshot is not held for them: a surface swapped under the menu,
    # this field's rows untouched, changes nothing a Delete or a rotate writes.
    def _menu_row(self, kind, i):
        """The field.toml ROW (the object) the canvas's ``kind`` index ``i`` stands for now, or None."""
        if self._data is None:
            return None
        if kind == "marker":
            return self._marker_rows_cache[i]["row"] if 0 <= i < len(self._marker_rows_cache) else None
        if not 0 <= i < len(self._region_rows_cache):
            return None
        r = self._region_rows_cache[i]
        rows = self._data.get(r["kind"]) or []
        k = r.get("data_index")
        return rows[k] if k is not None and 0 <= k < len(rows) else None

    def _menu_label(self, kind, i):
        """What the menu was opened on, in words (its refusal names it)."""
        if kind == "marker":
            if 0 <= i < len(self._marker_rows_cache):
                return self._marker_words(self._marker_rows_cache[i])
        elif 0 <= i < len(self._region_rows_cache):
            row = self._menu_row(kind, i)
            return ((row.get("name") if isinstance(row, dict) else None)
                    or self._region_rows_cache[i].get("label"))
        return None

    def _on_region_drawn(self, quad):
        if self._blocked is not None or self._data is None:
            self._refresh()
            return
        # A door with no target, and every event, ask right away (P27): the answer and the zone
        # land as ONE undo step; Cancel keeps the flagged placeholder. Asked BEFORE any write,
        # and the answer goes only to the field it was asked for (the dialog is modal, and the
        # shell can re-feed under it).
        if self.rkind_btns["surface"].isChecked():
            self._draw_surface(quad)
            return
        snap = self._snapshot()
        gateway = self.rkind_btns["gateway"].isChecked()
        to = self.gw_to.value() if gateway else None
        if gateway and not to:
            asked = self._ask_field_id(0)
        elif not gateway:
            asked = self._ask_message("")
        else:
            asked = None
        if self._moved_under(snap):
            # true whether THIS field was reloaded or another one opened under the prompt
            self._refresh("The field changed while you answered — the zone was not drawn.",
                          "warn")
            return
        state = ""
        if gateway:
            to = to or asked or 0
            label = place_gateway(self._data, quad, to, self.gw_ent.value(),
                                  taken=self._scene_names("gateway"))
            note = label + ("" if to else " — set its target ('to field', or the Editor form)")
        else:
            note = label = place_event(
                self._data, quad, taken=self._scene_names("event"),
                flag=(self.flag_fn(self._member, self._data, "event")
                      if self.flag_fn and self._member else None))
            if asked is not None:
                try:
                    set_event_message(self._data, len(self._data["event"]) - 1, asked)
                except ValueError as e:             # the blank-line rule, from its one owner
                    note += (f" — kept the placeholder: {e}. Right-click it → Set message.")
                    state = "warn"
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_regions()
        self._refresh(note, state)
        self._placed("gateway" if gateway else "event")

    def _draw_surface(self, quad):
        why = self._surface_refusal()
        if why is not None:                         # (the radio is off then; a late draw still asks)
            self._refresh(f"No surface drawn — {why}.", "warn")
            return
        key, _, value = str(self.sf_marks.currentData() or "footstep=alt").partition("=")
        label = place_surface(self._data, quad, key, value)
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_regions()
        mine = next((r for r in reversed(self._region_rows_cache) if r["kind"] == "surface"), None)
        warn = (mine or {}).get("warn")
        n = len((mine or {}).get("picked") or [])
        note = f"{label} — {n} triangle{'' if n == 1 else 's'} marked, filled in"
        self._refresh(f"{note} · {warn}" if warn else       # warn: the status line wears the mark
                      note + " · a floor, or a second mark, in the Editor (Surfaces)", "warn" if warn else "")
        self._placed("surface")

    def _on_region_opened(self, i):
        """A surface's menu, Edit in the Editor: its form holds what it marks and its floor."""
        i = self._menu_answers.lands_at("region", i, "opened")
        if i is None:
            return
        if self.on_open is None or not 0 <= i < len(self._region_rows_cache):
            return
        r = self._region_rows_cache[i]
        if r["kind"] == "surface" and r.get("data_index") is not None:
            self.on_open(self._member, f"surface:{r['data_index']}")

    def _on_region_clicked(self, i):
        """Select mode: a click on a zone opens its row's form (gateways, events and surfaces alike).
        A zone only Blender's scene.toml draws has no row here to open -- said, never guessed."""
        if self.on_open is None or self._data is None or not 0 <= i < len(self._region_rows_cache):
            return
        r = self._region_rows_cache[i]
        if r.get("data_index") is None:
            self._refresh(self._blender_only(r["label"]), "warn")
            return
        self.on_open(self._member, f"{r['kind']}:{r['data_index']}")

    @staticmethod
    def _blender_only(label):
        return (f"{label} comes from the Blender scene.toml — this field has no row of its own for "
                "it to edit here.")

    def _placed(self, kind):
        """Tell the host which row a placement or a drawn zone just made (``on_placed``): the LAST row
        of its list -- every op here appends -- or ``player`` for a spawn or an arrival."""
        if self.on_placed is None or self._data is None or self._member is None:
            return
        if kind == "player":
            key = "player"
        else:
            n = len(self._data.get(kind) or [])
            if not n:
                return
            key = f"{kind}:{n - 1}"
        self.on_placed(self._member, key)

    # ---------------------------------------------------------------- the selection (the Editor)
    def select_key(self, key):
        """Draw the row the Editor has open as SELECTED: ``key`` as the tree has it (``npc:2``,
        ``gateway:0``, ``player`` -- the spawn and every arrival), or None. Kept as the key and
        re-resolved after every feed, by the row OBJECT, so a re-feed or an earlier delete can never
        leave the ring on a neighbour."""
        self._sel_key = key
        self._apply_selection()

    def _apply_selection(self):
        marks, zones = set(), set()
        key = self._sel_key
        if key and self._data is not None:
            kind, _, idx = str(key).partition(":")
            if kind == "player":
                marks = {n for n, e in enumerate(self._marker_rows_cache)
                         if e["kind"] in ("spawn", "arrival")}
            elif idx.isdigit():
                rows = self._data.get(kind) or []
                row = rows[int(idx)] if int(idx) < len(rows) else None
                if row is not None:
                    marks = {n for n, e in enumerate(self._marker_rows_cache)
                             if e["kind"] == kind and e["row"] is row}
                    zones = {r["i"] for r in self._region_rows_cache
                             if r["kind"] == kind and r.get("data_index") == int(idx)}
        self.canvas.set_selection(marks, zones)

    def _on_region_changed(self, i, quad):
        i = self._menu_answers.lands_at("region", i)   # (the rotate; a drag answers at once)
        if i is None:
            return
        if self._data is None or not 0 <= i < len(self._region_rows_cache):
            return
        r = self._region_rows_cache[i]
        if self._refuse_for_scene(r, "zone"):
            return
        label = move_zone(self._data, r["kind"], r["data_index"], quad)
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_regions()
        self._refresh(f"{label} · {r['label']}")

    def _on_region_deleted(self, i):
        i = self._menu_answers.lands_at("region", i, "deleted")
        if i is None:
            return
        if self._data is None or not 0 <= i < len(self._region_rows_cache):
            return
        r = self._region_rows_cache[i]
        if self._refuse_for_scene(r, None):
            return
        label = delete_region(self._data, r["kind"], r["data_index"])
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_regions()
        self._refresh(label)

    def _on_region_retarget(self, i):
        i = self._menu_answers.lands_at("region", i)   # the menu that led here (its prompt: below)
        if i is None:
            return
        if self._data is None or not 0 <= i < len(self._region_rows_cache):
            return
        r = self._region_rows_cache[i]
        if r["kind"] != "gateway" or self._refuse_for_scene(r, "to"):
            return
        row = (self._data.get("gateway", []) or [])[r["data_index"]]
        cur = row.get("to")
        if cur is not None and not isinstance(cur, int):   # "worldmap", "hub": the id dialog cannot say it
            from .. import hometoml
            self._refresh(f"{row.get('name') or 'The door'} leads to {hometoml.place_said(cur) or repr(cur)}, not a "
                          "field — change where it leads in the Editor form (Gateways).", "warn")
            return
        snap = self._snapshot()
        to = self._ask_field_id(cur or 0)
        if to is None:
            return
        if self._moved_under(snap):                 # the index was the old field's (audit :101)
            self._refresh(f"The field changed while you answered — "
                          f"{row.get('name') or 'the door'}'s target was not changed.", "warn")
            return
        label = set_gateway_target(self._data, r["data_index"], to)
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_regions()
        self._refresh(label)

    def _on_region_reword(self, i):
        i = self._menu_answers.lands_at("region", i)   # the menu that led here (its prompt: below)
        if i is None:
            return
        if self._data is None or not 0 <= i < len(self._region_rows_cache):
            return
        r = self._region_rows_cache[i]
        if r["kind"] != "event" or self._refuse_for_scene(r, "message"):
            return
        cur = (self._data.get("event", []) or [])[r["data_index"]].get("message") or ""
        snap = self._snapshot()
        text = self._ask_message("" if cur == "..." else cur)
        if text is None:
            return
        if self._moved_under(snap):                 # the index was the old field's (audit :101)
            self._refresh(f"The field changed while you answered — {r['label']}'s message was not "
                          "changed.", "warn")
            return
        try:
            label = set_event_message(self._data, r["data_index"], text)
        except ValueError as e:                     # '' builds clean and shows nothing in-game
            self._refresh(f"Kept {r['label']}'s message — {e}. Type the words, or Cancel.", "warn")
            return
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_regions()
        self._refresh(label)

    def _ask_field_id(self, current):
        """Instance dialog behind a seam (a static execs in C++ past every test patch). The dialog
        is this doc's child, so it is freed once its value is read -- each prompt used to leave one
        hidden dialog under the Place tab for the session."""
        dlg = self._field_id_dialog(current)
        return widgets.exec_and_free(dlg, dlg.intValue, run=self._exec_dialog)

    def _field_id_dialog(self, current):
        """The target prompt as built (apart from its exec, so a test can read what it shows)."""
        from PySide6.QtWidgets import QInputDialog
        dlg = QInputDialog(self)
        dlg.setInputMode(QInputDialog.InputMode.IntInput)
        dlg.setIntRange(1, 32767)
        dlg.setIntValue(max(1, int(current) if isinstance(current, int) and current > 0 else 1))
        dlg.setWindowTitle("Gateway target")
        dlg.setLabelText(self._FIELD_ID_PROMPT)
        return dlg

    def _ask_message(self, current):
        """Instance dialog behind a seam (a static execs in C++ past every test patch); freed once
        its words are read, as the target prompt is."""
        from PySide6.QtWidgets import QInputDialog
        dlg = QInputDialog(self)
        dlg.setInputMode(QInputDialog.InputMode.TextInput)
        dlg.setTextValue(str(current))
        dlg.setWindowTitle("Event message")
        dlg.setLabelText("The line this zone shows on walk-in:")
        return widgets.exec_and_free(dlg, dlg.textValue, run=self._exec_dialog)

    def _exec_dialog(self, dlg):
        """Run a prompt modal and return its result code -- a seam, so a test answers the real
        dialog as built (no popup) and can read that it was freed after. The prompts spend it as
        :func:`widgets.exec_and_free`'s ``run``, so the one freer frees them."""
        return dlg.exec()

    def _sync_modes(self):
        """Placement affordances match what the BUILD will honour: a verbatim fork runs the
        donor's own entry sequence, so spawn/arrival are refused there (not silently dropped)."""
        blocked = self._blocked is not None or self._data is None
        for tool in ("select", "place", "regions"):
            self.tools.button(tool).setEnabled(not blocked)
        for key, _label in self.MODES:
            self.mode_btns[key].setEnabled(not blocked)
            self.mode_btns[key].setToolTip(self.MODE_TIPS[key])   # a refusal below never sticks
        for w in (*self.rkind_btns.values(), self.gw_to, self.gw_ent, self.sf_marks):
            w.setEnabled(not blocked)
        self.rkind_btns["surface"].setToolTip(self.RKIND_TIPS["surface"])
        why = None if blocked else self._surface_refusal()
        if why is not None:
            for w in (self.rkind_btns["surface"], self.sf_marks):
                w.setEnabled(False)
            self.rkind_btns["surface"].setToolTip(f"No surfaces here: {why}.")
            if self.rkind_btns["surface"].isChecked():
                self.rkind_btns["gateway"].setChecked(True)
        if not blocked and self._verbatim:
            for key in ("spawn", "arrival"):
                self.mode_btns[key].setEnabled(False)
                self.mode_btns[key].setToolTip(self._VERBATIM_ENTRY)
            if self._mode() in ("spawn", "arrival"):
                self.mode_btns["npc"].setChecked(True)
        if not blocked:                             # a [player] key the scene.toml sets (P2)
            for key in ("spawn", "arrival"):
                if self._scene_player(key):
                    self.mode_btns[key].setEnabled(False)
                    self.mode_btns[key].setToolTip(self._blender_says(self._PLAYER_WORDS[key]))
                    if self._mode() == key:
                        self.mode_btns["npc"].setChecked(True)
        self._on_mode_toggled()
        self.load_btn.setEnabled(not blocked and self._loading is None)

    def _on_surface_clicked(self, payload):
        if self._blocked is not None or self._data is None:
            self._refresh()
            return
        snap = self._snapshot()
        row, picked = self._pick_hit(payload)
        if row is None:
            return
        if self._moved_under(snap):                 # the spot was found on the OLD floor (:101)
            self._refresh("The field changed while you chose a floor — nothing was placed.", "warn")
            return
        self._apply_hit(row, picked=picked)

    def _pick_hit(self, payload):
        """``(hit, asked)``: the hit to write, after asking only when the pixel lies over MORE
        THAN ONE floor. A ray through a shared triangle edge meets one floor twice; each floor is
        offered once (the nearest crossing). ``(None, True)`` = the author cancelled."""
        rows, seen = [], set()
        for r in payload.get("stacked") or []:
            key = r.get("floor") if r.get("floor") is not None else ("tri", r.get("tri"))
            if key not in seen:
                seen.add(key)
                rows.append(r)
        if len(rows) <= 1:
            return payload, False
        return self._choose_hit(rows), True

    def _choose_hit(self, rows):
        """A stacked walkmesh under the pixel (a bridge over a floor): the author picks which
        floor the click means, nearest-first with the VISIBLE one marked — never a silent guess.
        What that records is the SPOT where the click meets that floor; only (x, z) is stored,
        and the game finds the height there (review finding P7). Behind a seam so tests drive the
        choice without a popup -- this whole method, or only its exec (:meth:`_exec_menu`), which
        answers the REAL menu as built and lets a test read its life after."""
        menu = QMenu(self)                          # this doc's child: freed once it has answered,
        try:                                        # or every stacked click left one more under it
            note = menu.addAction("Only the spot is stored — the game finds the height there")
            note.setEnabled(False)
            menu.addSeparator()
            acts = []
            for i, r in enumerate(rows):
                tag = "the visible floor" if i == 0 else "the floor behind"
                x, z = r["xz"]
                which = f" (floor {r['floor']})" if r.get("floor") is not None else ""
                acts.append(menu.addAction(f"Where the click meets {tag}{which}: "
                                           f"x {x:.0f}, z {z:.0f}"))
            chosen = self._exec_menu(menu, QCursor.pos())
            if chosen is None:
                return None
            return rows[acts.index(chosen)]
        finally:
            menu.deleteLater()

    def _exec_menu(self, menu, global_pos):
        """Run this doc's own menu (the stacked-floor chooser) and return the action chosen, or None
        -- the seam the canvas's menus have too (``BackdropCanvas._exec_menu``): a test answers the
        menu as built, with no popup and so no nested loop that could wait on a key forever."""
        return menu.exec(global_pos)

    def _apply_hit(self, row, picked=False):
        """ONE pure op per drop into the OPEN doc, then the one host callback (the shell
        records the undo step + re-feeds; the marker appears through that round-trip).
        ``picked``: the author chose among stacked floors -- the note says what that recorded."""
        x, z = row["xz"]
        mode = self._mode()
        if mode in ("spawn", "arrival") and self._scene_player(mode):
            self._refresh(self._blender_says(self._PLAYER_WORDS[mode]), "warn")
            return
        if mode == "npc":
            label = place_npc(self._data, x, z, taken=self._scene_names("npc"))
        elif mode == "prop":
            label = place_prop(self._data, x, z)
        elif mode == "spawn":
            label = set_spawn(self._data, x, z)
        else:
            label = set_arrival(self._data, self.ent_box.value(), x, z)
        note = f"{label} at ({int(round(x))}, {int(round(z))})"
        if picked:
            note += (f" · where the click met floor {row['floor']}; only the spot is stored, and "
                     "the game finds the height there")
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh(note)
        self._placed("player" if mode in ("spawn", "arrival") else mode)

    # ---------------------------------------------------------------- markers + status
    def _refresh_markers(self):
        bundle = self._bundle()
        if bundle is None or self._data is None:
            self._marker_rows_cache = []
            self.canvas.set_markers([])
            self._apply_selection()
            return
        from ..scene import cam as _cam
        eye = tuple(_cam.decompose(bundle["cam"])["C"])
        blender_pos = {k: {e.get("name") for e in self._scene.get(k, []) or []
                           if isinstance(e, dict) and e.get("pos") is not None}
                       for k in ("npc", "marker")}       # the sections whose pos a scene can own
        marks, owners = [], []
        for m in content_markers(self._view()):     # where the BUILD puts each thing (P2)
            x, z = m["xz"]
            y = floor_y_at(bundle["tris"], x, z, eye)
            if y is None:
                continue                            # an empty mesh never got this far, but be safe
            label = m["label"]
            if ((m["kind"] in blender_pos and label in blender_pos[m["kind"]])
                    or (m["kind"] in ("spawn", "arrival") and self._scene_player(m["kind"]))):
                label += " (Blender)"
            e = self._marker_owner(m)
            locked = self._marker_why(e, "pos")     # a move refused = every gesture refused
            marks.append({"pos": (x, y, z), "label": label, "kind": m["kind"], "locked": locked,
                          "keep": locked is None and self._marker_why(e, None) is not None,
                          "open": self.on_open is not None and not e.get("stock")})
            owners.append(e)
        self._marker_rows_cache = owners
        self.canvas.set_markers(marks)
        self._apply_selection()                     # the indices are this feed's

    def _marker_owner(self, m) -> dict:
        """The field.toml ROW a marker's gestures write, resolved once from the marker's index
        (the view keeps the field's own rows first, in order: ``build._merge_entities``), and
        held as the object from then on. ``row`` is None where no field.toml row places it."""
        kind, idx = m["kind"], m["index"]
        if m.get("stock"):                          # the donor's own: shown, never written
            rows = self._data.get("object") or []
            return {"kind": "object", "label": m["label"], "row": rows[idx] if idx < len(rows) else None,
                    "scene": None, "data_index": idx, "stock": True}
        pl = self._data.get("player") if isinstance(self._data.get("player"), dict) else None
        out = {"kind": kind, "label": m["label"], "row": None, "scene": None, "data_index": None}
        if kind == "spawn":
            out["row"] = None if self._scene_player("spawn") else pl
        elif kind == "arrival":
            own = (pl or {}).get("arrival") or []
            if not self._scene_player("arrival") and idx < len(own):
                out["row"] = own[idx]
        else:
            own = self._data.get(kind) or []
            if idx < len(own):
                out["row"], out["data_index"] = own[idx], idx
            if kind in ("npc", "marker") and out["data_index"] is not None:   # the build's join (P2)
                out["scene"] = self._scene_twin(kind, idx)
            elif kind in ("npc", "marker"):         # a scene-only row: its own scene entry
                out["scene"] = next((e for e in self._scene.get(kind, []) or []
                                     if isinstance(e, dict) and m["label"]
                                     and e.get("name") == m["label"]), None)
        return out

    def _marker_rows(self, e):
        """The live list (or the [player] table) that holds ``e``'s row, read from the OPEN doc."""
        if e["kind"] == "spawn":
            return None
        if e["kind"] == "arrival":
            pl = self._data.get("player")
            return (pl.get("arrival") if isinstance(pl, dict) else None) or []
        return self._data.get(e["kind"]) or []

    def _marker_target(self, i, key):
        """The cache entry a marker gesture writes (``key``: "pos" to move, None to delete), or
        None after saying why not. The row is checked BY IDENTITY against the open doc: an Editor
        delete since the last feed must refuse, never land on the row now at that index."""
        if self._blocked is not None or self._data is None:
            self._refresh()
            return None
        if not 0 <= i < len(self._marker_rows_cache):
            return None
        e = self._marker_rows_cache[i]
        why = self._marker_why(e, key)
        if why is not None:                         # (the canvas already redrew it where it is)
            self._refresh(why, "warn")
            return None
        return e

    def _marker_why(self, e, key):
        """Why a gesture on cache entry ``e`` must not write (``key`` as in _marker_target), else
        None. Judged once: the feed asks it too, so a marker Place always refuses is never drawn
        as a grab handle (review of P16)."""
        why = None
        if e.get("stock"):
            return self._stock_words()
        if e["kind"] in ("spawn", "arrival"):
            if self._verbatim:
                why = self._VERBATIM_ENTRY[0].upper() + self._VERBATIM_ENTRY[1:] + "."
            elif self._scene_player(e["kind"]):
                why = self._blender_says(self._PLAYER_WORDS[e["kind"]])
            elif key is None and e["kind"] == "spawn":
                why = ("The spawn point can be moved but not deleted — drag it to where the "
                       "player should stand.")
        elif e["kind"] in ("npc", "marker"):
            why = self._scene_refusal(e, key, thing=f"this {self._MARKER_THING[e['kind']]}")
        if why is None:
            rows = self._marker_rows(e)
            here = (self._data.get("player") is e["row"] if rows is None
                    else any(r is e["row"] for r in rows))
            if e["row"] is None or not here:
                why = f"{e['label']} is no longer in this field — nothing changed."
        return why

    _MARKER_THING = {"npc": "NPC", "marker": "marker"}

    @staticmethod
    def _marker_words(e):
        return {"npc": f"NPC {e['label']}", "prop": f"prop {e['label']}",
                "marker": f"marker {e['label']}"}.get(e["kind"], e["label"])

    def _on_marker_moved(self, i, payload):
        e = self._marker_target(i, "pos")
        if e is None:
            return
        snap = self._snapshot()
        row, _picked = self._pick_hit(payload)
        if row is None:
            return
        if self._moved_under(snap):                 # the re-pick ran on the OLD floor (:101)
            self._refresh_markers()                 # (drawn where the field has it now)
            self._refresh(f"The field changed while you chose a floor — {self._marker_words(e)} "
                          "was not moved.", "warn")
            return
        why = self._marker_why(e, "pos")            # judged again: the menu ran an event loop
        if why is not None:
            self._refresh(why, "warn")
            return
        x, z = row["xz"]
        label = move_placed(e["row"], "spawn" if e["kind"] == "spawn" else "pos", x, z,
                            self._marker_words(e))
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_markers()
        self._refresh(f"{label} to ({int(round(x))}, {int(round(z))})")

    def _on_marker_deleted(self, i):
        i = self._menu_answers.lands_at("marker", i, "deleted")
        if i is None:
            return
        e = self._marker_target(i, None)
        if e is None:
            return
        rows = self._marker_rows(e)
        at = next((k for k, r in enumerate(rows) if r is e["row"]), None)
        why = self._shift_refusal(e["kind"], at) if at is not None else None
        if why is not None:                         # a later row is joined to the scene by position
            self._refresh(why, "warn")
            return
        label = delete_placed(rows, e["row"], self._marker_words(e))
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_markers()
        self._refresh(label)

    def _on_marker_opened(self, i):
        """The marker menu's Open in the Editor: the row it was drawn from, found BY IDENTITY in
        the open doc (an Editor delete since the feed moved it), handed to the shell."""
        i = self._menu_answers.lands_at("marker", i, "opened")
        if i is None:
            return
        if self.on_open is None or self._data is None or not 0 <= i < len(self._marker_rows_cache):
            return
        e = self._marker_rows_cache[i]
        rows = self._marker_rows(e)
        if e["kind"] in ("spawn", "arrival"):          # [player]'s form holds both
            key = "player"
        else:
            key = next((f"{e['kind']}:{k}" for k, r in enumerate(rows) if r is e["row"]), None)
        if e["row"] is None or key is None:
            self._refresh(f"{e['label']} is no longer in this field — nothing changed.", "warn")
            return
        self.on_open(self._member, key)

    def _on_marker_clicked(self, i):
        """A click ON a placed marker places nothing (P16): say what is there and how to change it."""
        if not 0 <= i < len(self._marker_rows_cache):
            return
        e = self._marker_rows_cache[i]
        if e.get("stock"):                           # the donor's own: no form to open, nothing to move
            self._refresh(f"That is {e['label']}. {self._stock_words()}")
            return
        if self.tools.current() == "select":         # the Editor's room: a click OPENS its row
            if e["row"] is None and e.get("scene") is not None:
                self._refresh(self._blender_only(e["label"]), "warn")
            else:
                self._on_marker_opened(i)
            return
        name = "the spawn point" if e["kind"] == "spawn" else e["label"]
        locked = self._marker_why(e, "pos")
        if locked is not None:                      # never advertise a drag it will refuse
            self._refresh(f"That is {name}. {locked} Nothing was added.", "warn")
            return
        keep = self._marker_why(e, None) is not None
        if self.on_open is not None:                # the Editor form: a move without a drag
            how = ("drag it to move it, or right-click it to open it in the Editor" if keep
                   else "drag it to move it, or right-click it to delete it or open it in the "
                        "Editor")
        else:
            how = ("drag it to move it" if keep
                   else "drag it to move it, or right-click it to delete it")
        self._refresh(f"That is {name}, already placed — {how}. Nothing was added.")

    # ---------------------------------------------------------------- the map (direction B rung 3)
    # The top-down map takes the same three tools as the art. Its gestures arrive in WORLD (x, z) --
    # the map draws north-up at true scale, so a spot needs no camera and no raycast -- and they go
    # through the SAME ops, the same judges (_marker_why, the scene and verbatim refusals) and the one
    # on_edit channel as a gesture on the art. Only the floor check differs: the art's raycast can only
    # land on the walkmesh, so the map refuses a spot off the floor's triangles itself.
    _MAP_MOVES = ("npc", "prop", "chest", "marker", "spawn", "arrival")   # the kinds the art moves

    def _map_editable(self) -> bool:
        return self._blocked is None and self._data is not None and self._member is not None

    def _on_place_what(self, on=False):
        """The map's note names what a click places: re-said when the author picks another kind."""
        if on and getattr(self, "_fb", None) is not None and not self._fb.isHidden():
            self._refresh()

    def _on_view_changed(self, key):
        """The author picked Art or Map."""
        self._want_map = key == "map"
        self._refresh()

    def _map_words(self):
        """The note over the map: what the active tool does on it."""
        head = "Seen from above, north up"
        if not self._map_editable():
            return f"{head}, until {self._room_words()} art loads."
        if self._bundle() is None and (self._source, self._cam_index()) in self._failed:
            head += (f" — {self._room_words()} art could not load (Load the room tries again)")   # said
            #                                    until the author asks again, not only on the failing feed
        elif self._bundle() is None:                    # whose art is coming: every lane, not only forks
            head += f", until {self._room_words()} art loads"     # (review finding P22)
        tool = self.tools.current()
        if tool == "regions":
            surface = self.rkind_btns["surface"].isChecked()
            if surface and self._bundle() is None:
                return (f"{head} · a surface marks the walkmesh's own triangles — load the room's art "
                        "to draw one")
            what = ("a gateway" if self.rkind_btns["gateway"].isChecked()
                    else "a surface" if surface else "an event")
            return f"{head} · click 4 corners to draw {what} zone · Esc drops a half-drawn one"
        if tool == "place":
            mode = self._mode()
            what = {"npc": "an NPC", "prop": "a prop", "spawn": "the spawn point",
                    "arrival": f"arrival {self.ent_box.value()}"}.get(mode, mode)
            return f"{head} · click inside the floor's outline to place {what} · drag a thing to move it"
        return f"{head} · click a thing to edit it · drag one to move it"

    def _map_owner(self, mark):
        """The cache-shaped entry (:meth:`_marker_owner`) for a map mark, or None when its row is gone.
        A mark carries its tree key (``npc:2``; ``player`` for the spawn and every arrival), so an
        arrival is found by its entrance, and by its spot where two share one."""
        kind = mark.kind
        if getattr(mark, "stock", False):
            return None                             # the donor's own: no row this doc writes
        if kind == "spawn":
            m = {"kind": "spawn", "index": None, "label": "spawn"}
        elif kind == "arrival":
            pl = self._data.get("player") if isinstance(self._data.get("player"), dict) else {}
            rows = pl.get("arrival") if isinstance(pl.get("arrival"), list) else []
            ent, idx = mark.label.rpartition(" ")[2], None
            for i, r in enumerate(rows):
                if not isinstance(r, dict) or str(r.get("entrance", 0)) != ent:
                    continue
                idx = i
                p = r.get("pos")
                if (mark.xz is not None and isinstance(p, (list, tuple)) and len(p) >= 2
                        and abs(p[0] - mark.xz[0]) < 0.5 and abs(p[1] - mark.xz[1]) < 0.5):
                    break
            if idx is None and not self._scene_player("arrival"):
                return None
            m = {"kind": "arrival", "index": len(rows) if idx is None else idx, "label": mark.label}
        elif kind in ("npc", "prop", "chest", "marker"):
            idx = str(mark.key).partition(":")[2]
            if not idx.isdigit():
                return None
            i = int(idx)
            rows = self._data.get(kind) or []
            e = rows[i] if i < len(rows) and isinstance(rows[i], dict) else {}
            label = {"npc": e.get("name") or f"npc {i}",
                     "prop": e.get("name") or e.get("prop") or f"prop {i}",
                     "chest": f"chest {i}", "marker": e.get("name") or f"marker {i}"}[kind]
            m = {"kind": kind, "index": i, "label": label}
        else:
            return None
        return self._marker_owner(m)

    def _stock_words(self):
        """What a carried stock object is, and why it does not move here."""
        src = f"field {self._donor}'s" if self._donor is not None else "the donor field's"
        return (f"It is {src} own, carried as its own script: that script places it, so the room "
                "shows it and cannot move it. Place beside it, not on it.")

    def _on_map_picked(self, key):
        """A click on the map: a stock mark has no form to open -- say what it is instead."""
        if str(key).startswith("object:"):
            mark = next((m for m in self.room_map.marks() if m.key == key), None)
            name = mark.label if mark is not None else "the donor's own"
            self._refresh(f"That is {name}. {self._stock_words()}")

    def _map_lock(self, mark):
        """Why the map must not offer ``mark`` as a drag handle, else None -- the art's own judge, so
        the two views never disagree about what moves."""
        if getattr(mark, "stock", False):
            return self._stock_words()
        if mark.kind not in self._MAP_MOVES:
            return (f"{mark.label} moves in its own form — the room moves NPCs, props, chests, "
                    "markers, the spawn and the arrivals.")
        if self._data is None:
            return ""
        e = self._map_owner(mark)
        if e is None:
            return f"{mark.label} is no longer in this field — nothing changed."
        return self._marker_why(e, "pos")

    def _on_map_floor(self, x, z):
        """The map's Place tool: a click on the floor, in world (x, z), already judged on the floor."""
        if not self._map_editable():
            self._refresh()
            return
        self._apply_hit({"xz": (float(x), float(z))})

    def _on_map_moved(self, mark, x, z):
        """A point mark dragged on the map: its row's position, through the art's own op and judge."""
        if not self._map_editable():
            self._refresh()
            return
        why = self._map_lock(mark)
        if why is not None:
            self._refresh(why or f"{mark.label} cannot move here — nothing changed.", "warn")
            return
        e = self._map_owner(mark)
        label = move_placed(e["row"], "spawn" if e["kind"] == "spawn" else "pos", x, z,
                            self._marker_words(e))
        if self.on_edit:
            self.on_edit(self._member, label)
        self._refresh_markers()
        self._refresh(f"{label} to ({int(round(x))}, {int(round(z))})")

    def _on_map_quad(self, quad):
        """Four corners clicked on the map: the same zone a quad drawn on the art makes."""
        if not self._map_editable():
            self._refresh()
            return
        if self.rkind_btns["surface"].isChecked() and self._bundle() is None:
            self._refresh("No surface drawn — a surface marks the walkmesh's own triangles; load the "
                          "room's art first (Load the room).", "warn")
            return
        self._on_region_drawn(quad)

    def _art_words(self):
        """``(sentence, state)`` when the room on screen loaded WITHOUT its art, else ``(None, "")``.
        The canvas then shows the bare walkmesh, and the room used to say nothing about why
        (audit :212): the reason travels in the bundle (``art_note``) from the read that found it.
        One clause: it leads the note pinned over the canvas, and a long one buried the room at the
        larger text sizes -- that clicks still land on the walkmesh is the Art button's tooltip."""
        b = self._bundle()
        why = (b or {}).get("art_note")
        if not why:
            return None, ""
        return f"No art shown: {why}", b.get("art_state", "warn")

    def _refresh(self, note="", state=""):
        given = bool(note)                              # a gesture's own sentence leads, unprefixed
        if self._blocked is not None:
            # protected_reason is the CLI's and the editor's too, and names `ff9mapkit new`: Place
            # keeps its head and words the way out in the app's own terms (finding P22)
            head = self._blocked.split(" -- ")[0]
            way = (" Save a copy in a folder of your own, or start one with Field ▸ New Field."
                   if head != self._blocked else "")
            note = note or f"Placement is off here — {head}.{way}"
            state = state or "warn"
        elif self._member is None:
            note = note or ("Open a field and come back — a fork of a real room, a traced photo, "
                            "a Floorplan room or a Field ▸ New Field scaffold all place here.")
        elif self._bundle() is None or self._want_map:
            note = note or self._map_words()            # the map stands in: it says what it is
        elif not note and self.tools.current() == "select":
            k = sum(1 for e in self._marker_rows_cache if e.get("stock"))
            n = len(self._marker_rows_cache) - k
            z = len(self._region_rows_cache)
            note = f"{n} placed thing{'' if n == 1 else 's'} · {z} zone{'' if z == 1 else 's'}"   # (the
            #                                        canvas's own pill says what a click and a drag do)
            if k:
                note += f" · {k} stock (the donor's own, fixed)"
            if self._verbatim:
                note += " · verbatim fork: new content seats below the donor's party band"
        elif not note and self.tools.current() == "regions":
            n = len(self._region_rows_cache)
            warned = sum(1 for r in self._region_rows_cache if r.get("warn"))
            gateway = self.rkind_btns["gateway"].isChecked()
            surface = self.rkind_btns["surface"].isChecked()
            what = "a gateway" if gateway else "a surface" if surface else "an event"
            note = f"Click 4 corners to draw {what} zone · {n} zone{'' if n == 1 else 's'}"
            if warned:                              # WORDS, on a muted line: this resting line is the tool's
                note += f" · {warned} with warnings (hover a marked zone)"   # instructions, and the warned
                #   zones wear the alert mark themselves (backdrop._label(mark=)); a warn state here turned the
                #   whole instruction pill warn-coloured over the room (six lines at 150%) for one clause
            if gateway:
                note += (" · your first two corners make the walk-out edge, drawn thick with an "
                         "arrow (right-click a zone to rotate or delete it)")
            elif surface:
                note += (" · the triangles whose centre falls inside are the ones marked, filled in "
                         "(right-click a surface to edit or delete it)")
            else:
                note += " · right-click a zone to set its message or delete it"
            if self._verbatim:
                note += " · verbatim fork: new content seats below the donor's party band"
        elif not note:
            shown = content_markers(self._view())
            k = sum(1 for m in shown if m.get("stock"))
            n = len(shown) - k
            note = (f"Click the walkable footprint to place · {n} placed thing"
                    f"{'' if n == 1 else 's'} shown" + (f" · {k} stock (the donor's own, fixed)" if k else ""))
            if any(self._marker_why(e, "pos") is None for e in self._marker_rows_cache):
                note += " · drag one to move it, right-click it to delete it"
            if self._verbatim:
                note += " · verbatim fork: new content seats below the donor's party band"
        if (not given and self._blocked is None and self._member is not None
                and self._bundle() is not None and not self._want_map):
            art, art_state = self._art_words()          # the room's art is missing: its resting
            if art:                                     # line says so first, and why
                note = f"{art} · {note}" if note else art
                state = state or art_state
        widgets.set_state(self.status, state)
        refused = self._blocked is not None
        self.canvas.set_note(note, state)              # refused: the canvas (and so its note) hides,
        #                                                the refusal below says it once
        if getattr(self, "_fb", None) is None:
            return                                     # construction: the map is not built yet
        art = not refused and self._bundle() is not None   # with no art to click -- loading, failed,
        stand_in = not art or self._want_map               # refused -- or by the author's own pick, the
        self.fallback_note.setText(note)                   # map stands in, and says why above it
        widgets.set_state(self.fallback_note, state)
        self._fb.setVisible(stand_in)
        self.canvas.setVisible(not stand_in)
        self.view_strip.blockSignals(True)                 # what shows is not a pick of the author's
        self.view_strip.set_current("map" if stand_in else "art")
        self.view_strip.blockSignals(False)
        self.view_strip.button("art").setEnabled(art)
        bare = (self._bundle() or {}).get("art_note") if art else None   # (_art_words' reason)
        self.view_strip.button("art").setToolTip(
            f"The room's walkmesh, drawn without its art — {bare}. Every click still lands on "
            "the real walkmesh." if bare else
            "The room's own art: every click finds the real walkmesh under it." if art else
            "No art to show yet — it loads by itself, or press Load the room."
            if not refused else "This field's room cannot be loaded here — see the note.")
        # the map takes the room's tools while the field can be edited at all; a refused one still
        # picks (a click opens a row), and moves nothing
        self.room_map.set_mode(self.tools.current() if self._map_editable() else None,
                               lock=self._map_lock)

    # ---------------------------------------------------------------- shell plumbing
    def retheme(self, pal):
        self.pal = pal
        self.canvas.retheme(pal)
        self.room_map.retheme(pal)

    def set_scale(self, pct):
        self.canvas.set_scale(pct)
        self.room_map.set_scale(pct)
