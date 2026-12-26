"""gui_snap -- render any Workspace surface to a PNG, from the harness, no human in the loop.

The iteration engine for GUI rounds: an agent (or a human) runs this, Reads the PNGs, and judges the
real pixels instead of guessing from source. Built on the laws the aesthetics study paid for
(studies/gui-aesthetics/STATE.md + the project-ff9-gui-makeover memory):

  * NATIVE platform only. offscreen stubs the font DB -- every WIDTH it reports is fiction, and it has
    manufactured whole defects. This tool refuses to run offscreen.
  * The app runs Fusion deliberately (shell._apply_app_theme). Every snap goes through the same call.
  * PIN the prefs. An empty tempdir is NOT a clean room -- prefs.text_scale() falls through to the
    developer's Windows slider. LOCALAPPDATA is repointed at a scratch dir AND an explicit prefs.json is
    written with every value pinned (text_scale from --scale, guided from --guided, motion off, ...).
  * WA_DontShowOnScreen: widgets render fully but never flash a window on the user's desktop.
  * Modal dialogs are driven by patching QDialog.exec to show+grab+reject, so any on_* opener runs
    unmodified. The app's _warn helpers use the STATIC QMessageBox.warning/information/question, whose
    exec runs in C++ and never consults a Python-monkeypatched QDialog.exec -- unstubbed they would
    open a REAL modal and hang a headless run forever, so the statics are stubbed to their default
    button (and the stub prints the message, which is itself diagnostic).

Usage:
  py tools/gui_snap.py --list
  py tools/gui_snap.py home:fresh dlg:fork-regions --theme mist --scale 100
  py tools/gui_snap.py all --theme dark --scale 150 --width 1280
PNGs land in tools/scroll_out/gui_snaps/ (override with --out). Each snap prints its path plus the
geometry facts that matter for sizing bugs: shown size, sizeHint, minimumSizeHint.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "ff9mapkit"))

os.environ["FF9MAPKIT_NO_THUMBS"] = "1"          # deterministic: no thumbnail worker threads
os.environ["FF9MAPKIT_NO_ROOM_AUTOLOAD"] = "1"   # ...and no Editor room read off YOUR install (room:loading
#                                                  fakes the loader to show the in-flight state)
# offscreen is banned (see the module docstring); make sure an inherited env can't sneak it in.
if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
    del os.environ["QT_QPA_PLATFORM"]

assert os.name == "nt", "the prefs pin repoints LOCALAPPDATA, which provision._user_dir honours ONLY on Windows"
_SCRATCH = Path(tempfile.mkdtemp(prefix="gui_snap_prefs_"))
os.environ["LOCALAPPDATA"] = str(_SCRATCH)       # BEFORE any ff9mapkit import resolves the config dir


def _pin_prefs(theme: str, scale: int, guided: bool, recent: list | None = None) -> None:
    """Write an explicit prefs.json -- every value pinned, none left to fall through to the OS."""
    cfg = _SCRATCH / "ff9mapkit" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "prefs.json").write_text(json.dumps({
        "theme": theme, "text_scale": scale, "guided": guided, "density": "comfortable",
        "motion": "off", "restore_session": False, "recent": recent or [],
    }, indent=2), encoding="utf-8")
    # update_check must never prompt or hit the network during a snap.
    (cfg / "update_check.json").write_text(json.dumps({"prompted": True, "enabled": False}),
                                           encoding="utf-8")


# ---------------------------------------------------------------------------------------------- Qt setup
from PySide6.QtCore import QCoreApplication, QEvent, Qt                   # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox   # noqa: E402

app = QApplication.instance() or QApplication([])
assert app.platformName() != "offscreen", "native only: offscreen stubs the font DB and lies about width"

from ff9mapkit.workspace import shell as S                                # noqa: E402
from ff9mapkit.workspace.shell import pick_palette                        # noqa: E402


def _settle(n: int = 6) -> None:
    """Drive the UI the way the real event loop would -- INCLUDING deferred deletes.

    processEvents() does NOT deliver QEvent.DeferredDelete (only a running event loop does), so a
    probe that rebuilds rows (deleteLater + re-add) and then grabs will photograph ZOMBIE widgets --
    live-parented, visible, painting under their replacements -- that the real app buries before its
    next paint. Measured: the Home checklist rebuild showed a sliver of the OLD step-3 row between
    the new cards, and 12 extra processEvents rounds changed nothing. The instrument, not the app.
    """
    for _ in range(n):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _hide_flag(w) -> None:
    """Render fully, never appear on the desktop. Set BEFORE show()."""
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)


class _Ctx:
    """One snap run's knobs + bookkeeping."""

    def __init__(self, args):
        self.theme = args.theme
        self.scale = args.scale
        self.guided = args.guided != "full"
        self.width = args.width
        self.height = args.height
        self.campaign = getattr(args, "campaign", None)
        self.thumb_source = getattr(args, "thumb_source", None)
        self.summon_ef = int(getattr(args, "summon_ef", 186) or 186)
        self.out = Path(args.out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.saved: list[Path] = []

    def png(self, name: str) -> Path:
        return self.out / f"{name}_{self.theme}_{self.scale}.png"

    def report(self, name: str, w, path: Path) -> None:
        s, sh, msh = w.size(), w.sizeHint(), w.minimumSizeHint()
        print(f"  {path}")
        print(f"      shown {s.width()}x{s.height()}  sizeHint {sh.width()}x{sh.height()}"
              f"  minimumSizeHint {msh.width()}x{msh.height()}")
        self.saved.append(path)


def _make_win(ctx: _Ctx, *, recent: list | None = None):
    """A fresh Workspace, prefs pinned, native+Fusion, hidden-rendered at the asked width."""
    _pin_prefs(ctx.theme, ctx.scale, ctx.guided, recent)
    pal = pick_palette(ctx.theme)
    S._apply_app_theme(app, pal)
    win = S.Workspace(pal)
    _hide_flag(win)
    win.setFixedSize(ctx.width, ctx.height)
    win.show()
    _settle()
    assert win.width() == ctx.width, f"asked {ctx.width}, got {win.width()} -- snap void"
    return win


def _grab(ctx: _Ctx, name: str, w) -> None:
    _settle()
    img = w.grab().toImage()
    assert img.width() > 50 and img.height() > 50, f"{name}: grabbed nothing"
    path = ctx.png(name)
    img.save(str(path))
    ctx.report(name, w, path)


def _close(win) -> None:
    win.close()
    win.deleteLater()
    _settle(3)


# ------------------------------------------------------------------------------------- setup-state pins
class _pin_setup_state:
    """Force the machine-independent setup states Home branches on (game found / templates present)."""

    def __init__(self, *, game: bool, templates: bool):
        self.game, self.templates = game, templates

    def __enter__(self):
        from ff9mapkit import health, provision
        self._h, self._p = health, provision
        self._orig = (health.find_game, provision.templates_present, health.quick_issues)
        if self.game:
            health.find_game = lambda: (Path("C:/FF9"), None)
            health.quick_issues = lambda: []
        else:
            health.find_game = lambda: (None, "FF9 install not located")
            health.quick_issues = lambda: ["FF9 install not located"]
        self._p.templates_present = lambda: self.templates
        return self

    def __exit__(self, *exc):
        self._h.find_game, self._p.templates_present, self._h.quick_issues = self._orig
        return False


def _example_recent() -> list:
    """Recent rows pointing at real bundled examples (Home prunes rows whose file vanished)."""
    rows = []
    for kind, rel in (("campaign", "examples/stolen-ember/campaign.toml"),
                      ("field", "ff9mapkit/examples/SHOWCASE/showcase.field.toml"),
                      ("field", "ff9mapkit/examples/vivi-hut/hut_int.field.toml")):
        p = REPO / rel
        if p.exists():
            rows.append({"kind": kind, "path": str(p)})
    return rows


# ---------------------------------------------------------------------------------------- co-op states
def _fake_install(state: str) -> Path:
    """A minimal fake FF9 install expressing one co-op machine state. CoopDoc detects the engine by
    scanning Assembly-CSharp.dll for marker strings and reads [Netsync] from Memoria.ini -- both are
    just bytes on disk, so a scratch tree pins every state on any machine, game or no game.

    A STABLE path, not mkdtemp: the game path is painted VERBATIM into the status row (mono, full
    weight), so a random suffix made every snap differ in its most prominent line and broke
    pixel-diffing across runs. One fixed dir per state, rewritten each run."""
    game = Path(tempfile.gettempdir()) / "ff9_gui_snap" / f"game_{state}"
    managed = game / "x64" / "FF9_Data" / "Managed"
    managed.mkdir(parents=True, exist_ok=True)
    from ff9mapkit import health as _health
    current = b" ".join(g[1] for g in _health.NETSYNC_GENERATIONS)     # ready/live = the CURRENT engine
    marker = {"stock": b"", "s36": b"NetSyncClient", "s37": b"NetSyncClient NetSyncBattle",
              "ready": current, "live": current, "guest": current}
    (managed / "Assembly-CSharp.dll").write_bytes(b"MZfake" + marker[state])   # KeyError on an unknown
    #                                              state -- fabricating a fake machine silently is worse
    # live = a hosting PC mid-session; guest = the joining PC (Role = client, following)
    ini = {"live": ("[Netsync]\nEnabled = 1\nRole = host\nSessionCode = ff9-a1b2c3d4\n"
                    "RelayUrl = wss://relay.example/ws\nGuestSlots = 3\nGuestWaitMs = 30000\n"
                    "GhostAs = auto\nFollowHost = 0\n"),
           "guest": ("[Netsync]\nEnabled = 1\nRole = client\nSessionCode = ff9-a1b2c3d4\n"
                     "RelayUrl = wss://relay.example/ws\nFollowHost = 1\n")}.get(state, "[Netsync]\nEnabled = 0\n")
    (game / "Memoria.ini").write_text(ini, encoding="utf-8")
    return game


class _pin_coop_state:
    """Point CoopDoc at a fake install: nogame | stock | s36 | s37 | ready | live | guest."""

    def __init__(self, state: str):
        self.state = state

    def __enter__(self):
        from ff9mapkit import config as _cfg, coop as _coop
        self._cfg, self._coop = _cfg, _coop
        self._orig = (_cfg.find_game_path, _coop.find_registered_field)
        if self.state == "nogame":
            _cfg.find_game_path = lambda *_a, **_k: None
        else:
            game = _fake_install(self.state)
            _cfg.find_game_path = lambda *_a, **_k: game
            if self.state in ("ready", "live", "guest"):    # the co-op room is registered on this "machine"
                _coop.find_registered_field = lambda *_a, **_k: "FF9CustomMap"
        return self

    def __exit__(self, *exc):
        self._cfg.find_game_path, self._coop.find_registered_field = self._orig
        return False


COOP_STATES = ("nogame", "stock", "s36", "s37", "ready", "live", "guest")


def snap_coop(ctx: _Ctx, state: str) -> None:
    if state not in COOP_STATES:
        raise ValueError(f"unknown coop state {state!r} (know: {', '.join(COOP_STATES)})")
    with _pin_setup_state(game=(state != "nogame"), templates=True), _pin_coop_state(state):
        win = _make_win(ctx)
        doc = getattr(win, "coop", None) or getattr(win, "coop_doc")
        doc.refresh_status()                       # re-read through the pinned fake install
        if state == "live":
            # The live HALF of the page: a real bound socket + an alive dummy thread stand in for the
            # bridge, so the RUNNING row (the page's longest single-line label) and the enabled Stop
            # button render. Render-only; torn down before close.
            import socket
            import threading
            srv = socket.socket()
            srv.bind(("127.0.0.1", 0))
            gate = threading.Event()
            th = threading.Thread(target=gate.wait, daemon=True)
            th.start()
            doc._server, doc._thread = srv, th
            doc._append_log(f"bridge listening on ws://127.0.0.1:{srv.getsockname()[1]}")
            doc._refresh_bridge_row()
        win.tabs.setCurrentWidget(doc)
        _grab(ctx, f"coop-{state}", win)
        # ...and the WHOLE page (the scroll's inner widget renders at full content height), so the
        # below-the-fold half -- play style, verbs, bridge, log, the hint -- is in the record too.
        from PySide6.QtWidgets import QScrollArea
        inner = doc.findChild(QScrollArea).widget()
        _grab(ctx, f"coop-{state}-full", inner)
        if state == "live":
            gate.set()
            doc._stop_server()
        _close(win)


# --------------------------------------------------------------------------------------- world states
WORLD_STATES = ("guide", "nogame", "atlas", "3d", "3d-forest", "3d-mountain", "3d-step", "3d-sink", "3d-coast",
                "3d-coast-minted", "3d-beach", "3d-island", "3d-transplant",
                "3d-river", "3d-hill", "3d-prefab", "3d-terrain", "3d-story", "3d-landmark", "3d-fights",
                "3d-boat", "3d-blank", "handling")
# "3d-live" reads the REAL install's blocks (read-only) to show the true look; it is never in `all`, because a
# surface that depends on the developer's machine cannot be a pinned review state.
WORLD_EXTRA_STATES = ("3d-live",)


def _synthetic_island():
    """The pinned island's height field round the atlas showpiece block (19,18): ``(verts, uvs, tris)``. Invented."""
    import numpy as np
    cx, cz, n, span = 1248.0, -1184.0, 49, 192.0
    g = np.linspace(-span / 2, span / 2, n)
    xs, zs = np.meshgrid(cx + g, cz + g)
    r = np.hypot(xs - cx, (zs - cz) * 1.3) / (span / 2)
    ys = np.clip(1.0 - r, 0, None) ** 1.6 * 34.0 + np.sin(xs / 9.0) * np.cos(zs / 7.0) * 1.5 - 2.0
    verts = np.c_[xs.ravel(), ys.ravel(), zs.ravel()]
    uvs = np.c_[xs.ravel() / 16.0, zs.ravel() / 16.0]
    tris = []
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j, (i + 1) * n + j + 1
            tris += [(a, c, b), (b, c, d)]
    return verts, uvs, np.array(tris)


def _synthetic_world_scene():
    """The pinned 3D scene: a procedural island round the atlas showpiece block (19,18) -- a height field with
    grass/rock/sand textures and an open-sea plane -- packed the way worldview3d.load_scene packs the real map, so
    the 3D page draws deterministically with no install. Geometry and colours are invented (zero SE bytes)."""
    import numpy as np
    from ff9mapkit.workspace import worldview3d as V
    cx, cz = 1248.0, -1184.0
    verts, uvs, tris = _synthetic_island()
    sea = np.array([[cx - 400, 0.0, cz - 400], [cx + 400, 0.0, cz - 400], [cx - 400, 0.0, cz + 400],
                    [cx + 400, 0.0, cz + 400]])
    batches = [("Terrain", verts, uvs, tris),
               ("Sea4", sea, sea[:, [0, 2]] / 24.0, np.array([(0, 2, 1), (1, 2, 3)]))]
    rng = np.random.default_rng(7)
    grass = np.zeros((64, 64, 4), np.uint8)
    grass[...] = (88, 140, 52, 255)
    grass[..., :3] = np.clip(grass[..., :3] + rng.integers(-18, 18, (64, 64, 1)), 0, 255)
    grass[:, 32:, :3] = np.clip(np.array([128, 124, 118]) + rng.integers(-25, 25, (64, 32, 1)), 0, 255)
    water = np.zeros((32, 32, 4), np.uint8)
    water[...] = (52, 104, 156, 255)
    water[..., :3] = np.clip(water[..., :3] + rng.integers(-10, 10, (32, 32, 1)), 0, 255)
    packed = V.pack(batches)
    return packed, {"Terrain": V.texture_rgba(grass), "Sea4": V.texture_rgba(water)}


def _fake_world_install() -> Path:
    """A fake install whose FF9CustomMap-world tree exercises every mark the atlas draws: two
    landmasses (one with buildings), a donor'd water-only carry, a STALE Disc4 mirror cell, and an
    --in-place .bak sibling. Stable path (the coop lesson: mkdtemp randomness breaks pixel-diffing);
    real write_ff9mesh header bytes, so the census reads it exactly like a shipped tree."""
    import struct

    def mesh(vcount=120, icount=210, salt=0):
        out = bytearray(b"F9WM") + struct.pack("<iiii", 1, vcount, icount, 0)
        for i in range(vcount):
            out += struct.pack("<3f", float(i + salt), 0.0, float(i))
        return bytes(out + struct.pack("<%di" % icount, *([0] * icount)))

    game = Path(tempfile.gettempdir()) / "ff9_gui_snap" / "game_world"
    mod = game / "FF9CustomMap-world"
    if mod.exists():
        shutil.rmtree(mod)

    def put(bx, by, name, data, disc=1):
        d = mod / "FF9_Data" / "WorldMap" / f"Disc{disc}" / "0_1" / f"r{by}"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"Block[{bx}][{by}] {name}").write_bytes(data)

    west = ((4, 17), (5, 17), (4, 18), (5, 18), (6, 18))     # island-E-ish: an L of land
    east = tuple((bx, by) for bx in (18, 19, 20) for by in (17, 18, 19))   # the v4 3x3 massif bench
    for i, (bx, by) in enumerate(west + east):
        t = mesh(salt=i)
        put(bx, by, "Terrain.ff9mesh", t)
        put(bx, by, "Terrain.ff9mesh", t, disc=4)
    put(19, 18, "Object.ff9mesh", mesh(vcount=60, icount=90, salt=99))     # the ensemble's buildings
    put(19, 18, "Object.ff9mesh", mesh(vcount=60, icount=90, salt=99), disc=4)
    put(19, 18, "Donor.txt", b"5,15")                        # the horseshoe donor, as deployed
    stale = bytearray(mesh(salt=3))
    stale[-1] ^= 0xFF                                        # same size, different bytes -> STALE ring
    put(4, 18, "Terrain.ff9mesh", bytes(stale), disc=4)
    put(11, 19, "Terrain.ff9mesh", mesh(vcount=3, icount=3))               # the water-only arming stub
    put(11, 19, "Sea4.ff9mesh", mesh(vcount=8, icount=12, salt=7))
    put(11, 19, "Terrain.ff9mesh", mesh(vcount=3, icount=3), disc=4)
    put(11, 19, "Sea4.ff9mesh", mesh(vcount=8, icount=12, salt=7), disc=4)
    put(11, 19, "Donor.txt", b"0,0")
    put(6, 18, "Terrain.ff9mesh.bak-20260719-093929", mesh(salt=42))       # an --in-place backup
    (mod / "atlas-names.json").write_text(json.dumps(                      # landmass nameplates
        {"version": 1, "names": {"4,17": "Twin Isles", "18,17": "The Bench"}}), encoding="utf-8")
    (game / "Memoria.ini").write_text(                                      # the 3D page draws this folder order
        '[Mod]\nFolderNames = "FF9CustomMap", "FF9CustomMap-world", "MoguriMain"\n', encoding="utf-8")
    return game


# The REAL install's stock land/sea grid, derived once via worldscan.derive_stock_grid (1.2s over
# p0data) and baked here so the atlas snap shows the true FF9 geography deterministically on any
# machine. Pure derived FACT (like the field manifest), zero SE bytes. L=land ~=coastal-water .=ocean;
# regenerate: py -c "from ff9mapkit.workspace import worldscan as w; from ff9mapkit import config;
# print(*w._rows_encode(w.derive_stock_grid(config.find_game_path(None))), sep='\n')"
_STOCK_ROWS = [
    "L......~LLL.~...........",
    "......LLLLL...LLLL~.....",
    ".....LLLLL...LLLLLL.....",
    "....LLLLL....LLLLLLLL~..",
    "....LLLL~..LLLLLLLLLL~..",
    ".....~LL..LLLLLLLLLLL...",
    "..LLLLLL.LL.LLLLLLLLL...",
    "..LLLLLLLLL.LLLLLLLLL...",
    "..LLLLLLL........~LLL...",
    "..LLLLLL~.....LLLLLLLL..",
    "..LLLLLLL...LLLLLLLLLL..",
    "..LLLLLLL..LLLLLLLLLLLL.",
    "...LLLLLL..LLLLLLLLLLLL.",
    "...LLLLLLL.LLLLLLLLLLLL.",
    "...LLLLLLL.~LLLLLLLLLLL.",
    "...~LLLLL~.~LLLLLLLLLLL.",
    ".....LLLL...LLLLLLLLLLL.",
    "......~LLLL.LLLLL.......",
    "........~LL..LLLL.......",
    "........................",
]


class _pin_world_state:
    """Point WorldDoc's scan at a fake install -- or at a raising resolver for `nogame` (production
    RAISES ConfigError; a pin returning None would fence an unreachable branch, the round-9 law).
    The atlas state also pins FF9MAPKIT_DATA at a scratch cache seeded with the baked stock grid, so
    the geography layer renders without touching the developer's cache or bundles."""

    def __init__(self, state: str):
        self.state = state

    def __enter__(self):
        from ff9mapkit import config as _cfg
        self._cfg, self._orig = _cfg, _cfg.find_game_path
        self._env = os.environ.get("FF9MAPKIT_DATA")
        if self.state == "nogame":
            def _raise(*_a, **_k):
                raise _cfg.ConfigError("FF9 install not found (pinned surface)")
            _cfg.find_game_path = _raise
        else:
            game = _fake_world_install()
            _cfg.find_game_path = lambda *_a, **_k: game
            cache = _SCRATCH / "world_cache"
            cache.mkdir(parents=True, exist_ok=True)
            (cache / "worldstock.json").write_text(json.dumps(
                {"version": 1, "game": str(game), "disc": 1, "rows": [r[:24] for r in _STOCK_ROWS]}),
                encoding="utf-8")
            os.environ["FF9MAPKIT_DATA"] = str(cache)
        return self

    def __exit__(self, *exc):
        self._cfg.find_game_path = self._orig
        if self._env is None:
            os.environ.pop("FF9MAPKIT_DATA", None)
        else:
            os.environ["FF9MAPKIT_DATA"] = self._env
        return False


FOREST_SPOTS = {"pass": (1214.0, -1132.0), "refused": (1290.0, -1140.0), "warn": (1250.0, -1180.0)}


def _forest_seams():
    """The pinned forest tool: an invented oval canopy, the synthetic island as its soup (plain grass below y 22,
    coast rock above, so the summit refuses in the preview), and a scripted runner that answers like world-forest
    (passes at the "pass" spot, a step-law refusal with two marks anywhere else)."""
    import math
    import numpy as np
    from ff9mapkit.world import forestedit as FE
    from ff9mapkit.world.extract import encode_id
    ring = np.array([(9.0 * math.cos(a), 0.0, 6.0 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)[:-1]])
    top = np.array([0.0, 2.2, 0.0])
    tris = np.array([[top, ring[k] + (0, 0.4, 0), ring[(k + 1) % 16] + (0, 0.4, 0)] for k in range(16)])
    outline = FE.Outline((13, 15), tris, ring, (18.0, 12.0))
    verts, _uvs, tri_ix = _synthetic_island()
    meta, coast = [], []
    for t in tri_ix:
        rock = verts[t][:, 1].max() > 22.0
        meta.append(((19, 18), float(encode_id(topograph=58 if rock else 0)), "rock" if rock else "main",
                     [(0.05, 0.8)] * 3))
        if rock:
            coast += [(float(verts[i][0]), float(verts[i][2])) for i in t]
    ix = FE.SoupIndex({"pos": verts.tolist(), "tris": tri_ix.tolist(), "meta": meta, "coast": coast,
                       "blocks": {(19, 18): None}})

    class Scripted:
        def start(self, argv, cwd, done):
            if "world-promote" in argv:                      # rung C4: the promote answers like world-promote
                v = {"ok": True, "op": "revert" if "--revert" in argv else "promote", "folder": "FF9CustomMap-world",
                     "cells": [[19, 18]], "promoted": ["FF9_Data/WorldMap/Disc1/0_1/r18/Block[19][18] Terrain.ff9mesh"],
                     "error": None}
                Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
                done(0, "")
                return
            c = [float(v) for v in argv[argv.index("--center") + 1].split(",")]
            ok = abs(c[0] - FOREST_SPOTS["pass"][0]) < 1 and abs(c[1] - FOREST_SPOTS["pass"][1]) < 1
            v = {"ok": ok, "dry_run": "--dry-run" in argv, "center": c, "blocks": [[19, 18]], "written": [],
                 "report": {"blob_tris": 41, "dropped": 55, "zip_tris": 32, "wall_rise": 2.05} if ok else None,
                 "refused": None if ok else {
                     "gate": "step", "detail": "", "where": [[c[0] + 7.5, c[1] - 2.0], [c[0] + 4.0, c[1] + 5.0]],
                     "message": "THE CANOPY STEP LAW gate failed (wall/zip rise or zip winding)"}}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0 if ok else 2, "")

        def kill(self):
            pass

        def busy(self):
            return False
    return {"outline_fn": lambda donor: outline, "soup_fn": lambda folder: ix, "sync": True}, Scripted()


def _snap_world_forest(ctx: _Ctx, win) -> None:
    """Rung C1: the forest tool on the pinned 3D page -- a ghost that passes every gate, one a gate refuses (its
    marks drawn where), and one the footprint preview refuses before any job runs."""
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    doc = win.world_doc
    seams, runner = _forest_seams()
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._forest_runner, doc._forest_seams = drafts, runner, seams
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()       # every load in this state, the reloads too
    try:
        doc.set_view_mode("3d", sync=True)
        doc.open_forest(sync=True)
        _snap_forest_states(ctx, win, doc)
    finally:
        V.load_scene = orig


MOUNTAIN_SPOTS = {"pass": (1214.0, -1132.0), "refused": (1196.0, -1214.0), "warn": (1246.0, -1166.0)}


def _mountain_seams():
    """The pinned mountain tool: an invented craggy cone (12u rim, 14u tall), the synthetic island as its soup
    (each tri in its own block, so the span law reads real blocks), and a scripted runner that answers like
    world-mountain (passes at the "pass" spot, an apron refusal with a mark anywhere else)."""
    import math
    import numpy as np
    from ff9mapkit.world import grassland as G
    from ff9mapkit.world import mountainedit as ME
    from ff9mapkit.world.extract import encode_id
    n = 18
    rim = np.array([((12.0 + 1.6 * math.sin(3 * a)) * math.cos(a), 0.0, (12.0 + 1.6 * math.sin(3 * a)) * math.sin(a))
                    for a in np.linspace(0, 2 * math.pi, n + 1)[:-1]])
    mid = rim * 0.55 + (0.0, 7.5, 0.0)
    top = np.array([1.5, 14.0, -1.0])
    tris = []
    for k in range(n):
        a, b, c, d = rim[k], rim[(k + 1) % n], mid[k], mid[(k + 1) % n]
        tris += [[a, b, d], [a, d, c], [c, d, top]]
    outline = ME.MassifOutline("0,0", np.array(tris), rim, 13.6, height_ok=True, home_ground="grass")
    verts, _uvs, tri_ix = _synthetic_island()
    u = (G.FAM_REGION["main"][0] + G.FAM_REGION["main"][2]) / 2.0
    meta, coast, blocks = [], [], set()
    for t in tri_ix:
        rock = verts[t][:, 1].max() > 22.0
        c = verts[t].mean(axis=0)
        blk = (int(math.floor(c[0] / 64.0)), int(math.floor(-c[2] / 64.0)))
        blocks.add(blk)
        meta.append((blk, float(encode_id(topograph=58 if rock else 0)), "rock" if rock else "main", [(u, 0.8)] * 3))
        if rock:
            coast += [(float(verts[i][0]), float(verts[i][2])) for i in t]
    ix = ME.SoupIndex({"pos": verts.tolist(), "tris": tri_ix.tolist(), "meta": meta, "coast": coast,
                       "blocks": {b: None for b in blocks}})

    class Scripted:
        def start(self, argv, cwd, done):
            if "world-promote" in argv:                      # rung C4, as in the forest's runner
                v = {"ok": True, "op": "revert" if "--revert" in argv else "promote", "folder": "FF9CustomMap-world",
                     "cells": [[18, 17]], "promoted": ["FF9_Data/WorldMap/Disc1/0_1/r17/Block[18][17] Terrain.ff9mesh"],
                     "error": None}
                Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
                done(0, "")
                return
            c = [float(v) for v in argv[argv.index("--center") + 1].split(",")]
            ok = abs(c[0] - MOUNTAIN_SPOTS["pass"][0]) < 1 and abs(c[1] - MOUNTAIN_SPOTS["pass"][1]) < 1
            v = {"ok": ok, "dry_run": "--dry-run" in argv, "center": c, "blocks": [[18, 17], [19, 17]], "written": [],
                 "ground": "grass", "note": None,
                 "report": {"blob_tris": 54, "plugs": 0, "dropped": 118, "zip_tris": 61, "peak_y": 16.8,
                            "rock_rigid": 0.021, "teleport": [c[0] - 18.0, c[1]]} if ok else None,
                 "refused": None if ok else {
                     "gate": "apron", "detail": "31.6 deg > 29.5", "where": [[c[0] - 6.0, c[1] + 13.5]],
                     "message": "the ground apron exceeds the grass slope envelope"}}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0 if ok else 2, "")

        def kill(self):
            pass

        def busy(self):
            return False
    return {"outline_fn": lambda donor: outline, "soup_fn": lambda folder: ix, "sync": True}, Scripted()


def _snap_world_mountain(ctx: _Ctx, win) -> None:
    """Rung C2: the mountain tool on the pinned 3D page -- a ghost that passes every gate, one a gate refuses (its
    mark drawn where), and one the footprint preview refuses (it reaches the summit's rock) before any job runs.
    Then ``-accepted`` (the view draws the draft, so the bar's caption is at its longest) and ``-promoted`` (an
    edit in the draft, then Promote: the card at its tallest, the handles' row and the promote row) -- the two
    states that must still fit a 1280x850 window at 150%."""
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    doc = win.world_doc
    seams, runner = _mountain_seams()
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._mountain_runner, doc._mountain_seams = drafts, runner, seams
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        mt = doc.open_mountain(sync=True)
        mt._on_reload = lambda x, z: None                # the dev checkout's Show in game, offered
        mt._ask = lambda title, text: True               # the confirm dialogs, answered
        view = doc._view3d.view
        for name, key in (("", "pass"), ("-refused", "refused"), ("-warn", "warn"), ("-accepted", "pass"),
                          ("-promoted", "pass")):
            x, z = MOUNTAIN_SPOTS[key]
            mt.place(x, z, 0.0)
            mt._timer.stop()
            mt._check()
            if name == "-accepted":
                mt.accept_btn.click()
                _settle_view(doc)
                view = doc._view3d.view
            if name == "-promoted":
                _promote_pinned(doc, mt, "FF9_Data/WorldMap/Disc1/0_1/r17/Block[18][17] Terrain.ff9mesh")
                view = doc._view3d.view
            if view is not None:
                gy = mt._ix.ground_y(x, z) or 0.0
                view.focus(x, z, dist=80.0, y=gy)
                view.camera.yaw, view.camera.pitch = 20.0, 38.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-mountain{name}", win)  # -accepted is rung C3's too: the recipe bar holds the step
    finally:
        V.load_scene = orig


def _snap_world_step(ctx: _Ctx, win) -> None:
    """Rung C9: a placed step picked (the recipe bar's second row: the step, Previous / Next, Edit, Delete, Done), then
    opened in its card (Edit mountain, Accept the edit, Cancel edit; the bar says what waits) -- both must fit a
    1280x850 window at 150%."""
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    doc = win.world_doc
    seams, runner = _mountain_seams()
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._mountain_runner, doc._mountain_seams = drafts, runner, seams
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        mt = doc.open_mountain(sync=True)
        x, z = MOUNTAIN_SPOTS["pass"]
        for _ in range(2):                               # two steps: the picked one, and one after it to put back
            mt.place(x, z, 0.0)
            mt._timer.stop()
            mt._check()
            mt.accept_btn.click()
        mt.close_tool()
        _settle_view(doc)
        doc._recipe.select(0)
        view = doc._view3d.view
        if view is not None:
            view.focus(x, z, dist=80.0, y=0.0)
            view.camera.yaw, view.camera.pitch = 20.0, 38.0
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-step-picked", win)
        doc._recipe.edit_btn.click()
        mt._timer.stop()
        mt._check()
        _settle(12)
        _grab(ctx, "world-3d-step-edit", win)
        from ff9mapkit.world import draft as D           # the perf review's round 6: a cancel refused holds the
        real = D.cancel_edit                             # draft, its way out on the bar (Cancel edit, Discard draft)
        D.cancel_edit = lambda d: (_ for _ in ()).throw(PermissionError(13, "a reader holds it"))
        try:
            mt.close_tool()
            _settle(12)
            _grab(ctx, "world-3d-step-held", win)
        finally:
            D.cancel_edit = real
        doc._recipe.cancel_edit()                        # Cancel edit, again: the draft as it was
    finally:
        V.load_scene = orig


def _promote_pinned(doc, tool, rel) -> None:
    """Accept the passing ghost, put an edit in the draft at ``rel``, then Promote (the scripted runner answers)."""
    tool.accept_btn.click()
    p = tool.draft() / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"pinned edit")
    tool._refresh_draft_label()
    tool.promote_btn.click()
    tool._show_draft_info(tool.draft(), set(), [], {"utc": "pinned"})   # the real promote rebases the draft
    _settle_view(doc)


def _settle_view(doc) -> None:
    """Wait out the 3D view's reload after an Accept or a Promote (a worker)."""
    for _ in range(200):
        if not doc._view3d._busy:
            break
        _settle(1)


def _snap_world_sink(ctx: _Ctx, win) -> None:
    """Rung C5: the sink card on the pinned 3D page -- an island picked (its outline is the ghost) that passes, and
    one whose entrances refuse it until "Allow entrances" is ticked. Invented outlines over the synthetic island."""
    import math
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()                   # the synthetic island as the soup
    ring = [[1248.0 + 70.0 * math.cos(a), -1184.0 + 52.0 * math.sin(a)] for a in
            [k * 2 * math.pi / 24 for k in range(24)]]
    rows = [{"at": [1248.0, -1184.0], "outline": ring, "land_u2": 11436.0, "max_y": 32.0,
             "blocks": [[19, 18], [19, 19], [18, 18], [20, 18]], "ok": True, "why": None, "fill": "tiles",
             "entrance_tris": 0, "cluster": None}]

    class Scripted:
        def start(self, argv, cwd, done):
            v = {"ok": True, "dry_run": "--dry-run" in argv, "at": [1248.0, -1184.0], "blocks": rows[0]["blocks"],
                 "written": [], "report": {"land_tris": 2304}, "refused": None}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._sink_runner = drafts, Scripted()
    doc._sink_seams = {"outline_fn": lambda d: rows, "soup_fn": seams["soup_fn"], "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        st = doc.open_sink(sync=True)
        st.place(1250.0, -1180.0, 20.0)
        st._timer.stop()
        st._check()
        view = doc._view3d.view
        if view is not None:
            view.focus(1248.0, -1184.0, dist=220.0, y=0.0)
            view.camera.yaw, view.camera.pitch = 20.0, 45.0
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-sink", win)
        rows[0]["entrance_tris"] = 5                     # ...and one with an entrance on it (a fresh island
        st._verdict = None                               # list: the pass above was for the one without)
        st.place(1250.0, -1180.0, 20.0)
        _settle(12)
        _grab(ctx, "world-3d-sink-entrance", win)
    finally:
        V.load_scene = orig


def _snap_world_coast(ctx: _Ctx, win) -> None:
    """Rung C5: the coast card on the pinned 3D page -- a cliff window picked (its run is the ghost, the verb picker
    offers only the lawful morph, the depth stops at its ceiling) that passes. Invented window over the synthetic
    island."""
    import math
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()
    run = [[1248.0 + 84.0 * math.cos(a), -1184.0 + 64.0 * math.sin(a)] for a in
           [math.radians(d) for d in range(200, 251, 5)]]
    window = {"kind": "cliff", "cell": [18, 17], "L": 74.0, "n": len(run), "run": run, "start": run[0],
              "end": run[-1], "probes": {"cliff-bump": {"depth": 2.5, "binding": None, "window": [run[0], run[-1]]},
                                         "cliff-headland": {"depth": None, "binding": "D=8: a painted-mural family",
                                                            "window": None}}}

    class Scripted:
        def start(self, argv, cwd, done):
            v = {"ok": True, "dry_run": "--dry-run" in argv, "cell": [18, 17], "blocks": [[18, 17]], "written": [],
                 "gates": [{"gate": g, "ok": True} for g in ("frame", "stitch", "entrance", "bounds", "census")],
                 "refused": None}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._coast_runner = drafts, Scripted()
    doc._coast_seams = {"outline_fn": lambda cell: [] if cell == "-" else [window], "soup_fn": seams["soup_fn"],
                        "stack_fn": lambda: [], "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        ct = doc.open_coast(sync=True)
        ct._edited = lambda cell: []                     # the fake install overrides this block; the pass is the subject
        x, z = run[5]
        ct.place(x + 1.0, z - 1.0, 2.0)
        ct._timer.stop()
        ct._check()
        view = doc._view3d.view
        if view is not None:
            view.focus(x, z, dist=120.0, y=0.0)
            view.camera.yaw, view.camera.pitch = 200.0, 40.0
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-coast", win)
    finally:
        V.load_scene = orig


def _handling_install(root: Path) -> tuple:
    """A synthetic install for the vehicle-handling dialog: the game's own table (the study's transcription of the 12
    stock rows, row 10's type put back to the game's 3), a Memoria.ini naming one folder, and that folder holding a
    kit table with the boat at 480 (the C43 lab's). Returns (game, folder)."""
    from ff9mapkit.world import handling as H
    src = (REPO / "studies" / "custom-vehicle" / "TransportControls.csv").read_text(encoding="utf-8")
    src = src.replace("0;0;140;32;255;0;0;0;1;3;0;0;0;480;0;0;0;4294967295;4294967295;",
                      "3;0;140;32;255;0;0;0;1;3;0;0;0;480;0;0;0;4294967295;4294967295;")
    game = root / "game"
    game.mkdir(exist_ok=True)
    (game / H.REL).parent.mkdir(parents=True, exist_ok=True)
    (game / H.REL).write_text(src, encoding="utf-8")
    (game / "Memoria.ini").write_text('[Mod]\nFolderNames = "FF9CustomMap-world"\n', encoding="utf-8")
    folder = game / "FF9CustomMap-world"
    folder.mkdir()
    H.put(str(folder), game=str(game), edits={7: {"speed": 480}})
    return game, folder


def _snap_world_handling(ctx: _Ctx, win) -> None:
    """Rung C43: the Vehicle handling dialog on a synthetic install -- the boat picked (its 480 from the folder's
    table), a speed changed to show the plan said back, then a refused value (a chocobo given a speed past 200)."""
    import tempfile
    from ff9mapkit import config as _cfg
    from ff9mapkit.workspace.worldhandling import HandlingDialog
    pinned = _cfg.find_game_path                      # the world states pin the resolver to their own atlas game;
    with tempfile.TemporaryDirectory(prefix="ff9-snap-handling-") as td:   # this one needs a vehicle table's
        game = Path(td) / "game"
        game.mkdir()
        _cfg.find_game_path = lambda *_a, **_k: game
        try:
            _snap_handling_dialog(ctx, win, *_handling_install(Path(td)))
        finally:
            _cfg.find_game_path = pinned


def _snap_handling_dialog(ctx: _Ctx, win, game, folder) -> None:
    from ff9mapkit.workspace.worldhandling import HandlingDialog
    if True:
        dlg = HandlingDialog(folder, game, parent=win, confirm=lambda *_a: False)
        dlg.vehicle_box.setCurrentIndex(dlg.vehicle_box.findData(7))
        dlg.turn_spin.setValue(48)
        dlg.show()
        _grab(ctx, "world-handling-boat", dlg)
        dlg.vehicle_box.setCurrentIndex(dlg.vehicle_box.findData(0))
        dlg.ground_box.setCurrentIndex(dlg.ground_box.findData("light-blue"))
        _grab(ctx, "world-handling-foot", dlg)
        dlg.close()
        dlg.deleteLater()


def _snap_world_beach(ctx: _Ctx, win) -> None:
    """Rung C42: the beach card on the pinned 3D page -- a coast clicked, every stretch where a beach fits marked, the
    site by the click the ghost (a grafted one: the card says the engine patch), and a passing Check. Invented sites
    over the synthetic island."""
    import math
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()

    def arc(d0, d1):
        return [[round(1248.0 + 84.0 * math.cos(math.radians(d)), 3), round(-1184.0 + 64.0 * math.sin(math.radians(d)),
                                                                            3)] for d in range(d0, d1 + 1, 2)]

    def site(run, L, grafted):
        a, b = run[0], run[-1]
        ends = f"{a[0]:g},{a[1]:g}:{b[0]:g},{b[1]:g}"
        return {"block": [18, 17], "L": L, "s": 0.0, "ok": True, "shape": "B", "ground": "grass", "pins": [7, 17],
                "start": a, "end": b, "run": run, "grafted": grafted, "notes": [],
                "mint": f"{ends}:3.6:4.4:pins=7,17:landable",
                "bank": f"{(a[0] + b[0]) / 2:g},{(a[1] + b[1]) / 2:g}:7:0.75:3.6:along={a[0]:g},{a[1]:g}/{b[0]:g},{b[1]:g}"}
    sites = [site(arc(206, 216), 16.0, ["Beach1", "Sea1", "Sea2"]), site(arc(208, 214), 8.0, ["Beach1", "Sea1", "Sea2"]),
             site(arc(236, 244), 12.0, [])]

    class Scripted:
        def start(self, argv, cwd, done):
            v = {"ok": True, "dry_run": "--dry-run" in argv, "cell": [18, 17], "blocks": [[18, 17]], "written": [],
                 "grafted": ["Beach1", "Sea1", "Sea2"] if "--graft-parts" in argv else [],
                 "gates": [{"gate": g, "ok": True} for g in ("frame", "stitch", "entrance")], "refused": None}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._beach_runner = drafts, Scripted()
    doc._beach_seams = {"outline_fn": lambda cell: [] if cell == "-" else [dict(s) for s in sites],
                        "soup_fn": seams["soup_fn"], "stack_fn": lambda: [], "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        bt = doc.open_beach(sync=True)
        bt._edited = lambda cell: []                     # the fake install overrides this block; the pass is the subject
        x, z = sites[0]["run"][3]
        bt.place(x + 0.5, z - 0.5, 2.0)
        bt._timer.stop()
        bt._check()
        view = doc._view3d.view
        if view is not None:
            view.focus(x, z, dist=70.0, y=0.0)
            view.camera.yaw, view.camera.pitch = 30.0, 38.0      # from the sea: the ghost and the marks
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-beach", win)
    finally:
        V.load_scene = orig


def _snap_world_coast_minted(ctx: _Ctx, win) -> None:
    """Rung C38: the coast card on a MINTED island -- a rolled island the draft's recipe minted (one stretch of its
    coast already pushed out), drawn as land on open sea. ``world-3d-coast-minted`` (a new stretch pushed out, passing:
    the band of land it adds, the island's coast, the placed stretch's marker), ``-pull`` (the same stretch pulled in),
    ``-picked`` (the placed stretch picked by its marker: as it is, its handles, Remove, the marker in the warning
    colour), ``-retuned`` (it, a smaller push, judged), ``-refused`` (a narrow deep push: the wall too steep, marked),
    ``-middle`` (a click on the island's middle: click its coast), ``-edit`` (the recipe bar's Edit of the island step:
    Edit coast), ``-carried`` (a stretch clicked on another's headland, that one Removed: the later one keeps its place
    along the coast), ``-written`` (its Accept: the card back, its line saying the write landed), ``-odd`` (an island
    whose stretch is 30.5u wide: refused at the click) and ``-blank`` (on a blank world, a pull in; ``-blank-menu``:
    the card offered there).
    The island, its edit and the verdicts are invented; the coast is the mint's own outline call."""
    import shutil as _sh
    import numpy as np
    from ff9mapkit.world import coastedit as CE
    from ff9mapkit.world import draft as D
    from ff9mapkit.world import recipe as RC
    from ff9mapkit.world import sketch as SK
    from ff9mapkit.world.forestedit import SoupIndex
    from ff9mapkit.workspace import worldview3d as V
    base = {"table": "island", "center": [1418.0, -1180.0], "seed": 5.0, "radius": 40.0}
    ring0 = CE.ring(base)
    e1 = (*CE.snap(ring0, *ring0[len(ring0) // 8]), 40.0, 6.0)
    row = {**base, "coast_edits": [list(e1)]}
    ring = CE.ring(row)

    def island_scene():
        sea_packed, tex = _synthetic_sea_scene()
        h = 3.2
        top = np.c_[ring[:, 0], np.full(len(ring), h), ring[:, 1]]
        foot = np.c_[ring[:, 0], np.zeros(len(ring)), ring[:, 1]]
        ears = np.asarray(SK.fill([tuple(p) for p in ring]), dtype=np.int64).reshape(-1, 3)
        n = len(ring)
        verts = np.concatenate([top, foot])
        wall = [(k, (k + 1) % n, n + (k + 1) % n) for k in range(n)] + [(k, n + (k + 1) % n, n + k) for k in range(n)]
        tris = np.concatenate([ears[:, ::-1], np.asarray(wall)])
        cx, cz = 1248.0, -1184.0
        sea = np.array([[cx - 400, 0.0, cz - 400], [cx + 400, 0.0, cz - 400], [cx - 400, 0.0, cz + 400],
                        [cx + 400, 0.0, cz + 400]])
        rng = np.random.default_rng(7)
        grass = np.zeros((64, 64, 4), np.uint8)
        grass[...] = (88, 140, 52, 255)
        grass[..., :3] = np.clip(grass[..., :3] + rng.integers(-18, 18, (64, 64, 1)), 0, 255)
        packed = V.pack([("Terrain", verts, verts[:, [0, 2]] / 16.0, tris),
                         ("Sea4", sea, sea[:, [0, 2]] / 24.0, np.array([(0, 2, 1), (1, 2, 3)]))])
        return packed, {"Terrain": V.texture_rgba(grass), **tex}

    def answer(argv):
        eds = [SK.parse_coast_edit(a.split("=", 1)[1]) for a in argv if str(a).startswith("--coast-edit=")]
        return {"ok": True, "dry_run": "--dry-run" in argv, "center": base["center"], "seed": 5.0,
                "blocks": [[21, 17], [21, 18], [22, 17], [22, 18]], "written": [], "report": {"clean": True},
                "refused": None, "coast_edits": [list(e) for e in eds],
                "coast_edit": {"edits": [{"at": [e[0], e[1]], "width": e[2], "depth": e[3], "points": 19,
                                          "most": abs(e[3])} for e in eds], "moved": 19, "stretch": [0.97],
                               "stamps_kept": 2, "stamps_dropped": [], "pin_s": 0.4}}

    class Scripted:
        def start(self, argv, cwd, done):
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(answer(argv)), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False

    doc = win.world_doc
    game, mod = doc._game, doc._game / "FF9CustomMap-world"
    drafts = _SCRATCH / "world_drafts"
    empty = SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                       "blocks": []})

    def fresh_draft(disc, island=None):
        _sh.rmtree(drafts, ignore_errors=True)
        d = D.ensure_draft(mod, game=game, root=drafts, disc=disc)
        for step, cells in ((island or row, [(21, 17), (21, 18), (22, 17), (22, 18)]),
                            ({"table": "forest", "center": [1424.0, -1176.0], "donor": "15,15"}, [(22, 18)])):
            D.begin_step(d, cells)
            for bx, by in cells:
                p = d / "FF9_Data" / "WorldMap" / f"Disc{disc}" / "0_1" / f"r{by}" / f"Block[{bx}][{by}] Terrain.ff9mesh"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(json.dumps([step["table"], bx, by]).encode())
            D.commit_step(d, step, RC.label(step))
        return d

    doc._drafts_root, doc._coast_runner = drafts, Scripted()
    doc._coast_seams = {"soup_fn": lambda folder: empty, "stack_fn": lambda: [], "land_fn": lambda: set(),
                        "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: island_scene()

    def frame(x, z, dist, yaw=20.0, pitch=52.0):
        view = doc._view3d.view if doc._view3d is not None else None
        if view is not None:
            view.focus(x, z, dist=dist, y=0.0)
            view.camera.yaw, view.camera.pitch = yaw, pitch
            view.update()
        _settle(12)

    def judged(ct):
        ct._timer.stop()
        ct._check()

    def landed(what, done):
        """Wait out the recipe bar's worker until ``done()`` (GUI audit :441 moved an edit's lift, its put-back and its
        cancel off the window's thread): grabbed or carried on before it, the snap showed a half-way state and the
        next card was refused while the bar still held the draft."""
        import time as _time
        for _ in range(400):
            if done():
                return
            _settle(1)
            _time.sleep(0.01)
        raise AssertionError(f"world:3d-coast-minted: {what} never landed -- snap void")
    try:
        fresh_draft(1)
        doc.set_view_mode("3d", sync=True)
        ct = doc.open_coast(sync=True)
        far = ring[len(ring) // 2]
        ct.place(float(far[0]) - 1.0, float(far[1]), 3.2)
        ct.width.setValue(48.0)
        ct.move.setValue(8.0)
        judged(ct)
        frame(float(far[0]) + 12.0, float(far[1]), 120.0, yaw=60.0, pitch=48.0)
        _grab(ctx, "world-3d-coast-minted", win)
        ct.move.setValue(-6.0)
        judged(ct)
        _grab(ctx, "world-3d-coast-minted-pull", win)
        (mx, mz), = CE.placed_points(row)
        ct.place(mx, mz, 3.2)
        judged(ct)
        frame(mx, mz - 12.0, 120.0, yaw=0.0, pitch=50.0)
        _grab(ctx, "world-3d-coast-minted-picked", win)
        ct.move.setValue(3.0)                            # ...retuned: a smaller push, judged
        judged(ct)
        _grab(ctx, "world-3d-coast-minted-retuned", win)
        steep = ring[int(len(ring) * 0.6)]               # a narrow deep push there stands the wall too steep
        ct.place(float(steep[0]), float(steep[1]), 3.2)
        ct.width.setValue(16.0)
        ct.move.setValue(12.0)
        judged(ct)
        frame(float(steep[0]), float(steep[1]), 110.0, yaw=-60.0, pitch=50.0)
        _grab(ctx, "world-3d-coast-minted-refused", win)
        ct.place(1418.0, -1180.0, 3.2)
        frame(1418.0, -1180.0, 170.0)
        _grab(ctx, "world-3d-coast-minted-middle", win)
        ct.close_tool()
        bar = doc._recipe

        class Fuse:                                      # (the bar's world-fuse: composed, no bytes -- the edit's lift
            def start(self, argv, cwd, done):            # and its Cancel's put-back ran a REAL job here, left running:
                done(0, "")                              # the bar held the draft and the next card never opened)

            def kill(self):
                pass

            def busy(self):
                return False
        bar._runner = Fuse()
        bar.select(0)
        bar.edit()
        landed("the edit's lift", lambda: not bar._steps.busy() and doc._coast is not None and doc._coast.editing())
        judged(doc._coast)
        frame(mx, mz - 12.0, 120.0, yaw=0.0, pitch=50.0)
        _grab(ctx, "world-3d-coast-minted-edit", win)
        doc._coast.close_tool()                          # (cancels the edit: the draft as it was)
        landed("the edit's cancel", lambda: not bar.holding())
        # the review of the card: a stretch clicked on another's headland, that one Removed (the later one keeps its
        # place along the coast, said); its Accept (the card back, its line saying the write landed); and an island
        # whose stretch the handles cannot say (refused at the click)
        a = (*CE.snap(ring0, *ring0[0]), 80.0, 12.0)
        ring_a = [tuple(p) for p in CE.ring({**base, "coast_edits": [list(a)]})]
        ia = SK.nearest_vertex(ring_a, *a[:2])
        b = (*CE.snap(np.asarray(ring_a), *SK._along(ring_a, ia, 18.0)), 32.0, 4.0)
        stacked = {**base, "coast_edits": [list(a), list(b)]}
        fresh_draft(1, stacked)
        doc._recipe.refresh()
        ct = doc.open_coast(sync=True)
        (ma, mza), _mb = CE.placed_points(stacked)
        ct.place(ma, mza, 3.2)
        ct.remove_btn.click()
        judged(ct)
        frame(ma, mza - 10.0, 150.0, yaw=10.0, pitch=52.0)
        _grab(ctx, "world-3d-coast-minted-carried", win)
        ct.accept_btn.click()
        landed("the Accept's write", lambda: not doc._recipe.holding() and not doc._recipe._steps.busy())
        _settle(6)
        _grab(ctx, "world-3d-coast-minted-written", win)
        odd = {**base, "coast_edits": [[*e1[:2], 30.5, 4.0]]}
        fresh_draft(1, odd)
        doc._recipe.refresh()
        ct = doc.open_coast(sync=True)
        (mx2, mz2), = CE.placed_points(odd)
        ct.place(mx2, mz2, 3.2)
        judged(ct)
        frame(mx2, mz2 - 12.0, 120.0, yaw=0.0, pitch=50.0)
        _grab(ctx, "world-3d-coast-minted-odd", win)
        ct.close_tool()
    finally:
        V.load_scene = orig
    # ...and on a blank world
    from ff9mapkit.world import blankworld as BW
    with open(mod / "DictionaryPatch.txt", "a", encoding="utf-8") as f:
        f.write("WorldScene 9013 WORLD13\n")
    for lang in ("us", "jp"):
        q = BW.script_path(game, mod.name, "WORLD13", lang)
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(b"pinned stand-in")
    V.load_scene = lambda site, **_k: island_scene()
    try:
        fresh_draft(BW.SENTINEL_DISC)                    # (before the switch: the bar reads its steps there)
        doc.refresh(sync=True, folder=(mod, BW.SENTINEL_DISC))
        doc.set_view_mode("3d", sync=True)
        ct = doc.open_coast(sync=True)
        far = ring[len(ring) // 2]
        ct.place(float(far[0]) - 1.0, float(far[1]), 3.2)
        ct.move.setValue(-5.0)
        judged(ct)
        frame(1418.0, -1180.0, 190.0)
        _grab(ctx, "world-3d-coast-minted-blank", win)
        menu = doc.tools_btn.menu()
        menu.adjustSize()
        menu.resize(menu.sizeHint())
        _grab(ctx, "world-3d-coast-minted-blank-menu", menu)
    finally:
        V.load_scene = orig


def _snap_world_island(ctx: _Ctx, win) -> None:
    """Rung C5: the island card on the pinned 3D page -- the mint's own coastline as the ghost, on open sea beside the
    synthetic island, passing; then the same island dragged onto the synthetic island's land, refused."""
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()

    class Scripted:
        def start(self, argv, cwd, done):
            c = ([float(v) for v in argv[argv.index("--center") + 1].split(",")] if "--center" in argv
                 else [1418.0, -1180.0])                 # a drawn coast places itself
            v = {"ok": True, "dry_run": "--dry-run" in argv, "center": c, "seed": 5.0,
                 "blocks": [[21, 18]] if "--center" in argv else [[21, 17], [21, 18], [22, 17], [22, 18]],
                 "written": [], "report": {"clean": True}, "refused": None}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._island_runner = drafts, Scripted()
    land = {(18, 17), (18, 18), (18, 19), (19, 17), (19, 18), (19, 19), (20, 17), (20, 18), (20, 19)}
    doc._island_seams = {"outline_fn": lambda d: land, "soup_fn": seams["soup_fn"], "stack_fn": lambda: [],
                         "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        it = doc.open_island(sync=True)
        it._occupied = lambda blocks: {}                 # the fake install's folder is not the subject
        it.seed.setValue(5)
        for name, (x, z) in (("", (1376.0, -1184.0)), ("-refused", (1300.0, -1184.0))):
            it.place(x, z, 0.0)
            it._timer.stop()
            it._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(1330.0, -1184.0, dist=260.0, y=0.0)
                view.camera.yaw, view.camera.pitch = 20.0, 45.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-island{name}", win)
        # DRAW THE COAST: a crescent laid corner by corner (the shape picker's second entry), then a bow tie the
        # sketch's own laws refuse where it crosses
        it.shape_box.setCurrentIndex(it.shape_box.findData("drawn"))
        crescent = [(0, -50), (30, -30), (40, 0), (30, 30), (0, 50), (12, 26), (18, 0), (12, -26)]
        bow = [(-30, -24), (30, -24), (-30, 24), (30, 24)]
        for name, pts in (("-drawn", crescent), ("-drawn-refused", bow)):
            it.clear_corners_btn.click()
            for dx, dz in pts:
                it.place(1410.0 + dx, -1180.0 + dz, 0.0)
            it._timer.stop()
            it._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(1400.0, -1180.0, dist=260.0, y=0.0)
                view.camera.yaw, view.camera.pitch = 20.0, 50.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-island{name}", win)
    finally:
        V.load_scene = orig


def _snap_world_transplant(ctx: _Ctx, win) -> None:
    """Rung C5: the transplant card on the pinned 3D page -- an invented coastal block's land carried onto an open
    cell beside the synthetic island, turned 90, passing with the shift the check chose."""
    import math
    import shutil as _sh
    import numpy as np
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()
    dcx, dcz = 64 * 7 + 32.0, -(64 * 17 + 32.0)          # an invented land blob in the donor cell (7,17)
    ring = [(dcx + 20 * math.cos(a) - 6, dcz + 14 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)[:-1]]
    land = np.array([[(dcx - 6, 3.2, dcz), (ring[k][0], 3.0, ring[k][1]), (ring[(k + 1) % 24][0], 3.0,
                                                                           ring[(k + 1) % 24][1])]
                     for k in range(24)])

    class Scripted:
        def start(self, argv, cwd, done):
            v = {"ok": True, "dry_run": "--dry-run" in argv, "cell": [21, 18], "blocks": [[21, 18]],
                 "shift": [0.0, -8.0], "written": [], "refused": None,
                 "gates": [{"gate": g, "ok": True} for g in ("frame", "land-fit", "census", "weld")]}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._transplant_runner = drafts, Scripted()
    # (20,5), desert-beach in the donor list: an invented slab filling its whole block, the land-fit law's refusal
    wide = np.array([[(1280.0, 3.0, -320.0), (1344.0, 3.0, -320.0), (1344.0, 3.0, -384.0)],
                     [(1280.0, 3.0, -320.0), (1344.0, 3.0, -384.0), (1280.0, 3.0, -384.0)]])
    doc._transplant_seams = {"land_fn": lambda d, size=(1, 1): wide if tuple(d) == (20, 5) else land,
                             "ocean_fn": lambda: set(),
                             "soup_fn": seams["soup_fn"], "stack_fn": lambda: [], "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        tt = doc.open_transplant(sync=True)
        tt._occupied = lambda blocks: {}
        tt.rot_box.setCurrentIndex(tt.rot_box.findData(90))
        tt.place(1376.0, -1184.0, 0.0)
        tt._timer.stop()
        tt._check()
        view = doc._view3d.view
        if view is not None:
            view.focus(1330.0, -1184.0, dist=260.0, y=0.0)
            view.camera.yaw, view.camera.pitch = 20.0, 45.0
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-transplant", win)
        # a multi-block carry unit: the turned rect the click fits, and the turns its row allows
        tt.donor_box.setCurrentIndex(tt.donor_box.findData("9,5@2x3"))
        tt.rot_box.setCurrentIndex(tt.rot_box.findData(90))
        tt.place(1376.0, -1184.0, 0.0)
        tt._timer.stop()
        tt._check()
        if view is not None:
            view.focus(1376.0, -1184.0, dist=420.0, y=0.0)
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-transplant-unit", win)
        # rung C16: a donor whose land fills its block -- refused at once, its two edges marked, no dry run
        tt.donor_box.setCurrentIndex(tt.donor_box.findData("20,5"))
        tt.rot_box.setCurrentIndex(tt.rot_box.findData(0))
        tt.place(1376.0, -1184.0, 0.0)
        tt._timer.stop()
        tt._check()
        if view is not None:
            view.focus(1376.0, -1184.0, dist=200.0, y=0.0)
            view.camera.yaw, view.camera.pitch = 20.0, 50.0
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-transplant-wide", win)
    finally:
        V.load_scene = orig


def _snap_world_prefab(ctx: _Ctx, win) -> None:
    """Rung P3: the prefab card on the pinned 3D page -- the shipped catalog in the picker, an INVENTED land (an island
    fan with a rock cone on it; the surface never reads the install) placed on an open anchor east of the synthetic
    island -- (23,18): its footprint and ring clear of the island's land, a site the real card accepts (review P3: the
    first anchor overlapped the island with the laws switched off) -- passing its check at a clean site; then a
    refusal named by its gate (the identity check), one row up."""
    import math
    import shutil as _sh
    import numpy as np
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()
    cx, cz = 32.0, -32.0                                  # anchor (0,0)'s middle block centre (frame origin (0,-64))
    ring = [(cx + 52 * math.cos(a) + 6 * math.sin(3 * a), cz + 44 * math.sin(a)) for a in
            np.linspace(0, 2 * math.pi, 40)[:-1]]
    isle = [[(cx, 3.2, cz), (ring[k][0], 3.2, ring[k][1]), (ring[(k + 1) % 39][0], 3.2, ring[(k + 1) % 39][1])]
            for k in range(39)]
    peak = [(cx - 8.0, 14.5, cz + 4.0)]
    cone = [[peak[0], (cx - 8 + 18 * math.cos(a), 3.4, cz + 4 + 14 * math.sin(a)),
             (cx - 8 + 18 * math.cos(b), 3.4, cz + 4 + 14 * math.sin(b))]
            for a, b in zip(np.linspace(0, 2 * math.pi, 13)[:-1], np.linspace(0, 2 * math.pi, 13)[1:])]
    land = np.array(isle + cone, dtype=np.float64)
    state = {"refuse": False}

    class Scripted:
        def start(self, argv, cwd, done):
            cell = [int(v) for v in argv[argv.index("--cell") + 1].split(",")]
            if state["refuse"]:
                v = {"ok": False, "dry_run": True, "refused": {
                    "gate": "identity", "message": "prefab 'desert-peak-isle' staged on (21, 18) is NOT the land its "
                    "catalog entry names: a verb it rides changed its bytes -- a regression to find; nothing written",
                    "where": []}}
            else:
                v = {"ok": True, "dry_run": "--dry-run" in argv, "refused": None, "written": None,
                     "identity": "clean site: the full fingerprint",
                     "blocks": [[cell[0] + dx, cell[1] + dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)],
                     "center": [64.0 * cell[0] + 32.0, -(64.0 * cell[1] + 32.0)]}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0 if v["ok"] else 1, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._prefab_runner = drafts, Scripted()
    doc._prefab_seams = {"ghost_fn": lambda p: land, "ocean_fn": lambda: set(), "soup_fn": seams["soup_fn"],
                         "stack_fn": lambda: [], "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        pt = doc.open_prefab(sync=True)
        pt._occupied_in = lambda blocks, stack: {}
        pt.prefab_box.setCurrentIndex(pt.prefab_box.findData("desert-peak-isle"))
        pt.place(1504.0, -1184.0, 0.0)
        pt._timer.stop()
        pt._check()
        view = doc._view3d.view
        if view is not None:
            view.focus(1460.0, -1184.0, dist=320.0, y=0.0)
            view.camera.yaw, view.camera.pitch = 20.0, 45.0
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-prefab", win)
        # rung P5: the same prefab turned 90 -- the ghost laid down turned, the Turn picker showing
        if pt.turn_box.findData(90) >= 0:
            pt.turn_box.setCurrentIndex(pt.turn_box.findData(90))
            pt._timer.stop()
            pt._check()
            _settle(12)
            _grab(ctx, "world-3d-prefab-turned", win)
        state["refuse"] = True
        pt.place(1504.0, -1120.0, 0.0)
        pt._timer.stop()
        pt._check()
        _settle(12)
        _grab(ctx, "world-3d-prefab-refused", win)
    finally:
        V.load_scene = orig


def _snap_world_river(ctx: _Ctx, win) -> None:
    """Rung C5: the river card on the pinned 3D page -- an invented river (a ribbon of land in a ringed island) read
    where it stands, moved one block south beside the synthetic island, passing its check."""
    import math
    import shutil as _sh
    import numpy as np
    from ff9mapkit.workspace import worldview3d as V
    from ff9mapkit.world import riveredit as RE
    seams, _runner = _mountain_seams()
    cx, cz = 1376.0, -1120.0
    ring = np.array([(cx + 40 * math.cos(a), cz + 26 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 33)[:-1]])
    tris = np.array([[(cx - 30 + 6 * k, 2.8, cz - 4), (cx - 24 + 6 * k, 2.8, cz - 4), (cx - 27 + 6 * k, 2.6, cz + 4)]
                     for k in range(10)])
    shape = RE.RiverShape(tris=tris, ring=ring, blocks=[(21, 16), (21, 17)], cells=[(21, 16), (21, 17)],
                          cells_shift=(0, 0), shifts=[(0, 0), (0, 1)])

    class Scripted:
        def start(self, argv, cwd, done):
            v = {"ok": True, "dry_run": "--dry-run" in argv, "at": [0.0, -64.0], "shift": [0, 1],
                 "move_from": [0.0, 0.0], "blocks": [[21, 16], [21, 17], [21, 18]], "files": 132, "written": [],
                 "bridge": [cx, cz - 64.0], "refused": None,
                 "gates": [{"gate": g, "verdict": "green"} for g in ("J1-J4 joins", "zip", "B1 stack", "W1 knit")]}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._river_runner = drafts, Scripted()
    doc._river_seams = {"outline_fn": lambda _k: shape, "river_fn": lambda target, rs: ((0, 0), {}),
                        "soup_fn": seams["soup_fn"], "stack_fn": lambda: [], "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        rt = doc.open_river(sync=True)
        rt.place(cx, cz - 64.0, 0.0)
        rt._timer.stop()
        rt._check()
        view = doc._view3d.view
        if view is not None:
            view.focus(cx, cz - 64.0, dist=260.0, y=0.0)
            view.camera.yaw, view.camera.pitch = 20.0, 45.0
            view.update()
        _settle(12)
        _grab(ctx, "world-3d-river", win)
    finally:
        V.load_scene = orig


def _snap_world_hill(ctx: _Ctx, win) -> None:
    """Rung 6: the hill card on the pinned 3D page -- a level patch of invented mains lawn on the synthetic island's
    lowland (its own grid, so the footprint law has level ground to pass), the hill's lifted ghost, a passing check;
    then ``-refused``, too steep for its radius, refused by the flank law before any job."""
    import math
    import shutil as _sh
    import numpy as np
    from ff9mapkit.workspace import worldview3d as V
    from ff9mapkit.world import grassland as G
    from ff9mapkit.world import hilledit as HE
    from ff9mapkit.world.extract import encode_id
    cx, cz, n, step, y0 = 1171.0, -1184.0, 25, 4.0, 3.0
    xs = cx - n * step / 2 + step * np.arange(n + 1)
    zs = cz - n * step / 2 + step * np.arange(n + 1)
    verts = np.array([(x, y0, z) for z in zs for x in xs])
    tris = []
    for i in range(n):
        for j in range(n):
            a, b, c, d = i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1
            tris += [(a, c, b), (b, c, d)]
    u = (G.FAM_REGION["main"][0] + G.FAM_REGION["main"][2]) / 2.0
    blk = (int(math.floor(cx / 64.0)), int(math.floor(-cz / 64.0)))
    meta = [(blk, float(encode_id(topograph=0)), "main", [(u, 0.8)] * 3) for _t in tris]
    ix = HE.SoupIndex({"pos": verts.tolist(), "tris": tris, "meta": meta, "coast": [], "blocks": {blk: None}})

    class Scripted:
        def start(self, argv, cwd, done):
            v = {"ok": True, "dry_run": "--dry-run" in argv, "center": [cx, cz], "blocks": [list(blk)],
                 "report": {"displaced_tris": 226, "worst_flank": 21.4, "peak_y": 7.2}, "written": [], "refused": None}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._hill_runner = drafts, Scripted()
    doc._hill_seams = {"soup_fn": lambda folder: ix, "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        ht = doc.open_hill(sync=True)
        for name, height in (("", 4.2), ("-refused", 6.0)):
            ht.height_spin.setValue(height)
            ht.radius_spin.setValue(18.0 if not name else 14.0)
            ht.place(cx, cz, y0)
            ht._timer.stop()
            ht._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(cx, cz, dist=110.0, y=y0)
                view.camera.yaw, view.camera.pitch = 20.0, 32.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-hill{name}", win)
    finally:
        V.load_scene = orig


def _snap_world_terrain(ctx: _Ctx, win) -> None:
    """The Reshape card on the pinned 3D page: a raise stamped on the synthetic island, passing with its held seams
    said; ``-level``, the same disc levelling to the clicked ground's height; ``-refused``, the one-way wall gate's
    refusal marked where the wall would stand."""
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()
    cx, cz, y0 = 1215.0, -1184.0, 3.0

    class Scripted:
        refuse = False

        def start(self, argv, cwd, done):
            v = {"ok": True, "dry_run": "--dry-run" in argv, "center": [cx, cz], "blocks": [[18, 18], [19, 18]],
                 "written": [], "refused": None,
                 "report": {"op": "raise", "radius": 16.0, "moved": 212, "pinned": 14, "max_slope_deg": 19.5,
                            "flank_warn": False, "flatten_height": None, "stacked_on": 0, "skipped_sea": 0,
                            "entrances": []}}
            if self.refuse:
                v.update(ok=False, report=None, refused={
                    "gate": "walk", "detail": "", "where": [[cx + 9.0, cz - 4.0]],
                    "message": "it would leave a wall the party cannot climb back up: one edge would rise 6.1u "
                               "over 2u of ground, and the party climbs about 2.3u a step. Use a smaller amount, a "
                               "wider radius or a softer edge"})
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    run = Scripted()
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._terrain_runner = drafts, run
    doc._terrain_seams = {"soup_fn": seams["soup_fn"], "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        tt = doc.open_terrain(sync=True)
        for name, op, amount in (("", "raise", 2.0), ("-level", "flatten", 2.0), ("-refused", "raise", 7.5)):
            run.refuse = name == "-refused"
            tt.op_box.setCurrentIndex(tt.op_box.findData(op))
            tt.amount.setValue(amount)
            tt.radius.setValue(16.0)
            tt.place(cx, cz, y0)
            tt._timer.stop()
            tt._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(cx, cz, dist=120.0, y=y0)
                view.camera.yaw, view.camera.pitch = 20.0, 34.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-terrain{name}", win)
    finally:
        V.load_scene = orig


def _synthetic_sea_scene():
    """The pinned blank world: open sea and nothing else (rung C31), packed as the 3D page packs a map."""
    import numpy as np
    from ff9mapkit.workspace import worldview3d as V
    cx, cz = 1248.0, -1184.0
    sea = np.array([[cx - 400, 0.0, cz - 400], [cx + 400, 0.0, cz - 400], [cx - 400, 0.0, cz + 400],
                    [cx + 400, 0.0, cz + 400]])
    rng = np.random.default_rng(7)
    water = np.zeros((32, 32, 4), np.uint8)
    water[...] = (52, 104, 156, 255)
    water[..., :3] = np.clip(water[..., :3] + rng.integers(-10, 10, (32, 32, 1)), 0, 255)
    packed = V.pack([("Sea4", sea, sea[:, [0, 2]] / 24.0, np.array([(0, 2, 1), (1, 2, 3)]))])
    return packed, {"Sea4": V.texture_rgba(water)}


def _snap_world_blank(ctx: _Ctx, win) -> None:
    """Rung C31: the folder's BLANK WORLD in the World tab -- ``world-3d-blank`` (picked from the folder list: open
    sea, the summary naming world 9013), ``-menu`` (Edit the map: the cards that work there, the rest greyed with
    why), ``-island`` (an island passing on open sea, where the game's own world has land), ``-reshape-refused``
    (Reshape refuses open sea: there is no ground there yet). The fake install is rebuilt per surface, so the
    registration written here goes with it."""
    import shutil as _sh
    import numpy as np
    from ff9mapkit.world import blankworld as BW
    from ff9mapkit.world.forestedit import SoupIndex
    from ff9mapkit.workspace import worldview3d as V
    doc = win.world_doc
    game, mod = doc._game, doc._game / "FF9CustomMap-world"
    with open(mod / "DictionaryPatch.txt", "a", encoding="utf-8") as f:
        f.write("WorldScene 9013 WORLD13\n")
    for lang in ("us", "jp"):
        q = BW.script_path(game, mod.name, "WORLD13", lang)
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(b"pinned stand-in")

    class Scripted:
        def start(self, argv, cwd, done):
            c = [float(v) for v in argv[argv.index("--center") + 1].split(",")]
            v = {"ok": True, "dry_run": "--dry-run" in argv, "center": c, "seed": 5.0, "blocks": [[21, 18]],
                 "written": [], "report": {"clean": True}, "refused": None}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    empty = SoupIndex({"pos": np.zeros((0, 3)), "tris": np.zeros((0, 3), dtype=np.int64), "meta": [], "coast": [],
                       "blocks": []})
    doc._drafts_root, doc._island_runner, doc._terrain_runner = drafts, Scripted(), Scripted()
    doc._island_seams = {"soup_fn": lambda folder: empty, "stack_fn": lambda: [], "sync": True}
    doc._terrain_seams = {"soup_fn": lambda folder: empty, "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_sea_scene()

    def frame(x, z, dist):
        view = doc._view3d.view if doc._view3d is not None else None
        if view is not None:
            view.focus(x, z, dist=dist, y=0.0)
            view.camera.yaw, view.camera.pitch = 20.0, 45.0
            view.update()
        _settle(12)
    try:
        doc.refresh(sync=True, folder=(mod, BW.SENTINEL_DISC))
        doc.set_view_mode("3d", sync=True)
        frame(1330.0, -1184.0, 300.0)
        _grab(ctx, "world-3d-blank", win)
        menu = doc.tools_btn.menu()
        menu.adjustSize()
        menu.resize(menu.sizeHint())                     # (every entry: the hidden menu clips to the screen)
        _grab(ctx, "world-3d-blank-menu", menu)
        it = doc.open_island(sync=True)
        it._occupied = lambda blocks: {}
        it.seed.setValue(5)
        it.place(1376.0, -1184.0, 0.0)
        it._timer.stop()
        it._check()
        frame(1376.0, -1184.0, 260.0)
        _grab(ctx, "world-3d-blank-island", win)
        tt = doc.open_terrain(sync=True)
        tt.radius.setValue(16.0)
        tt.place(1215.0, -1184.0, 0.0)
        tt._timer.stop()
        tt._check()
        frame(1215.0, -1184.0, 160.0)
        _grab(ctx, "world-3d-blank-reshape-refused", win)
        # Rung C32: the landmark card is the blank world's WAY OUT -- no name, no building; open sea refused before
        # Check (``-exit-refused``), then on the island's block a "!" into a field of your own (``-exit``)
        from ff9mapkit.world import mesh as M
        from ff9mapkit.world.extract import CH_NRM, CH_POS, CH_TAN, CH_UV, BlockMesh
        pos = [[0.0, 3.0, 0.0], [64.0, 3.0, 0.0], [0.0, 3.0, -64.0]]
        M.write_ff9mesh(BlockMesh(name="Block[21][18] Terrain", disc=9, x=21, y=18, lod="0_1", vcount=3, stride=48,
                                  channels={CH_POS: (0, 3), CH_NRM: (12, 3), CH_UV: (24, 2), CH_TAN: (32, 4)},
                                  chan_arrays={CH_POS: pos, CH_NRM: [[0.0, 1.0, 0.0]] * 3, CH_UV: [[0.5, 0.5]] * 3,
                                               CH_TAN: [[0.0, 0.0, 0.0, 1.0]] * 3},
                                  flat_index=[0, 1, 2], tris=[[0, 1, 2]], raw_vbuf=b"", raw_ibuf=b"", use32=True),
                        mod / M.override_relpath(9, 21, 18, "0_1", "Terrain"))

        class Exit:
            def start(self, argv, cwd, done):
                at = [float(v) for v in argv[argv.index("--at") + 1].split(",")]
                v = {"ok": True, "dry_run": "--dry-run" in argv, "at": at, "center": at, "cell": [43, 37],
                     "block": [21, 18], "blocks": [[21, 18]], "enters": 30951, "route": "direct", "case": None,
                     "name": None, "world": 9013, "tiles": 14, "refused": None, "written": [], "warnings": [],
                     "words": [f"at world ({at[0]:g}, {at[1]:g}): cell (43, 37), block (21, 18)",
                               "in blank world 9013 (FF9CustomMap-world): its way out, into its own script "
                               "EVT_WORLD_WORLD13 and its own ground (no disc-4 mirror)"]}
                Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
                done(0, "")

            def kill(self):
                pass

            def busy(self):
                return False
        doc._landmark_runner = Exit()
        doc._landmark_seams = {"soup_fn": lambda folder: empty, "sync": True,
                               "outline_fn": lambda _key: {"fields": {30951: "FF9CustomMap"}, "placed": []}}
        lt = doc.open_landmark(sync=True)
        lt.world_changed()                               # (the block's land written above: read it again)
        lt.enters_box.setEditText("30951")
        lt.place(1215.0, -1184.0, 0.0)
        lt._timer.stop()
        frame(1215.0, -1184.0, 160.0)
        _grab(ctx, "world-3d-blank-exit-refused", win)
        lt.place(1376.0, -1184.0, 0.0)
        lt._timer.stop()
        lt._check()
        frame(1376.0, -1184.0, 160.0)
        _grab(ctx, "world-3d-blank-exit", win)
        # Rung C33: the relief on the island made there -- ``-mountain``, a massif passing on it (the pinned
        # synthetic island standing in for the land the island card made; the card writes --target-disc 9)
        lt.close_tool()
        _sh.rmtree(drafts, ignore_errors=True)           # (the stand-in block above post-dates the draft: not stale)
        V.load_scene = lambda site, **_k: _synthetic_world_scene()
        seams, runner = _mountain_seams()
        doc._mountain_runner, doc._mountain_seams = runner, seams
        doc.refresh(sync=True, folder=(mod, BW.SENTINEL_DISC))
        doc.set_view_mode("3d", sync=True)
        mt = doc.open_mountain(sync=True)
        mt.place(*MOUNTAIN_SPOTS["pass"], 20.0)
        mt._timer.stop()
        mt._check()
        frame(*MOUNTAIN_SPOTS["pass"], 150.0)
        _grab(ctx, "world-3d-blank-mountain", win)
        # Rung C34: a PREFAB on the blank world's open sea (``-prefab``): an invented island fan for its land (the
        # surface never reads the install), passing with the blank world's identity words (world-prefab --target-disc 9)
        import math as _m
        mt.close_tool()
        _sh.rmtree(drafts, ignore_errors=True)
        V.load_scene = lambda site, **_k: _synthetic_sea_scene()
        cx, cz = 32.0, -32.0
        ring = [(cx + 52 * _m.cos(a), cz + 44 * _m.sin(a)) for a in np.linspace(0, 2 * _m.pi, 33)[:-1]]
        fan = np.array([[(cx, 3.2, cz), (ring[k][0], 3.2, ring[k][1]),
                         (ring[(k + 1) % 32][0], 3.2, ring[(k + 1) % 32][1])] for k in range(32)])

        class Prefab:
            def start(self, argv, cwd, done):
                cell = [int(v) for v in argv[argv.index("--cell") + 1].split(",")]
                v = {"ok": True, "dry_run": "--dry-run" in argv, "refused": None, "written": None, "disc": 9,
                     "identity": "clean site: the full fingerprint (blank world, disc 9: no stock land near any site)",
                     "blocks": [[cell[0] + dx, cell[1] + dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)],
                     "center": [64.0 * cell[0] + 32.0, -(64.0 * cell[1] + 32.0)]}
                Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
                done(0, "")

            def kill(self):
                pass

            def busy(self):
                return False
        doc._prefab_runner = Prefab()
        doc._prefab_seams = {"ghost_fn": lambda p: fan, "ocean_fn": lambda: set(), "stack_fn": lambda: [],
                             "soup_fn": lambda folder: empty, "sync": True}
        doc.refresh(sync=True, folder=(mod, BW.SENTINEL_DISC))
        doc.set_view_mode("3d", sync=True)
        pt = doc.open_prefab(sync=True)
        pt._occupied_in = lambda blocks, stack: {}
        pt.prefab_box.setCurrentIndex(pt.prefab_box.findData("desert-peak-isle"))
        pt.place(1248.0, -1184.0, 0.0)
        pt._timer.stop()
        pt._check()
        frame(1248.0, -1184.0, 360.0)
        _grab(ctx, "world-3d-blank-prefab", win)
    finally:
        V.load_scene = orig


def _snap_world_story(ctx: _Ctx, win) -> None:
    """The story card (rung C28) on the pinned 3D page: a raise in the ground two blocks switch to once story flag
    8712 is set, passing with the blocks it arms said (the view's Story switch on After); ``-stock``, the same disc
    over Alexandria's block, refused by the cheap law before any check runs. Rung C29: ``-building``, a block's stock
    building removed once the flag is set; ``-entrance``, a block's entrance opening only then, disc 4 refusing. Rung
    C30: every verdict says who sets the flag, and ``-entrance`` warns that nothing does."""
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()
    cx, cz, y0 = 1215.0, -1184.0, 3.0

    class Scripted:
        def start(self, argv, cwd, done):
            when = argv[argv.index("--when") + 1]
            if "world-forms" in argv:
                b2 = "--building2" in argv
                i = argv.index("--building2" if b2 else "--entrance2")
                bx, by, what = int(argv[i + 1]), int(argv[i + 2]), argv[i + 3]
                rep = {"when": when, "arms": [1, 4], "disc4": True, "disc4_note": None}
                if b2:
                    rep.update(kind="remove", fill_tris=26, hole_u2=117.0, footprint_blocked=0, entrances=[])
                else:
                    rep.update(kind=what, tags={"form1": [[37, 24, 1]], "form2": []}, tags_before={}, changed={},
                               arms=[1], disc4=False, disc4_note="refused on disc 4, which keeps this block as it "
                               f"is: Block[{bx}][{by}] has no entrance tiles in either form")
                rep["set_by"] = ({"flag": 8712, "state": "ok", "scripts": 184, "writers": [],
                                  "text": "Story flag 8712 is set by field 30921 (SHD1) and 2 more.",
                                  "short": "Set by field 30921 (SHD1) and 2 more."} if b2 else
                                 {"flag": 8712, "state": "warn", "scripts": 184, "writers": [],
                                  "text": "Nothing the game loads sets story flag 8712, so this never happens in "
                                          "play: a field has to set it ([[on_entry]], a cutscene's flag step). "
                                          "Show after sets it by hand to try it.",
                                  "short": "Nothing the game loads sets it, so this never happens in play."})
                v = {"ok": True, "dry_run": "--dry-run" in argv, "center": [64.0 * bx + 32.0, -(64.0 * by + 32.0)],
                     "blocks": [[bx, by]], "written": [], "refused": None, "report": rep}
                Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
                done(0, "")
                return
            v = {"ok": True, "dry_run": "--dry-run" in argv, "center": [cx, cz], "blocks": [[18, 18], [19, 18]],
                 "written": [], "refused": None,
                 "report": {"op": "raise", "radius": 16.0, "moved": 212, "pinned": 14, "max_slope_deg": 19.5,
                            "flank_warn": False, "flatten_height": None, "stacked_on": 0, "skipped_sea": 0,
                            "entrances": [], "when": when, "arms": [[18, 18], [19, 18]], "disc4": None,
                            "set_by": {"flag": 8712, "state": "ok", "scripts": 184, "writers": [],
                                       "text": "Story flag 8712 is set by field 30921 (SHD1) and 2 more.",
                                       "short": "Set by field 30921 (SHD1) and 2 more."}}}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    run = Scripted()
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._story_runner = drafts, run
    doc._story_seams = {"soup_fn": seams["soup_fn"], "sync": True}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        st = doc.open_story(sync=True)
        for name, (x, z) in (("", (cx, cz)), ("-stock", (19 * 64.0 + 32.0, -(10 * 64.0 + 32.0)))):
            st.radius.setValue(16.0)
            st.place(x, z, y0)
            st._timer.stop()
            st._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(cx, cz, dist=120.0, y=y0)
                view.camera.yaw, view.camera.pitch = 20.0, 34.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-story{name}", win)
        bx, bz = 18 * 64.0 + 32.0, -(18 * 64.0 + 32.0)     # the same blocks, so the synthetic scene shows them
        for name, change, key in (("-building", "building", "none"), ("-entrance", "entrance", "only")):
            st.change_box.setCurrentIndex(st.change_box.findData(change))
            box = st.building_box if change == "building" else st.entrance_box
            box.setCurrentIndex(box.findData(key))
            st.place(bx, bz, y0)
            st._timer.stop()
            st._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(bx, bz, dist=160.0, y=y0)
                view.camera.yaw, view.camera.pitch = 20.0, 34.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-story{name}", win)
        # rung C30: the Flags... menu -- the flags the loaded scripts set, by script (``-flags``; ``-flags-sub``, one
        # script's flags). A pinned scan: the surface cannot depend on the developer's mod folders.
        def w(bit, value=1):
            return {"bit": bit, "value": value, "entry": 0, "tag": 0}
        rows = [{"folder": "FF9CustomMap", "kind": "field", "name": n, "field": f, "path": n, "error": None,
                 "writes": ws} for n, f, ws in (("SHD1", 30921, [w(8712)]), ("SHD3M", 30936, [w(8712)]),
                                                 ("BGI1", 30911, [w(9531), w(9530, 0), w(9545), w(9546, None)]))]
        rows.append({"folder": "FF9CustomMap-world", "kind": "world", "name": "WORLD_WORLD11", "field": None,
                     "path": "w", "error": None, "writes": [w(9540, None), w(9541)]})
        st.change_box.setCurrentIndex(st.change_box.findData("ground"))
        st._flag_scan = lambda game: rows
        st._flag_names = lambda: {9531: "cave_sealed", 15936: "bridge_out", 15937: "ferry_sunk"}   # the open project
        st._flag_rows = None
        st.flags_btn.click()
        menu = st.flag_menu
        menu.adjustSize()
        _grab(ctx, "world-3d-story-flags", menu)
        sub = st.flag_submenus["field 30911 (BGI1)"]
        sub.adjustSize()
        _grab(ctx, "world-3d-story-flags-sub", sub)
    finally:
        V.load_scene = orig


def _snap_world_landmark(ctx: _Ctx, win) -> None:
    """The landmark card on the pinned 3D page: a named custom place planned on the synthetic island (the cell's
    square, the trigger disc, the plan in words, Place it); then ``-held``, a click on a cell that already holds a
    landmark, with Remove it offered in Place's stead."""
    import shutil as _sh
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()
    at, y0 = (1232.0, -1200.0), 3.0
    placed = {"cell": (36, 37), "event": 1, "at": (1168, -1200), "block": (18, 18), "worlds": ["world09"] * 9,
              "enters": 4010, "case": 61, "route": "direct", "name": "Lamplight"}

    class Scripted:
        def start(self, argv, cwd, done):
            v = {"ok": True, "dry_run": "--dry-run" in argv, "at": list(at), "center": list(at), "cell": [38, 37],
                 "block": [19, 18], "blocks": [[19, 18]], "enters": 6500, "route": "direct", "case": 62,
                 "name": "Waystation", "tiles": 38, "refused": None, "written": [], "warnings": [],
                 "dot": {"id": 61, "show": "visited", "full": [193, 188], "mist": [159, 191]},   # (rung C39)
                 "words": ["at world (1232, -1200): cell (38, 37), block (19, 18)",
                           "enters custom field 6500 (registered by FF9CustomMap) under the nameplate "
                           "\"Waystation\": case 62, the lowest free one; shows \"?\" until the first visit, then "
                           "the name; Confirm to enter",
                           "a dot on the world map's full map, labelled with its name (location 61), and on the "
                           "disc-1 Mist chart; shown once the party has entered it. Needs the Dream World IX engine "
                           "(patch s175); without it the dot file is ignored",
                           "trigger tiles within 14u of (1232, -1200)"]}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    doc._drafts_root, doc._landmark_runner = drafts, Scripted()
    doc._landmark_seams = {"soup_fn": seams["soup_fn"], "sync": True, "ask": lambda title, text: True,
                           "outline_fn": lambda _key: {"fields": {6500: "FF9CustomMap", 4010: "FF9CustomMap"},
                                                       "placed": [placed]}}
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
        lt = doc.open_landmark(sync=True)
        lt.enters_box.setCurrentIndex(1)
        lt.name_edit.setText("Waystation")
        for name, pt in (("", at), ("-held", (1170.0, -1196.0))):
            lt.place(pt[0], pt[1], y0)
            lt._timer.stop()
            lt._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(1215.0, -1195.0, dist=150.0, y=y0)
                view.camera.yaw, view.camera.pitch = 20.0, 42.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-landmark{name}", win)
    finally:
        V.load_scene = orig


def _snap_world_fights(ctx: _Ctx, win) -> None:
    """The fights card on the pinned 3D page (rung C40): a click on the synthetic island, its land as the ghost (the
    cells joined to the click), the Fights list for its ground, how often, the plan in words; then ``-held``, the same
    land already holding fights, said back, with Take them out offered. Place and monster names are invented."""
    import shutil as _sh
    from collections import Counter
    from ff9mapkit.workspace import worldview3d as V
    seams, _runner = _mountain_seams()
    at, y0 = (1232.0, -1200.0), 3.0
    import numpy as np
    from ff9mapkit.world import fights as F
    verts, _uvs, tris = _synthetic_island()              # the land: every cell the pinned island's ground is in
    tv = np.asarray(verts)[np.asarray(tris)]
    land = tv[(tv[..., 1] > 0.5).all(axis=1)].mean(axis=1)
    cells = sorted({F.cell_of(x, z) for x, z in land[:, [0, 2]]}, key=lambda c: (c[1], c[0]))
    stock = [{"zone": 0, "areas": [0, 1], "place": "Meadow Basin", "topograph": 0, "ground": "grass",
              "scenes": [500, 500, 500, 500], "pattern": 1, "friendly": 504, "index": 0},
             {"zone": 3, "areas": [8, 9], "place": "Saltmarsh Coast", "topograph": 0, "ground": "grass",
              "scenes": [510, 511, 510, 511], "pattern": 1, "friendly": None, "index": 30}]
    scenes = [{"scene": 520, "monsters": "Thornback", "where": "a field"}]
    who = {500: "Hopper, Thornback", 504: "Wisp", 510: "Mire Crab", 511: "Reedling", 520: "Thornback"}

    def facts(sets):
        return {"folder": "FF9CustomMap-world", "grounds": {c: Counter({0: 12}) for c in cells}, "stock": stock,
                "scenes": scenes, "sets": sets, "who": who, "disc": 1}
    name = f"land-{cells[0][0]}-{cells[0][1]}"
    held = {name: {"line": "Encounter land-37-35 ...", "cells": set(cells), "scenes": [510, 511, 510, 511],
                           "pattern": 1, "topographs": [0], "rate": 36, "world": "main", "clear": False}}

    class Scripted:
        def start(self, argv, cwd, done):
            coast = argv[argv.index("--like") + 1] == "8" if "--like" in argv else False
            fights = ["fights like the grass of Saltmarsh Coast (area 8, zone 3, topograph 0): Mire Crab; Reedling"] \
                if coast else ["fights like the grass of Meadow Basin (area 0, zone 0, topograph 0): Hopper, "
                               "Thornback",
                               "the region's Friendly Monster (Wisp) is left out: it belongs to its sidequest"]
            v = {"ok": True, "dry_run": "--dry-run" in argv,
                 "plan": {"name": name, "scenes": [510, 511, 510, 511] if coast else [500] * 4, "pattern": 1,
                          "rate": 36, "friendly": None if coast else 504, "line": f"Encounter {name} [Cells=...]",
                          "words": [f"the land at world (1232, -1200): {len(cells)} cells of grass", *fights,
                                    "how often: half again as often as usual"]},
                 "land": {"cells": [list(c) for c in cells], "topographs": [0], "ground": 0},
                 "written": {"done": "written"}}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        for name, sets in (("", {}), ("-held", held)):
            doc._drafts_root, doc._fights_runner = drafts, Scripted()
            doc._fights_seams = {"soup_fn": seams["soup_fn"], "sync": True, "ask": lambda title, text: True,
                                 "outline_fn": lambda _key, s=sets: facts(s)}
            if doc._fights is not None:                  # a fresh card per state: the seams are read at build
                doc._fights.close_tool()
                doc._forest_slot.removeWidget(doc._fights)
                doc._fights.deleteLater()
                doc._fights = None
            doc.set_view_mode("3d", sync=True)
            ft = doc.open_fights(sync=True)
            ft.place(at[0], at[1], y0)
            if not name:
                ft.rate_box.setCurrentIndex(ft.rate_box.findData("often"))
            ft._timer.stop()
            ft._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(1215.0, -1195.0, dist=170.0, y=y0)
                view.camera.yaw, view.camera.pitch = 20.0, 48.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-fights{name}", win)
    finally:
        V.load_scene = orig


def _snap_world_boat(ctx: _Ctx, win) -> None:
    """The boat card on the pinned 3D page (rung C44): a click on the water off the synthetic island's east shore, the
    boat's spot and the square it boards from as the ghost, the shore it lands on marked, the plan in words; then
    ``-idle``, a folder that already holds a boat with nothing clicked (its marker and its words), ``-held``, that
    boat being moved to the click, and ``-hull`` (rung C45), a boat wearing a minted hull re-checked where it waits,
    the Hull list holding the Narciss, that hull and one it cannot wear. The boat's and the hulls' names are
    invented."""
    import shutil as _sh
    import numpy as np
    from ff9mapkit.workspace import worldview3d as V
    y0 = 0.0
    verts, _uvs, tris = _synthetic_island()              # the shore: the island's easternmost land near z = -1200
    tv = np.asarray(verts)[np.asarray(tris)]
    land = tv[(tv[..., 1] > 0.5).all(axis=1)].mean(axis=1)
    row = land[np.abs(land[:, 2] + 1200.0) < 12.0]
    shore = (float(row[:, 0].max()), -1200.0)
    at = (round(shore[0] + 14.0), -1200.0)
    held = {"slot": 12, "anchor": 11, "at": [at[0] + 30.0, -1260.0], "case": 62, "stamp": 41, "when": None,
            "states": [9000, 9005, 9007, 9008, 9009, 9010, 9011], "name": "Tern"}
    hulled = dict(held, model=6321)
    hulls = [{"id": 321, "name": "GEO_SUB_W0_008", "folder": None, "why": None},
             {"id": 6321, "name": "GEO_SUB_W0_TRN", "folder": "FF9CustomMap-world", "why": None},
             {"id": 6400, "name": "GEO_SUB_W0_BIG", "folder": "FF9CustomMap-world",
              "why": "its skeleton is not the Narciss's (25 bones; the Narciss has 14)"}]
    ruled_out = [{"state": 9001, "why": "a cutscene state (no free roaming)"},
                 {"state": 9003, "why": "the game's own boat is here (the engine drives one ship, index 8)"}]

    class Scripted:
        def __init__(self, had):
            self.had = had

        def start(self, argv, cwd, done):
            x, z = (float(t) for t in argv[argv.index("--at") + 1].split(","))
            worn = (self.had or {}).get("model", 321)
            model = int(argv[argv.index("--model") + 1]) if "--model" in argv else worn
            moved = self.had is not None and [x, z] != list(self.had["at"])
            water = {"topograph": 53, "part": "Sea1", "floats": True, "land": round(x - shore[0], 1),
                     "land_at": [shore[0] - 2.0, shore[1]]}
            v = {"ok": True, "dry_run": "--dry-run" in argv, "at": [x, z], "name": argv[argv.index("--name") + 1],
                 "case": 62, "stamp": 230, "when": None, "water": {"1": water, "4": water}, "disc4": True,
                 "states": held["states"], "skipped": ruled_out, "written": [], "unchanged": [], "backups": [],
                 "moved": moved, "had": self.had, "reused": self.had is not None, "model": model,
                 "rehulled": self.had is not None and model != worn}
            Path(argv[argv.index("--report-json") + 1]).write_text(json.dumps(v), encoding="utf-8")
            done(0, "")

        def kill(self):
            pass

        def busy(self):
            return False
    doc = win.world_doc
    drafts = _SCRATCH / "world_drafts"
    _sh.rmtree(drafts, ignore_errors=True)
    orig = V.load_scene
    V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        for name, boat, listed in (("", None, None), ("-idle", held, None), ("-held", held, None),
                                   ("-hull", hulled, hulls)):
            doc._drafts_root, doc._boat_runner = drafts, Scripted(boat)
            doc._boat_seams = {"sync": True, "ask": lambda title, text: True,
                               "outline_fn": lambda _key, b=boat, h=listed: {"boat": b, "hulls": h or hulls[:1]}}
            if doc._boat is not None:                    # a fresh card per state: the seams are read at build
                doc._boat.close_tool()
                doc._forest_slot.removeWidget(doc._boat)
                doc._boat.deleteLater()
                doc._boat = None
            doc.set_view_mode("3d", sync=True)
            bt = doc.open_boat(sync=True)
            if name != "-idle":
                spot = boat["at"] if name == "-hull" else at   # a new hull where it waits: the same boat
                bt.place(spot[0], spot[1], y0)
                bt._timer.stop()
                bt._check()
            view = doc._view3d.view
            if view is not None:
                view.focus(at[0] - 10.0, -1215.0, dist=190.0, y=y0)
                view.camera.yaw, view.camera.pitch = 20.0, 48.0
                view.update()
            _settle(12)
            _grab(ctx, f"world-3d-boat{name}", win)
    finally:
        V.load_scene = orig


def _snap_forest_states(ctx: _Ctx, win, doc) -> None:
    ft, view = doc._forest, doc._view3d.view
    ft._on_reload = lambda x, z: None                    # the dev checkout's Show in game, offered
    ft._ask = lambda title, text: True                   # the confirm dialogs, answered
    for name, key in (("", "pass"), ("-refused", "refused"), ("-warn", "warn"), ("-promoted", "pass")):
        x, z = FOREST_SPOTS[key]
        ft.place(x, z, 0.0)
        ft._timer.stop()
        ft._check()
        if name == "-promoted":
            _promote_pinned(doc, ft, "FF9_Data/WorldMap/Disc1/0_1/r18/Block[19][18] Terrain.ff9mesh")
            view = doc._view3d.view
        if view is not None:
            gy = ft._ix.ground_y(x, z) or 0.0
            view.focus(x, z, dist=60.0, y=gy)
            view.camera.yaw, view.camera.pitch = 20.0, 42.0
            view.update()
        _settle(12)
        _grab(ctx, f"world-3d-forest{name}", win)


def _snap_world_3d(ctx: _Ctx, state: str, win) -> None:
    """The 3D page (editor rung A0) after the user's toggle, loaded on the deterministic lane. `3d` swaps the map
    read for the synthetic scene; `3d-live` reads the real install the doc resolved."""
    from ff9mapkit.workspace import worldview3d as V
    doc = win.world_doc
    orig = V.load_scene
    if state == "3d":
        V.load_scene = lambda site, **_k: _synthetic_world_scene()
    try:
        doc.set_view_mode("3d", sync=True)
    finally:
        V.load_scene = orig
    view = doc._view3d.view
    if view is not None:
        view.camera.yaw, view.camera.pitch = 35.0, 38.0
        view.camera.dist = 260.0 if state == "3d" else 300.0
        view.update()
    _settle(12)
    _grab(ctx, f"world-{state}", win)
    if view is None:
        return
    # rung A1: a pick at the view's centre, its pin and the strip's point facts. The pinned state answers the
    # facts from a fixed record (the synthetic scene has no blocks to query); 3d-live asks the real install.
    from ff9mapkit.world import pointinfo as PI
    orig_info = PI.point_info
    if state == "3d":
        def _fixed(site, wx, wz, **_k):
            return {"world": (wx, wz), "block": (19, 18), "cell": (39, 37), "local": (0.0, 0.0),
                    "ground": {"modelled": True, "note": "", "y": 18.4, "part": "Terrain", "idall": 0,
                               "topograph": 0, "area": 14, "event": 0, "walkable": True, "canopy": False,
                               "stand_y": 18.4, "sheets": [(18.4, "Terrain", 0)]},
                    "owners": {"shown": "FF9CustomMap-world", "in_stack": True,
                               "parts": {"Terrain": "FF9CustomMap-world", "Sea4": "stock"}, "hidden": []},
                    "ledger": {"verb": "world-island", "utc": "2026-10-23T09:00:00+00:00", "part": "Terrain",
                               "removed": False},
                    "landmark": {"name": "Treno", "dist": 228.0}}
        PI.point_info = _fixed
    try:
        hit = view.pick_at(view.width() / 2, view.height() / 2)
        doc._on_pick(hit, sync=True)
    finally:
        PI.point_info = orig_info
    _settle(12)
    _grab(ctx, f"world-{state}-pick", win)
    # no-emoji pass, row C4: the same point when the game would draw another folder's file there -- the strip's
    # warnings line says "Warning: ..." in words and wears the state's alert mark (no colour-emoji U+26A0), and the
    # parts line under it keeps the caption's ink (the strip grab is the whole card, so both read); then the plain
    # pick again, so every later grab shows the point it always did.
    if state == "3d":
        def _warned(site, wx, wz, **_k):
            got = _fixed(site, wx, wz)
            got["owners"]["hidden"] = [("Terrain", "FF9CustomMap")]
            return got
        for facts in (_warned, _fixed):
            PI.point_info = facts
            try:
                doc._on_pick(hit, sync=True)
            finally:
                PI.point_info = orig_info
            _settle(12)
            if facts is _warned:
                _grab(ctx, "world-3d-pick-warn", win)
                _grab_strip(ctx, "world-3d-pick-warn-strip", doc.sel_warn.parentWidget())
    # GUI audit :216: a reload (an Accept, an Undo, a draw switch) keeps the drawn map up, the chip over its corner
    # saying it is being redrawn and that a click picks nothing meanwhile. The read is held on its worker for the grab.
    if state == "3d":
        import threading
        gate = threading.Event()
        V.load_scene = lambda site, **_k: (gate.wait(30), _synthetic_world_scene())[1]
        try:
            doc._load_view3d()                     # the async lane: the panel's worker waits on the gate
            _settle(12)
            _grab(ctx, "world-3d-reloading", win)
        finally:
            gate.set()
            _settle_view(doc)
            V.load_scene = orig
    # editor C7: the same point framed as the game's own camera does (the party standing at the pick)
    if state == "3d":
        PI.point_info = _fixed
        try:
            doc._view3d.game_btn.setChecked(True)
        finally:
            PI.point_info = orig_info
        _settle(12)
        _grab(ctx, f"world-{state}-game", win)
        # C8: the same point from the Hilda Garde III at a cruising height (the chooser and the height spin shown)
        PI.point_info = _fixed
        try:
            p3 = doc._view3d
            p3.vehicle_box.setCurrentIndex(p3.vehicle_box.findData(8))
            p3.alt_spin.setValue(36.0)
        finally:
            PI.point_info = orig_info
        _settle(12)
        _grab(ctx, f"world-{state}-game-airship", win)
        # C21: the airship back from its bridge (the chooser's longest item: it must not widen the bar)
        from ff9mapkit.workspace import worldview3d as V3
        PI.point_info = _fixed
        try:
            p3.vehicle_box.setCurrentIndex(next(i for i, (m, h, _l) in enumerate(V3.VEHICLE_CHOICES)
                                                if (m, h) == (8, "loaded")))
        finally:
            PI.point_info = orig_info
        _settle(12)
        _grab(ctx, f"world-{state}-game-bridge", win)


def snap_world(ctx: _Ctx, state: str) -> None:
    if state not in WORLD_STATES + WORLD_EXTRA_STATES:
        raise ValueError(f"unknown world state {state!r} (know: {', '.join(WORLD_STATES + WORLD_EXTRA_STATES)})")
    if state == "guide":                           # the pre-scan front door: NO pin needed, because the
        win = _make_win(ctx)                       # doc does no I/O until the user's own Scan click --
        win.tabs.setCurrentWidget(win.world_doc)   # which is itself the contract this surface records
        _grab(ctx, "world-guide", win)
        _close(win)
        return
    import contextlib
    with (contextlib.nullcontext() if state == "3d-live" else _pin_world_state(state)):
        win = _make_win(ctx)
        win.tabs.setCurrentWidget(win.world_doc)
        win.world_doc.refresh(sync=True)           # the deterministic lane; production scans on a worker
        if state == "3d-live":                     # the real install: show the overworld folder, not trees[0]
            live = [t for t in win.world_doc._trees if t.name == "FF9CustomMap-world"]
            if live:
                win.world_doc.refresh(sync=True, folder=live[0])
        if state in ("atlas", "3d", "3d-live"):
            win.world_doc.canvas.select((19, 18))  # the showpiece cell: donor + buildings + details card
        if state in ("3d", "3d-live"):
            _snap_world_3d(ctx, state, win)
            _close(win)
            return
        if state == "3d-forest":
            _snap_world_forest(ctx, win)
            _close(win)
            return
        if state == "3d-mountain":
            _snap_world_mountain(ctx, win)
            _close(win)
            return
        if state == "3d-step":
            _snap_world_step(ctx, win)
            _close(win)
            return
        if state == "3d-sink":
            _snap_world_sink(ctx, win)
            _close(win)
            return
        if state == "3d-coast":
            _snap_world_coast(ctx, win)
            _close(win)
            return
        if state == "3d-coast-minted":
            _snap_world_coast_minted(ctx, win)
            _close(win)
            return
        if state == "3d-beach":
            _snap_world_beach(ctx, win)
            _close(win)
            return
        if state == "handling":
            _snap_world_handling(ctx, win)
            _close(win)
            return
        if state == "3d-island":
            _snap_world_island(ctx, win)
            _close(win)
            return
        if state == "3d-transplant":
            _snap_world_transplant(ctx, win)
            _close(win)
            return
        if state == "3d-prefab":
            _snap_world_prefab(ctx, win)
            _close(win)
            return
        if state == "3d-river":
            _snap_world_river(ctx, win)
            _close(win)
            return
        if state == "3d-hill":
            _snap_world_hill(ctx, win)
            _close(win)
            return
        if state == "3d-terrain":
            _snap_world_terrain(ctx, win)
            _close(win)
            return
        if state == "3d-story":
            _snap_world_story(ctx, win)
            _close(win)
            return
        if state == "3d-blank":
            _snap_world_blank(ctx, win)
            _close(win)
            return
        if state == "3d-landmark":
            _snap_world_landmark(ctx, win)
            _close(win)
            return
        if state == "3d-fights":
            _snap_world_fights(ctx, win)
            _close(win)
            return
        if state == "3d-boat":
            _snap_world_boat(ctx, win)
            _close(win)
            return
        _settle()
        _grab(ctx, f"world-{state}", win)
        if state == "atlas":                       # the siting enhancement: a clean ocean block's
            win.world_doc.canvas.select((14, 19))  # free-site strip + world-island command button
            _settle()
            _grab(ctx, "world-atlas-site", win)
            names = win.world_doc._census.root / "atlas-names.json"   # a name the file cannot take whole (an
            good = names.read_bytes()                                  # entry it cannot read): the strip says
            names.write_text(json.dumps({"version": 1, "names": {**json.loads(good)["names"], "1,2,3": "?"}}),
                             encoding="utf-8")                          # why, and nothing is rewritten
            win.world_doc._ask_name = lambda current: ("Renamed", True)
            win.world_doc._name_landmass((19, 18))
            _settle()
            _grab(ctx, "world-atlas-name-refused", win)
            names.write_bytes(good)
        _close(win)


# ---------------------------------------------------------------------------------------- map states
MAP_STATES = ("empty", "plain", "art")


class _pin_map_art:
    """The `map:art` surface's cache pin: FF9MAPKIT_DATA -> a scratch cache SEEDED with one thumb per
    member, thumbs ENABLED for this surface only (the module-top NO_THUMBS pin returns on exit).

    Seeding order per member: the project's own background.png (build_thumb scales it -- game-free);
    else a real_<id>.png copied from --thumb-source (a warm cache from a real session, e.g. the main
    repo's .ff9mapkit-cache/thumbs); else a generated flat-gradient placeholder. Every member lands
    WARM, so open_campaign answers entirely from the disk fast path and NO worker thread ever spawns --
    which is also the point: the grab proves the warm-cache -> art-band contract on a fresh session."""

    def __init__(self, campaign_toml: Path, thumb_source: Path | None):
        self.campaign_toml = Path(campaign_toml)
        self.thumb_source = Path(thumb_source) if thumb_source else None

    def __enter__(self):
        self._env = {k: os.environ.get(k) for k in ("FF9MAPKIT_DATA", "FF9MAPKIT_NO_THUMBS")}
        cache = _SCRATCH / "map_cache"
        os.environ["FF9MAPKIT_DATA"] = str(cache)
        os.environ["FF9MAPKIT_NO_THUMBS"] = "0"
        self._seed(cache / "thumbs")
        return self

    def __exit__(self, *exc):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return False

    def _seed(self, tdir: Path) -> None:
        import shutil

        from ff9mapkit import campaign as C
        from ff9mapkit.workspace import thumbs as T
        tdir.mkdir(parents=True, exist_ok=True)
        plan = C.load_campaign(self.campaign_toml)
        counts = {"project": 0, "copied": 0, "placeholder": 0}
        for i, m in enumerate(plan.members):
            toml = (self.campaign_toml.parent / m.toml_rel).resolve()
            if T._project_background(toml) is not None:
                T.build_thumb(toml, m.real_id)             # scales the project art into the pinned cache
                counts["project"] += 1
                continue
            src = (self.thumb_source / f"real_{int(m.real_id)}.png") if self.thumb_source else None
            if src is not None and src.is_file():
                shutil.copy2(src, tdir / src.name)
                counts["copied"] += 1
                continue
            self._placeholder(tdir / f"real_{int(m.real_id)}.png", i)
            counts["placeholder"] += 1
        print(f"  map:art seeded {len(plan.members)} thumb(s) -- "
              + ", ".join(f"{v} {k}" for k, v in counts.items() if v))

    @staticmethod
    def _placeholder(out: Path, i: int, size=(360, 270)) -> None:
        """A deterministic flat two-tone gradient (no fonts -- font rasters differ per machine)."""
        from PIL import Image
        hues = ((66, 84, 122), (94, 74, 106), (64, 102, 96), (116, 96, 66))
        r0, g0, b0 = hues[i % len(hues)]
        w, h = size
        im = Image.new("RGB", (w, h))
        px = im.load()
        for y in range(h):
            t = y / h
            row = (int(r0 * (1 - t) + 24 * t), int(g0 * (1 - t) + 28 * t), int(b0 * (1 - t) + 34 * t))
            for x in range(w):
                px[x, y] = row
        im.save(out, "PNG")


def _map_campaign(ctx: _Ctx) -> Path:
    p = Path(ctx.campaign) if ctx.campaign else REPO / "examples" / "stolen-ember" / "campaign.toml"
    if not p.is_file():
        raise FileNotFoundError(f"no campaign.toml at {p} (pass --campaign)")
    return p


def _grab_map_scene(ctx: _Ctx, name: str, mv) -> None:
    """The WHOLE scene at 1:1 (the viewport crops a large campaign) -- the full-map record."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    r = mv._scene.sceneRect()
    img = QImage(int(r.width()), int(r.height()), QImage.Format.Format_ARGB32)
    img.fill(mv.backgroundBrush().color())
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    mv._scene.render(p, QRectF(0, 0, r.width(), r.height()), r)
    p.end()
    path = ctx.png(name)
    img.save(str(path))
    print(f"  {path}\n      scene {int(r.width())}x{int(r.height())}")
    ctx.saved.append(path)


def snap_map(ctx: _Ctx, state: str) -> None:
    if state not in MAP_STATES:
        raise ValueError(f"unknown map state {state!r} (know: {', '.join(MAP_STATES)})")
    if state == "empty":
        win = _make_win(ctx)
        win.tabs.setCurrentWidget(win.map)
        _grab(ctx, "map-empty", win)
        _close(win)
        return
    camp = _map_campaign(ctx)
    if state == "plain":                           # NO_THUMBS stays pinned -> the compact no-art boxes
        win = _make_win(ctx)                       # (what a game-less machine sees)
        win.open_campaign(camp)                    # lands on the Map tab itself
        _grab(ctx, "map-plain", win)
        _grab_map_scene(ctx, "map-plain-scene", win.map)
        _close(win)
        return
    with _pin_map_art(camp, Path(ctx.thumb_source) if ctx.thumb_source else None):
        win = _make_win(ctx)
        win.open_campaign(camp)
        # THE CACHING CONTRACT, asserted where it lives: the warm disk fast path answers request()
        # with NO ready() emit, and open_campaign renders the Map BEFORE the prefetch loop -- so a
        # warm open MUST have scheduled the coalesced rerender itself. Fire it now (the harness
        # cannot idle 250ms) and require the art bands to be up.
        assert win._thumb_rerender.isActive(), \
            "warm-cache open did not schedule the map rerender (the REOPEN HOLE class)"
        win._thumb_rerender.stop()
        win.map.rerender()
        _settle()
        assert win.map._use_thumbs, "cached thumbs on disk but the map drew the no-art boxes"
        _grab(ctx, "map-art", win)
        _grab_map_scene(ctx, "map-art-scene", win.map)
        _close(win)


# ------------------------------------------------------------------------------------- model states
MODEL_STATES = ("cliplist", "player", "filling", "filtered", "restpose", "cachemenu")

_SNAP_MODEL = "GEO_MAIN_F0_VIV"                  # id 8 -- the catalog anchor, on every machine
_SNAP_FRAMES = 16                                # rendered frames the pin seeds for the clip


class _pin_anim_cache:
    """The `models:*` surfaces' cache pin: FF9MAPKIT_DATA -> a scratch cache seeded with everything
    the Models tab's preview column reads, thumbs ENABLED for this surface only (the module-top
    NO_THUMBS pin returns on exit -- and it is read at ModelsDoc CONSTRUCTION, so the pin has to be
    up before ``_make_win``).

    THREE things get seeded, because the player needs all three and a hole in any of them shows as an
    empty box rather than an error:
      * the STATIC model thumb + its counts sidecar -- what the detail pane paints before a clip is
        armed, and the target Reset restores;
      * one deterministic PNG per rendered frame (a flat gradient + a marker that MOVES with the frame
        index, so a still of the player provably shows a frame and not the thumb -- no fonts, whose
        rasters differ per machine);
      * the clip's meta json (frame_count / sample_rate / stride / fps / rendered_frames), which is
        what drives the transport and the counter.
    Everything lands WARM, so ``request_clip`` answers from disk with no worker and no signal -- which
    is also the point: the grab proves the warm-clip contract on a fresh session.
    """

    def __init__(self, geo: str = _SNAP_MODEL, *, pose: "str | None" = "idle"):
        self.geo = geo
        self.pose = pose                         # the still's pose fact: an action label, or None = REST
        self.anim = None
        self.geo_id = None
        self.label = None                        # the pinned clip's ROW LABEL (what a picker field holds)

    def __enter__(self):
        self._env = {k: os.environ.get(k) for k in ("FF9MAPKIT_DATA", "FF9MAPKIT_NO_THUMBS")}
        os.environ["FF9MAPKIT_DATA"] = str(_SCRATCH / "anim_cache")
        os.environ["FF9MAPKIT_NO_THUMBS"] = "0"
        self._seed()
        return self

    def __exit__(self, *exc):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return False

    def _seed(self) -> None:
        from ff9mapkit import catalog
        from ff9mapkit.models import thumbcache
        m = catalog.model(self.geo)
        assert m is not None, f"no model {self.geo} in the catalog -- snap void"
        rows = catalog.clip_inventory(m.id)
        assert rows, f"{self.geo} has no catalogued clips -- snap void"
        self.geo_id, self.anim = m.id, rows[0]["anim_id"]        # the 'stand' movement slot
        self.label = rows[0]["label"]
        still, sidecar = thumbcache.model_thumb_paths(m.id)
        still.parent.mkdir(parents=True, exist_ok=True)
        self._figure(still, 0, _SNAP_FRAMES, still=True)
        # the sidecar in its REAL shape (thumbcache.build_model_thumb): the counts plus what the still
        # was posed from -- the detail pane says so, and a rest-posed rig must be photographable
        pose_name = f"ANH_{m.name[4:]}_{self.pose.upper()}" if self.pose else None
        sidecar.write_text(json.dumps({
            "geo": m.name, "id": m.id, "bones": 48, "meshes": 3, "verts": 1284,
            "textures": ["viv_body", "viv_face"], "pose": pose_name, "pose_action": self.pose,
            "pose_rank": catalog.stand_action_rank(self.pose) if self.pose else None}),
            encoding="utf-8")
        frames = list(range(_SNAP_FRAMES))
        thumbcache.anim_frame_path(m.id, self.anim, 0).parent.mkdir(parents=True, exist_ok=True)
        for f in frames:
            self._figure(thumbcache.anim_frame_path(m.id, self.anim, f), f, _SNAP_FRAMES)
        thumbcache.anim_meta_path(m.id, self.anim).write_text(json.dumps({
            "geo": m.name, "id": m.id, "anim": self.anim, "anim_key": "snap", "folder": m.id,
            "label": rows[0]["label"], "frame_count": _SNAP_FRAMES, "sample_rate": 30.0,
            "stride": 1, "fps": 30.0, "fit": [-1.0, 1.0, -1.0, 1.0], "rendered_frames": frames,
        }), encoding="utf-8")
        print(f"  models:* seeded {self.geo} (id {m.id}) clip {self.anim} -- "
              f"1 still + {len(frames)} frames + meta")

    @staticmethod
    def _figure(out: Path, i: int, n: int, *, still: bool = False) -> None:
        """A deterministic 256x256 'model': a vertical gradient plus a disc that swings with the frame
        index (the still's disc sits centred and grey). No fonts -- font rasters differ per machine."""
        import math

        from PIL import Image, ImageDraw

        from ff9mapkit.models import thumbcache
        size = thumbcache.MODEL_THUMB
        im = Image.new("RGB", (size, size))
        px = im.load()
        for y in range(size):
            t = y / size
            row = (int(46 * (1 - t) + 26 * t), int(52 * (1 - t) + 30 * t), int(66 * (1 - t) + 38 * t))
            for x in range(size):
                px[x, y] = row
        d = ImageDraw.Draw(im)
        if still:
            cx, cy, fill = size / 2, size / 2, (150, 156, 168)
        else:
            a = 2 * math.pi * i / max(1, n)
            cx, cy, fill = size / 2 + 52 * math.sin(a), size / 2 - 30 * math.cos(a), (232, 196, 96)
        d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=fill)
        d.line([size / 2, cy + 20, size / 2, size - 34], fill=(120, 128, 146), width=9)
        im.save(out, "PNG")


# ---------------------------------------------------------------------------------------- card popups
CARD_STATES = ("fields", "fields-rendering", "models", "models-rendering",
               "bbgs", "bbgs-rendering", "scenes", "scenes-rendering")
_CARD_SEED = 18                                  # cards seeded at the top of each grid (the rest cold)...
_CARD_COLD_EVERY = 4                             # ...but every 4th of them left cold, so a no-art card sits
#                                                  among art in view (the captions' one line, batch 9)


class _pin_card_cache:
    """The `cards:*` surfaces' pin: ``provision.cache_dir`` -> a scratch cache (the NARROW accessor --
    FF9MAPKIT_DATA also moves the templates), thumbs ENABLED for this surface only, the top of each grid
    seeded WARM (every fourth card of it left cold) and the rest left cold -- the mix Render all exists to
    finish. The placeholders come in two shapes per grid, one shorter than the card's art box, so a row in
    view holds short art, box-filling art and a no-art card: the three a caption must line up across.

    Both render services start HELD and both builders answer a miss, so no worker can composite or
    render anything off the install mid-photograph: a queued Render all stays queued, which is the
    state the -rendering surfaces photograph. Field art is copied from ``--thumb-source`` when given
    (its sibling ``model_thumbs`` too), else flat placeholders."""

    def __init__(self, thumb_source: "Path | None"):
        self.thumb_source = Path(thumb_source) if thumb_source else None

    def __enter__(self):
        from ff9mapkit import provision
        from ff9mapkit.workspace import thumbs as T
        from ff9mapkit.battle import cardart, locate
        self._saved = (provision.cache_dir, T.build_thumb, T.build_model_thumb,
                       T.ThumbService.__init__, T.ModelThumbService.__init__,
                       os.environ.get("FF9MAPKIT_NO_THUMBS"))
        # the battle pickers' builders + the location census: the cards come from the seed alone, and no
        # census may run off the install mid-photograph (the seed copies the developer's cached one, if any)
        self._saved_battle = (cardart.build_bbg_card, cardart.build_scene_card, locate.build_map,
                              dict(locate._MEMO))
        self._real_cache = provision.cache_dir()
        cache = _SCRATCH / "card_cache"
        if cache.exists():
            shutil.rmtree(cache, ignore_errors=True)
        provision.cache_dir = lambda: cache
        os.environ["FF9MAPKIT_NO_THUMBS"] = "0"
        T.build_thumb = lambda toml, real_id: None
        T.build_model_thumb = lambda name, ctx: None
        cardart.build_bbg_card = lambda bbg, ctx=None: None
        cardart.build_scene_card = lambda scene, ctx=None: None

        def _no_census(*_a, **_k):
            raise RuntimeError("no census in a snap")
        locate.build_map = _no_census
        locate._MEMO.clear()

        def _held(orig):
            def init(svc, *a, **k):
                orig(svc, *a, **k)
                svc.hold()                       # paused from birth: a construction-time batch never runs
            return init
        T.ThumbService.__init__ = _held(self._saved[3])
        T.ModelThumbService.__init__ = _held(self._saved[4])
        self._seed(cache)
        return self

    def __exit__(self, *exc):
        from ff9mapkit import provision
        from ff9mapkit.workspace import thumbs as T
        from ff9mapkit.battle import cardart, locate
        (provision.cache_dir, T.build_thumb, T.build_model_thumb,
         T.ThumbService.__init__, T.ModelThumbService.__init__, env) = self._saved
        cardart.build_bbg_card, cardart.build_scene_card, locate.build_map, memo = self._saved_battle
        locate._MEMO.clear()
        locate._MEMO.update(memo)
        if env is None:
            os.environ.pop("FF9MAPKIT_NO_THUMBS", None)
        else:
            os.environ["FF9MAPKIT_NO_THUMBS"] = env
        return False

    def _seed(self, cache: Path) -> None:
        from ff9mapkit.models import thumbcache
        from ff9mapkit.workspace import fieldcards, modelcards
        tdir = cache / "thumbs"
        tdir.mkdir(parents=True)
        copied = warm = 0
        for i, e in enumerate(fieldcards.field_entries()[:_CARD_SEED]):
            if i % _CARD_COLD_EVERY == _CARD_COLD_EVERY - 1:
                continue
            warm += 1
            src = (self.thumb_source / f"real_{e.id}.png") if self.thumb_source else None
            if src is not None and src.is_file():
                shutil.copy2(src, tdir / src.name)
                copied += 1
            else:
                # every third room WIDE (a scrolling field's shape): its art fits shorter than the card's box,
                # beside full-height art and the cold cards' blank box -- the captions' one line is judged
                # across all three in one row (GUI audit, batch 9)
                _pin_map_art._placeholder(tdir / f"real_{e.id}.png", i, (360, 150) if i % 3 == 2 else (360, 270))
        msrc = self.thumb_source.parent / "model_thumbs" if self.thumb_source else None
        mcopied = mwarm = 0
        models, _hidden = modelcards.filter_models("", None)
        for i, m in enumerate(models[:_CARD_SEED]):
            if i % _CARD_COLD_EVERY == _CARD_COLD_EVERY - 1:
                continue
            mwarm += 1
            still, _sidecar = thumbcache.model_thumb_paths(m.id)
            still.parent.mkdir(parents=True, exist_ok=True)
            src = (msrc / still.name) if msrc else None
            if src is not None and src.is_file():
                shutil.copy2(src, still)
                mcopied += 1
            else:
                # every third model SQUARE (fills the box), the rest squat (shorter than it) -- beside the
                # cold cards' blank box
                _pin_map_art._placeholder(still, i, (256, 256) if i % 3 == 2 else (360, 270))
        bwarm, bcopied = self._seed_battle(cache)
        print(f"  cards:* seeded {warm} field + {mwarm} model + {bwarm} battle card(s) warm "
              f"({copied} + {mcopied} copied from --thumb-source, {bcopied} from your battle-card cache)")

    def _seed_battle(self, cache: Path) -> tuple:
        """The battle pickers' seed: the developer's own location census (so the places list is real) and the
        top of each grid warm -- copied from the developer's battle-card cache where it holds that card, else
        a placeholder in the card's 3:2 shape -- every fourth card left cold."""
        from ff9mapkit.battle import cardart, locate
        census = self._real_cache / "battlemap" / "battlemap.json"
        if census.is_file():
            (cache / "battlemap").mkdir(parents=True, exist_ok=True)
            shutil.copy2(census, cache / "battlemap" / census.name)
        bm = locate.cached_map()
        warm = copied = 0
        for entries, path_of in ((cardart.bbg_entries(bm), cardart.bbg_card_path),
                                 (cardart.scene_entries(bm), cardart.scene_card_path)):
            for i, e in enumerate(entries[:_CARD_SEED]):
                if i % _CARD_COLD_EVERY == _CARD_COLD_EVERY - 1:
                    continue
                warm += 1
                out = path_of(e.name)
                src = self._real_cache / "battlecards" / out.name
                out.parent.mkdir(parents=True, exist_ok=True)
                if src.is_file():
                    shutil.copy2(src, out)
                    copied += 1
                else:
                    _pin_map_art._placeholder(out, i, (cardart.CARD_W, cardart.CARD_H))
        return warm, copied


def snap_cards(ctx: _Ctx, state: str) -> None:
    """The card popups through their REAL openers -- the Import tab's Cards…, the Models tab's Cards…, and the
    Battle tab Fork dialog's two Cards… (``bbgs`` / ``scenes``) -- idle, and ``-rendering`` with Render all
    pressed inside the modal (the button's other face, the info line's background note)."""
    if state not in CARD_STATES:
        raise ValueError(f"unknown cards state {state!r} (know: {', '.join(CARD_STATES)})")
    kind, _, mode = state.partition("-")
    with _pin_card_cache(ctx.thumb_source):
        win = _make_win(ctx)
        try:
            def press(dlg):
                if mode != "rendering":
                    return
                assert dlg.render_btn is not None, f"cards-{state}: no Render all button -- snap void"
                dlg.render_btn.click()
                assert dlg.render_btn.text().startswith("Stop rendering"), \
                    f"cards-{state}: Render all queued nothing ({dlg.render_btn.text()!r}) -- snap void"
            with _grab_next_dialog(ctx, f"cards-{state}", prepare=press) as g:
                if kind == "fields":
                    win.tabs.setCurrentWidget(win.import_field)
                    _settle()
                    win.import_field.on_field_cards()
                elif kind in ("bbgs", "scenes"):
                    from PySide6.QtWidgets import QLineEdit
                    win.tabs.setCurrentWidget(win.battle)
                    _settle()
                    target = QLineEdit()             # the Fork dialog's row box (the dialog itself is not up)
                    win.battle._pick_cards("bbg" if kind == "bbgs" else "scene", target)
                    target.deleteLater()
                else:
                    win.tabs.setCurrentWidget(win.models_doc)
                    _settle()
                    win.models_doc.on_cards()
            if g.count == 0:
                print(f"  cards-{state}: NO dialog opened (flow bailed before exec)")
        finally:
            win.thumbs.cancel_bulk()
            win.model_thumbs.cancel_bulk()
            win.battle_cards.cancel_bulk()
        _close(win)


def snap_models(ctx: _Ctx, state: str) -> None:
    """The Models tab's animation preview: the clip list armed and idle, and the player mid-clip."""
    if state not in MODEL_STATES:
        raise ValueError(f"unknown model state {state!r} (know: {', '.join(MODEL_STATES)})")
    from PySide6.QtWidgets import QScrollArea
    with _pin_anim_cache(pose=None if state == "restpose" else "idle") as pin:
        win = _make_win(ctx)
        # HOLD the still-render worker for the whole surface: the tab enqueues its top-of-list batch
        # (_THUMB_BATCH == 96) at construction, and on this cold scratch cache that fill would race
        # the grab -- rows repainting mid-photograph.
        win.model_thumbs.hold()
        try:
            win.tabs.setCurrentWidget(win.models_doc)
            md = win.models_doc
            md.search.setText(pin.geo)
            _settle()
            assert md.listw.count() == 1, f"the search did not narrow to {pin.geo} -- snap void"
            md.listw.setCurrentRow(0)
            _settle()
            assert md.clip_list.count() > 5, "the clip list is empty -- snap void"
            right = md.findChildren(QScrollArea)[0].widget()
            if state == "cliplist":
                _grab(ctx, "models-cliplist", win)
                _grab(ctx, "models-cliplist-detail", right)
            elif state == "restpose":
                # the still's pose line in its cautionary form: a rig no clip on disc can stand
                assert "REST pose" in md.d_pose.text(), "the rest-pose fact did not render -- snap void"
                _grab(ctx, "models-restpose-detail", right)
            elif state == "filtered":
                # the clip filter narrowing a 200-row inventory to what was typed
                md.clip_filter.setText("walk")
                _settle()
                assert 0 < md.clip_list.count() < len(md._clip_rows), "the filter did not narrow -- void"
                _grab(ctx, "models-filtered-detail", right)
            elif state == "cachemenu":
                # the Previews menu, status lines filled from the pinned scratch cache
                md._refresh_cache_menu()
                md.cache_menu.adjustSize()
                _grab_strip(ctx, "models-cachemenu", md.cache_menu, factor=2)
            elif state == "filling":
                # MID-FILL: a COLD clip armed, the total announced, 5 of 16 frames landed. Driven
                # through the service's own signals (what a worker would queue), so no render runs.
                rows = [md.clip_list.item(i).data(Qt.ItemDataRole.UserRole)
                        for i in range(md.clip_list.count())]
                cold = next(a for a in rows if a != pin.anim)
                md.clip_list.setCurrentRow(rows.index(cold))
                _settle()
                win.anim_frames.supersede()      # the real worker must not render a frame for the snap
                assert md._armed == (pin.geo, cold) and md._filling, "the cold arm did not start a fill"
                from ff9mapkit.models import thumbcache
                win.anim_frames.clipPlanned.emit(pin.geo, cold, _SNAP_FRAMES)
                for f in range(5):
                    win.anim_frames.frameReady.emit(
                        pin.geo, cold, f, str(thumbcache.anim_frame_path(pin.geo_id, pin.anim, f)))
                _settle()
                assert "5 of 16" in md.anim_note.text(), f"no progress line: {md.anim_note.text()!r}"
                _grab(ctx, "models-filling-detail", right)
            else:
                rows = [md.clip_list.item(i).data(Qt.ItemDataRole.UserRole)
                        for i in range(md.clip_list.count())]
                md.clip_list.setCurrentRow(rows.index(pin.anim))
                _settle()
                assert md._armed == (pin.geo, pin.anim), "the row did not arm the player -- snap void"
                assert len(md._seq) == _SNAP_FRAMES, \
                    f"the pinned clip painted {len(md._seq)}/{_SNAP_FRAMES} frames -- warm read broke"
                md.anim_slider.setValue(_SNAP_FRAMES // 2)   # a MID-clip frame: a still of frame 0
                _settle()                                    # is indistinguishable from the thumb
                _grab(ctx, "models-player", win)
                _grab(ctx, "models-player-detail", right)
                _grab_strip(ctx, "models-player-transport", md.anim_strip)
                _grab_strip(ctx, "models-player-foot", md.anim_foot)
        finally:
            win.model_thumbs.release()
        _close(win)


# ------------------------------------------------------------------------------------------- surfaces
# Home's setup-state pins, module-level for the same reason as TAB_ATTRS.
HOME_PINS = {"fresh":   dict(game=False, templates=False),
             "midway":  dict(game=True,  templates=False),
             "ready":   dict(game=True,  templates=True),
             "veteran": dict(game=True,  templates=True),
             "open":    dict(game=True,  templates=True),
             "checking": dict(game=True, templates=True)}


def snap_home(ctx: _Ctx, state: str) -> None:
    pins = HOME_PINS[state]
    recent = _example_recent() if state in ("veteran", "open", "checking") else None
    with _pin_setup_state(**pins):
        win = _make_win(ctx, recent=recent)
        if state == "open":
            f = REPO / "ff9mapkit/examples/SHOWCASE/showcase.field.toml"
            if f.exists():
                win.open_field(f)
            win.tabs.setCurrentWidget(win._welcome_tab)
        # home:checking -- the veteran's Home while every Recent stat is still out, as an offline share holds
        # one: each row shows its CHECKING state (an hourglass in the type icon's slot). The held stats are
        # let go after the grab, and the seam put back.
        real_alive, hold = S._recent_path_alive, threading.Event()
        if state == "checking":
            S._recent_path_alive = lambda path: (hold.wait(30), real_alive(path))[1]
        try:
            win._refresh_home_status()
            _settle(12)      # deleteLater'd checklist rows from the rebuild must finish dying before the grab
            _grab(ctx, f"home-{state}", win)
        finally:
            hold.set()
            S._recent_path_alive = real_alive
        _close(win)


DRIFT_STATES = ("none", "synced", "ahead", "campaign")


class _no_modals:
    """Make every message box non-blocking for a whole surface, loudly -- BOTH kinds.

    Needed OUTSIDE a dialog grab, which is why it is not part of :class:`_grab_next_dialog`. The case that
    found it: a surface that deliberately leaves UNSAVED edits (drift:ahead), where ``win.close()`` fires the
    unsaved-changes prompt long after the dialog grab has exited. The run hung with NO OUTPUT AT ALL and only
    ``faulthandler.dump_traceback_later`` said where -- worth remembering as the tool for a silent hang.

    TWO KINDS, and the first fix only covered one. The static helpers (``QMessageBox.warning`` etc.) exec in
    C++ and never consult a Python-patched ``QDialog.exec``; but ``_maybe_prompt_unsaved`` builds an INSTANCE
    (``QMessageBox(self).exec()``), which the static stubs cannot see. So the instance ``exec`` is stubbed too,
    to Discard -- a snap must not silently WRITE the user's project, and Save would.

    (`_maybe_prompt_unsaved` early-returns under ``QT_QPA_PLATFORM=offscreen``, which is exactly why every
    offscreen probe of this feature was clean and only the native snap hung.)
    """

    def __enter__(self):
        self._msg = (QMessageBox.warning, QMessageBox.information, QMessageBox.question, QMessageBox.critical)
        self._exec = QMessageBox.exec

        def _exec_stub(box):
            print(f"      [modal] {box.windowTitle()}: {box.text()}".splitlines()[0])
            return QMessageBox.StandardButton.Discard      # never Save: a snap must not write the project
        QMessageBox.exec = _exec_stub

        def _stub(name, ret):
            def stub(_parent, title, text, *a, **k):
                print(f"      [{name}] {title}: {text}".splitlines()[0])
                return ret
            return staticmethod(stub)

        QMessageBox.warning = _stub("warning", QMessageBox.StandardButton.Ok)
        QMessageBox.information = _stub("information", QMessageBox.StandardButton.Ok)
        QMessageBox.question = _stub("question", QMessageBox.StandardButton.No)
        QMessageBox.critical = _stub("critical", QMessageBox.StandardButton.Ok)
        return self

    def __exit__(self, *exc):
        (QMessageBox.warning, QMessageBox.information,
         QMessageBox.question, QMessageBox.critical) = self._msg
        QMessageBox.exec = self._exec
        return False


class _pin_snapshot_dir:
    """Redirect deploy SNAPSHOTS to this run's scratch, so a snap never writes into the checkout.

    Scoped to :mod:`deploysnap`, NOT done with ``FF9MAPKIT_DATA``. The first cut set that env var -- and it
    overrides ``provision.data_dir()`` (the TEMPLATES dir) as well as the cache, so it silently pointed every
    surface's template lookup at an empty directory and the whole harness hung on the first snap. One knob,
    two meanings: patch the narrow thing instead.
    """

    def __init__(self, sub: str):
        self.dir = _SCRATCH / "snapcache" / sub

    def __enter__(self):
        from ff9mapkit.editor import deploysnap
        self._mod, self._orig = deploysnap, deploysnap.snap_dir
        deploysnap.snap_dir = lambda: self.dir
        return self

    def __exit__(self, *exc):
        self._mod.snap_dir = self._orig
        return False


def _drift_project(ctx, kind="field"):
    """A WRITABLE copy of a bundled example + the shell aimed at it.

    Never the bundled example itself: the study's standing rule is that a form-editor Save rewrites the
    byte-exact golden oracle. A snap that edits a project has to edit a copy.
    """
    # stolen-ember lives at the REPO root's examples/, boletta under the package's -- resolve, never assume.
    rel = ("examples/stolen-ember" if kind == "campaign" else "ff9mapkit/examples/boletta")
    src = next((c for c in (REPO / rel, REPO / "ff9mapkit" / rel, REPO / rel.split("/", 1)[-1]) if c.is_dir()), None)
    assert src is not None, f"cannot find the {kind} example ({rel}) -- snap void"
    dst = _SCRATCH / f"drift_{kind}"
    if dst.exists():
        shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)
    proj = (dst / "campaign.toml") if kind == "campaign" else (dst / "boletta.field.toml")
    win = _make_win(ctx)
    if kind == "campaign":
        win.open_campaign(proj)
    else:
        win.open_field(proj)
    win.build_deploy.set_target(str(proj))
    _settle(6)
    return win, proj


def _grab_strip(ctx: _Ctx, name: str, w, factor: int = 3) -> None:
    """Grab a SHORT widget (a status bar is ~25px) upscaled nearest-neighbour.

    Two reasons, both from round 11: `_grab` floors at 50px so a strip fails its "grabbed nothing" assert;
    and a chip judged inside an 850px window shot is the downscaled-review mistake -- the subject has to be
    big enough to read. Nearest-neighbour so no intermediate colour is invented.
    """
    _settle()
    img = w.grab().toImage()
    assert img.width() > 20 and img.height() > 4, f"{name}: grabbed nothing"
    big = img.scaled(img.width() * factor, img.height() * factor,
                     Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
    path = ctx.png(name)
    big.save(str(path))
    print(f"  {path}")
    print(f"      strip {img.width()}x{img.height()} at {factor}x")
    ctx.saved.append(path)


FORMATION_STATES = ("formation", "slot", "moved")


def _formation_project(root: Path) -> Path:
    """A forked battle on disk with no install behind it: a checkered floor (its own .fbx + PNG), a synthetic
    scene (two Goblin/Fang slots spawning, two parked) and its battle text -- the formation view's fixture."""
    import struct
    from PIL import Image
    from ff9mapkit.battle import fbx as _fbx
    size = 3200
    floor = {"name": "Group_2", "verts": [(-size, 0, -size), (size, 0, -size), (size, 0, size), (-size, 0, size)],
             "normals": None, "uvs": [(0, 0), (8, 0), (8, 8), (0, 8)],
             "submeshes": [{"texture": "image0", "tris": [[0, 1, 2], [0, 2, 3], [0, 2, 1], [0, 3, 2]]}]}
    (root / "BBG_B013.fbx").write_text(_fbx.emit_fbx([floor])[0], encoding="ascii")
    tex = Image.new("RGBA", (64, 64), (54, 84, 70, 255))
    for y in range(0, 64, 16):
        for x in range(0, 64, 16):
            if (x + y) // 16 % 2:
                tex.paste((70, 104, 86, 255), (x, y, x + 16, y + 16))
    tex.save(root / "image0.png")
    hdr = bytes([1, 1, 2, 0]) + struct.pack("<H", 0) + b"\x00\x00"
    pat = bytes([10, 2, 5, 0]) + struct.pack("<I", 100)
    for slot, (x, z) in enumerate(((0, 400), (300, 700), (-500, 200), (200, 2000))):
        pat += bytes([1 if slot == 1 else 0, 1, 0, 0]) + struct.pack("<hhhh", x, 0, z, 0)
    mons = b""
    for geo in (152, 151):
        m = bytearray(116)
        struct.pack_into("<H", m, 12, 100)
        struct.pack_into("<h", m, 30, geo)
        mons += bytes(m)
    (root / "scene" / "mes").mkdir(parents=True)
    (root / "scene" / "dbfile0000.raw16.bytes").write_bytes(hdr + pat + mons)
    (root / "scene" / "mes" / "us.mes").write_bytes(b"[STRT=1,1]Goblin[ENDN][STRT=1,1]Fang[ENDN]")
    toml = root / "battle.toml"
    toml.write_text('[battlemap]\nbbg = "BBG_B013"\nfbx = "BBG_B013.fbx"\nscene_id = 5000\nscene_name = "X"\n'
                    '\n[[scene.enemy]]\nslot = 0\npos = [0, 400]\n', encoding="utf-8")
    return toml


def snap_formation(ctx: _Ctx, state: str) -> None:
    """The Battle tab's formation view on the fixture fork: the Formation node, an enemy slot's node, and the
    Formation node after a drop (the moved slot's new row + the caption's notice). The floor plan is rendered
    into a private cache first, so nothing waits on a worker and nothing touches the developer's cache."""
    if state not in FORMATION_STATES:
        raise ValueError(f"unknown formation state {state!r} (know: {', '.join(FORMATION_STATES)})")
    import tempfile
    from ff9mapkit import provision
    from ff9mapkit.battle import formation
    saved, saved_env = provision.cache_dir, os.environ.get("FF9MAPKIT_NO_THUMBS")
    with tempfile.TemporaryDirectory(prefix="ff9snap-formation-") as tmp:
        root = Path(tmp)
        provision.cache_dir = lambda: root / "cache"
        os.environ["FF9MAPKIT_NO_THUMBS"] = "0"            # the plan is read from the cache: previews on
        try:
            toml = _formation_project(root)
            assert formation.build_map(toml, {}), "formation: the floor plan did not render -- snap void"
            win = _make_win(ctx)
            win.battle_cards.hold()                        # a miss (the enemy pictures) queues, never renders
            doc = win.battle
            win.tabs.setCurrentWidget(doc)
            assert doc.load(str(toml)), "formation: the fixture battle.toml did not load -- snap void"
            row = 2 if state == "slot" else 1
            doc.nodes.setCurrentRow(row)
            _settle(6)
            fm = doc._formation
            assert fm and fm["view"]._plan is not None, "formation: no view, or no floor plan on it -- snap void"
            if state == "moved":
                fm["view"].moved.emit(1, -900, 1100)
                _settle(4)
                fm = doc._formation
                fm["view"].set_selected(1)
            view = fm["view"]
            print(f"      view {view.width()}x{view.height()}  box {view.box()}  slots "
                  f"{[(s.slot, s.x, s.z, s.active) for s in view._slots]}")
            _grab(ctx, f"formation-{state}", doc)
            _grab(ctx, f"formation-{state}-view", view)
            doc._baseline, doc._touched = None, False      # the drop is unsaved: close without its prompt
            _close(win)
        finally:
            provision.cache_dir = saved
            os.environ["FF9MAPKIT_NO_THUMBS"] = saved_env if saved_env is not None else "1"


SOUND_STATES = ("guide", "nogame", "list", "playing", "naming", "places")


def _load_sounds_fixture():
    """The Sounds tab's catalog / audio / player doubles live in tests/test_workspace_sounds.py -- ONE
    owner (kit-authored ids and file names, zero game bytes), loaded by path because tests/ is not a
    package. Its env setdefaults land after the native QApplication already exists."""
    import importlib.util
    p = REPO / "ff9mapkit" / "tests" / "test_workspace_sounds.py"
    spec = importlib.util.spec_from_file_location("_sounds_fixture", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def snap_sounds(ctx: _Ctx, state: str) -> None:
    """The Sounds tab: its front door ('guide'), the no-install teach ('nogame'), the loaded browser
    with a music track selected ('list'), that track mid-play with its loop on ('playing'), the
    naming queue -- Unnamed only, an effect selected, a name half typed ('naming'), and a track named
    in more places than the where-used list has rows ('places': the list at its cap, whole rows and a
    scroll -- 'list' selects a one-place track, so the capped list was never on screen).

    The real Workspace builds the tab; the snap then swaps the tab's five seams for the test file's
    doubles and loads it on the inline lane, so no surface here reads an install, opens an audio device
    or writes a names file. Stable scratch paths (never mkdtemp): a path painted into the status line
    must not differ between runs."""
    if state not in SOUND_STATES:
        raise ValueError(f"unknown sounds state {state!r} (know: {', '.join(SOUND_STATES)})")
    win = _make_win(ctx)
    sd = win.sounds_doc
    win.tabs.setCurrentWidget(sd)
    if state == "guide":
        _grab(ctx, "sounds-guide", win)
        _close(win)
        return
    fx = _load_sounds_fixture()

    def _catalog(force):
        if state == "nogame":
            from ff9mapkit import config as _config
            raise _config.ConfigError("FF9 install not found")       # what production raises
        return fx.places_map() if state == "places" else fx.sample_map()

    players = fx.rewire(sd, ctx.out / "_sounds_fixture", catalog=_catalog)   # ONE owner for the swap
    sd.load()
    if state == "nogame":
        _grab(ctx, "sounds-nogame", win)
        _close(win)
        return
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QFrame, QScrollArea
    right = sd._browser_page.findChild(QScrollArea)
    if state in ("list", "playing"):
        sd.select("music", 9)
        if state == "playing":
            sd.loop_chk.setChecked(True)
            sd.play_btn.click()
            players[0].tick(31400)
        _grab(ctx, f"sounds-{state}", win)
        _grab(ctx, f"sounds-{state}-detail", right)
        _grab_strip(ctx, f"sounds-{state}-transport", sd.transport)
        # the squeeze numbers: a detail pane narrower than its content's floor grows an h-bar
        host = right.widget()
        floors = {c.title_label.text(): c.minimumSizeHint().width()
                  for c in host.findChildren(QFrame) if hasattr(c, "title_label")}
        print(f"      detail viewport {right.viewport().width()}px  content floor "
              f"{host.minimumSizeHint().width()}px  cards {floors}")
        use = next(c for c in host.findChildren(QFrame)
                   if hasattr(c, "title_label") and c.title_label.text() == "Use it in a mod")
        right.ensureWidgetVisible(use)                               # it sits below the fold at 850px
        _grab(ctx, f"sounds-{state}-use", use)
    elif state == "places":
        # the where-used list AT ITS CAP: more places than rows, so it must stand exactly _PLACE_ROWS
        # whole rows tall and scroll (GUI audit, batch 9)
        from ff9mapkit.workspace import soundsdoc as _soundsdoc
        sd.select("music", fx.PLACES_MUSIC)
        host = right.widget()
        card = next(c for c in host.findChildren(QFrame)
                    if hasattr(c, "title_label") and c.title_label.text() == "What it is, where it plays")
        right.ensureWidgetVisible(card)
        _settle(2)
        _grab(ctx, "sounds-places-card", card)
        lst = sd.places
        lst.scrollToTop()
        _settle()
        vp, row = lst.viewport().height(), lst.sizeHintForRow(0)
        whole = sum(1 for i in range(lst.count())
                    if lst.visualItemRect(lst.item(i)).bottom() < vp)
        print(f"      places {lst.count()}  cap {_soundsdoc._PLACE_ROWS}  row {row}px  viewport {vp}px "
              f"({vp / row:.2f} rows)  whole rows {whole}  list {lst.height()}px  frame {lst.frameWidth()}px")
        _grab_strip(ctx, "sounds-places-list", lst, factor=2)
    else:                                                            # naming
        sd.unnamed_only.setChecked(True)
        sd.select("sfx", 912)                                         # a Moogle's talk sound, unnamed
        sd.name_edit.setText("Castle bell, far off")
        sd.tags_edit.setText("bell, alexandria")
        _grab(ctx, "sounds-naming", win)
        _grab(ctx, "sounds-naming-detail", right)
        # the Name it card itself: its Name and Tags boxes must start on one edge (GUI audit, batch 8)
        host = right.widget()
        card = next(c for c in host.findChildren(QFrame)
                    if hasattr(c, "title_label") and c.title_label.text() == "Name it")
        right.ensureWidgetVisible(card)                              # below the fold at 850px
        _settle(2)
        _grab(ctx, "sounds-naming-card", card)
        print(f"      name box x={sd.name_edit.mapTo(card, QPoint(0, 0)).x()}  "
              f"tags box x={sd.tags_edit.mapTo(card, QPoint(0, 0)).x()}")
    sd.shutdown()
    _close(win)


SUMMON_STATES = ("guide", "nogame", "browse", "recolour", "selfcheck", "refused", "view")
#: reads the developer's OWN install, so it is never part of `all`: the PNG holds decoded stock art
SUMMON_LOCAL_STATES = ("real",)


def _load_summons_fixture():
    """The Summons tab's container / read doubles live in tests/test_workspace_summons.py -- ONE owner
    (a kit-authored synthetic container, zero game bytes), loaded by path. It imports its sibling test
    modules as ``tests.*``, so the kit dir goes on sys.path first."""
    import importlib.util
    kit = str(REPO / "ff9mapkit")
    if kit not in sys.path:
        sys.path.insert(0, kit)
    p = REPO / "ff9mapkit" / "tests" / "test_workspace_summons.py"
    spec = importlib.util.spec_from_file_location("_summons_fixture", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _grab_summon_cards(ctx: _Ctx, name: str, sd) -> None:
    """The detail pane's numbers (viewport against content floor, per card) and its working cards
    grabbed whole -- a knob row judged inside a window shot is the downscaled-review mistake."""
    from PySide6.QtWidgets import QFrame
    host = sd._scroll.widget()
    cards = {c.title_label.text(): c for c in host.findChildren(QFrame) if hasattr(c, "title_label")}
    floors = {t: c.minimumSizeHint().width() for t, c in cards.items()}
    print(f"      detail viewport {sd._scroll.viewport().width()}px  content floor "
          f"{host.minimumSizeHint().width()}px  cards {floors}")
    _grab(ctx, f"{name}-detail", host)                               # the whole detail, unscrolled
    for title, slug in (("Palettes and recolour", "palettes"), ("Spec and build", "spec"),
                        ("View in Blender", "view")):
        if title in cards and cards[title].isVisible():
            _grab(ctx, f"{name}-{slug}", cards[title])


def snap_summons(ctx: _Ctx, state: str) -> None:
    """The Summons tab: its front door with the summon list up ('guide'), the no-install teach
    ('nogame'), a loaded effect -- pages, palettes, camera shots ('browse'), a palette recoloured with
    its page redrawn and the spec saved ('recolour'), an edit that builds but FAILS the kit's
    self-check ('selfcheck': a wide hue turn on a noise palette inverts its light-to-dark order),
    the kit refusing a shared palette enabled with no acknowledgement ('refused'), and the View in
    Blender card mid-export and then exported ('view': its job runner is the test file's recording
    stand-in, so the click builds the real `summon-view make` argv and runs nothing).

    The real Workspace builds the tab; the snap then swaps its seams for the test file's doubles and
    reads on the inline lane, so no pinned surface reaches an install, opens a native dialog or stages
    anywhere but the snap's scratch folder. The pictures are a synthetic container's (kit-authored
    noise), served under Ramuh's id because the browser lists named effects.

    'real' is the one exception and is never part of `all`: it reads --summon-ef out of the developer's
    OWN install to judge the surface on real art, recolours its first palette, saves the spec to the
    scratch folder and PRINTS the sha256 the tab shows -- so `summon-reskin plan <that spec>` can be
    held to it. Its PNGs hold decoded stock art -- local only (the out dir is gitignored), never
    committable."""
    if state not in SUMMON_STATES + SUMMON_LOCAL_STATES:
        raise ValueError(f"unknown summons state {state!r} "
                         f"(know: {', '.join(SUMMON_STATES + SUMMON_LOCAL_STATES)})")
    win = _make_win(ctx)
    sd = win.summons_doc
    win.tabs.setCurrentWidget(sd)
    _settle()
    if state == "guide":
        _grab(ctx, "summons-guide", win)
        _close(win)
        return
    scratch = ctx.out / ("_summons_real" if state == "real" else "_summons_fixture")
    if scratch.exists():
        shutil.rmtree(scratch, ignore_errors=True)                   # a prior run's spec must not leak in
    scratch.mkdir(parents=True, exist_ok=True)
    effect = ctx.summon_ef
    if state == "real":
        sd._sync = True                                              # the real read, on the inline lane
        sd._ask_save_path = lambda suggested: str(scratch / Path(suggested).name)
    else:
        fx = _load_summons_fixture()
        read = fx.sample_read()
        if state == "nogame":
            from ff9mapkit import config as _config
            read.fail = _config.ConfigError("FF9 install not found")  # what production raises
        fx.rewire(sd, scratch, read=read)
        effect = fx.RAMUH
    sd.select(effect)
    _settle()
    if state == "nogame":
        _grab(ctx, "summons-nogame", win)
        _close(win)
        return
    ld = sd.loaded()
    if state == "real":
        _grab(ctx, "summons-real", win)
        _grab_summon_cards(ctx, "summons-real", sd)
    if state in ("recolour", "selfcheck", "real") and ld.palettes:
        sd.pal_list.setCurrentRow(0)
        if state == "recolour":                                       # a uniform darken: passes every gate
            sd.val_spin.setValue(0.7)
            sd.sat_spin.setValue(0.85)
        else:
            sd.hue_spin.setValue(110.0)
            sd.sat_spin.setValue(0.9)
        _settle()
        path = sd.save_spec()
        res = sd.result()
        print(f"      tab sha256 {res.sha_out}  ok={res.ok}  changed={res.changed}  spec {path}")
        sd._scroll.ensureWidgetVisible(sd.editor)
        _settle()
        name = "summons-real-recolour" if state == "real" else f"summons-{state}"
        _grab(ctx, name, win)
        _grab_summon_cards(ctx, name, sd)
    elif state == "refused":
        shared = next(i for i, p in enumerate(ld.palettes) if p.shared)
        sd.pal_list.setCurrentRow(shared)
        sd.hue_spin.setValue(60.0)
        sd.row_enabled.setChecked(True)                               # no acknowledgement: the kit refuses
        _settle()
        sd._scroll.ensureWidgetVisible(sd.build_note)
        _settle()
        _grab(ctx, "summons-refused", win)
        _grab_summon_cards(ctx, "summons-refused", sd)
    elif state == "browse":
        _grab(ctx, "summons-browse", win)
        _grab_summon_cards(ctx, "summons-browse", sd)
    elif state == "view":
        # rewire swapped the SHELL's runner for the recording stand-in: the click builds the real
        # argv and starts nothing (the real CLI would reach the install and the plugin, for a minute)
        sd.view_btn.click()                                           # mid-export: the card busy
        print(f"      view argv {sd._run.jobs[-1][0][3:] if sd._run.jobs else '(not started)'}")
        sd._scroll.ensureWidgetVisible(sd.view_box)
        _settle()
        _grab(ctx, "summons-view", win)
        _grab_summon_cards(ctx, "summons-view", sd)
        if sd._run.jobs:
            sd._run.finish(0)                                         # ...and exported
            _settle()
            sd._scroll.ensureWidgetVisible(sd.view_status)
            _settle()
            _grab(ctx, "summons-view-done", win)
            _grab_summon_cards(ctx, "summons-view-done", sd)
    _close(win)


def snap_drift(ctx: _Ctx, state: str) -> None:
    """The drift chip + the change list: "am I looking at what the game is running?"

    The deploy is driven through the real hooks (_capture_deploy_snapshot / _commit_deploy_snapshot) rather
    than by hand-writing a snapshot file, so the snap exercises the shipped path. FF9MAPKIT_DATA already
    points at this run's scratch dir, so no real cache is touched.
    """
    if state not in DRIFT_STATES:
        raise ValueError(f"unknown drift state {state!r} (know: {', '.join(DRIFT_STATES)})")
    # _no_static_modals wraps the WHOLE surface: the 'ahead' states end with unsaved edits on purpose, and
    # win.close() then fires the unsaved-changes prompt -- a static QMessageBox, i.e. a hard hang.
    with _pin_snapshot_dir(state), _no_modals():
        _snap_drift_body(ctx, state)


def _snap_drift_body(ctx: _Ctx, state: str) -> None:
    win, _proj = _drift_project(ctx, "campaign" if state == "campaign" else "field")
    if state != "none":                                  # 'none' = never deployed -> the chip must be absent
        win._capture_deploy_snapshot()
        win._deployed_field_id = 4004
        win._commit_deploy_snapshot()
        _settle(4)
    if state in ("ahead", "campaign"):
        doc = win._docs[sorted(win._docs)[0]]
        doc.data.setdefault("camera", {})["pitch"] = 45.0
        doc.data.setdefault("field", {})["title"] = "A Colder Glade"
        npcs = doc.data.get("npc") or []
        if npcs:
            npcs[0]["dialogue"] = "It is colder now than it was."
        win._refresh_drift_chip()
        _settle(4)
    win._refresh_drift_chip()
    _settle(4)
    _grab(ctx, f"drift-{state}", win)
    _grab_strip(ctx, f"drift-{state}-statusbar", win.statusBar())
    with _grab_next_dialog(ctx, f"drift-{state}-dialog"):
        win._open_drift()
    _close(win)


A11Y_STATES = ("crumb", "version", "flags", "nav", "headings", "boxes")


def _focus(win, w) -> bool:
    """Put the keyboard on ``w`` the way Tab does (the window activated first, or :focus never matches),
    and say whether it took -- a focus snap whose widget never had focus photographs the REST state."""
    from PySide6.QtCore import Qt as _Qt
    win.activateWindow()
    w.setFocus(_Qt.FocusReason.TabFocusReason)
    _settle(4)
    print(f"      focus on {type(w).__name__}#{w.objectName() or '-'} {w.accessibleName()!r}: {w.hasFocus()}")
    return w.hasFocus()


def snap_a11y(ctx: _Ctx, state: str) -> None:
    """Batch 7's keyboard and reader surfaces, each in the state its fix is about (GUI audit, style_a11y).

    'crumb':   a campaign copy with a field's row selected, the first breadcrumb ANCESTOR focused (its ring
               was out-ranked by a widget sheet); grabs the crumb row at 3x, then the window.
    'version': the status bar's version chip focused (it was a mouse-only label), then lit by an update.
    'flags':   the shared-flags editor (a QTableWidget well), the table focused, through the real opener.
    'nav':     the Editor tab with nothing open: the navigator's teach line and glyph at the dial; PRINTS the
               teach line's measure against the pane (240 px at 100%, scaled with the text; its floor is not).
    'headings': the Battle tab's node list with its section headers (widgets.list_heading): a header is in
               the text ink, not the muted ink of a greyed choice; grabs the list at 2x.
    'boxes':   a card of unchecked boxes and radios -- resting, disabled (a weaker ring, never gone) and
               keyboard-focused (the focus ring clears 3.0 on the card and on the box's own field) -- and a
               ticked box and a picked radio; 3x. PRINTS the box size: it grows with the text dial (batch 8).
    """
    from PySide6.QtWidgets import QPushButton, QTableWidget
    if state not in A11Y_STATES:
        raise ValueError(f"unknown a11y state {state!r} (know: {', '.join(A11Y_STATES)})")
    with _pin_setup_state(game=True, templates=True), _no_modals():
        if state == "crumb":
            win, _proj = _drift_project(ctx, "campaign")
            win.tabs.setCurrentWidget(win.editor_page)
            member = next(iter(win._member_items), None)
            if member:
                win._select_member(member)
                win._goto_tree_section(member, "music")
                win._select_object(member, "music")
            _settle(8)
            links = [b for b in win.crumb.findChildren(QPushButton)
                     if b.objectName() == "crumbLink" and b.isVisible()]
            print(f"      trail: {[c.label for c in win.crumb._crumbs]}  links {[b.text() for b in links]}")
            assert links, "no breadcrumb ancestor on screen -- snap void"
            assert _focus(win, links[0]), "the crumb never took focus -- snap void"
            _grab_strip(ctx, "a11y-crumb", win.crumb.parentWidget())
            _grab(ctx, "a11y-crumb-window", win)
            _close(win)
        elif state == "version":
            win = _make_win(ctx)
            chip, sb = win.version_label, win.statusBar()

            def _chips(name):                            # the status bar's right end (the chips), at 4x
                from PySide6.QtCore import QRect
                _settle()
                x0 = max(0, win.mode_chip.x() - 12)
                img = sb.grab(QRect(x0, 0, sb.width() - x0, sb.height())).toImage()
                big = img.scaled(img.width() * 4, img.height() * 4, Qt.AspectRatioMode.IgnoreAspectRatio,
                                 Qt.TransformationMode.FastTransformation)
                path = ctx.png(name)
                big.save(str(path))
                print(f"  {path}\n      chips {img.width()}x{img.height()} at 4x")
                ctx.saved.append(path)

            assert _focus(win, chip), "the version chip never took focus -- snap void"
            _chips("a11y-version")
            win._on_update_result({"current": "0", "latest": "9.9.9", "ok": True, "newer": True}, manual=False)
            _settle(4)
            print(f"      lit: {ascii(chip.text())} named {ascii(chip.accessibleName())}")   # a cp1252 console
            chip.clearFocus()
            _chips("a11y-version-update")
            _close(win)
        elif state == "flags":
            win = _make_win(ctx)

            def _focus_table(dlg):
                tbl = dlg.findChild(QTableWidget)
                tbl.selectRow(0)
                _focus(dlg, tbl)

            with _grab_next_dialog(ctx, "a11y-flags", prepare=_focus_table) as g:
                win._edit_shared_flags("Campaign flags", [{"name": "bridge_open", "index": 8712},
                                                          {"name": "met_the_ferryman", "index": 8713}])
            assert g.count == 1, "the shared-flags editor never opened -- snap void"
            _close(win)
        elif state == "headings":
            win = _make_win(ctx)
            doc = win.battle
            doc.data = {"scene": {"ai_phase": [{"entry": 3}],
                                  "ai_patch": [{"at": 12, "old": 1, "new": 2}]}}
            doc.left.setVisible(True)
            doc._rebuild_nodes()
            win.tabs.setCurrentWidget(doc)
            _settle(6)
            heads = [doc.nodes.item(i).text() for i, n in enumerate(doc._nodes) if n == (None, None)]
            print(f"      headers {[ascii(h) for h in heads]}  list marked headings="
                  f"{doc.nodes.property('headings')}")
            assert heads, "no section header in the node list -- snap void"
            _grab_strip(ctx, "a11y-headings", doc.nodes, factor=2)
            _close(win)
        elif state == "boxes":
            from PySide6.QtWidgets import QCheckBox, QRadioButton, QVBoxLayout, QWidget
            win = _make_win(ctx)
            host = QWidget()                             # its own window (a status-bar child never takes
            host.setStyleSheet(win.styleSheet())         # focus), wearing the Workspace's own sheet
            _hide_flag(host)
            outer = QVBoxLayout(host)
            card = S.widgets.card()                      # a surface_2 card: the tightest ground a box sits on
            outer.addWidget(card)
            lay = QVBoxLayout(card)
            on, radio = QCheckBox("Unticked option"), QRadioButton("Unpicked choice")
            off_c, off_r = QCheckBox("Disabled option"), QRadioButton("Disabled choice")
            off_c.setEnabled(False)
            off_r.setEnabled(False)
            ticked, picked = QCheckBox("Ticked option"), QRadioButton("Picked choice")   # the tick and the
            ticked.setChecked(True)                      # dot grow with the box (batch 8, Y2)
            picked.setChecked(True)
            for b in (on, radio, off_c, off_r, ticked, picked):
                lay.addWidget(b)
            host.show()
            _settle(4)
            on.clearFocus()
            from PySide6.QtWidgets import QStyle, QStyleOptionButton
            opt = QStyleOptionButton()
            on.initStyleOption(opt)
            ind = on.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, opt, on)
            print(f"      box {ind.width()}x{ind.height()} px  row {on.height()} px  text column "
                  f"{S.widgets.option_indent(on)} px")
            _grab_strip(ctx, "a11y-boxes", card)
            assert _focus(host, on), "the checkbox never took focus -- snap void"
            _grab_strip(ctx, "a11y-boxes-focus", card)
            host.close()
            _close(win)
        else:                                            # nav
            win = _make_win(ctx)
            win.tabs.setCurrentWidget(win.editor_page)
            _settle(8)
            t = next(w for w in win._nav_empty.findChildren(S.widgets.Prose))
            print(f"      teach line: max {t.maximumWidth()} min {t.minimumWidth()} shown {t.width()} "
                  f"font {t.font().pixelSize()}px  navigator shown {win._nav_stack.width()} "
                  f"floor {win._nav_stack.minimumSizeHint().width()}  window floor {win.minimumSizeHint().width()}")
            _grab(ctx, "a11y-nav", win)
            _close(win)


DEPLOYED_STATES = ("paired", "orphaned")


class _pin_deployed_ledger:
    """Pin the Build tab's 'Deployed here' ledger to a scratch install + a scratch revert cache.

    Both halves are pinned NARROWLY (``config.find_game_path`` + ``builddoc.jobs.scroll_out_dir``) so the
    snap never reads the developer's install, and never their tools/scroll_out -- which is now ONE dir
    shared by every concurrent worktree, so an unpinned ledger would photograph whatever another session
    had deployed and differ on every run.
    """

    def __init__(self, state: str):
        self.state = state
        self.root = _SCRATCH / "deployed" / state
        self.scroll = self.root / "scroll_out"

    def __enter__(self):
        from ff9mapkit import config as _cfg
        from ff9mapkit.workspace import builddoc as _bd
        shutil.rmtree(self.root, ignore_errors=True)
        mod = self.root / "game" / "FF9CustomMap"
        mod.mkdir(parents=True)
        (mod / "DictionaryPatch.txt").write_text(
            "FieldScene 4003 11 0 TESTROOM extra\n"
            "FieldScene 4100 11 0 BOLETTA extra\n"
            "FieldScene 30210 11 0 TEST30210 extra\n", encoding="utf-8")
        self.scroll.mkdir(parents=True)
        if self.state == "paired":      # what the main repo's shared scroll_out really holds after a session
            for f in ("revert_deploy_4003.py", "revert_deploy_4100.py",
                      "revert_campaign.py", "revert_newgame_from_stock.py"):
                (self.scroll / f).write_text("# undo\n", encoding="utf-8")
        self._cfg, self._bd = _cfg, _bd
        self._orig = (_cfg.find_game_path, _bd.jobs.scroll_out_dir)
        _cfg.find_game_path = lambda *_a, **_k: self.root / "game"
        _bd.jobs.scroll_out_dir = lambda _repo: self.scroll
        return self

    def __exit__(self, *exc):
        self._cfg.find_game_path, self._bd.jobs.scroll_out_dir = self._orig
        return False


def snap_deployed(ctx: _Ctx, state: str) -> None:
    """The 'Deployed here' ledger -- the inventory of what is in the game and what can still be undone.

    'paired' = each registered id sitting next to the undo script its deploy wrote (the ledger doing its
    job). 'orphaned' = the same registrations with an EMPTY revert cache: every row read-only, Revert
    disabled. That second state is exactly what a Workspace launched from an agent worktree used to show
    for ALL of them, because the deploy scripts write their undo into the MAIN repo while the tab looked
    in the worktree's own (empty) tools/scroll_out.
    """
    if state not in DEPLOYED_STATES:
        raise ValueError(f"unknown deployed state {state!r} (know: {', '.join(DEPLOYED_STATES)})")
    with _pin_deployed_ledger(state), _no_modals():
        win, _proj = _drift_project(ctx, "field")
        doc = win.build_deploy
        # ON its tab: a hidden tab's layout is stale, so a grab there photographs a box the user never sees
        # (measured: the ledger's buttons printed over its rows once the list stood at whole rows)
        win.tabs.setCurrentWidget(doc)
        doc._refresh_deployed()
        _settle(4)
        _grab(ctx, f"deployed-{state}", doc.deployed_box)
        _close(win)


SCRIPT_STATES = ("tree", "panel")


def _load_script_demo():
    """The synthetic verbatim demo field's builder lives in tests/test_workspace_script_tree.py -- ONE
    owner for the fixture bytes (kit-authored raw instructions, zero Square-Enix bytes), loaded by path
    because tests/ is not a package. Import side effects are benign here: the module's env setdefaults
    land after the native QApplication already exists."""
    import importlib.util
    p = REPO / "ff9mapkit" / "tests" / "test_workspace_script_tree.py"
    spec = importlib.util.spec_from_file_location("_script_demo_fixture", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def snap_script(ctx: _Ctx, state: str) -> None:
    """The verbatim 'Script (verbatim .eb)' presentation over the kit-authored demo field: the tree
    expanded to its routines with the NPC talk handler selected ('tree' -- the Inspector shows the
    friendly transcript), or that routine's in-place edit panel ('panel')."""
    if state not in SCRIPT_STATES:
        raise ValueError(f"unknown script state {state!r} (know: {', '.join(SCRIPT_STATES)})")
    demo = _load_script_demo()
    root = _SCRATCH / "script_demo"                    # stable path -- mkdtemp breaks pixel-diffing
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    proj = demo.make_demo_campaign(root)
    win = _make_win(ctx)
    assert win.open_campaign(proj), "the demo campaign must open"
    win.tree.expandItem(win.tree.topLevelItem(0))
    vitem = win.tree.topLevelItem(0).child(0)
    win.tree.expandItem(vitem)
    _settle(4)
    grp = next(vitem.child(i) for i in range(vitem.childCount())
               if win._payload(vitem.child(i))[0] == "logic_root")
    win.tree.expandItem(grp)
    _settle(4)
    for i in range(grp.childCount()):
        win.tree.expandItem(grp.child(i))
    _settle(4)
    tgt = None                                         # the NPC talk handler -> the Inspector transcript
    for i in range(grp.childCount()):
        for j in range(grp.child(i).childCount()):
            if win._payload(grp.child(i).child(j))[2] == "logic_n:2:3":
                tgt = grp.child(i).child(j)
    assert tgt is not None, "the demo field's talk handler row must exist"
    win.tree.setCurrentItem(tgt)
    _settle(6)
    if state == "panel":
        win._open_editor("GLADE", "logic_node", "logic_n:2:3")
        win.tabs.setCurrentWidget(win.editor_page)      # the Editor sub-tab (a campaign open lands on Map)
        _settle(6)
    _grab(ctx, f"script-{state}", win)
    _grab(ctx, f"script-{state}-tree", win.tree)
    _close(win)


BEHAVIOR_STATES = ("guide", "bare", "wizard", "branchwiz", "doc", "compiled", "edit",
                   "stage", "sweep", "siege", "sim", "clash", "protected", "empty", "emptied")

_SHOWCASE = REPO / "ff9mapkit" / "examples" / "SHOWCASE" / "showcase.field.toml"   # a bundled example (read only)


def _snap_protected(ctx: _Ctx, win, tab, name) -> None:
    """``<tab>:protected`` -- the read-only banner over a field Save will not write (GUI audit b6). The
    REAL bundled SHOWCASE example, so the real ``protected_reason`` speaks; it is only READ here."""
    assert win.open_field(_SHOWCASE), "the bundled SHOWCASE example must open"
    win.tabs.setCurrentWidget(tab)
    _settle(6)
    _grab(ctx, name, win)
    _grab(ctx, f"{name}-pane", tab)
    _close(win)


def _hold_clash(canvas, hid, at, focus):
    """Hold the handle ``hid`` mid-drag at world ``at`` and zoom onto world ``focus`` -- the drag guide is
    the subject: the dragged row's ring at its own reach, and the ring of the row it now jams with, both in
    the warning ink. Asserts the clash is real, so the figure cannot quietly show a clear ring."""
    from PySide6.QtCore import QPointF
    i = next(k for k, r in enumerate(canvas._move_items) if r["handle"]["id"] == hid)
    assert canvas._begin_drag(("handle", i)), hid
    canvas.scale(3.0, 3.0)
    canvas.centerOn(QPointF(*canvas._pt(*focus)))
    canvas._drag_world(*at)
    rings = canvas.guide_rings()
    assert len(rings) >= 2 and all(r[3] for r in rings), rings
    print(f"  guide: {[(round(x), round(z), r) for x, z, r, _hot in rings]}; chip {canvas._coords.text()!r}")

TRACE_STATES = ("bare", "traced", "contacts", "regions", "horizon", "keys", "warned", "unsaved",
                "reopened")


def snap_trace(ctx: _Ctx, state: str) -> None:
    """The Trace tab (click-authoring Rungs 1+2+4): the empty on-ramp ('bare' — the teach caption
    + the bare canvas frame; at the default pitch the horizon sits just ABOVE the frame, so only
    its top-edge mark shows), the synthetic proof room loaded with a traced floor polygon and its
    +48u outset ring ('traced'), that room with the PILLAR marked as a foreground cut-out at its
    in-game-proven contact (230,320) -> z 1073 ('contacts' — the strip + the anchored marker), the
    Regions tool with a drawn gateway + a law-warned event zone ('regions'), the traced room at
    pitch 12, where the dashed horizon line and its label lie INSIDE the frame and the back
    vertices fall above it ('horizon'), or the traced room reached from the keyboard: the canvas
    focused by Tab, its pill naming the keys and the crosshair aimed by the arrows ('keys'), or the
    traced room holding problems the status COMPOSES into one warning line -- a cut-out contact
    whose PNG was never attached, a door drawn with no target, and a pitch that puts the back
    vertices above the horizon ('warned': the status's and the Inspector's state marks, the
    no-emoji pass), or the traced room as a project whose last Generate could not save its session
    record ('unsaved': the status AND the Inspector's stamp line both say it as an ERROR, one fact
    with one mark), or a generated project reopened from its record after the source photo went
    and with a pitch the slider cannot hold ('reopened': the leads start as sentences where a
    glyph used to stand -- "The source photo ... (art/base.png). Pitch 52 is outside ..."). The
    photo + polygon come from test_imagefield's _paint_room — ONE owner for the fixture art
    (kit-painted, zero Square-Enix bytes)."""
    if state not in TRACE_STATES:
        raise ValueError(f"unknown trace state {state!r} (know: {', '.join(TRACE_STATES)})")
    win = _make_win(ctx)
    win.tabs.setCurrentWidget(win.trace_doc)
    _settle(4)
    if state in ("traced", "contacts", "regions", "horizon", "keys", "warned", "unsaved",
                 "reopened"):
        import importlib.util
        p = REPO / "ff9mapkit" / "tests" / "test_imagefield.py"
        spec = importlib.util.spec_from_file_location("_trace_fixture", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        root = _SCRATCH / "trace_demo"                 # stable path -- mkdtemp breaks pixel-diffing
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True, exist_ok=True)
        photo, floor = mod._paint_room(root)
        win.trace_doc.load_image(photo)
        win.trace_doc.canvas._commit_floor([(float(x), float(y)) for x, y in floor])
        _settle(6)
    if state == "contacts":
        from PIL import Image
        cut = _SCRATCH / "trace_demo" / "pillar_snip.png"
        im = Image.new("RGBA", (40, 180), (68, 60, 82, 255))   # a kit-painted object SNIP: the
        im.save(cut)                                           # positionable-cut-out idiom
        td = win.trace_doc
        td._ask_cutout = lambda: str(cut)                    # the attach dialog, answered
        td.fg_btn.setChecked(True)
        td._on_contact(230.0, 320.0)                         # the proven pillar contact -> z 1073
        _settle(6)
    if state == "regions":
        from ff9mapkit import imagefield as _if
        td = win.trace_doc
        td.tools.set_current("regions")                      # the rung-4 tool, on the photo lane
        cam = td.canvas.camera()
        td.gw_to.setValue(4005)
        td._on_region_drawn([_if.click_to_world(cam, p) for p in
                             [(40.0, 400.0), (150.0, 400.0), (150.0, 430.0), (40.0, 430.0)]])
        td.rkind_btns["event"].setChecked(True)
        td.ev_msg.setText("It creaks underfoot.")
        td._on_region_drawn([_if.click_to_world(cam, p) for p in   # a bowtie: the spill wash
                             [(220.0, 380.0), (330.0, 380.0), (220.0, 430.0), (330.0, 430.0)]])
        _settle(6)
    if state == "horizon":
        win.trace_doc.pitch.setValue(12)               # through the slider, as the author does
        _settle(6)
    if state == "warned":
        from ff9mapkit import imagefield as _if
        td = win.trace_doc
        td._ask_cutout = lambda: None                        # the picker, cancelled: the PNG is owed
        td.fg_btn.setChecked(True)
        td._on_contact(230.0, 320.0)
        td.tools.set_current("regions")
        td.gw_to.setValue(0)                                 # a door with no target field
        cam = td.canvas.camera()
        td._on_region_drawn([_if.click_to_world(cam, p) for p in
                             [(40.0, 400.0), (150.0, 400.0), (150.0, 430.0), (40.0, 430.0)]])
        td.tools.set_current("floor")
        td.pitch.setValue(10)                                # the back vertices above the horizon:
        _settle(6)                                           # the status composes its warning line
        print(f"      status [{td.status.property('state')}]: {td.status.text()!a}")   # (!a: a console
        #                                                    that cannot print the arrow must not fail the snap)
    if state == "unsaved":
        td = win.trace_doc
        td._project = {"out": str(_SCRATCH / "trace_demo" / "proj"), "name": "HALL", "fid": "30779"}
        td._record_error = ("Could not write the session record photo.trace.json (Access is "
                            "denied) — the next Generate tries again")
        td._stamped = False                                  # what on_generate leaves when the write fails
        td._refresh()
        _settle(6)
        for lab in (td.status, td.ins_stamp):
            print(f"      {lab is td.status and 'status' or 'stamp'} [{lab.property('state')}]: "
                  f"{lab.text()!a}")
    if state == "reopened":
        from ff9mapkit import imagefield as _if
        root = _SCRATCH / "trace_demo"
        photo = root / "room.png"                            # _paint_room's own
        floor = [tuple(p) for p in win.trace_doc._floor]
        man = _if.build_image_field(photo, floor, root / "proj", name="HALL", field_id=30779,
                                    pitch=52, force=True)    # a pitch the 6-48 slider cannot hold
        side = Path(man["toml"]).parent / "room.trace.json"
        side.write_text(json.dumps({"image": str(root / "moved" / "room.png"), "pitch": 52,
                                    "floor": [list(p) for p in floor], "name": "HALL",
                                    "id": "30779"}), encoding="utf-8")   # the photo went
        with _no_modals():
            win.trace_doc.load_trace(side)
        _settle(6)
        td = win.trace_doc
        print(f"      status [{td.status.property('state')}]: {td.status.text()!a}")
    if state == "keys":
        from PySide6.QtCore import Qt as _Qt
        from PySide6.QtTest import QTest
        cv = win.trace_doc.canvas
        win.activateWindow()
        cv.setFocus(_Qt.FocusReason.TabFocusReason)
        _settle(4)
        for key, n in ((_Qt.Key.Key_Down, 7), (_Qt.Key.Key_Left, 9)):   # aimed by the arrows alone
            for _ in range(n):
                QTest.keyClick(cv, key)
        _settle(6)
    _grab(ctx, f"trace-{state}", win)
    _grab(ctx, f"trace-{state}-canvas", win.trace_doc.canvas)   # the SUBJECT, not just the window
    with _no_modals():                                 # a traced, un-generated session now asks
        _close(win)                                    # before the window closes (finding T25)


PLACE_STATES = ("fork", "regions", "multicam", "surface", "noart")


def snap_place(ctx: _Ctx, state: str) -> None:
    """The Editor room's PLACE and REGIONS tools (click-authoring Rung 3c/4 -- the Place tab, until it
    retired into the Editor's room, direction B rung 2; its empty and refused states are the room's own
    now: room:refused, and no field = no room): a fork member with
    a loaded surface + placed content ('fork' — kit-painted stand-in art + a synthetic flat quad,
    so the snap needs no install; the REAL donor surface arrives through the user's own Load;
    one NPC, Bram, is placed in the field's Blender scene.toml, so its marker is the greyed,
    LOCKED one Place refuses to move), a bundled example refusing placement outright
    ('refused'), the Regions tool with all three zone-law renders on the art ('regions' — a
    gateway's walk-out edge, a TREADQUAD overlap warn, and a non-convex quad's over-trigger spill
    wash), or that fork as a two-camera room placed under its SECOND camera ('multicam' — the
    Camera chooser shown, the floor and markers seen from a steeper angle; the stand-in art is
    camera 0's photo, so under camera 1 the footprint does not sit on it -- a real multi-camera
    room brings each camera's own art), or the Regions tool's Surface kind on a NOVEL room whose
    floor is a 4x4 grid of quads ('surface' -- an alternate-footstep zone drawn ON grid lines, so
    exactly its 8 triangles fill in; a door strip drawn across them, so it fills the triangles
    whose centre it holds and warns that it cuts through the rest; a gateway beside both for
    contrast), or the 'fork' room loaded WITHOUT its art ('noart' -- the read found none: the bare
    walkmesh, and the room's resting line saying so and why, batch 8 / audit :212)."""
    if state not in PLACE_STATES:
        raise ValueError(f"unknown place state {state!r} (know: {', '.join(PLACE_STATES)})")
    # 'fork' deliberately ends with an UNSAVED placed prop, so win.close() would fire the
    # unsaved-changes QMessageBox -- the drift surfaces' silent native hang. Same cure.
    with _no_modals():
        _snap_place_body(ctx, state)


def _snap_place_body(ctx: _Ctx, state: str) -> None:
    win = _make_win(ctx)
    if state in ("fork", "regions", "multicam", "surface", "noart"):
        import importlib.util
        from ff9mapkit import imagefield as _if
        from ff9mapkit.scene import guide as _guide
        p = REPO / "ff9mapkit" / "tests" / "test_imagefield.py"
        spec = importlib.util.spec_from_file_location("_place_fixture", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        root = _SCRATCH / "place_demo"                 # stable path -- mkdtemp breaks pixel-diffing
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True, exist_ok=True)
        photo, floor = mod._paint_room(root)
        # The floor IS the painted floor (P28): its canvas outline un-projected through the camera
        # the room is painted for (Trace's default rig), so every marker and zone below is placed
        # by canvas pixel and lands on the art where a reviewer can judge it.
        cam = _guide.make_camera(_if.DEFAULT_PITCH, _if.DEFAULT_DISTANCE, fov_x_deg=_if.DEFAULT_FOV)

        def w(cx, cy):
            return _if.click_to_world(cam, (float(cx), float(cy)))

        a, b, c, d = ((x, 0.0, z) for x, z in (w(*pt) for pt in floor))
        mx, mz = w(110, 340)                           # Mira, on the floor left of the pillar
        pf = root / "PLACEDEMO.field.toml"
        if state == "surface":                         # NOVEL (no donor): a surface marks the walkmesh
            pf.write_text('[field]\nid = 4702\nname = "PLACEDEMO"\narea = 11\n\n'   # this field builds
                          '[player]\nfootstep_alt = 907\n', encoding="utf-8")
        else:
            pf.write_text('[field]\nid = 4702\nname = "PLACEDEMO"\narea = 11\nsource_field = 351\n\n'
                          '[[npc]]\nname = "Mira"\npreset = "vivi"\ndialogue = "..."\n'
                          f'pos = [{round(mx)}, {round(mz)}]\n', encoding="utf-8")
        if state == "fork":                            # an NPC Blender placed: Place shows it, greyed,
            bx, bz = w(200, 410)                       # and refuses to move it (a locked marker)
            (root / "PLACEDEMO.scene.toml").write_text(
                f'[[npc]]\nname = "Bram"\npos = [{round(bx)}, {round(bz)}]\n', encoding="utf-8")
        assert win.open_field(pf), "the demo fork must open"
        win.tabs.setCurrentWidget(win.editor_page)
        win._sync_editor_room()                        # the room is fed the field the Editor shows
        pd = win.editor_room
        # the rung-7d bundle key shape: (source tuple, cam) — the doc's _bundle() lookups miss
        # an old-style bare-donor key silently (markers/regions would never paint here)
        n_cams = 2 if state == "multicam" else 1
        cams = [cam, _guide.make_camera(_if.DEFAULT_PITCH + 12, _if.DEFAULT_DISTANCE,
                                        fov_x_deg=_if.DEFAULT_FOV)][:n_cams]
        src = pd._source if state == "surface" else ("real", 351)   # (the doc's own spelling)
        tris = [(a, b, c), (a, c, d)]
        if state == "surface":                         # the floor as a 4x4 grid of quads: a zone
            def g(i, j):                               # picks triangles, so it needs some to pick
                u, v = i / 4, j / 4
                return tuple(a[k] * (1 - u) * (1 - v) + b[k] * u * (1 - v) + c[k] * u * v
                             + d[k] * (1 - u) * v for k in range(3))
            tris = [t for i in range(4) for j in range(4)
                    for t in ((g(i, j), g(i + 1, j), g(i + 1, j + 1)),
                              (g(i, j), g(i + 1, j + 1), g(i, j + 1)))]
        for ci, cm in enumerate(cams):
            pd._bundles[(src, ci)] = {
                "donor": None if state == "surface" else 351, "source": src, "cam_index": ci,
                "n_cams": n_cams, "cam": cm, "png": None if state == "noart" else str(photo),
                "tris": tris, "floors": [0] * len(tris), "floor_names": None}
            if state == "noart":                       # the read found no art: the reason rides along,
                from ff9mapkit.workspace import placedoc as _pdoc   # in build_surface's own words
                pd._bundles[(src, ci)].update(
                    art_note=_pdoc.donor_art_note(351, ci, n_cams), art_state="warn")
        ci = n_cams - 1                                # multicam: placed under camera 1, chosen
        pd._cam_pick[src] = ci                         # through the doc's own pick
        pd._apply_bundle(pd._bundles[(src, ci)], refit=True)
        if state == "surface":
            pd.tools.set_current("regions")
            pd._ask_field_id = lambda cur: None
            pd.gw_to.setValue(4005)

            def zone(*px):
                return [w(*pt) for pt in px]
            pd._on_region_drawn(zone((30, 430), (150, 430), (160, 395), (45, 395)))   # a gateway
            pd.rkind_btns["surface"].setChecked(True)
            assert pd.rkind_btns["surface"].isEnabled(), "a novel room must take surfaces"
            pd._on_region_drawn([(x, z) for x, _y, z in (g(1, 1), g(3, 1), g(3, 3), g(1, 3))])
            pd.sf_marks.setCurrentIndex(pd.sf_marks.findData("blocks=player"))
            pd._on_region_drawn([(x, z) for x, _y, z in       # the front-right strip, off the grid
                                 (g(2.2, 3.1), g(4, 3.1), g(4, 4), g(2.2, 4))])   # lines: it cuts
            n = [len(r["picked"]) for r in pd._region_rows_cache if r["kind"] == "surface"]
            assert n == [8, 4], f"surface picks {n} -- snap void"
        elif state == "regions":
            pd.tools.set_current("regions")            # the rung-4 tool, through its own strip
            pd._ask_message = lambda cur: None         # a drawn event asks for its words (P27):
            pd._ask_field_id = lambda cur: None        # Cancel, so the placeholder warns on the art
            pd.gw_to.setValue(4005)

            def zone(*px):
                return [w(*pt) for pt in px]
            pd._on_region_drawn(zone((30, 430), (150, 430),     # a CLEAN convex gateway at the
                                     (160, 395), (45, 395)))    # near edge: edge + chevron
            pd._on_region_drawn(zone((250, 330), (320, 330),    # overlaps the event below ->
                                     (330, 370), (255, 370)))   # the TREADQUAD warn pair
            pd.rkind_btns["event"].setChecked(True)
            pd._on_region_drawn(zone((225, 355), (300, 355),
                                     (305, 400), (225, 400)))
            pd._on_region_drawn(zone((180, 250), (200, 200),    # a notch-in-hull dart (corner 0
                                     (200, 270), (130, 270)))   # inside) -> the over-trigger wash
        elif state == "noart":                         # batch 8 (audit :212): the room's resting line
            pd.tools.set_current("place")              # says it has no art, and why
            assert pd.status.text().startswith("No art shown:"), \
                "place:noart: the room says nothing -- snap void"
        else:
            pd.tools.set_current("place")              # the Place tool, as the field card arms it
            pd.mode_btns["prop"].setChecked(True)      # place a prop through the REAL op path so the
            px, pz = w(290, 390)                       # status + marker are true
            pd._apply_hit({"xz": (px, pz), "pos": (px, 0.0, pz), "floor": 0, "tri": 0, "s": 1.0})
        _settle(6)
    _grab(ctx, f"place-{state}", win)
    _grab(ctx, f"place-{state}-canvas", win.editor_room.canvas)   # the SUBJECT, not just the window
    _close(win)

ROOM_STATES = ("npc", "gateway", "loading", "refused", "map", "mapdrag", "stock", "marker")


def snap_room(ctx: _Ctx, state: str) -> None:
    """Direction B, "the room is the editor": the Editor's page -- the selected row's FIELD on its own art,
    with that row's form beside it, the Inspector shut. 'npc': an NPC selected (its marker ringed, its form
    beside the room); 'gateway': a door selected (its zone drawn heavier); 'loading': the same field while
    its art is still loading by itself (rung 1 -- the loader is faked to stay in flight, so the top-down map
    stands in, with the open row picked); 'refused': a bundled example, which Place refuses -- its map shows,
    read-only, with the refusal above it; 'map': rung 3 -- the art loaded, the author picks Map, and the
    Regions tool has three corners of a gateway down with the pointer on the fourth (the pending edges and
    the dashed line on to the pointer); 'mapdrag': the Select tool with Mira picked up mid-drag (drawn where
    the pointer holds her, as picked); 'stock': a fork's carried [[object]] NPC -- the donor's own, run by its
    own script -- drawn on the art in the fixed (muted) ink beside Mira, locked, with its own script's size
    (a kit-written entry blob beside the field: no donor bytes); 'marker': a cutscene's [[marker]] "a"
    selected in the tree -- drawn on the art as a plus, named, ringed, between Mira and the spawn it sits
    near, so where a path target lands is seen beside the NPC walking to it. Kit-painted stand-in art + a
    flat floor: no install is read."""
    if state not in ROOM_STATES:
        raise ValueError(f"unknown room state {state!r} (know: {', '.join(ROOM_STATES)})")
    with _no_modals():
        _snap_room_body(ctx, state)


def _snap_room_body(ctx: _Ctx, state: str) -> None:
    import importlib.util
    import time
    from ff9mapkit import imagefield as _if
    from ff9mapkit.scene import guide as _guide
    from ff9mapkit.workspace import placedoc as _placedoc
    win = _make_win(ctx)
    room = win.editor_room
    if state == "refused":
        ex = REPO / "ff9mapkit" / "examples" / "vivi-hut" / "hut_int.field.toml"
        assert win.open_field(ex), "the bundled example must open"
        win.tabs.setCurrentWidget(win.editor_page)
        member = next(iter(win._member_items))
        win.tree.setCurrentItem(win._member_items[member])
        _settle(8)
        assert room._blocked and not room.isHidden(), "room:refused: the example's map must show -- snap void"
        _grab(ctx, f"room-{state}", win)
        _grab(ctx, f"room-{state}-map", win.room_map)
        _close(win)
        return
    spec = importlib.util.spec_from_file_location(
        "_room_fixture", REPO / "ff9mapkit" / "tests" / "test_imagefield.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    root = _SCRATCH / "room_demo"                      # stable path -- mkdtemp breaks pixel-diffing
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True, exist_ok=True)
    photo, floor = mod._paint_room(root)
    cam = _guide.make_camera(_if.DEFAULT_PITCH, _if.DEFAULT_DISTANCE, fov_x_deg=_if.DEFAULT_FOV)

    def w(cx, cy):
        x, z = _if.click_to_world(cam, (float(cx), float(cy)))
        return [round(x), round(z)]

    a, b, c, d = ((x, 0.0, z) for x, z in (_if.click_to_world(cam, (float(u), float(v))) for u, v in floor))
    zone = [w(*pt) for pt in ((30, 430), (150, 430), (160, 395), (45, 395))]
    quad = [w(u, v) for u, v in floor]
    lines = ['[field]', 'id = 4702', 'name = "ROOMDEMO"', 'area = 11', 'source_field = 351', '',
             '[walkmesh]', f'quad = {quad}', '',
             '[player]', f'spawn = {w(200, 300)}', '',
             '[[npc]]', 'name = "Mira"', 'preset = "vivi"', 'dialogue = "Welcome back."',
             f'pos = {w(110, 340)}', '',
             '[[npc]]', 'name = "Oren"', 'preset = "vivi"', f'pos = {w(300, 380)}', '',
             '[[gateway]]', 'name = "door"', 'to = 4005', f'zone = {zone}', '']
    if state == "stock":                               # the donor's own, beside Mira: its script sizes it
        from ff9mapkit.content import region as _region
        from ff9mapkit.eb import opcodes as _ops
        (root / "ROOMDEMO.object0.bin").write_bytes(
            _region.pack_entry_funcs([(0, _ops.encode(0x4B, 20, 20, 30))], entry_type=2))
        sx, sz = w(170, 330)
        lines += ['[[object]]', 'bin = "ROOMDEMO.object0.bin"', 'kind = "npc"', 'donor_idx = 5', '',
                  '[[object.instances]]', 'arg = 0', f'x = {sx}', f'z = {sz}', '']
    if state == "marker":                              # a cutscene's named spot, by the NPC that walks to it
        lines += ['[[marker]]', 'name = "a"', f'pos = {w(170, 330)}', '']
    pf = root / "ROOMDEMO.field.toml"
    pf.write_text("\n".join(lines), encoding="utf-8")
    assert win.open_field(pf), "the room demo must open"
    win.tabs.setCurrentWidget(win.editor_page)
    real_start, gate = _placedoc._SurfaceLoader.start, os.environ.pop("FF9MAPKIT_NO_ROOM_AUTOLOAD", None)
    try:
        if state == "loading":                         # the read starts by itself and stays in flight
            _placedoc._SurfaceLoader.start = lambda self, *a: None
        else:
            src = ("real", 351)
            room._bundles[(src, 0)] = {"donor": 351, "source": src, "cam_index": 0, "n_cams": 1, "cam": cam,
                                       "png": str(photo), "tris": [(a, b, c), (a, c, d)], "floors": [0, 0],
                                       "floor_names": None}
        key = {"gateway": "gateway:0", "marker": "marker:0"}.get(state, "npc:0")
        win.tree.setCurrentItem(win._object_item("ROOMDEMO", key))
        for _ in range(60):                            # the read starts a beat after the selection
            _settle(1)
            if state != "loading" or room._loading is not None:
                break
            time.sleep(0.02)
        _settle(6)
        assert not room.isHidden(), "the room must show beside the form"
        if state == "loading":
            assert room._loading is not None, "room:loading: the room never started loading itself -- snap void"
            assert room._fb.isVisible() and win.room_map.selected() == frozenset({"npc:0"}), \
                "room:loading: the map is not standing in with Mira picked -- snap void"
    finally:
        _placedoc._SurfaceLoader.start = real_start
        if gate is not None:
            os.environ["FF9MAPKIT_NO_ROOM_AUTOLOAD"] = gate
    if state in ("map", "mapdrag"):
        _room_map_gesture(room, win.room_map, state)
    if state == "stock":
        st = [m for m in room.canvas._markers if m.get("label") == "stock NPC 5"]
        assert st and st[0].get("locked"), "room:stock: the donor's NPC is not drawn locked -- snap void"
    if state == "marker":
        mk = [k for k, m in enumerate(room.canvas._markers) if m.get("kind") == "marker"]
        assert mk and room.canvas.selection()[0] == {mk[0]},             "room:marker: the [[marker]] is not drawn selected on the art -- snap void"
    on_map = state in ("loading", "map", "mapdrag")
    _grab(ctx, f"room-{state}", win)
    _grab(ctx, f"room-{state}-canvas", win.room_map if on_map else room.canvas)   # the SUBJECT
    _close(win)


def _room_map_gesture(room, rm, state):
    """Rung 3, driven the way a user does it: Map picked on the room's switch, then real mouse events on
    the map (sendEvent -- the shell's fold filter and the map's own press resolution both see them)."""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    room.view_strip.button("map").click()
    _settle(4)
    assert room._fb.isVisible() and not room.canvas.isVisible(), f"room:{state}: Map did not show -- snap void"

    def send(t, pt, b, held):
        QApplication.sendEvent(rm, QMouseEvent(t, pt, QPointF(rm.mapToGlobal(pt.toPoint())), b, held,
                                               Qt.KeyboardModifier.NoModifier))
    left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    floor = [p for t in rm.floor() for p in t]
    x0, x1 = min(p[0] for p in floor), max(p[0] for p in floor)
    z0, z1 = min(p[1] for p in floor), max(p[1] for p in floor)

    def at(u, v):                                      # a spot by its share of the floor's extent
        return rm._at(rm._view(), (x0 + (x1 - x0) * u, z0 + (z1 - z0) * v))
    if state == "map":
        room.tools.set_current("regions")
        room.rkind_btns["gateway"].setChecked(True)
        _settle(2)
        for u, v in ((0.62, 0.18), (0.88, 0.18), (0.88, 0.42)):
            send(QEvent.Type.MouseButtonPress, at(u, v), left, left)
            send(QEvent.Type.MouseButtonRelease, at(u, v), left, none)
        send(QEvent.Type.MouseMove, at(0.64, 0.40), none, none)
        assert len(rm.corners()) == 3, "room:map: the three corners did not land -- snap void"
    else:
        mira = next(m for m in rm.marks() if m.key == "npc:0")
        start = rm._at(rm._view(), mira.xz)
        send(QEvent.Type.MouseButtonPress, start, left, left)
        for k in range(1, 7):
            send(QEvent.Type.MouseMove, QPointF(start.x() + 14 * k, start.y() + 9 * k), none, left)
        assert rm.dragging() is not None, "room:mapdrag: Mira was not picked up -- snap void"
    _settle(2)


FLOORPLAN_STATES = ("bare", "rooms", "door", "refused", "reclaimed", "keys")

# The snap's own plan, in PLAN-frame world units: an L of three abutting rooms. Deterministic and
# kit-authored (zero Square-Enix bytes, no install needed -- the composer is pure math).
_FP_A = [(-1200, -800), (0, -800), (0, 800), (-1200, 800)]
_FP_B = [(0, -800), (1200, -800), (1200, 800), (0, 800)]
_FP_C = [(0, 800), (1200, 800), (1200, 2000), (0, 2000)]


def _fp_draw(canvas, pts):
    """Draw one room through the canvas's own click seam and CLOSE it on the first corner."""
    for p in pts:
        canvas.click_world(*p)
    canvas.click_world(*pts[0])


def snap_floorplan(ctx: _Ctx, state: str) -> None:
    """The Floorplan tab (click-authoring Rung 6c): the empty on-ramp with its compass and the
    teach line ('bare'), three abutting rooms drawn in Rooms mode with their footprints and the
    entry mark ('rooms'), the Doors tool with one DECLARED door plus the shared wall still on
    offer ('door'), or the live gate REFUSING a door shallower than 2*R_WALK -- the door and both
    its rooms in the error colour, the reason listed verbatim, Compose off ('refused'). 'keys' is
    'rooms' reached from the keyboard: the corner chip names the keys and the arrow-aimed crosshair
    sits where the next Enter, Shift+F10 or Delete acts.

    'reclaimed' is 'refused' with the chart/findings rail dragged shut -- the author having read the
    refusal and asked for the drawing back. It is the reason the rail exists and the only state that
    shows what it buys (at CALIBRE 150 the chart goes 127 -> 245px), so it is pinned: a state that
    cannot be reproduced cannot be reviewed. The status line changes with it, because "see the list
    below" is a lie once the list is shut.

    'refused' shows the DOOR class deliberately. ``compose`` raises per STAGE, so a bad room
    OUTLINE never reaches the door gate at all and a plan carrying both would render only the room
    half; that half (a self-intersecting outline -> G1) is fenced in
    tests/test_workspace_floorplan.py, and this is the paint that needed an eye on it.

    The plan is kit-authored world geometry and the composer is pure math, so no install and no
    templates are needed; the gate verdict is computed on the SYNC lane (production judges on a
    worker thread behind a 140ms debounce, which a harness cannot idle through)."""
    if state not in FLOORPLAN_STATES:
        raise ValueError(f"unknown floorplan state {state!r} (know: {', '.join(FLOORPLAN_STATES)})")
    win = _make_win(ctx)
    doc = win.floorplan_doc
    doc.id_box.setText("30500")                        # the scratch run this lane's pin names --
    #                                                    BEFORE the show, so the doc's own
    #                                                    measure-after-polish pass re-homes the
    #                                                    caret (a caret-scrolled box reads "0500")
    win.tabs.setCurrentWidget(win.floorplan_doc)
    _settle(4)
    if state != "bare":
        doc.name_box.setText("SUNKEN")
        for poly in (_FP_A, _FP_B, _FP_C):
            _fp_draw(doc.canvas, poly)
    if state in ("door", "refused", "reclaimed"):
        doc.tools.set_current("doors")
        doc.judge_now(sync=True)
        doc.canvas.click_world(0, 0)                   # declare the ROOM1-ROOM2 wall
    if state in ("refused", "reclaimed"):
        doc.depth.setValue(100)                        # under DEPTH_MIN: refused, never clamped
    doc.judge_now(sync=True)
    _settle(6)
    if state == "reclaimed":
        # through moveSplitter, not setSizes: moveSplitter is what emits splitterMoved, and the
        # recorded CHOICE is the whole difference between a drag and the app's own arithmetic.
        doc.split.moveSplitter(sum(doc.split.sizes()), 1)
        _settle(6)
    _settle(6)                                     # the viewport must be SETTLED before the fit:
    doc.canvas.fit()                               # fit() measures the live viewport
    _settle(4)
    if state == "keys":                            # the keyboard path (batch 7, T2): reached by
        from PySide6.QtCore import Qt as _Qt       # Tab, the chip names the keys, and the arrows
        from PySide6.QtTest import QTest           # alone aim the crosshair into ROOM2
        cv = doc.canvas
        win.activateWindow()
        cv.setFocus(_Qt.FocusReason.TabFocusReason)
        _settle(4)
        for key, n in ((_Qt.Key.Key_Right, 9), (_Qt.Key.Key_Down, 4)):
            for _ in range(n):
                QTest.keyClick(cv, key)
        _settle(6)
    _grab(ctx, f"floorplan-{state}", win)
    _grab(ctx, f"floorplan-{state}-canvas", doc.canvas)   # the SUBJECT, not just the window
    with _no_modals():                                 # an uncomposed drawing asks before the window
        _close(win)                                    # closes (audit H2) -- every state but 'bare'
        #                                                hung here with no output (batch 7 found it)


_BARE_TOML = """\
[field]
name = "BARE"
id = 30990

[player]
spawn = [0, 0]

[[npc]]
name = "watch"
pos = [200, 100]

[[npc]]
name = "ward"
pos = [-200, 100]
"""

# behavior:empty -- a [behavior] block whose units bind to [[npc]]s with no pos, and no [player] spawn: nothing
# has a position, so the stage shows its empty message (GUI audit b9 tail, E1)
_UNPLACED_TOML = """\
[field]
name = "UNPLACED"
id = 30992

[[npc]]
name = "watch"

[[npc]]
name = "ward"

[[behavior.unit]]
npc = "watch"
hp = 3

  [[behavior.unit.branch]]
  do = { hold_post = true }

[[behavior.unit]]
npc = "ward"
hp = 3

  [[behavior.unit.branch]]
  do = { hold_post = true }
"""

# behavior:emptied -- the same field with 'watch' PLACED: its one post fits the stage at the 3.0 zoom cap, then the
# author removes that unit (Remove unit: a same-field re-render, refit off) and the stage goes empty from there.
# The empty stage stands at its fit (StageCanvas._draw_empty); it once kept the post's zoom, and its message began
# off the stage's left edge (GUI audit b9 tail, E1's review)
_HALFPLACED_TOML = (_UNPLACED_TOML.replace('name = "UNPLACED"', 'name = "HALFPLACED"', 1)
                    .replace('name = "watch"\n', 'name = "watch"\npos = [0, 0]\n', 1))


def _load_behavior_demo():
    """The synthetic [behavior] demo field's builder lives in tests/test_behaviordoc.py -- ONE
    owner for the fixture TOML (kit-authored, zero Square-Enix bytes; its dry-compile is pinned
    by that suite), loaded by path because tests/ is not a package."""
    import importlib.util
    p = REPO / "ff9mapkit" / "tests" / "test_behaviordoc.py"
    spec = importlib.util.spec_from_file_location("_behavior_demo_fixture", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def snap_behavior(ctx: _Ctx, state: str) -> None:
    """The Behavior tab: its no-field front door ('guide'), the ACTION guide on a bare
    field ('bare' -- the three-route teach), the archetype stamp wizard ('wizard'), the
    demo field's cast + ladder + stage ('doc'), the dry-compile instruments filled
    ('compiled'), the branch editor open ('edit'), stage-edit mode with its drag
    handles + guides ('stage'), the walkability sweep's painted verdicts over the
    demo's REAL synthetic walkmesh ('sweep'), the [siege] read-only face ('siege'),
    the tick-stepper 3 s in ('sim'), the read-only banner over a bundled example ('protected'),
    units bound to [[npc]]s with no pos, so the stage says it has nothing to draw ('empty'), or the
    same stage emptied by removing its one placed unit, from that post's zoom ('emptied')."""
    if state not in BEHAVIOR_STATES:
        raise ValueError(f"unknown behavior state {state!r} (know: {', '.join(BEHAVIOR_STATES)})")
    win = _make_win(ctx)
    if state == "protected":
        _snap_protected(ctx, win, win.behavior_doc, "behavior-protected")
        return
    if state == "guide":
        win.tabs.setCurrentWidget(win.behavior_doc)
        _settle(4)
        _grab(ctx, "behavior-guide", win)
        _close(win)
        return
    demo = _load_behavior_demo()
    root = _SCRATCH / "behavior_demo"                  # stable path -- mkdtemp breaks pixel-diffing
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    if state in ("bare", "wizard"):                    # a field with npcs but NO [behavior]:
        root.mkdir(parents=True, exist_ok=True)        # the action guide / the wizard's ground
        toml = root / "field.toml"
        toml.write_text(_BARE_TOML, encoding="utf-8")
    elif state in ("empty", "emptied"):                # units on npcs with no pos: an empty stage
        root.mkdir(parents=True, exist_ok=True)        # (emptied: one placed, removed below)
        toml = root / "field.toml"
        toml.write_text(_UNPLACED_TOML if state == "empty" else _HALFPLACED_TOML, encoding="utf-8")
    elif state == "siege":                             # the READ-ONLY generated view: test_siege's
        import copy as _copy                           # own RAW through editor.model.dumps
        import importlib.util as _ilu
        from ff9mapkit.editor import model as _model
        sp = _ilu.spec_from_file_location(
            "_siege_fixture", REPO / "ff9mapkit" / "tests" / "test_siege.py")
        sm = _ilu.module_from_spec(sp)
        sp.loader.exec_module(sm)
        root.mkdir(parents=True, exist_ok=True)
        toml = root / "field.toml"
        toml.write_text(_model.dumps(
            {"field": {"name": "REDOUBT", "id": 30991}, "player": {"spawn": [0, -600]},
             "siege": _copy.deepcopy(sm.RAW)}), encoding="utf-8")
    else:
        toml = demo.make_behavior_field(root)
    assert win.open_field(toml), "the behavior demo field must open"
    win.tabs.setCurrentWidget(win.behavior_doc)        # the shell feed runs on tab show
    _settle(6)
    if state in ("wizard", "branchwiz"):               # the stamp wizards, grabbed as their
        from ff9mapkit.workspace.behaviordoc import ArchetypeWizard, BranchWizard   # own
        if state == "wizard":                          # subjects (built directly -- exec()
            dlg = ArchetypeWizard(win.behavior_doc.pal, win.behavior_doc._raw, win)
        else:                                          # lives only in the modal seam)
            dlg = BranchWizard(win.behavior_doc.pal, win.behavior_doc._raw,
                               win.behavior_doc._selected_unit or "watchman", win)
            dlg.list.setCurrentRow(4)                  # chase-on-sight: target row + preview
        dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        dlg.show()
        _settle(4)
        _grab(ctx, f"behavior-{state}", dlg)
        dlg.reject()
        _close(win)
        return
    if state == "compiled":
        win.behavior_doc.compile_now(sync=True)        # the deterministic lane; production compiles
        _settle(4)                                     # on a worker behind the user's own click
    elif state == "edit":
        win.behavior_doc._edit_branch(4)               # the chase row open in the branch editor
        _settle(4)
    elif state == "stage":
        win.behavior_doc.edit_btn.setChecked(True)     # handles + compass + ring grips
        _settle(4)
    elif state == "sweep":
        win.behavior_doc.edit_btn.setChecked(True)
        win.behavior_doc.sweep_now(sync=True)          # the REAL lane over the fixture's own
        _settle(4)                                     # walkmesh sidecar -- verdicts, not props
    elif state == "sim":
        win.behavior_doc.sim_btn.setChecked(True)      # rung E1: the tick-stepper's strip +
        win.behavior_doc._sim_show(90)                 # ghosts + ▶ sweep, 3 s into the timeline
        _settle(4)
    elif state == "clash":                             # the watchman dragged 60u from the raider:
        win.behavior_doc.edit_btn.setChecked(True)     # two bare NPCs need 112
        _settle(4)
        _hold_clash(win.behavior_doc.canvas, ("pos", "watchman"), (140, 80), (110, 80))
        _settle(4)
    elif state == "emptied":                           # the placed unit removed, as the author would:
        doc = win.behavior_doc                         # the stage goes empty from the post's 3.0 zoom
        assert doc.canvas._model["bounds"] is not None, "behavior:emptied starts with one post on the stage"
        doc._selected_unit = "watch"
        doc._remove_unit()
        _settle(4)
    _grab(ctx, f"behavior-{state}", win)
    if state in ("stage", "sweep", "sim", "clash", "empty", "emptied"):   # the canvas is the subject: grab IT too
        _grab(ctx, f"behavior-{state}-canvas", win.behavior_doc.canvas)
    _close(win)


CUTSCENE_STATES = ("guide", "doc", "folded", "editor", "extras", "walk", "turn", "nobody", "settings", "storyboard", "staged", "narration", "clash",
                   "protected", "settings-refused", "unresolved", "empty", "zone")

# cutscene:empty -- one narration scene in a field with nothing placed (no marker, no npc, no [player] spawn): the
# stage has no floor, so it shows its empty message (GUI audit b9 tail, E1)
_HOLLOW_TOML = """\
[field]
name = "HOLLOW"
id = 30993

[[cutscene]]
requires_scenario = 100
steps = [
  { say = "Dusk falls over an empty glen." },
  { wait = 30 },
]
"""


def _load_cutscene_demo():
    """The GLEN fixture's builder lives in tests/test_cutscenedoc.py -- ONE owner (kit-authored,
    zero Square-Enix bytes; a genuinely ROUTED walk), loaded by path because tests/ is not a
    package -- the behavior demo's own pattern."""
    import importlib.util
    p = REPO / "ff9mapkit" / "tests" / "test_cutscenedoc.py"
    spec = importlib.util.spec_from_file_location("_cutscene_demo_fixture", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def snap_cutscene(ctx: _Ctx, state: str) -> None:
    """The Cutscene tab (the redesign): the no-field front door ('guide'), the demo dispatch's
    rail + ladder + stage ('doc'), the step editor open on the attributed say with the pacing
    drawer expanded ('editor'), the scene-settings card ('settings'), the beat storyboard over
    the ROUTED walk ('storyboard'), a staging verdict painted on the failing leg ('staged'),
    the narration scene's face ('narration'), the read-only banner over a bundled example
    ('protected'), a refused rail click under a dirty settings card in a long scene, its words
    scrolled into view ('settings-refused'), two walks aimed at names nothing in the field
    has, so the stage's honesty placard says what it did not draw ('unresolved'), and a field with
    nothing placed, so the stage says what would give the scene a floor ('empty')."""
    if state not in CUTSCENE_STATES:
        raise ValueError(f"unknown cutscene state {state!r} (know: {', '.join(CUTSCENE_STATES)})")
    win = _make_win(ctx)
    if state == "protected":
        _snap_protected(ctx, win, win.cutscene_doc, "cutscene-protected")
        return
    if state == "guide":
        win.tabs.setCurrentWidget(win.cutscene_doc)
        _settle(4)
        _grab(ctx, "cutscene-guide", win)
        _close(win)
        return
    root = _SCRATCH / ("cutscene_empty" if state == "empty" else "cutscene_demo")   # stable -- mkdtemp breaks
    if root.exists():                                                               # pixel-diffing
        shutil.rmtree(root, ignore_errors=True)
    if state == "empty":                               # nothing placed: the stage has no floor
        root.mkdir(parents=True, exist_ok=True)
        toml = root / "HOLLOW.field.toml"
        toml.write_text(_HOLLOW_TOML, encoding="utf-8")
    else:
        toml = _load_cutscene_demo().make_cutscene_field(root)
    assert win.open_field(toml), "the cutscene demo field must open"
    win.tabs.setCurrentWidget(win.cutscene_doc)        # the shell feed runs on tab show
    _settle(6)
    doc = win.cutscene_doc
    doc.load_floor(sync=True)                          # the room's walls: read here, not raced on a worker
    # The stage FOLDS to its header while no step needs it ("folded" is that default look, and
    # "editor" / "narration" / "settings" show it beside a panel). The states whose SUBJECT is the
    # stage with nothing selected have it opened by hand, as an author would; "walk", "clash",
    # "staged" and "storyboard" open it themselves -- that is the behaviour on show.
    if state in ("doc", "unresolved", "empty"):
        doc.pin_stage(True)
    _settle(2)
    if state == "editor":
        doc._edit_step(2)                              # the attributed say: text box + preview
        doc.editor.extras.toggle_button.click()        # the pacing drawer is the subject
        _settle(4)
    elif state == "extras":                            # the say step's "More options", scrolled to: small
        doc._edit_step(2)                              # fields that flow, each saying what blank means
        doc.editor.extras.toggle_button.click()
        _settle(6)
        bar = doc._lscroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        _settle(4)
    elif state == "walk":                              # a movement step: who / does / to where, with
        doc._edit_step(0)                              # the place picker and the stage pick beside it
        _settle(4)
    elif state == "turn":                              # a turn: the direction box shows which way the
        doc._edit_step(1)                              # number looks, and the stage draws it as typed
        doc.editor.value_line.setText("192")           # (typed, not applied: the tick is the preview's)
        _settle(4)
    elif state == "nobody":                            # steps nobody can do, marked on their rows: one
        doc.rail.setCurrentRow(1)                      # in a scene with nobody in it, one given to a
        _settle(2)                                     # character who is not in the scene (in memory)
        doc._steps().extend([{"walk": "altar"}, {"turn": 64, "actor": "Tam"},
                             # the widest row there is: a long name chip, a mend that names them,
                             # and the parallel note -- all before the five tools
                             {"animation": "nod", "actor": "player", "with_prev": True}])
        doc._render()
        _settle(4)
    elif state == "settings":
        doc.settings_btn.setChecked(True)
        _settle(4)
    elif state == "zone":                              # a scene that waits in a press zone: Starts in Scene
        doc.settings_btn.setChecked(True)              # settings, the zone on the stage to drag (in memory)
        _settle(4)
        doc.start_kind.setCurrentIndex(doc.start_kind.findData("press"))
        doc.start_bubble.setChecked(True)
        doc._apply_settings()
        _settle(4)
    elif state == "settings-refused":                  # a gate typed in a LONG scene, the ladder scrolled
        doc._steps().extend({"say": f"Filler line {i}."} for i in range(30))   # away (in memory: nothing
        doc._render()                                  # saved), then another scene clicked -- the
        doc.settings_btn.setChecked(True)              # refusal must bring its words into view
        _settle(4)
        doc._settings_getters["requires_scenario"].__self__.setText("444")
        sb = doc._lscroll.verticalScrollBar()
        sb.setValue(sb.maximum())
        _settle(4)
        doc.rail.setCurrentRow(1)
        _settle(6)
    elif state == "storyboard":
        doc.stage_now(sync=True)                       # warm mesh: the walk shows ROUTED
        doc.board_btn.setChecked(True)
        doc._show_beat(0)
        _settle(4)
    elif state == "staged":
        doc._steps()[0]["walk"] = [2000, 2000]         # an in-memory stall; nothing is saved
        doc._render()
        doc.stage_now(sync=True)                       # the verdict paints on the failing leg
        _settle(4)
    elif state == "narration":
        doc.rail.setCurrentRow(1)
        _settle(4)
    elif state == "unresolved":                        # two walks to names nothing in the field has (in
        doc._steps().extend([{"walk": "far_door", "actor": "Cid"},   # memory: nothing saved) -- the
                             {"walk": "old_well", "actor": "Mira"}])   # placard says what is not drawn
        doc._render()
        # the two steps went in behind the shell's back. Its first-run line is asked the way a save leaves
        # it (no unsaved edits), so the picture shows what that line says over these problems.
        import copy as _copy
        for _m, _d in win._docs.items():
            win._clean[_m] = _copy.deepcopy(_d.data)
        win._refresh_spine()
        _settle(4)
    elif state == "clash":                             # Cid's walk target dragged onto Tam's doorstep,
        doc._raw.setdefault("chest", []).append({"item": "Potion", "pos": [250, 300]})   # by a chest (in memory:
        doc._raw.setdefault("prop", []).append({"name": "keg", "prop": "barrel", "pos": [520, 300]})   # nothing saved)
        doc._render()
        doc._on_step_select(0)
        _settle(4)
        _hold_clash(doc.canvas, doc.canvas._move_items[0]["handle"]["id"], (250, 420), (250, 470))
        _settle(4)
    _grab(ctx, f"cutscene-{state}", win)
    # the PANE grab is the committable one: the window's status bar paints this run's random
    # scratch path, so a whole-window figure can never pixel-diff clean (the form:* figures
    # grab doc_host for the same reason). The doc widget carries no machine-specific text.
    _grab(ctx, f"cutscene-{state}-pane", doc)
    if state in ("doc", "storyboard", "staged", "clash", "unresolved", "empty"):   # the canvas is the subject
        _grab(ctx, f"cutscene-{state}-canvas", doc.canvas)
    _close(win)


CONSOLE_STATES = ("log", "find", "miss", "jobs", "rows", "floor", "trace")


def _snap_console_trace(ctx: _Ctx) -> None:
    """``console:trace`` -- the traceback register, per LINE: the pinned session's failing Import, whose output
    reaches the console as ONE read holding an ordinary line, then the traceback, then (appended here, in a read
    of its own) the next lines of that job. Only the anchor, the frames and the exception line wear the error
    ink; their neighbours in the same read stay in the body ink (GUI audit batch 8, O1 -- per chunk, every line
    of the read was painted). Void unless the per-line formats say exactly that. The console is pulled tall
    and scrolled to its tail, so the whole failing job is in the grab."""
    from PySide6.QtGui import QTextCursor

    from ff9mapkit.editor.theme import derive
    win = _make_win(ctx)
    _seed_console(win)
    win._log_job_text("retrying with --verbatim\nwrote build/354/field.eb")
    win._raise_console()
    sizes = win._vsplit.sizes()
    win._vsplit.setSizes([max(sum(sizes) - 380, 200), 380])
    _settle(8)
    win.output.moveCursor(QTextCursor.MoveOperation.End)
    win.output.ensureCursorVisible()
    err = derive(dict(win.pal))["error_text"]
    inks, blk = {}, win.output.document().begin()
    while blk.isValid():
        it = blk.begin()
        if not it.atEnd():
            inks[blk.text()] = it.fragment().charFormat().foreground().color().name() == err
        blk = blk.next()
    trace = [t for t, is_err in inks.items() if is_err]
    print(f"      trace ink on {len(trace)} line(s): {trace}")
    assert trace == ["Traceback (most recent call last):", "  File \"ff9mapkit/import.py\", line 88, in scan",
                     "KeyError: 'walkmesh'"], "console:trace: the trace ink is not on exactly the traceback -- void"
    _grab(ctx, "console-trace-output", win.output.parentWidget())
    _close(win)


def _snap_console_floor(ctx: _Ctx) -> None:
    """``console:floor`` -- the console squeezed to its MINIMUM height, at the asked text size.

    The floor used to be 120 px at every size, so at 150% it cut the result line in half and left the
    list less than one line. The floor is what a small window gives the console (the documents above
    hold their own minimum and take the rest), so it has to be judged squeezed, and at EVERY rung:
    run it with ``--scale 100``, ``110``, ``125`` and ``150``. Void unless a one-line result is whole
    and the first line of the first row is whole. Prints what the floor costs: the window's own
    minimum height, which is the price of raising it."""
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem

    from ff9mapkit.editor import feedback as fb
    from ff9mapkit.workspace import widgets as W
    win = _make_win(ctx)
    win._show_problems(
        fb.Verdict(fb.WARN, "Saved GLADE"),
        [fb.Problem(fb.OK, "renamed in 2 other rows that named “Boletta”: Staff, Morel: Shall I open the gate? (2)"),
         fb.Problem(fb.WARN, "the Blender scene beside this field still places “Boletta” by name — rename it "
                             "there too, or “Morel” loses its place")])
    _settle(8)
    sizes = win._vsplit.sizes()
    win._vsplit.setSizes([sum(sizes), 0])                      # the documents take all they can
    _settle(8)
    lst, banner = win.problems, win.banner
    it = lst.item(0)
    opt = QStyleOptionViewItem()
    lst.initViewItemOption(opt)
    opt.rect = lst.visualItemRect(it)
    lst.itemDelegate().initStyleOption(opt, lst.indexFromItem(it))
    tr = lst.style().subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, lst)
    tm = lst.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, None, lst) + 1
    n, line, total = W.wrapped_lines(opt.text, opt.font, tr.width() - 2 * tm)
    first_line_ends = tr.top() + (tr.height() - total) / 2 + line
    print(f"      text {ctx.scale}%: window minimum height {win.minimumSizeHint().height()} "
          f"(shown {win.height()}), split {win._vsplit.sizes()}")
    print(f"      console: head {win._console_head.height()}, body {win.console_body.height()} "
          f"(its minimum {win.console_body.minimumHeight()})")
    # a word-wrapped label's sizeHint is a "nice" two-line rectangle; what one line needs at THIS width
    # is heightForWidth (the headline above is short enough to be one line in any column)
    banner_needs = banner.heightForWidth(banner.width())
    print(f"      result line: {banner.height()} px for a line that needs {banner_needs}")
    print(f"      list: {lst.viewport().height()} px showing; the first row's first line ends at "
          f"{first_line_ends:.0f} (a line is {line:.0f}, the row has {n})")
    lay, head, box = win.problems_page.layout(), win._prob_head, banner.contentsMargins()
    print(f"      parts: margins {lay.contentsMargins().top()}+{lay.contentsMargins().bottom()}, gap "
          f"{lay.spacing()}, heading {head.height()} (hint {head.sizeHint().height()}), result box "
          f"{box.top()}+{box.bottom()} around a {banner.fontMetrics().height()} px line, list frame "
          f"{lst.height() - lst.viewport().height()} (2 x frameWidth {lst.frameWidth()}), the floor "
          f"says {win._console_body_floor()}, Output's own minimum "
          f"{win.console_split.widget(1).minimumSizeHint().height()}")
    _grab(ctx, "console-floor", win.problems_page)
    _grab(ctx, "console-floor-window", win)
    ok_banner = banner.height() >= banner_needs
    ok_row = lst.viewport().height() >= first_line_ends - 0.5

    def parts():
        m = lay.contentsMargins()
        return m.top() + head.height() + lay.spacing() + banner.height() + lay.spacing() + lst.height() + m.bottom()

    fits = parts() == win.problems_page.height()
    # ...and with a result that WRAPS: it asks for more than the floor has, and the list must neither
    # lose its line to it nor be pushed out of the column
    win._show_problems(
        fb.Verdict(fb.WARN, "Saved the field and every other field of the campaign that had unsaved "
                            "changes, eleven of them in all, though two could not be written"),
        [fb.Problem(fb.OK, "renamed in 2 other rows that named “Boletta”: Staff, Morel: Shall I open the gate? (2)")])
    _settle(8)
    one_line = banner.heightForWidth(100_000)
    print(f"      a result that wraps: {banner.height()} px (one line is {one_line}, all of it "
          f"{banner.heightForWidth(banner.width())}), list {lst.viewport().height()} px showing, the column's "
          f"parts {parts()} in {win.problems_page.height()}")
    _grab(ctx, "console-floor-wrapped", win.problems_page)
    ok_wrapped = (banner.height() >= one_line and lst.viewport().height() >= first_line_ends - 0.5
                  and parts() == win.problems_page.height())
    # THE PICTURE of a cut result, which no offscreen test can judge: a plain QLabel in this state
    # draws from above its own box, so its ink touches the box's first row (a line with its top cut
    # off). A whole line keeps clear of both edges.
    img = banner.grab().toImage()
    dpr = img.devicePixelRatio()
    ink = banner.palette().color(banner.foregroundRole()).rgb()
    rows = [y for y in range(img.height()) if any(img.pixel(x, y) == ink for x in range(img.width()))]
    inner = banner.contentsRect()
    top, bottom = round(inner.top() * dpr), round((inner.bottom() + 1) * dpr) - 1
    print(f"      its ink: rows {min(rows) if rows else '-'}..{max(rows) if rows else '-'} in a box "
          f"{top}..{bottom}; cut {banner.clamped()}, tooltip {'kept' if banner.toolTip() else 'EMPTY'}")
    ok_ink = bool(rows) and min(rows) > top and max(rows) < bottom and banner.clamped() and bool(banner.toolTip())
    _close(win)
    assert ok_banner, "console:floor: the result line is cut at the console's minimum height -- snap void"
    assert ok_row, "console:floor: less than one line of the list shows at the console's minimum -- snap void"
    assert fits, "console:floor: the column's parts do not add up to the column -- snap void"
    assert ok_wrapped, "console:floor: a result that wraps cuts the list's line or pushes it out -- snap void"
    assert ok_ink, "console:floor: a result that is cut does not show one WHOLE line -- snap void"


def _snap_console_rows(ctx: _Ctx) -> None:
    """``console:rows`` -- the Problems column holding rows longer than it is wide: a note, a warning, an
    error whose point is the file name at the END of a path with no spaces in it, and a short row.

    Rows must WRAP (``widgets.wrap_rows``): the snap is void if the list can scroll sideways, or if any
    row's text rect is shorter than its text needs (Qt would end it in an ellipsis) or a whole line
    taller (a blank line under every row). The need is measured HERE, with a QTextLayout at the width
    the style says it paints the text at -- not by asking the delegate under test. Grabbed twice: at the
    console's default height, where the list has room for about one row, and pulled taller."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QTextLayout, QTextOption
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem

    from ff9mapkit.editor import feedback as fb
    win = _make_win(ctx)
    win._show_problems(
        fb.Verdict(fb.ERROR, "Save failed"),
        [fb.Problem(fb.OK, "renamed in 2 other rows that named “Boletta”: Staff, Morel: Shall I open the gate? (2)"),
         fb.Problem(fb.WARN, "the Blender scene beside this field still places “Boletta” by name — rename it "
                             "there too, or “Morel” loses its place"),
         fb.Problem(fb.ERROR, r"[Errno 13] Permission denied: "
                              r"'C:\Users\mog\Documents\DreamWorldProjects\glade-of-the-first-snow\boletta.field.toml'"),
         fb.Problem(fb.WARN, "npc 'Typo': unknown archetype 'vivvi'")])
    _settle(8)
    lst = win.problems

    def needs(text, font, width):
        lay = QTextLayout(text, font)
        opt = QTextOption()
        opt.setWrapMode(QTextOption.WrapMode.WordWrap)        # the mode Qt's item painter uses
        lay.setTextOption(opt)
        lay.beginLayout()
        h, n, widest = 0.0, 0, 0.0
        while True:
            line = lay.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            line.setPosition(QPointF(0, h))
            h += line.height()
            widest = max(widest, line.naturalTextWidth())
            n += 1
        lay.endLayout()
        return h, n, widest

    def measure(tag):
        style = lst.style()
        tm = style.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, None, lst) + 1
        vw = lst.viewport().width()
        print(f"      {tag}: list {lst.width()}x{lst.height()}, viewport {vw}x{lst.viewport().height()}, "
              f"sideways scroll range {lst.horizontalScrollBar().maximum()}")
        assert lst.horizontalScrollBar().maximum() == 0, "console:rows: the list scrolls sideways -- snap void"
        for i in range(lst.count()):
            it = lst.item(i)
            rect = lst.visualItemRect(it)
            opt = QStyleOptionViewItem()
            lst.initViewItemOption(opt)
            opt.rect = rect
            lst.itemDelegate().initStyleOption(opt, lst.indexFromItem(it))
            tr = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, lst)
            h, n, widest = needs(opt.text, opt.font, tr.width() - 2 * tm)
            one = needs("Ag", opt.font, 10_000)[0]
            print(f"        row {i}: {rect.width()}x{rect.height()}, text rect {tr.width()}x{tr.height()}, "
                  f"needs {h:.0f} in {n} line(s), widest line {widest:.0f} of {tr.width() - 2 * tm}")
            assert rect.right() < vw + 1, f"console:rows: row {i} runs past the list's edge -- snap void"
            assert tr.height() >= h - 0.5, f"console:rows: row {i} is too short for its text -- snap void"
            assert tr.height() < h + one, f"console:rows: row {i} carries a spare line -- snap void"
            assert widest <= tr.width() - 2 * tm + 0.5, \
                f"console:rows: a line of row {i} is wider than the row (an unbroken run) -- snap void"
        assert any(lst.visualItemRect(lst.item(i)).height() > lst.visualItemRect(lst.item(lst.count() - 1)).height()
                   for i in range(lst.count() - 1)), "console:rows: no row wrapped -- snap void"

    measure("default height")
    _grab(ctx, "console-rows-default", win.problems_page)
    sizes = win._vsplit.sizes()
    win._vsplit.setSizes([max(sum(sizes) - 380, 200), 380])
    _settle(8)
    measure("pulled taller")
    _grab(ctx, "console-rows-tall", win.problems_page)
    win.console_split.setSizes([200, 880])                     # ...and the column dragged narrow
    _settle(8)
    measure("narrow column")
    _grab(ctx, "console-rows-narrow", win.problems_page)
    _close(win)


def _seed_console(win) -> list[dict]:
    """A realistic MULTI-JOB session log + its job index, pinned -- never this machine's real jobs.

    Written through ``win._log`` in the same four registers ``run_job`` uses (head / echo / body / trace) so
    the snap records the real ink, and the head strings are built the same way run_job builds them. Fixed
    timestamps: a random clock would break pixel-diffing the most prominent line in the panel (round 9's
    mkdtemp lesson).
    """
    session = [("09:41:02", "Build field 4003", 0,
                ["scene: camera k=14 ok", "wrote build/4003/scene.bgx", "wrote build/4003/field.eb"]),
               ("09:41:20", "Deploy field 4003", 0,
                ["copying to FF9CustomMap/StreamingAssets", "wrote revert_deploy_4003.py", "deploy ok"]),
               ("09:42:07", "Import field 354", 1,
                ["reading p0data7.bin", "Traceback (most recent call last):",
                 "  File \"ff9mapkit/import.py\", line 88, in scan", "KeyError: 'walkmesh'"])]
    idx = []
    for stamp, subject, code, lines in session:
        head = f"[{stamp}] {subject}"
        idx.append({"head": head, "time": stamp, "subject": subject, "code": code, "stopped": False})
        win._log(head, "head")
        win._log(f"$ -m ff9mapkit {subject.split()[0].lower()} examples/showcase", "echo")
        # The job's own output goes through the job loop's writer, so the snap shows the per-line trace
        # register the app really paints (a traceback's frames and its exception line, never its neighbours).
        win._log_job_text("\n".join(lines))
    win._job_index = idx
    return idx


SCREENPLAY_STATES = ("guide", "nostory", "scene", "multi", "problems", "changes", "narrow",
                     "lines", "lines-narration", "details", "details-multi", "act", "edited", "review",
                     "review-outside", "review-broken")
_SCREENPLAY_SRC = REPO / "studies" / "aerie-campaign"     # a real story.toml + its 14 rooms (kit-authored text)


def _screenplay_campaign(state: str) -> Path:
    """A scratch copy of Highgale's campaign: campaign.toml, story.toml and every room's toml files (the
    Screenplay only reads; the copy keeps a snap from ever touching the project). ``nostory`` drops story.toml;
    ``problems`` breaks it twice (a flag nothing sets, a speaker outside the cast)."""
    root = _SCRATCH / "screenplay_demo"                # stable path -- mkdtemp breaks pixel-diffing
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    shutil.copy2(_SCREENPLAY_SRC / "campaign.toml", root / "campaign.toml")
    for f in _SCREENPLAY_SRC.glob("HG_*/hg_*.toml"):
        (root / f.parent.name).mkdir(exist_ok=True)
        shutil.copy2(f, root / f.parent.name / f.name)
    if state != "nostory":
        text = (_SCREENPLAY_SRC / "story.toml").read_text(encoding="utf-8")
        if state == "problems":
            a = 'requires = ["hilde_confessed"]\nrequires_clear = ["peace_signal"]'
            assert a in text, "screenplay:problems: S14's gate moved -- snap void"
            text = text.replace(a, a.replace('["hilde_confessed"]', '["hilde_confesed"]'), 1)
            c = '{who = "Sentry", say = '                # (S01's first plain Sentry line, whatever he says: the
            assert c in text, "screenplay:problems: S01's Sentry line moved -- snap void"   # act-1 rewrite moved it)
            text = text.replace(c, c.replace('"Sentry"', '"Lotte"'), 1)
        (root / "story.toml").write_text(text, encoding="utf-8")
    if state.startswith("review"):                     # a review under way: three verdicts and two notes
        (root / "story.review.toml").write_text(
            '[[verdict]]\nid = "S01"\nverdict = "keep"\n\n'
            '[[verdict]]\nid = "S12"\nverdict = "rework"\nnote = "Steiner catches himself: check it reads as growth"\n\n'
            '[[verdict]]\nid = "S13"\nverdict = "rework"\nnote = "Freya\'s hard line lands; Hilde needs one more beat"\n'
            '\n[[verdict]]\nid = "B4"\nverdict = "cut"\n', encoding="utf-8")
    return root / "campaign.toml"


def snap_screenplay(ctx: _Ctx, state: str) -> None:
    """The Screenplay tab: no campaign open ('guide'), a campaign with no story.toml ('nostory'), Highgale's
    screenplay on S13 ('scene'), on S15, the two-room ATE scene ('multi'), with two lint problems and the
    first one picked so its line is marked ('problems'), the lines-that-change page ('changes'), and S13 in
    a 1000 px window ('narrow'). Grabs the tab, then the route strip and the page at their own size.

    The editor (rung 5): S13's lines with Freya's hard line picked ('lines'), S15's caption picked, a line
    with no speaker ('lines-narration'), S13's details ('details'), S15's, a
    two-part ATE scene ('details-multi'), Act III picked ('act'), and S13 after two edits, unsaved, Save lit
    ('edited'). Each grabs the centre column too. Rung 6: a review under way, S13 marked rework with its note,
    the outline filtered to "Rework" ('review').

    The review file written by somebody else while the tab is open: a remark on S13, which the tab marks too, and
    one on S02, then the tab's save ('review-outside'); and a slip that leaves the file no TOML, then a verdict the
    tab cannot save ('review-broken'). Both print the status line whole."""
    if state not in SCREENPLAY_STATES:
        raise ValueError(f"unknown screenplay state {state!r} (know: {', '.join(SCREENPLAY_STATES)})")
    import copy as _copy
    import time as _time
    if state == "narrow":
        ctx = _copy.copy(ctx)
        ctx.width = 1000
    win = _make_win(ctx)
    doc = win.screenplay_doc
    doc._asker = lambda what: "discard"            # a snap never saves: closing an edited story must not wait
    if state != "guide":                            # on a Save / Discard / Cancel nobody is there to answer
        assert win.open_campaign(_screenplay_campaign(state)), "the screenplay campaign must open"
        for _ in range(200):                           # the read runs on a worker
            if doc.result is not None:
                break
            _settle(2)
            _time.sleep(0.01)
        assert doc.result is not None, "the story read never landed -- snap void"
    win.tabs.setCurrentWidget(doc)
    _settle(6)
    want = {"guide": "noproject", "nostory": "nostory"}.get(state)
    if want:
        assert doc.guide_state == want, f"screenplay:{state}: shows {doc.guide_state!r} -- snap void"
        _grab(ctx, f"screenplay-{state}", doc)
        _close(win)
        return
    assert doc.guide_state is None, f"screenplay:{state}: a guide page shows ({doc.guide_state}) -- snap void"
    if state in ("scene", "narrow"):
        doc.show_beat(("scene", "S13"))
    elif state == "multi":
        doc.show_beat(("scene", "S15"))
    elif state == "changes":
        doc.show_beat(("changes", None))
    elif state == "lines":
        doc.modes.set_current("lines")
        doc.show_beat(("scene", "S13"), hl=(0, 11))
    elif state == "lines-narration":
        doc.modes.set_current("lines")
        doc.show_beat(("scene", "S15"), hl=(0, 0))
    elif state == "details":
        doc.modes.set_current("details")
        doc.show_beat(("scene", "S13"))
    elif state == "details-multi":
        doc.modes.set_current("details")
        doc.show_beat(("scene", "S15"))
    elif state == "act":
        doc.show_beat(("act", "III"))
    elif state == "review":
        doc.modes.set_current("lines")
        doc.verdict_pick.setCurrentIndex(doc.verdict_pick.findData("rework"))
        doc.show_beat(("scene", "S13"), hl=(0, 11))
        assert doc.verdict_btns["rework"].isChecked(), "screenplay:review: S13 is not marked -- snap void"
        print(f"      filter: {[doc.verdict_pick.itemText(i) for i in range(doc.verdict_pick.count())]}")
    elif state in ("review-outside", "review-broken"):
        path = doc.path.with_name("story.review.toml")
        text = path.read_text(encoding="utf-8")
        doc.show_beat(("scene", "S13"))
        if state == "review-outside":                  # (S13's note is the tab's own plus two remarks under it)
            old = 'note = "Freya\'s hard line lands; Hilde needs one more beat"\n'
            assert old in text, "screenplay:review-outside: S13's note moved -- snap void"
            path.write_text(text.replace(old, 'note = """\nFreya\'s hard line lands; Hilde needs one more beat\n'
                                              '- Freya goes from the confession to the outpost very fast.\n'
                                              '- "whilst" is British. The game is American."""\n')
                            + '\n[[verdict]]\nid = "S02"\nnote = "- \\"diaspora\\" is a modern word for Corvin."\n',
                            encoding="utf-8")
        else:
            path.write_text(text.replace('verdict = "keep"', 'verdict = keep'), encoding="utf-8")
        doc.verdict_btns["cut"].click()
        _settle(4)
        want = "both kept: S13" if state == "review-outside" else "The review was not saved"
        assert want in doc.note._full, f"screenplay:{state}: the status line says {doc.note._full!r} -- snap void"
        print(f"      status: {doc.note._full!r}\n      note: {doc.verdict_note.text()!r}")
    elif state == "edited":
        doc.modes.set_current("lines")
        doc.show_beat(("scene", "S13"), hl=(0, 12))
        doc.lines_ed.text.setPlainText("Why tell me this?")        # one edit, through the field
        doc.lines_ed._add()                                       # a second: a new line after it
        doc.lines_ed.text.setPlainText("Because you would find out.")
        _settle(4)
        assert doc.has_unsaved() and doc.save_btn.isEnabled(), "screenplay:edited: not unsaved -- snap void"
        print(f"      undo: {doc.undo_label()!r}; head: {doc.head_sum._full!r}")
    elif state == "problems":
        n = doc.problems.count()
        assert n >= 2, f"screenplay:problems: {n} problem rows -- snap void"
        doc.problems.setCurrentRow(0)
        print(f"      problems: {[doc.problems.item(i).text() for i in range(n)]}")
        print(f"      showing {doc._current} marked {doc._hl}")
    _settle(6)
    print(f"      route {doc.route.width()}x{doc.route.height()} in {doc.route_scroll.viewport().width()} px;"
          f" outline rows {sum(1 for _ in doc._items)}; splitter {doc.split.sizes()}")
    _grab(ctx, f"screenplay-{state}", doc)
    if state in ("scene", "multi", "problems"):
        _grab(ctx, f"screenplay-{state}-route", doc.route_scroll)
        _grab(ctx, f"screenplay-{state}-page", doc.page)
    if state in ("lines", "lines-narration", "details", "details-multi", "act", "edited", "review"):
        _grab(ctx, f"screenplay-{state}-centre", doc.views)
    if state.startswith("review-"):
        _grab_strip(ctx, f"screenplay-{state}-status", doc.note, 2)
    _close(win)


def snap_console(ctx: _Ctx, state: str) -> None:
    """The console read as a DOCUMENT: the multi-job log, the find bar's two highlight tiers, the no-match
    state, and the Jobs menu."""
    if state not in CONSOLE_STATES:
        raise ValueError(f"unknown console state {state!r} (know: {', '.join(CONSOLE_STATES)})")
    if state == "rows":
        _snap_console_rows(ctx)
        return
    if state == "floor":
        _snap_console_floor(ctx)
        return
    if state == "trace":
        _snap_console_trace(ctx)
        return
    win = _make_win(ctx)
    _seed_console(win)
    win._raise_console()
    if state == "find":
        win._open_find("wrote")
    elif state == "miss":
        win._open_find("walkmsh")            # a typo'd needle -> the 'no matches' tier
    _settle(8)
    if state == "jobs":
        # every verdict the menu draws (the no-emoji pass: each a shape AND a word) -- a Stop, and a job that is
        # still running, after the seeded done / done / failed
        idx = win._job_index
        for stamp, subject, code, stopped in (("09:43:30", "Deploy field 4005", 1, True),
                                              ("09:44:02", "Build field 4005", None, False)):
            head = f"[{stamp}] {subject}"
            idx.append({"head": head, "time": stamp, "subject": subject, "code": code, "stopped": stopped})
            win._log(head, "head")
            win._log_job_text("scene: camera k=14 ok")
        _settle(4)
        win._fill_jobs_menu()
        _grab(ctx, "console-jobs-menu", win._jobs_menu)
        # a popup is its OWN top-level window: the main window's flag does not reach it, so without its own the
        # menu flashed on the developer's desktop and took the mouse and keyboard (Enter would run the hot row)
        _hide_flag(win._jobs_menu)
        win._jobs_menu.popup(win._jobs_btn.mapToGlobal(win._jobs_btn.rect().bottomLeft()))
        _settle(4)
        acts = [a for a in win._jobs_menu.actions() if not a.isSeparator()]
        win._jobs_menu.setActiveAction(acts[0])           # the row under the pointer: its ACTIVE icon on the accent
        _settle(4)
        _grab(ctx, "console-jobs-menu-hot", win._jobs_menu)
        win._jobs_menu.hide()
    # The console body is the subject, so grab IT as well as the window: the panel is ~200px of a 850px
    # shot and a highlight tier judged from the downscaled whole is the 'sample the button, don't squint at
    # the screenshot' mistake this study already paid for.
    _grab(ctx, f"console-{state}", win)
    _grab(ctx, f"console-{state}-panel", win.console_panel)
    _close(win)


PANE_STATES = ("shut", "reopened", "editor", "roundtrip")


def _tab_walk(win) -> None:
    """Print what Tab reaches on the current tab: a 0-px stop is focus landing where nobody can see it."""
    stops, zero, guard = 0, [], set()
    for _ in range(400):
        if not win.focusNextChild():
            break
        f = win.focusWidget()
        if f is None or id(f) in guard:
            break
        guard.add(id(f))
        stops += 1
        if f.width() <= 0 or f.height() <= 0:
            zero.append(f"{type(f).__name__} {f.accessibleName()}".strip())
    print(f"      tab walk: {stops} stops, {len(zero)} at 0 px {zero}")


def snap_panes(ctx: _Ctx, state: str) -> None:
    """The central splitter's outer panes, per tab (direction C -- workspace/panes.py).

    'shut' / 'reopened': the owner's real [0, N, 0] layout, DRAGGED shut (moveSplitter is what a mouse drag
    calls and what emits splitterMoved; a setSizes is the app's own arithmetic and is not a preference, so a
    later tab change or resize would rightly undo it) and dragged open again. QSplitter parks a collapsed
    pane off-screen at 0 px without hiding it, so 'shut' must still show both handles and walk Tab with no
    0-px stop; 'reopened' is the risk that fix carries -- a body that was hidden has to come back laid out.

    'editor': the Editor tab, window-level, with a field open and its row selected -- the classic layout
    (tree + card) that the field-rendering tabs now swap away from. 'roundtrip': Behavior after its
    switcher was dragged wider, a trip to the Editor and back -- the tab must come back at ITS width."""
    if state not in PANE_STATES:
        raise ValueError(f"unknown panes state {state!r} (know: {', '.join(PANE_STATES)})")
    with _pin_setup_state(game=True, templates=True):
        win = _make_win(ctx)
        if state in ("editor", "roundtrip"):
            toml = _load_behavior_demo().make_behavior_field(_SCRATCH / "behavior_demo")
        else:
            toml = REPO / "ff9mapkit/examples/SHOWCASE/showcase.field.toml"
        if toml.exists():
            win.open_field(toml)         # a populated navigator + a real Inspector card to lose and regain
        _settle(8)
        sp = win._central_split
        if state in ("shut", "reopened"):
            win.tabs.setCurrentWidget(win.map)            # a tab whose panes are OPEN by declaration (Home,
            _settle(8)                                   # the no-field tabs and -- direction B -- the Editor's
            #                                              card start shut; the Map is the classic tab)
            before = sp.sizes()
            sp.moveSplitter(0, 1)
            sp.moveSplitter(sp.width(), 2)
            _settle(8)
            if state == "reopened":
                sp.moveSplitter(before[0], 1)
                sp.moveSplitter(sp.width() - before[2], 2)
                _settle(8)
        elif state == "editor":
            win.tabs.setCurrentWidget(win.editor_page)
            member = next(iter(win._member_items), None)
            if member:
                win._select_member(member)
            _settle(8)
        else:                                # roundtrip
            win.tabs.setCurrentWidget(win.behavior_doc)
            _settle(8)
            asked = sp.sizes()[0] + 60
            sp.moveSplitter(asked, 1)
            _settle(4)
            got = sp.sizes()
            win.tabs.setCurrentWidget(win.editor_page)
            _settle(8)
            on_editor = sp.sizes()
            win.tabs.setCurrentWidget(win.behavior_doc)
            _settle(8)
            print(f"      behavior dragged {got}  editor {on_editor}  behavior again {sp.sizes()}")
            assert sp.sizes()[0] == got[0], "Behavior did not come back at its own width"
        print(f"      tab {win.tabs.tabText(win.tabs.currentIndex())!r}  central_split {sp.sizes()}  "
              f"handles visible {[sp.handle(i).isVisible() for i in (1, 2)]}  "
              f"window floor {win.minimumSizeHint().width()}")
        _tab_walk(win)
        _grab(ctx, f"panes-{state}", win)
        _close(win)


def snap_form(ctx: _Ctx, state: str) -> None:
    """The field editor's LOGIC FORMS -- the surface that had no pinned snap at all, which is how a field
    could ship a placeholder ("a encounter name or id") that its own parser refused.

    Each state opens a writable copy of the boletta example with the section under test appended, selects
    that section's tree row through the shipped jump (``_goto_tree_section``), and grabs the FORM, not the
    window: a hint judged inside an 850px screenshot is the downscaled-review mistake. Guided mode is forced
    OFF here so the 'advanced' fields (the NPC model) are inline instead of inside a collapsed drawer -- a
    field hidden behind a disclosure cannot be read in a still.
    """
    if state not in FORM_STATES:
        raise ValueError(f"unknown form state {state!r} (know: {', '.join(FORM_STATES)})")
    body = {
        # blank scene -> the PLACEHOLDER is the subject (it must not promise a name the parser refuses)
        "encounter": '[encounter]\nfreq = 64\n',
        # a battle-scene NAME: legal TOML since the build resolves it -- it must render with NO error notice
        "encounter-named": '[encounter]\nscene = "BSC_EF_R007"\nfreq = 64\n',
        # the id-only catalogs (song) must say "id", not "name or id" -- the honest half of the same rule
        "music": "[music]\nloop_start = 0\n",
        # [[npc]] model takes an exact GEO name too (build.resolve_npc_model), same defect, same spec file
        "npc": None,
        # ONE BAD VALUE: the error notice under Position. The subject is every OTHER row -- a notice used
        # to crush the tallest one (the dialogue row's wrap preview), so the still must show the preview
        # box whole with its "fits" footer BELOW it, and no row with a stray gap before its hint.
        "npc-notice": None,
        # THE SAVE BAR, with the form scrolled to its END and one unsaved edit: the bar is pinned under
        # the page (it used to be the page's last row, off screen for most of an edit), Save is lit and
        # the line beside it says what is unsaved, Delete is alone at the far end -- and the form's last
        # row sits clear ABOVE the bar. This one grabs the scroll area, not the body: the bar is not in it.
        "npc-bar": None,
        # THE OVERFLOW WARNING: a three-line dialogue with one word no FF9 window can hold. The subjects
        # are the dialogue box and its wrap preview (four whole lines each, at every text size) and the
        # warning under the preview -- a px pin clipped it in half at 125% and 150% (GUI audit batch 7).
        "npc-overflow": None,
        # THE DRAWER THAT HOLDS AN ERROR, SHUT: Guided mode, a bad Animset id typed into the "Advanced
        # options" drawer (it opens), then the drawer shut again by the author. Its HEADER must still say
        # so -- "Advanced options  (1 problem)" in the error ink (GUI audit batch 7, review round).
        "npc-drawer": None,
        # THE COMPASS ON A TURNED CAMERA: the example's camera turned 60 degrees and its NPC given a
        # facing. The dial's letters must be turned with it, the words must name the SCREEN direction,
        # and a click at the bottom of the dial must come out "down on screen" -- on this camera that
        # is not south. The subject is the facing ROW, grabbed upscaled.
        "facing": None,
        # the spine tutorials' teaching subjects (S3/S4): a filled gateway + a named-flag chest
        "gateway": ('[[gateway]]\nto = 30002\nentrance = 0\n'
                    'zone = [[300, -400], [700, -400], [700, -800], [300, -800]]\n'),
        "chest": ('[[chest]]\npos = [0, 80]\nitem = ["Potion", 1]\nflag = "chest_potion"\n\n'
                  '[[flag]]\nname = "chest_potion"\nindex = 8720\n'),
        # a BARE item name + a sibling count -- a shape the build accepts. The form used to mount empty on
        # it (the formatter indexed "Potion" as a list); the subject is the item box reading "Potion, 5"
        "chest-scalar": '[[chest]]\npos = [0, 80]\nitem = "Potion"\ncount = 5\nflag = 8720\n',
        # a value NO box can show (an inline table): the page must say why there is no form, and where
        # to fix it, instead of a title over nothing
        "chest-unshowable": '[[chest]]\npos = [0, 80]\nitem = { a = 1 }\nflag = 8720\n',
        # an event that gives an item BY NAME -- valid (the build resolves it), and once a page asking the
        # author to fix it: the subject is the item box reading "Potion, 2" under its id/name label
        "event-item": ('[[event]]\nname = "gift"\ngive_item = ["Potion", 2]\nflag = 14664\n'
                       'zone = [[300, -400], [700, -400], [700, -800], [300, -800]]\n'),
        # a Choice whose FIRST option holds a value no box can show: the header form stays, and the
        # option's own slot says why it has no form (it used to raise out of the slot -- a blank slot)
        "choice-option-unshowable": ('[[choice]]\nzone = [[300, -400], [700, -400], [700, -800], [300, -800]]\n'
                                     'prompt = "Pull the lever?"\n'
                                     'options = [{ text = "Yes", give_item = { a = 1 } }, { text = "No" }]\n'),
        # the Flag form: a name and its save bit. The subject is the bit's help line -- it states the
        # band a flag may use, and that number is held to flags.py (tests/test_flag_band_docs.py).
        "flag": '[[flag]]\nname = "chest_potion"\nindex = 8720\n',
        # an event and a walk-on choice as the Workspace now adds them: each carries its once-flag,
        # and the subject is the ADVANCED Once-flag box that shows it (and lets the author clear it)
        "event": ('[[event]]\nname = "lever"\nmessage = "Click."\nflag = 14664\n'
                  'zone = [[300, -400], [700, -400], [700, -800], [300, -800]]\n'),
        "choice": ('[[choice]]\nzone = [[300, -400], [700, -400], [700, -800], [300, -800]]\n'
                   'trigger = "walk"\nprompt = "Pull the lever?"\nflag = 14744\n'
                   'options = [{ text = "Yes" }, { text = "No" }]\n'),
        # [[surface]]: the two ENUM combos filled, a floor index and a 4-point zone -- and a second,
        # floor-only row so the tree shows how a nameless row is labelled. No footstep_alt: the
        # Inspector beside it must say the alt surface is inaudible (912 on both).
        "surface": ('[[surface]]\nfootstep = "alt"\nblocks = "player"\nfloor = 0\n'
                    'zone = [[-600, -1200], [600, -1200], [600, -400], [-600, -400]]\n\n'
                    '[[surface]]\nfloor = 0\nblocks = "npc"\n'),
        # post-redesign: the tree node is a SUMMARY + the door to the Cutscene tab -- the subject
        # here is the summary card itself (per-scene lines + the accented "Open the Cutscene tab").
        # The step-editing surfaces are the cutscene:* snaps.
        "cutscene": ('[cutscene]\nonce = true\nsteps = [\n'
                     '  { say = "The hut is silent..." },\n  { wait = 30 },\n'
                     '  { say = "...for now." },\n]\n'),
        # THE DISPATCH through the summary: every scene named with its gate (the old form edited
        # scene #0 and hid the rest -- the summary must NOT repeat that lie by omission).
        "cutscene-dispatch": (
            '[[cutscene]]\nactors = ["Boletta"]\nrequires_scenario = 100\nset_scenario = 200\n'
            'steps = [\n  { say = "You came back." },\n  { walk = [0, 80], actor = "Boletta" },\n]\n\n'
            '[[cutscene]]\nactors = ["Boletta"]\nrequires_scenario = 300\n'
            'steps = [\n  { say = "It is finished." },\n]\n'),
    }[state]
    src = REPO / "ff9mapkit" / "examples" / "boletta"
    assert src.is_dir(), "cannot find the boletta example -- snap void"
    dst = _SCRATCH / f"form_{state}"
    if dst.exists():
        shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)                     # NEVER the bundled example: a form Save rewrites the oracle
    proj = dst / "boletta.field.toml"
    if body:
        proj.write_text(proj.read_text(encoding="utf-8") + "\n" + body, encoding="utf-8")
    elif state == "npc":                          # the example's NPC by GEO NAME instead of its numeric id
        txt = proj.read_text(encoding="utf-8")
        assert "model = 6300" in txt, "boletta's npc no longer carries `model = 6300` -- snap void"
        proj.write_text(txt.replace("model = 6300", 'model = "GEO_NPC_F0_BAR"'), encoding="utf-8")
    elif state == "facing":
        proj.write_text(_turn_camera(proj.read_text(encoding="utf-8"), face=32), encoding="utf-8")
    elif state == "npc-overflow":                 # one word no FF9 window holds -> the preview's warning
        txt = proj.read_text(encoding="utf-8")
        line = 'dialogue = "Grew here all by myself!"'
        assert line in txt, "boletta's npc no longer says `Grew here all by myself!` -- snap void"
        proj.write_text(txt.replace(line, 'dialogue = "Grew here all by myself!\\nThe '
                                    'Lindblumcastleskyportgrandcathedralbellows never stop.\\nBut the mist is '
                                    'thin today."'), encoding="utf-8")
    guided = ctx.guided
    ctx.guided = state == "npc-drawer"            # advanced fields inline -- a collapsed drawer is unreadable
    try:                                          # (except where the DRAWER is the subject)
        with _no_modals():                        # npc-notice leaves an unsaved edit: closing would prompt
            win = _make_win(ctx)
            assert win.open_field(proj), f"form:{state}: open_field refused the copy -- snap void"
            sect = "npc" if state == "facing" else state.split("-")[0]
            if sect in ("npc", "gateway", "chest", "flag", "event", "choice", "surface"):   # array tables: the group header has no
                win._goto_tree_section("GLADE", sect)         # form, select the ENTRY row
                win._select_object("GLADE", f"{sect}:0")
                assert win._payload(win.tree.currentItem())[2] == f"{sect}:0", \
                    f"form:{state}: never reached the {sect} row"
            else:
                win._goto_tree_section("GLADE", sect)
            _settle(6)
            if state == "npc-notice":
                from PySide6.QtWidgets import QFormLayout, QLineEdit, QPlainTextEdit
                _child_named(win.doc_host, QLineEdit, "Position (x, z)").setText("abc")
                _settle(8)

                def need(box):                    # a row's need AT ITS OWN WIDTH: its minimum (180px at 150%)
                    bl = box.layout()             # sat under the 204px it needs, so "no shorter than its minimum"
                    return (bl.totalHeightForWidth(box.width()) if bl is not None and bl.hasHeightForWidth()
                            else box.minimumSizeHint().height())   # could not fail (review of merged batch 7)
                pv = _child_named(win.doc_host, QPlainTextEdit, "Dialogue — in-game wrap preview")
                panel = pv.parentWidget()
                lay = win.doc_host_lay
                form = next(lay.itemAt(i).widget() for i in range(lay.count())
                            if lay.itemAt(i).widget() is not None
                            and isinstance(lay.itemAt(i).widget().layout(), QFormLayout))
                fl = form.layout()
                rows = [fl.itemAt(r, QFormLayout.ItemRole.FieldRole) for r in range(fl.rowCount())]
                starved = [(r, it.widget().height(), need(it.widget())) for r, it in enumerate(rows)
                           if it is not None and it.widget() is not None and it.widget().height() < need(it.widget())]
                print(f"      wrap-preview panel {panel.height()}px for the {need(panel)}px it needs at "
                      f"{panel.width()}px (minimum {panel.minimumSizeHint().height()}px, box {pv.height()}px); "
                      f"form {form.width()}px, floor {form.minimumSizeHint().width()}px; starved rows {starved}")
                assert not starved and panel.height() >= need(panel), \
                    "form:npc-notice: the notice squeezed a row of the form -- the defect this state pins"
            if state == "npc-overflow":
                import math
                from PySide6.QtGui import QFontMetricsF
                from PySide6.QtWidgets import QLabel, QPlainTextEdit
                pv = _child_named(win.doc_host, QPlainTextEdit, "Dialogue — in-game wrap preview")
                note = next((lb for lb in pv.parentWidget().findChildren(QLabel) if "overflow" in lb.text()),
                            None)
                assert note is not None, "form:npc-overflow: no overflow warning under the preview -- snap void"
                need = math.ceil(QFontMetricsF(note.font()).height())
                bar = pv.horizontalScrollBar()
                print(f"      overflow note {note.height()}px for a {need}px line; preview {pv.height()}px "
                      f"(viewport {pv.viewport().height()}px, line spacing {pv.fontMetrics().lineSpacing()}px, "
                      f"h-bar {'shown' if bar.isVisible() else 'hidden'} {bar.height()}px)")
                assert note.height() >= need, "form:npc-overflow: the warning is clipped -- the defect this pins"
            if state == "npc-drawer":
                from PySide6.QtWidgets import QLineEdit, QToolButton
                toggle = next((b for b in win.doc_host.findChildren(QToolButton)
                               if b.objectName() == "disclosureToggle"), None)
                assert toggle is not None, "form:npc-drawer: no Advanced options drawer (not Guided?) -- snap void"
                _child_named(win.doc_host, QLineEdit, "Animset id").setText("abc")
                _settle(8)
                assert toggle.isChecked(), "form:npc-drawer: the drawer did not open on its error"
                toggle.setChecked(False)                # the author shuts it over the known error
                _settle(12)
                ink = toggle.palette().color(toggle.foregroundRole()).name()
                print(f"      drawer header {toggle.text()!a}, ink {ink}, state {toggle.property('state')!r}")
                assert "(1 problem)" in toggle.text(), "form:npc-drawer: the shut drawer hides its error"
            if state == "chest-scalar":
                from PySide6.QtWidgets import QLineEdit
                box = _child_named(win.doc_host, QLineEdit, "Reward item (id/name, count)")
                assert box.text() == "Potion, 5", f"form:{state}: the item box reads {box.text()!r} -- snap void"
            if state in ("chest-unshowable", "choice-option-unshowable"):
                from PySide6.QtWidgets import QLabel
                note = win.doc_host.findChild(QLabel, "unshowableForm")
                assert note is not None and note.isVisible(), f"form:{state}: no page says why -- snap void"
                assert (state != "choice-option-unshowable" or "choice option" in note.text()), \
                    f"form:{state}: the note is not the option's own -- snap void"
            if state == "event-item":
                from PySide6.QtWidgets import QLineEdit
                box = _child_named(win.doc_host, QLineEdit, "Give item (id/name, count)")
                assert box.text() == "Potion, 2", f"form:{state}: the item box reads {box.text()!r} -- snap void"
            subject = win.doc_host                      # the document BODY, not the window (read the hints)
            if state == "facing":
                _snap_facing_row(ctx, win)
            if state == "npc-bar":
                from PySide6.QtWidgets import QLineEdit
                name = _child_named(win.doc_host, QLineEdit, "Name")
                name.setText(name.text() + " the Elder")
                bar = win.doc_scroll.verticalScrollBar()
                bar.setValue(bar.maximum())
                _settle(8)
                foot, vp = win.doc_scroll.footer(), win.doc_scroll.viewport().geometry()
                assert foot is not None and foot.isVisible(), "form:npc-bar: no save bar is pinned -- snap void"
                print(f"      save bar {foot.width()}x{foot.height()} under a {vp.width()}x{vp.height()} "
                      f"viewport; the form is {win.doc_host.height()}px tall and scrolled to its end")
                assert foot.geometry().top() == vp.bottom() + 1,                     "form:npc-bar: the save bar is not directly under the viewport -- it overlaps the page"
                subject = win.doc_scroll
            _grab(ctx, f"form-{state}", subject)
            if state == "surface":                      # + the tree's label for a nameless row, and the badge
                _grab(ctx, f"form-{state}-window", win)
            _close(win)
    finally:
        ctx.guided = guided


def _turn_camera(txt: str, yaw: int = -60, face=None) -> str:
    """The boletta example's toml with its camera TURNED (and, with ``face``, its NPC given a facing).
    A camera that is not turned cannot show what these states are for: on it north is up on screen,
    and a compass that ignored the camera would look exactly right."""
    assert "[camera]\npitch = " in txt, "boletta's [camera] no longer opens with pitch -- snap void"
    txt = txt.replace("[camera]\npitch = ", f"[camera]\nyaw = {yaw}\npitch = ", 1)
    if face is not None:
        assert "model = 6300" in txt, "boletta's npc no longer carries `model = 6300` -- snap void"
        txt = txt.replace("model = 6300", f"model = 6300\nface = {face}", 1)
    return txt


def _snap_facing_row(ctx: _Ctx, win) -> None:
    """``form:facing``: the facing row of the NPC form on a turned camera, before and after a click
    at the bottom of the dial. Void unless the compass read the camera (its top is "up on screen", its
    words name a screen direction) and that click lands on "down on screen"."""
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLabel, QLineEdit
    from ff9mapkit.workspace import facingdial
    dial = win.doc_host.findChild(facingdial.FacingDial)
    assert dial is not None, "form:facing: the NPC form has no compass -- snap void"
    box = _child_named(win.doc_host, QLineEdit, "Facing")
    words = next(w for w in win.doc_host.findChildren(QLabel) if w.objectName() == "facingWords")
    print(f"      facing {box.text()!r} reads {words.text()!r}; the top of the dial is world bearing "
          f"{dial.up():.1f} (0 = north), {dial.width()}x{dial.height()} px")
    assert dial.screen_up() and abs(dial.up()) > 20.0, \
        "form:facing: the compass is not turned to the camera -- snap void"
    assert " on screen" in words.text(), "form:facing: the words do not name a screen direction -- snap void"
    _grab_strip(ctx, "form-facing-row", dial.parentWidget(), 3)
    QTest.mouseClick(dial, Qt.MouseButton.LeftButton, pos=QPoint(dial.width() // 2, dial.height() - 14))
    _settle(4)
    print(f"      a click at the bottom of the dial: facing {box.text()!r} reads {words.text()!r}")
    assert words.text().endswith("down on screen"), \
        "form:facing: the bottom of the dial is not 'down on screen' -- snap void"
    assert box.text() not in ("", "0"), "form:facing: on a turned camera 'down on screen' is not south -- snap void"
    _grab_strip(ctx, "form-facing-row-clicked", dial.parentWidget(), 3)


INSPECTOR_ROWS = {"npc": "npc:0", "problem": "npc:1", "list": "npc", "flag": "flag:0", "held": "prop:0",
                  "field": "field", "tree": "npc:0", "rename": "npc:0", "turned": "npc:0",
                  "crowded": "npc:3"}


def _open_insp_card(win) -> None:
    """Open the Editor's card beside the room, the way the author does (one drag of its edge), when it starts shut
    (direction B): grabbed shut, the card's scroll area is 0 px wide and the snap "grabbed nothing"."""
    sp = win._central_split
    if sp.sizes()[2] == 0:
        sp.moveSplitter(sp.width() - 300, 2)
        _settle(6)


def _snap_inspector_doors(ctx: _Ctx) -> None:
    """``insp:doors`` -- a two-field campaign, built in scratch: GLADE (the entry) has two doors into
    TRAIL, one whose entrance TRAIL has an arrival row for and one it does not, and TRAIL has an
    arrival row no door uses. The subject is TRAIL's Player card: which door lands where."""
    from ff9mapkit import campaign as C
    root = _SCRATCH / "insp_doors"
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    members = [C.Member(100, 30100, "GLADE", "borrow", 11, "", "GLADE/GLADE.field.toml", False),
               C.Member(101, 30101, "TRAIL", "borrow", 11, "", "TRAIL/TRAIL.field.toml", False)]
    edges = [{"frm": "GLADE", "to": "TRAIL", "entrance": 2, "story_conditional": False},
             {"frm": "GLADE", "to": "TRAIL", "entrance": 5, "story_conditional": False}]
    plan = C.CampaignPlan(name="Demo", mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="GLADE", entry_entrance=0,
                          members=members, edges=edges, seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for nm in ("GLADE", "TRAIL"):
        (root / nm).mkdir()
    (root / "GLADE" / "GLADE.field.toml").write_text(
        '[field]\nid = 30100\nname = "GLADE"\narea = 11\n\n[player]\nspawn = [0, 0]\n\n'
        '[[gateway]]\nname = "east gate"\nto = 30101\nentrance = 2\n'
        'zone = [[900, -400], [1100, -400], [1100, -800], [900, -800]]\n\n'
        '[[gateway]]\nname = "west gate"\nto = 30101\nentrance = 5\n'
        'zone = [[-1100, -400], [-900, -400], [-900, -800], [-1100, -800]]\n', encoding="utf-8")
    (root / "TRAIL" / "TRAIL.field.toml").write_text(
        '[field]\nid = 30101\nname = "TRAIL"\narea = 11\n\n'
        '[walkmesh]\nquad = [[-1200, 400], [1200, 400], [1200, -1800], [-1200, -1800]]\n\n'
        '[player]\nspawn = [0, -700]\n\n'
        '[[player.arrival]]\nentrance = 2\npos = [-900, -600]\nface = 192\n\n'
        '[[player.arrival]]\nentrance = 7\npos = [600, 100]\n', encoding="utf-8")
    win = _make_win(ctx)
    assert win.open_campaign(root / "campaign.toml"), "insp:doors: the scratch campaign must open -- snap void"
    win._goto_row("TRAIL", "player")
    _settle(8)
    _open_insp_card(win)
    body = win.insp_body.text()
    assert "DOORS THAT ARRIVE HERE" in body, "insp:doors: the Player card lists no doors -- snap void"
    print(f"      {body.count('goto:obj:GLADE:gateway:')} door link(s); "
          f"{'an' if 'no arrival row for entrance' in body else 'NO'} uncovered entrance, "
          f"{'an' if 'no door in this campaign arrives' in body else 'NO'} unused arrival row")
    _grab(ctx, "insp-doors", win._insp_scroll)
    _close(win)


def _snap_inspector_unreachable(ctx: _Ctx) -> None:
    """``insp:unreachable`` -- a two-field campaign with no doors, built in scratch: GLADE is the entry and
    TRAIL cannot be reached from it. The subject is TRAIL's field card and its error line, inked in the
    derived ``error_text`` (the raw ``error`` hue read 3.40:1 as text on nord's page)."""
    from ff9mapkit import campaign as C
    root = _SCRATCH / "insp_unreachable"
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    members = [C.Member(100 + i, 30100 + i, nm, "borrow", 11, "", f"{nm}/{nm}.field.toml", False)
               for i, nm in enumerate(("GLADE", "TRAIL"))]
    plan = C.CampaignPlan(name="Isle", mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="GLADE", entry_entrance=0,
                          members=members, edges=[], seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for i, nm in enumerate(("GLADE", "TRAIL")):
        (root / nm).mkdir()
        (root / nm / f"{nm}.field.toml").write_text(
            f'[field]\nid = {30100 + i}\nname = "{nm}"\narea = 11\n\n[player]\nspawn = [0, 0]\n',
            encoding="utf-8")
    win = _make_win(ctx)
    try:                                       # a failed check must not leak the window (shell_b5's row 7)
        assert win.open_campaign(root / "campaign.toml"), \
            "insp:unreachable: the scratch campaign must open -- snap void"
        win.tree.setCurrentItem(win._member_items["TRAIL"])
        _settle(8)
        _open_insp_card(win)
        body = win.insp_body.text()
        assert "unreachable from the entry" in body, "insp:unreachable: TRAIL's card does not say so -- snap void"
        ink = win._derived("error_text")
        # the line leads with the alert-error mark's <img> in its ink (shell._warn_line: never the warning glyph),
        # and its words SAY it is a problem (the picture is U+FFFC to a screen reader)
        assert f'color:{ink};"><img ' in body and "&nbsp;Problem: unreachable from the entry" in body, \
            f"insp:unreachable: the line is not inked {ink}, marked and spoken -- snap void"
        print(f"      error line inked {ink} (raw error {win.pal['error']}) on {win.pal['bg']}")
        _grab(ctx, "insp-unreachable", win._insp_scroll)
    finally:
        _close(win)


def _snap_inspector_rename(ctx: _Ctx, proj) -> None:
    """Rename the NPC three other rows name, through its form's own Name box and Save button."""
    from PySide6.QtWidgets import QLineEdit, QPushButton
    win = _make_win(ctx)
    assert win.open_field(proj), "insp:rename: open_field refused the copy -- snap void"
    win._goto_tree_section("GLADE", "choice")              # so the choice's row exists to be relabelled
    win._goto_tree_section("GLADE", "npc")
    win._select_object("GLADE", "npc:0")
    _settle(8)
    _child_named(win.doc_host, QLineEdit, "Name").setText("Morel")
    next(b for b in win.doc_scroll.footer().findChildren(QPushButton) if b.text() == "Save").click()
    _settle(8)
    data = win._doc("GLADE").data
    # ASCII on the way out: the banner leads with a check mark, and a cp1252 console refuses it
    def _ascii(s):
        return str(s).strip().encode("ascii", "replace").decode()
    rows = [win.problems.item(i).text() for i in range(win.problems.count())]
    print(f"      banner: {_ascii(win.banner.text())}")
    print(f"      rows:   {[_ascii(r) for r in rows]}")
    print(f"      save bar: {_ascii(win._save_state.fullText())}")
    assert any("renamed in" in r for r in rows) and "renamed" not in win.banner.text(), \
        "insp:rename: the rename is not reported as a row under the result line -- snap void"
    assert data["choice"][0]["npc"] == "Morel" and data["prop"][0]["attach_to"] == "Morel", \
        "insp:rename: the rows that named the NPC were not renamed with it -- snap void"
    assert win._object_item("GLADE", "choice:0").text(0).startswith("Morel:"), \
        "insp:rename: the choice's tree row still wears the old name -- snap void"
    _grab(ctx, "insp-rename", win)
    _close(win)


def snap_inspector(ctx: _Ctx, state: str) -> None:
    """The INSPECTOR's card and the project TREE beside it -- the two side panes of the field editor.

    One field with every kind of tie in it (a flag an NPC waits on, a prop it holds, a choice it
    opens, an event and a choice option that set the flag, a chest that keeps its opened state in a
    second flag) plus one row with a problem and one unplaced row. Each state selects a row and grabs
    the PANE, not the window -- a 16px glyph or a 3px map mark judged inside an 850px screenshot is
    the downscaled-review mistake:

    * ``npc``     a placed row: the room map with it picked, then what it is, then its ties as links
    * ``problem`` a row with a problem: the problem is the FIRST thing its card says
    * ``list``    a list: every placed row of the kind picked on the map, the problem rows named
    * ``flag``    a row with no place: no map, and everything that sets or reads it
    * ``held``    a row with no place of its OWN: the map picks its holder and the card says so
    * ``field``   the whole room, nothing picked, and the field's problem rows as links
    * ``tree``    the tree: one glyph per kind, an empty list dimmed like an unset section, and the
                  problem mark on the row that has one, on its list and on the field
    * ``rename``  an NPC renamed and saved: the result line names the rows that were renamed with it
                  (grabs the window -- the subject is the banner, the tree's relabelled choice and the card)
    * ``doors``   a two-field campaign's Player card: which doors arrive, and where each one lands
    * ``unreachable`` a two-field campaign with no doors: the far field's card and its error line, inked in
                  the derived error_text
    * ``crowded`` a guard standing 78 from Boletta (two NPCs take up 112): the pair ringed and tied on the
                  map in the warning ink, and the guard's card saying so first
    """
    if state not in INSPECTOR_STATES:
        raise ValueError(f"unknown insp state {state!r} (know: {', '.join(INSPECTOR_STATES)})")
    if state == "doors":
        _snap_inspector_doors(ctx)
        return
    if state == "unreachable":
        _snap_inspector_unreachable(ctx)
        return
    body = (
        '[[flag]]\nname = "gate_open"\nindex = 8712\n\n[[flag]]\nname = "spare"\nindex = 8720\n\n'
        '[[npc]]\nname = "Typo"\npreset = "vivvi"\npos = [800, -1200]\nface = 64\n\n'
        '[[npc]]\nname = "Unplaced"\npreset = "vivi"\n\n'
        '[[prop]]\nname = "Staff"\nprop = "barrel"\nattach_to = "Boletta"\n\n'
        '[[prop]]\nprop = "barrel"\npos = [-900, -1300]\n\n'
        '[[event]]\nname = "Lever"\nmessage = "Click."\nset_flag = ["gate_open", 1]\n'
        'zone = [[500, -100], [900, -100], [900, -500], [500, -500]]\n\n'
        '[[gateway]]\nname = "Exit"\nto = 100\nentrance = 0\nrequires_flag = "gate_open"\n'
        'zone = [[-300, -1650], [300, -1650], [300, -1931], [-300, -1931]]\n\n'
        '[[chest]]\npos = [-1000, 0]\nitem = ["Potion", 1]\nflag = "spare"\n\n'
        '[[marker]]\nname = "stage"\npos = [200, -900]\n\n'
        '[[choice]]\nnpc = "Boletta"\nprompt = "Shall I open the gate?"\n'
        '[[choice.options]]\ntext = "Yes"\nset_flag = ["gate_open", 1]\n'
        '[[choice.options]]\ntext = "No"\n')
    src = REPO / "ff9mapkit" / "examples" / "boletta"
    assert src.is_dir(), "cannot find the boletta example -- snap void"
    dst = _SCRATCH / f"insp_{state}"
    if dst.exists():
        shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)                     # NEVER the bundled example
    proj = dst / "boletta.field.toml"
    txt = proj.read_text(encoding="utf-8")
    assert 'name = "Boletta"\n' in txt, "boletta's npc is no longer called Boletta -- snap void"
    txt = txt.replace('name = "Boletta"\n', 'name = "Boletta"\nface = 0\nrequires_flag = "gate_open"\n', 1)
    if state == "turned":                         # the same room through a camera turned 60 degrees
        txt = _turn_camera(txt)
    if state == "crowded":                        # a guard at Boletta's elbow: npc:3, after Typo + Unplaced
        body += '\n[[npc]]\nname = "Guard"\npreset = "vivi"\npos = [-160, -400]\nface = 192\n'
    proj.write_text(txt + "\n" + body, encoding="utf-8")
    if state == "rename":
        with _no_modals():
            _snap_inspector_rename(ctx, proj)
        return
    win = _make_win(ctx)
    try:                                          # a failed check must not leak the window into
                                                  # the next surface of an `all` sweep
        assert win.open_field(proj), f"insp:{state}: open_field refused the copy -- snap void"
        key = INSPECTOR_ROWS[state]
        win._goto_tree_section("GLADE", key.split(":")[0])
        if ":" in key or key == "field":
            win._select_object("GLADE", key)
        _settle(8)
        sp = win._central_split                            # the jumps land on the Editor, whose card starts shut
        if sp.sizes()[2] == 0:                             # beside its room (direction B): open it the way the
            sp.moveSplitter(sp.width() - 300, 2)           # author does, with one drag of its edge
            _settle(6)
        assert win._payload(win.tree.currentItem())[2] == key, f"insp:{state}: never reached the {key} row"
        sk = win.insp_sketch
        print(f"      room map {'shown' if sk.isVisible() else 'hidden'} {sk.width()}x{sk.height()}, "
              f"{len(sk.marks())} placed, picked {sorted(sk.selected()) or 'nothing'}")
        if state == "flag":
            assert not sk.isVisible(), "insp:flag: a room map over a row that has no place -- snap void"
        else:
            assert sk.isVisible(), f"insp:{state}: the room map is not showing -- snap void"
        if state == "held":
            assert sk.selected() == frozenset({"npc:0"}), "insp:held: the map did not pick the holder -- snap void"
        said = getattr(win, "_sketch_screen", "")
        if state == "turned":
            # the screen mark under the N mark, the sentence it stands for at the top of the card, and the
            # row's facing said twice over: the world's word, then where that is on the picture
            body_txt = win.insp_body.text()
            print(f"      screen mark at {sk.screen_mark_rect()}; the card says {said!r}")
            assert sk.screen_mark_rect() is not None and said.startswith("Up on screen is "), \
                "insp:turned: the map draws no screen mark for a turned camera -- snap void"
            assert said in body_txt and " on screen)" in body_txt, \
                "insp:turned: the card does not say where the row faces on screen -- snap void"
            _grab_strip(ctx, "insp-turned-map", sk, 3)
        elif state == "crowded":                  # ONE chain with "turned": a bare `if` sent "turned" into
            # the else below, which demands NO screen mark -- the very mark turned just proved, so the
            # surface could never pass
            pairs = [(c.a.label, c.b.label, round(c.apart), round(c.need)) for c in sk.crowds()]
            print(f"      too close: {pairs}; rings {[(round(q.x()), round(q.y()), round(r, 1)) for q, r in sk.crowd_rings()]}")
            assert any({a, b} == {"NPC 'Boletta'", "NPC 'Guard'"} for a, b, _d, _n in pairs), \
                "insp:crowded: the map holds no Boletta/Guard pair -- snap void"
            assert "too close to NPC &#x27;Boletta&#x27;" in win.insp_body.text(), \
                "insp:crowded: the guard's card does not say it stands too close -- snap void"
            _grab_strip(ctx, "insp-crowded-map", sk, 3)
        else:                                         # a camera that is NOT turned draws no mark and says nothing
            assert sk.screen_mark_rect() is None and not said, \
                f"insp:{state}: a screen mark on a camera that is not turned -- snap void"
        _grab(ctx, f"insp-{state}", win.tree if state == "tree" else win._insp_scroll)
        if state == "npc":
            _grab(ctx, f"insp-{state}-window", win)   # ...and once in context, beside the tree and the form
    finally:
        _close(win)


# The tab -> Workspace-attribute map, module-level so docsite/shots.py (the Manual's screenshot
# job) can open the same surfaces without re-owning the mapping.
TAB_ATTRS = {"build": "build_deploy", "import": "import_field",
             "models": "models_doc", "battle": "battle", "story": "story_state",
             "items": "item_equip"}


def snap_tab(ctx: _Ctx, tab: str) -> None:
    if tab == "coop":
        # tab:coop unpinned rendered THIS machine's real [Netsync] state -- including the developer's
        # real SessionCode painted into the code field and saved into the PNG record. The coop:<state>
        # surfaces own this tab with every input pinned.
        print("  tab:coop is pinned-only -- use coop:<state> (see --list)")
        return
    if tab == "world":
        print("  tab:world is owned by world:<state> (guide | nogame | atlas -- see --list)")
        return
    if tab == "import-rooms":
        # The Import tab after a test-room sweep ended while the author was on ANOTHER tab (batch 8,
        # audit :102): the line under 'Suggest a test room…' says what it found, instead of a picker
        # popping over that tab. No sweep runs: the result is handed in, keyed on a pinned stand-in
        # install path (never this machine's).
        from types import SimpleNamespace
        from ff9mapkit import config as _cfg
        orig = _cfg.find_game_path
        _cfg.find_game_path = lambda *_a, **_k: Path("C:/FF9")
        try:
            win = _make_win(ctx)
            doc = win.import_field
            win.tabs.setCurrentWidget(win.build_deploy)
            _settle()
            doc._pick_realfield = lambda **_k: (_ for _ in ()).throw(
                AssertionError("tab:import-rooms: the picker opened over another tab -- snap void"))
            sweep = SimpleNamespace(rooms=[SimpleNamespace(field_id=i) for i in (50, 52, 100)])
            doc._on_rooms_ready(doc._game_key(), sweep)
            win.tabs.setCurrentWidget(doc)
            _settle()
            assert doc.rooms_note.isVisible(), "tab:import-rooms: no note under Suggest -- snap void"
            _grab(ctx, f"tab-{tab}", win)
            _close(win)
        finally:
            _cfg.find_game_path = orig
        return
    if tab == "story-edit":
        # Story State's Edit page with NO save open (no save is ever read here): the Set / Clear flag
        # hints and the Preview / Apply buttons, which stay off until a slot can be edited (batch 7)
        win = _make_win(ctx)
        win.tabs.setCurrentWidget(win.story_state)
        win.story_state.tabs.setCurrentIndex(win.story_state.tabs.count() - 1)
        assert not win.story_state.apply_btn.isEnabled(), "tab:story-edit: Apply is live with no save -- snap void"
        _grab(ctx, f"tab-{tab}", win)
        _close(win)
        return
    if tab == "build-invalid":
        # the Build tab aimed at a campaign.toml whose [[field]] row lost its `toml` key: it says why it
        # cannot build that file, and Check says it again in Problems (batch 8, M4) -- scratch, never a real one
        d = _SCRATCH / "build_invalid"
        d.mkdir(parents=True, exist_ok=True)
        camp = d / "campaign.toml"
        camp.write_text('[campaign]\nname = "C"\nmod_folder = "FF9CustomMap"\n\n'
                        '[[field]]\nid = 30100\nname = "A"\nsource = 100\n', encoding="utf-8")
        win = _make_win(ctx)
        win.build_deploy.set_target(str(camp))
        assert win.build_deploy.kind == "invalid", "tab:build-invalid: the broken campaign was routed -- snap void"
        assert win.build_deploy.crumb_label() == "cannot build · campaign.toml", \
            "tab:build-invalid: the breadcrumb shows the internal kind word -- snap void"
        assert win.build_deploy.rev.text() == "Revert campaign", \
            "tab:build-invalid: Revert no longer names the deploy it undoes -- snap void"
        win.tabs.setCurrentWidget(win.build_deploy)
        win.build_deploy.on_check()
        _settle(4)
        _grab(ctx, f"tab-{tab}", win)
        _close(win)
        return
    if tab == "scene-broken":
        # a field whose sibling scene.toml does not parse opens WITHOUT it, and the banner + the field's card
        # name the scene file and its error (batch 8, M3) -- scratch, never a real one
        d = _SCRATCH / "scene_broken"
        d.mkdir(parents=True, exist_ok=True)
        fld = d / "room.field.toml"
        fld.write_text('[field]\nid = 30999\nname = "ROOM"\narea = 11\n\n[camera]\nborrow = "c.bgx"\n',
                       encoding="utf-8")
        (d / "room.scene.toml").write_text('[[npc]]\nname = Vivi\npos = [1, 2]\n', encoding="utf-8")
        win = _make_win(ctx)
        assert win.open_field(fld), "tab:scene-broken: the field did not open -- snap void"
        assert "room.scene.toml" in win.banner.text(), "tab:scene-broken: the banner does not name it -- snap void"
        _settle(4)
        _grab(ctx, f"tab-{tab}", win)
        _close(win)
        return
    attr = TAB_ATTRS[tab]
    win = _make_win(ctx)
    win.tabs.setCurrentWidget(getattr(win, attr))
    _grab(ctx, f"tab-{tab}", win)
    _close(win)


class _grab_next_dialog:
    """Patch QDialog.exec: show hidden-rendered, grab EVERY dialog the flow opens, reject.

    QFileDialog statics are stubbed to '' so no native picker can hang the run. ``prepare(dlg)``, when
    given, runs on the shown dialog before the grab -- a state only reachable from INSIDE the modal
    (a button pressed in it) is still photographed through the real opener.
    """

    def __init__(self, ctx: _Ctx, name: str, prepare=None):
        self.ctx, self.name, self.count = ctx, name, 0
        self.prepare = prepare

    def __enter__(self):
        self._exec = QDialog.exec
        self._file = (QFileDialog.getOpenFileName, QFileDialog.getSaveFileName,
                      QFileDialog.getExistingDirectory)
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
        # The static message boxes exec in C++ (they never consult the Python QDialog.exec patch below)
        # and would hang the run as a REAL modal. Stub them to their default answer, loudly.
        self._msg = (QMessageBox.warning, QMessageBox.information, QMessageBox.question, QMessageBox.critical)

        def _msg_stub(name, ret):
            def stub(_parent, title, text, *a, **k):
                print(f"      [{name}] {title}: {text}".splitlines()[0])
                return ret
            return staticmethod(stub)

        QMessageBox.warning = _msg_stub("warning", QMessageBox.StandardButton.Ok)
        QMessageBox.information = _msg_stub("information", QMessageBox.StandardButton.Ok)
        QMessageBox.question = _msg_stub("question", QMessageBox.StandardButton.No)
        QMessageBox.critical = _msg_stub("critical", QMessageBox.StandardButton.Ok)
        me = self

        def exec_(dlg):
            me.count += 1
            suffix = "" if me.count == 1 else f"-{me.count}"
            _hide_flag(dlg)
            dlg.show()
            _settle()
            if me.prepare is not None:
                me.prepare(dlg)
                _settle()
            img = dlg.grab().toImage()
            path = me.ctx.png(f"{me.name}{suffix}")
            img.save(str(path))
            me.ctx.report(f"{me.name}{suffix}", dlg, path)
            dlg.close()
            return int(QDialog.DialogCode.Rejected)

        QDialog.exec = exec_
        return self

    def __exit__(self, *exc):
        QDialog.exec = self._exec
        (QFileDialog.getOpenFileName, QFileDialog.getSaveFileName,
         QFileDialog.getExistingDirectory) = self._file
        (QMessageBox.warning, QMessageBox.information,
         QMessageBox.question, QMessageBox.critical) = self._msg
        return False


#: The available height a 1920x1080 display at 150% Windows scaling leaves: 720 logical px, less a 48px taskbar.
#: The short screen the Setup & Health audit row (GUI audit batch 7, D1) was on.
SHORT_SCREEN_H = 1080 / 1.5 - 48


def _open_setup_short(win) -> None:
    """Setup & Health on a SHORT screen: the dialog's room pinned to fit_dialog's share of :data:`SHORT_SCREEN_H`
    (``widgets.MODAL_HEIGHT_SHARE``, the one number) through its own seam (``_room_height``), so this machine's
    monitor cannot decide whether the report has to scroll. Snap it at --scale 150: the report must scroll and
    the console sit at its floor, with no row cut at the viewport's edge."""
    from ff9mapkit.workspace import setupdialog, widgets
    room = int(SHORT_SCREEN_H * widgets.MODAL_HEIGHT_SHARE)
    real = setupdialog.SetupHealthDialog._room_height
    setupdialog.SetupHealthDialog._room_height = lambda self: room
    try:
        win._open_setup()
    finally:
        setupdialog.SetupHealthDialog._room_height = real


def _open_palette(win) -> None:
    """The Ctrl-K palette over the window's real command index, filtered to rows that carry a key ("new": New
    Field Ctrl+N, New Campaign Ctrl+Shift+N, beside rows that carry none) -- the shortcut column, which led with
    U+2328 KEYBOARD (a colour emoji) until the no-emoji pass."""
    from ff9mapkit.workspace.palette import CommandPalette
    p = CommandPalette(win, win._command_index(), win.pal)
    p.q.setText("new")
    p.exec()


def _open_palette_nomatch(win) -> None:
    """The Ctrl-K palette over the window's real command index, with a query nothing matches: the "Nothing
    matches" row (GUI audit batch 7, D6) in place of an empty list. Built as ``_open_palette`` builds it."""
    from ff9mapkit.workspace.palette import CommandPalette
    p = CommandPalette(win, win._command_index(), win.pal)
    p.q.setText("zqxjv")
    p.exec()


def _open_campaign_newgame(win) -> None:
    """Open BuildDoc's named 'a campaign deploy will wipe your New Game entry' 3-button confirm with a
    fabricated plan + casualty id, so the harness can grab a surface that only appears when a live New-Game
    override exists on the machine."""
    from types import SimpleNamespace
    bd = win.build_deploy
    bd.plan = SimpleNamespace(name="Demo Campaign", members=[0, 1, 2], mod_folder="FF9CustomMap")
    bd._confirm_campaign_deploy(4100, "Reach each screen in-game via ~ -> Warp.")


def _child_named(root, cls, name):
    """One widget by its ACCESSIBLE NAME -- the handle a form's Browse buttons carry (they all read
    "Browse…"). Raises rather than returning None: a snap that silently found no opener is the
    dead-opener incident this file already paid for once (`on_fork_battle` behind a hasattr guard)."""
    for w in root.findChildren(cls):
        if w.accessibleName() == name:
            return w
    raise AssertionError(f"no {cls.__name__} named {name!r} on this surface -- snap void")


def _anim_field_project(pin) -> Path:
    """A writable boletta copy whose NPC wears the PINNED model and whose cutscene step is an
    ANIMATION on it -- so both animation Browse call sites open scoped to a rig whose frames the pin
    seeded (an unscoped picker would photograph an empty list and prove nothing)."""
    src = REPO / "ff9mapkit" / "examples" / "boletta"
    assert src.is_dir(), "cannot find the boletta example -- snap void"
    dst = _SCRATCH / "form_anim"
    if dst.exists():
        shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)                     # NEVER the bundled example: a form Save rewrites the oracle
    proj = dst / "boletta.field.toml"
    txt = proj.read_text(encoding="utf-8")
    assert "model = 6300" in txt, "boletta's npc no longer carries `model = 6300` -- snap void"
    txt = txt.replace("model = 6300", f'model = "{pin.geo}"')
    txt += ('\n[cutscene]\nactors = ["Boletta"]\nsteps = [ { animation = "%s" } ]\n'
            % pin.label)
    proj.write_text(txt, encoding="utf-8")
    return proj


def _snap_anim_dialog(ctx: _Ctx, key: str) -> None:
    """The two animation pickers, opened through their REAL call sites (a bare _make_win has no open
    field, so a hand-called constructor would photograph a surface no user can reach):

      * ``anim-picker``    -- the CUTSCENE step editor's Browse (the DOC tab, post-redesign), on an
        `animation` step whose actor is the field's own NPC (CutsceneDoc -> shell._actor_model_hint);
      * ``animset-picker`` -- the [[npc]] form's `anims` Browse (forms_qt's browse closure ->
        shell._pick's early return).

    Wrapped in _pin_anim_cache so the gesture picker's preview pane paints a REAL frame from a warm
    cache instead of "rendering…".
    """
    from PySide6.QtWidgets import QComboBox, QLineEdit, QPushButton
    from ff9mapkit.editor import forms as _forms
    guided = ctx.guided
    ctx.guided = False                            # `anims` is an advanced field: a collapsed drawer has no button
    with _pin_anim_cache() as pin:
        proj = _anim_field_project(pin)
        win = _make_win(ctx)
        win.model_thumbs.hold()                   # the Models tab's cold refill must not race the grab
        try:
            assert win.open_field(proj), f"dlg-{key}: open_field refused the copy -- snap void"
            with _grab_next_dialog(ctx, f"dlg-{key}") as g:
                if key == "animset-picker":
                    win._goto_tree_section("GLADE", "npc")
                    win._select_object("GLADE", "npc:0")
                    _settle(6)
                    _child_named(win, QPushButton, "Browse Movement clips").click()
                else:
                    win.tabs.setCurrentWidget(win.cutscene_doc)   # the DOC owns the step editor now
                    _settle(6)
                    doc = win.cutscene_doc
                    if doc._stack.currentWidget() is doc._guide_page:
                        doc._add_scene()               # a scene to host the step (in-memory copy)
                    doc._add_step()
                    _settle(2)
                    combo = _child_named(win, QComboBox, "Cutscene step type")
                    combo.setCurrentIndex(list(_forms.STEP_KIND).index("animation"))
                    _child_named(win, QLineEdit, "Cutscene step value").setText(pin.label)
                    _child_named(win, QComboBox, "Cutscene step actor").setEditText("Boletta")
                    _settle()
                    _child_named(win, QPushButton,
                                 "Browse animations this actor's model can play").click()
            if g.count == 0:
                print(f"  dlg-{key}: NO dialog opened (flow bailed before exec)")
        finally:
            win.model_thumbs.release()
            ctx.guided = guided
        _close(win)


# The dialog -> opener map, module-level so docsite/shots.py + docsite/uiharvest.py open the
# same surfaces without re-owning the flows (the TAB_ATTRS pattern).
DIALOG_OPENERS = {
    "new-field":     lambda w: w.on_new_field(),
    "new-campaign":  lambda w: w.on_new_campaign(),
    "new-journey":   lambda w: w.on_new_journey(),
    "fork-regions":  lambda w: w.import_field.open_region_catalog(),
    "import-fields": lambda w: w.import_field.on_find(),
    "setup":         lambda w: w._open_setup(),
    "setup-short":   _open_setup_short,
    "palette":       _open_palette,
    "palette-nomatch": _open_palette_nomatch,
    "prefs":         lambda w: w._open_preferences(),
    "about":         lambda w: w._open_about(),
    "concept-map":   lambda w: w._show_concept_map(),
    "infohub":       lambda w: w._open_catalog(),
    "updates":       lambda w: w._open_update_dialog(),
    # the real opener is _fork_dialog (the first cut guessed `on_fork_battle` behind a hasattr guard,
    # which made this surface permanently, silently dead -- caught by the round's adversarial review)
    "fork-battle":   lambda w: w.battle._fork_dialog(),
    # the named 3-button 'a campaign deploy will wipe your New Game entry' confirm -- fabricate a plan
    # + a casualty so the modal has something to name (BuildDoc._confirm_campaign_deploy).
    "campaign-newgame": _open_campaign_newgame,
    # rung P6: the World tab's Save as prefab dialog, opened by the function its menu entry calls (ask_save), on an
    # invented draft: a sink (greyed), then an island and the mountain and hill on it (ticked)
    "prefab-save":   lambda w: __import__("ff9mapkit.workspace.worldprefabsave", fromlist=["ask_save"]).ask_save(
        w, [{"row": {"table": "sink"}, "label": "sink at 412, -230"},
            {"row": {"table": "island", "ground": "desert"}, "label": "island r60 seed 5 at 672, -608"},
            {"row": {"table": "mountain"}, "label": "mountain 19,3 at 664, -604, turned 90"},
            {"row": {"table": "hill"}, "label": "hill r14 at 650, -590"}], {"desert-isle"}),
}


def _fork_battle_reading(dlg) -> None:
    """dlg:fork-battle-reading -- press the BBG row's Browse… with the install read parked (its worker
    never starts, so nothing reads the install): the button shows "Reading install…" (batch 7)."""
    from PySide6.QtWidgets import QPushButton
    doc = dlg.parent()
    doc._spawn = lambda _work: None
    browse = next(b for b in dlg.findChildren(QPushButton) if b.text() == "Browse…")
    browse.click()
    _settle()
    assert browse.text() == "Reading install…" and not browse.isEnabled(), \
        "dlg:fork-battle-reading: the Browse button does not show the read -- snap void"


# Audit N1: the New dialogs refuse a bad value INSIDE the dialog -- an error notice above OK / Cancel, the
# cursor in the box at fault (scrolled into view when the body scrolls). These pin that state through the
# real opener: type into the rows a form labels, press the dialog's real OK (the snap's exec patch still
# rejects, so nothing is made). New Hub's bad box is its LOWEST, so a short screen shows the scroll.
# (A label is matched whole, else by its words before " (": the dialog's range note moved from "Area (≥10)" to
# "Area (10–99)" and the snap went void on the note, not the box.)
REFUSED_DIALOGS = {"new-field-refused": ("new-field", [("Name", "MY_ROOM"), ("Area", "abc")]),
                   "new-journey-refused": ("new-journey", [("Hub name", "My Hub"), ("Scenario", "soon")]),
                   # a refusal that WRAPS: the dialog grows to give it every line and OK / Cancel keep
                   # their height (it was cut to ~1.5 lines with the button labels clipped)
                   "new-field-refused-long": ("new-field", [("Name", "MY_ROOM"), ("Field id", "9005")]),
                   "new-campaign-refused-long": ("new-campaign", [("Name", "Camp"),
                                                                  ("First field id", "9005")])}


def _choose_kind(start):
    """New Hub with the kind radio whose text starts ``start`` chosen -- One story is the tallest kind: the
    dialog grows to show its rows while the screen has room, and past that the body scrolls with a gutter
    before its bar."""
    def prepare(dlg):
        from PySide6.QtWidgets import QRadioButton
        rbs = [rb for rb in dlg.findChildren(QRadioButton) if rb.text().startswith(start)]
        if len(rbs) != 1:
            raise KeyError(f"no single {start!r} kind in {dlg.windowTitle()!r} -- snap void")
        rbs[0].setChecked(True)
    return prepare


STATE_DIALOGS = {"new-journey-multi": ("new-journey", _choose_kind("One story"))}


def _press_ok_with(fills):
    def prepare(dlg):
        from PySide6.QtWidgets import QDialogButtonBox, QFormLayout, QLabel, QLineEdit
        boxes = {}
        for form in dlg.findChildren(QFormLayout):
            for r in range(form.rowCount()):
                li = form.itemAt(r, QFormLayout.ItemRole.LabelRole)
                fi = form.itemAt(r, QFormLayout.ItemRole.FieldRole)
                if li is not None and fi is not None and isinstance(li.widget(), QLabel) \
                        and isinstance(fi.widget(), QLineEdit):
                    boxes[li.widget().text()] = fi.widget()
        def stem(text):
            return text.split(" (", 1)[0].rstrip(":").strip()
        for label, text in fills:
            box = boxes.get(label)
            if box is None:
                same = [w for t, w in boxes.items() if stem(t) == stem(label)]
                if len(same) != 1:
                    raise KeyError(f"no {label!r} box in {dlg.windowTitle()!r} (has {sorted(boxes)}) -- snap void")
                box = same[0]
            box.setText(text)
        dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()
    return prepare


def _snap_tuning(ctx: _Ctx) -> None:
    """dlg:tuning -- the journey tuning dialog with BOTH of its warnings up: a bare single-field journey and a
    malformed block (a bare value where a list of tables belongs) beside a well-formed one. Built directly on the
    window, as the shell builds it (``on_set_journey_tuning`` reaches it only through a loaded journey), so it
    inherits the window's sheet; grabbed without exec (batch 9: the warnings' ink is the warn TEXT rung)."""
    from ff9mapkit.workspace.tuningdialog import TuningDialog
    win = _make_win(ctx)
    dlg = TuningDialog(win, win.pal, "southring", {"character": "a bare value",
                                                   "status": [{"status": "Poison"}]}, is_bare=True)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg.show()
    _settle(4)
    _grab(ctx, "dlg-tuning", dlg)
    dlg.reject()
    _close(win)


def snap_dialog(ctx: _Ctx, key: str) -> None:
    if key in ("anim-picker", "animset-picker"):
        return _snap_anim_dialog(ctx, key)
    if key == "tuning":                                # not in DIALOG_OPENERS: uiharvest walks that table
        return _snap_tuning(ctx)
    if key == "fork-battle-reading":                   # not in DIALOG_OPENERS: uiharvest walks that table
        with _pin_setup_state(game=True, templates=True):
            win = _make_win(ctx)
            with _grab_next_dialog(ctx, f"dlg-{key}", prepare=_fork_battle_reading) as g:
                win.battle._fork_dialog()
            if g.count == 0:
                print(f"  dlg-{key}: NO dialog opened (flow bailed before exec)")
            _close(win)
        return
    opener, prepare = key, None
    if key in REFUSED_DIALOGS:
        opener, fills = REFUSED_DIALOGS[key]
        prepare = _press_ok_with(fills)
    elif key in STATE_DIALOGS:
        opener, prepare = STATE_DIALOGS[key]
    with _pin_setup_state(game=True, templates=True):
        win = _make_win(ctx)
        with _grab_next_dialog(ctx, f"dlg-{key}", prepare=prepare) as g:
            DIALOG_OPENERS[opener](win)
        if g.count == 0:
            print(f"  dlg-{key}: NO dialog opened (flow bailed before exec)")
        _close(win)


FORM_STATES = ("encounter", "encounter-named", "music", "npc", "npc-notice", "npc-bar", "npc-overflow", "npc-drawer",
               "facing",
               "gateway",
               "chest", "chest-scalar", "chest-unshowable", "flag", "event", "event-item", "choice",
               "choice-option-unshowable", "cutscene",
               "cutscene-dispatch", "surface")
INSPECTOR_STATES = ("npc", "problem", "list", "flag", "held", "field", "tree", "rename", "doors", "turned",
                    "crowded", "unreachable")
HOME_STATES = ("fresh", "midway", "ready", "veteran", "open", "checking")
TABS = ("build", "build-invalid", "import", "import-rooms", "coop", "models", "battle", "story", "story-edit",
        "items", "scene-broken")
DIALOGS = ("new-field", "new-campaign", "new-journey", "fork-regions", "import-fields", "setup", "setup-short",
           "palette", "palette-nomatch", "prefs", "about", "concept-map", "infohub", "updates", "fork-battle",
           "fork-battle-reading", "campaign-newgame",
           "anim-picker", "animset-picker", "prefab-save", "new-field-refused", "new-journey-refused",
           "new-field-refused-long", "new-campaign-refused-long", "new-journey-multi", "tuning")


def all_surfaces() -> list[str]:
    return ([f"home:{s}" for s in HOME_STATES] + [f"tab:{t}" for t in TABS]
            + [f"dlg:{d}" for d in DIALOGS] + [f"coop:{s}" for s in COOP_STATES]
            + [f"map:{s}" for s in MAP_STATES] + [f"world:{s}" for s in WORLD_STATES]
            + [f"models:{s}" for s in MODEL_STATES]
            + [f"cards:{s}" for s in CARD_STATES]
            + [f"formation:{s}" for s in FORMATION_STATES]
            + [f"sounds:{s}" for s in SOUND_STATES]
            + [f"summons:{s}" for s in SUMMON_STATES]
            + [f"console:{s}" for s in CONSOLE_STATES]
            + [f"panes:{s}" for s in PANE_STATES]
            + [f"drift:{s}" for s in DRIFT_STATES]
            + [f"deployed:{s}" for s in DEPLOYED_STATES]
            + [f"a11y:{s}" for s in A11Y_STATES]
            + [f"script:{s}" for s in SCRIPT_STATES]
            + [f"behavior:{s}" for s in BEHAVIOR_STATES]
            + [f"cutscene:{s}" for s in CUTSCENE_STATES]
            + [f"screenplay:{s}" for s in SCREENPLAY_STATES]
            + [f"trace:{s}" for s in TRACE_STATES]
            + [f"place:{s}" for s in PLACE_STATES]
            + [f"room:{s}" for s in ROOM_STATES]
            + [f"floorplan:{s}" for s in FLOORPLAN_STATES]
            + [f"form:{s}" for s in FORM_STATES]
            + [f"insp:{s}" for s in INSPECTOR_STATES])


def main() -> None:
    # A cp1252 console (a plain Windows terminal) raised UnicodeEncodeError on the first "—" or "▸" a surface printed
    # and lost the run: say every character, replacing what the console cannot show.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):     # (a stream that is not a TextIOWrapper: left as it is)
            pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("surfaces", nargs="*", help="home:<state> | tab:<name> | dlg:<name> | all")
    ap.add_argument("--theme", default="mist", help="palette key (dark/light/mist/nord/...)")
    ap.add_argument("--scale", type=int, default=100, choices=(100, 110, 125, 150))
    ap.add_argument("--guided", default="guided", choices=("guided", "full"))
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=850)
    ap.add_argument("--out", default=str(HERE / "scroll_out" / "gui_snaps"))
    ap.add_argument("--campaign", default=None,
                    help="map:* surfaces: the campaign.toml to open (default: examples/stolen-ember)")
    ap.add_argument("--thumb-source", default=None,
                    help="map:art / cards:*: a warm thumbs cache dir to copy real_<id>.png art "
                         "from (cards:* also reads its sibling model_thumbs)")
    ap.add_argument("--summon-ef", type=int, default=186,
                    help="summons:real: the stock effect id to read out of YOUR install (default 186)")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list or not args.surfaces:
        print("surfaces:")
        for s in all_surfaces():
            print(f"  {s}")
        return
    ctx = _Ctx(args)
    names = all_surfaces() if args.surfaces == ["all"] else args.surfaces
    for s in names:
        kind, _, rest = s.partition(":")
        try:
            if kind == "home":
                snap_home(ctx, rest)
            elif kind == "tab":
                snap_tab(ctx, rest)
            elif kind == "dlg":
                snap_dialog(ctx, rest)
            elif kind == "coop":
                snap_coop(ctx, rest)
            elif kind == "map":
                snap_map(ctx, rest)
            elif kind == "world":
                snap_world(ctx, rest)
            elif kind == "models":
                snap_models(ctx, rest)
            elif kind == "cards":
                snap_cards(ctx, rest)
            elif kind == "formation":
                snap_formation(ctx, rest)
            elif kind == "sounds":
                snap_sounds(ctx, rest)
            elif kind == "summons":
                snap_summons(ctx, rest)
            elif kind == "console":
                snap_console(ctx, rest)
            elif kind == "panes":
                snap_panes(ctx, rest)
            elif kind == "drift":
                snap_drift(ctx, rest)
            elif kind == "deployed":
                snap_deployed(ctx, rest)
            elif kind == "a11y":
                snap_a11y(ctx, rest)
            elif kind == "script":
                snap_script(ctx, rest)
            elif kind == "behavior":
                snap_behavior(ctx, rest)
            elif kind == "cutscene":
                snap_cutscene(ctx, rest)
            elif kind == "screenplay":
                snap_screenplay(ctx, rest)
            elif kind == "trace":
                snap_trace(ctx, rest)
            elif kind == "place":
                snap_place(ctx, rest)
            elif kind == "room":
                snap_room(ctx, rest)
            elif kind == "floorplan":
                snap_floorplan(ctx, rest)
            elif kind == "form":
                snap_form(ctx, rest)
            elif kind == "insp":
                snap_inspector(ctx, rest)
            else:
                print(f"  unknown surface {s!r} (try --list)")
        except Exception as e:                                        # noqa: BLE001 -- one bad surface
            print(f"  {s}: FAILED -- {type(e).__name__}: {e}")        # must not kill the whole sweep
    print(f"\n{len(ctx.saved)} snap(s) in {ctx.out}")


if __name__ == "__main__":
    main()
