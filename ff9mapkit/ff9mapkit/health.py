"""The kit's HEALTH CHECKS as a pure, importable report -- the engine behind the Workspace's
Setup & Health page (and a superset of what ``ff9mapkit doctor`` prints).

Qt-free and NEVER raises: every probe degrades to a row with level ``"bad"``/``"warn"`` and an
actionable ``advice`` string, because the whole point is to be runnable on the most broken install.
Each row: ``{"label", "value", "level", "advice"}`` with level in ``ok | warn | bad``.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from . import __version__


def _row(label, value, level="ok", advice=""):
    return {"label": label, "value": str(value), "level": level, "advice": advice}


def find_game() -> tuple:
    """(game_path | None, error message) -- the shared resolve step, exception-free."""
    try:
        from . import config
        return config.find_game_path(), ""
    except Exception as e:  # noqa: BLE001  (ConfigError or anything else -> unconfigured)
        return None, str(e)


# The co-op engine generations a player can tell apart, OLDEST first: (patch, a type or method name that
# patch adds to Assembly-CSharp's metadata, what a player gets from it). Each marker is checked unique
# to its patch in memoria-patches/ and present in the deployed s145 DLL. The LAST row is "current":
# when a user-facing netsync patch ships, append its row and every older install reads amber with
# the feature it lacks named. A generation BUILT but not yet shipped waits in NETSYNC_PENDING_GENERATIONS
# below (its marker checked against its clone's source and declared by no earlier patch: tests/test_health.py)
# -- never here, or every current install reads amber with no build to clear it.
NETSYNC_GENERATIONS = (
    ("s36", b"NetSyncClient", "ghost sync"),
    ("s37", b"NetSyncBattle", "battle co-op and visitor outfits"),
    ("s40", b"NetSyncDiorama", "the battle diorama"),
    ("s44", b"NetSyncField", "following the host between fields"),
    ("s134", b"ActDecideBox", "attack and spell animations on the guest's screen"),
    ("s140", b"NetSyncSelfDress", "the guest wearing its outfit on its own screen"),
    ("s143", b"GuardCharAt", "the guard that keeps your leader yours"),
    ("s144", b"HostWhereBits", "world-map co-op"),
    ("s145", b"BeforeWorldEvents", "battles from the world map"),
)

# The generations BUILT but not yet SHIPPED, same shape. netsync_generation never reads this table: each row is
# appended to NETSYNC_GENERATIONS in the commit that ships its engine bundle (as s145's row landed with its
# deploy), so no install reads amber for a build nobody can install yet.
NETSYNC_PENDING_GENERATIONS = (
    # [ff9mapkit netsync s168] the guest's main menu, view only (studies/field-coop/S168-DESIGN.md decision 36): the class its new file
    # NetSyncGuestMenu.cs declares -- in no s145-s167 engine (nor the pinned W1a/b bracket build)
    ("s168", b"NetSyncGuestMenu", "the main menu for a following guest (view only)"),
)


def netsync_generation(game) -> dict:
    """Which co-op ENGINE GENERATION the installed Assembly-CSharp.dll is -- the one derivation the
    Co-op status card (coopdoc) and Setup's health row SHARE, so the two can never disagree.

    Never raises (like every probe here): an absent/unreadable DLL reads as no netsync. Returns
    ``{"netsync", "s37", "s40", "current": bool, "generation": str, "summary": str, "level"}``.
    ``s37`` stays the Play-style floor (the gate on those widgets); ``level`` is ``"ok"`` only on the
    CURRENT generation -- both players should run the same bundle, and an older one lacks named
    features, so it reads amber with the update named rather than passing silently.
    """
    blob = b""
    if game is not None:
        dll = Path(game) / "x64" / "FF9_Data" / "Managed" / "Assembly-CSharp.dll"
        try:
            blob = dll.read_bytes() if dll.is_file() else b""
        except OSError:
            blob = b""
    have = [g for g in NETSYNC_GENERATIONS if g[1] in blob]
    newest = have[-1][0] if have else ""
    current = newest == NETSYNC_GENERATIONS[-1][0]
    # The words name FEATURES and the Workspace's own controls, never a patch number (a player can't tell s37 from
    # s145); ``generation`` keeps the number for code. The top row is the newest SHIPPED generation, so its line
    # says what the engine has rather than "up to date" (a built-but-unshipped row may be newer).
    how = "Settings ▸ Setup & health… ▸ Install engine patches…"
    if not have:
        summary = f"co-op engine not installed — install the Dream World IX engine ({how})"
    elif current:
        summary = f"co-op engine installed — has {NETSYNC_GENERATIONS[-1][2]}"
    else:
        nxt = NETSYNC_GENERATIONS[[g[0] for g in NETSYNC_GENERATIONS].index(newest) + 1]
        summary = (f"your engine patches are older than this kit's — update them ({how}) for "
                   f"{nxt[2]}")
    names = {g[0] for g in have}
    return {"netsync": bool(have), "s37": "s37" in names, "s40": "s40" in names,
            "current": current, "generation": newest, "summary": summary,
            "level": "ok" if current else "warn"}


def _dwix_engine_row(rep) -> dict | None:
    """The "Dream World IX engine" row from :func:`memoria.engine_report`: which engine the DLL names (its stamp,
    since s173), an older unstamped one (its fork-gate code), or stock. ``None`` -- no row, as before s173 -- when
    the DLL's version resource can't be read (off Windows): the installer's backup dirs alone are too weak a
    signal to put on this page."""
    from . import memoria
    if not rep or rep.get("product_version") is None:
        return None
    if rep.get("dwix_evidence") == "stamp":
        return _row("Dream World IX engine", memoria.engine_stamp_summary(rep["dwix_stamp"]))
    if rep.get("dwix_evidence") == "fork_gates":
        return _row("Dream World IX engine", "installed, from before s173", "ok",
                    "engines before s173 don't record their version, so which one this is can't be read")
    advice = ("novel fields run on stock Memoria; FORKED fields need the Dream World IX engine — "
              "Install engine patches…")
    if rep.get("dwix_backup_count"):
        advice += (" (dwix-engine-backups/ is left from an earlier install: a Memoria update or a restore "
                   "has put stock Memoria back since.)")
    return _row("Dream World IX engine", "not installed — this Memoria is stock", "warn", advice)


def health_report(game=None, mod_folder=None, *, start=None) -> list:
    """Every check, in reading order. ``game`` (optional) overrides the resolved install path; ``mod_folder``
    (optional) overrides the folder the Mod folder row + the custom-DLL probe read, else the documented order
    (``$FF9_MOD_FOLDER`` > the ``.ff9deploy.toml`` found walking up from ``start`` -- the CWD when ``None``,
    as for a CLI verb; the Workspace passes its kit dir, since it never chdirs > ``FF9CustomMap``) -- the
    folder a deploy would land in, never a hardcoded default a pinned checkout stopped using."""
    rows = [_row("Kit version", __version__)]

    try:
        import UnityPy  # noqa: F401
        rows.append(_row("UnityPy", "present"))
    except Exception:   # noqa: BLE001
        rows.append(_row("UnityPy", "absent", "warn",
                         "needed for import / thumbnails / catalogs — py -m pip install UnityPy"))

    try:
        import PySide6
        rows.append(_row("PySide6", getattr(PySide6, "__version__", "present")))
    except Exception:   # noqa: BLE001
        rows.append(_row("PySide6", "absent", "warn", "the GUI extra — py -m pip install PySide6"))

    ff = shutil.which("ffmpeg")
    ff_disp = ff if (not ff or len(ff) <= 58) else "…" + ff[-55:]     # winget paths run absurdly long
    rows.append(_row("ffmpeg", ff_disp or "absent", "ok" if ff else "warn",
                     "" if ff else "needed only for [music] file custom tracks — install ffmpeg "
                                   "or set $FFMPEG"))

    if game is None:
        game, err = find_game()
    else:
        game, err = Path(game), ""
    if game is None:
        rows.append(_row("FF9 install", "NOT FOUND", "bad",
                         "point the kit at your install: Locate game…, or set $FF9_GAME_PATH. "
                         f"({err})"))
        return rows                                    # everything below needs the install
    rows.append(_row("FF9 install", game))
    rows.append(_row("FF9_Launcher.exe", "found" if (Path(game) / "FF9_Launcher.exe").is_file()
                     else "MISSING", "ok" if (Path(game) / "FF9_Launcher.exe").is_file() else "bad",
                     "" if (Path(game) / "FF9_Launcher.exe").is_file()
                     else "this doesn't look like an FF9 Steam/GOG install"))
    sa = Path(game) / "StreamingAssets"
    rows.append(_row("StreamingAssets", "found" if sa.is_dir() else "MISSING",
                     "ok" if sa.is_dir() else "bad",
                     "" if sa.is_dir() else "this doesn't look like an FF9 Steam/GOG install"))

    try:
        from . import memoria
        st = memoria.memoria_status(game)
        if st.get("installed"):
            rep = None
            try:
                rep = memoria.engine_report(game)
            except Exception:   # noqa: BLE001
                pass
            ver = (rep or {}).get("assembly_version")
            rows.append(_row("Memoria engine", f"installed{f' (Assembly {ver})' if ver else ''}"))
            dwix = _dwix_engine_row(rep)
            if dwix:
                rows.append(dwix)
            # The co-op engine generation, from the SAME derivation the Co-op status card reads (one
            # source -- the two used to probe the DLL separately). warn below s37; the summary carries
            # the "install the custom engine" / "needs the newer s40" remedy in its own words.
            gen = netsync_generation(game)
            rows.append(_row("Co-op engine", gen["summary"], gen["level"]))
        else:
            rows.append(_row("Memoria engine", "not detected", "warn",
                             "novel fields run on stock Memoria; FORKED fields need the custom engine "
                             "bundle — install Memoria first, then Install engine patches…"))
    except Exception as e:  # noqa: BLE001
        rows.append(_row("Memoria engine", f"probe failed ({e})", "warn", ""))

    try:
        from . import provision
        ok = provision.templates_present()
        rows.append(_row("Base templates", "extracted" if ok else f"NOT extracted ({provision.data_dir()})",
                         "ok" if ok else "warn",
                         "" if ok else "Run setup extracts them from your install (~1–2 min, once). "
                                       "They live PER-CHECKOUT (gitignored — no game bytes in git), so a "
                                       "fresh worktree/clone starts without them even when another copy "
                                       "has them."))
    except Exception as e:  # noqa: BLE001
        rows.append(_row("Base templates", f"probe failed ({e})", "warn", ""))

    try:
        from . import config as _cfg
        folder = _cfg.resolve_mod_folder(mod_folder, start=start)
        layout = _cfg.ModLayout(Path(game) / folder)
        rows.append(_row("Mod folder", f"{layout.root}"
                         + ("" if layout.root.is_dir() else "  (created on first deploy)")))
        # a custom battle-formula DLL (the Scripts-DLL channel) is engine-VERSION-COUPLED -> WARN if it was built
        # against a different engine than the one now installed (e.g. after a Memoria update), before the game
        # throws a MissingMemberException at cast (project-ff9-scripts-dll).
        dll = layout.scripts_dll(folder)
        if dll.is_file():
            from .battle import scriptcompile as _scomp
            built = (_scomp.read_engine_stamp(dll) or {}).get("engine_file_version")
            drift = _scomp.engine_drift_warning(dll, game=game)
            if drift:
                rows.append(_row("Custom battle formula DLL", f"engine MISMATCH (built vs {built})", "warn", drift))
            else:
                rows.append(_row("Custom battle formula DLL",
                                 f"present{f' (engine {built})' if built else ''}"))
    except Exception:   # noqa: BLE001
        pass
    return rows


def worst_level(rows) -> str:
    levels = {r["level"] for r in rows}
    return "bad" if "bad" in levels else ("warn" if "warn" in levels else "ok")


def quick_issues() -> list:
    """The 0-2 line summary for the Home banner -- CHEAP (no UnityPy import, no engine probe): is the
    install resolvable, and are the base templates extracted? Empty list = healthy enough to hide."""
    out = []
    game, _err = find_game()
    if game is None:
        out.append("FF9 install not configured")
        return out                                     # templates need the install anyway
    try:
        from . import provision
        if not provision.templates_present():
            out.append("base templates not extracted")
    except Exception:   # noqa: BLE001
        pass
    return out
