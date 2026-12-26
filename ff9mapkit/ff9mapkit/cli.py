"""``ff9mapkit`` command-line entry point.

Subcommands are wired up incrementally as the library lands:
    doctor    - show resolved game/mod paths and sanity-check the install   (Phase 0)
    disasm    - disassemble a .eb field script                              (Phase 1)
    camera    - read/synthesize/round-trip a .bgx camera                    (Phase 2)
    walkmesh  - convert .obj->.bgi / fix neighbor links / verify a walkmesh  (Phase 2)
    guide     - emit a paint guide + walkmesh-in-frame for a camera spec    (Phase 2)
    lint      - check a field.toml's logic (story flags / dup names / placement)  (P2)
    build     - compile a field.toml into a Memoria mod folder              (Phase 4)
    new       - scaffold a new field project directory                      (Phase 5)
    pack      - package a built mod for distribution                        (Phase 5)
    new-hub   - make a hub: a journeys.toml with your stories, and the room they start from and come home to
    convert-journey  - make an older hub (rows with an entry, a generated room) such a home
    write-numbers    - write the numbers that saves know rooms and stories by into their files, so that rows can move
    gen-hub   - generate a World-Hub field.toml from a journeys.toml registry (P6)
    lint-journey     - validate a multi-campaign journeys.toml (id/flag disjointness, links resolve)
    assemble-journey - lint + emit the World-Hub field for bare AND multi-campaign journeys
    reference-arcs   - FF9 reference-arc scaffold: emit a chained journeys.toml of FF9's real story arcs
    extract-field - cache a real field's camera+walkmesh into the gitignored workspace cache
    import    - fork a real FF9 field (BG-borrow, or --editable custom scene) (Tier 3)
    list-fields - list the real FF9 fields available to import              (Tier 3)
    find-field  - resolve a field id / name / FBG substring -> id + friendly name + archive folder
    battle-import - fork a real FF9 battle background (BBG) into an editable battle.toml (needs UnityPy)
    battle-build  - compile a battle.toml into a Memoria mod (custom 3D battle map; stock engine)
    battle-deploy - build + deploy a battle.toml reversibly into a live mod folder (writes a revert)
    battle-list   - list the real FF9 battle backgrounds available to fork
    battle-actions- list the shared PLAYER abilities (Actions.csv) + the scriptId formula catalog
    battle-telemetry - log every battle calc to a JSONL (Overload hook) + summarize it (--report)
    battle-scene  - inspect a real battle scene's enemy data (stats/affinities/rewards/attacks)
    encounters    - browse battle LOCATIONS: what's in a real place, and where a monster appears
    dialogue  - view a field.toml's authored dialogue + how each line wraps on screen
    dialogue-import - read a REAL FF9 field's dialogue (or a built mod's) -- 'NPC -> text'
    fork-report - preview, offline, what a fork of a REAL field will/won't reproduce (fidelity report)
    animations/items - browse the cutscene-gesture / item catalogs by name
    models/scenes/catalog - the Info Hub: browse models (+ their animations), battle scenes, or
                            search every reference catalog by name
    extract-templates - regenerate base assets from the user's own FF9 install (no game data shipped)
    fetch-assets - re-materialize a campaign's gitignored SE-derived member sidecars from your install
    add-battle    - give a campaign a battle of its own: one you made, or a copy of one of the game's
    setup     - one-shot: find the FF9 install, remember it, extract base assets, report Memoria status

Anything not yet implemented prints a clear "coming in Phase N" message rather than failing
with an import error, so the installed console script is always runnable.
"""

from __future__ import annotations

import argparse
import re
import sys

from . import __version__
from .config import ConfigError, ModLayout, find_game_path, find_mod_root
from .flags import FIRST_SAFE_FLAG     # the census-grounded safe campaign flag floor (clear of real-FF9 flags)


# How an edited .anim clip reaches a running game: the engine keeps the clips it has loaded, and only the engine
# bundle's debug-menu entry (s43) drops them. Stock Memoria has no debug menu.
_ANIM_APPLY = ("To see the new clips: ~ -> Go -> \"Reload + animations\" with the Dream World IX engine bundle, or "
               "RELAUNCH FF9 (plain Reload field keeps the old clips).")


_TEXTURE_APPLY = ("The game keeps each texture it has loaded until it closes, so RELAUNCH to see a second change to "
                  "the same texture.")


def _has_unitypy() -> bool:
    """True if UnityPy imports (the optional dep used by `import` / `list-fields`)."""
    try:
        import UnityPy  # noqa: F401
        return True
    except ImportError:
        return False


def _print_engine_status(game) -> None:
    """Explain, in plain language, what the installed engine can and can't run. Advisory only -- this
    never affects `doctor`'s exit code, and every probe underneath it is best-effort (a version reads
    None off Windows, in which case the drift note is simply skipped)."""
    from . import memoria
    rep = memoria.engine_report(game)
    ver = f" (Assembly-CSharp v{rep['assembly_version']})" if rep["assembly_version"] else ""
    if not rep["memoria_installed"]:
        print("engine       : Memoria NOT detected -- no mod of any kind will load without it.")
        print("  Install Memoria first (https://github.com/Albeoris/Memoria), then re-run doctor.")
        return
    evidence = rep["dwix_evidence"]
    if evidence:
        if evidence == "stamp":                   # the engine names itself (every build since s173)
            print(f"engine       : Dream World IX engine {memoria.engine_stamp_summary(rep['dwix_stamp'])}")
        elif evidence == "fork_gates":            # an older build: the fork-gate code, but no stamp
            print(f"engine       : Memoria + a Dream World IX engine from before s173{ver}")
            print("  Engines before s173 don't record their version, so which one this is can't be read.")
        else:                                     # off Windows: only the installer's backups to go on
            print(f"engine       : Memoria + Dream World IX patches{ver}")
            print("  (A guess: ff9mapkit's installer left backups here, but the engine file can't be read")
            print("  on this system to confirm it is still installed.)")
        print("  Forked real fields and the world-* overworld commands should work.")
        print("  (A Memoria update or re-patch reverts this -- re-run setup --install-engine to reapply.)")
        return
    if rep["product_version"] is not None:
        # The DLL's version resource read and named no Dream World IX engine, and it has no fork-gate code: stock,
        # even a self-built one would have shown up. Backup dirs here are only an earlier install's leftovers.
        print(f"engine       : Memoria{ver} -- stock; no Dream World IX engine installed.")
        if rep["dwix_backup_count"]:
            print("  (dwix-engine-backups/ is left from an earlier install -- a Memoria update or a restore")
            print("  has put stock Memoria back since.)")
    else:
        # The DLL can't be read here (off Windows), so the only signal is "our installer left backups here",
        # and a SELF-BUILT patched engine (no backup dir) reads as stock -- hence "not detected", never "stock".
        print(f"engine       : Memoria{ver} -- no Dream World IX patches detected.")
        print("  (If you built the memoria-patches/ stack yourself, that won't show up here -- this only")
        print("  detects the bundle installed via ff9mapkit.)")
    print("  Already works unmodified: novel from-scratch fields, custom models, battle content,")
    print("  audio, and playable characters.")
    print("  Needs the patched engine: FORKED real fields, and the world-* overworld commands.")
    print("  To get it, see ff9mapkit/docs/ENGINE.md, or:")
    print("      ff9mapkit setup --install-engine <dwix-custom-memoria-*.zip>")
    built, base = rep["assembly_build_date"], rep["base_commit_date"]
    if built and abs((built - base).days) > memoria.STALE_WARNING_DAYS:
        print(f"  NOTE: your Memoria compiled {built}, but the prebuilt bundle is pinned to the")
        print(f"  {base} base -- that's a big gap, and the bundle only replaces managed DLLs, not")
        print("  Memoria's native side. If it crashes, build the memoria-patches/ stack against your")
        print("  own Memoria source instead (ENGINE.md option 3).")


def _cmd_doctor(args: argparse.Namespace) -> int:
    # Environment first, so these show even if the game path isn't configured yet.
    print(f"ff9mapkit {__version__}")
    print(f"  UnityPy    : {'present' if _has_unitypy() else 'absent (only needed for import / list-fields)'}")
    try:
        game = find_game_path(args.game)
    except ConfigError as e:
        print(str(e), file=sys.stderr)
        return 2
    mod_root = find_mod_root(game, args.mod_folder)
    layout = ModLayout(mod_root)
    print(f"game install : {game}")
    print(f"  exists     : {game.is_dir()}")
    launcher = game / "FF9_Launcher.exe"
    print(f"  launcher   : {'found' if launcher.is_file() else 'MISSING'} ({launcher.name})")
    streaming = game / "StreamingAssets"
    print(f"  assets     : {'found' if streaming.is_dir() else 'MISSING'} (StreamingAssets)")
    print(f"mod root     : {mod_root}")
    print(f"  exists     : {mod_root.is_dir()}")
    print(f"  FieldMaps  : {layout.fieldmaps_dir}")
    print(f"  eb/field   : {layout.eventbinary_field_dir}")
    print(f"  dict patch : {layout.dictionary_patch} ({'present' if layout.dictionary_patch.is_file() else 'absent'})")
    from . import provision
    print(f"templates    : {'extracted' if provision.templates_present() else 'NOT extracted -- run: ff9mapkit extract-templates'}")
    _print_engine_status(game)
    # deploy LEDGER reconciliation: an id the ledger says was deployed but that NO stacked mod folder
    # registers any more is a registration that VANISHED (a campaign wholesale-replace, a foreign deploy's
    # drop, a hand edit) -- and the engine black-screens on it with no error. Retirements are deliberate and
    # listed separately, because the 2026-07-18 hunt burned hours on a field that had simply been retired.
    from . import deploylog
    _rep = deploylog.reconcile(game)
    print(f"deploy ledger: {deploylog.ledger_path(game)} "
          f"({'present' if deploylog.ledger_path(game).is_file() else 'absent -- written on the next deploy'})")
    _warn = deploylog.reconcile_warning(_rep)
    if _warn:
        print("  !! " + _warn.replace("\n", "\n  "))
    if _rep.retired:
        print(f"  retired on purpose (not a problem): "
              f"{', '.join(f'{e.field_id} @ {e.when}' for e in _rep.retired)}")
    return 0


def _cmd_coop(args: argparse.Namespace) -> int:
    """Two-player co-op ghost sync in one command per side -- see ff9mapkit/coop.py."""
    from . import coop
    try:
        return coop.run(args)
    except (ConfigError, FileNotFoundError, RuntimeError, ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2


def _cmd_extract_templates(args: argparse.Namespace) -> int:
    """Regenerate the kit's base assets (blank field, exit-region template, test fixtures) from the
    user's own FF9 install -- the bring-your-own-install step that lets the repo ship no game data."""
    from . import provision
    if not _has_unitypy():
        print("extract-templates needs UnityPy (reads FF9's p0data assetbundles). Install it:\n"
              "    py -m pip install UnityPy", file=sys.stderr)
        return 2
    try:
        find_game_path(args.game)            # clear error if the install can't be resolved
    except ConfigError as e:
        print(str(e), file=sys.stderr)
        return 2
    print("Regenerating base assets from your FF9 install (no game data is shipped with ff9mapkit):")
    try:
        rep = provision.extract_templates(game=args.game, fixtures=not args.no_fixtures, verbose=True)
    except Exception as e:
        print(f"\nextract-templates failed: {e}", file=sys.stderr)
        return 1
    print(f"\nOK -- {len(rep['verified'])} assets regenerated + verified against the manifest.")
    # Repo checkout only (an installed wheel ships no examples/): also re-materialize the bundled
    # stolen-ember example's gitignored SE-derived sidecars, so a fresh clone/worktree is buildable --
    # and its test suite runnable -- after this ONE command. Best-effort: a failure here must not
    # fail the template extraction it rode in on.
    from pathlib import Path
    ember = Path(provision.__file__).resolve().parents[2] / "examples" / "stolen-ember" / "campaign.toml"
    if not provision._is_installed_pkg() and ember.is_file():
        from . import campaign
        try:
            plan = campaign.load_campaign(ember)
            if campaign.missing_assets(plan, ember.parent):
                print("\nexamples/stolen-ember: re-materializing its gitignored SE-derived sidecars ...")
                written = campaign.fetch_assets(plan, ember.parent, game=args.game)
                print(f"  OK -- {sum(len(f) for f in written.values())} sidecar(s) across "
                      f"{len(written)} member(s) (authored tomls untouched).")
        except Exception as e:                            # noqa: BLE001 - the example is not the mission
            print(f"  examples/stolen-ember sidecars NOT regenerated ({e}); run later:\n"
                  f"    py -m ff9mapkit fetch-assets {ember}", file=sys.stderr)
    return 0


def _cmd_setup(args: argparse.Namespace) -> int:
    """One-shot post-install setup: find the FF9 install, remember it in the user config, regenerate the
    base assets, and report the Memoria engine status. ``--install-engine <zip>`` additionally installs the
    Dream World IX engine bundle (backed up first). Safe to re-run; returns non-zero only so a calling
    script (e.g. the installer) can tell -- it never needs to block."""
    import os
    from pathlib import Path

    from . import memoria, provision
    from .config import save_game_path

    def _result(word: str) -> None:
        """The engine step's outcome, one word, for the installer's Finished page (it must not claim patches
        that were never installed). Only when the caller asks, via $FF9MAPKIT_SETUP_RESULT -- an env var, so
        an older kit simply ignores it."""
        path = os.environ.get("FF9MAPKIT_SETUP_RESULT")
        if path:
            try:
                Path(path).write_text(word + "\n", encoding="utf-8")
            except OSError:
                pass

    gui_engine = "in the Workspace: Settings > Setup & health... > Install engine patches..."

    # 1) resolve the install, and remember it so future commands need no --game/$FF9_GAME_PATH
    try:
        game = find_game_path(args.game)
    except ConfigError as e:
        print(str(e), file=sys.stderr)
        print("\nOnce you know the path: open the Workspace and press Locate game... on Home,\n"
              "or run:  ff9mapkit setup --game \"<path>\"", file=sys.stderr)
        _result("no-game")
        return 2
    print(f"Found FINAL FANTASY IX:  {game}")
    try:
        cfg = save_game_path(game)
        print(f"  remembered in {cfg}  (future commands won't need --game)")
    except OSError as e:                                  # noqa: BLE001 - config write is best-effort
        print(f"  (couldn't save the config: {e})", file=sys.stderr)

    rc = 0
    # 2) regenerate the base assets (the one-time bring-your-own-install step; reads YOUR install)
    if not args.no_extract:
        if provision.templates_present() and not args.force:
            print("Base assets:  already extracted (use --force to redo).")
        elif not _has_unitypy():
            print("Base assets:  SKIPPED -- UnityPy isn't installed (it reads FF9's assetbundles).\n"
                  "  Install it:  pip install UnityPy   (or reinstall ff9mapkit with the [assets] extra)",
                  file=sys.stderr)
            rc = 1
        else:
            print("Base assets:  regenerating from your install (ff9mapkit ships no game data)...")
            try:
                rep = provision.extract_templates(game=str(game), fixtures=not args.no_fixtures, verbose=True)
                print(f"  OK -- {len(rep['verified'])} assets regenerated + verified.")
            except Exception as e:                       # noqa: BLE001
                print(f"  extract-templates failed: {e}", file=sys.stderr)
                rc = 1

    # 3) Memoria engine status (forked fields need it; novel/from-scratch fields run on stock Memoria)
    st = memoria.memoria_status(game)
    if st["installed"] and memoria.engine_report(game)["dwix_bundle_applied"]:
        print("Memoria engine:  detected, with the Dream World IX engine patches -- forked real fields will work.")
    elif st["installed"]:
        print("Memoria engine:  detected (stock). Rooms you build from scratch work; FORKED real fields need the")
        print(f"  Dream World IX engine patches -- {gui_engine}")
    else:
        print("Memoria engine:  NOT detected.")
        print("  Install Memoria (https://github.com/Albeoris/Memoria) first. Rooms you build from scratch run on\n"
              "  stock Memoria; to play FORKED real fields, add the Dream World IX engine patches -- " + gui_engine)

    # 4) opt-in: install the engine bundle (backed up; never touches Memoria.ini). Version-aware +
    #    graceful, so the installer can pass --install-engine unconditionally (Memoria may be absent).
    if args.install_engine:
        zp = Path(args.install_engine)
        if not zp.is_file():
            print(f"--install-engine: file not found: {zp}", file=sys.stderr)
            _result("failed")
            return 1
        if not st["installed"]:
            # Memoria isn't here yet (common when our installer runs first) -- non-fatal; show how to
            # apply it later. (Novel / BG-borrow fields don't need it; only forked real fields do.)
            print("Engine bundle:  SKIPPED -- Memoria isn't installed in this FF9 folder yet.")
            print("  Forked real fields need Memoria. Install it (https://github.com/Albeoris/Memoria), then add")
            print(f"  the patches {gui_engine}")
            print(f'  (or run:  ff9mapkit setup --install-engine "{zp}")')
            _result("no-memoria")
            return rc
        cmp = memoria.engine_compat(game, zp)
        if cmp["already_applied"] and not args.force:
            print(f"Engine bundle:  Dream World IX patches already installed "
                  f"(Assembly-CSharp v{cmp['installed']}) -- nothing to do.")
            print("  (--force reinstalls. If you later update or re-patch Memoria, re-run this to reapply.)")
            _result("already")
            return rc
        if memoria.battlepatch_dialect(game) == "mask" and not args.force:
            # The bundle carries only the managed DLLs; the rest of Memoria (its data tables) must already be the
            # base the patches were built on, or the engine reads those tables wrongly (the bundle's INSTALL.txt).
            print(f"Engine bundle:  NOT installed -- your Memoria is older than v{memoria.BASE_COMMIT_DATE:%Y.%m.%d}, "
                  "the version these")
            print("  patches are built on, and on an older Memoria the engine reads its data tables wrongly.")
            print("  Update Memoria first (https://github.com/Albeoris/Memoria/releases), then add the patches")
            print(f"  {gui_engine}  (--force installs anyway).")
            _result("old-memoria")
            return 1
        if cmp["installed"] and cmp["bundle"] and cmp["installed"] != cmp["bundle"]:
            print(f"Engine bundle:  replacing your Memoria engine (Assembly-CSharp v{cmp['installed']}) with")
            print(f"  the Dream World IX patched build (v{cmp['bundle']}, based on Memoria {memoria.BASE_COMMIT}).")
        else:
            print(f"Engine bundle:  installing {zp.name} (backing up the originals first)...")
        import datetime  # noqa: PLC0415
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            rep = memoria.install_engine_bundle(game, zp, stamp=stamp)
            print(f"  backed up {len(rep['backed_up'])} DLL(s) -> {rep['backup_root']}")
            n_dlls = len(rep['installed']) - (rep.get("launcher") == "installed")
            print(f"  installed {n_dlls} DLL(s) into x64 + x86 Managed (and Plugins, when the bundle\n"
                  "  carries the audio fix). Relaunch FF9 to load it.")
            if rep.get("launcher") == "installed":
                print("  replaced the Memoria launcher (FF9_Launcher.exe) with our build of it: it shows which Dream World IX\n"
                      "  engine is installed, beside MEMORIA ENGINE.")
            elif rep.get("launcher"):
                print(f"  the Memoria launcher was {rep['launcher']} -- the engine is installed all the same;\n"
                      "  close the launcher and re-run with --force to get its Dream World IX badge.")
            print("  NOTE: a later Memoria update / re-patch OVERWRITES these -- just re-run this to reapply.")
            print("  (Undo: copy the backed-up files back to the same places -- the DLLs under x64/x86 FF9_Data,\n"
                  "  FF9_Launcher.exe to the game folder -- or re-run the Memoria patcher.)")
        except Exception as e:                           # noqa: BLE001
            print(f"  engine install failed: {e}", file=sys.stderr)
            _result("failed")
            return 1
        _result("applied")
    else:
        _result("not-requested")

    if rc == 0:
        print("\nSetup complete.  Open the Workspace (Start menu: Dream World IX (Workspace), or run\n"
              "'ff9mapkit-workspace'); its Settings button > Setup & health... shows this status any time.")
    return rc


def _cmd_deploy_campaign(args: argparse.Namespace) -> int:
    """Reversibly install a built campaign into the live game + wire New Game (the installed-copy equivalent of
    tools/deploy_campaign.py). SAFE BY DEFAULT: prints the plan; pass --apply to touch the game. Snapshots +
    reverts go to a per-user cache (the wheel ships no repo tools/scroll_out)."""
    from . import deploy, provision
    from .deploy import DeployError
    try:
        typed = getattr(args, "_mod_folder_typed", True)     # main() records it; a direct call keeps the old meaning
        report = deploy.deploy_campaign(
            args.target, game=args.game, mod_folder=args.mod_folder if typed else None, entry=args.entry, apply=args.apply,
            allow_artless=args.allow_artless, no_warp=args.no_warp,
            allow_name_collision=args.allow_name_collision, allow_id_collision=args.allow_id_collision,
            flag_base=args.flag_base, own_text_blocks=args.own_text_blocks,
            no_promote_csv=args.no_promote_csv, promote_csv_to=args.promote_csv_to,
            out_dist=args.out_dist, allow_reflow=args.reflow_flags,
            allow_link_wipe=getattr(args, 'allow_link_wipe', False), no_mod_list=args.no_mod_list,
            backups_dir=provision.deploy_backups_dir(),
            reverts_dir=provision.deploy_reverts_dir())
    except DeployError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return report["rc"]


def _cmd_deploy(args: argparse.Namespace) -> int:
    """Reversibly install ONE field.toml into the live game. SAFE BY DEFAULT: prints the plan; pass --apply to
    touch the game.

    Two installs, chosen by ``--id``. WITHOUT it: into a DEDICATED folder the field owns (``FF9CustomMap-<name>``),
    replaced wholesale, snapshot + revert in the per-user cache. WITH it: the dev loop's per-id deploy
    (``ff9mapkit.deployfield``, what ``tools/deploy_field.py`` runs) -- merged by id into a SHARED folder that other
    fields keep their registrations in, this id's prior deploy reverted first, a per-id ``revert_deploy_<id>.py``
    written (main repo ``tools/scroll_out/`` on a checkout, else the per-user cache: ``provision.deploy_dirs``)."""
    from . import deploy, provision
    from .deploy import DeployError
    if getattr(args, "field_id", None) is not None:
        return _cmd_deploy_at_id(args)
    for flag, val in (("--name", args.slot_name), ("--text-block", args.text_block)):
        if val is not None:
            print(f"{flag} needs --id: it names the slot of a per-id deploy into a shared folder.", file=sys.stderr)
            return 2
    try:
        report = deploy.deploy_field(
            args.field, game=getattr(args, "game", None), mod_folder=getattr(args, "mod_folder", None),
            apply=args.apply, allow_name_collision=args.allow_name_collision,
            allow_id_collision=args.allow_id_collision, allow_drop=args.allow_drop,
            out_dist=args.out_dist, no_mod_list=args.no_mod_list, backups_dir=provision.deploy_backups_dir(),
            reverts_dir=provision.deploy_reverts_dir())
    except DeployError as e:
        print(str(e), file=sys.stderr)
        return 2
    return report["rc"]


def _cmd_deploy_at_id(args: argparse.Namespace) -> int:
    """``ff9mapkit deploy <field> --id N``: the per-id deploy into a SHARED mod folder (deployfield). Dry-run unless
    --apply. The folder: --mod-folder > $FF9_MOD_FOLDER > .ff9deploy.toml > the one that the game shows this room from >
    FF9CustomMap; the name defaults to the sandbox name (TESTROOM at 4003, else TEST<id>)."""
    from . import deployfield, provision
    from .build import BuildError
    from .config import chosen_mod_folder
    stray = [f for f, on in (("--allow-drop", args.allow_drop), ("--allow-name-collision", args.allow_name_collision),
                             ("--allow-id-collision", args.allow_id_collision), ("--out-dist", args.out_dist)) if on]
    if stray:
        print(f"{', '.join(stray)} belong(s) to the dedicated-folder install (deploy without --id). A per-id deploy "
              f"merges into its folder, so nothing is dropped, and it WARNS on a collision instead of aborting.",
              file=sys.stderr)
        return 2
    folder = chosen_mod_folder(args.mod_folder)
    backups_dir, reverts_dir, checkout = provision.deploy_dirs()
    game = getattr(args, "game", None)
    try:
        if not args.apply:
            return deployfield.plan_field_at_id(args.field, field_id=args.field_id, mod_folder=folder,
                                                reverts_dir=reverts_dir, name=args.slot_name,
                                                text_block=args.text_block, game=game,
                                                no_mod_list=args.no_mod_list)["rc"]
        return deployfield.deploy_field_at_id(args.field, field_id=args.field_id, mod_folder=folder,
                                              name=args.slot_name, text_block=args.text_block, game=game,
                                              backups_dir=backups_dir, reverts_dir=reverts_dir,
                                              checkout=checkout, no_mod_list=args.no_mod_list)["rc"]
    except (BuildError, ConfigError, OSError, ValueError) as e:
        print(f"deploy failed: {e}", file=sys.stderr)
        return 2


def _cmd_deploy_journey(args: argparse.Namespace) -> int:
    """Deploy (or dry-run) a multi-campaign journey into the live game (the installed-copy equivalent of
    tools/deploy_journey.py). Default = a dry-run playbook; --apply runs the one-shot install with one unified
    revert. Snapshots + reverts go to a per-user cache."""
    from . import deploy, provision
    report = deploy.deploy_journey(
        args.journeys, game=args.game, apply=args.apply, newgame=args.newgame, apply_links=args.apply_links,
        single_folder=args.single_folder, allow_collision=args.allow_collision, hub_out=args.hub_out,
        allow_reflow=args.reflow_flags, no_mod_list=args.no_mod_list,
        backups_dir=provision.deploy_backups_dir(), reverts_dir=provision.deploy_reverts_dir())
    return report["rc"]


def _cmd_newgame(args: argparse.Namespace) -> int:
    """Point New Game at a deployed custom field id (the installed-copy New-Game wiring). Creates the field-70
    override FROM STOCK by default (robust: works on a clean install / fresh fork); --retarget patches an
    existing override. Reversible -- the revert script lands in the per-user deploy cache."""
    from . import newgame, provision
    try:
        game = find_game_path(args.game)
    except ConfigError as e:
        print(str(e), file=sys.stderr)
        return 2
    typed = getattr(args, "_mod_folder_typed", True)         # main() records it: no folder named = the one in use
    bk, rv = provision.deploy_backups_dir(), provision.deploy_reverts_dir()
    if args.retarget:
        res = newgame.retarget(game, args.field_id, frm=args.frm, backups_dir=bk, reverts_dir=rv,
                               dry_run=args.dry_run, allow_unregistered=args.allow_unregistered)
    else:
        res = newgame.wire_from_stock(game, args.field_id, mod_folder=args.mod_folder if typed else None,
                                      backups_dir=bk, reverts_dir=rv, dry_run=args.dry_run,
                                      allow_unregistered=args.allow_unregistered)
    if res.get("revert"):
        print(f"  revert: py {res['revert']}")
    return 0 if res["ok"] else 2


def _cmd_disasm(args: argparse.Namespace) -> int:
    from .eb import EbScript

    eb = EbScript.from_file(args.file, memoria=True)      # a pure reader: it walks Entry/Func offsets only
    print(f"=== {args.file}  size={len(eb.data)} entries={eb.entry_count} ===")
    v3 = not eb.layout.stock
    if eb.layout.version_note():        # a stock-layout fixture whose byte 2 is not 2
        print(f"NOTE: {eb.layout.version_note()}")
    if v3:      # Memoria's second container: say so, and print what each 17-byte row stores
        print(f"container version {eb.version}, "
              + ("a whole script" if not eb.is_append_file else
                 f"an append file (mode {eb.mode}): a patch the engine merges into the field's whole "
                 f"script, not a script by itself"))
    for e in eb.entries:
        ids = f" id={e.memoria_id} link={e.player_link} append={e.append_mode}" if v3 else ""
        if e.empty:
            if args.all:
                print(f"\nENTRY {e.index}: (empty, off={e.off}{ids})")
            continue
        if args.entry is not None and e.index != args.entry:
            continue
        print(f"\nENTRY {e.index}: off={e.off} sz={e.size} type={e.type}{ids} "
              f"funcs={[f.tag for f in e.funcs]}  [{e.abs_start}..{e.abs_end}]")
        for f in e.funcs:
            print(f"  --- func{f.index} tag={f.tag} [{f.abs_start}..{f.abs_end}]")
            for ins in eb.instrs(f):
                print(f"    {ins}")
    return 0


# The full event corpus: field 818x7 = 5726, battle 562x7 = 3934, world 13x6+15 = 93 -- 9753
# total (studies/eb-roundtrip/FINDINGS.md + the Rung-7 census). A gate that quietly verifies
# fewer than this is the "check that cannot fail" defect class -- if the container listing
# shrinks (key-format drift, a filter typo), the sweep must REFUSE, not pass.
_EB_CORPUS_FLOOR = 9753
# Stock raw= entries corpus-wide: 63 structural (world entry-0 lying func tables) + 10
# encode-verify (unused argFlag bits, 2 jp world binaries) = 73. A raw= entry round-trips
# TRIVIALLY, so a surge here is how an encoder regression would hide behind a green byte-exact
# count -- the gate bounds it: more raw= than stock means readable source silently degraded.
_EB_RAW_BASELINE = 73


def _eb_src_verify_all() -> int:
    """Round-trip EVERY event binary in the install -- field, battle, AND world, all languages --
    through the .ebs source form and report the byte-exact count per group: the eb-roundtrip
    arc's standing gate. Exit 0 only when the corpus is full-size AND every binary round-trips."""
    from . import extract
    from .eb import ebsrc

    try:
        bundle = extract._events_bundle()
        if not bundle:
            print("no events bundle found -- is the FF9 install reachable?", file=sys.stderr)
            return 2
        env = extract._load_env(extract._streaming_assets() / bundle)
    except ConfigError as ex:
        print(f"eb-src --verify-all: no FF9 install found ({ex})", file=sys.stderr)
        return 2
    todo = []
    for k, obj in env.container.items():
        kl = k.lower()
        if "eventbinary/" in kl and kl.endswith(".eb.bytes"):
            tail = kl.split("eventbinary/")[1]            # <group>/<lang>/<name>.eb.bytes
            parts = tail.split("/")
            todo.append((parts[0], parts[1] if len(parts) > 2 else "?",
                         parts[-1][:-len(".eb.bytes")], obj))
    if len(todo) < _EB_CORPUS_FLOOR:
        print(f"eb-src --verify-all: only {len(todo)} event binaries found "
              f"(expected {_EB_CORPUS_FLOOR}: field+battle+world x 7 langs) -- refusing to "
              f"call a partial corpus green", file=sys.stderr)
        return 2
    ok, failures, raw_entries = 0, [], 0
    per_group: dict = {}
    for group, lang, evt, obj in sorted(todo):
        data = extract._raw_bytes(obj.read())
        g = per_group.setdefault(group, [0, 0])
        g[1] += 1
        try:
            src = ebsrc.write_source(data)                # self-verifying
            assert ebsrc.assemble_source(src) == data
            ok += 1
            g[0] += 1
            raw_entries += sum(1 for ln in src.splitlines()
                               if ln.lstrip().startswith(".entry") and " raw=" in ln)
        except Exception as ex:                           # noqa: BLE001 -- report + count, never abort the sweep
            failures.append((f"{group}/{lang}", evt, str(ex)))
    groups = " | ".join(f"{g} {n[0]}/{n[1]}" for g, n in sorted(per_group.items()))
    print(f"{ok}/{len(todo)} binaries round-trip byte-exact ({groups}; "
          f"raw= entries {raw_entries}, stock baseline {_EB_RAW_BASELINE})")
    if raw_entries > _EB_RAW_BASELINE:
        print(f"eb-src --verify-all: {raw_entries} raw= entries exceed the stock baseline of "
              f"{_EB_RAW_BASELINE} -- readable source is silently degrading to verbatim hex, "
              f"which round-trips trivially. This is the signature of an encoder/decoder "
              f"regression; each raw= line names its reason (grep 'kept verbatim').",
              file=sys.stderr)
        return 1
    for lang, evt, msg in failures[:20]:
        print(f"  FAIL {lang}/{evt}: {msg}", file=sys.stderr)
    if len(failures) > 20:
        print(f"  ... and {len(failures) - 20} more", file=sys.stderr)
    return 1 if failures else 0


def _eb_src_naming(target, lang: str):
    """The OPTIONAL naming layer behind `eb-src`'s comments, for a target resolved BY FIELD ID
    through the install: ``(mes_entries, field_names, title_suffix)``. Every piece is best-effort
    -- comments are presentation, so a missing install / text block / (gitignored) dev manifest
    degrades what the comments SAY and never what the command DOES."""
    mes_entries = None
    try:
        from . import dialogue as _d
        body = _d.extract_field_mes(str(target), lang=lang)
        if body:
            mes_entries = _d.parse_mes(body)
    except Exception:                                     # noqa: BLE001 -- no install/.mes -> no previews
        mes_entries = None
    try:                                                  # ONE guard over the WHOLE name lookup --
        from . import extract                             # a partial one leaves the tail unguarded
        from ._fieldtable import FIELD_BY_ID
        names = extract._manifest_field_names()           # {} without the dev-only manifest
        # id-keyed FIELD_BY_ID is COMPLETE; find_fields walks the folder-keyed table (which drops
        # the ~142 fields that share an FBG folder), so it is only the NAME-query fallback
        fid = int(str(target).strip()) if str(target).strip().isdigit() else None
        if fid is None:
            rows = extract.find_fields(target)
            fid = rows[0]["id"] if len(rows) == 1 else None
        row = FIELD_BY_ID.get(fid) if fid is not None else None
        bits = [b for b in ([names.get(fid)] + list(row or [])) if b]
        return mes_entries, names, (" -- " + " | ".join(bits) if bits else "")
    except Exception:                                     # noqa: BLE001
        return mes_entries, {}, ""


def _print_source(text: str) -> None:
    """Print a .ebs whose dialogue previews carry real FF9 text (accented fr/gr/es, jp kana). The
    encoding half is the HOUSE mechanism every text-dumping verb uses -- :func:`_safe_console`,
    which reconfigures the streams to substitute instead of raising -- NOT a second encoder of
    this command's own. What is added here is the honesty: substitution silently LOSES characters,
    so when the text does not fit the stream say so ONCE on stderr, because what is on screen is
    then no longer what -o writes."""
    _safe_console()
    enc = getattr(sys.stdout, "encoding", None)
    lossy = False
    if enc:
        try:
            text.encode(enc)                              # a probe, not a conversion
        except (UnicodeEncodeError, LookupError):
            lossy = True
    print(text, end="")
    if lossy:
        print(f"eb-src: this console ({enc}) cannot show every character -- some of the text "
              f"above is degraded to '?'. Write the exact source with -o FILE.", file=sys.stderr)


def _cmd_story_seed(args: argparse.Namespace) -> int:
    import json as _json
    import os

    from . import flags as _flags, storyseed
    from .eb import EbScript

    t = args.target
    row_flags = (args.entrance is not None or args.after_advance or args.pre_phase_control
                 or args.name)
    if args.chain:
        if row_flags and not (args.beat and args.hub):
            print("story-seed: --entrance / --after-advance / --pre-phase-control / --name shape a "
                  "hub's row (--chain --beat --hub)", file=sys.stderr)
            return 1
        if not args.beat:
            # no beat given: print the zone's ADVANCE LADDER (the story's own flow through
            # the zone -- the beat-selection surface; a value = the state just after that
            # advance). Derived from the members' SC writes, never guessed.
            cpath = args.census or storyseed.find_census()
            if not cpath or not os.path.isfile(cpath):
                print("story-seed: dominance_census.json not found (see --census)", file=sys.stderr)
                return 1
            census = _json.load(open(cpath, encoding="utf-8"))
            donors = [d for (_m, d) in storyseed.chain_donors(args.chain)]
            _safe_console()
            print("the zone's advance ladder (pick one as --beat; each = the state just "
                  "after that story advance):")
            for v, name, writers in storyseed.chain_ladder(census, donors):
                print(f"  {v:6d}  ({name})  written by donor(s) {writers}")
            return 0
        try:
            beat = int(args.beat)
        except ValueError:
            beat = _flags.resolve_scenario(args.beat)
        cpath = args.census or storyseed.find_census()
        if not cpath or not os.path.isfile(cpath):
            print("story-seed: dominance_census.json not found (see --census)", file=sys.stderr)
            return 1
        census = _json.load(open(cpath, encoding="utf-8"))
        from .extract import EventBundle
        bundle = EventBundle()
        if args.hub:
            # THE HUB FORMAT (round 7): derive ONE [[journey]] row carrying the chain's whole
            # seed (stamped hub-side on the journey PICK, before the warp), install it in the
            # journeys.toml, and STRIP the members back to pure verbatim forks. Rebuild +
            # redeploy the members and `gen-hub` + build + deploy the hub after this.
            if not args.entry:
                print("story-seed: --hub needs --entry <member field id> (where the story starts, "
                      "e.g. the zone's entrance member)", file=sys.stderr)
                return 1
            if not os.path.isfile(args.hub):
                print(f"story-seed: journeys.toml not found: {args.hub}", file=sys.stderr)
                return 1
            # the slug names what makes the row distinct, so a post-phase or entrance row never
            # REPLACES a frozen pre-phase row of the same chain and beat (update_hub_journeys is
            # marker-keyed by slug); a plain row keeps its historical slug byte for byte. ONE rule,
            # the library's own default (storyseed.hub_row_slug)
            slug = storyseed.hub_row_slug(args.chain, beat, entrance=args.entrance,
                                          after_advance=args.after_advance,
                                          pre_phase_control=args.pre_phase_control)
            try:
                row = storyseed.hub_journey_toml(
                    args.chain, beat, census,
                    lambda d: EbScript.from_bytes(bundle.eb_for_id(d)),
                    entry=int(args.entry), slug=slug, name=args.name, entrance=args.entrance,
                    after_advance=args.after_advance, pre_phase_control=args.pre_phase_control)
            except ValueError as err:
                print(f"story-seed: {err}", file=sys.stderr)
                return 1
            storyseed.update_hub_journeys(args.hub, row, slug)
            stripped = storyseed.strip_chain_seeds(args.chain)
            _safe_console()
            print(row)
            print()
            print(f"story-seed: story {slug!r} installed in {args.hub}")
            if stripped:
                print(f"story-seed: {len(stripped)} member(s) stripped to pure verbatim forks "
                      "(ALL story state now comes from the hub pick) -- rebuild + redeploy them")
            print("next: ff9mapkit gen-hub <journeys.toml> then build + deploy the hub field")
            return 0
        rows = storyseed.seed_chain(args.chain, beat, census,
                                    lambda d: EbScript.from_bytes(bundle.eb_for_id(d)))
        _safe_console()
        for path, mid, donor in rows:
            print(f"  seeded {mid} (donor {donor}) @ {beat}: {path}")
            hz = storyseed.backwards_advance_hazards(census, donor, beat)
            if hz:
                print(f"    WARN: donor {donor} writes SC {hz} BELOW the seeded beat -- a "
                      "resident advance sequence run late trips stock's backwards-write "
                      "debug guard (Skip is safe; or seed this member at its own beat)")
        if rows:
            once = storyseed.chain_once_flag([m for (_p, m, _d) in rows])
            print(f"story-seed: {len(rows)} member(s) seeded @ beat {beat} -- ONCE-stamped "
                  f"(sentinel bit {once}): the first room entered asserts the beat, later "
                  "entries never rewind in-chain progression; New Game resets the sentinel")
        else:
            print(f"story-seed: {len(rows)} member(s) seeded @ beat {beat}")
        return 0
    if row_flags:
        print("story-seed: --entrance / --after-advance / --pre-phase-control / --name shape a "
              "hub's row (--chain --beat --hub)", file=sys.stderr)
        return 1
    if t.isdigit():
        from .extract import EventBundle
        data = EventBundle().eb_for_id(int(t))
        if not data:
            print(f"story-seed: no event script for field id {t}", file=sys.stderr)
            return 1
        label = t
    else:
        data = open(t, "rb").read()
        label = t
    if args.beats:
        _safe_console()
        for v, name in storyseed.staged_beats(EbScript.from_bytes(data)):
            print(f"  {v:6d}  ({name})")
        return 0
    if not args.beat:
        print("story-seed: --beat is required (use --beats to list this field's staged beats)",
              file=sys.stderr)
        return 1
    try:
        beat = int(args.beat)
    except ValueError:
        beat = _flags.resolve_scenario(args.beat)
    cpath = args.census or storyseed.find_census()
    if not cpath or not os.path.isfile(cpath):
        print("story-seed: dominance_census.json not found. It is built in a source checkout of the repo: "
              "run `py research/dominance_census.py` from the repo root, then pass --census <path> "
              "(an installed kit doesn't carry the script)",
              file=sys.stderr)
        return 1
    census = _json.load(open(cpath, encoding="utf-8"))
    donor = int(t) if t.isdigit() else None
    _safe_console()
    print(storyseed.seed_text(EbScript.from_bytes(data), beat, census,
                              field_label=label, donor=donor))
    return 0


def _story_pairs(pairs, flag: str, *, read: bool) -> dict:
    """``FIELD=VALUE`` options -> ``{field id: value}`` (the value read as bytes when ``read``). A numeric
    option also takes ``A=B,C=D`` lists (a path never splits: it may hold a comma); one field given two
    values is an error, never last-wins."""
    from pathlib import Path

    out = {}
    for s in (p for arg in pairs or [] for p in ([arg] if read else arg.split(",")) if p.strip()):
        k, sep, v = s.partition("=")
        if not sep or not k.strip().isdigit() or not v.strip() or not (read or v.strip().isdigit()):
            raise ValueError(f"{flag} takes FIELD=VALUE, got {s!r}")
        value = Path(v.strip()).read_bytes() if read else int(v)
        if out.get(int(k), value) != value:
            raise ValueError(f"{flag} gives field {int(k)} two values")
        out[int(k)] = value
    return out


def _add_story_trace_sources(p) -> None:
    """The options `story-trace` and `fork-report --trace` share: where each side's scripts come from, and
    which fork ids are whose (read by :func:`_story_trace_digests`)."""
    p.add_argument("--donor", action="append", metavar="FORK=DONOR",
                   help="the donor of a fork field id, for an engine with no ForkDonorPatch row "
                        "(every row then says don == fld). Repeatable")
    p.add_argument("--member", action="append", metavar="FORK=DONOR",
                   help="a member of the fork side's chain (repeatable; FORK=DONOR,FORK=DONOR lists "
                        "too). A fork run's rows in a REAL field that is no member, once it stood in "
                        "one, are its SEAM: reported as the crossing that led there, and a stock key "
                        "the fork reached only there as REACHED ONLY ACROSS A SEAM -- never matched")
    p.add_argument("--fork-root", action="append", metavar="DIR",
                   help="a mod root whose DictionaryPatch.txt registers the fork (default: every "
                        "mod folder in the install). Repeatable")
    p.add_argument("--script", action="append", metavar="FIELD=EB",
                   help="join the stock side's field FIELD against this .eb instead of the install's")
    p.add_argument("--fork-script", action="append", metavar="FIELD=EB",
                   help="join the fork side's field FIELD against this .eb (e.g. a build output)")
    p.add_argument("--lang", default=None,
                   help="script language (default us: trace the US build -- the census is US bytes)")


def _story_trace_digests(args: argparse.Namespace, stock_specs, fork_specs, *, who: str, fork_flag: str):
    """The front half `story-trace` and `fork-report --trace` share: read each side's runs (``RUN`` or
    ``RUN#N``), resolve the scripts each side RAN (``--script``/``--fork-script``/``--fork-root``, else the
    install and every mod folder it stacks), and digest every run (``--donor``/``--member``). Returns
    ``(stock digests, fork digests, member set)`` -- or None, after printing why to stderr under ``who`` (the
    caller picks its own exit code)."""
    from pathlib import Path

    from . import storytrace as S

    notes: list = []
    lang = args.lang or "us"

    def load(spec: str) -> list:
        """``RUN`` or ``RUN#N`` -> ``[(label, rows)]``: every traced run the file holds, or its N-th (1-based).
        One story.jsonl holds every ``storytrace 1`` of a launch; read whole, their union would count a key
        reached in 1 of 3 runs as reached in 1 of 1."""
        head, sep, tail = spec.rpartition("#")
        pick = int(tail) if sep and head and tail.isdigit() else None
        q = Path(head if pick is not None else spec)
        p = q / "story.jsonl" if q.is_dir() else q          # a harness run dir holds its story.jsonl
        runs = S.split_runs(S.read_trace(p))
        label = f"{p.parent.name}/{p.name}"
        if not runs:
            raise S.TraceError(f"{p}: no traced run (no `arm` epoch)")
        if pick is not None:
            if not 1 <= pick <= len(runs):
                raise ValueError(f"{spec}: {p} holds {len(runs)} traced run(s)")
            return [(f"{label}#{pick}", runs[pick - 1])]
        if len(runs) == 1:
            return [(label, runs[0])]
        notes.append(f"{who}: {p} holds {len(runs)} traced runs (one per `storytrace 1`) -- each is "
                     f"read as its own run on this side; name one as {spec}#N")
        return [(f"{label}#{i}", rows) for i, rows in enumerate(runs, 1)]

    try:
        stock_ex = _story_pairs(args.script, "--script", read=True)
        fork_ex = _story_pairs(args.fork_script, "--fork-script", read=True)
        donors = _story_pairs(args.donor, "--donor", read=False)
        members = _story_pairs(args.member, "--member", read=False)
        if members and not fork_specs:
            raise ValueError(f"--member names the FORK side's chain -- give its runs with {fork_flag}")
        for flag, given in (("--donor", donors), ("--fork-script", fork_ex)):
            if given and not fork_specs:
                raise ValueError(f"{flag} names the FORK side -- give its runs with {fork_flag}")
        for fid in sorted(set(donors) & set(members)):
            if donors[fid] != members[fid]:
                raise ValueError(f"--donor gives fork {fid} donor {donors[fid]}, --member gives it "
                                 f"{members[fid]} -- one fork, one donor")
        stock_runs = [run for spec in stock_specs for run in load(spec)]
        fork_runs = [run for spec in fork_specs or [] for run in load(spec)]
    except (ValueError, OSError) as ex:                         # TraceError is a ValueError
        print(f"{who}: {ex}", file=sys.stderr)
        return None

    roots = [Path(r) for r in args.fork_root or []]
    if not roots:                                   # default: every mod folder the install stacks
        try:
            roots = sorted(p.parent for p in find_game_path(args.game).glob("*/DictionaryPatch.txt"))
        except ConfigError:
            pass                                    # no install: only --script/--fork-script resolve
    try:
        stock = S.stock_script_source(args.game, lang=lang, explicit=stock_ex)
        fork = S.mod_script_source(roots, fallback=stock, lang=lang, explicit=fork_ex)
    except (ValueError, OSError) as ex:                         # a --script/--fork-script that is no .eb
        print(f"{who}: {ex}", file=sys.stderr)
        return None

    _safe_console()
    for note in notes:
        print(note, file=sys.stderr)
    # A mod folder's own copy of a STOCK field's script is what the game ran there, on BOTH sides: the fork
    # side joins against it (mod_script_source), the stock side against the install's bytes -- warned.
    for side, runs, explicit in (("stock", stock_runs, stock_ex), ("fork", fork_runs, fork_ex)):
        for fid in sorted({r.fld for _l, rows in runs for r in rows if r.k == "w" and r.m == S.FIELD_MODE}):
            if fid in explicit:
                continue
            for root in S.stock_overrides(fid, roots, lang=lang):
                if side == "stock":
                    print(f"{who}: WARN {root} overrides stock field {fid}'s script -- the stock side "
                          f"ran that, not the install's bytes it is joined against", file=sys.stderr)
                else:
                    print(f"{who}: the fork side's field {fid} joins against {root}'s override of its "
                          f"stock script (the bytes the game ran)", file=sys.stderr)
    try:
        sd = [S.digest(label, rows, scripts=stock) for label, rows in stock_runs]
        fd = [S.digest(label, rows, scripts=fork, donor_scripts=stock, donors=donors, members=members)
              for label, rows in fork_runs]
    except (ValueError, RuntimeError, OSError) as ex:
        print(f"{who}: {ex}", file=sys.stderr)
        return None
    return sd, fd, members


def _cmd_story_trace(args: argparse.Namespace) -> int:
    """Read collected story-write traces (memoria-patch s88): one side joined to its scripts, or N stock runs
    against N fork runs as the set difference (studies/story-trace/PLAN.md)."""
    from pathlib import Path

    from . import storytrace as S

    got = _story_trace_digests(args, args.runs, args.fork or [], who="story-trace", fork_flag="--fork")
    if got is None:
        return 1
    sd, fd, members = got
    if fd:
        c = S.compare(sd, fd, members=members)
        text = S.report(c, writers=args.writers)
        # with a member set, a member whose rows name another donor (no ForkDonorPatch row) was keyed by the
        # set, not by the engine -- the deploy the run exercised is not the one named
        bad = (bool(c.stock_only) or bool(c.clobbers) or any(d.failures or d.seams for d in sd + fd)
               or any(d.mismatched for d in fd))
    else:
        text = S.report_runs(sd, writers=args.writers)
        bad = any(d.failures for d in sd)
    bad = bad or any(d.incomplete for d in sd + fd)         # a cut run's absences are not evidence
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text, end="")
    return 1 if (bad and args.strict) else 0


def _cmd_eb_src(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .eb import ebsrc

    if args.verify_all:
        return _eb_src_verify_all()
    if not args.target:
        print("eb-src: give a field id/name or a .eb path (or --verify-all)", file=sys.stderr)
        return 2
    plain = getattr(args, "plain", False)
    mes_entries, field_names = None, None
    try:
        p = Path(args.target)
        if p.is_file():                                   # a bare path: no id, so no .mes / names
            data = p.read_bytes()
            title = p.name
        else:
            from . import extract
            data = extract.extract_event_script(args.target, lang=args.lang)
            if data is None:
                print(f"eb-src: could not resolve {args.target!r} to a field event binary "
                      f"(lang {args.lang})", file=sys.stderr)
                return 2
            title = f"field {args.target} lang {args.lang}"
            if not plain:
                mes_entries, field_names, suffix = _eb_src_naming(args.target, args.lang)
                title += suffix
        src = ebsrc.write_source(data, title=title, enrich=not plain,   # raises on any deviation
                                 mes_entries=mes_entries, field_names=field_names)
        if args.out:
            Path(args.out).write_text(src, encoding="utf-8")
            print(f"wrote {args.out} ({len(src.splitlines())} lines, round-trip verified)")
        else:
            _print_source(src)
    except (ebsrc.EbSrcError, OSError) as ex:
        print(f"eb-src: {ex}", file=sys.stderr)
        return 2
    return 0


def _cmd_eb_asm(args: argparse.Namespace) -> int:
    from pathlib import Path

    from .eb import ebsrc

    try:
        src_path = Path(args.src)
        out = Path(args.out) if args.out else src_path.with_suffix(".eb")
        if out.exists() and out.resolve() == src_path.resolve():
            print(f"eb-asm: output {out} is the source file itself -- assembling would "
                  f"destroy your source; pass -o with a different path", file=sys.stderr)
            return 2
        src = src_path.read_text(encoding="utf-8-sig")
        against = getattr(args, "against", None)
        if against:                                       # EDIT-THROUGH-SOURCE: splice, don't rebuild
            donor_path = Path(against)
            if out.exists() and donor_path.exists() and out.resolve() == donor_path.resolve():
                print(f"eb-asm: output {out} is the --against donor itself -- the donor is the "
                      f"reference this splice is verified against, and overwriting it destroys "
                      f"your only copy of the original bytes; pass -o with a different path",
                      file=sys.stderr)
                return 2
            donor = donor_path.read_bytes()
            data, report = ebsrc.assemble_against(src, donor)
            for line in report:
                print(f"  spliced {line}")
            total = ebsrc.count_functions(src)
            print(f"{len(report)} function(s) spliced, {total - len(report)} untouched "
                  f"(donor {len(donor)}B -> {len(data)}B)")
        else:
            data = ebsrc.assemble_source(src)
        if args.verify_against:
            want = Path(args.verify_against).read_bytes()
            if data != want:
                n = min(len(data), len(want))
                at = next((i for i in range(n) if data[i] != want[i]), n)
                print(f"MISMATCH vs {args.verify_against} at byte {at} "
                      f"(assembled {len(data)}B, reference {len(want)}B)", file=sys.stderr)
                return 1
            print(f"verified: matches {args.verify_against} byte-exact ({len(data)}B)")
        out.write_bytes(data)
        print(f"wrote {out} ({len(data)} bytes)")
        # the --against path gates lint (no-worse-than-donor) before it returns; the full path
        # has no donor to compare, so at least SAY when the output carries error-class issues
        # (the softlock/runs-off-the-end family) instead of a bare success line
        if not against:
            from .eblint import lint_eb
            errs = [i for i in lint_eb(data) if i.severity == "error"]
            if errs:
                print(f"eb-asm: WARNING: the output has {len(errs)} lint error(s) -- "
                      f"inspect with `ff9mapkit lint-eb {out}` before deploying", file=sys.stderr)
    except (ebsrc.EbSrcError, OSError) as ex:
        print(f"eb-asm: {ex}", file=sys.stderr)
        return 2
    return 0


def _pursuit_extent(wmesh) -> float:
    """Moved to :func:`ff9mapkit.scene.routes.pursuit_extent` (the Workspace's stage
    sweep shares it); kept as an alias for the lint lane below."""
    from .scene.routes import pursuit_extent
    return pursuit_extent(wmesh)


def _cmd_behavior(args: argparse.Namespace) -> int:
    """behavior compile|lint|view <field.toml> -- the [behavior] tree surface, offline.

    compile: dry-compile (placeholder entry slots -- the real ones bind at build) and
    print the report: blackboard map (the ~ Flags live trace), per-unit action ids,
    public-flag indices for [[choice]] set_flag wiring. lint: the static checks plus a
    walkability SWEEP of every route a patrol/march/flee references (the layout
    probe's sweep -- a leg that leaves the mesh stalls its walker in-game); a
    route="auto" patrol/march is judged on its ROUTED line (what the build compiles)
    and each auto-routed leg is reported as such, not as a jam. Every sweep is
    FLOOR-AWARE: a leg crossing floors anywhere but a real seam edge wedges against
    the terrace base (looks on-mesh in flattened 2D) and is an error. lint also
    sweeps the DYNAMIC feeds: a chase tests the family of pursuit legs its branch's
    own near radius admits; a wander is modelled the way the engine plays it -- the
    roll lands ANYWHERE in the box, mesh or not, so walker x every-roll-cell legs
    are tested and the jam fraction reported. view: compile, then
    disassemble every generated body (the ticker, each duty walk, each dispatch/nudge
    function) -- the bytecode the trees became."""
    from . import build as _build
    from .content import behavior as B
    from .content import behaviortoml as BT

    project = _build.FieldProject.load(args.field)
    raw = project.raw
    if not BT.table(raw):
        print("no [behavior] table (with [[behavior.unit]] rows) in this field.toml",
              file=sys.stderr)
        return 2
    problems = BT.validate(raw, verbatim="verbatim_eb" in raw)

    wmesh = None
    wmesh_err = None
    try:
        wmesh = _build.behavior_walkmesh(project)
    except Exception as e:
        wmesh_err = str(e)
    plan = {}
    plan_err = None
    if BT.wants_autoroute(raw):
        try:                                       # wmesh None -> the plan's own error
            plan = BT.autoroute_plan(raw, wmesh)
        except BT.BehaviorTomlError as e:
            plan_err = str(e)
    floors = None                                  # the SHIPPED mesh's floors, for on_floor names/indices
    floor_errs, floor_warns = [], []
    try:
        floors = _build.behavior_floor_table(project)
        if floors is not None:
            floor_errs, floor_warns = BT.floor_problems(raw, floors)
    except Exception as e:                         # noqa: BLE001 -- reported, never a crash
        floor_errs = [f"[behavior] floor table: {e}"]

    if args.action == "lint":
        warnings = list(floor_warns)
        problems += floor_errs
        routed_lines = BT.describe_autoroute(plan, raw)
        if plan_err:
            problems.append(plan_err)
        # THE CLOCK-COUPLED BATTLE LAW: a timed field firing a scene whose AI reads
        # B_SYSVAR[17] (= TimerUI.Time) -- it ends itself on an expired clock
        warnings += BT.clock_coupled_warnings(raw, game=getattr(args, "game", None))
        # THE DRAINING-CONDITION LAW: stacked once-branches on a gate that can stop
        # holding -- everything below the first silently starves
        warnings += BT.draining_once_warnings(raw)
        # a hud digits reserve wider than the u16 value operand can ever show
        warnings += BT.hud_digits_warnings(raw)
        mpaths = BT.marker_paths(raw)
        if wmesh is None:
            warnings.append(f"(no walkmesh resolved -- route sweeps skipped: {wmesh_err})")
        else:
            from .scene import routes as _routes
            bedges = _routes.mesh_boundary_edges(wmesh)
            positions = BT._npc_marker_positions(raw)
            seen = set()
            jam_hint = False
            for ref in BT.movement_route_refs(raw):
                # sweep what the walker actually walks: patrol always CYCLES (wrap leg
                # included), march never does; flee keeps the marker's own closed flag
                # (threat-gone retargets make any refuge pair a plausible leg)
                key = (ref["ui"], ref["bi"])
                if ref["autoroute"] and key in plan:
                    pts = plan[key]["points"]      # the ROUTED line is what compiles --
                    closed = ref["verb"] == "patrol"   # lint judges it, not the authored one
                    name = f"{ref['verb']} {BT._route_label(ref['value'])} ({ref['unit']!r})"
                elif ref["autoroute"]:
                    continue                       # plan errored -- already a problem
                else:
                    try:
                        pts = BT._resolve_route(ref["value"], positions, mpaths,
                                                ref["unit"] or "?")
                    except BT.BehaviorTomlError:
                        continue                   # unresolvable -> validate reported it
                    closed = (ref["verb"] == "patrol" or
                              (ref["verb"] == "flee" and isinstance(ref["value"], str)
                               and mpaths.get(ref["value"], ((), False))[1]))
                    name = (ref["value"] if isinstance(ref["value"], str)
                            else f"{ref['unit']}#{ref['bi']} {ref['verb']}")
                dk = (tuple(map(tuple, pts)), closed)
                if dk in seen:
                    continue
                seen.add(dk)
                legs = _routes.sweep_polyline(pts, wmesh, bedges, closed=closed)
                probs = _routes.describe_leg_problems(name, legs)
                # OFF-MESH and an unseamed floor crossing both jam every lap = errors
                jams = [p for p in probs if "OFF-MESH" in p or "NO SEAM" in p]
                problems += jams
                warnings += [p for p in probs if p not in jams]
                if jams and ref["verb"] in ("patrol", "march") and not ref["autoroute"]:
                    jam_hint = True
            if jam_hint:
                warnings.append('hint: patrol/march accept route = "auto" -- the build '
                                're-routes jammed legs through the walkmesh pathfinder '
                                '(clear legs stay as authored)')
            # THE PURSUIT SWEEP: chase/wander have no authored line to route (their
            # target is a runtime position -- the Path-B study), so sweep the FAMILY of
            # legs each branch's own engagement gate admits. WARNINGS only: a dynamic
            # jam is probabilistic (it needs the quarry to stand on a bad spot), unlike
            # a static route's off-mesh leg, which jams every lap.
            extent = _pursuit_extent(wmesh)
            pursuit_hint = False
            pseen = set()
            for ref in BT.pursuit_refs(raw):
                label = (f"{ref['verb']} {ref['target']!r} ({ref['unit']!r} "
                         f"branch #{ref['bi']})")
                if ref["verb"] == "wander":
                    # the roll-anywhere, floor-aware model: the engine's roll never
                    # checks the mesh, so the family is walker x EVERY box cell
                    dk = ("wander", ref["centre"], ref["wradius"])
                    if dk in pseen:
                        continue
                    pseen.add(dk)
                    res = _routes.sweep_wander(wmesh, ref["centre"][0], ref["centre"][1],
                                               ref["wradius"], bedges=bedges)
                    warnings += _routes.describe_wander_problems(
                        f"{ref['target']!r} ({ref['unit']!r} branch #{ref['bi']})", res)
                    continue
                radius = ref["radius"]
                ungated = radius is None
                if ungated:
                    radius = extent            # no near gate -> the whole field
                dk = (ref["verb"], radius, ref["standoff"], ref["source_box"],
                      ref["target_box"], ref.get("same_floor", False))
                if dk in pseen:
                    continue                   # identical families (the raid's twin
                pseen.add(dk)                  # guards) report once
                res = _routes.sweep_pursuit(wmesh, radius, standoff=ref["standoff"],
                                            same_floor=ref.get("same_floor", False),
                                            bedges=bedges,
                                            source_box=ref["source_box"],
                                            target_box=ref["target_box"])
                if ungated:
                    label += " [UNGATED: no near/any_near row bounds this target, so the "
                    label += f"family is the whole field ({extent:.0f}u)]"
                probs = _routes.describe_pursuit_problems(label, res)
                warnings += probs
                if probs and res["blocked"]:
                    pursuit_hint = True
            if pursuit_hint:
                warnings.append('hint: a dynamic chase cannot be auto-routed (no '
                                'build-time leg origin) -- tighten the branch\'s near '
                                'radius so it engages only where the line is clear, or '
                                'add a march route = "auto" approach leg and chase from '
                                'close range')
        if not problems:
            # Lint compiles too: it ran only the validator and the sweeps, so it called a tree "clean" that
            # `behavior compile` and the build then refused (a hold_ground fallback, a drift with every = 0,
            # a blackboard band exhausted).
            try:
                BT.dry_compile(raw, routed=plan, floors=floors)
            except (B.BehaviorError, BT.BehaviorTomlError) as e:
                problems.append(str(e))
        for p in problems:
            print(f"error: {p}")
        for w in warnings:
            print(f"warning: {w}")
        for r in routed_lines:
            print(f"routed: {r}")
        if not problems and not warnings:
            print("behavior lint: clean" + (" (auto-routing applied)" if routed_lines else ""))
        elif not problems:
            print("behavior lint: no errors")
        return 1 if problems else 0

    if plan_err:
        problems.append(plan_err)
    # the floor table's errors refuse compile/view exactly as they refuse lint and the build: an unknown floor
    # name must not reach dry_compile (it raised there), and a table that failed to resolve must not compile
    # with PLACEHOLDER floors (every name read as floor 0 in a clean-looking report)
    problems += floor_errs
    if problems:
        for p in problems:
            print(f"error: {p}", file=sys.stderr)
        return 1
    for w in floor_warns:
        print(f"warning: {w}", file=sys.stderr)
    try:
        fb, cb = BT.dry_compile(raw, routed=plan, floors=floors)     # placeholders (build binds real ones)
    except (B.BehaviorError, BT.BehaviorTomlError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    b = raw["behavior"]
    print(cb.report)
    pf = [(nm, fb.bb.flag(str(nm))) for nm in (b.get("public_flags") or [])]
    if pf:
        print("\npublic flags (wire [[choice]] set_flag rows to these indices):")
        for nm, idx in pf:
            print(f"  {nm} -> Global.Bit[{idx}]  (set_flag = [{idx}, 1])")
    if fb.pool_flags:
        print("\npool spawn-request flags (a [[choice]] Hire row sets one; the next "
              "never-spawned pooled unit spawns at the player):")
        for nm, idx in fb.pool_flags.items():
            print(f"  {nm} -> Global.Bit[{idx}]  (set_flag = [{idx}, 1])")
    routed_lines = BT.describe_autoroute(plan, raw)
    if routed_lines:
        print('\nauto-routed legs (route = "auto"; clear legs stay as authored):')
        for r in routed_lines:
            print(f"  {r}")
    print(f"\nstable hash {cb.stable_hash()}  (entry slots shown are PLACEHOLDERS; "
          f"announce txids bind at build)")
    if args.action == "view":
        from .eb import disasm as D

        def dump(label, body):
            print(f"\n--- {label} ({len(body)} bytes)")
            for ins in D.iter_code(body, 0, len(body)):
                print(f"    {ins}")
        dump("ticker (the seated brain entry)", cb.ticker_body)
        dump("Main_Init prepend (the blackboard reset + persistent-table guards)", cb.main_init)
        for name, body in cb.duty_bodies.items():
            dump(f"{name}: tag-1 duty walk", body)
        for name, funcs in cb.action_funcs.items():
            for tag, body in funcs:
                dump(f"{name}: tag-{tag} body", body)
    return 0


_MOTION_CSV_HEADER = ("prop", "label", "tick", "x", "height", "z", "face")


def _cmd_motion(args: argparse.Namespace) -> int:
    """motion <field.toml> [--csv OUT] [--ticks N] -- the ``[[prop]] motion`` surface, offline and PURE (no
    build, no templates, no install).

    Runs the refusals validate, lint and the build share (``motion.problems``, the donor read through
    ``build.donor_field_id`` exactly as validate reads it) and exits 1 on any; otherwise prints the build's own
    report lines for every mover WITHOUT uids (the entry slots bind at build): path, period in ticks and
    seconds, bounds, the largest per-tick step (SNAPS past the smoother) and ticks 0-3. ``--csv`` writes the
    predictor's path (``motion.csv_rows`` -> ``motion.pose``; THE PREDICTOR IS THE ORACLE -- nothing here
    re-derives the math): one full cycle of every mover, or ``--ticks N`` for all of them.

    THE CSV TICK CAP: a mover's cycle is the lcm of its periods, and two coprime legal periods (8191 with a bob
    of 8192) make it ~67 million ticks -- a de-facto hang and a CSV of millions of rows. So the DEFAULT stops at
    ``motion.PERIOD_MAX`` ticks, which still spans one whole period of EVERY channel on its own (no legal period
    exceeds it), and says so per capped mover. An explicit ``--ticks`` is honoured as given."""
    from . import build as _build
    from .content import motion as _motion

    if args.ticks is not None and args.csv is None:
        print("--ticks sets the CSV's length -- give --csv OUT too", file=sys.stderr)
        return 2
    if args.ticks is not None and args.ticks < 1:
        print(f"--ticks must be at least 1, got {args.ticks}", file=sys.stderr)
        return 2
    try:
        project = _build.FieldProject.load(args.field)
    except (OSError, ValueError) as e:
        print(f"failed to load: {e}", file=sys.stderr)
        return 2
    raw = project.raw
    problems = _motion.problems(raw, donor=_build.donor_field_id(raw))
    if problems:
        for p in problems:
            print(f"error: {p}", file=sys.stderr)
        return 1
    specs = []                                     # TOML order, idx = the [[prop]] index (what the build reports)
    for i, p in enumerate(raw.get("prop") or []):
        s = _motion.parse(p, i) if isinstance(p, dict) else None
        if s is not None:
            specs.append(s)
    if not specs:
        print("no [[prop]] with a motion table in this field.toml", file=sys.stderr)
        return 2
    for line in _motion.report_lines([(s, None) for s in specs]):
        print(line)
    if args.csv is None:
        return 0

    import csv
    rows = []
    for s in specs:
        n = args.ticks
        if n is None:
            n = min(s.cycle, _motion.PERIOD_MAX)
            if s.cycle > n:
                print(f"note: {s.label} repeats every {s.cycle} ticks (the lcm of its periods "
                      f"{', '.join(map(str, s.periods))}) -- its CSV stops at {n} ticks, which spans one whole "
                      f"period of each channel; pass --ticks N for more", file=sys.stderr)
        rows += _motion.csv_rows(s, n)
    try:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(_MOTION_CSV_HEADER)
            w.writerows(rows)
    except OSError as e:
        print(f"could not write {args.csv}: {e}", file=sys.stderr)
        return 2
    print(f"wrote {args.csv} ({len(rows)} rows, {len(specs)} mover(s))")
    return 0


def _cmd_camera(args: argparse.Namespace) -> int:
    from .scene import bgx, cam
    scene = bgx.BgxScene.from_file(args.bgx)
    if not scene.cameras:
        print("no CAMERA block in scene", file=sys.stderr)
        return 2
    c = scene.cameras[0]
    d = cam.decompose(c)
    print(f"camera: proj(H)={c.proj} pos={c.t} range={c.range} fovX={d['fov_x_deg']:.2f} "
          f"k={d['k']:.5f} C={tuple(round(x) for x in d['C'])} pitch={cam.pitch_deg(c):.1f}")
    w = cam.pitch_warning(cam.pitch_deg(c))
    if w:
        print(f"warning: {w}", file=sys.stderr)
    if args.regen:
        r, t = cam.synth_r_t(d["C"], d["R_ortho"], c.proj, k=d["k"])
        c.r, c.t = r, t
        scene.set_camera(c)
        with open(args.regen, "w", newline="\n", encoding="utf-8") as fh:
            fh.write(scene.to_text())
        print(f"regenerated camera -> {args.regen}")
    return 0


def _cmd_walkmesh(args: argparse.Namespace) -> int:
    from .scene import bgi
    if args.action == "obj":
        out = bgi.obj_to_bgi(args.input)
        with open(args.output, "wb") as fh:
            fh.write(out)
        m = bgi.BgiWalkmesh.from_bytes(out)
        print(f"obj -> .bgi: {len(m.tris)} tris, {len(m.verts)} verts, {len(out)} bytes -> {args.output}")
        _v, faces, _f = bgi.load_obj_floors(args.input)
        moved = sum(1 for t, f in zip(m.tris, faces) if tuple(t.vtx) != tuple(f))
        if moved:                              # the floor-major regroup moved ids: say so (never silently)
            print(f"  note: the obj reopens a floor -- the triangles were regrouped floor by floor (the "
                  f"engine requires it); {moved} of {len(faces)} triangle ids moved from face order. "
                  f"`walkmesh verify {args.output}` prints each floor's range.")
    elif args.action == "fix":
        m = bgi.BgiWalkmesh.from_file(args.input)
        m.rebuild_neighbors()
        out = m.to_bytes()
        with open(args.output or args.input, "wb") as fh:
            fh.write(out)
        print(f"rebuilt neighbor links for {len(m.tris)} tris -> {args.output or args.input}")
        probs = bgi.floor_order_problems(m)
        if probs:                              # fix rebuilds links; it never reorders triangles
            print(f"  ! still NOT floor-major ({probs[0]}) -- `walkmesh fix` rebuilds neighbour links only; "
                  f"[walkmesh] bgi refuses this file. Re-author it as a [walkmesh] obj (the build regroups).",
                  file=sys.stderr)
            return 1
    elif args.action == "verify":
        return _walkmesh_verify(args.input)
    return 0


def _floor_table_lines(table, floor_major) -> list:
    """The `walkmesh verify` floor table: ``floors: 0 'ground' tris 0-7 | 1 'terrace' tris 8-15
    floor-major: yes`` -- which triangle ids (``B_BGIID``) each floor (``B_BGIFLOOR``) owns. Six floors
    per line, so a 23-floor stock field stays readable."""
    if not table:
        return []
    cells = []
    for fi, name, first, last, count in table:
        label = f"{fi} {name!r}" if name else f"{fi}"
        if count == 0:
            cells.append(f"{label} (no tris)")
        elif last - first + 1 == count:
            cells.append(f"{label} tris {first}-{last}")
        else:
            cells.append(f"{label} tris {first}..{last} ({count}, NOT contiguous)")
    rows = [" | ".join(cells[i:i + 6]) for i in range(0, len(cells), 6)]
    tail = f"   floor-major: {'yes' if floor_major else 'NO'}"
    out = [f"  floors: {rows[0]}"] + [f"          {r}" for r in rows[1:]]
    out[-1] += tail
    return out


def _walkmesh_verify(path: str) -> int:
    """Run the walkmesh + content checks standalone (no build). Accepts a .field.toml (full checks:
    geometry, content placement, layer art) or a raw .bgi (geometry only). Exit 1 if any warning."""
    from .scene import bgi
    if str(path).endswith(".toml"):
        from .build import FieldProject, verify_walkmesh
        rep = verify_walkmesh(FieldProject.load(path))
        print(f"walkmesh verify: {path}  [{rep.get('source', '?')}]")
    else:
        from .build import _walkmesh_stats
        try:
            # an .obj (what a Blender export or `import --editable` writes) is compiled first, as the build
            # would; it used to traceback "not a .bgi (bad magic)"
            wm = (bgi.BgiWalkmesh.from_bytes(bgi.obj_to_bgi(path)) if str(path).lower().endswith(".obj")
                  else bgi.BgiWalkmesh.from_file(path))
        except (ValueError, OSError) as e:
            print(f"walkmesh verify: {path}: {e} -- give a .field.toml (full checks), a .bgi or an .obj",
                  file=sys.stderr)
            return 2
        rep = {**_walkmesh_stats(wm), "warnings": []}
        probs = bgi.floor_order_problems(wm)
        if probs:                              # a raw .bgi: [walkmesh] bgi would refuse to ship it
            rep["warnings"].append(
                f"not floor-major: {probs[0]} -- the engine indexes its triangle list by triangle id, so "
                f"[walkmesh] bgi refuses this file; re-export it through [walkmesh] obj (which regroups "
                f"floor by floor)")
        print(f"walkmesh verify: {path}")
    if rep.get("floors") is not None:
        line = f"  floors {rep['floors']}  |  walk-reachable {rep['reachable']}"
        if rep["stranded"]:
            line += f"  |  NOT reachable on foot: {rep['stranded']}"
        print(line)
        extra = f", {len(rep['degenerate'])} degenerate tri(s)" if rep["degenerate"] else ""
        print(f"  {rep['tris']} tris, {rep['verts']} verts, {rep['seams']} cross-floor seam(s){extra}")
        at = rep.get("attributes") or {}
        if any(at.values()):
            print(f"  triangle attributes: {at.get('alt_footstep', 0)} alternate footstep, "
                  f"{at.get('closed_to_player', 0)} closed to the player, {at.get('closed_to_npcs', 0)} closed to NPCs")
        for ln in _floor_table_lines(rep.get("floor_table") or [], rep.get("floor_major")):
            print(ln)
        if rep.get("bounds"):
            b = rep["bounds"]
            print(f"  bounds  x{b['x']}  z{b['z']}")
    warns = rep.get("warnings", [])
    if warns:
        print(f"  {len(warns)} warning(s):")
        for m in warns:
            print(f"    ! {m}")
        return 1
    print("  OK -- no warnings.")
    return 0


def _cmd_guide(args: argparse.Namespace) -> int:
    from .scene import bgi, cam, guide
    if args.from_bgx:                              # use an existing camera (e.g. the Blender export)
        cams = cam.parse_bgx_cameras(args.from_bgx)
        if not cams:
            print(f"no CAMERA in {args.from_bgx}", file=sys.stderr)
            return 2
        g = cams[0]
        pitch = cam.pitch_deg(g)
    else:                                          # author a camera from pitch/distance/fov
        g = guide.make_camera(args.pitch, args.distance, fov_x_deg=args.fov)
        pitch = args.pitch
    try:
        fr = guide.frame_floor(g, back_canvas_y=args.back, front_canvas_y=args.front)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"camera pitch={pitch:.1f} fovX={cam.decompose(g)['fov_x_deg']:.1f}")
    w = cam.pitch_warning(pitch)
    if w:
        print(f"warning: {w}", file=sys.stderr)
    print(f"floor world z [{fr.zf}..{fr.zb}] half-width {fr.half_width}")
    for nm, wld, cv in zip(("BL", "BR", "FR", "FL"), fr.corners_world, fr.corners_canvas):
        print(f"  {nm}: world {wld} -> canvas px {cv}")
    print(f"walkmesh corners (x,z): {guide.walkmesh_corners(fr)}")
    if args.png:
        if args.template and getattr(args, "template_layers", False):
            import os
            out_dir = os.path.dirname(args.png) or "."
            base = os.path.splitext(os.path.basename(args.png))[0]
            files = guide.render_paint_template_layers(g, fr, out_dir, basename=base)
            print(f"paint template: {len(files) - 1} layer PNGs + manifest -> {out_dir} "
                  f"(load {base}.manifest.json in your paint app)")
        elif args.template:
            wpx, hpx = guide.render_paint_template(g, fr, args.png)
            print(f"paint template ({wpx}x{hpx}, transparent - paint UNDER it) -> {args.png}")
        else:
            guide.render_paint_guide(g, fr, args.png)
            print(f"paint guide (checkerboard) -> {args.png}")
    return 0


def error_line(e) -> str:
    """A refusal as ONE ``error:`` line with its first reason on it -- the line the Workspace turns into a
    Problems row (editor/feedback.py's anchor). ``invalid field project X:\n  - reason`` used to anchor on its
    header alone, and the reason, one line down, never reached the row."""
    text = str(e).strip()
    head, _, rest = text.partition("\n")
    reasons = [ln.strip()[2:].strip() for ln in rest.splitlines() if ln.strip().startswith("- ")]
    if reasons and head.endswith(":"):
        more = f" (+{len(reasons) - 1} more below)" if len(reasons) > 1 else ""
        return f"error: {head} {reasons[0]}{more}" + ("\n" + rest if len(reasons) > 1 else "")
    return f"error: {text}"


def _cmd_build(args: argparse.Namespace) -> int:
    from pathlib import Path
    from .build import BuildError, FieldProject, build_mod
    try:
        projects = [FieldProject.load(p) for p in args.field]
    except (OSError, ValueError) as e:
        print(f"error: failed to load project: {e}", file=sys.stderr)
        return 2
    out = Path(args.out)
    try:
        info = build_mod(projects, out, mod_name=args.mod_name, author=args.author,
                         description=args.description,
                         preserve_existing=getattr(args, "preserve_existing", False),
                         allow_reflow=getattr(args, "reflow_flags", False))
    except (BuildError, ValueError) as e:
        print(error_line(e), file=sys.stderr)
        return 2
    print(f"built mod '{args.mod_name}' -> {info['root']}")
    for line in info["dictionary"]:
        print(f"  {line}")
    for w in info.get("warnings", []):
        print(f"warning: {w}", file=sys.stderr)
    print("To play it, deploy it: the Workspace's Build & Deploy, or `ff9mapkit deploy <field.toml> --id N` "
          "(it checks the id against what's already in the game first).")
    return 0


def _cmd_paint_template(args: argparse.Namespace) -> int:
    """Project a field.toml's FLOOR + CONTENT onto per-layer trace-over paint-template PNGs (+ a legend).

    Unlike `guide` (camera-only), this reads the whole field: it resolves the camera, frames the floor,
    and projects every content marker (NPCs/props/gateways/events/save points/ladders/jumps/choices/
    waypoints/camera zones/spawn) -- so the artist sees where each thing lands + how tall to paint it.
    Works on a from-scratch field (full floor + content) or a fork (content overlay on the real art)."""
    import os

    from . import build
    from .scene import guide, paint
    try:
        project = build.FieldProject.load(args.field)
    except (OSError, ValueError, KeyError) as e:
        print(f"error: can't load {args.field}: {e}", file=sys.stderr)
        return 2
    try:
        cams = build.resolve_cameras(project)
    except build.BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not cams:
        print("error: [camera] section is required", file=sys.stderr)
        return 2
    cam0 = cams[0]
    cfgs = build.camera_cfgs(project)
    c0 = cfgs[0] if cfgs else {}
    fr_cfg = c0.get("frame") or {}
    frame = None
    if "borrow" not in c0 or fr_cfg:                 # synth field, or a borrow with an explicit frame
        try:
            frame = guide.frame_floor(cam0, back_canvas_y=float(fr_cfg.get("back", 205)),
                                      front_canvas_y=float(fr_cfg.get("front", 432)))
        except ValueError as e:
            print(f"note: floor layers skipped ({e})", file=sys.stderr)
    scene_cfg = None                                 # the two-file split: <field>.scene.toml sibling
    if args.field.endswith(".field.toml"):
        spath = args.field[: -len(".field.toml")] + ".scene.toml"
        if os.path.isfile(spath):
            import tomllib
            with open(spath, "rb") as fh:
                scene_cfg = tomllib.load(fh)
    items = paint.normalize_content(project.raw, scene_cfg)
    walkmesh = None                                  # the field's REAL floor outline (forks / modeled)
    try:
        from .scene import bgi
        wm_cfg = project.raw.get("walkmesh", {}) or {}
        ref = wm_cfg.get("bgi") or wm_cfg.get("reference")   # a shipped/borrowed .bgi (forks)
        wm_bytes = project.path(ref).read_bytes() if ref else build.resolve_walkmesh(project, cam0)
        wmesh = bgi.BgiWalkmesh.from_bytes(wm_bytes)
        verts, tris = wmesh.world_verts(), [tuple(t.vtx) for t in wmesh.tris]
        if verts and tris:
            walkmesh = (verts, tris)
    except Exception:                                # no/odd walkmesh (e.g. BG-borrow only) -> skip the layer
        walkmesh = None
    out_dir = args.out or os.path.dirname(os.path.abspath(args.field)) or "."
    # a fork ships a composited background.png next to the field -> use it as the base layer so the
    # guides sit on the real art (not black). From-scratch fields have no background.png -> stays None.
    base_image = "background.png" if os.path.isfile(os.path.join(out_dir, "background.png")) else None
    files = paint.render_full_template(cam0, frame, items, out_dir, basename=args.basename,
                                       walkmesh=walkmesh, base_image=base_image)
    ntypes = len({it["type"] for it in items})
    print(f"paint template: {len(files) - 3} layer PNGs + legend + manifest + Photoshop importer -> {out_dir}")
    print(f"  {len(items)} content markers across {ntypes} types; in Photoshop run "
          f"{args.basename}.import.jsx (File > Scripts > Browse...) to load all layers, "
          f"{args.basename}.legend.json for names/heights")
    if len(cams) > 1:
        print(f"  note: field has {len(cams)} cameras; projected camera 0 only "
              "(per-camera fan-out is a follow-up)", file=sys.stderr)
    return 0


def _cmd_lint(args: argparse.Namespace) -> int:
    """Check a field.toml WITHOUT building -- ONE pass over every offline validator: schema errors
    (validate), unknown/typo'd keys the build would silently ignore (lint_unknown_keys), story/flag
    logic + dialogue overflow + dup names (lint_logic), reserved flag-band use (lint_flag_bands),
    walkmesh geometry + content placement + layer art + cutscene movement (verify_walkmesh), and
    camera pitch range. Warnings are grouped by [section]. Exits 1 if anything is reported, so it's
    scriptable. Merges a sibling scene.toml first."""
    from .build import FieldProject, lint_all
    try:
        proj = FieldProject.load(args.field)
    except (OSError, ValueError) as e:
        print(f"failed to load: {e}", file=sys.stderr)
        return 2
    # a campaign or journey manifest is not a field: lint_all crashed on it ("'list' object has no attribute
    # 'get'" -- its [[field]] is a list of members). Send it to the verb that reads it.
    if "campaign" in proj.raw and isinstance(proj.raw.get("field"), list):
        print(f"{args.field} is a campaign manifest -- check it with `ff9mapkit lint-campaign {args.field}`",
              file=sys.stderr)
        return 2
    if "journey" in proj.raw or "journeys" in proj.raw:
        print(f"{args.field} is a hub's file -- check it with `ff9mapkit lint-journey {args.field}`",
              file=sys.stderr)
        return 2
    rep = lint_all(proj)
    print(f"lint: {args.field}  [{rep.source}]")
    for p in rep.errors:
        print(f"  ERROR  {p}")
    for tag, items in rep.tagged:
        for w in items:
            print(f"  warn  [{tag}] {w}")
    if rep.ok:
        print("  OK -- no problems.")
        return 0
    # A line the lint itself marks "(advisory)" reports, it does not object: an untouched `ff9mapkit new`
    # scaffold printed only `entry_settle = "auto" resolves to 45 frames (advisory)` and exited 1, so a
    # script read a fresh room as failing.
    if not rep.errors and all(str(w).rstrip().endswith("(advisory)") for w in rep.warnings):
        print(f"  OK -- {len(rep.warnings)} advisory note(s), no problems.")
        return 0
    print(f"  {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)")
    return 1


def _cmd_new(args: argparse.Namespace) -> int:
    from .pack import new_project, suggest_base
    # `new C:/rooms/arch` (or `new rooms/arch`) means "a room named arch in that folder". Passed through whole,
    # the path became the field NAME: the toml landed beside the folder and [field] name read FBG_N11_C:/...
    from pathlib import Path
    np = Path(args.name)
    if np.name != args.name:
        args.dest = str(np.parent if np.is_absolute() else Path(args.dest) / np.parent)
        args.name = np.name
    try:
        proj = new_project(args.name, args.dest, field_id=args.id, area=args.area, pitch=args.pitch)
    except ValueError as e:      # an unframeable camera -- new_project refuses rather than guess a quad
        print(str(e), file=sys.stderr)
        return 2
    fid = args.id if args.id is not None else suggest_base(args.name)
    print(f"scaffolded {proj}  (suggested field id {fid}, area {args.area})")
    print(f"  edit {proj}/{args.name.lower()}.field.toml, add art, then: ff9mapkit build "
          f"{proj}/{args.name.lower()}.field.toml")
    return 0


def _cmd_gen_hub(args: argparse.Namespace) -> int:
    """Generate a World-Hub field.toml from a journeys.toml registry. Pure codegen (no game install): it
    emits a BG-borrow hub field whose narrator menu warps to each journey's entry. Build/deploy the emitted
    field.toml like any field. With --extract-camera the borrowed camera is cached for you (no manual step)."""
    from . import hub
    if args.extract_camera and not _has_unitypy():
        print("--extract-camera needs UnityPy (pip install UnityPy) + your FF9 install.", file=sys.stderr)
        return 2
    try:
        info = hub.generate(args.journeys, out_path=args.out, extract_camera=args.extract_camera,
                            game=args.game, force=args.force)
    except (OSError, ValueError, ConfigError) as e:    # HubError (a ValueError) + unreadable/parse/install errors
        print(str(e), file=sys.stderr)
        return 2
    spec = info["spec"]
    print(f"generated hub '{spec.name}' (id {spec.id}, {info['journeys']} stor{'y' if info['journeys'] == 1 else 'ies'}) -> {info['path']}")
    for line in hub.menu_lines(spec):
        print(line)
    for w in info.get("warnings", []):
        print(f"warning: {w}", file=sys.stderr)
    ex = info.get("extracted")
    if ex:
        verb = "reused cached" if ex.get("cached") else "extracted"
        print(f"camera: {verb} field {spec.borrow_field} -> {ex['camera']}")
        print(f"Next: `ff9mapkit build {info['path']}` (or `ff9mapkit deploy {info['path']} --id N --apply`) -- "
              "the camera is wired up.")
    else:
        print(f"Next: extract the borrowed camera ({spec.camera}) -- e.g. "
              f"`ff9mapkit extract-field <id>` or `gen-hub --extract-camera` -- then "
              f"`ff9mapkit build {info['path']}` (or tools/deploy_field.py).")
    return 0


def _cmd_lint_journey(args: argparse.Namespace) -> int:
    """Validate a multi-campaign journeys.toml offline: campaigns exist + parse, the GLOBAL id-disjointness
    guarantee (every campaign of every journey + bare entries share one EventDB namespace), flag windows fit,
    links resolve to real members + boundaries, entries valid, seeds in range, and what the build would refuse in each
    room. Needs no game install; one that is found tells which fields are deployed already."""
    from . import health, journey, journeyconvert
    try:
        manifest = journey.load_journeys(args.journeys)
        errors, warnings = journey.lint_manifest(manifest, rooms=True, game=health.find_game(args.game)[0])
    except (journey.JourneyError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if getattr(args, "graph", False):
        print(journey.render_journey_plan(manifest))
    for w in warnings:
        print("warning: " + w, file=sys.stderr)
    for e in errors:
        print("error: " + e, file=sys.stderr)
    n = len(manifest.journeys)
    if errors:
        print(f"hub '{manifest.path.name}': FAILED -- {len(errors)} error(s), {len(warnings)} warning(s)",
              file=sys.stderr)
        return 2
    print(f"hub '{manifest.path.name}' OK -- {n} stor{'y' if n == 1 else 'ies'}, {len(warnings)} warning(s)")
    if journeyconvert.worth(manifest) == "home":
        print(f"Its rows say how a story starts, so the hub starts each from the beginning at every pick. `ff9mapkit "
              f"convert-journey {args.journeys}` shows how to move that onto a card in the campaign ([journey]): then the hub "
              f"remembers where the player was.")
    return 0


def _cmd_assemble_journey(args: argparse.Namespace) -> int:
    """Assemble a multi-campaign journeys.toml: lint it (the namespace guarantee), then emit the World-Hub
    field.toml resolving BOTH bare single-field and multi-campaign journeys (gen-hub handles only the bare
    form). Pure offline codegen -- build/deploy the emitted hub like any field; the per-campaign deploy +
    cross-campaign link wiring is the in-game step (tools/deploy_campaign.py per member, then the hub)."""
    from . import hub, journey
    try:
        manifest = journey.load_journeys(args.journeys)
        if getattr(args, "graph", False) or args.dry_run:
            errors, warnings = journey.lint_manifest(manifest)
            for w in warnings:
                print("warning: " + w, file=sys.stderr)
            if errors:
                for e in errors:
                    print("error: " + e, file=sys.stderr)
                return 2
            print(journey.render_journey_plan(manifest))
            if args.dry_run:
                print("DRY-RUN -- no hub field.toml written. Drop --dry-run to emit it.")
                return 0
        if getattr(args, "extract_camera", False) and not _has_unitypy():
            print("--extract-camera needs UnityPy (pip install UnityPy) + your FF9 install.", file=sys.stderr)
            return 2
        info = journey.generate_hub(manifest.path, out_path=args.out,
                                    extract_camera=getattr(args, "extract_camera", False),
                                    game=getattr(args, "game", None), force=getattr(args, "force", False))
    except (journey.JourneyError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    spec = info["spec"]
    if manifest.hub_room is None:
        print(f"assembled hub '{spec.name}' (id {spec.id}, {len(spec.journeys)} stor{'y' if len(spec.journeys) == 1 else 'ies'}) -> {info['path']}")
    elif manifest.hub_campaign:
        print(f"the hub is your own campaign {manifest.hub_campaign!r}, and the stories lead back to its room {spec.name} (id "
              f"{spec.id}), so it is not generated. Its stories:")
    else:
        print(f"the hub '{spec.name}' (id {spec.id}) is your own room {info['path']}, so it is not generated. Its stories:")
    for line in hub.menu_lines(spec):
        print(line)
    for w in info.get("warnings", []):
        print("warning: " + w, file=sys.stderr)
    for line in info["said"]:
        print(line)
    ex = info.get("extracted")
    if ex:
        print(f"camera: {'reused cached' if ex.get('cached') else 'extracted'} field {spec.borrow_field} "
              f"-> {ex['camera']}  (the hub [camera] borrow is wired up)")
    elif spec.borrow_field:
        print(f"Next: extract the hub camera -- `ff9mapkit assemble-journey {args.journeys} --extract-camera` "
              f"(or `ff9mapkit extract-field {spec.borrow_field}`) -- then build/deploy the hub.")
    print(("Then build + deploy each campaign, the hub's too " if manifest.hub_campaign else
           f"Then build + deploy the hub (`ff9mapkit deploy {info['path']} --id N --apply`) + each campaign ")
          + f"(`ff9mapkit deploy-campaign <campaign.toml> --no-warp --apply`); or run the whole hub with "
          f"`ff9mapkit deploy-journey {args.journeys} --apply` (or the Build & Deploy tab).")
    return 0


def _cmd_new_hub(args: argparse.Namespace) -> int:
    """A hub for stories of your own, as the app's New Hub makes it: a journeys.toml with a row for each of them, and
    the room that is the hub (:func:`ff9mapkit.journey.new_hub`)."""
    from pathlib import Path
    from . import health, journey, pack
    root = Path(args.dir)

    def seen_from_root(f):
        """A folder as the file writes it. Tab completes it from where the shell is, which may be somewhere else."""
        f, top = Path(f).parent if Path(f).name == "campaign.toml" else Path(f), root.resolve()
        there = root / f if (root / f / "campaign.toml").is_file() else f
        return there.resolve().relative_to(top) if there.resolve().is_relative_to(top) else f

    try:
        folders = iter(journey.story_folders(root, [seen_from_root(f) for story in args.story for f in story]))
        stories = [{"campaigns": [next(folders) for _ in story]} for story in args.story]
        fid = pack.check_custom_id(args.id, "--id") if args.id is not None else \
            journey.free_hub_id(args.name, root, game=health.find_game(args.game)[0])
        new = journey.new_hub(hub_name=args.name, hub_id=fid, borrow_bg=args.borrow_bg, journeys=stories, root=root)
        path = new.write(root)
        manifest = journey.load_journeys(path)
    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"created the hub {manifest.hub['name']} (field {fid}): {path}, and its room {root / new.room}")
    for j in manifest.journeys:
        print(f"  story: {j.name}  ({', '.join(j.campaigns)})")
    rest = [f for f in journey.campaigns_below(root) if f not in manifest.campaigns]
    if rest:
        save = next(iter(journey.home_of(manifest).free_saves), "N")
        print(f"  not in it: {', '.join(rest)}. For a story of its own, add to journeys.toml:  [[journey]]  "
              f"campaigns = [\"{rest[0]}\"]  save = {save}")
    print(f"Next: a [journey] table in its campaign.toml says how a story starts, and a door with to = \"hub\" leads back "
          f"(docs/JOURNEYS.md).\nThen: ff9mapkit lint-journey {path}\n      ff9mapkit deploy-journey {path} --newgame hub --apply")
    return 0


def _cmd_convert_journey(args: argparse.Namespace) -> int:
    """Turn a journeys.toml whose rows say how each story starts into one whose campaigns say it, with the hub as a room.
    DRY-RUN unless ``--apply``: this rewrites the author's own files."""
    from . import journeyconvert
    try:
        conv = journeyconvert.more_rooms(args.journeys) if args.more_rooms else \
            journeyconvert.plan(args.journeys, room=args.room, keep_hub=args.keep_hub, keep_rows=args.keep_rows)
        print(journeyconvert.report(conv))
        if args.diff:
            print(journeyconvert.diff(conv))
        if conv.errors:
            print("\nNothing was written.", file=sys.stderr)
            return 2
        if not conv.edits:
            return 0
        if not args.apply:
            print("\nDRY RUN -- nothing was written. Re-run with --apply to change the files (--diff shows every line).")
            return 0
        written, kept = journeyconvert.apply(conv)
    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"\nwrote {len(written)} file(s)." + (f" What they said before is beside them, in {kept[0].name} and the like."
                                              if kept else ""))
    return 0


def _cmd_write_numbers(args: argparse.Namespace) -> int:
    """Write the numbers that a player's save knows a mod by into its files, or give a campaign other story flags.
    DRY-RUN unless ``--apply``: this rewrites the author's own files."""
    from pathlib import Path
    from . import savenumbers, stamp, tomltext
    from .deploy import in_the_game
    try:
        there = None if args.source is None else in_the_game() if args.source == "game" else stamp.copies(args.source)
        change = savenumbers.new_flags(args.path) if args.new_flags else savenumbers.write(args.path, there)
        print(savenumbers.report(change, new=args.new_flags, where=there.where if there else ""))
        if there is None and not args.new_flags and (unlike := savenumbers.unlike(args.path, in_the_game())):
            print(f"\nWARNING: {unlike} `--from game` writes those down instead.")
        if args.diff and change.edits:
            print(tomltext.changed_lines(change.edits, args.path if Path(args.path).is_dir() else Path(args.path).parent))
        if not change.edits:
            return 0
        if not args.apply:
            print("\nDRY RUN -- nothing was written. Re-run with --apply to change the files (--diff shows every line).")
            return 0
        change.apply()
    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"\nwrote {len(change.edits)} file(s).")
    return 0


def _cmd_reference_arcs(args: argparse.Namespace) -> int:
    """The FF9 reference-arc scaffold -- the north-star planning + fork-and-test harness. List the curated
    arc->seed table, print the fork PLAYBOOK, or EMIT a hub with one story that goes through the arcs + the
    `import-chain` commands to fork each one. Pure offline (no game install). It is NOT
    a one-click rebuild of FF9 -- it's a PLAN you execute arc-by-arc (docs/FORK_FIDELITY.md)."""
    from pathlib import Path
    from . import pack, refarc
    if args.reconcile:                              # an older scaffold -- operates on a journeys.toml, NOT an arc table
        jp = Path(args.reconcile)
        if not jp.is_file():
            print(f"{jp}: no such file", file=sys.stderr)
            return 2
        new_text, notes = refarc.reconcile_arc_journey(jp.read_text(encoding="utf-8"), jp.parent)
        for n in notes:
            print(f"  [{n.level}] {n.text}")
        if new_text == jp.read_text(encoding="utf-8"):
            print("nothing was changed.")
            return 0
        jp.write_text(new_text, encoding="utf-8", newline="\n")
        print(f"wrote {jp}  (entry + links filled from the forked campaigns). Re-lint with `lint-journey`.")
        return 0
    if args.regen:                                  # REGENERATE the region PICKER's all-zones catalog
        if args.pattern and not args.out:           # a filtered regen must NOT clobber the shipped full catalog
            print("--pattern needs --out (a filtered catalog is a subset -- it would overwrite the shipped "
                  "all-zones catalog). Add --out <path>, or drop --pattern to refresh the full catalog.",
                  file=sys.stderr)
            return 2
        try:
            p, n = refarc.regenerate_region_catalog(out=args.out, pattern=args.pattern,
                       split_visits=not args.no_split_visits, gap=args.gap)
        except refarc.RefArcError as e:
            print(str(e), file=sys.stderr)
            return 2
        print(f"wrote {n} regions -> {p}")
        print("The region picker ('Browse FF9 regions' / 'Add region to arc') now reads this accurate, "
              "all-zones catalog (each zone -> its real entry seed).")
        return 0
    try:
        aset = refarc.load_reference_arcs(args.table)
    except (refarc.RefArcError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if args.emit:
        out = Path(args.emit)
        out.mkdir(parents=True, exist_ok=True)
        jpath = out / "journeys.toml"
        if jpath.exists() and not args.force:
            print(f"{jpath} already exists (use --force to overwrite)", file=sys.stderr)
            return 2
        try:
            hub_id = refarc.hub_id_for(aset, args.hub_name, id_base=args.id_base) if args.hub_id is None else \
                pack.check_custom_id(args.hub_id, "--hub-id")
            new = refarc.arc_hub(aset, hub_name=args.hub_name, hub_id=hub_id, borrow_bg=args.borrow_bg, id_base=args.id_base)
            painted = (out / new.room).exists()
            new.write(out, again=args.force)
        except (OSError, ValueError) as e:
            print(str(e), file=sys.stderr)
            return 2
        print(f"wrote {jpath}  ({len(aset.arcs)} arcs), and {'kept' if painted else 'made'} the hub's room {out / new.room}"
              + ("" if painted else f" (field {hub_id})"))
        print("Next: fork each arc (the import-chain playbook is in the file header), then deploy (Build & Deploy -> this "
              f"file, or `ff9mapkit deploy-journey {jpath.as_posix()} --apply`). The story starts in the first one, as the "
              "card in its campaign.toml says, and the game's own warps connect them at the deploy.")
        return 0
    if args.playbook:
        for i, (_arc, cmd) in enumerate(refarc.fork_playbook(aset, id_base=args.id_base), 1):
            print(f"{i:>2}. {cmd}")
        return 0
    print(f"{aset.title}  ({len(aset.arcs)} arcs, in story order):")
    for arc in aset.arcs:
        print(f"  {arc.key:<14} seed {arc.seed:<5} {arc.name}")
    print("\n--emit <dir> to scaffold a hub with these as one story; --playbook for just the fork commands.")
    return 0


def _cmd_extract_field(args: argparse.Namespace) -> int:
    """Cache real FF9 fields' camera + walkmesh in the gitignored workspace cache, for reuse by BG-borrow
    tomls / `gen-hub --extract-camera`. Needs the install + UnityPy."""
    if not _has_unitypy():
        print("extract-field needs UnityPy (pip install UnityPy) + your FF9 install.", file=sys.stderr)
        return 2
    from . import extract
    rc = 0
    for fid in args.ids:
        try:
            res = extract.cache_field(fid, game=args.game, force=args.force)
        except (OSError, ValueError, ConfigError) as e:
            print(f"field {fid}: {e}", file=sys.stderr)
            rc = 1
            continue
        print(f"field {fid}: {'already cached' if res.get('cached') else 'extracted'} -> {res['camera']}")
    return rc


def _cmd_export_art(args: argparse.Namespace) -> int:
    """Assemble per-overlay background PNGs OFFLINE -- our own `[Export] Field=1`, no in-game hang.
    Targets: one field, a campaign.toml (every member's donor field), or --all."""
    if not _has_unitypy():
        print("export-art needs UnityPy (pip install UnityPy) + your FF9 install.", file=sys.stderr)
        return 2
    from . import extract
    _safe_console()
    write_atlas = not args.no_atlas
    comp = args.composite

    def progress(k, total, folder, summ, err):
        if err:
            print(f"  [{k}/{total}] {folder}: SKIP ({err})", file=sys.stderr)
        elif comp:
            print(f"  [{k}/{total}] {folder}: {summ['size'][0]}x{summ['size'][1]}")
        else:
            tag = "" if summ["atlas"] else " (no atlas)"
            print(f"  [{k}/{total}] {folder}: {summ['overlays']} overlays{tag}")

    try:
        if args.all:
            res = extract.export_all_art(args.out, game=args.game, pattern=args.pattern,
                                         write_atlas=write_atlas, composite=comp, on_field=progress)
        elif args.target and str(args.target).lower().endswith(".toml"):
            res = extract.export_campaign_art(args.target, args.out, game=args.game,
                                              write_atlas=write_atlas, composite=comp, on_field=progress)
        elif args.target:
            if comp:
                summ = extract.export_field_composite(args.target, args.out, game=args.game)
                print(f"{summ['folder']}: {summ['size'][0]}x{summ['size'][1]} background -> {summ['path']}")
            else:
                summ = extract.export_field_art(args.target, args.out, game=args.game, write_atlas=write_atlas)
                atxt = " + atlas.png" if summ["atlas"] else ""
                print(f"{summ['folder']}: {summ['overlays']} overlays ({summ['source']}){atxt} -> {summ['dir']}")
            return 0
        else:
            print("export-art: give a field, a campaign.toml, or --all", file=sys.stderr)
            return 2
    except (FileNotFoundError, ValueError, RuntimeError, ConfigError) as e:
        print(str(e), file=sys.stderr)
        return 2
    where = args.out or "<install>/StreamingAssets/FieldMaps"
    unit = "background PNG(s)" if comp else "overlays"
    print(f"\nexported {res['fields']}/{res['total']} field(s), {res['units']} {unit} -> {where}")
    if res["failed"]:
        print(f"  {len(res['failed'])} field(s) skipped (no readable art):", file=sys.stderr)
        for tok, err in res["failed"][:10]:
            print(f"    {tok}: {err}", file=sys.stderr)
    return 0 if res["fields"] else 1


def _cmd_repaint_native(args: argparse.Namespace) -> int:
    """SPATIAL<->ATLAS repaint round-trip for a NATIVE fork: unpack the tile-packed atlas.png into
    per-overlay spatial layers (default), or --pack the (edited) layers back into atlas.png. No game
    needed -- operates on the project's own scene.bgs.bytes + atlas.png (provenance-clean)."""
    from . import extract
    _safe_console()
    try:
        from PIL import Image  # noqa: F401, PLC0415 - the round-trip needs Pillow
    except ImportError:
        print("repaint-native needs Pillow (pip install Pillow).", file=sys.stderr)
        return 2
    try:
        if args.pack:
            res = extract.repack_native_atlas(args.project, args.from_dir, backup=not args.no_backup)
            for note in res["notes"]:
                print(f"  {note}")
            print(f"repacked {res['overlays_repacked']} layer(s), {res['cells_written']} tile(s) changed "
                  f"(TileSize {res['tile_size']}) -> {res['atlas']}")
            print("Next: deploy the project -> the repainted background shows in-game."
                  if res["cells_written"] else "No tiles changed (the layers match the atlas) -- nothing to do.")
        else:
            res = extract.export_native_repaint(args.project, args.out)
            print(f"unpacked {res['overlays']} layer(s) (TileSize {res['tile_size']}, atlas "
                  f"{res['atlas_size'][0]}x{res['atlas_size'][1]}) -> {res['dir']}")
            print(f"Next: repaint any Overlay*.png, then: ff9mapkit repaint-native {args.project} --pack")
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


def _cmd_import_all(args: argparse.Namespace) -> int:
    """Bulk-import a foldered, Blender-ready archive of fields -- whole game (--all), a zone (--pattern),
    or a campaign.toml. Lightweight model-against projects by default; --editable for repaintable scenes."""
    if not _has_unitypy():
        print("import-all needs UnityPy (pip install UnityPy) + your FF9 install.", file=sys.stderr)
        return 2
    from . import extract
    _safe_console()

    def progress(k, total, label, dest, err):
        if err:
            print(f"  [{k}/{total}] {label}: SKIP ({err})", file=sys.stderr)
        else:
            print(f"  [{k}/{total}] {label} -> {dest}")

    try:
        if args.target and str(args.target).lower().endswith(".toml"):
            res = extract.import_campaign_fields(args.target, args.out, game=args.game,
                                                 editable=args.editable, on_field=progress)
        elif args.all or args.pattern:
            res = extract.import_all(args.out, game=args.game, pattern=args.pattern,
                                     editable=args.editable, on_field=progress)
        else:
            print("import-all: give a campaign.toml, or --all (optionally --pattern <zone>)", file=sys.stderr)
            return 2
    except (FileNotFoundError, ValueError, RuntimeError, ConfigError) as e:
        print(str(e), file=sys.stderr)
        return 2
    mode = "editable" if args.editable else "lightweight"
    print(f"\nimported {res['fields']}/{res['total']} field(s) [{mode}] -> {args.out}")
    if res["failed"]:
        print(f"  {len(res['failed'])} field(s) skipped (no readable scene/art):", file=sys.stderr)
        for lbl, err in res["failed"][:10]:
            print(f"    {lbl}: {err}", file=sys.stderr)
    return 0 if res["fields"] else 1


def _cmd_pack(args: argparse.Namespace) -> int:
    from pathlib import Path
    from .deploystack import tile_size_share_note
    from .pack import numbers_moved, pack_for, pack_mod, unfinished_mod_warnings
    name = (getattr(args, "name", None) or "").strip() or None
    out = args.out or ((name or Path(args.mod_root).resolve().name) + ".zip")
    moved = "" if args.reflow_flags else numbers_moved(args.mod_root, out, name=name)
    if moved:
        print(f"error: no zip was made: {moved}", file=sys.stderr)
        return 2
    try:
        warns = unfinished_mod_warnings(args.mod_root) if Path(args.mod_root).is_dir() else []
        if args.moguri:
            made = pack_for(args.mod_root, out, args.moguri, name=name)
        else:
            made = [(pack_mod(args.mod_root, out, name=name), "")]
            warns += tile_size_share_note(args.mod_root)
    except FileNotFoundError as e:
        print(f"mod folder not found: {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    who = {"with": "  for players WITH Moguri Mod", "without": "  for players WITHOUT Moguri Mod",
           "everyone": "  for everyone: no room in it depends on Moguri Mod"}
    for z, audience in made:
        print(f"packed {args.mod_root} -> {z}{who.get(audience, '')}")
    for w in warns:
        print("  warning: " + w, file=sys.stderr)
    return 0


def _free_fork_id(game=None) -> int:
    """The id a fork gets when ``import`` is given no ``--id``: the lowest from 4100 that no mod folder in the
    install registers and that is not the shared test slot 4003 -- the same rule as the Workspace's Import tab.
    It used to be a flat 4003, so a fork deployed at its own id landed on the test slot, and two forks made
    without ``--id`` shared one id. No resolvable install -> nothing counts as taken (4100)."""
    from . import config, deploystack, pack
    try:
        root = config.find_game_path(game)
    except Exception:                      # noqa: BLE001 -- an unknown install must not fail the import
        root = None
    taken = deploystack.registered_field_ids(root) if root else set()
    return pack.suggest_free_field_id(taken)


def _cmd_import(args: argparse.Namespace) -> int:
    from pathlib import Path
    from . import extract
    try:
        # A NAME token resolving to a SHARED FBG folder (~142 fields are the same room at another story
        # beat) picks ONE sibling silently -- warn up front (an `import <id>` pick is exact, no warning).
        _tok = str(args.field).strip()
        if not (_tok.isdigit() and int(_tok) in extract.ID_TO_FBG):
            try:
                _shared_folder, _ = extract.resolve_field(args.field, args.game)
                extract.warn_shared_fbg(_shared_folder)
                # ...and then import THAT field by its id, so every later step (the verbatim .eb per language,
                # the dialogue read) picks the same one. Left as a name, the verbatim path re-resolved it, hit
                # the ambiguity half-way, and refused after writing the .eb files -- with no field.toml.
                _rec = extract.FBG_TO_EVT.get(str(_shared_folder).strip().lower())
                if _rec and len(extract.fbg_siblings(_shared_folder)) > 1:
                    print(f"importing field {_rec[0]} (the one the name resolves to)", file=sys.stderr)
                    args.field = str(_rec[0])
            except (RuntimeError, FileNotFoundError, ValueError, OSError):
                pass           # unresolvable here -> the normal dispatch below surfaces the real error
        gpf = getattr(args, "graft_player_funcs", False)
        ct = getattr(args, "carry_text", False)
        sm = getattr(args, "save_moogle", False)
        if ct or sm:
            gpf = True             # text carry / save-moogle ride on the graft (the carried objects/funcs must exist)
        # #4 (FORK_FIDELITY.md): BG-borrow black-screens area<10 -- the engine builds 'FBG_N<area>' and reads
        # exactly 2 chars, so single-digit areas never resolve. The native path ships its own art at a remapped
        # area>=10 (seam-free + lit), so auto-route the default (borrow) path to native there -- this unblocks
        # forking the early-game fields (Alexandria area1, Cargo Ship area0) with a plain `import`.
        if getattr(args, "neutralize_gestures", False) and not getattr(args, "swap_player", None):
            print("--neutralize-gestures requires --swap-player (it rewrites the swapped rig's gestures)",
                  file=sys.stderr)
            return 2
        if getattr(args, "swap_player", None):
            from . import playerswap as _ps
            _ps.resolve_char(args.swap_player)   # fail fast on an unknown character (ValueError -> caught below)
            args.verbatim = True                 # the swap patches the donor's player entry -> needs the verbatim .eb
        if args.verbatim:
            args.native = True            # --verbatim ships the native scene + the donor's WHOLE .eb
        if getattr(args, "close_exits", False) and args.verbatim:
            print("--close-exits can't close a VERBATIM fork's exits: they are the donor's own script, not "
                  "[[gateway]] blocks. Use --editable or --native.", file=sys.stderr)
            return 2
        if args.id is None:                # the Import tab's rule (importdoc._fork_id): a free id, not 4003
            args.id = _free_fork_id(args.game)
            print(f"field id: {args.id} (the next free id; pass --id to choose)")
        auto_native_area = None
        if not args.native and not args.editable:
            try:
                _folder, _ = extract.resolve_field(args.field, args.game)
                _area, _ = extract.parse_fbg_folder(_folder)
                if _area < extract.MIN_CUSTOM_AREA:
                    args.native = True
                    auto_native_area = _area
            except (RuntimeError, FileNotFoundError, ValueError):
                pass               # can't resolve area offline -> let the normal dispatch surface any error
        # A fork CARRIES its donor's dialogue, so it must sit on the DONOR's own text block -- exactly what
        # campaign.py's chain-fork path already does. Without this every `ff9mapkit import` emitted the shared
        # literal 1073 (Black Mage Village) and wrote the donor's text over that location's. Keeping the
        # donor's block is required, not merely tidy: voice-acting clips resolve off the same mesID and
        # UniversalTextId's dual-language remap is keyed by a table of real mesIDs.
        _tb = None
        try:
            from ._fieldtext import EVENT_ID_TO_MES as _E2M
            from .dialogue import _resolve_field_id as _rfi      # the SAME resolver extract records the donor with
            _tb = _E2M.get(int(_rfi(args.field)))
        except (RuntimeError, FileNotFoundError, ValueError, TypeError):
            pass                   # donor id unresolvable offline -> the build derives from the field id
        if args.native:
            meta, toml = extract.write_native_project(
                args.field, Path(args.out), name=args.name, field_id=args.id, game=args.game, text_block=_tb,
                graft_player_funcs=gpf, carry_text=ct, graft_savepoint=sm, verbatim=args.verbatim)
        elif args.editable:
            meta, toml = extract.write_editable_project(
                args.field, Path(args.out), name=args.name, field_id=args.id, game=args.game, text_block=_tb,
                graft_player_funcs=gpf, carry_text=ct, graft_savepoint=sm)
        else:
            meta, toml = extract.write_field_project(
                args.field, Path(args.out), name=args.name, field_id=args.id, text_block=_tb,
                game=args.game, want_atlas=args.atlas, graft_player_funcs=gpf, carry_text=ct, graft_savepoint=sm)
        args._swapped_to = None
        args._swap_gestures = 0
        if getattr(args, "swap_player", None):           # productionized Tier-A: walk as a different existing char
            from . import playerswap
            args._swapped_to, _ = playerswap.resolve_char(args.swap_player)
            args._swap_gestures = extract.apply_player_swap(
                toml, args._swapped_to, neutralize=getattr(args, "neutralize_gestures", False)) or 0
        args._closed_exits = 0
        if getattr(args, "close_exits", False):
            _tp = Path(toml)
            _txt, args._closed_exits = extract.close_exits_text(_tp.read_text(encoding="utf-8"))
            _tp.write_text(_txt, encoding="utf-8", newline="\n")
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    cm = meta["camera"]
    print(f"imported {meta['field']}  (area {meta['area']}, mapid {meta['mapid']})")
    if args.native:
        print("  mode   : NATIVE custom scene (atlas.png + .bgs, NO .bgx -- seamless per-tile render, Moguri-style)")
        print(f"  atlas  : {meta.get('atlas_source', '?')}")
        if args.verbatim:
            ic = meta.get("imported_content", {})
            n_exits = len(ic.get("field_exits", []))
            print(f"  logic  : VERBATIM .eb -- ships the field's REAL event script whole ({n_exits} Field() exit(s); "
                  "add a [startup] block to boot a beat). Its own doors, NPCs and text stay in that script, not as blocks; "
                  "new self-contained blocks you add (an [[npc]], say) are layered on top.")
            if ic.get("eb_langs_missing"):
                print(f"  WARN   : no {', '.join(ic['eb_langs_missing'])} event script in the install -- "
                      "those languages will ship the us donor's .eb (its window geometry, text pacing and "
                      "voice ids); every other language ships its own.")
            if ic.get("battle_bgm"):
                print(f"  bgm    : {ic['battle_bgm']} scripted battle(s) carry the donor's real battle theme "
                      "([[battle_bgm]] -> a scene-keyed Music: line; a mint would otherwise lose it)")
        if getattr(args, "_swapped_to", None):
            print(f"  player : SWAPPED -> you walk as {args._swapped_to} (SetModel + movement anims patched; "
                  "party/menu state unchanged)")
            if args._swap_gestures and getattr(args, "neutralize_gestures", False):
                print(f"  gesture: NEUTRALIZED {args._swap_gestures} scripted gesture(s) -> the rig's idle, so "
                      f"{args._swapped_to} STANDS cleanly through the cutscene (it won't emote -- for story "
                      "fidelity use a verbatim fork at the right beat). WaitAnimation timing left intact.")
            elif args._swap_gestures:
                print(f"  WARN   : the player plays {args._swap_gestures} scripted GESTURE(s) (RunAnimation) -- those "
                      f"reference the ORIGINAL rig and will glitch on {args._swapped_to} (only movement clips are "
                      "swapped). Add --neutralize-gestures to stand cleanly, or fork a free-roam field.")
        if auto_native_area is not None:
            print(f"  note   : auto-selected --native (source area {auto_native_area} < 10 black-screens via BG-borrow)")
    elif args.editable:
        nb = meta.get("blend_layers", 0)
        print(f"  mode   : EDITABLE custom scene ({meta['layers']} art layers"
              f"{f', {nb} light/shadow' if nb else ''})")
    else:
        print("  mode   : BG-borrow (reuses the real art as-is)")
    print(f"  camera : pitch {cm['pitch_deg']} fov {cm['fov_deg']} range {cm['range']}"
          f"{'  SCROLLING' if meta['scrolling'] else ''}")
    print(f"  spawn  : {meta['player_start']}   walkmesh x{meta['walkmesh_bounds']['x']} z{meta['walkmesh_bounds']['z']}")
    if getattr(args, "close_exits", False):
        print(f"  exits  : {args._closed_exits} written CLOSED (blocked = true) -- the player is turned back; "
              "re-open one by deleting its line or unticking Closed in the Workspace")
    ic = meta.get("imported_content")
    if ic and not ic.get("verbatim_eb"):          # verbatim mode has no declarative content summary (it's all .eb)
        bits = []
        if ic["gateways"]:
            bits.append(f"{ic['gateways']} gateway(s)")
        if ic["encounter"]:
            bits.append("encounter")
        if ic["music"] is not None:
            bits.append(f"BGM song {ic['music']}")
        if ic["control_direction"] is not None:
            bits.append(f"movement dir {ic['control_direction']}")
        if ic.get("ladders"):
            bits.append(f"{ic['ladders']} ladder(s)")
        if ic.get("jumps"):
            bits.append(f"{ic['jumps']} jump(s)")
        if ic.get("objects"):
            bits.append(f"{ic['objects']} object(s) carried")
        if ic.get("player_funcs"):
            bits.append(f"{ic['player_funcs']} player-func(s) grafted (interactions)")
        if ic.get("carry_text"):
            bits.append(f"{ic['carry_text']} dialogue line(s) carried verbatim")
        if ic.get("save_moogle"):
            bits.append("a faithful SAVE MOOGLE (pops out of the barrel + saves)")
        if ic.get("gateway_carry"):
            bits.append(f"{ic['gateway_carry']} story-gated door(s) carried verbatim")
        print(f"  content: {', '.join(bits) if bits else 'none found in the source script'}"
              + ("   (gateways point at REAL fields -- retarget them)" if ic["gateways"] else ""))
        if ic.get("spawn_flash_fixed"):
            print("  note   : the save Moogle's spawn pose was normalised to its rest pose (no load flash on a fork)")
        if ic.get("spawn_flash"):
            print(f"  warning: {ic['spawn_flash']} carried object(s) spawn at a different pose than they rest -- they "
                  "may visibly snap to rest on a fork (the source field's entrance fade hides it). (docs/SAVEPOINT.md)")
        if ic.get("story_branch"):
            print(f"  warning: {ic['story_branch']} STORY-BRANCH door(s): one doorway, several exits, picked by a "
                  "condition this import\n           does not carry. Each is one [[gateway]] to one of them; the "
                  "commented `later` under it turns the\n           door to another once a story flag is set. "
                  "(FORK_FIDELITY.md #2)")
        if ic.get("gateway_gated_seam"):
            print(f"  warning: {ic['gateway_gated_seam']} story-gated door(s) reference sibling/cutscene logic and "
                  "couldn't be carried --\n           left as ungated seams (the gate is dropped); those refs ARE the "
                  "field's own event logic,\n           so use --verbatim for them. (Player-call doors DO carry with "
                  "--graft-player-funcs.) (FORK_FIDELITY.md #2b)")
    if args.dialogue:
        from . import dialogue as DLG
        try:
            lines = DLG.read_field_dialogue(args.field, lang="us", game=args.game)
            n = sum(1 for ln in DLG.present(lines) if ln.source == "npc" and ln.text)
            if n:
                with open(toml, "a", encoding="utf-8") as fh:
                    fh.write("\n" + DLG.npc_stub_toml(lines, field_ref=args.field))
                print(f"  dialogue: appended {n} editable [[npc]] stub(s) (commented) -- uncomment + re-author them")
            else:
                print("  dialogue: no NPC dialogue found in this field")
        except (RuntimeError, FileNotFoundError, ValueError) as e:
            print(f"  dialogue: skipped ({e})", file=sys.stderr)
    print(f"  wrote  : {toml}")
    if args.native:
        print(f"Next: add content (retarget imported gateways, add [[npc]]/dialogue), then: ff9mapkit build {toml}")
    elif args.editable:
        print(f"Next: repaint any layer_*.png / reshape walkmesh.obj / add content, then: ff9mapkit build {toml}")
    else:
        print(f"Next: edit it (retarget imported gateways, add [[npc]]/dialogue), then: ff9mapkit build {toml}")
    return 0


def _chain_label_fn(game=None):
    """id -> display name. Prefers reference/field-manifest.tsv (nice names like 'Ice Cavern/Entrance');
    falls back to the FBG mapid (always available, provenance-clean) so it works with no reference dir."""
    from pathlib import Path
    from . import extract
    names: dict = {}
    for cand in (Path(__file__).resolve().parents[2] / "reference" / "field-manifest.tsv",
                 Path.cwd() / "reference" / "field-manifest.tsv"):
        try:
            if cand.is_file():
                for line in cand.read_text(encoding="utf-8", errors="replace").splitlines():
                    cols = line.split("\t")
                    if len(cols) >= 3 and cols[1].strip().isdigit():
                        names.setdefault(int(cols[1]), cols[2].strip())
                break
        except OSError:
            pass

    def label(fid):
        if fid in names:
            return names[fid]
        folder = extract.ID_TO_FBG.get(int(fid))
        return re.sub(r"^fbg_n\d+_", "", folder) if folder else "?"
    return label


def _resolve_chain_seeds(seed: str, game=None):
    """Seed(s) -> field-id list. Accepts a COMMA-SEPARATED list of tokens; each token is a numeric field id
    OR an FBG substring that seeds EVERY matching field (e.g. 'iccv' = the whole Ice Cavern zone). Several
    tokens fork multiple zones as ONE campaign (with --whole-zone -> cross-zone warps auto-retarget in-fork);
    seeds keep token order (so the first stays the campaign entry) and are de-duplicated."""
    from . import extract
    out: list[int] = []
    seen: set = set()
    for tok in seed.split(","):
        s = tok.strip()
        if not s:
            continue
        if s.lstrip("-").isdigit():
            ids = [int(s)]
        else:
            sl = s.lower()
            ids = sorted(fid for fid, folder in extract.ID_TO_FBG.items() if sl in folder)
            if not ids:
                raise FileNotFoundError(f"no field id or FBG folder matches seed token {s!r}")
        for fid in ids:
            if fid not in seen:
                seen.add(fid)
                out.append(fid)
    if not out:
        raise FileNotFoundError(f"no field id or FBG folder matches seed {seed!r}")
    return out


def _deploy_cfg():
    """The worktree's .ff9deploy.toml (mod_folder + campaign_id_base defaults), or {}."""
    import tomllib
    from pathlib import Path
    f = Path(__file__).resolve().parents[2] / ".ff9deploy.toml"
    try:
        return tomllib.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except Exception:
        return {}


def _print_campaign_summary(plan, out_dir, *, verbatim=False):
    n, held = len(plan.members), [m.new_id for m in plan.members]
    ids = f"{min(held)}-{max(held)}" if n else "-"
    sc = sum(1 for e in plan.edges if e["story_conditional"])
    mode = "VERBATIM (whole donor .eb + .mes, real logic)" if verbatim else "declarative"
    print(f"{n} fields forked [{mode}] into {out_dir} (ids {ids}); "
          f"{len(plan.edges)} in-chain gateways retargeted.")
    if sc:
        print(f"  {sc} STORY-COND edge(s) flagged (one door, several exits) -- "
              + ("the donor's own script picks." if verbatim
                 else "`later` on the member's [[gateway]] turns it (see campaign.toml)."))
    if plan.seams:
        kinds = {}
        for s in plan.seams:
            kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
        print("  " + str(len(plan.seams)) + " seam(s): " + ", ".join(f"{v} {k}" for k, v in sorted(kinds.items())))
    degraded = set(getattr(plan, "verbatim_degraded", []) or [])
    if degraded:                                  # verbatim members that lost their .eb (no native atlas)
        print(f"  {len(degraded)} member(s) fell back to DECLARATIVE -- NOT verbatim (no native atlas; "
              f"re-synthesized logic, no real .eb): " + " ".join(sorted(degraded)))
    plain_export = [n for n in plan.needs_export if n not in degraded]
    if plain_export:
        print(f"  {len(plain_export)} member(s) NEED an in-game [Export] before deploy: "
              + " ".join(plain_export))
    swap = getattr(plan, "swap_player", None)
    if swap:                                      # --swap-player: walk as one char across the chain
        gw = getattr(plan, "swap_gesture_warn", {}) or {}
        sk = getattr(plan, "swap_skipped", []) or []
        swapped_n = sum(1 for m in plan.members if m.name not in sk and m.name not in degraded)
        print(f"  PLAYER SWAP: you walk as {swap} across the chain ({swapped_n} verbatim member(s) swapped).")
        if sk:
            print(f"    {len(sk)} member(s) had no swappable player entry -- left as the donor's: " + " ".join(sorted(sk)))
        if gw:
            tot = sum(gw.values())
            if getattr(plan, "neutralized", False):
                print(f"    NEUTRALIZED {tot} scripted gesture(s) across {len(gw)} member(s) -> {swap}'s idle "
                      f"(stands cleanly through the cutscenes): " + " ".join(sorted(gw)))
            else:
                print(f"    WARN: {len(gw)} member(s) play {tot} scripted GESTURE(s) that will glitch on {swap} "
                      f"(cutscene fields; only movement clips are swapped). Add --neutralize-gestures: "
                      + " ".join(sorted(gw)))
    print(f"  wrote: {out_dir}/campaign.toml")
    print(f"Next: ff9mapkit build-all {out_dir}/campaign.toml")


def _cmd_build_all(args: argparse.Namespace) -> int:
    from . import campaign
    try:
        info = campaign.build_campaign(args.campaign, out=args.out, author=args.author or "",
                                       description=args.description or "", allow_artless=args.allow_artless,
                                       allow_reflow=args.reflow_flags, newgame=args.newgame,
                                       game=getattr(args, "game", None))
    except (campaign.CampaignError, FileNotFoundError, ValueError, RuntimeError) as e:
        print(str(e), file=sys.stderr)
        return 2
    plan = info["plan"]
    battles = info["battles"]
    print(f"built campaign '{plan.name}' (mod {plan.mod_folder}, {len(info['dictionary'])} fields"
          + (f" and {len(battles)} battle{'s'[:len(battles) != 1]}" if battles else "") + f") -> {info['out']}")
    if info.get("stamp_diff") is not None:            # what this build changed vs the folder's last one
        print("  " + info["stamp_diff"].render().replace("\n", "\n  "))
    for line in info["dictionary"]:
        print("  " + line)
    for b in battles:
        print("  " + (f"BattleScene {b['id']} {b['name']} {b['bbg']}" if b["id"] is not None else
                      f"battle map {b['bbg']}"))
    for w in info["warnings"]:
        print("  warning: " + w, file=sys.stderr)
    if info.get("newgame"):
        print(f"  New Game entry -> field {info['newgame']['target']} (field 70's opening, shadowed in "
              f"{len(info['newgame']['files'])} languages): a zip of this folder starts New Game in your campaign")
    print(f"Next: ff9mapkit deploy-campaign {args.campaign} --apply  (puts it into your game: it replaces the mod folder "
          f"'{plan.mod_folder}' wholesale and switches it on in the game's mod list)")
    return 0


def _cmd_verify_build(args: argparse.Namespace) -> int:
    """What is this folder, and is it still what the build produced?

    Works on a staged dist AND on a live mod folder -- .ff9build.json ships with the dist through deploy's
    copytree, so an install can answer for itself. Without a target it sweeps the stacked FolderNames, which
    is the question that actually gets asked with 18 worktrees sharing one game install."""
    from pathlib import Path

    from . import linkreceipt, stamp
    targets = []
    if args.target:
        targets = [Path(args.target)]
    else:
        try:
            game = find_game_path(getattr(args, "game", None))
            from .deploystack import parse_folder_names
            ini = game / "Memoria.ini"
            names = parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
            targets = [game / n for n in names if (game / n).is_dir()]
        except Exception as e:                       # noqa: BLE001 -- no install / unreadable ini
            print(f"could not resolve the live folder stack ({type(e).__name__}: {e}) -- pass a directory.",
                  file=sys.stderr)
            return 2
        if not targets:
            print("no stacked mod folders found to verify.", file=sys.stderr)
            return 2
    rc = 0
    for t in targets:
        if not t.is_dir():
            print(f"{t}: not a directory", file=sys.stderr)
            rc = 2
            continue
        rep = stamp.verify(t)
        print(rep.render())
        if not rep.has_stamp:
            rc = max(rc, 1 if args.strict else 0)
        elif rep.has_digest and not rep.clean:
            rc = 2
        # A journey's cross-campaign doors exist only as an edit to the INSTALL -- no dist carries them --
        # so the build stamp cannot see them go. The receipt is the only thing that can.
        links = linkreceipt.check(t)
        if links.has_receipt:
            body = links.render().split("\n", 1)[1]
            print("  " + body.strip().replace("\n", "\n  "))
            if not links.satisfied:
                rc = 2
        print()
    return rc


def _cmd_reid(args: argparse.Namespace) -> int:
    """Move a campaign's field ids. DRY-RUN unless ``--apply``: this rewrites the author's own files, so the
    default shows the whole plan -- including the deploy-side work reid CANNOT do -- and changes nothing."""
    from . import campaign, reid
    reserved, folders = set(args.reserved or ()), []
    if not args.no_live_check:
        try:                                       # the live DictionaryPatch stack is the only truth about
            game = find_game_path(getattr(args, "game", None))   # (--game is SUPPRESS-defaulted)
            own = campaign.load_campaign(args.campaign).mod_folder
            live, folders = reid.live_reserved(game, own_folder=own)
            reserved |= live
        except Exception as e:                     # noqa: BLE001 -- no install, unreadable ini, bad manifest
            print(f"note: could not read live registrations ({type(e).__name__}: {e}) -- the cross-folder "
                  f"collision check did NOT run. Pass --reserved <id> to supply them by hand.",
                  file=sys.stderr)
    try:
        rp = reid.plan_reid(args.campaign, id_base=args.id_base, mapping=args.map,
                            reserved_ids=reserved, skip_lint=args.skip_lint)
    except (reid.ReidError, campaign.CampaignError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if folders:
        print(f"live registrations read from {len(folders)} stacked folder(s): {', '.join(folders)}")
    if args.apply:
        written = reid.apply_reid(rp)
        print(reid.render_report(rp, applied=True))
        print(f"wrote {len(written)} file(s).")
    else:
        print(reid.render_report(rp, applied=False))
        print("\nDRY RUN -- nothing was written. Re-run with --apply to move the ids.")
    return 0


def _cmd_lint_campaign(args: argparse.Namespace) -> int:
    from pathlib import Path
    from . import campaign, health
    try:
        plan = campaign.load_campaign(args.campaign)
        errors, warnings = campaign.lint_campaign(plan, Path(args.campaign).parent, rooms=True,
                                                  game=health.find_game(args.game)[0])
    except (campaign.CampaignError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if getattr(args, "graph", False):
        print(campaign.render_graph(plan))
    for w in warnings:
        print("warning: " + w, file=sys.stderr)
    for e in errors:
        print("error: " + e, file=sys.stderr)
    if errors:
        print(f"campaign '{plan.name}': FAILED -- {len(errors)} error(s), {len(warnings)} warning(s)",
              file=sys.stderr)
        return 2
    doors = sum(len(n.out_edges) for n in campaign.campaign_graph(plan).nodes)
    print(f"campaign '{plan.name}' OK -- {len(plan.members)} members, {doors} connections, "
          f"{len(plan.seams)} seams, {len(warnings)} warning(s)")
    return 0


def _cmd_story(args: argparse.Namespace) -> int:
    """``story lint`` / ``story review``: check a campaign's story.toml, or write its review page
    (docs/STORY_FILES.md)."""
    from pathlib import Path
    from . import campaign, storyfile
    path = storyfile.story_path(args.path)
    if args.action == "review":
        from . import storyreview
        try:
            preface = Path(args.preface).read_text(encoding="utf-8") if args.preface else ""
            out, data = storyreview.write(path, args.out, preface=preface)
        except (storyfile.StoryError, campaign.CampaignError, OSError) as e:
            print(str(e), file=sys.stderr)
            return 2
        errs = sum(1 for p in data["problems"] if p["level"] == "error")
        print(f"wrote {out}: {data['summary']}" + (f" The page lists {len(data['problems'])} problem(s), "
                                                   f"{errs} error(s)." if data["problems"] else ""))
        return 0
    try:
        story, problems = storyfile.check(path)
    except (storyfile.StoryError, campaign.CampaignError) as e:
        print(str(e), file=sys.stderr)
        return 2
    errors = [p for p in problems if p.level == "error"]
    warnings = [p for p in problems if p.level == "warning"]
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    title = story["story"].get("title", path.name)
    counts = (f"{len(story['scene'])} scenes, {len(story['ate'])} ATEs, {len(story['talk'])} talks, "
              f"{sum(1 for _ in storyfile.all_lines(story))} lines")
    if errors:
        print(f"story '{title}': FAILED -- {len(errors)} error(s), {len(warnings)} warning(s)", file=sys.stderr)
        return 2
    print(f"story '{title}' OK -- {counts}, {len(warnings)} warning(s)")
    return 0


def _cmd_new_campaign(args: argparse.Namespace) -> int:
    from pathlib import Path
    from . import campaign, health
    cfg, id_base, mod_folder, why = _deploy_cfg(), args.id_base, args.mod_folder, []
    game, _err = health.find_game(args.game)                 # None = no install: only the folders beside it count
    try:
        if id_base is None:
            id_base, note = campaign.free_id_base(args.name, args.dir, pinned=cfg.get("campaign_id_base"), game=game)
            why.append(note)
        if not mod_folder:
            mod_folder, note = campaign.free_mod_folder(args.name, args.dir, pinned=cfg.get("mod_folder"), game=game)
            why.append(note)
        plan = campaign.new_campaign(args.name, mod_folder, Path(args.dir), id_base=id_base,
                                     flag_base=args.flag_base or FIRST_SAFE_FLAG,
                                     flags_per_field=args.flags_per_field)
    except ValueError as e:                                  # CampaignError, or no free ids left to suggest
        print(str(e), file=sys.stderr)
        return 2
    cpath = Path(args.dir) / "campaign.toml"
    print(f"created empty campaign '{plan.name}' at {cpath} (id_base {plan.id_base}, "
          f"mod_folder {plan.mod_folder}).")
    for note in filter(None, why):
        print(f"  {note}")
    print(f"Next: ff9mapkit add-field {cpath} --name {campaign.suggest_room_name(plan, args.dir)}")
    return 0


def _cmd_floorplan(args: argparse.Namespace) -> int:
    """Compose a floorplan.json into N wired FF9 fields + a buildable campaign.

    The plan file is the single source of truth for the dungeon's content (rooms, doors, names); the
    flags only override its envelope (where to write, which id run, which mod folder) so the GUI can
    hand this verb one json and nothing else.
    """
    from pathlib import Path
    from . import floorplan
    ppath = Path(args.plan)
    out = Path(args.out) if args.out else ppath.parent
    try:
        plan = floorplan.load_plan(ppath)
    except (OSError, ValueError) as e:
        print(f"cannot read {ppath}: {e}", file=sys.stderr)
        return 2
    cfg = _deploy_cfg()
    if args.id_base is not None:
        plan["id_base"] = int(args.id_base)
    plan.setdefault("id_base", int(cfg.get("campaign_id_base", 4000)))
    if args.mod_folder:
        plan["mod_folder"] = args.mod_folder
    plan.setdefault("mod_folder", cfg.get("mod_folder") or "FF9CustomMap")

    # THE ID PRE-FLIGHT. EventDB/SceneData are GLOBAL, so a collision is the classic null-.eb black
    # screen -- and the kit's own collision guard only runs at `deploy --apply`, i.e. after you have
    # already authored N rooms onto colliding ids. An UNREADABLE stack is "unknown", never "clear".
    taken = set()
    if not args.no_preflight:
        try:
            from . import config, deploylog
            game = config.find_game_path(args.game)
            reg, folders = deploylog.registrations(game)
            if folders:
                taken = set(reg)
                print(f"id pre-flight: {len(taken)} id(s) registered across {folders}")
            else:
                print("id pre-flight: could not read the mod-folder stack -- ids are UNCHECKED "
                      "against the live game (an unreadable stack is not evidence that a slot is free)")
        except Exception as e:                      # no install / no ini / an odd layout: say so, carry on
            print(f"id pre-flight skipped ({type(e).__name__}: {e}) -- ids are UNCHECKED against "
                  f"the live game")

    # ★ THIS DUNGEON'S OWN IDS ARE NOT A COLLISION WITH ITSELF. The pre-flight reads the LIVE
    # registrations, which include this dungeon's already-deployed rooms -- so once you deploy and
    # then recompose, your own ids come back as "taken". Before the ids were pinned that silently
    # renumbered the whole run onto the next free block (invalidating every `deploy_field.py --id N`
    # you had written down, every gateway aimed at these rooms, and the New Game wiring); with them
    # pinned it became a hard refusal instead. Both are wrong for the same reason.
    # `deploystack.check_id_collisions` already draws this distinction for its own target folder.
    # The previously-emitted sidecar is the record of which ids are ours, and so is the campaign beside it.
    own = floorplan.own_pinned_ids(out) | floorplan.campaign_ids(out)
    if own & taken:
        print(f"id pre-flight: {len(own & taken)} of those are this dungeon's own already-deployed "
              f"room(s) -- not a collision with itself")
        taken -= own

    try:
        composed, wrote = floorplan.compose_and_emit(plan, out, taken_ids=taken, log=print,
                                                     force=bool(getattr(args, "force", False)))
    except floorplan.ComposeError as e:
        print(f"the floorplan cannot become a legal dungeon ({len(e.problems)} problem(s)):",
              file=sys.stderr)
        for p in e.problems:
            print(f"  - {p}", file=sys.stderr)
        return 2
    for w in composed.warnings:
        print(f"warning: {w}")
    print(f"composed '{composed.name}': {wrote['rooms']} room(s), ids {floorplan.ids_text(wrote['ids'])}, "
          f"entry {composed.entry} -> {wrote['campaign']}")
    print(f"Build it:  ff9mapkit build-all {wrote['campaign']}")
    print(f"Deploy it one room at a time (ADDITIVE -- deploy-campaign --apply would rmtree the whole "
          f"mod folder):")
    for r in composed.rooms:
        rel = Path(r.name) / f"{r.name.lower()}.field.toml"
        print(f"  ff9mapkit deploy {out / rel} --id {r.field_id} --apply")
    print(f"Then in-game: ~ -> Warp to field -> {composed.by_name(composed.entry).field_id} "
          f"(a NEW id needs one relaunch to register).")
    return 0


def _cmd_add_field(args: argparse.Namespace) -> int:
    from pathlib import Path
    from . import campaign
    cpath = Path(args.campaign)
    if args.existing and args.source:
        print("--existing and --source are two different adds: bring in a field you made, or fork a real one.",
              file=sys.stderr)
        return 2
    if not args.existing and not args.name:
        print("--name is required (it names the new member).", file=sys.stderr)
        return 2
    try:
        plan = campaign.load_campaign(cpath)
        if args.existing:
            m = campaign.add_existing_field(plan, cpath.parent, args.existing, name=args.name)
        else:
            m = campaign.add_field(plan, cpath.parent, name=args.name, source=args.source, game=args.game)
    except (campaign.CampaignError, RuntimeError, FileNotFoundError, ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    kind = (f"your field {Path(args.existing).name}, keeping its id" if args.existing
            else f"forked field {args.source}" if args.source else "blank room")
    print(f"added {m.name} (id {m.new_id}, {kind}) -> {m.toml_rel}; campaign now has {len(plan.members)} "
          f"member(s).\nEdit it: ff9mapkit edit {cpath.parent / m.toml_rel}")
    return 0


def _cmd_add_battle(args: argparse.Namespace) -> int:
    """Give a campaign a battle of its own: one that is made already, or a copy of one of the game's to change."""
    from pathlib import Path

    from . import campaign, health
    from . import campaignbattles as _battles
    from .battle.build import validate_battle
    cpath, made = Path(args.campaign), args.fork_scene is not None
    only = [flag for flag, said in (("--name", args.name), ("--map", args.map), ("--ship-as", args.ship_as), ("--id", args.id))
            if said is not None]
    why = ("Say what to add: the battle.toml of a battle that you made, or --fork-scene with one of the game's to copy."
           if (args.battle is not None) == made else
           f"{only[0]} goes with --fork-scene. A battle that you made says it in its battle.toml." if only and not made else
           "--fork-scene also needs --name, for example --name MOTH." if made and not args.name else
           "--files goes with the battle.toml of a battle that you made." if made and args.files else "")
    if why:
        print(why, file=sys.stderr)
        return 2
    if made and not _has_unitypy():
        print("add-battle --fork-scene needs UnityPy (it reads the game's files). Install it:\n"
              "    py -m pip install UnityPy", file=sys.stderr)
        return 2
    try:
        plan, folder = campaign.load_campaign(cpath), cpath.parent
        b = (_battles.make(plan, folder, args.fork_scene, args.name, bbg=args.map, ship_as=args.ship_as, number=args.id,
                           game=health.find_game(args.game)[0]) if made else
             _battles.add(plan, folder, args.battle, files=args.files))
    except (ValueError, OSError) as e:                       # CampaignError; or campaign.toml can't be read
        print(str(e), file=sys.stderr)
        return 2
    print(f"added {b.name}" + (f", battle {b.number}" if b.number is not None else "") + f": {b.path}")
    if made:
        print(f"  It is {b.project.source_scene} of the game. Its map is a copy of {b.project.source_of('')} called "
              f"{b.project.bbg}, so what you change in it leaves the game's own battles alone.")
    if b.number is not None:
        by = _battles.started_by(plan, folder, b.number)
        print(f"  Started by {', '.join(by)}." if by else
              f"  No room starts it yet. Write `scene = {b.number}` under [encounter] in a room's file, or "
              f"{{ battle = {b.number} }} as a step of a scene.")
    for said in (*validate_battle(b.project, files=False), *filter(None, [b.lacking])):
        print(f"  Still to do: {said}")
    print("  It is built, installed and packed with the campaign. The first time, restart the game after the deploy.")
    return 0


def _cmd_fetch_assets(args: argparse.Namespace) -> int:
    """Re-materialize a campaign's gitignored SE-derived member sidecars (camera.bgx / walkmesh.bgi /
    native scene / carried bins) and the files of its own battles (map, pictures, scene/) from the user's OWN
    install. The authored tomls are never touched -- this is how a fresh clone regenerates e.g.
    examples/stolen-ember's buildable state. Given ONE room's field.toml: the camera and the floor of the real
    picture it borrows. Given ONE battle.toml: the files of that battle."""
    from pathlib import Path

    from . import campaign, hubroom
    from . import campaignbattles as _battles
    from .tomlcache import load_toml
    if not _has_unitypy():
        print("fetch-assets needs UnityPy (reads FF9's p0data assetbundles). Install it:\n"
              "    py -m pip install UnityPy", file=sys.stderr)
        return 2
    cpath = Path(args.campaign)
    try:
        if cpath.name.endswith(".field.toml"):
            said = hubroom.provide(cpath, game=args.game, again=args.force)
            print("\n".join(said) or "nothing to fetch: the files of the picture that this room borrows are here, or it "
                                     "borrows none of the game's")
            return 0
        written = {}
        if "battlemap" in load_toml(cpath):
            battles = [_battles.alone(cpath)]
        else:
            plan = campaign.load_campaign(cpath)
            battles = _battles.listed(plan, cpath.parent)
            if args.force or campaign.missing_assets(plan, cpath.parent):
                written = campaign.fetch_assets(plan, cpath.parent, game=args.game, force=args.force)
        fought, left = _battles.fetch(battles, game=args.game, force=args.force)
    except (campaign.CampaignError, RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    for name, files in written.items():
        print(f"{name}: wrote {len(files)} sidecar(s): {', '.join(files) if files else '(all present)'}")
    if written:
        print(f"re-materialized {len(written)} member(s) from your install; the authored tomls were not touched.")
    for name, files in fought.items():
        print(f"battle {name}: made {len(files)} file(s) from your install")
        if any(f.endswith(".fbx") for f in files):
            print("  Its map is the game's own again. If you had changed it, put your files back.")
    for said in left:
        print(said, file=sys.stderr)
    if not (written or fought or left):
        print("nothing to fetch: every file that comes from the game is here (--force makes them all again)")
    return 2 if left else 0


def _cmd_import_chain(args: argparse.Namespace) -> int:
    from pathlib import Path
    from . import chain, eventscan, extract
    if getattr(args, "neutralize_gestures", False) and not getattr(args, "swap_player", None):
        print("--neutralize-gestures requires --swap-player (it rewrites the swapped rig's gestures)",
              file=sys.stderr)
        return 2
    card = {"name": getattr(args, "story_name", None), "scenario": getattr(args, "scenario", None)}
    has_card = any(v is not None for v in card.values())
    if has_card:
        from .journey import SCENARIO_MAX
        if not args.out:
            print("--story-name and --scenario write a card into the new campaign, so they need --out", file=sys.stderr)
            return 2
        if card["scenario"] is not None and not 0 <= card["scenario"] <= SCENARIO_MAX:
            print(f"--scenario {card['scenario']}: a story point is a number from 0 to {SCENARIO_MAX}", file=sys.stderr)
            return 2
    if getattr(args, "swap_player", None):       # validate the char + force verbatim BEFORE the (costly) walk
        from . import playerswap
        try:
            playerswap.resolve_char(args.swap_player)
        except ValueError as e:
            print(str(e), file=sys.stderr)
            return 2
        args.verbatim = True                     # the swap patches each member's donor player entry
    try:
        seeds = _resolve_chain_seeds(args.seed, game=args.game)
        bundle = extract.EventBundle(game=args.game)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2

    restrict_ids = None                           # set by --ids: bound the walk to exactly the cluster
    if getattr(args, "ids", None) and getattr(args, "whole_zone", False):
        print("--ids and --whole-zone are mutually exclusive (--ids forks an explicit cluster; --whole-zone "
              "forks the whole zone)", file=sys.stderr)
        return 2
    if getattr(args, "ids", None):                # fork EXACTLY this id set -> scope to one story-state cluster
        try:
            want = chain.parse_id_ranges(args.ids)
        except ValueError as e:
            print(f"--ids: {e}", file=sys.stderr)
            return 2
        live = extract.build_field_index(args.game, verbose=False)   # folder_lower -> bundle (LIVE-forkable only)
        missing = [fid for fid in want if fid not in extract.ID_TO_FBG]
        if missing:
            print(f"--ids: {len(missing)} id(s) have no background field and were dropped: "
                  f"{chain.format_id_ranges(missing)}", file=sys.stderr)
        not_live = [fid for fid in want if fid in extract.ID_TO_FBG and fid not in seeds
                    and extract.ID_TO_FBG[fid].lower() not in live]   # in the static table but no install bundle
        if not_live:
            print(f"--ids: {len(not_live)} id(s) have no live background bundle in this install and were "
                  f"dropped: {chain.format_id_ranges(not_live)}", file=sys.stderr)
        extra = sorted(fid for fid in want if fid not in seeds
                       and fid in extract.ID_TO_FBG
                       and extract.ID_TO_FBG[fid].lower() in live)    # skip table-only variants with NO live bundle
        seeds = seeds + extra                     # original seed(s) FIRST -> entry_field stays the intended entry
        restrict_ids = set(seeds)                 # bound the BFS to the cluster so a door can't pull in a
        #                                           same-zone sibling visit (the leak finding #1 fix)
        args.max_fields = max(args.max_fields, len(seeds))           # never truncate the cluster we asked for
    elif getattr(args, "whole_zone", False):     # seed EVERY forkable field in the seed's zone(s) -> the whole
        live = extract.build_field_index(args.game, verbose=False)   # folder_lower -> bundle (LIVE-forkable only)
        seed_zones = {chain.zone_label(extract.ID_TO_FBG[s])          # zone forks, not just the door-reachable
                      for s in seeds if s in extract.ID_TO_FBG}       # slice (cutscene-only screens included)
        extra = sorted(fid for fid, folder in extract.ID_TO_FBG.items()
                       if chain.zone_label(folder) in seed_zones and fid not in seeds
                       and folder.lower() in live)                    # skip table-only variants with NO live bundle
        seeds = seeds + extra                     # original seed(s) FIRST -> entry_field stays the intended entry
        args.max_fields = max(args.max_fields, len(seeds))           # never truncate the zone we asked for

    def zone_fn(fid):
        return chain.zone_label(extract.ID_TO_FBG.get(int(fid)))

    def forkable_fn(fid):
        return int(fid) in extract.ID_TO_FBG       # has a real background -> a walkable field we can fork

    def scan_fn(fid):
        eb = bundle.eb_for_id(fid)
        if eb is None:
            return {"found": False}
        warps = eventscan.scan_all_warps(eb)
        edges = [{"to": g["to"], "kind": chain.WALK_IN, "entrance": g["entrance"],
                  "zone": g["zone"], "story_conditional": g["story_conditional"]}
                 for g in warps["walk_in"]]
        edges += [{"to": s["to"], "kind": chain.SCRIPTED, "entrance": s["entrance"],
                   "trigger": s["trigger"]} for s in warps["scripted"]]
        return {"found": True, "edges": edges, "overworld_exits": warps["overworld_exits"],
                "encounter": eventscan.scan_encounter(eb), "music": eventscan.scan_music(eb)}

    zones = [z.strip().lower() for z in args.zones.split(",") if z.strip()] if args.zones else None
    stop_at = [int(x) for x in args.stop_at.split(",") if x.strip()] if args.stop_at else None
    result = chain.walk(seeds, scan_fn, zone_fn, forkable_fn=forkable_fn, max_hops=args.max_hops,
                        zones=zones, stop_at=stop_at, max_fields=args.max_fields,
                        follow_scripted=args.follow_scripted,
                        stop_at_zone_boundary=not args.cross_zones, restrict_ids=restrict_ids)

    def _zone_members(z):                         # all forkable fields in a zone (for the coverage hint)
        return [fid for fid, folder in extract.ID_TO_FBG.items() if chain.zone_label(folder) == z]
    # the coverage hint nudges toward --whole-zone for an under-forked zone; with --ids the partial fork is
    # DELIBERATE (one story-state cluster), so the "you missed 30 fields" nudge would be misleading -> skip it.
    coverage = {} if restrict_ids is not None else chain.zone_coverage(result, _zone_members)

    if args.out:                                  # P2 write mode: fork the chain into campaign/
        from . import campaign
        cfg = _deploy_cfg()
        id_base = args.id_base if args.id_base is not None else int(cfg.get("campaign_id_base", 6000))
        mod_folder = args.mod_folder or cfg.get("mod_folder") or "FF9CustomMap-ow"
        seed_zone = chain.zone_label(extract.ID_TO_FBG.get(seeds[0]))
        cname = args.campaign_name or f"{seed_zone.upper()}_CAMPAIGN"  # --swap-player validated at fn top (fail-fast)
        # STABLE-ID mode: a re-fork reuses the EXISTING <out>/campaign.toml's donor->id+name map so an in-fork
        # SAVE survives (default ON when --out already holds one; --fresh-ids opts out). Same dir only -- the
        # carried member files live under --out, so reuse and re-fork share one tree.
        prior_plan = None
        prior_src = Path(args.out) / "campaign.toml"
        if not getattr(args, "fresh_ids", False) and prior_src.exists():
            try:
                prior_plan = campaign.load_campaign(prior_src)
            except Exception as e:                       # a corrupt/non-manifest toml -> fall back to fresh ids
                print(f"warn: could not read {prior_src} for stable ids ({e}); allocating FRESH ids "
                      f"(re-fork will shift them -- stale in-fork saves)", file=sys.stderr)
        flag_base = args.flag_base or (prior_plan.flag_base if prior_plan else FIRST_SAFE_FLAG)
        flags_per_field = args.flags_per_field or (prior_plan.flags_per_field if prior_plan else campaign.NEW_FLAGS_PER_FIELD)
        if prior_plan is not None:
            # Loud guards: silently reusing the WRONG prior, or changing the flag geometry, corrupts saves.
            if prior_plan.name and prior_plan.name != cname:
                print(f"warn: --out holds campaign '{prior_plan.name}' but this fork is '{cname}' -- reusing its "
                      f"ids for stable allocation. If that's not the same campaign, use --fresh-ids or a clean "
                      f"--out.", file=sys.stderr)
            if (flag_base, flags_per_field) != (prior_plan.flag_base, prior_plan.flags_per_field):
                if prior_plan.numbered:
                    flag_base, flags_per_field = prior_plan.flag_base, prior_plan.flags_per_field
                    print(f"note: each row of {prior_src} says its room's story flags, {flags_per_field} to a block, and "
                          f"keeps them. --flag-base and --flags-per-field are for a new campaign.", file=sys.stderr)
                else:
                    print(f"warn: flag geometry changed (prior flag_base={prior_plan.flag_base}/"
                          f"per_field={prior_plan.flags_per_field} -> now {flag_base}/{flags_per_field}); "
                          f"ids stay stable but EVERY member's story-flag window shifts -- in-fork save flags will "
                          f"desync. Keep them equal to preserve saves.", file=sys.stderr)
        try:
            plan = campaign.write_campaign(result, Path(args.out), id_base=id_base,
                        flag_base=flag_base, flags_per_field=flags_per_field,
                        name=cname, mod_folder=mod_folder, game=args.game, live_seams=args.live_seams,
                        verbatim=args.verbatim, swap_player=getattr(args, "swap_player", None),
                        neutralize_gestures=getattr(args, "neutralize_gestures", False),
                        name_prefix=getattr(args, "name_prefix", "") or "", prior_plan=prior_plan)
            new_card = has_card and campaign.write_card(plan, args.out, **card)
        except (RuntimeError, FileNotFoundError, ValueError) as e:
            print(str(e), file=sys.stderr)
            return 2
        if prior_plan is not None:
            real_priors = sum(1 for m in prior_plan.members if m.real_id)
            print(f"stable-ids: reused {len(plan.reused_ids)} prior id(s) from {prior_src}"
                  + (f", appended {len(plan.appended_ids)} new (>{max([m.new_id for m in prior_plan.rows], default=0)})"
                     if plan.appended_ids else "")
                  + (f", carried {len(plan.carried)} not-re-discovered ({', '.join(plan.carried)})" if plan.carried else "")
                  + " -- in-fork saves survive this re-fork.")
            if real_priors and not plan.reused_ids:      # nothing matched -> almost certainly the wrong manifest
                print(f"  warn: 0 of {real_priors} prior donor(s) were re-discovered -- '{prior_src}' looks like a "
                      f"DIFFERENT campaign. If so, use --fresh-ids or a clean --out (else its ids leak in).",
                      file=sys.stderr)
            for nm in plan.returned:
                print(f"  note: {nm} had been taken out of the campaign. This fork found it again, so it is back.")
            for nm, fid in plan.carried_missing:
                print(f"  warn: prior member {nm} (id {fid}) has no files on disk -- it is out of the campaign. Its "
                      f"[[field]] row stays, so no other member's story flags move: once its dir is restored, take "
                      f"`removed = true` out of the row to have it back.", file=sys.stderr)
        _print_campaign_summary(plan, args.out, verbatim=args.verbatim)
        if has_card:
            print(f"story: {'wrote' if new_card else 'kept'} the [journey] card in {prior_src}"
                  + ("" if new_card else " as it is"))
        cov_lines = chain.render_coverage(coverage)
        if cov_lines:
            print("\nUNDER-FORKED ZONES (the bytes are there -- re-fork with --whole-zone to capture them):")
            print("\n".join(cov_lines))
        return 0

    print(chain.render(result, label_fn=_chain_label_fn(game=args.game), coverage=coverage))
    return 0


def _cmd_battle_import(args: argparse.Namespace) -> int:
    from pathlib import Path
    from .battle import extract as bextract
    try:
        meta, toml = bextract.write_battle_project(
            args.bbg, Path(args.out), name=args.name, scene_id=args.id, game=args.game,
            fork_scene=args.fork_scene, ship_as=args.ship_as)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"imported {meta['bbg']}  ({meta['groups']} groups, {meta['geometries']} meshes, "
          f"{len(meta['textures'])} textures)")
    if meta.get("scene"):
        s = meta["scene"]
        print(f"  forked scene {s['donor']} (id {s['donor_id']}): raw16 {s['raw16']}B + raw17 {s['raw17']}B"
              f" + eb/mes x{s['langs']}  -> MINT (scene_id {args.id})")
        if s.get("mes_note"):
            print(f"warning: {s['mes_note']}", file=sys.stderr)
    print(f"  wrote  : {toml}  (+ {meta['bbg']}.fbx + image#.png"
          f"{' + scene/' if meta.get('scene') else ''})")
    nxt = ("edit %s.fbx in Blender / repaint PNGs, then: ff9mapkit battle-build %s" % (meta['bbg'], toml))
    if meta.get("scene"):
        nxt += ("  then  ff9mapkit battle-deploy %s --trigger-field <field id>  (a deployed field with random "
                "battles, not the scene id; relaunch + walk)" % toml)
    print(f"Next: {nxt}")
    print(f"To install and pack it with the rooms of a campaign: ff9mapkit add-battle <campaign.toml> {toml}")
    return 0


def _cmd_model_export(args: argparse.Namespace) -> int:
    from pathlib import Path
    from .models import export as mexport
    try:
        if args.deploy:
            meta = mexport.deploy_override(args.model, args.deploy, game=args.game)
            print(f"deployed {meta['geo']} (id {meta['geo_id']}) -> {meta['path']}")
            print(f"  euler round-trip max err {meta['euler_max_err']:.1e} (0.0 = exact)")
            _print_model_notes(meta["geo"], minted=False, merge_warnings=meta.get("merge_warnings"))
            print("Next: ~ -> Reload field (or warp to a field that uses this model) and confirm it "
                  "renders + animates IDENTICALLY. Revert by deleting that Models/<type>/<id>/ subfolder.")
            return 0
        meta = mexport.export_model(args.model, Path(args.out), game=args.game, flat=args.flat)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"exported {meta['geo']} (id {meta['geo_id']}, type {meta['type_int']}): "
          f"{meta['meshes']} mesh / {meta['verts']} verts / {meta['bones']} bones / "
          f"{len(meta['textures'])} texture(s)")
    print(f"  euler round-trip max err {meta['euler_max_err']:.1e} (0.0 = exact)")
    print(f"  wrote: {meta['fbx']}")
    print(f"To override this model in-game (no DLL), place it at:  <modfolder>/{meta['engine_path']}")
    _print_model_notes(meta["geo"], minted=False, merge_warnings=meta.get("merge_warnings"))
    return 0


def _print_model_notes(geo, *, minted, merge_warnings=None):
    """Surface the merge warnings + the engine appearance-logic notes (THE RULE: name-keyed engine appearance
    is preserved by an OVERRIDE, bypassed by a MINT; a story-evolved character is several ids) + the overworld
    guidance for a world-form model (a different in-game surface than a field)."""
    from . import catalog as C
    from .models import appearance
    for w in (merge_warnings or []):
        print(f"  WARN: {w}")
    for note in appearance.appearance_notes(geo, minted=minted):
        print(f"  NOTE: {note}")
    m = C.model(geo)
    if m is not None and m.form[:1] == "W":
        who = C.world_character(geo) or C.world_role(geo)
        print(f"  NOTE: OVERWORLD model ({who + ' -- ' if who else ''}world-map actor) -- reskin AND .anim edits "
              f"are both DLL-free here (same loose-FBX/.anim path as a field). See it on the WORLD MAP (~ -> "
              f"warp to a field, then walk out to the overworld), not a field reload. CAVEAT: the Bee / "
              f"Chocobo-minigame scene uses bundled clips, so an .anim edit won't show THERE (the mesh will).")


def _cmd_model_mint(args: argparse.Namespace) -> int:
    """Mint a NEW additive GEO model id (a fresh SetModel target, not an override) -- DLL-free."""
    from pathlib import Path
    from .fsutil import FileLockTimeout
    from .models import mint as mmint
    try:
        if args.deploy:
            man = mmint.deploy_mint(args.source, args.id, args.deploy, args.name, game=args.game)
            where = "--deploy MODFOLDER"
        else:
            man = mmint.mint_manifest(args.source, args.id, args.name, game=args.game)
            from .models import export as mexport
            dest = Path(args.out).joinpath(*mexport.model_dir_parts(man["type_int"], man["id"]))
            mmint.export_mint(args.source, args.id, dest, new_name=man["name"], game=args.game)
            man["fbx"] = str(dest / f"{man['id']}.fbx")
            where = args.out
    # FileLockTimeout by NAME: another process is mid-rewrite of the folder's DictionaryPatch -- abort
    # loudly (the message says whose lock and what to do), never traceback or proceed unlocked.
    except (RuntimeError, FileNotFoundError, ValueError, FileLockTimeout) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"minted GEO id {man['id']} = {man['name']} (type {man['type_int']}) from {man['source']}")
    print(f"  wrote: {man['fbx']}  (into {where})")
    print(f"  register it with this DictionaryPatch line:  {man['directive']}")
    if args.deploy:
        print(f"  (appended to {man['dictionary_patch']})")
        # 3DModel-id guard: the minted GEO id ALSO registered as `3DModel` by another stacked FolderNames
        # folder collides in the GLOBAL FF9BattleDB.GEO (NOT EventDB -- a foreign FieldScene on the same
        # number is a different DB and no collision) -> the wrong model loads. MODFOLDER sits beside
        # Memoria.ini in normal use; elsewhere there is no ini and the check degrades to []. Loud WARN,
        # never an abort, and a guard CRASH prints too -- a silently swallowed failure would disable this
        # warning layer forever (a check that cannot fail).
        try:
            from .deploystack import check_model_id_collisions, model_id_collision_warning
            _mf = Path(args.deploy).resolve()
            _mw = model_id_collision_warning(
                check_model_id_collisions(_mf.parent, _mf.name, {man["id"]}), _mf.name)
            if _mw:
                print(f"\n  !! {_mw}")
        except Exception as _ge:
            print(f"  (3DModel-id guard unavailable -- fix it, model-id collisions are now UNCHECKED: {_ge})")
    # A field.toml learns a mint's animset only from its own [[mint]] block: a bare `model = <id>` on an NPC
    # failed its build ("no animations resolved"), and this line used to promise it would borrow them.
    print(f"  place it:  in the field.toml add  [[mint]] id = {man['id']}  from = \"{man['source']}\"  then  "
          f"[[npc]] model = {man['id']}   (the [[mint]] block lends it {man['anims_from']}'s animset)")
    print("  RELAUNCH FF9 to register the new id (a 3DModel line is read at launch, like a FieldScene line).")
    _print_model_notes(man["source"], minted=True, merge_warnings=man.get("merge_warnings"))
    return 0


def _cmd_model_gltf(args: argparse.Namespace) -> int:
    """Export a real FF9 model + its animations to a Blender-openable glTF (.glb)."""
    from .models import gltf as mgltf
    out = args.out or f"{str(args.model).replace('/', '_')}.glb"
    try:
        man = mgltf.export_gltf(args.model, out, anims=args.anims, scale=args.scale, game=args.game,
                                bone_labels=not getattr(args, "plain_bones", False))
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"exported {man['geo']} (id {man['geo_id']}) -> {man['path']}")
    nlab = man.get("bone_labels") or 0
    if nlab:
        print(f"  bones wear anatomical display labels (bone012_R_hand -- {nlab} labeled; cosmetic only, "
              f"--plain-bones for raw names)")
    print(f"  {man['bones']} bones / {man['meshes']} mesh part(s) / {man['verts']} verts / "
          f"{man['textures']} texture(s) / anims: {', '.join(man['anims']) or 'none'}")
    for d in man.get("donor_anims") or []:
        who = d["model"] or "model %s" % d["folder"]
        print(f"  donor clips: {', '.join(d['labels'])} <- Animations/{d['folder']}/ ({who}'s folder -- the "
              f"engine's AnimationDB redirect; clips bind by bone name, so a same-rig donor clip plays cleanly)")
    print(f"  (each part is a SEPARATE named object in Blender -- edit one without disturbing the others)")
    for w in man.get("warnings", []):
        print(f"  WARN: {w}")
    _print_model_notes(man["geo"], minted=False, merge_warnings=None)
    print("Open in Blender: File > Import > glTF 2.0. It comes in rigged + textured; switch to the Animation "
          "workspace + pick an Action to scrub a clip. (Model is Y-up, ~scale 0.01 of FF9 units.)")
    return 0


def _cmd_model_anim_new(args: argparse.Namespace) -> int:
    """Author a wholly NEW animation clip (not an edit): from a Blender .glb action, or the built-in
    spin template (the no-Blender demo). Registers it via a 3DModelAnimation DictionaryPatch line."""
    from .fsutil import FileLockTimeout
    from .models import anim as manim
    from .models import extract as mextract
    try:
        model = mextract.read_model(args.model, game=args.game)
        warns: list = []
        if args.glb:
            if not args.action:
                print("--glb needs --action <the Blender action/animation name>", file=sys.stderr)
                return 2
            from .models import _gltf_io
            gltf, blob = _gltf_io.read_glb(args.glb)
            parsed = manim.parse_gltf_animations(gltf, blob)
            hit = next((pa for pa in parsed if (pa.get("label") or "") == args.action), None)
            if hit is None:
                labels = ", ".join(str(pa.get("label")) for pa in parsed) or "none"
                print(f"no animation named {args.action!r} in {args.glb} (found: {labels})", file=sys.stderr)
                return 2
            clip = manim.new_clip(model["bones"], hit["bones"], name=args.suffix.lower(),
                                  warn=warns.append)
        else:
            b0 = next((b for b in model["bones"] if b["name"] == "bone000"), None)
            rest = tuple(b0["rot"]) if b0 and b0.get("rot") else None   # compose the yaw onto the real rest
            clip = manim.new_clip(model["bones"], manim.synth_spin_curves(rest=rest),
                                  name=args.suffix.lower(), warn=warns.append)
        man = manim.deploy_new_anim(args.model, clip, args.deploy, key=args.key,
                                    suffix=args.suffix, game=args.game)
    # FileLockTimeout by NAME: another process is mid-rewrite of the folder's DictionaryPatch -- abort
    # loudly (the message says whose lock and what to do), never traceback or proceed unlocked.
    except (RuntimeError, FileNotFoundError, ValueError, FileLockTimeout) as e:
        print(str(e), file=sys.stderr)
        return 2
    for w in warns:
        print(f"  WARN: {w}")
    print(f"new clip {man['name']} (key {man['key']}) -> {man['path']}")
    print(f"  registered: {man['directive']}  (in {man['dictionary_patch']})")
    print(f"Play it anywhere an anim id goes -- e.g. [[npc]] anims = {{ stand = {man['key']} }} or a "
          f"cutscene animation step. RELAUNCH to register the key (DictionaryPatch loads at startup).")
    return 0


def _cmd_summon_export(args: argparse.Namespace) -> int:
    """Export a stock summon creature's ef###.bytes -> a Blender-openable .glb (rig + skin + clips).
    Output is LOCAL-ONLY by design (a stock-creature export is Square-Enix content -- see summons/export.py)."""
    from pathlib import Path

    from .summons import export as sx
    from .summons.rescore import RescoreError
    try:
        args.ef = str(sx.resolve_ef(args.ef, game=getattr(args, "game", None)))
    except (FileNotFoundError, RescoreError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    geo = args.geo or f"SUMMON_{Path(args.ef).stem.upper()}"
    out = args.out or str(sx.default_out(args.ef))
    try:
        man = sx.export_summon_glb(args.ef, out, geo=geo, geo_id=args.id, anims=args.anims,
                                   scale=args.scale, rest=args.rest, fps=args.fps,
                                   textures=not args.no_textures)
    except (sx.SummonExportError, RuntimeError, FileNotFoundError, OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    cr = man["creature"]
    print(f"exported {man['geo']} -> {man['path']}")
    print(f"  {man['bones']} bones / {cr['meshes']} mesh part(s) / {man['verts']} verts / "
          f"rest={man['rest']} / clips: {len(man['clip_frames'])} {man['clip_frames'] or '(none)'}")
    print(f"  textures: {man['textures']} page(s) decoded"
          if cr.get("textured") else "  textures: none (untextured export)")
    for w in man.get("warnings") or []:
        print(f"  ! {w}")
    print("LOCAL-ONLY by design: a stock summon export is Square-Enix content -- it stays under "
          f"{sx.DEFAULT_OUT_DIR} (never the repo / a mod folder / the install).")
    print("Open in Blender: File > Import > glTF 2.0 (rigged; switch to Animation + pick an Action to scrub "
          "a clip). Model is Y-up, ~scale 0.01 of FF9 units.")
    return 0


def _cmd_summon_rig_ref(args: argparse.Namespace) -> int:
    """Export ONLY a summon's rig reference -> a .glb skeleton (bone000..bone09N, no mesh, no clips) to skin
    your own mesh onto. Output is LOCAL-ONLY by design (still stock-derived -- see summons/export.py)."""
    from pathlib import Path

    from .summons import export as sx
    from .summons.rescore import RescoreError
    try:
        args.ef = str(sx.resolve_ef(args.ef, game=getattr(args, "game", None)))
    except (FileNotFoundError, RescoreError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    geo = args.geo or f"SUMMON_{Path(args.ef).stem.upper()}"
    out = args.out or str(sx.default_out(args.ef, rig=True))
    try:
        man = sx.export_rig_ref(args.ef, out, geo=geo, geo_id=args.id, rest=args.rest)
    except (sx.SummonExportError, RuntimeError, FileNotFoundError, OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"exported rig reference {man['geo']} -> {man['path']}")
    print(f"  {man['bones']} bones (bone000..bone{man['bones'] - 1:03d}), rest={man['rest']}, no mesh, "
          f"no clips -- the armature to skin your mesh onto")
    print("LOCAL-ONLY by design: the rig is derived from a stock creature -- it stays under "
          f"{sx.DEFAULT_OUT_DIR} (never the repo / a mod folder / the install).")
    print("Open in Blender, skin your mesh onto these bones (KEEP the boneNNN names + hierarchy), then it "
          "binds the dragon's motion by bone name for the transplant.")
    return 0


def _summon_look_text(lk, asked) -> str:
    """The look line after a props export (``cast.look_summary``): page images, look materials, the frozen share,
    the grey faces by kind and route, the view transform, THE FADE LAW's keys (R5c S8), THE FOLD's shape keys (R5c
    S9) -- or why the props are grey."""
    if not lk:
        if asked is False:
            return "off (--no-look): R5b's grey placeholder props"
        return "off -- grey placeholder props"
    fro, tot = lk["frozen"]
    f = lk["faces"]
    grey = []
    if f["unbound"]:
        grey.append("%d unbound" % f["unbound"] + (" (%d only within 1 px)" % f["inexact_only"]
                                                   if f["inexact_only"] else ""))
    if f["15bpp"]:
        grey.append("%d 15bpp (%s)" % (f["15bpp"], ", ".join("%s %d" % kv for kv in sorted(lk["routes"].items()))))
    fz = lk.get("fade")
    fade = ("; fade: %d key(s) on %d node(s), %d of %d shown node-key(s) faded"
            % (fz["keys"], fz["nodes"], fz["faded"], fz["node_keys"]) if fz else "")
    fo = lk.get("fold")
    if fo and (fo["quads"] or fo["refused"]):
        fade += "; fold: %d quad(s), %d shape key(s) on %d node(s)%s" % (
            fo["quads"], fo["targets"], fo["weighted_tracks"],
            ", %d quad(s) refused (THE FOLD SPLIT stands)" % fo["refused"] if fo["refused"] else "")
    return ("%d page image(s), %d look material(s); %d of %d textured face-draw(s) drew other texels than the page's "
            "frame (%.1f%%, shown frozen); grey faces: %s; view transform %s%s"
            % (lk["images"], lk["materials"], fro, tot, 100.0 * fro / tot if tot else 0.0,
               ", ".join(grey) or "none", lk["view_transform"], fade))


def _cmd_summon_view(args: argparse.Namespace) -> int:
    """View a stock summon CAST in Blender: capture it through your own effect plugin, export a .glb -- the camera,
    the creature and (unless --no-props) the props, with one props line and one look line after the export
    (the props' textures by default; --no-look R5b's grey props).
    VIEWING ONLY and LOCAL-ONLY (studies/summon-viewing-export/PLAN.md; summons/view/cast.py)."""
    from pathlib import Path

    from .summons.view import cast
    from .sfxhost import stage

    def say(msg):
        print("summon-view: " + msg, flush=True)

    action = args.action
    out = Path(args.out) if args.out else None
    cap_path = Path(args.capture) if getattr(args, "capture", None) else None
    game = getattr(args, "game", None)                     # export: an install named is still kept out of
    # the props are recorded and written unless --no-props; whether the plugin build CAN record them stays
    # capture_effect's decision alone (cast.props_pinned: it downgrades, with a note) -- never re-decided here
    props = not getattr(args, "no_props", False)
    # the props' LOOK (R5c): on by default (None: export_cast's own default); --no-look writes R5b's grey props byte
    # for byte
    look = False if getattr(args, "no_look", False) else None
    try:
        if action in ("capture", "make"):
            if args.ef is None:
                print("summon-view %s needs --ef N (the effect id, e.g. 227 for Bahamut)" % action, file=sys.stderr)
                return 2
            from . import config
            try:
                game = config.find_game_path(game)
            except config.ConfigError as e:
                print(str(e), file=sys.stderr)
                return 2
            container = source = None
            if args.from_file:
                container = Path(args.from_file).read_bytes()
                source = str(args.from_file)
            cap_path, cap, reused = cast.capture_effect(
                args.ef, game=game, out=out, container=container, container_source=source, roll=args.roll,
                caster=args.caster, timeout=args.timeout, reuse=not args.recapture, props=props, progress=say)
            run = cap.manifest["run"]
            chk = cap.manifest["self_checks"]["f13_next_row"]
            print("captured ef%03d -> %s (%s)" % (cap.effect, cap_path, "reused" if reused else "new"))
            print("  %s frames, primitives on frames %s, camera self-check %d/%d; props %s"
                  % (run.get("frames"), run.get("prim_frames"), chk["agree"], chk["of"],
                     "recorded" if cast.has_props(cap) else "not recorded" + ("" if props else " (--no-props)")))
            if action == "capture":
                return 0
            out = out or cap_path.parent
        elif action == "export":
            if cap_path is None:
                if args.ef is None:
                    print("summon-view export needs --capture FILE (or --ef N to export its default capture)",
                          file=sys.stderr)
                    return 2
                base = out or cast.default_out(args.ef, args.roll, args.caster)
                cap_path = base / (cast.run_name(args.ef, args.roll, args.caster) + ".ff9cast")
            if not cap_path.is_file():
                print("no capture at %s -- make one first: ff9mapkit summon-view capture --ef N" % cap_path,
                      file=sys.stderr)
                return 2
        say("writing the cast .glb" + (" (placing the props)" if props else ""))
        res = cast.export_cast(cap_path, out=out, game=game, props=props, look=look)
    except stage.HostRefused as e:
        print("summon-view refused: %s" % e, file=sys.stderr)
        return 2
    except cast.CastError as e:
        print("summon-view: %s" % e, file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError) as e:
        print("summon-view: %s" % e, file=sys.stderr)
        return 2
    print("exported ef%03d's cast -> %s" % (res["effect"], res["glb"]))
    print("  camera on frames %d-%d (%d keys, 15 per second); Blender setup in %s"
          % (res["frames"][0], res["frames"][1], res["keys"], res["view"].name))
    cre = res.get("creature")
    if cre:
        print("  creature: %d bones, %d meshes, drawn on %d frames%s"
              % (cre["bones"], cre["meshes"], cre["drawn_frames"],
                 "; %d mesh(es) hidden on some frames" % len(res["mesh_visibility"]) if res["mesh_visibility"] else ""))
    pr = res.get("props")                                  # export_cast's summary of what it wrote, or None
    if pr:
        print("  props: %d node(s) of %d GEOM famil(ies) showing %d draw(s); identified %d of the %d prop draw(s) "
              "that emitted polygons; %d disclosure(s) in %s"
              % (pr["nodes"], pr["families"], pr["written"], pr["identified"], pr["with_polys"],
                 pr["disclosures"], res["view"].name))
        print("  look: " + _summon_look_text(res.get("look"), look))
    elif not props:
        print("  props: off (--no-props)")
    else:
        print("  props: none -- the capture holds no prop tables (the note below says why)")
    for n in res["notes"]:
        print("  ! " + n)
    print("VIEW ONLY: the kit's importers refuse this file. LOCAL-ONLY: it is derived from a stock summon.")
    print("Open in Blender with the FF9 Map Kit add-on: Summon Cast > Import Cast (sets 15 fps, the frame "
          "range and 320x240 first).")
    return 0


def _summon_lanes():
    from .summons.deploy import LANES
    return LANES


def _rebase_summon_paths(block: dict, base_dir) -> dict:
    """Resolve a ``--from-toml`` block's RELATIVE file paths against the TOML's own directory.

    The block-schema layer already documents this rule ("a bare name resolves under the field's asset
    dir" -- ``content/summon.py:_path_problems``), and ``ff9mapkit lint``/``build`` honour it via
    ``base_dir``. The standalone deploy verbs read the same block and hand it to
    ``deploy.normalize_spec``, which takes paths VERBATIM -- so before this, a block that linted green
    died at emit ("model FBX not found") the moment the caller's cwd was not the TOML's folder. Absolute
    paths are left alone; ``clips`` is only rebased when it carries authored paths rather than the donor
    index selector."""
    from pathlib import Path as _P

    from .summons import deploy as _sd

    base = _P(base_dir)

    def one(v):
        p = _P(str(v))
        return str(p if p.is_absolute() else base / p)

    out = dict(block)
    for key in ("model", "sequence", "short_sequence"):
        if out.get(key):
            out[key] = one(out[key])
    for key in ("particles", "textures"):
        if out.get(key):
            out[key] = [one(v) for v in out[key]]
    if _sd.authored_clip_paths(out.get("clips")) is not None and out.get("clips"):
        out["clips"] = [one(v) for v in out["clips"]]
    return out


def _summon_block_from_args(args: argparse.Namespace) -> dict:
    """Build a ``[[summon]]`` block dict from the shared summon CLI flags (donor/lane/id/name/... ).
    A ``--from-toml`` overrides everything with the first ``[[summon]]`` table in a TOML file."""
    if getattr(args, "from_toml", None):
        try:
            import tomllib
        except ModuleNotFoundError as e:                     # pragma: no cover - py<3.11
            raise SystemExit(f"--from-toml needs Python 3.11+ (tomllib): {e}")
        from pathlib import Path as _P
        src = _P(args.from_toml)
        doc = tomllib.loads(src.read_text(encoding="utf-8"))
        blocks = doc.get("summon")
        if not blocks:
            raise SystemExit(f"{args.from_toml} has no [[summon]] block")
        block = dict(blocks[0] if isinstance(blocks, list) else blocks)
        block = _rebase_summon_paths(block, src.resolve().parent)
    else:
        block = {"donor": args.donor, "lane": args.lane}
        if getattr(args, "model", None):
            block["model"] = args.model
        if getattr(args, "textures", None):
            block["textures"] = [t for t in args.textures.split(",") if t.strip()]
        if args.id is not None:
            block["id"] = args.id
        if args.name:
            block["name"] = args.name
        if args.group:
            block["group"] = args.group
        if args.private_ef is not None:
            block["private_ef"] = args.private_ef
        if args.node_count is not None:
            block["node_count"] = args.node_count
        if args.hide_mask:
            block["hide_mask"] = args.hide_mask
        if getattr(args, "hide_meshes", None):
            block["hide_meshes"] = [k for k in args.hide_meshes.split(",") if k.strip()]
        if getattr(args, "clips", None):
            block["clips"] = args.clips
    # The deploy engine (summons.deploy) takes a NUMERIC donor only; a name ("Bahamut__Full") is the
    # block-schema layer's to resolve (content.summon.resolve_donor). build/lint route through it, but
    # these standalone deploy verbs otherwise call deploy.deploy()/stage_import() -> normalize_spec
    # directly, so a DOCUMENTED name-donor block passes lint and then dies at deploy. Resolve it here.
    if "donor" in block:
        from .content import summon as _summon
        try:
            block["donor"], _ = _summon.resolve_donor(block["donor"])
        except _summon.SummonBlockError as e:
            raise SystemExit(str(e))
    return block


def _cmd_summon_import(args: argparse.Namespace) -> int:
    """Package the user's OWN retargeted summon model (a Blender .glb from summon-rig-ref, or a ready .fbx)
    into their mod folder -- the reverse of the export guard. Validates the bone000..092 rig, mints the
    GEO id, deploys the host .seq (+ overlay clips/manifest for lane=overlay). Hybrid lane still needs the
    explicit `summon-deploy --arm` step to write [SfxHybrid]."""
    from . import config
    from .summons import deploy as sd
    block = _summon_block_from_args(args)
    block.pop("model", None)                                  # the model is the positional arg here
    try:
        game = config.find_game_path(getattr(args, "game", None))
        mod_root = config.find_mod_root(game, args.mod_folder)
        res = sd.stage_import(args.model_file, block, game=str(game), mod_root=mod_root,
                              dry_run=args.dry_run, scale=args.scale)
    # OSError also covers fsutil.FileLockTimeout: a folder/sidecar lock another session holds aborts
    # HERE, loudly (rc 2), never proceeds unlocked (the lost-registration black screen)
    except (sd.SummonDeployError, ValueError, FileNotFoundError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    spec = res["spec"]
    print(f"summon-import: {res['imported_from']} -> {spec['name']} (id {spec['id']}), lane={res['lane']}"
          + ("  *** DRY RUN (staged, live mod folder untouched) ***" if res["dry_run"] else ""))
    print(f"  model    : {res['mint']['fbx_dest']}")
    # Same honesty fix as _cmd_summon_deploy below: an AUTHORED (`sequence=`) block normalizes
    # `donor = None` (Finding 8) -- print that, not a bare "donor None".
    origin = "authored cast (no donor)" if spec.get("sequence") else f"donor {spec['donor']}"
    print(f"  host .seq: {res['seq']['seq_dest']}  (private ef{spec['private_ef']:03d}, {origin})")
    if res["lane"] == "overlay":
        print(f"  overlay  : {len(res['overlay']['clips'])} clip(s) + .sfxmodel + FileList.txt")
    if res["mint"]["directive_added"]:
        print("  *** NEW GEO id -- RELAUNCH FF9 to register the 3DModel line. ***")
    if res["lane"] == "hybrid":
        print("  next: `ff9mapkit summon-deploy --arm ...` to write [SfxHybrid] (needs the Dream World IX engine)")
    print(f"  ability  : {sd.cast_reminder(spec)}")
    print(f"  revert   : {res['revert_script']}")
    return 0


def _cmd_summon_deploy(args: argparse.Namespace) -> int:
    """Deploy a [[summon]] transplant (assets) and, with --arm, ARM Memoria.ini [SfxHybrid] (hybrid lane).
    The asset emit is the same as a block build; the engine-arm is the confirm-first step (it mutates the
    live Memoria.ini, needs the s58 SfxHybridDrive engine, and needs a relaunch). Standalone (flags or
    --from-toml)."""
    from . import config
    from .summons import deploy as sd
    block = _summon_block_from_args(args)
    if not block.get("model"):
        print("summon-deploy needs a model: pass --model <fbx> (or --from-toml a block with `model`)",
              file=sys.stderr)
        return 2
    try:
        game = config.find_game_path(getattr(args, "game", None))
        # the dry run too: deploy() borrows only the folder's NAME + registry for its scratch mirror, and a
        # None here mirrored the DEFAULT folder whatever --mod-folder said (a false cross-folder banner)
        mod_root = config.find_mod_root(game, args.mod_folder)
        res = sd.deploy(block, game=str(game), mod_root=mod_root, arm=args.arm, dry_run=args.dry_run)
    # OSError also covers fsutil.FileLockTimeout: a folder/sidecar lock another session holds aborts
    # HERE, loudly (rc 2), never proceeds unlocked (the lost-registration black screen)
    except (sd.SummonDeployError, ValueError, FileNotFoundError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    spec = res["spec"]
    # An AUTHORED cast has no donor at all -- `spec['donor']` is only ever the schema default there, and
    # printing "donor 227" on a 100%-original summon receipt is a lie the reader would act on.
    origin = "authored cast (no donor)" if spec.get("sequence") else f"donor {spec['donor']}"
    print(f"summon-deploy: {spec['name']} (id {spec['id']}), lane={res['lane']}, {origin}, "
          f"private ef{spec['private_ef']:03d}"
          + ("  *** DRY RUN (staged under your summon folder) ***" if res["dry_run"] else ""))
    print(f"  mod folder: {res['mod_root']}")
    print(f"  model     : {res['mint']['fbx_dest']}")
    print(f"  host .seq : {res['seq']['seq_dest']}")
    if res["lane"] == "overlay":
        print(f"  overlay   : {len(res['overlay']['clips'])} clip(s) + .sfxmodel + FileList.txt (DLL-free)")
    if res.get("armed"):
        print("  [SfxHybrid]: ARMED (Memoria.ini backed up) -- RELAUNCH to apply.")
    if res["mint"]["directive_added"]:
        print("  *** NEW GEO id -- RELAUNCH FF9 to register the 3DModel line. ***")
    print(f"  ability   : {sd.cast_reminder(spec)}")
    print(f"  revert    : {res['revert_script']}")
    return 0


def _cmd_summon_seq_lint(args: argparse.Namespace) -> int:
    """Lint a hand-authored SFX .seq (and any .sfxmodel beside it) -- THE SILENT-SKIP GUARD. The engine
    drops an unknown operation and ignores an unknown argument key with no log at all, so a typo in a cast
    is invisible until a playtest. Also checks the study's mechanically-expressible laws (PHASE-LOCK,
    FIGURE-VISIBILITY, INTENSITY, ANIM=IDLE RELEASE) and refuses PlayCamera/ShiftWorld."""
    from pathlib import Path

    from .summons import seqlint as sl
    particles = [p for p in (args.particles or "").split(",") if p.strip()]
    rc = 0
    for raw in args.files:
        p = Path(raw)
        try:
            if p.suffix.lower() == ".sfxmodel":
                problems = [f"ERROR: {m}" for m in sl.lint_sfxmodel_file(p)]
                ticks = None
            else:
                rep = sl.lint_seq_file(p, private_ef=args.private_ef, particles=particles or None)
                problems = [str(x) for x in rep.problems]
                ticks = rep
        except sl.SeqLintError as e:
            print(str(e), file=sys.stderr)
            rc = 2
            continue
        errs = [m for m in problems if m.startswith("ERROR")]
        print(f"{p}: {len(errs)} error(s), {len(problems) - len(errs)} warning(s)"
              + (f", {len(ticks.lines)} op line(s), {ticks.total_ticks} fixed-Wait ticks "
                 f"(>= {ticks.total_ticks / 15.0:.1f}s at BattleTPS=15; excludes "
                 f"{ticks.clip_bound_waits} clip-bound and any SFX-bound wait)"
                 if ticks is not None else ""))
        for m in problems:
            print(f"  {m}")
        if errs:
            rc = 2
    if rc == 0:
        print("clean -- no operation or argument would be silently dropped.")
    return rc


# ---------------------------------------------------------------- the summon CONTAINER-EDIT lanes
# `summon-reskin` (palettes) and `summon-rescore` (camera) edit a STOCK effect container in place --
# no model, no donor, no transplant.  They climb the same sub-verb ladder, stage into the same
# local-only tree, deploy through the same ledger and refuse on the same ModFileList law, so the
# machinery below is shared rather than written twice and left to drift.

#: the sub-verb ladder, in the order an author walks it.
_SUMMON_EDIT_ACTIONS = ("scaffold", "plan", "build", "verify", "deploy", "revert")

#: ``export-art``'s round-trip formats, mirroring :data:`ff9mapkit.summons.repaint.ART_LANES`.
#: Stated literally here because the parser is built before any summon module is imported (every
#: handler imports lazily), and PINNED EQUAL to the module's own tuple by a test -- a `choices=` list
#: that drifted from the lane the handler dispatches on would refuse a lane that works, or offer one
#: that does not.
_SUMMON_ART_LANES = ("indexed", "rgba", "direct15", "paint")
#: ...and `--readership`'s, likewise literal and PINNED EQUAL to `repaint.READINGS` by a test.
_SUMMON_READINGS = ("effective", "single-part", "bound")


class _SummonEditUsage(Exception):
    """A usage refusal in the edit lanes (a missing ``--ef``, a spec that cannot be resolved).

    Raised rather than handed to ``argparse.error`` so it exits 2 like every other refusal in these
    verbs: to the author, "you did not say which effect" and "this build refuses to stage" are the
    same class of answer -- the tool declined and said why -- and giving them different exit codes
    would make a wrapper script treat one of them as a verdict.
    """

    #: what the refusal banner calls this, instead of a private class name nobody can act on.
    REFUSAL_LABEL = "usage"


def _summon_edit_game(args, *, required: bool):
    """The resolved FF9 install root, or ``None`` when absent and ``required`` is False.

    Both edit verbs declare ``--game`` with ``default=argparse.SUPPRESS`` so a ROOT-level ``--game``
    SURVIVES into the subcommand: a subparser option carrying a literal default silently OVERWRITES
    the value the root parser already parsed (the live trap ``summon-deploy``/``summon-import`` still
    carry).  Read through ``getattr`` rather than ``args.game`` because SUPPRESS means this subparser
    contributes the attribute only when the flag was actually given -- whether it exists at all is
    then the ROOT parser's business, and a handler that depends on another parser's defaults staying
    put has a bug waiting for the day they do not.
    """
    from . import config
    try:
        return config.find_game_path(getattr(args, "game", None))
    except config.ConfigError:
        if required:
            raise
        return None


def _summon_edit_mod_root(args):
    """The mod folder ``deploy``/``revert`` act on: ``--root`` wins, else the documented resolver.

    Below ``--root`` the order is :func:`ff9mapkit.config.resolve_mod_folder`'s --
    ``--mod-folder`` > ``$FF9_MOD_FOLDER`` > the nearest ``.ff9deploy.toml`` > ``FF9CustomMap``.

    THE ROOT-DEFAULT READING: the root parser gives ``--mod-folder`` the literal default
    ``FF9CustomMap``, so by the time a handler sees it, "the user typed the default" and "the user
    said nothing at all" are the same string.  It is read as UNSET, so a checkout that pinned its own
    folder in ``.ff9deploy.toml`` is not overruled by a default nobody typed -- that silent overrule
    is the shared-install collision the pin exists to prevent.  The cost is stated rather than
    hidden: typing ``--mod-folder FF9CustomMap`` inside a pinned checkout still resolves the pin, and
    ``--root`` is the way to name a folder unconditionally.
    """
    from pathlib import Path

    from . import config
    root = getattr(args, "root", None)
    if root:
        return Path(root)
    explicit = getattr(args, "mod_folder", None)
    if explicit == config.DEFAULT_MOD_FOLDER:
        explicit = None
    game = config.find_game_path(getattr(args, "game", None))
    return config.find_mod_root(game, config.resolve_mod_folder(explicit))


def _summon_edit_emit_spec(text: str, out, force: bool, what: str) -> int:
    """Write a scaffolded spec to ``out``, or stream it to stdout when ``out`` is None.

    Never over an existing file without ``--force``: silently replacing an author's finished spec
    with a fresh identity scaffold is the single most destructive thing either scaffold verb could do
    -- the law :func:`ff9mapkit.summons.rescore.write_scaffold` already enforces for the camera lane,
    applied here so the palette lane cannot answer the same mistake differently.
    """
    from pathlib import Path

    from . import fsutil
    if not out:
        sys.stdout.write(text)
        return 0
    p = Path(out)
    if p.exists() and not force:
        print("%s already exists. `scaffold` refuses to overwrite an authored spec -- pass --force "
              "if you really mean to replace it." % p, file=sys.stderr)
        return 2
    p.parent.mkdir(parents=True, exist_ok=True)
    fsutil.atomic_write_text(p, text, encoding="utf-8", newline="\n")
    print("wrote %s (%d lines) -- a guarded %s spec at IDENTITY (it builds 0 changed bytes; move one "
          "number at a time)" % (p, text.count("\n"), what))
    return 0


def _summon_edit_spec_path(args, suffix: str):
    """The spec to act on: the positional if given, else ``ef###_<suffix>.toml`` in the CWD.

    Resolved against the CURRENT DIRECTORY, never against the package directory: a module-relative
    default would resolve to a path inside site-packages that holds no toml, which is a refusal
    dressed up as a lookup.
    """
    if args.spec:
        return args.spec
    if args.ef is None:
        raise _SummonEditUsage(
            "`%s` needs a spec file: pass the *_%s.toml as the positional argument, or --ef N to "
            "resolve ef<NNN>_%s.toml in the current directory." % (args.action, suffix, suffix))
    return "ef%03d_%s.toml" % (args.ef, suffix)


def _summon_edit_effect(args, suffix: str, table: str) -> int:
    """Which effect a sub-verb is about, WITHOUT reading the install or building anything.

    ``revert`` has to work on a machine whose install has moved or gone, so the effect id comes from
    ``--ef`` or straight out of the spec's own ``[<table>] effect`` -- never from a build.
    """
    import tomllib
    if args.ef is not None:
        return int(args.ef)
    path = _summon_edit_spec_path(args, suffix)
    try:
        with open(path, "rb") as fh:
            doc = tomllib.load(fh)
        return int((doc.get(table) or {})["effect"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise _SummonEditUsage("cannot read the effect id from %s (%s) -- pass --ef N instead"
                               % (path, e))


#: the folder a ``deploy --dry-run`` stages into, under the staging root it was pointed at
_SUMMON_EDIT_DRY_RUN_DIR = "dry-run"


def _summon_edit_dry_run_root(staging_root):
    """The staging root of a REHEARSAL: ``<staging root>/dry-run``, a whole tree of its own.

    THE REHEARSAL LAW: a dry run writes nothing into the record of a real deploy.  The staging root
    holds the one script that can undo a live override (``revert`` looks for it by name, there) and
    the manifest ``verify`` reads.  A dry run that staged into that same root rewrote both, baked to
    its own mirror -- so after "deploy, then rehearse a variant", a bare ``revert`` deleted the mirror,
    reported the revert complete, and left the override live with nothing on disc that could undo it.

    So the rehearsal is given its OWN staging root one level down, and everything it writes -- the
    mirror (``mod/``), the ledger revert, the plan scripts, the manifest, the previews, the backups --
    lands there by construction rather than by a list of file names somebody has to keep complete.
    ``revert --out <that root>`` rehearses the revert; a bare ``revert`` never sees it.
    """
    from pathlib import Path
    return Path(staging_root) / _SUMMON_EDIT_DRY_RUN_DIR


def _summon_edit_dry_run_note(verb: str, spec, rehearsal_root) -> None:
    """What a dry run prints after its paths: where it went, what it left alone, how to rehearse on."""
    print("    This rehearsal has its own staging root, %s -- the root above it (a live deploy's "
          "revert script and manifest, if any) was not written to." % rehearsal_root)
    print("    To rehearse the revert too:  ff9mapkit %s revert %s --out %s"
          % (verb, spec, rehearsal_root))


def _summon_edit_revert(script, args, what: str) -> int:
    """Run a ledger-emitted revert script.

    Run as a SUBPROCESS, not exec'd in-process: that file is the offline handoff artifact -- stdlib
    only, no ``ff9mapkit`` import, ``--root``-rebasable, ``--dry-run``-aware -- and running it exactly
    the way a user without the kit installed would run it is what keeps the two paths honest.  A
    handler that re-implemented the plan would be testing a second implementation.

    THE RE-TARGETING LAW: a revert's destination is a HISTORICAL FACT, not a preference.  The plan
    already knows the folder its writes landed in and bakes it in as the script's own default, so
    this handler re-targets it ONLY on an explicit per-invocation ``--root`` or ``--mod-folder``.

    Silently rebasing onto "whatever folder resolves right now" is destructive in a way nothing would
    warn about: a ledger entry for a file the build newly CREATED records no backup, so the revert
    DELETES it -- and rebased onto a mod folder that plate never wrote to, that deletes somebody
    else's perfectly good override.  A staged build reverted against the live install, or a dry-run
    deploy reverted after the pin changed, would both do exactly that.  The resolver's answer is
    still printed, so a mismatch is visible rather than acted on.
    """
    import subprocess
    from pathlib import Path

    script = Path(script)
    if not script.is_file():
        print("nothing to revert: no ledger revert script at %s.\n"
              "  `deploy` writes one the moment it touches a mod folder.  A `build` only stages into "
              "a local tree and has nothing to undo in a mod folder -- delete the staging root "
              "instead." % script, file=sys.stderr)
        rehearsal = _summon_edit_dry_run_root(script.parent)
        if (rehearsal / script.name).is_file():
            print("  A dry-run rehearsal is staged at %s and touched no mod folder.  To rehearse ITS "
                  "revert, pass --out %s." % (rehearsal, rehearsal), file=sys.stderr)
        return 2
    from . import config
    explicit = bool(getattr(args, "root", None)) or \
        getattr(args, "mod_folder", None) not in (None, config.DEFAULT_MOD_FOLDER)
    cmd = [sys.executable, str(script)]
    if explicit:
        target = _summon_edit_mod_root(args)
        cmd += ["--root", str(target)]
        where = "RE-TARGETED to %s (you named it)" % target
    else:
        where = ("wherever this plan recorded its writes -- pass --root to re-target it deliberately "
                 "(a revert's destination is history, not a preference)")
    if args.dry_run:
        cmd.append("--dry-run")
    print("%s revert: %s\n  %s%s"
          % (what, script, where, "\n  *** DRY RUN -- nothing will be written ***"
             if args.dry_run else ""))
    return subprocess.call(cmd)


def _summon_reskin_lanes(spec: dict) -> tuple:
    """Which levers ONE ``[reskin]`` spec declares: ``(has CLUT targets, has TEXEL targets)``.

    One spec, two levers, because their byte spans are provably disjoint (the CLUT strip and the
    texel pages are adjacent and non-overlapping): making an author keep two files in step for one
    container would invent a drift risk the format does not have.
    """
    r = spec.get("reskin") or {}
    return bool(r.get("target")), bool(r.get("texel"))


def _summon_reskin_spec_lanes(path) -> tuple:
    """The same answer WITHOUT building anything -- `revert` has to work on a machine whose install
    has moved or gone, and it still has to know which lane staged the artifact it is undoing."""
    import tomllib
    try:
        with open(path, "rb") as fh:
            return _summon_reskin_lanes(tomllib.load(fh))
    except (OSError, ValueError):
        return (True, False)


def _summon_edit_drift_from(e: Exception, args: argparse.Namespace) -> Exception:
    """A drift refusal about a ``--from`` FILE, restated as one.

    The shared guard words its refusal for the install ("in this install", "the install changed").
    Only the CLI knows the bytes were a file's, so it restates the refusal here -- and a file that is
    another lever's staged build is how two levers share one container, which is the way on that the
    restated message names (`rescore.StockDriftError.supplied_from`)."""
    from .summons import rescore as _rs
    src = getattr(args, "from_path", None)
    if src and isinstance(e, _rs.StockDriftError):
        return e.supplied_from(src)
    return e


def _cmd_summon_reskin(args: argparse.Namespace) -> int:
    """Edit a STOCK summon's own art in place -- no model, no donor, the container's own bytes.

    TWO LEVERS ON ONE LADDER.  `[[reskin.target]]` is the CLUT recolour (lever #1, a per-index colour
    function); `[[reskin.texel]]` is the TEXEL REPAINT (lever #2, the indices themselves -- shape,
    edge and silhouette, which a recolour structurally cannot touch).  A spec may declare either or
    BOTH, and a spec declaring both builds the recolour first and hands its patched bytes to the
    repaint, so the two levers ship as ONE container, ONE ledger and ONE revert with their
    changed-byte sets gated disjoint.

    `export-art` decodes every ADDRESSABLE page to a paintable PNG + its overlays + a guarded
    scaffold under a local-only root -- the id-4 creature pages AND the scenery VRAM page-cells whose
    depth the container states, with every refused cell NAMED and its measurement printed as a
    commented block, because on the scenery surface the refusals are the larger half by two orders of
    magnitude; `scaffold` emits a fully guarded CLUT spec at identity;
    `plan` resolves every target and prints every gate group without writing a byte; `build` stages
    the patched container + previews + the deploy/revert scripts; `verify` re-reads what is staged AS
    BYTES; `deploy` writes into the resolved mod folder through the ledger; `revert` runs that
    ledger's own script."""
    from pathlib import Path

    from . import config
    from .summons import camera as _cam
    from .summons import ledger as _led
    from .summons import repaint as rp
    from .summons import reskin as rk

    refusals = (rk.ReskinError, rp.RepaintError, rk.R.RescoreError, _cam.SummonCameraError,
                _led.LedgerError, config.ConfigError, _SummonEditUsage, ValueError, OSError)
    try:
        # THE DITHER REFUSAL (W6q R10).  It is DECLARED so it can refuse BY NAME rather than not
        # exist -- the same move the `rgba` lane already made.  Checked before EVERY sub-verb --
        # including `scaffold`, which returns early -- because the answer is the same wherever it is
        # asked, and a flag that is silently ignored on one sub-verb is the exact shape W6q-0 exists
        # to eliminate.  It is a measured refusal with a fix strictly better than the thing refused.
        if getattr(args, "dither", False):
            raise rp.RepaintError(
                "`--dither` is REFUSED, by name, and the fix is better than the thing refused.  "
                "FOUR REASONS, the first fatal on its own: (1) IT BREAKS THE NO-OP -- error "
                "diffusion is stateful across texels, so an UNEDITED page dithers and moves bytes, "
                "and law 1 (a spec that changes nothing changes 0 container bytes) dies with it; "
                "(2) it destroys diff legibility -- one repainted texel propagates error into its "
                "neighbours, so the `moved` preview, the changed-offset accounting and the dead-pad "
                "census all stop meaning what they say; (3) the serialization would be an EMERGENT "
                "rule (raster vs serpentine vs Riemersma), which is exactly the class of thing the "
                "tie-break question forbids; (4) at PSX texel scale it reads as sparkle.  "
                "THE FIX: dither in your own editor at 5-BIT depth and save the RGBA -- this lane "
                "then reproduces it EXACTLY, because every colour you produced is already an entry "
                "the row carries.")
        # the reading governs which scenery cells resolve; `scaffold` (the CLUT lane's) and `revert`
        # (the ledger's own script) resolve none, so the flag would do nothing there -- say so.
        # `--clut-only` builds the recolour ALONE (the paint lane's two-step exports from it).  It is
        # a build-side flag: a deploy of half a spec would stage under the other lane's root, where
        # this spec's own `revert` does not look.
        if getattr(args, "clut_only", False) and args.action not in ("plan", "build", "verify"):
            raise _SummonEditUsage("--clut-only builds the recolour ALONE, for `export-art --from` on "
                                   "the paint lane's two-step.  It goes on plan, build and verify, "
                                   "not on `%s`" % args.action)
        # `--brief` shortens the REPORT of the sub-verbs that print one; the others print none, and
        # a flag that does nothing must say so rather than be ignored.
        brief = bool(getattr(args, "brief", False))
        if brief and args.action not in ("plan", "build", "verify", "deploy"):
            raise _SummonEditUsage("--brief shortens the report plan, build, verify and deploy "
                                   "print (the rows that are ON and the self-check).  `%s` prints "
                                   "no such report" % args.action)
        if getattr(args, "append_spec", None) and args.action != "export-art":
            raise _SummonEditUsage("--spec is export-art's: it appends the export's rows to an "
                                   "existing spec.  `%s` takes its spec as the positional argument"
                                   % args.action)
        if getattr(args, "readership", None) and args.action in ("scaffold", "revert"):
            raise _SummonEditUsage("--readership has nothing to govern on `%s` -- it chooses which "
                                   "scenery cells resolve, for export-art and the building "
                                   "sub-verbs" % args.action)
        # CHANNEL D's export flag hands out PNGs; a build reads each row's own key instead, so the flag
        # anywhere else would read as an acknowledgement while acknowledging nothing
        if getattr(args, "ack_drawn_depth", False) and args.action != "export-art":
            raise _SummonEditUsage("--acknowledge-drawn-depth is an export-art flag: it writes the "
                                   "PNGs of the cells CHANNEL D gives a depth to.  A build reads each "
                                   "row's own `acknowledge_drawn_depth = true` (with `expect_bpp`)")

        if args.action == "scaffold":
            if args.ef is None:
                raise _SummonEditUsage("`scaffold` needs --ef N (the stock effect id to read)")
            blob, src = None, ""
            if args.from_path:
                blob, src = Path(args.from_path).read_bytes(), args.from_path
            text, _pmap = rk.scaffold(args.ef, blob=blob, game=getattr(args, "game", None),
                                      source=src)
            return _summon_edit_emit_spec(text, args.out, args.force, "reskin")

        if args.action == "export-art":
            append_spec = getattr(args, "append_spec", None)
            if args.ef is None and append_spec:
                # --spec names the effect too: the rows go into THAT spec, so its effect is the one
                try:
                    args.ef = int(rp.load_spec(append_spec)["reskin"]["effect"])
                except OSError:
                    raise _SummonEditUsage("--spec: no spec at %s" % append_spec)
            if args.ef is None:
                raise _SummonEditUsage("`export-art` needs --ef N (the stock effect id to read)")
            if args.from_path:
                blob, src = Path(args.from_path).read_bytes(), args.from_path
            else:
                blob, src = rk.R.read_stock_effect(args.ef, getattr(args, "game", None))
            reading = getattr(args, "readership", None) or rp.DEFAULT_READING
            man = rp.export_art(blob, args.ef, args.out or None, source=src, lane=args.art_lane,
                                overlays=not args.no_coverage,
                                displacement_ack=getattr(args, "ack_displacement", False),
                                channels=rp.reading_channels(reading, "--readership"),
                                drawn_depth=getattr(args, "ack_drawn_depth", False),
                                append_to=append_spec)
            # THE COUNT IS WHAT WAS WRITTEN.  It used to be the creature pages alone, so a container
            # with no creature package said "0 page(s) exported" beside every scenery cell it wrote.
            n_parts, n_cells = len(man["parts"]), len(man["scenery"])
            print("ef%03d  %d page(s) exported (%d creature, %d scenery cell(s)) -- lane %s"
                  % (args.ef, n_parts + n_cells, n_parts, n_cells, man["lane"]))
            print("  source        : %s" % man["source"])
            print("  readership    : %s" % (
                "%s -- the cell the hardware SAMPLES (MODEL %s), the default"
                % (reading, rp.DISPLACEMENT_MODEL) if reading == rp.DEFAULT_READING else
                "%s -- the cell each record BINDS; the gain half DECLINED, and the scaffold says so "
                "in [reskin]" % reading))
            # `--from` bytes are a file's -- on the paint lane's two-step, a staged recolour -- and
            # are not called stock (`rescore.source_labels`)
            print("  %-14s: %s  (the drift guard the pack re-reads)"
                  % ("source sha256" if args.from_path else "stock sha256", man["stock_sha256"]))
            print("  out           : %s" % man["out_dir"])
            for e in man["parts"]:
                cov = ("%d/%d sampled (%.1f%%), %d interior hole(s)"
                       % (e["covered_texels"], e["wh"][0] * e["wh"][1],
                          100.0 * e["covered_texels"] / max(1, e["wh"][0] * e["wh"][1]),
                          e["interior_holes"])
                       if e["coverage_available"] else
                       "coverage UNAVAILABLE (%s)" % e["coverage_reason"])
                print("    %-12s %#08x %dx%d  %s" % (e["name"], e["page_offset"], e["wh"][0],
                                                     e["wh"][1], cov))
            # The scenery rows are not listed here (a container can hold dozens, each with its own
            # guards and disclosures): the line says how many there are and where to read them.
            if n_cells or man["refused"] or man.get("scenery_error"):
                print("  scenery       : %d cell(s) exported, %d refused -- each row, its guards and "
                      "every refusal by name are in %s"
                      % (n_cells, len(man["refused"]), rp.SCAFFOLD_NAME))
            if man.get("scenery_error"):
                print("  ** %s" % man["scenery_error"])
            if man.get("appended"):
                print("  --spec        : appended %d row(s) to %s -- every one `enabled = false`, "
                      "each `source` relative to that file"
                      % (man["appended"]["rows"], man["appended"]["spec"]))
            tx = man.get("texanim") or {}
            if tx.get("armed"):
                print()
                for line in tx.get("lines", ()):
                    print("  %s" % line)
            # LANE-CONDITIONAL, and the `indexed` text is NOT softened: it is still true of its own
            # lane, and a quantize lane exists beside it rather than instead of it.
            print("\n  These PNGs are DECODED STOCK ART -- local-only, never committable.")
            if args.art_lane == "paint":
                print("  Paint `<name>.paint.png` in any RGBA editor.  THREE THINGS THE FILE MEANS:")
                print("    * ALPHA IS THE CUTOUT and it is authoritative -- 0 or 255 only, nothing "
                      "between.")
                print("    * COLOUR IS APPROXIMATED.  Your painting is mapped onto the container's "
                      "OWN palette,")
                print("      which this lane does not write.  `plan` prints exactly how far each "
                      "texel had to move.")
                print("    * The `.coverage` overlay still applies: paint inside the island or the "
                      "edit is inert.")
                print("  `<name>.swatch.png` is this page's palette, one patch per entry: marked "
                      "entries are UNIQUE")
                print("  and safe to repaint onto anywhere; the others sit in a duplicate group.")
                print("  `<name>.png` (indexed) is also here and is EXACT -- use it, and `source =`, "
                      "for precise work.")
            else:
                print("  Paint them")
                print("  IN INDEX SPACE keeping the file name (the name is the contract); the "
                      ".coverage")
                print("  overlay hatches the texels no face ever samples, where paint is inert.")
            return 0

        if args.action == "revert":
            ef = _summon_edit_effect(args, "reskin", "reskin")
            # WHICH LANE staged it decides where the ledger script is: a texel (or composed) build
            # stages under the repaint root, and a revert pointed at the wrong root would report
            # "nothing to revert" about an override that is very much still live.
            _has_clut, has_texel = _summon_reskin_spec_lanes(_summon_edit_spec_path(args, "reskin"))
            root = Path(args.out or (rp.staging_root(ef) if has_texel else rk.staging_root(ef)))
            script = ("revert_summon_repaint_ledger_%d.py" if has_texel else
                      "revert_summon_reskin_ledger_%d.py") % ef
            return _summon_edit_revert(root / script, args, "summon-reskin")

        spec_path = _summon_edit_spec_path(args, "reskin")
        # `--from` is honoured on every reading sub-verb, not only `scaffold`: the whole gate stack
        # (span guards, per-target guards, shared/multi-writer/dual-depth/texanim/headroom, the
        # cutout law, the drift guard) runs identically on caller-supplied bytes, so an offline
        # container is checked exactly as hard as the install's -- a law that held on only one of two
        # entry paths would not be one.
        blob = Path(args.from_path).read_bytes() if args.from_path else None
        spec = rp.load_spec(spec_path)        # accepts target-only, texel-only, or both
        has_clut, has_texel = _summon_reskin_lanes(spec)
        # --clut-only: this spec's [[reskin.target]] rows and NONE of its texel rows -- the bytes a
        # two-step paint export has to come out of.  It stages under its OWN root, `<stage>/clut-only`,
        # so it can never replace the full build staged beside it.
        clut_only = bool(getattr(args, "clut_only", False))
        out_root = args.out or None
        if clut_only:
            if not has_clut:
                raise _SummonEditUsage("--clut-only: %s declares no [[reskin.target]] -- there is no "
                                       "recolour to build alone" % spec_path)
            spec = dict(spec, reskin={k: v for k, v in spec["reskin"].items()
                                      if k not in ("texel", rp.READING_KEY)})
            has_texel = False
            out_root = str(Path(args.out or rk.staging_root(int(spec["reskin"]["effect"])))
                           / "clut-only")
        # --readership on a BUILDING sub-verb is a CHECK against the spec, never an override (every
        # sub-verb rebuilds from the spec); `rp.build` refuses a mismatch.  On a CLUT-only spec it
        # governs nothing, and a flag that does nothing must say so rather than be ignored.
        reading_arg = getattr(args, "readership", None)
        if reading_arg and not has_texel:
            raise _SummonEditUsage("--readership is the TEXEL lane's reading; %s declares no "
                                   "[[reskin.texel]]" % spec_path)
        reading_ch = rp.reading_channels(reading_arg, "--readership") if reading_arg else None

        # ★ W6q: THE VERIFY PRE-FLIGHT.  `verify` is reached only THROUGH a rebuild, and a rebuild
        # OPENS the art -- so without this a deleted paint file refuses inside `build` with the
        # generic "no such source image" and `verify`'s own absent-source sentence (the lane's one
        # genuinely new behaviour) never reaches a user.  It reports and stops; it never passes.
        if args.action == "verify" and has_texel:
            gone = rp.missing_paint_sources(spec, spec_path)
            if gone:
                print("")
                for nm, sp in gone:
                    print("  %s" % rp.absent_paint_line(nm, sp))
                print("\n  VERIFY: FAIL")
                return 1

        # ONE implementation of "what a [reskin] spec builds" (`rp.build_spec`).  The camera lane's
        # `[rescore.orthogonality] compose = true` rebuilds a reskin through the same call, so what
        # it composes onto is, by construction, what this verb stages.  Each lever's report prints as
        # that lever finishes, so a texel refusal still arrives under the recolour's own report.
        def _report(kind, built):
            if brief:
                # the same build, read for one question: what did the edit do, and did it pass
                if kind != "clut":
                    print("")
                print("\n".join((rk if kind == "clut" else rp).brief_lines(built)))
                return
            if kind == "clut":
                print("\n".join(rk.describe(built)))
                print("\n".join(rk.check_lines(built)))
                if has_texel:
                    print("\n  COMPOSING -- the texel lever splices into the recolour's own patched "
                          "bytes,")
                    print("  so this is ONE container carrying both levers, with one ledger and one "
                          "revert.")
            else:
                print("")
                print("\n".join(rp.describe(built)))
                print("\n".join(rp.check_lines(built)))

        sb = rp.build_spec(spec, spec_path, getattr(args, "game", None), blob=blob,
                           channels=reading_ch, report=_report)
        b, bt = sb.clut, sb.texel

        # The lane that OWNS the artifact: with both levers live the repaint's `patched` IS the
        # composed container, so it stages and verifies and the recolour never writes a second file.
        lane, art = ((rp, bt) if bt is not None else (rk, b))
        ok = all(x.check.ok for x in (b, bt) if x is not None)
        # A real deploy MUST resolve the install (that is where it writes); every other path, the
        # dry run included, works without one -- a rehearsal that needs the thing it is rehearsing
        # not to touch is not a rehearsal.
        game_root = _summon_edit_game(args, required=args.action == "deploy" and not args.dry_run)

        if args.action == "plan":
            if args.previews:
                root = Path(out_root or lane.staging_root(art.effect))
                files = []
                if b is not None:
                    files += rk.render_previews(b, root / "previews")
                if bt is not None:
                    files += rp.render_previews(bt, root / "previews")
                print("\n  previews (decoded STOCK art -- local-only, never committable):")
                for f in files:
                    print("    %s" % f)
            else:
                print("\nplan only -- nothing written.")
            return 0 if ok else 1

        if args.action == "verify":
            res = lane.verify(art, root=out_root)
            print("")
            for line in res["lines"]:
                print("  %s" % line)
            ok = bool(res["ok"]) and ok
            print("\n  VERIFY: %s" % ("PASS" if ok else "FAIL"))
            return 0 if ok else 1

        # build / deploy both WRITE, so both are gated on the self-check(s) first.
        if not ok:
            print("\nREFUSING TO STAGE -- the self-check failed (see the gates above).",
                  file=sys.stderr)
            return 1

        # a spec with both tables stages through the repaint lane, which is handed the recolour so
        # its previews are staged too (a palette with no texel row has no other)
        both = {"clut": b} if (bt is not None and b is not None) else {}
        if args.action == "build":
            out = lane.stage(art, root=out_root, game_root=game_root,
                             previews=not args.no_previews, **both)
            print("\n  STAGED")
        else:                                                    # deploy
            root = Path(args.out or lane.staging_root(art.effect))
            if args.dry_run:
                # THE REHEARSAL LAW (`_summon_edit_dry_run_root`): its own root, never this one
                root = _summon_edit_dry_run_root(root)
                mod_root = root / "mod"
            else:
                mod_root = _summon_edit_mod_root(args)
            out = lane.stage(art, root=root, game_root=game_root, allow_install=not args.dry_run,
                             previews=not args.no_previews, mod_root=mod_root,
                             refuse_modfilelist=True, **both)
            print("\n  %s" % ("DRY RUN -- staged into a local mirror, the mod folder is untouched"
                              if args.dry_run else "DEPLOYED"))
        for k, v in out.items():
            if k in ("transforms", "per_target_bytes", "texels"):
                continue
            if isinstance(v, dict):
                for k2, v2 in v.items():
                    print("    %-22s %s" % (k2, v2))
            elif isinstance(v, list):
                for v2 in v:
                    print("    %-22s %s" % (k, v2))
            else:
                print("    %-22s %s" % (k, v))
        if clut_only:
            print("    CLUT-ONLY: the recolour alone -- every [[reskin.texel]] row of %s left out."
                  % Path(str(spec_path)).name)
            print("    For the paint lane's two-step, export the art from it, paint that, and build "
                  "the spec as it stands:")
            print("      ff9mapkit summon-reskin export-art --ef %d --art-lane paint --from %s "
                  "--out <art dir>" % (art.effect, out["container"]))
        if args.action == "deploy" and args.dry_run:
            _summon_edit_dry_run_note("summon-reskin", spec_path, root)
        if args.action == "deploy" and not args.dry_run:
            print("    SFX.Play re-reads the container and wipes the texture cache on every cast, so "
                  "the edit is live on the NEXT cast -- no relaunch, no reload."
                  + ("  A PAGE upload is itself the cache-invalidating event, so a repaint's "
                     "guarantee is the stronger of the two." if bt is not None else ""))
        return 0
    except refusals as e:
        # A refusal is a RESULT of these verbs, so it is presented as one -- a traceback would bury
        # the paragraph the author is meant to read.  The CLASS is named alongside the message
        # because `ValueError`/`OSError` are in the net for spec and IO problems, and an unexpected
        # one of those must stay distinguishable from a gate that deliberately said no.
        e = _summon_edit_drift_from(e, args)
        print("\nREFUSED (%s)\n%s" % (getattr(e, "REFUSAL_LABEL", type(e).__name__), e),
              file=sys.stderr)
        return 2


def _cmd_summon_rescore(args: argparse.Namespace) -> int:
    """Re-frame a STOCK summon's CAMERA in place -- pose/orientation/focal on its own camera blocks.

    Same ladder as `summon-reskin`: `scaffold` emits a guarded identity spec derived from the
    container's own id-2 camera archive, `plan` builds + prints the delta/splice/self-check without
    writing, `build` stages, `verify` re-reads the staged bytes, `deploy` writes into the resolved
    mod folder through the ledger and `revert` runs that ledger's script.  This lane may not touch a
    duration, a frame word, or the block's byte length -- refused at the call site, not in a note."""
    import os
    from pathlib import Path

    from . import config
    from .summons import camera as _cam
    from .summons import ledger as _led
    from .summons import rescore as rs

    refusals = (rs.RescoreError, _cam.SummonCameraError, _led.LedgerError, config.ConfigError,
                _SummonEditUsage, ValueError, OSError)
    try:
        if args.action == "read":
            if args.ef is None:
                raise _SummonEditUsage("`read` needs --ef N (the stock effect id to read)")
            if args.from_path:
                blob, source = Path(args.from_path).read_bytes(), args.from_path
            else:
                blob, source = rs.read_stock_effect(args.ef, getattr(args, "game", None))
            print("\n".join(_cam.read_out(blob, source, machines=())))
            return 0

        if args.action == "scaffold":
            if args.ef is None:
                raise _SummonEditUsage("`scaffold` needs --ef N (the stock effect id to read)")
            if args.from_path:
                blob, source = Path(args.from_path).read_bytes(), args.from_path
            else:
                blob, source = rs.read_stock_effect(args.ef, getattr(args, "game", None))
            # `machines=()` always: the tier-R state-machine recovery is a study-only instrument and
            # was deliberately not promoted, so the scaffold reports no reframe BUDGET column rather
            # than dragging a MIPS disassembler into the package for one advisory line.
            sc = rs.scaffold(args.ef, blob, source, machines=())
            print("\n".join(rs.scaffold_summary(sc)), file=sys.stderr if not args.out else sys.stdout)
            return _summon_edit_emit_spec(sc.text, args.out, args.force, "rescore")

        if args.action == "revert":
            ef = _summon_edit_effect(args, "rescore", "rescore")
            work = Path(args.out or rs.staging_root(ef))
            return _summon_edit_revert(work / ("%s_%d.py" % (rs.DEPLOY_REVERT_PREFIX, ef)),
                                       args, "summon-rescore")

        spec_path = _summon_edit_spec_path(args, "rescore")
        # See `_cmd_summon_reskin`: `--from` reads a container FILE on every sub-verb, and the drift
        # guard, the alternates check and the self-check all run on those bytes unchanged.
        blob = Path(args.from_path).read_bytes() if args.from_path else None
        b = rs.build_patched(rs.load_spec(spec_path), spec_path, getattr(args, "game", None),
                             blob=blob)
        print("\n".join(rs.describe(b)))
        # See `_cmd_summon_reskin`: only a REAL deploy needs the install resolved.
        game_root = _summon_edit_game(args, required=args.action == "deploy" and not args.dry_run)

        if args.action == "plan":
            print("\nplan only -- nothing written.")
            return 0 if (b.check is None or b.check.ok) else 1

        if args.action == "verify":
            res = rs.verify(b, mod_root=os.path.join(args.out, "mod") if args.out else None)
            print("\n  VERIFY  %s\n    %d B on disc, sha %s\n    %s"
                  % ("PASS" if res["ok"] else "FAIL", res["bytes"],
                     (res["sha256"] or "-")[:16], res["reason"]))
            return 0 if res["ok"] else 1

        if b.check is not None and not b.check.ok:
            print("\nREFUSING TO STAGE -- the self-check failed (see above).", file=sys.stderr)
            return 1

        if args.action == "build":
            # A build stages a LOCAL tree, and its revert undoes that tree.  It is written under its
            # own name because this staging root is also where a live deploy's revert script lives
            # and where `revert` looks for it: under the one name, a build after a deploy replaced
            # the only script that could undo the live override.
            out = rs.stage(b, mod_root=os.path.join(args.out, "mod") if args.out else None,
                           work_dir=args.out or None, game_root=game_root,
                           revert_prefix=rs.STAGED_REVERT_PREFIX)
            print("\n  STAGED")
        else:                                                    # deploy
            # The work dir is passed EXPLICITLY on this path.  `stage` derives its default from the
            # resolved mod root's parent, which on a deploy is a directory inside the game install --
            # backups and the revert script must never land there.
            work = Path(args.out or rs.staging_root(b.effect))
            if args.dry_run:
                # THE REHEARSAL LAW (`_summon_edit_dry_run_root`): its own root, never this one
                work = _summon_edit_dry_run_root(work)
                mod_root = work / "mod"
            else:
                mod_root = _summon_edit_mod_root(args)
            out = rs.stage(b, mod_root=mod_root, work_dir=work, game_root=game_root,
                           allow_install=not args.dry_run, refuse_modfilelist=True)
            print("\n  %s" % ("DRY RUN -- staged into a local mirror, the mod folder is untouched"
                              if args.dry_run else "DEPLOYED"))
        for k, v in out.items():
            print("    %-22s %s" % (k, v))
        if args.action == "deploy" and args.dry_run:
            _summon_edit_dry_run_note("summon-rescore", spec_path, work)
        if not out["modfilelist_present"]:
            print("    (no ModFileList.txt in this mod folder -- correct: one must never be CREATED, "
                  "or every OTHER file in the folder becomes invisible at a stroke)")
        return 0
    except refusals as e:
        # A refusal is a RESULT of these verbs, so it is presented as one -- a traceback would bury
        # the paragraph the author is meant to read.  The CLASS is named alongside the message
        # because `ValueError`/`OSError` are in the net for spec and IO problems, and an unexpected
        # one of those must stay distinguishable from a gate that deliberately said no.
        e = _summon_edit_drift_from(e, args)
        print("\nREFUSED (%s)\n%s" % (getattr(e, "REFUSAL_LABEL", type(e).__name__), e),
              file=sys.stderr)
        return 2


def _cmd_summon_retime(args: argparse.Namespace) -> int:
    """Make one PHASE of a stock summon's cinematic longer or shorter, in place.

    The third container-edit lane, on the same ladder as `summon-reskin` and `summon-rescore`:
    `clocks` reads (which phases could be retimed, and what stops the others), `scaffold` emits a
    guarded identity spec for one phase, `plan` builds in memory and prints every gate, `build`
    stages, `verify` re-reads the staged bytes, `deploy` writes through the ledger and `revert` runs
    that ledger's script.  A retime moves four clocks in one build -- the effect program, the
    sequence, the camera's frame words and the install's text Sequence.seq -- and refuses, by name,
    any phase where one of them cannot be derived."""
    import os
    from pathlib import Path

    from . import config
    from .summons import camera as _cam
    from .summons import container as _con
    from .summons import ledger as _led
    from .summons import rescore as rs
    from .summons import retime as rt

    refusals = (rt.RetimeError, rs.RescoreError, _cam.SummonCameraError, _con.ContainerError,
                _led.LedgerError, config.ConfigError, _SummonEditUsage, ValueError, OSError)
    try:
        if args.action in ("clocks", "scaffold"):
            if args.ef is None:
                raise _SummonEditUsage("`%s` needs --ef N (the stock effect id to read)" % args.action)
            if args.from_path:
                blob, source = Path(args.from_path).read_bytes(), args.from_path
            else:
                blob, source = rs.read_stock_effect(args.ef, getattr(args, "game", None))
            if args.action == "clocks":
                # the outer text clock is read from the install; without one the report still
                # prints, and each verdict says it was not probed
                print("source: %s" % source)
                print("\n".join(rt.clocks_lines(blob, args.ef,
                                                _summon_edit_game(args, required=False))))
                return 0
            if args.machine is None or args.state is None:
                raise _SummonEditUsage(
                    "`scaffold` needs --machine and --state: WHICH phase to retime. Run "
                    "`ff9mapkit summon-retime clocks --ef %d` first; every phase that can be "
                    "retimed is listed there with the exact scaffold command." % args.ef)
            text = rt.scaffold_text(blob, args.ef, args.machine, args.state,
                                    _summon_edit_game(args, required=True), source)
            return _summon_edit_emit_spec(text, args.out, args.force, "retime")

        if args.action == "revert":
            ef = _summon_edit_effect(args, "retime", "retime")
            work = Path(args.out or rt.staging_root(ef))
            return _summon_edit_revert(work / ("%s_%d.py" % (rt.DEPLOY_REVERT_PREFIX, ef)),
                                       args, "summon-retime")

        spec_path = _summon_edit_spec_path(args, "retime")
        blob = Path(args.from_path).read_bytes() if args.from_path else None
        # The install is needed by EVERY building sub-verb, not only deploy: the outer text clock
        # (Sequence.seq) is read from it.
        game_root = _summon_edit_game(args, required=True)
        b = rt.build_retime(rt.load_spec(spec_path), spec_path, getattr(args, "game", None),
                            blob=blob, game_root=game_root, supplied=args.from_path)
        print("\n".join(rt.describe(b, brief=getattr(args, "brief", False))))

        if args.action == "plan":
            print("\nplan only -- nothing written.")
            return 0 if b.ok else 1

        if args.action == "verify":
            res = rt.verify(b, mod_root=os.path.join(args.out, "mod") if args.out else None)
            print("\n  VERIFY  %s" % ("PASS" if res["ok"] else "FAIL"))
            for what, path, sha, why in res["files"]:
                print("    %-14s %s\n    %-14s sha %s -- %s" % (what, path, "", (sha or "-")[:16], why))
            return 0 if res["ok"] else 1

        if not b.ok:
            print("\nREFUSING TO STAGE -- the self-check failed (see above).", file=sys.stderr)
            return 1

        if args.action == "build":
            out = rt.stage(b, mod_root=os.path.join(args.out, "mod") if args.out else None,
                           work_dir=args.out or None, game_root=game_root,
                           revert_prefix=rt.STAGED_REVERT_PREFIX)
            print("\n  STAGED")
        else:                                                    # deploy
            work = Path(args.out or rt.staging_root(b.effect))
            if args.dry_run:
                # THE REHEARSAL LAW (`_summon_edit_dry_run_root`): its own root, never this one
                work = _summon_edit_dry_run_root(work)
                mod_root = work / "mod"
            else:
                mod_root = _summon_edit_mod_root(args)
            out = rt.stage(b, mod_root=mod_root, work_dir=work, game_root=game_root,
                           allow_install=not args.dry_run, refuse_modfilelist=True)
            print("\n  %s" % ("DRY RUN -- staged into a local mirror, the mod folder is untouched"
                              if args.dry_run else "DEPLOYED"))
        for k, v in out.items():
            print("    %-22s %s" % (k, v))
        if args.action == "deploy" and args.dry_run:
            _summon_edit_dry_run_note("summon-retime", spec_path, work)
        if args.action == "deploy" and not args.dry_run:
            print("    The text sequence is re-read on every cast; the container is read when the "
                  "battle loads.")
        return 0
    except refusals as e:
        e = _summon_edit_drift_from(e, args)
        print("\nREFUSED (%s)\n%s" % (getattr(e, "REFUSAL_LABEL", type(e).__name__), e),
              file=sys.stderr)
        return 2


def _cmd_image_field(args: argparse.Namespace) -> int:
    """EXPERIMENTAL: synthesize a walkable FF9 field from an image + a hand-traced floor polygon."""
    _safe_console()        # the report prints AFTER every file is written: an arrow in a message or
    from pathlib import Path   # a non-Latin path must not turn a complete project into exit 1 (E10)

    from . import imagefield
    if args.auto_floor and args.floor:
        print("pick one: --floor (hand-traced) or --auto-floor (detected)", file=sys.stderr)
        return 2
    auto = None
    if args.auto_floor:
        try:
            auto = imagefield.auto_floor(args.image, pitch=args.pitch, fov=args.fov, distance=args.distance)
        except (imagefield.ImageFieldError, FileNotFoundError) as e:
            if not args.trace:
                print(str(e), file=sys.stderr)
                return 2
            print(f"note: {e}  (tracer opens un-seeded)")
    if args.trace:
        out_html = (Path(args.out) / "trace.html" if args.out
                    else Path(args.image).with_name(Path(args.image).stem + ".trace.html"))
        try:
            man = imagefield.write_trace_html(args.image, out_html, pitch=args.pitch, fov=args.fov,
                                              distance=args.distance, floor0=(auto or {}).get("floor"))
        except (imagefield.ImageFieldError, ValueError, FileNotFoundError) as e:
            print(str(e), file=sys.stderr)
            return 2
        print(f"[EXPERIMENTAL] floor tracer -> {man['html']}")
        if auto:
            print(f"  auto floor-seed pre-loaded: {len(auto['floor'])} points "
                  f"({auto['area_frac']:.0%} of the canvas) -- drag/undo to refine, then copy the command.")
        print("Open it in a browser: click the floor outline (below the horizon line), optionally mark each "
              "foreground object's ground-contact point, then copy the emitted image-field command.")
        return 0
    if not (args.floor or auto):
        print("--floor is required to build (or --auto-floor to detect it, or --trace to click-trace it)",
              file=sys.stderr)
        return 2
    if not args.out:
        print("--out is required to build (the output project dir)", file=sys.stderr)
        return 2
    if args.id is None:                # import's rule: a free id, not the shared test slot
        args.id = _free_fork_id(getattr(args, "game", None))
        print(f"field id: {args.id} (the next free id; pass --id to choose)")
    from . import pack                 # the ONE band validator (the Trace tab spends it too): a real
    try:                               # id, the 9000-9012 world hole or an id past Int16 generated
        pack.check_custom_id(args.id)  # fine and failed later at build (finding T18)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    try:
        if auto:
            floor = auto["floor"]
            print(f"auto floor-seed: {len(floor)} points ({auto['area_frac']:.0%} of the canvas) -- "
                  f"refine by hand via:  --floor \"{' '.join(f'{x:g},{y:g}' for x, y in floor)}\"")
        else:
            floor = []
            for tok in str(args.floor).replace(";", " ").split():
                cx, cy = tok.split(",")
                floor.append((float(cx), float(cy)))
        if len(floor) < 3:
            print("--floor needs >=3 'cx,cy' canvas-pixel points (the floor outline)", file=sys.stderr)
            return 2
        fg = list(args.foreground or [])
        man = imagefield.build_image_field(
            args.image, floor, args.out, foreground=fg, name=args.name, field_id=args.id,
            pitch=args.pitch, fov=args.fov, distance=args.distance,
            gateways=list(args.gateway or []), events=list(args.event_zone or []),
            force=bool(getattr(args, "force", False)),
            session=getattr(args, "trace_session", None))
    except (imagefield.ImageFieldError, ValueError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"[EXPERIMENTAL] synthesized {args.name} -> {man['toml']}")
    print(f"  walkmesh: {man['verts']} verts / {man['faces']} tris; spawn "
          f"({man['spawn'][0]:.0f}, {man['spawn'][1]:.0f}); {len(man['layers'])} layer(s)")
    for f in man.get("foreground", []):
        if f["contact"]:
            print(f"  occluder {Path(f['image']).name}: contact ({f['contact'][0]:g},{f['contact'][1]:g}) "
                  f"-> z {f['z']} (walk in front = actor on top; walk behind = occluded)")
    for gi, gw in enumerate(man.get("gateways", [])):
        print(f"  gateway {imagefield.TRACED_GATEWAY_PREFIX}{gi} -> field {gw['to']}"
              + (f" entrance {gw['entrance']}" if gw['entrance'] else "")
              + " (corners 0->1 = the walk-out edge)")
    for ei, ev in enumerate(man.get("events", [])):
        print(f"  event {imagefield.TRACED_EVENT_PREFIX}{ei}: {ev['message']!r}")
    for k in man.get("kept", []):
        print(f"  preserved (hand-authored, untouched): {k}")
    if man.get("retaken"):
        print(f"  retook (generator-owned, the session wins): {', '.join(man['retaken'])}")
    for r in man.get("removed", []):
        print(f"  removed (a traced_ row the session no longer draws): {r} — if you had edited "
              f"it by hand, re-add it on the Workspace Editor's room; rows without the traced_ name are "
              f"kept")
    if man.get("comments_kept"):
        from .editor import model as _model
        print(f"  note: {_model.comments_kept_note(man['toml'], man['comments_kept'], by='Generate')}")
    # the id the toml carries, never a literal (it sent copied hints into another slot, T18); the
    # path quoted, so a folder with spaces survives the copy (T22)
    print(f'Deploy + walk it: ff9mapkit deploy "{man["toml"]}" --id {args.id} --apply   '
          f"(or Build & Deploy; then ~ -> Warp {args.id})")
    print("HAND-TRACED FLOOR: the polygon must outline the floor in the FINAL 384x448 canvas (top-left, "
          "Y-down), below the horizon. Only you can confirm it lands on the art, in the game.")
    return 0


def _cmd_model_preview(args: argparse.Namespace) -> int:
    """Software-render a model to a PNG still (the same renderer behind the GUI thumbnails)."""
    from .models import preview as mpreview
    out = args.out or f"{str(args.model).replace('/', '_')}.png"
    try:
        img = mpreview.render_token(args.model, game=args.game, pose=not args.rest,
                                    size=args.size, yaw=args.yaw, pitch=args.pitch)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    img.save(out)
    print(f"rendered {args.model} -> {out}  ({args.size}x{args.size}, yaw {args.yaw:g}, pitch {args.pitch:g}, "
          + ("rest pose" if args.rest else "stand pose") + ")")
    return 0


def _cmd_model_reskin(args: argparse.Namespace) -> int:
    """The cheapest model edit: export a model's textures / deploy edited PNGs as a loose reskin."""
    from .models import reskin as mreskin
    if not args.export_textures and not args.texture:
        print("model-reskin needs --export-textures DIR (get the editable PNGs) or "
              "--texture PNG... --deploy MODFOLDER (ship the edited ones)", file=sys.stderr)
        return 2
    try:
        if args.export_textures:
            man = mreskin.export_textures(args.model, args.export_textures, game=args.game)
            print(f"exported {len(man['textures'])} texture(s) of {man['geo']} -> {man['dir']}")
            for t in man["textures"]:
                print(f"  {t['name']}  ({t['size'][0]}x{t['size'][1]})")
            print("Edit them in any image editor (any size works), KEEP THE NAMES, then: "
                  f"ff9mapkit model-reskin {args.model} --deploy MODFOLDER --texture <edited.png...>")
        if args.texture:
            if not args.deploy:
                print("--texture needs --deploy MODFOLDER (where to ship the reskin)", file=sys.stderr)
                return 2
            man = mreskin.deploy_reskin(args.model, args.texture, args.deploy, game=args.game)
            print(f"reskinned {man['geo']} (id {man['geo_id']}): {', '.join(man['deployed'])}")
            print(f"  -> {man['dir']}")
            print("Field models: ~ -> Reload field shows it. Battle/weapon models load "
                  "on battle entry -- a RELAUNCH is the sure path. " + _TEXTURE_APPLY)
        for w in man.get("warnings", []):
            print(f"  NOTE: {w}")
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


def _cmd_model_deployed(args: argparse.Namespace) -> int:
    """List (or revert one of) a mod folder's loose model overrides/reskins/mints/anim overrides."""
    from .models import deployed
    entries = deployed.scan_mod(args.mod_folder)
    if args.revert is not None:
        matches = [e for e in entries if e["geo_id"] == args.revert
                   and (args.kind is None or e["kind"] == args.kind)]
        if not matches:
            print(f"nothing deployed at id {args.revert}"
                  + (f" with kind {args.kind}" if args.kind else ""), file=sys.stderr)
            return 2
        if len(matches) > 1:
            kinds = ", ".join(e["kind"] for e in matches)
            print(f"id {args.revert} has {len(matches)} deployed entries ({kinds}) -- "
                  f"disambiguate with --kind", file=sys.stderr)
            return 2
        r = deployed.revert_entry(args.mod_folder, matches[0])
        print(f"reverted: {deployed.describe(matches[0])}")
        if r["directive_removed"]:
            print("  stripped its 3DModel line -- RELAUNCH to unregister the id")
        return 0
    if not entries:
        print("no loose model overrides in this folder")
        return 0
    for e in entries:
        print(f"  {deployed.describe(e)}")
    print(f"{len(entries)} entr{'y' if len(entries) == 1 else 'ies'} "
          f"(revert one: model-deployed <mod> --revert <id> [--kind <kind>])")
    return 0


def _cmd_model_import(args: argparse.Namespace) -> int:
    """Bring a (Blender-edited) glTF back into the game -> a loose-FBX override (the edit loop return path)."""
    from .models import deployed, gltf as mgltf
    if not args.deploy:
        print("model-import needs --deploy MODFOLDER (where to write the override)", file=sys.stderr)
        return 2
    try:
        r = mgltf.deploy_edit(args.gltf, args.deploy, like=args.like, geo_id=args.id,
                              scale=args.scale, game=args.game, write_anims=not args.no_anims)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"imported glTF -> model id {r['id']} ({r['mode']}"
          + (f", rig from {r['source']}" if r['source'] else "") + ")")
    print(f"  wrote: {r['path']}  (+ {len(r['textures'])} texture(s))")
    two = r.get("two_sided") or {}
    back = sum(n for n, _lost in two.values())
    gone = {part: lost for part, (_n, lost) in two.items() if lost}
    if back:
        print(f"  two-sided faces: put back {back} that Blender dropped (it cannot hold two faces on the same three "
              "vertices, so each thin part kept one side)")
    if gone:
        print("  WARN: two-sided faces the edit moved or deleted stay one-sided (seen from behind they vanish): "
              + ", ".join(f"{part} {n}" for part, n in sorted(gone.items())))
    anims = r.get("anims") or {}
    _anim_dirs = ", ".join(f"Animations/{f}/" for f in (anims.get("folders") or [anims.get("geo_id")]))
    if anims.get("written"):
        print(f"  animations: wrote {len(anims['written'])} edited clip override(s) -> {_anim_dirs}*.anim")
    elif anims.get("error"):
        print(f"  animations: skipped ({anims['error']})")
    elif anims.get("note"):
        print(f"  animations: {anims['note']}")
    elif not args.no_anims:
        print("  animations: no changed clips to write (untouched clips keep the bundled version)")
    for w in anims.get("warnings", []):
        print(f"  WARN: {w}")
    if int(r["id"]) >= 6000 and int(r["id"]) not in deployed.parse_mint_directives(args.deploy):
        # not a refusal: tutorial 12 imports into a plain scratch folder and lets a [[mint]] fbx = register the id
        print(f"  WARN: id {r['id']} is not registered in this folder, so the game will not load it yet: run "
              f"model-mint --id {r['id']} into this folder first and import again, or point a [[mint]] block's "
              f"fbx = at the file above.")
    elif anims.get("written"):
        # The engine caches loaded clips in a static AnimationClipReader.LoadedClips (keyed by path, checked
        # before disc), and a plain field reload re-requests the SAME path -> it gets the cached clip. The engine
        # bundle's "Reload + animations" (s43) empties that cache first; stock Memoria needs a relaunch.
        print(f"  {_ANIM_APPLY} The MESH shows after a plain Reload field. Revert: delete "
              f"Models/<type>/{r['id']}/ + {_anim_dirs}.")
    else:
        print(f"  ~ -> Reload field (or warp to a field using this model) to see the edit. {_TEXTURE_APPLY} "
              f"Revert by deleting that Models/<type>/{r['id']}/ folder.")
    if r.get("source"):
        _print_model_notes(r["source"], minted=int(r["id"]) >= 6000, merge_warnings=r.get("merge_warnings"))
    return 0


def _cmd_model_anim(args: argparse.Namespace) -> int:
    """Dump/deploy a model's REAL animation clips as loose ``.anim`` JSON -- hand-edit the numbers, or prove
    the loose-override path. DLL-free: the engine reads Animations/{geoId}/{key}.anim from the mod folder."""
    from pathlib import Path
    from .models import anim as manim
    try:
        if args.deploy:
            r = manim.deploy_source_anims(args.model, args.deploy, which=args.clips, game=args.game)
            where = Path(args.deploy)
        else:
            r = manim.deploy_source_anims(args.model, args.out, which=args.clips, game=args.game)
            where = Path(args.out)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    folders = sorted({Path(w).parent.name for w in r["written"]}, key=int) or [str(r["geo_id"])]
    fdir = folders[0] if len(folders) == 1 else "{%s}" % ",".join(folders)   # donor-located clips span folders
    print(f"{'deployed' if args.deploy else 'dumped'} {len(r['written'])} clip(s) for {r['geo']} "
          f"(id {r['geo_id']}) -> {where}/StreamingAssets/Assets/Resources/Animations/{fdir}/")
    if r.get("missing"):
        print(f"  NOT FOUND anywhere on disc (own folder, donor folder, or a same-name sibling id): "
              f"{', '.join(map(str, r['missing']))}")
    if not r["written"]:
        print(f"  (no clips matched; available keys: {', '.join(map(str, r['keys'])) or 'none'})")
    else:
        print(f"  keys: {', '.join(str(Path(w).stem) for w in r['written'])}")
        print("  Edit the JSON (time/x/y/z/w per bone) and re-deploy, or edit the .glb in Blender + "
              "`model-import`. " + _ANIM_APPLY)
    return 0


def _cmd_playable_anims(args: argparse.Namespace) -> int:
    """The Blender edit loop for a 13th character's custom_battle_anims animset: INFO (which donor model to
    export) or ROUTE an edited donor .glb onto the character's OWN minted animset (the donor is never touched)."""
    from ff9mapkit import build as B
    from ff9mapkit.models import anim as manim
    from ff9mapkit.battle import characterdelta as _cd
    try:
        info = B.resolve_playable_animset(args.field, name=args.name, game=args.game)
    except (B.BuildError, RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    src = info["source_geo"] or f"id {info['src_geo_id']}"
    glb_name = f"{info['name'].lower()}_anims.glb"

    def _motion_labels():                                  # {src_key -> "NN_motion"} for the donor's 34 slots
        try:
            return _cd.battle_motion_labels(info["serial"], game=args.game) if info.get("serial") else {}
        except _cd.CharacterDeltaError:
            return {}

    if args.export:                                        # export the donor with NAMED Actions (attack/cast/...)
        from ff9mapkit.models import gltf as mgltf
        keys = " ".join(str(sk) for (_sg, sk, _dk) in info["clips"])   # only the animset's clips, all labeled
        try:
            man = mgltf.export_gltf(src, args.export, anims=keys, label_overrides=_motion_labels(), game=args.game)
        except (RuntimeError, FileNotFoundError, ValueError) as e:
            print(str(e), file=sys.stderr)
            return 2
        print(f"exported {info['name']}'s {len(man['anims'])} battle motions -> {man['path']} (from {src}, unchanged)")
        print(f"  Actions are NAMED by motion: {', '.join(man['anims'][:6])}{' ...' if len(man['anims']) > 6 else ''}")
        print(f"  Open in Blender (File > Import > glTF 2.0), edit a pose in the Animation workspace, export the .glb,")
        print(f"  then: ff9mapkit playable-anims {args.field} --edit {args.export} --deploy MODFOLDER")
        return 0

    if not args.edit:                                      # INFO mode -- show the whole loop + the motion->key table
        print(f"{info['name']}'s battle animset ({info['key_count']} clips) is minted at model id "
              f"{info['dest_geo_id']} (Animations/{info['dest_geo_id']}/), sourced from {src}.")
        print("Edit loop (the donor is NEVER touched):")
        print(f"  1. ff9mapkit playable-anims {args.field} --export {glb_name}   (NAMED Actions: attack/cast/...)")
        print(f"  2. open {glb_name} in Blender, scrub/edit the Action(s) you want unique, export the .glb")
        print(f"  3. ff9mapkit playable-anims {args.field} --edit {glb_name} --deploy MODFOLDER")
        print(f"     (writes ONLY {info['name']}'s Animations/{info['dest_geo_id']}/ -- {src} is unchanged)")
        labels = _motion_labels()
        if labels:                                         # a quick motion -> clip-key reference
            common = {"idle", "attack", "cast", "hit", "victory", "defend", "run", "dodge", "item"}
            picks = sorted((lbl, k) for k, lbl in labels.items() if lbl.split("_", 1)[-1] in common)
            print("  key motions (Action name in Blender -> clip key): "
                  + ", ".join(f"{lbl}={k}" for lbl, k in picks))
        return 0
    if not args.deploy:
        print("playable-anims --edit needs --deploy MODFOLDER (where to write the character's animset)", file=sys.stderr)
        return 2
    # Blender drops the ff9_anim_key glTF stamp on re-export, so route the edited Actions back by their NAME:
    # invert the same {key -> "NN_motion"} map the --export step named them with ("23_attack" -> its clip key).
    _label_keys = {v.lower(): k for k, v in _motion_labels().items()}
    try:
        r = manim.deploy_battle_animset_edits(info["clips"], info["dest_geo_id"], args.edit, args.deploy,
                                              game=args.game, label_keys=_label_keys)
    except (manim.AnimsetError, RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"routed {len(r['edited'])} edited + {len(r['faithful'])} faithful clip(s) -> "
          f"{info['name']}'s Animations/{r['dest_geo_id']}/ ({info['key_count']} total)")
    if r["edited"]:
        print(f"  edited motions (source keys): {', '.join(map(str, r['edited']))}")
    elif r.get("glb_anims") and not r.get("matched"):      # the glb had clips but NONE belong to this animset
        print(f"  0 edits applied -- NONE of the .glb's {r['glb_anims']} animation(s) belong to {info['name']}'s "
              f"animset. Did you export the RIGHT donor? -> ff9mapkit model-gltf {src} --anims all")
    else:
        print("  no CHANGED clips in the .glb (every matched Action equals the donor) -- edit a pose in Blender first")
    for w in r.get("warnings", []):
        print(f"  WARN: {w}")
    print(f"  {src} is untouched. {_ANIM_APPLY} Then enter a battle to see {info['name']}'s new motion.")
    print(f"  NOTE: run this AFTER deploying the field, and RE-RUN it after any re-deploy -- deploy_field re-ships the "
          f"faithful animset (per-file overwrite) and deploy_campaign/deploy_journey REBUILD the whole folder, either "
          f"of which wipes these edits.")
    return 0


def _cmd_sound_list(args: argparse.Namespace) -> int:
    """List the id -> ResourceID map for music or SFX -- what to pass to `audio-import --song` / what file
    to override."""
    from . import sound as S
    kind = getattr(args, "kind", "music")
    try:
        table = S.read_manifest(kind, game=args.game)
    except Exception as e:                                 # noqa: BLE001
        print(f"could not read the {kind} manifest: {e}", file=sys.stderr)
        return 2
    try:                                                   # the kit's titles + the user's own (best-effort)
        from . import soundcat as SC
        titles = SC.load_names().get(kind) or {}
    except Exception:                                      # noqa: BLE001
        titles = {}

    def _title(r):
        return (titles.get(r["resource_id"].rsplit("/", 1)[-1].lower()) or {}).get("title") or ""

    filt = (args.filter or "").strip().lower()
    rows = [r for r in table if not filt or filt in r["resource_id"].lower() or filt == str(r["id"])
            or filt in _title(r).lower()]
    print(f"{len(rows)} {kind} track(s) (id -> ResourceID):")
    for r in rows:
        name = _title(r)
        print(f"  {r['id']:>5}  {r['resource_id']}" + (f"  {name}" if name else ""))
    print(f"\n  override one:  ff9mapkit audio-import <in.wav> --song <id>"
          f"{' --kind sfx' if kind == 'sfx' else ''} --deploy <modfolder>")
    return 0


def _cmd_audio_export(args: argparse.Namespace) -> int:
    """Write one of the game's sounds out as a plain ``.ogg`` (the read half of the audio round trip:
    export -> edit in any audio editor -> ``audio-import``)."""
    from . import sound as S, soundcat as SC
    try:
        rid = S.resolve_resource_id(args.id, args.kind, game=args.game)
        out = SC.export_ogg(rid, args.out or (rid.rsplit("/", 1)[-1] + ".ogg"),
                            mod_folder=args.mod_folder, game=args.game)
    except Exception as e:                                 # noqa: BLE001
        print(f"audio-export failed: {e}", file=sys.stderr)
        return 2
    print(f"exported {args.kind} id {args.id} = {rid}")
    print(f"  wrote: {out}")
    return 0


def _cmd_audio_import(args: argparse.Namespace) -> int:
    """Import a custom music/SFX track: transcode to Ogg Vorbis + drop it as a loose override of an existing
    id (DLL-free). Sets Memoria.ini PriorityToOGG=1 so the OGG wins over the bundled AKB."""
    import os
    from pathlib import Path
    from . import sound as S
    if not args.deploy:
        print("audio-import needs --deploy MODFOLDER (where to write the override)", file=sys.stderr)
        return 2
    try:
        if args.new_song:
            res = S.mint_song(args.input, args.deploy, kind=args.kind, new_id=args.id,
                              loop_start=args.loop_start, loop_end=args.loop_end, quality=args.quality,
                              set_priority=not args.no_set_priority, game=args.game)
        else:
            res = S.deploy_audio(args.input, args.song, args.deploy, kind=args.kind,
                                 loop_start=args.loop_start, loop_end=args.loop_end, quality=args.quality,
                                 set_priority=not args.no_set_priority, game=args.game)
    except Exception as e:                                 # noqa: BLE001
        print(f"audio-import failed: {e}", file=sys.stderr)
        return 2
    if res.get("minted"):
        print(f"minted NEW {args.kind} id {res['song_id']} = {res['resource_id']}")
        print(f"  ogg:      {res['path']}")
        print(f"  manifest: {res['manifest']}")
        print(f"  PLAY IT in a field:  [music] song = {res['song_id']}   (or .eb RunSoundCode(0, {res['song_id']}))")
        print(f"  It is in this one mod folder only. A song that belongs to a room of a campaign goes into the room instead "
              f"([music] file = \"...\"): it is then built, installed and packed with it.")
        mod = Path(args.deploy)
        if (mod.parent / "Memoria.ini").is_file():
            from .deploy import folder_order
            order = folder_order(mod.parent)
            S.share_lists(mod.parent, [*([] if mod.name in order else [mod.name]), *order])
    else:
        print(f"imported {args.kind} id {res['song_id']} = {res['resource_id']}")
        print(f"  wrote: {res['path']}")
    loop = ("auto-loop (whole track)" if res["loop_start"] is None and res["loop_end"] is None
            else f"loop {res['loop_start']}..{res['loop_end']} samples") if args.kind == "music" else "play-once (sfx)"
    print(f"  {loop}")
    p = res.get("priority")
    if p and p.get("changed"):
        print(f"  set PriorityToOGG=1 in Memoria.ini (was {p['was']}; backup {os.path.basename(p['backup'] or '')})")
    elif p and p.get("was") == "1":
        print("  PriorityToOGG already 1")
    elif args.no_set_priority:
        print("  [!] did NOT set PriorityToOGG -- set [Audio] PriorityToOGG=1 in Memoria.ini or the bundle track wins")
    vk, vv = res.get("volume_key", "MusicVolume"), res.get("volume")
    if vv == 0:
        print(f"  [!] {vk} is 0 (MUTED) -- turn it up (in-game Config or Memoria.ini) or you won't hear it")
    print(f"  RESTART FF9 to hear it (audio loads at startup; a menu reload won't reload it)."
          + (f" ({vk} = {vv})" if vv is not None else f" Check {vk} > 0."))
    return 0


def _cmd_battle_deploy(args: argparse.Namespace) -> int:
    """Reversibly deploy a battle.toml into a live mod folder (the installed-copy equivalent of
    tools/deploy_battle.py). Backups + the revert script go to a per-user cache (the wheel ships no repo
    tools/scroll_out)."""
    from . import config, provision
    from .battle.deploy import BattleDeployError, deploy_battle
    try:
        deploy_battle(args.battle, mod_folder=config.chosen_mod_folder(args.mod_folder),
                      trigger_field=args.trigger_field, game=getattr(args, "game", None),
                      no_mod_list=args.no_mod_list,
                      backups_dir=provision.deploy_backups_dir(), reverts_dir=provision.deploy_reverts_dir())
    except BattleDeployError as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


def _cmd_battle_build(args: argparse.Namespace) -> int:
    from pathlib import Path
    from .battle.build import BattleBuildError, BattleProject, build_battle_mod
    try:
        projects = [BattleProject.load(p) for p in args.battle]
    except (OSError, ValueError) as e:
        print(f"failed to load project: {e}", file=sys.stderr)
        return 2
    try:
        info = build_battle_mod(projects, Path(args.out), mod_name=args.mod_name,
                                author=args.author, description=args.description, game=args.game)
    except (BattleBuildError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"built battle mod '{args.mod_name}' -> {info['root']}")
    for m in info["maps"]:
        print(f"  map: {m}")
    for line in info["dictionary"]:
        print(f"  DictionaryPatch: {line}")
    for line in info["battle_patch"]:
        print(f"  BattlePatch: {line}")
    for w in info["warnings"]:
        print(f"warning: {w}", file=sys.stderr)
    for ln in info.get("lint", []):
        print(f"  lint {ln}")
    for ln in info.get("ledger", []):
        print(f"  ledger: {ln}")
    print("To install reversibly into your mod folder: ff9mapkit battle-deploy <battle.toml>")
    return 0


def _cmd_battle_list(args: argparse.Namespace) -> int:
    from .battle import extract as bextract
    try:
        if args.scenes:
            rows = bextract.list_battle_scenes(args.pattern, game=args.game)
            kind = "battle scene(s) [mint donors]"
        else:
            rows = bextract.list_battle_maps(args.pattern, game=args.game)
            kind = "battle map(s)"
    except (RuntimeError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    for n in rows:
        print(n)
    print(f"{len(rows)} {kind}")
    return 0


def _cmd_world_extract(args: argparse.Namespace) -> int:
    """Extract an overworld block's terrain mesh (the Path-C geometry-edit foundation) -> .obj + .mapids.json."""
    from .world import extract as W
    try:
        if args.list:
            blocks = W.list_blocks(disc=args.disc, lod=args.lod, game=args.game)
            for (x, y) in blocks:
                print(f"  block[{x}][{y}]")
            print(f"disc{args.disc}: {len(blocks)} terrain block(s)")
            return 0
        if not args.block:
            print("give a block to extract: world-extract --block X Y  (or --list)", file=sys.stderr)
            return 2
        x, y = args.block
        summ = W.extract_block(x, y, disc=args.disc, lod=args.lod, out_dir=(args.out or "."), game=args.game)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"block[{x}][{y}] '{summ['name']}': {summ['vertices']} verts / {summ['triangles']} tris  "
          f"(round-trip {'OK' if summ['roundtrip'] else 'FAILED -- decode not lossless!'})")
    if summ["place_entrances"]:
        print("  place entrances: " + ", ".join(f"area {e['area']} (x{e['tris']} tris)"
                                                 for e in summ["place_entrances"]))
    else:
        print("  (no place-entrance tiles -- plain terrain block)")
    print(f"  topograph types present: {summ['topographs']}")
    print(f"  -> {summ['files']['obj']}")
    print(f"  -> {summ['files']['mapids']}")
    return 0


def _world_apply_note(needs: str | None = None, extra: str | None = None) -> None:
    """The APPLY instruction every world GEOMETRY writer prints -- one voice, one truth.
    Playtest-proven 2026-08-04 (hill deploy/vanish + a fresh "[WorldMeshOverride] loaded"
    log line per block on every reload): the world-scene rebuild re-reads every loose
    .ff9mesh override from disk, so geometry edits need NO relaunch."""
    lead = f"  Needs {needs}. " if needs else "  "
    print(lead + 'APPLY without relaunch: ~ -> Go -> "Reload overworld on a state" (or exit '
                 "to any field and return) -- the scene rebuild re-reads every loose override.")
    print("  RELAUNCH only for: a new DictionaryPatch/BattlePatch line, a Memoria.ini "
          "FolderNames change, or an engine DLL rebuild.")
    if extra:
        print("  " + extra)


def _print_stack_notes(summary: dict) -> None:
    """THE STACKED READ's receipt (terrain study defects 3-4): what an in-place writer composed onto, or what its
    --fresh reset to stock discarded. Silence here would hide the one behaviour a re-run depends on."""
    if summary.get("stacked_on"):
        print(f"  stacked on {len(summary['stacked_on'])} deployed override(s): the edit composes with what is "
              f"there, so re-running it compounds. --fresh re-reads stock instead (and discards them).")
    if summary.get("fresh_warning"):
        print(f"  !! WARNING: {summary['fresh_warning']}")
    if summary.get("fresh_lost_entrances"):
        print(f"  !! WARNING: entrance trigger tiles discarded (--allow-overwrite), by block: "
              f"{summary['fresh_lost_entrances']} -- re-run their world-entrance or those entrances stay dead")


def _print_minted_area(a: dict) -> None:
    """The minted ground's AREA (terrain study policy R1): which one, why, and what it drives."""
    why = {"explicit": "--area", "host": "the walkable ground it joins",
           "open-sea": "open sea: the safe road -- no random battles on kit ground (with the s60 engine patch); "
                       "the title reads \"Lindblum Plateau\""}[a["source"]]
    extra = [x for x, on in (("the area-12 camera LOCK", a["camera_lock"]), ("spawn weather", a["weather"]),
                             ("the beach search", a["beach_search"])) if on]
    print(f"  ground area {a['area']} ({why}): encounter zone {a['zone']}, camera place {a['camera_place']}"
          + (f"; also {', '.join(extra)}" if extra else "") + ". --area N picks another.")


def _print_stitch(summary: dict) -> None:
    """THE STITCH GATE's receipt (terrain study defect 5): how many seams the edit held, and any it tore."""
    g = summary.get("stitch")
    if g is None:
        return
    if summary.get("pinned"):
        print(f"  held {summary['pinned']} vertex(es) where the terrain meets another part (sea, beach, river, "
              f"Object): the land bends to the seam instead of tearing from it")
    if g["torn"]:
        print(f"  !! WARNING: {g['torn']} seam weld(s) torn, up to {g['max_sep']}u ({sorted(g['by_mesh'])[:6]}): "
              f"an open slit, and a one-way wall above ~2.34u")


_FORM_HELP = ("which ground of a cell that switches with a story place to edit (`world-forms` lists the 26): 1 "
              "(default) = the one it shows until the place switches; 2 = the alternate it shows after (Alexandria "
              "destroyed, Cleyra gone ...), written as Terrain2. A form-1 edit there vanishes when the place switches: "
              "run the same edit with --form 2 too to keep it in both. Form 2 edits one place's cells and holds every "
              "other cell at its border")
_ALLOW_ENTRANCES_HELP = ("drop or re-cut a walk-on entrance tile anyway (refused by default: the dispatcher still "
                         "routes that entrance, but its trigger would be gone). Raising or lowering the ground under "
                         "an entrance needs no flag: a field exit re-grounds the player on whatever ground is there")


def _print_entrances(summary: dict) -> None:
    """THE ENTRANCE GUARD's receipt (terrain study defect 6): entrances an edit moved tiles of, or (allowed) dropped
    tiles of."""
    for h in summary.get("entrances") or ():
        where = f"block [{h['block'][0]}][{h['block'][1]}]"
        if not h["refused"]:
            print(f"  note: moved {h['tiles_moved']} entrance tile(s) in {where} -- the trigger still fires, and a "
                  f"field exit sets the player down on the new ground")
            continue
        print(f"  !! WARNING: dropped {h['tiles_dropped']} entrance tile(s) in {where} -- --allow-entrances. That "
              f"entrance has no trigger there now.")


def _add_fresh_args(p, what: str, *, overwrite_flag: str = "--allow-overwrite") -> None:
    """``--fresh`` (+ ``--allow-overwrite``) for an in-place world writer that stacks on deployed overrides. A verb
    that already has its own overwrite waiver names it in ``overwrite_flag`` and gets no second one."""
    p.add_argument("--fresh", action="store_true",
                   help=f"re-read the block(s) from PRISTINE stock instead of stacking on the mod folder's deployed "
                        f"override(s), e.g. to re-do a {what} from scratch (stacked, a re-run compounds). Discards "
                        f"what is deployed there (each file is named), and refuses to erase a kit entrance's "
                        f"trigger tiles without {overwrite_flag}")
    if overwrite_flag == "--allow-overwrite":
        p.add_argument("--allow-overwrite", action="store_true",
                       help="with --fresh: discard kit entrance trigger tiles too (their world .eb triggers then "
                            "fire nothing until world-entrance re-runs)")


def _world_coupling_note(*, coastnav: bool = True, minimap: bool = True,
                         encounters: bool = False) -> None:
    """What a geometry edit silently invalidates (audit rec 8 / critic #1): the disc mirror
    is the ONLY auto-run post-step -- vehicle legality, the minimap, and the encounter join
    are all functions of the geometry and go stale without a word. This prints the word.
    (Auto-restamping is deliberately NOT done here: a coastnav stamp needs the coast's
    vehicle-class intent, and a wrong stamp is exactly the authored surface that mints
    defects. The reminder is the cheapest 80%.)"""
    lines = []
    if coastnav:
        lines.append("vehicle legality (world-coastnav) is STALE where land/water changed -- "
                     "an unstamped synthetic coast lets hulls sail through cliffs, and a shore "
                     "with no get-off tile cannot be landed on")
    if minimap:
        lines.append("the big map still draws the OLD land -- re-run world-minimap")
    if encounters:
        lines.append("new topographs resolve encounters by (zone, topograph) -- check "
                     "world-encounters for this zone")
    if lines:
        print("  COUPLED, not rebuilt: " + "; ".join(lines) + ".")


def _world_gate_headline(rows, clean_text: str) -> str:
    """The honest gate headline (audit rec 9): 'gates CLEAN' may not print in the same
    breath as a warn row. Derived from the worst `status`/`warn` across the rows."""
    warns = sum(1 for g in rows if g.get("status") == "warn" or (g.get("warn") and g.get("ok")))
    if warns == 0:
        return clean_text
    return (f"gates: {warns} WARN, 0 FAIL (WARN-default -- review the rows above; "
            "--enforce-texture-gates to refuse, --allow-texture-gates to waive)")


def _cmd_world_deploy(args: argparse.Namespace) -> int:
    """Deploy an (optionally reshaped) overworld block, or a whole reshaped region, as loose .ff9mesh override(s)
    (needs the WorldMeshOverride engine patch). Reshapes (--hill/--crater/--flatten) are seam-continuous: the edit
    is evaluated in WORLD XZ and every block whose footprint the radius touches is redeployed, so Terrain-Terrain
    borders move as one, and every Terrain vertex shared with another part is HELD (terrain study defect 5), so no
    seam tears; the stitch gate checks that before the first write. The [diag] --lift/--spike hold no seam: the gate
    refuses one that tears (neighbour blocks' Terrain included) unless --allow-tear."""
    from .world import extract as W, mesh as M

    if args.flatten and (args.hill or args.crater):
        print("pick one of --hill / --crater / --flatten", file=sys.stderr)
        return 2
    if args.hill and args.crater:
        print("pick --hill OR --crater, not both", file=sys.stderr)
        return 2
    if (args.hill or args.crater or args.flatten) and (args.lift or args.spike):
        print("--lift/--spike are a [diag] flat bump, not a reshape -- pick --hill/--crater/--flatten OR "
              "--lift/--spike, not both", file=sys.stderr)
        return 2
    if args.allow_tear and not (args.lift or args.spike):
        print("--allow-tear waives only the [diag] --lift/--spike tear: a reshape holds its seams, and a tear there "
              "is a kit bug it always refuses", file=sys.stderr)
        return 2
    reshape = bool(args.hill or args.crater or args.flatten)
    diag = bool(args.lift or args.spike)
    hill_amt = args.hill if args.hill else (-args.crater if args.crater else 0.0)

    def _explicit():
        if args.cluster:
            x0, y0, x1, y1 = args.cluster
            return [(x, y) for x in range(min(x0, x1), max(x0, x1) + 1)
                    for y in range(min(y0, y1), max(y0, y1) + 1)]
        return [(args.block[0], args.block[1])] if args.block else []

    explicit = _explicit()
    if not explicit and not (reshape and args.center):
        print("give a target: --block X Y, --cluster XMIN YMIN XMAX YMAX, or (with a reshape) --center WX WZ",
              file=sys.stderr)
        return 2
    if args.lod != "0_1":
        print(f"--lod {args.lod}: the engine reads block overrides only under 0_1 (WMWorld.cs:823-825), so this file "
              f"would never load. 0_2 is where stock keeps a switchable cell's form-2 meshes: to edit that ground, "
              f"use --form 2 (it writes Terrain2 under 0_1)", file=sys.stderr)
        return 2
    if args.form == 2:
        # THE FORM-2 RESHAPE (terrain study defect 19): one place's alternate ground, through world-terrain's core
        if not reshape:
            print("--form 2 reshapes a place's alternate ground: give --hill, --crater or --flatten (--lift/--spike "
                  "and the faithful copy are form-1 hook tests)", file=sys.stderr)
            return 2
        if args.center:
            cx, cz = args.center
        else:
            oxs = [x * W.BLOCK_SIZE for (x, _) in explicit]
            ozt = [-y * W.BLOCK_SIZE for (_, y) in explicit]
            cx, cz = (min(oxs) + max(oxs) + W.BLOCK_SIZE) / 2.0, (min(ozt) + max(ozt) - W.BLOCK_SIZE) / 2.0
        from .world import terrain as TER
        try:
            summary = TER.reshape(args.mod_folder, at=(cx, cz), radius=args.radius,
                                  amount=None if args.flatten else hill_amt, flatten=bool(args.flatten),
                                  height=args.height, disc=args.disc, falloff=args.falloff, game=args.game,
                                  skip_mirror=args.skip_mirror, fresh=args.fresh,
                                  allow_overwrite=args.allow_overwrite, allow_entrances=args.allow_entrances,
                                  form=2)
        except (ValueError, ConfigError, FileNotFoundError) as e:
            print(str(e), file=sys.stderr)
            return 2
        return _report_reshape(summary, dry_run=False)

    try:
        if args.center:
            cx, cz = args.center
        else:                                             # centre of the explicit block(s)' world footprint
            oxs = [x * W.BLOCK_SIZE for (x, _) in explicit]
            ozt = [-y * W.BLOCK_SIZE for (_, y) in explicit]
            cx = (min(oxs) + max(oxs) + W.BLOCK_SIZE) / 2.0
            cz = (min(ozt) + max(ozt) - W.BLOCK_SIZE) / 2.0

        if reshape:                                       # crack-free set: every block the radius actually reaches
            allblocks = set(W.list_blocks(disc=args.disc, lod=args.lod, game=args.game))
            targets = W.blocks_touched(cx, cz, args.radius, allblocks)
            targets = sorted(set(targets) | {b for b in explicit if b in allblocks})
            if not targets:
                print(f"no disc-{args.disc} blocks within radius {args.radius:g} of world ({cx:.0f},{cz:.0f})",
                      file=sys.stderr)
                return 2
        elif args.cluster:                                # a multi-block lift/spike/faithful: skip ocean gaps
            allblocks = set(W.list_blocks(disc=args.disc, lod=args.lod, game=args.game))
            targets = [b for b in explicit if b in allblocks]
            if not targets:
                print("none of the --cluster blocks exist as terrain on this disc", file=sys.stderr)
                return 2
        else:
            targets = explicit

        # read all targets first, so no refusal below ever leaves a partial deploy. STACKED on the deployed override
        # (defect 3: a pristine read erased every earlier edit); --fresh = stock, gated
        from .world import entrance as EN
        stack = {"stacked_on": []}
        if args.fresh:
            stack.update(M.fresh_reset_gate(targets, args.mod_folder, disc=args.disc, lod=args.lod,
                                            game=args.game, allow_overwrite=args.allow_overwrite))
        else:
            stack["stacked_on"] = [str(p) for (x, y) in targets
                                   if (p := M.deployed_override(args.mod_folder, x, y, disc=args.disc,
                                                                lod=args.lod, game=args.game)) is not None]
        bms = [EN.read_block_stacked(args.mod_folder, x, y, disc=args.disc, lod=args.lod, game=args.game,
                                     fresh=args.fresh) for (x, y) in targets]

        # THE STITCH PINS (defect 5): every Terrain vertex shared with another part, in range, stays put; the
        # stitch gate checks every weld before the first write (reshape: refuse, a kit bug; the [diag] lift/spike,
        # which hold nothing: refuse unless --allow-tear)
        from .world import terrain as TER
        pbx0, pbx1, pby0, pby1 = TER._block_index_range(cx - args.radius, cx + args.radius,
                                                          cz - args.radius, cz + args.radius)
        near = sorted(set(targets) | {(x, y) for x in range(pbx0, pbx1 + 1) for y in range(pby0, pby1 + 1)
                                      if 0 <= x < TER.GRID_X and 0 <= y < TER.GRID_Y})
        partners = TER.stitch_partners(near, args.mod_folder, disc=args.disc, lod=args.lod, game=args.game,
                                       fresh=args.fresh)
        pins = (M.stitch_pins(partners, [(bm, W.block_world_origin(bm.x, bm.y)) for bm in bms],
                              taper=TER.SEAM_TAPER) if reshape else None)
        height = args.height
        if args.flatten and height is None:                    # ONE target for every block, or their border tears
            height = M.mean_height([(bm, W.block_world_origin(bm.x, bm.y)) for bm in bms], center=(cx, cz),
                                   radius=args.radius)
        stats, ops, rows, tiles = {}, [], [], []
        for bm in bms:
            x, y = bm.x, bm.y
            ox, oz = W.block_world_origin(x, y)
            pre = M.world_positions(bm, (ox, oz))
            if args.lift:
                M.lift_block(bm, args.lift)
                op = f"lift +{args.lift:g}"
            elif args.spike:
                bi = M.raise_vertex_near_center(bm, args.spike)
                op = f"spike vtx {bi} +{args.spike:g}"
            elif args.flatten:
                n = M.flatten_region(bm, radius=args.radius, center=(cx, cz), height=height,
                                     falloff=args.falloff, world_origin=(ox, oz), pinned=pins, stats=stats)
                op = f"flatten r{args.radius:g} ({n} v)"
            elif reshape:
                n = M.deform_radial(bm, amount=hill_amt, radius=args.radius, center=(cx, cz),
                                    falloff=args.falloff, world_origin=(ox, oz), pinned=pins, stats=stats)
                op = f"{'hill' if hill_amt > 0 else 'crater'} {hill_amt:+g} r{args.radius:g} ({n} v)"
            else:
                op = "faithful copy"
            if reshape and not args.no_normals:
                M.recompute_normals(bm)
            rows.append((bm.name, pre, M.world_positions(bm, (ox, oz))))
            if reshape:
                tiles.append(((x, y), M.bm_tiles(bm, pre, rows[-1][2])))
            ops.append((bm, op))
        # THE ENTRANCE GUARD (defect 6, shared with world-terrain and the in-place morph): the entrance tiles this
        # reshape moved (reported); a dropped tile would refuse
        if reshape:
            stack["entrances"] = M.entrance_guard(tiles, allow=args.allow_entrances)
        held = [(n, M.world_positions(pb, o)) for n, pb, o in partners]
        if diag:
            # a reshape moves every block its radius reaches as one field, so its block borders cannot split; a
            # [diag] bump moves the block's edge, so judge it against the unedited neighbours' Terrain too
            tset = set(targets)
            for (nx, ny) in sorted({(x + dx, y + dy) for (x, y) in targets for dx in (-1, 0, 1)
                                    for dy in (-1, 0, 1)} - tset):
                if 0 <= nx < TER.GRID_X and 0 <= ny < TER.GRID_Y:
                    nb = EN.read_block_stacked(args.mod_folder, nx, ny, disc=args.disc, lod=args.lod, game=args.game,
                                               missing_ok=True, fresh=args.fresh)
                    if nb is not None and nb.verts:
                        held.append((nb.name, M.world_positions(nb, W.block_world_origin(nx, ny))))
        gate = M.stitch_gate(rows + [(n, pos, pos) for n, pos in held])
        if gate["torn"] and reshape:
            raise ValueError(f"STITCH GATE: this reshape would tear {gate['torn']} weld(s) (max {gate['max_sep']}u): "
                             f"{gate['sample'][:3]}. Every weld should be pinned or move as one -- this is a kit "
                             f"bug, nothing was written.")
        if gate["torn"] and not args.allow_tear:
            raise ValueError(f"REFUSED: this {'--lift' if args.lift else '--spike'} tears {gate['torn']} seam "
                             f"weld(s), up to {gate['max_sep']}u ({sorted(gate['by_mesh'])[:6]}). A torn seam is "
                             f"an open slit and a one-way wall above ~2.34u, and round a town's walkable floor (an "
                             f"Object in a Terrain hole) a shaft the player cannot climb out of: the July 2026 Dali "
                             f"freeze (terrain study in-game round 4). --lift/--spike are hook tests that hold no "
                             f"seam; reshape with --hill/--crater/--flatten, or pass --allow-tear to deploy the test "
                             f"anyway. Nothing was written.")
        stack["stitch"] = gate
        stack["pinned"] = stats.get("held", 0)
        written = []
        for bm, op in ops:
            dest = M.deploy_override(bm, mod_folder=args.mod_folder, game=args.game, lod=args.lod)
            written.append((bm.x, bm.y, op, dest))
        if written:
            from .world import discmirror as DM
            replay = None
            if reshape:
                # THE REPLAY (terrain study O2): where disc 4's real ground differs, re-run this reshape there
                # (same centre, radius and op; a flatten keeps this run's height) instead of copying disc-1 bytes
                def replay(d):
                    ns = argparse.Namespace(**{**vars(args), "disc": d, "skip_mirror": DM.REPLAY, "height": height})
                    if _cmd_world_deploy(ns) != 0:
                        raise ValueError(f"world-deploy --disc {d} refused the same reshape (see above)")
            DM.auto_mirror([w[3] for w in written], mod_folder=args.mod_folder, skip_mirror=args.skip_mirror,
                           replay=replay)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2

    print(f"deployed {len(written)} block override(s) into {args.mod_folder}")
    _print_stack_notes(stack)
    _print_stitch(stack)
    _print_entrances(stack)
    if reshape:
        kind = "flatten" if args.flatten else ("hill" if hill_amt > 0 else "crater")
        print(f"  {kind}: centre world ({cx:.0f},{cz:.0f}) radius {args.radius:g} falloff {args.falloff}"
              + ("" if args.no_normals else " + normals (render-inert on WorldMap/Terrain -- "
                                            "the engine binds no normal; see GROUND-JUNCTION-SYNTHESIS.md)"))
    for (x, y, op, _) in written:
        print(f"  [{x}][{y}]: {op}")
    _world_apply_note(extra="reach the disc-%d overworld and walk to the edit; Memoria.log shows "
                            "\"[WorldMeshOverride] loaded ...\" per block when the hook fires." % args.disc)
    if reshape:
        _world_coupling_note()
    return 0


def _cmd_world_locate(args: argparse.Namespace) -> int:
    """Decode the overworld ENTRANCE dispatch: which world CELLS/blocks lead to which field, with the
    ScenarioCounter branches. Geography = the dispatcher's object-0 cell-tag triggers (the engine packs the walked
    CELL into the dispatch key -- ff9.cs WorldEvent); the tile's IDALL area bits are NOT the key."""
    from .world import locate as Loc
    try:
        rows = Loc.locate(game=args.game)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2

    def _dests(ds):
        if not ds:
            return "(no dispatch case: scripted world event, no walk-on warp)"
        out = []
        for d in ds:
            f = "(no warp)" if d["field"] is None else ("field %d" % d["field"] + (" %s" % d["name"] if d["name"] else ""))
            out.append((d["condition"] + " -> " if (d["condition"] != "default" or len(ds) > 1) else "") + f)
        return " | ".join(out)

    if args.block:
        bx, by = args.block
        rows = [r for r in rows if (bx, by) in r["blocks"]]
        if not rows:
            print(f"block [{bx}][{by}] carries no overworld entrance trigger (plain terrain)")
            return 0
    elif args.case is not None:
        rows = [r for r in rows if r["case"] == args.case]
    elif args.field is not None:
        rows = [r for r in rows if any(d["field"] == args.field for d in r["destinations"])]
        if not rows:
            print(f"no overworld dispatch case leads to field {args.field}")
            return 0

    for r in rows:
        head = "case %2d" % r["case"] if r["case"] is not None else "no-case"
        lm = ""
        if r["landmark"] is not None:
            lm = " ~ %s (d=%.0fu)" % (r["landmark"]["name"], r["landmark"]["dist"])
        print(f"{head}:{lm} {_dests(r['destinations'])}")
        if r["cells"]:
            cells = " ".join("(%d,%d)e%d" % c for c in r["cells"])
            blk = " ".join("[%d][%d]" % b for b in r["blocks"])
            print(f"         cells: {cells}   blocks: {blk}")
    print(f"\n{len(rows)} row(s). Read: CELLS + a field = a walk-on overworld entrance (the walked cell's packed "
          "tag picks the object-0 trigger, whose Byte[39] case picks the destination -- the tile's IDALL area "
          "bits are NOT the key, though they drive encounters, camera and labels); FIELD only = a scripted/return destination "
          "with no walk-on tile; ~landmark = nearest engine navipos marker to the cells, with its distance. "
          "Destinations are BASE-game -- a deployed hub may field_remap them.")
    return 0


def _cmd_world_retarget(args: argparse.Namespace) -> int:
    """LEVER B: rewrite a world tile's entry id (tangent.x IDALL) to MAKE or MOVE an overworld entrance, deployed
    as a loose .ff9mesh override (geometry untouched). --event 1 --area N makes plain land an entrance to area N;
    --area N --only-entrances re-points an existing entrance. Needs the WorldMeshOverride engine patch."""
    from .world import extract as W, mesh as M
    if args.event is None and args.area is None and args.topograph is None:
        print("nothing to change: give --event and/or --area (and optionally --topograph)", file=sys.stderr)
        return 2
    x, y = args.block
    try:
        # STACKED on the deployed override (defect 3: a pristine read erased the block's earlier edits, an entrance
        # included); --fresh = stock, gated
        from .world import entrance as EN
        stack = {"stacked_on": []}
        if args.fresh:
            stack.update(M.fresh_reset_gate([(x, y)], args.mod_folder, disc=args.disc, lod=args.lod,
                                            game=args.game, allow_overwrite=args.allow_overwrite))
        else:
            dep = M.deployed_override(args.mod_folder, x, y, disc=args.disc, lod=args.lod, game=args.game)
            stack["stacked_on"] = [str(dep)] if dep is not None else []
        bm = EN.read_block_stacked(args.mod_folder, x, y, disc=args.disc, lod=args.lod, game=args.game,
                                   fresh=args.fresh)
        before = W.block_summary(bm)["place_entrances"]
        n = M.retarget_tiles(bm, event=args.event, area=args.area, topograph=args.topograph,
                             center=(tuple(args.center) if args.center else None), radius=args.radius,
                             world_origin=W.block_world_origin(x, y), only_entrances=args.only_entrances)
        if n == 0:
            print("no tiles matched (check --center/--radius/--only-entrances vs this block's tiles)", file=sys.stderr)
            return 2
        after = W.block_summary(bm)["place_entrances"]
        dest = M.deploy_override(bm, mod_folder=args.mod_folder, game=args.game, lod=args.lod)
        from .world import discmirror as DM
        DM.auto_mirror([dest], mod_folder=args.mod_folder, skip_mirror=args.skip_mirror)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"retargeted {n} tile(s) on block[{x}][{y}] -> {dest}")
    _print_stack_notes(stack)
    print(f"  entrances before: {[(e['area'], e['event']) for e in before]}")
    print(f"  entrances after:  {[(e['area'], e['event']) for e in after]}")
    try:                                                     # what the DISPATCHER says about this block's cells
        from .world import locate as Loc
        from .world.entrance import cell_to_block
        a2f = Loc.case_to_fields(game=args.game)
        trig = sorted((cell, c) for c, cells in Loc.case_to_cells(game=args.game).items()
                      for cell in cells if cell_to_block(cell[0], cell[1]) == (x, y))
        for (cx, cz, ev), c in trig:
            if c is None:
                print(f"  dispatcher trigger at cell ({cx},{cz}) event {ev}: no Byte[39] case (scripted event)")
                continue
            fs = " | ".join(((cond + ": ") if cond != "default" else "") + ("field %d" % f if f is not None else "(no warp)")
                            for cond, f in a2f.get(c, [])) or "(case has no dispatch arm)"
            print(f"  dispatcher trigger at cell ({cx},{cz}) event {ev} -> case {c}: {fs}")
        if not trig:
            print("  NO dispatcher trigger covers this block's cells -- event/area bits alone warp nowhere "
                  "(world-entrance authors the trigger)")
    except (RuntimeError, FileNotFoundError, ValueError):
        pass
    _world_apply_note()
    print("  TOPOGRAPH edits change WALKABILITY/encounters (the move gate reads "
          "the tile topograph). NOTE: --event/--area alone do NOT create a warp -- the destination comes from the "
          "world .eb object-0 trigger GetIP-keyed to the CELL position, and the tile's area bits are not read by "
          "dispatch at all. AREA edits are NOT cosmetic: area picks the encounter zone, camera place, the "
          "area-12 camera lock, spawn weather, the location labels and the beach search.")
    _world_coupling_note(minimap=False, encounters=True)
    return 0


def _cmd_world_mesh_export(args: argparse.Namespace) -> int:
    """Export block sub-mesh(es) to an OBJ for Blender mesh-surgery (splice a multi-block building / reshape / model)
    -- or, with --mod-folder / --part all, a read-only DEPLOYED-stack inspection with per-part materials."""
    from .world import blendio as BIO
    blocks = [tuple(b) for b in args.block]
    try:
        info = BIO.export_obj(blocks, disc=args.disc, part=args.part, lod=args.lod, out=args.out, game=args.game,
                              mod_folder=args.mod_folder)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"exported {len(info['blocks'])} block(s) {args.part} mesh -> {info['path']}  "
          f"({info['verts']} verts, {info['tris']} tris; WORLD coords, Y-up; source: {info['source']})")
    if len(info.get("written", [])) > 1:
        print(f"  materials: {', '.join(info['parts'])} -> " + ", ".join(
              str(w) for w in info["written"][1:]))
    if args.part == "all" or args.mod_folder:
        print("  READ-ONLY inspection (the human-eye instrument; the offline raster is `world-render`). "
              "Rebuild lanes: object edits -> world-mesh-build; terrain -> world-terrain/world-transplant.")
    elif args.part == "terrain":
        print("  for LOOKING only -- the terrain rebuild lane is CLOSED (uniform-IDALL trap); reshape with "
              "world-terrain, carry with world-transplant.")
    else:
        print(f"  edit in Blender (default OBJ axes), then: world-mesh-build <obj> --into-block X Y "
              f"--part {args.part} --mod-folder <mod>")
    return 0


def _parse_tile_spec(spec: str) -> tuple:
    """``TOPO:VARIANT`` -> ``(topo, variant)``; shared by world-mesh-build and world-entrance --tile."""
    try:
        t, v = spec.split(":")
        return (int(t), int(v))
    except ValueError:
        raise ValueError("--tile must be TOPOGRAPH:VARIANT (e.g. 52:0); see `world-atlas-catalog`") from None


def _parse_tile_uv_spec(spec: str) -> tuple:
    """``Umin,Vmin,Umax,Vmax`` -> a 4-float tuple; shared by world-mesh-build and world-entrance --tile-uv."""
    try:
        uv = tuple(float(x) for x in spec.split(","))
    except ValueError:
        uv = ()
    if len(uv) != 4:
        raise ValueError("--tile-uv must be umin,vmin,umax,vmax (from `world-atlas-add-tile`)")
    return uv


def _cmd_world_mesh_build(args: argparse.Namespace) -> int:
    """Rebuild an edited OBJ into a block's loose .ff9mesh override + deploy (Object=building; IDALL stamped uniform)."""
    from .world import blendio as BIO
    try:
        tile = _parse_tile_spec(args.tile) if args.tile else None
        tile_uv = _parse_tile_uv_spec(args.tile_uv) if args.tile_uv else None
        if args.idall is not None and not 0 <= args.idall <= 0xFFFF:
            raise ValueError("--idall must be 0..65535 (the raw 16-bit tangent.x IDALL)")
        info = BIO.build_from_obj(args.obj, into_block=tuple(args.into_block), mod_folder=args.mod_folder,
                                  disc=args.disc, part=args.part, lod=args.lod, topograph=args.topograph,
                                  idall=args.idall, at=(tuple(args.at) if args.at else None), seat=args.seat,
                                  keep_block=args.keep_block, texture=args.texture, tile=tile, tile_uv=tile_uv,
                                  game=args.game, skip_mirror=args.skip_mirror)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    bx, by = info["into_block"]
    from .world.extract import decode_id
    d = decode_id(info["idall"])
    stamp = (f"IDALL {info['idall']} (0x{info['idall']:04X} = event {d['event']}, area {d['area']}, "
             f"topo {d['topograph']}, flags {d['flags']})" if args.idall is not None
             else f"topograph {args.topograph}")
    print(f"built {args.part} override for block[{bx}][{by}] "
          f"({info['verts']} verts, {info['tris']} tris, {stamp}) -> {info['dest']}")
    if info.get("degenerate_tris"):
        print(f"  Warning: {info['degenerate_tris']} DEGENERATE (zero-area) triangle(s) in the build -- harmless to "
              f"the renderer but dead weight; clean them in Blender (Mesh > Clean Up > Degenerate Dissolve).")
    if info["idall"] in (4078, 4088, 2040):
        print("  ⓘ RENDER-ONLY stamp: WMPhysics.Raycast skips this id, so the mesh is walk-through and cannot "
              "shadow an entrance trigger. Sky-cast placement (spawn/arrive) still hits it -- keep it clear of those.")
    if info.get("replaced_stock_tris") and not args.keep_block:
        print(f"  Warning: this REPLACED the block's stock {args.part} mesh ({info['replaced_stock_tris']} tris -- e.g. "
              f"trees/bridges/town). Re-run with --keep-block to append instead of replace.")
    if args.texture:
        print(f"  textured UV-less faces from the learned {args.part} atlas palette"
              f"{' (applied)' if info.get('textured') else ' (nothing to stamp -- OBJ already has UVs)'}")
    _world_apply_note(extra="(Object mesh drives render + walkmesh; topo 59 = impassable blocker.)")
    return 0


def _cmd_world_texture_palette(args: argparse.Namespace) -> int:
    """Inspect the learned atlas UV palette (topograph -> donor tiles) used by `world-mesh-build --texture`."""
    from .world import palette as PAL
    try:
        pal = PAL.build_palette(disc=args.disc, part=args.part, max_blocks=args.max_blocks,
                                cache=not args.no_cache, game=args.game)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if not pal:
        print(f"no {args.part} UV palette found for disc {args.disc} (no blocks with UVs?)", file=sys.stderr)
        return 2
    print(f"{args.part} atlas UV palette (disc {args.disc}): topograph -> #distinct tiles, #donor faces, modal tile")
    for topo, ntiles, nfaces, modal in PAL.palette_summary(pal):
        m = "  ".join(f"({u:.3f},{v:.3f})" for u, v in modal) if modal else "-"
        print(f"  topo {topo:2}: {ntiles:4} tiles  {nfaces:5} faces   modal {m}")
    return 0


def _cmd_world_atlas_extract(args: argparse.Namespace) -> int:
    """Extract the shared overworld texture atlas (res(1_24)_terrain/_objects) to a PNG -- for previewing or
    repainting (drop the repainted PNG back via `world-atlas-reskin` for a no-DLL HD reskin). Default = the atlas
    the ENGINE renders (a loose HD mod override like Moguri's when one is stacked); --source bundle = vanilla."""
    from .world import atlas as A
    try:
        dest = A.extract_atlas(args.part, out=args.out, game=args.game, source=args.source)
        kind, loose = A.resolve_atlas_source(args.part, game=args.game) if args.source == "engine" \
            else ("bundle", None)
    except (ValueError, ConfigError, FileNotFoundError, ImportError) as e:
        print(str(e), file=sys.stderr)
        return 2
    from PIL import Image
    with Image.open(dest) as im:
        w, h = im.size
    src = f"loose override {loose}" if kind == "loose" else "the vanilla p0data bundle"
    print(f"extracted the {args.part} atlas ({w}x{h}, from {src}) -> {dest}")
    return 0


def _cmd_world_atlas_catalog(args: argparse.Namespace) -> int:
    """Render a visual tile CATALOG (contact sheet): each topograph's real donor tiles as labeled thumbnails, so you
    pick a look by eye and pass `world-mesh-build --tile TOPO:VARIANT`."""
    from .world import atlas as A
    try:
        dest = A.tile_catalog(args.part, disc=args.disc, out=args.out, per_topo=args.per_topo, game=args.game)
    except (ValueError, ConfigError, FileNotFoundError, ImportError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"wrote the {args.part} tile catalog -> {dest}")
    print("  pick a tile by its TOPO:VARIANT label, then: world-mesh-build <obj> ... --tile TOPO:VARIANT")
    return 0


def _cmd_world_terrain(args: argparse.Namespace) -> int:
    """Reshape walkable overworld terrain (raise/lower/flatten a hill, or a ridge/valley) by deforming the ground mesh
    across every block it touches. No DLL (loose Terrain override via s34); apply via the world-scene reload."""
    from .world import terrain as T
    at = seg = None
    if args.at:
        at = tuple(args.at)
    if args.ridge:
        seg = ((args.ridge[0], args.ridge[1]), (args.ridge[2], args.ridge[3]))
    amount = None
    if args.raise_h is not None:
        amount = abs(args.raise_h)
    elif args.lower is not None:
        amount = -abs(args.lower)
    try:
        summary = T.reshape(args.mod_folder, at=at, seg=seg, radius=args.radius, amount=amount,
                            flatten=args.flatten, height=args.height, disc=args.disc, falloff=args.falloff,
                            game=args.game, dry_run=args.dry_run, skip_mirror=args.skip_mirror,
                            target_disc=args.target_disc, allow_steep=args.allow_steep, fresh=args.fresh,
                            allow_overwrite=args.allow_overwrite, seam_taper=args.seam_taper,
                            allow_entrances=args.allow_entrances, form=args.form,
                            when=getattr(args, "when", None))
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        _terrain_report_json(args, at, refused=e)
        return 2
    code = _report_reshape(summary, dry_run=args.dry_run)
    if code == 0:
        _print_set_by(_story_set_by(args, summary.get("when")))
    _terrain_report_json(args, at, summary=summary, nothing=code != 0)
    return code


def _terrain_report_json(args, at, *, summary=None, refused=None, nothing=False) -> None:
    """``world-terrain --report-json``: the reshape's verdict as data, beside the unchanged printed text (the World
    tab's Reshape card reads it). A refusal carries its gate and, where the gate knows one, the place."""
    path = getattr(args, "report_json", None)
    if not path:
        return
    import json
    from pathlib import Path
    out = {"ok": refused is None and not nothing, "dry_run": bool(args.dry_run),
           "center": list(at) if at else None, "blocks": [], "written": [], "report": None, "refused": None}
    if summary is not None:
        walk = summary.get("walkability") or {}
        steep = max((w["max_slope_deg"] for w in walk.values()), default=0.0)
        out.update(blocks=[b["block"] for b in summary["blocks"]],
                   report={"op": summary["op"], "radius": summary["radius"],
                           "moved": sum(b["moved"] for b in summary["blocks"]),
                           "pinned": summary.get("pinned", 0), "max_slope_deg": steep,
                           "flank_warn": any(w["flank_warn"] for w in walk.values()),
                           "flatten_height": summary.get("flatten_height"),
                           "stacked_on": len(summary.get("stacked_on") or ()),
                           "skipped_sea": len(summary.get("skipped_sea") or ()),
                           "entrances": summary.get("entrances")})
        if summary.get("when") is not None:      # story terrain (--when): what switches, and whether disc 4 did too
            mirror = summary.get("mirror") or {}
            replay = mirror.get("replay") if isinstance(mirror, dict) else None
            out["report"].update(when=summary["when"], arms=summary.get("arms") or [],
                                 disc4=None if replay is None else ("refused" not in replay),
                                 set_by=_story_set_by(args, summary["when"]))
        if nothing:
            out["refused"] = {"gate": "ground", "detail": "", "where": [],
                              "message": "nothing moved: the disc holds no corner of the ground (a reshape moves "
                                         "the land's own corners, and open sea has none). Widen the radius or move "
                                         "the centre onto land"}
    if refused is not None:
        # the card's banner says it plainly; the verb's full text is what was printed (and is kept as "text")
        plain = refused.plain() if hasattr(refused, "plain") else str(refused)
        out["refused"] = {"gate": getattr(refused, "gate", "error"), "message": plain.rstrip("."), "detail": "",
                          "text": str(refused), "where": [list(w) for w in getattr(refused, "where", ())][:24]}
    Path(path).write_text(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
                          encoding="utf-8")


def _report_reshape(summary: dict, *, dry_run: bool) -> int:
    """The receipt of a :func:`ff9mapkit.world.terrain.reshape` (world-terrain, and world-deploy --form 2)."""
    verb = "would reshape" if dry_run else "reshaped"
    what = f"{summary['place']}'s FORM-2 ground (Terrain2)" if summary.get("form") == 2 else "terrain"
    print(f"{verb} {what} ({summary['op']}, radius {summary['radius']}) across {len(summary['blocks'])} block(s):")
    _print_stack_notes(summary)
    _print_stitch(summary)
    _print_entrances(summary)
    for b in summary["blocks"]:
        walk = summary.get("walkability", {}).get(str(b["block"]))
        note = ""
        if walk:
            note = f"; steepest edge {walk['max_slope_deg']} deg"
            if walk["one_way_wall"]:
                note += " -- ONE-WAY WALL allowed (--allow-steep): descendable, unclimbable"
            elif walk["flank_warn"]:
                note += " (above the 28.6-deg grass-look p99: the ground texture will stretch)"
        print(f"  block {tuple(b['block'])}: moved {b['moved']} verts{note}")
    if summary["skipped_sea"]:
        print(f"  (skipped {len(summary['skipped_sea'])} sea/no-terrain block(s): {summary['skipped_sea']})")
    if not summary["blocks"]:
        print("  nothing moved -- check --at/--radius (is the spot on land, in range?)", file=sys.stderr)
        return 2
    if summary.get("form") == 2:
        print(f"  form 2 shows only while {summary['place']} has switched; its form-1 ground is untouched (run the "
              f"same edit without --form 2 to change that one too)")
    if summary.get("when") is not None:
        arms = summary.get("arms") or []
        print(f"  {'would arm' if dry_run else 'armed'} {len(arms)} cell(s) to switch when {summary['when']}"
              f"{': ' + ', '.join(str(tuple(c)) for c in arms) if arms else ' (every one held it already)'}"
              f" -- needs the custom engine (patch s92); stock Memoria shows the form-1 ground always")
    if not dry_run:
        _world_apply_note(extra="Reshaping keeps the stock texture + walkability (single surface = walkable).")
        _world_coupling_note(encounters=False)
    return 0


def _parse_cells(spec: str):
    """Parse a ``"x,y;x,y;..."`` (or whitespace-separated) cell list into ``[(x,y), ...]``. Also accepts a rectangular
    range ``"x0-x1,y0-y1"`` -> every cell in the box (a coast-to-island bridge / a small landmass)."""
    cells = []
    for tok in spec.replace(" ", ";").split(";"):
        tok = tok.strip()
        if not tok:
            continue
        xs, ys = tok.split(",")
        xr = [int(v) for v in xs.split("-")]
        yr = [int(v) for v in ys.split("-")]
        for x in range(min(xr), max(xr) + 1):
            for y in range(min(yr), max(yr) + 1):
                cells.append((x, y))
    # de-dup, keep order
    seen, out = set(), []
    for c in cells:
        if c not in seen:
            seen.add(c); out.append(c)
    return out


def _cmd_world_reclaim(args: argparse.Namespace) -> int:
    """RECLAIM ocean cells as walkable LAND (Path D -- new continent). Synthesizes a fresh flat, textured, walkable
    terrain override for each sea cell; the custom engine's s34 divert renders it as land. Apply via the world-scene reload."""
    from .world import terrain as T
    try:
        cells = _parse_cells(args.cells)
        if not cells:
            print("no cells parsed -- give e.g. --cells '2,5;3,5' or a range '2-4,5-6'", file=sys.stderr)
            return 2
        summary = T.reclaim(args.mod_folder, cells=cells, disc=args.disc, profile=args.profile,
                            topograph=args.topograph, seg=args.seg, height=args.height, beach=args.beach,
                            shore_topo=args.shore_topo, rim_run=args.rim_run, game=args.game, dry_run=args.dry_run,
                            skip_mirror=args.skip_mirror, target_disc=args.target_disc,
                            all_sea_target=args.all_sea_target, allow_overwrite=args.allow_overwrite,
                            area=args.area)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    verb = "would reclaim" if args.dry_run else "reclaimed"
    print(f"{verb} {len(summary['cells'])} ocean cell(s) as walkable land "
          f"(disc {summary['disc']}, profile {summary['profile']}):")
    for c in summary["cells"]:
        edges = f", {c['water_edges']} water edge(s)" if "water_edges" in c else ""
        print(f"  cell {tuple(c['cell'])}: {c['tris']} tris / {c['verts']} verts{edges}")
    print(f"  + per cell, hidden {'/'.join(summary['blanked'])} stubs: the fallback donor Block[12][10]'s "
          f"water never rides under the land")
    if summary.get("area"):
        _print_minted_area(summary["area"])
    for w in summary.get("warnings", []):
        print(f"  !! WARNING: {w}")
    if not args.dry_run:
        _world_apply_note(needs="the CUSTOM engine (s34 ocean->land divert)")
        _world_coupling_note(encounters=True)
        print("  A lone cell is an ISLAND -- reach it via the debug menu (~)->World->Teleport, or bridge from the coast with more cells.")
    return 0


def _cmd_world_coast(args: argparse.Namespace) -> int:
    """FAITHFUL coast (Path D): place a REAL FF9 coastal block at target ocean cells -- copy its terrain + write the
    Donor.txt sidecar so the engine renders that block's animated beach/sea/foam. `--list` browses coastal donors."""
    from .world import terrain as T
    from .world import extract as X
    if args.list:
        try:
            donors = X.list_coastal_donors(disc=args.disc, game=args.game, beach_only=not args.all_coasts)
        except (ValueError, ConfigError, FileNotFoundError) as e:
            print(str(e), file=sys.stderr)
            return 2
        kind = "coastal" if args.all_coasts else "beach"
        print(f"{len(donors)} real {kind} donor block(s) on disc {args.disc} (x,y -> sub-meshes) -- pick one for --donor:")
        for (x, y), subs in donors.items():
            print(f"  {x},{y}: {', '.join(subs)}")
        print("  (18,15) is the proven donor. Copy its coast to an ocean cell: world-coast --cells X,Y --donor 18,15")
        return 0
    if not args.cells or not args.donor:
        print("give --cells and --donor (or --list to browse donors)", file=sys.stderr)
        return 2
    try:
        cells = _parse_cells(args.cells)
        dx, dy = (int(v) for v in args.donor.split(","))
        # warn (don't block) if the donor isn't a coastal block -- it'll render land but no beach/foam
        try:
            coastal = X.list_coastal_donors(disc=args.disc, game=args.game, beach_only=False)
            if (dx, dy) not in coastal:
                print(f"  note: donor ({dx},{dy}) has no beach/sea sub-mesh -- it renders land but NO beach/foam "
                      f"(use --list for real coast donors)", file=sys.stderr)
        except Exception:  # noqa: BLE001 -- donor-quality warning is best-effort
            pass
        summary = T.coast(args.mod_folder, cells=cells, donor=(dx, dy), disc=args.disc, game=args.game,
                          dry_run=args.dry_run, skip_mirror=args.skip_mirror,
                          target_disc=getattr(args, "target_disc", None),
                          allow_overwrite=args.allow_overwrite)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    verb = "would place" if args.dry_run else "placed"
    print(f"{verb} real coast (donor block {tuple(summary['donor'])}) at {len(summary['cells'])} cell(s):")
    for c in summary["cells"]:
        print(f"  cell {tuple(c['cell'])}: {c['tris']} tris / {c['verts']} verts + Donor.txt")
    if not args.dry_run:
        _world_apply_note(needs="the custom engine (per-cell coastal donor)")
        _world_coupling_note(encounters=True)
    return 0


def _cmd_world_rim_retile(args: argparse.Namespace) -> int:
    """world-rim-retile -- terminate a carried island's cropped shallow ring."""
    from .world import rimretile as RR
    cells = _parse_cells(args.cells)
    dx, dy = (int(v) for v in args.donor.split(","))
    nx, ny = (int(v) for v in args.size.lower().split("x"))
    donors = [(dx + i, dy + j) for j in range(ny) for i in range(nx)]
    rep = RR.rim_retile(args.mod_folder, cells, donors, disc=args.disc,
                        target_disc=args.target_disc, game=args.game,
                        apply=not args.dry_run, skip_mirror=args.skip_mirror)
    if rep.get("refused"):
        raise ConfigError(f"rim-retile refused: {rep['refused']}")
    b, a = rep["before"], rep["after"]
    print(f"rim-retile: {rep['variants']} verbatim donor variants, "
          f"passes={rep['passes']} ({rep['quads']} quad re-tiles)")
    print(f"  HARD SEAMS (uv under-covers the deep it faces): {b['under']} -> {a['under']}")
    print(f"  soft over-cover (a transition facing shallow):  {b['over']} -> {a['over']}"
          f"   of {a['tiles']} rim tiles")
    if a["under"]:
        print("  !! WARNING: hard seams remain -- review in-game before shipping")
    # THE NEIGHBOUR-FACING GATE: seam_report scores a tile against its own geometry; these two
    # ask the NEIGHBOUR and the SHAPE. Stock disc 1 ships 6 contradicting edges in 60,689 (0.010%)
    # and not one is sea5|sea5, so anything here is off-language -- it is what the owner reads as
    # a "mis-aligned edge" (rimretile._PINCH_PREFS, the 2026-08-05 east-frame round).
    ed = rep.get("edges_disagreeing") or {}
    print(f"  CONTRADICTING EDGES (one side paints deep, the other shallow): "
          f"{ed.get('before', '?')} -> {ed.get('after', '?')}")
    for c in (rep.get("contradictions") or [])[:12]:
        (bx, by, i, j), d, here, there = c
        print(f"     !! ({bx},{by}) cell ({i},{j}) -{d}-> {here} | {there}"
              f"   world x={bx * 64 + i * 4} z={-by * 64 - j * 4}")
    for cell, ds in (rep.get("unpaintable") or [])[:12]:
        print(f"     !! UNPAINTABLE {cell} geo={ds} -- a one-cell-wide shallow strip; no wang "
              f"tile serves it. Let the deep CLOSE over it (repartition to Sea4).")
    if rep.get("dry_run"):
        print("  dry run -- nothing written")
    else:
        td = args.disc if args.target_disc is None else args.target_disc
        print(f"  wrote {len(rep['written'])} file(s); .prerim backups kept"
              + (" (Disc1 only: after restoring them, re-run world-mirror so Disc4 follows)" if td == 1 else ""))
        _world_apply_note()
        _world_coupling_note()
    return 0


def _note_disc4(args, outcome: str) -> None:
    """Disc 1's ``--report-json`` gains the disc-4 preview's outcome -- ``copies``, ``replays``, ``refuses`` or
    ``unchecked`` -- so a card says what its two-call Accept will do (review of the perf commits, J3)."""
    path = getattr(args, "report_json", None)
    if not path:
        return
    import json
    from pathlib import Path
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    doc["disc4"] = outcome
    Path(path).write_text(json.dumps(doc, indent=1), encoding="utf-8")


def _preview_disc4(args: argparse.Namespace, cells, cmd, what: str, keeps: str) -> None:
    """A disc-1 dry run says what the deploy will do on disc 4 (THE DISC-4 REPLAY): copy the edit where disc 4's real
    cells are the same, else re-run ``cmd`` there -- and then whether that replay passes its own gates, so an edit
    disc 4 cannot take is named before anything is written."""
    from .world import discmirror as DM
    if args.skip_mirror or args.disc != 1:
        return
    try:
        whys = {c: DM.copy_refusal(c, src_disc=1, dst_disc=4, game=args.game) for c in cells}
    except ValueError as e:
        print(f"disc 4: not checked ({e})")
        _note_disc4(args, "unchecked")
        return
    differ = {c: w for c, w in whys.items() if w}
    if not differ:
        print(f"disc 4: the deploy copies this edit there (disc 4's real cell{'s are' if len(cells) > 1 else ' is'} "
              f"the same)")
        _note_disc4(args, "copies")
        return
    why = (next(iter(differ.values())) if len(cells) == 1 else
           f"{len(differ)} of the {len(cells)} blocks differ across discs ({', '.join(map(str, sorted(differ)))})")
    print(f"disc 4: {why} -- the deploy re-runs this {what} on disc 4's own ground. Its dry run:")
    sys.stdout.flush()                         # its refusal goes to stderr: keep it below this line
    ns = argparse.Namespace(**{**vars(args), "disc": 4, "skip_mirror": DM.REPLAY, "dry_run": True,
                               "disc4_preview": True, "report_json": None})   # the report is disc 1's: the first
    #                                    call decides, as the World tab's two-call Accept does (PERF.md defect 2)
    try:
        code = cmd(ns)
    except Exception as e:                       # noqa: BLE001 -- disc 1's verdict stands; disc 4 is unknown
        print(f"disc 4: !! the replay could not be checked ({type(e).__name__}: {e})")
        _note_disc4(args, "unchecked")
        return
    if code == 0:
        print("disc 4: the replay passes its gates -- the deploy edits both discs")
        _note_disc4(args, "replays")
    else:
        print(f"disc 4: !! the replay REFUSES there (above) -- the deploy edits disc 1 only; disc 4 keeps {keeps}")
        _note_disc4(args, "refuses")


def _preview_disc4_morph(args: argparse.Namespace, cell) -> None:
    """An ``--in-place`` morph's disc-4 preview (:func:`_preview_disc4`)."""
    _preview_disc4(args, [cell], _cmd_world_transplant, "morph", "its stock coast in this cell")


def _gate_line(g: dict) -> str:
    def fmt(v):
        if isinstance(v, float):
            return f"{v:.6g}"
        if isinstance(v, (list, tuple)):
            return "[" + ",".join(fmt(x) for x in v) + "]"
        return str(v)
    detail = "  ".join(f"{k}={fmt(v)}" for k, v in g.items() if k not in ("gate", "ok", "where"))
    return f"GATE {g['gate']}: {detail} -> {'ok' if g['ok'] else 'FAIL'}"


def _sink_report_json(args, at, *, s=None, refused=None) -> None:
    """``world-sink --report-json``: the verdict as data, beside the unchanged printed text (the World tab's sink
    card reads it). A refusal names its gates and the middles of the blocks they fail in."""
    path = getattr(args, "report_json", None)
    if not path:
        return
    import json
    from pathlib import Path
    out = {"ok": False, "dry_run": bool(args.dry_run), "disc": args.disc, "at": list(at), "blocks": [],
           "written": [], "report": None, "refused": None}
    if s is not None:
        failing = [(b, g) for b, r in sorted(s.get("per_block", {}).items()) for g in r.get("gates", ())
                   if not g.get("ok")]
        out.update(ok=bool(s.get("clean")), blocks=[list(b) for b in s.get("blocks", ())],
                   written=[str(p) for p in s.get("deployed", ())],
                   report={k: s.get(k) for k in ("land_tris", "land_u2", "max_y", "tiles", "fill", "bands",
                                                 "shore_tris", "entrance_tris", "members", "building")})
        if not s.get("clean"):
            def mid(b):
                bx, by = (int(v) for v in str(b).split(","))
                return [64.0 * bx + 32.0, -(64.0 * by + 32.0)]
            out["refused"] = {"gate": failing[0][1].get("gate", "error") if failing else "error",
                              "message": "NOT CLEAN -- nothing written: " + ", ".join(
                                  sorted({g.get("gate", "?") for _b, g in failing})),
                              "detail": "", "where": [mid(b) for b in sorted({b for b, _g in failing})]}
    if refused is not None:
        out["refused"] = {"gate": getattr(refused, "gate", "error"), "message": str(refused), "detail": "",
                          "where": [list(p) for p in getattr(refused, "where", [])] or [list(at)]}
    Path(path).write_text(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
                          encoding="utf-8")


def _cmd_world_sink(args: argparse.Namespace) -> int:
    """LAND -> SEA: sink a whole REAL island into open water, in place (``transplant.sink``)."""
    from .world import discmirror as DM, transplant as TR

    def bands(b):
        return ", ".join(f"{p} {n}" for p, n in b.items() if n) or "none"

    def building(b):
        return ", ".join(f"{n} {p}" for p, n in b.items())
    if args.list:
        print(f"scanning disc {args.disc} for islands a sink takes (a few minutes)...")
        rows = TR.sink_candidates(disc=args.disc, game=args.game)
        ok = [r for r in rows if r["ok"]]
        print(f"{len(ok)} of {len(rows)} islands (land within 9 blocks that water meets) can sink:")
        for r in ok:
            how = ("its land only, its neighbours kept (its water joins theirs)" if r.get("fill") == "footprint"
                   else f"re-banded: {bands(r['bands'])}")
            print(f"  {r['land_u2']:8.1f} u2  up to y {r['max_y']:5.2f}  blocks {' '.join(map(str, r['blocks']))}  "
                  f"{how}{'  (and its beach water)' if r['shore_tris'] else ''}"
                  + (f"  (and its building: {building(r['building'])} tris)" if r.get("building") else "")
                  + (f"  !! {r['entrance_tris']} entrance tris: needs --allow-entrances" if r.get("entrance_tris")
                     else "") + "\n"
                  f"      py -m ff9mapkit world-sink --mod-folder <F> --at {r['at'][0]} {r['at'][1]}")
        for r in rows:
            if not r["ok"]:
                print(f"  refused {r['land_u2']:8.1f} u2 at ({r['at'][0]}, {r['at'][1]}): {r['why']}")
        seen = set()
        clusters = [r for r in rows if r.get("cluster") and r["cluster"]["ok"]]
        if clusters:
            print("with --cluster (the island and every island its water joins, sunk together):")
        for r in clusters:
            key = tuple(sorted(tuple(b) for b in r["cluster"]["blocks"])), len(r["cluster"]["members"])
            if key in seen:
                continue
            seen.add(key)
            print(f"  {len(r['cluster']['members'])} islands over blocks "
                  f"{' '.join(str(tuple(b)) for b in r['cluster']['blocks'])}\n"
                  f"      py -m ff9mapkit world-sink --mod-folder <F> --at {r['at'][0]} {r['at'][1]} --cluster")
        return 0
    if args.at is None or not args.mod_folder:
        print("world-sink needs --mod-folder F and --at WX WZ (a point on the island), or --list", file=sys.stderr)
        return 2
    at = (float(args.at[0]), float(args.at[1]))

    # THE DISC-4 REPLAY: where disc 4's blocks differ, this same command runs again there, on disc 4's own island
    def replay(d):
        sys.stdout.flush()
        ns = argparse.Namespace(**{**vars(args), "disc": d, "skip_mirror": DM.REPLAY, "report_json": None})
        if _cmd_world_sink(ns) != 0:
            raise ValueError(f"world-sink --disc {d} refused the same island (see above)")
    try:
        s = TR.sink(args.mod_folder, at, disc=args.disc, game=args.game, dry_run=args.dry_run,
                    skip_mirror=args.skip_mirror, fresh=args.fresh, allow_overwrite=args.allow_overwrite,
                    allow_entrances=args.allow_entrances, replay=replay, cluster=args.cluster)
    except (ValueError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        _sink_report_json(args, at, refused=e)
        return 2
    _sink_report_json(args, at, s=s)
    print(f"SINK, disc {args.disc}: the island at ({at[0]}, {at[1]}) -- {s['land_tris']} land tris, {s['land_u2']} u2, "
          f"up to y {s['max_y']}, over block(s) {' '.join(str(tuple(b)) for b in s['blocks'])}")
    if s.get("members"):
        print(f"  a cluster of {len(s['members'])} islands, sunk together: "
              + ", ".join(f"({q[0]}, {q[1]})" for q in s["members"]))
    if s.get("fill") == "footprint":
        print(f"  the whole-tile sink cannot take it ({s.get('joined') or 'its water runs on past its coast'}): the "
              f"island alone goes, and every water tri round it and every neighbour stays")
        print(f"  its footprint over {s['tiles']} 4u cells becomes water -- {s['cells_whole']} whole cells re-tiled "
              f"({bands(s['bands'])}), {s['cells_partial']} part-cells carrying on the water beside them "
              f"({s['fill_tris']} tris); {s['split_tris']} kept water tris split where a 4u line crosses the old "
              f"coast; {s['keel_to_open']} near-shore tris turned open water")
    else:
        print(f"  {s['tiles']} 4u tiles re-tiled as open water -- {bands(s['bands'])} tiles ({s['fill_tris']} tris, "
              f"area {s['fill_area']}), {s['sea_replaced']} coastal water tris replaced, {s['edge_welds']} edge "
              f"weld(s), {s['keel_to_open']} near-shore tris turned open water")
    if s["shore_tris"]:
        print(f"  {s['shore_tris']} tris of the island's own beach water (sea1/sea2) go with it")
    if s.get("building"):
        print(f"  its building goes with it: {building(s['building'])} tris"
              + (f"; the hole(s) it plugged ({s['plug_u2']} u2) become water too" if s.get("plug_tris") else ""))
    if s["entrance_tris"]:
        print(f"  !! {s['entrance_tris']} entrance tris on the island" + (" and its building" if s.get("building") else "")
              + (": dropped (--allow-entrances), so that entrance never fires again" if args.allow_entrances else ""))
    for b, r in sorted(s["per_block"].items()):
        print(f"  block ({b}):")
        _print_stack_notes(r)
        for g in r["gates"]:
            print("    " + _gate_line(g))
    if not s["clean"]:
        print("NOT CLEAN -- nothing written", file=sys.stderr)
        return 2
    if args.dry_run:
        if getattr(args, "disc4_preview", False):
            return 0                       # the disc-1 dry run that asked says what this one means
        print("dry run: gates CLEAN -- re-run without --dry-run to deploy")
        _preview_disc4(args, [tuple(int(v) for v in b.split(",")) for b in s["per_block"]], _cmd_world_sink, "sink",
                       "its own ground there")
        return 0
    print("deployed:")
    for q in s["deployed"]:
        print("  " + q)
    _world_apply_note(needs="the CUSTOM engine (s34)", extra="revert = delete the deployed files.")
    print("  !! A save standing on the island loads onto open water: move such saves off it first. The big map still "
          f"draws the island until `world-minimap --mod-folder {args.mod_folder}` takes it off (and relaunch).")
    return 0


def _morph_report_json(args, *, summary=None, refused=None) -> None:
    """``world-transplant --report-json``: the verdict as data (an in-place morph's or a carry's), beside the
    unchanged printed text. A refusal names its failing gates; where they fail is the cell (its middle), the card's
    mark."""
    path = getattr(args, "report_json", None)
    if not path:
        return
    import json
    from pathlib import Path
    bx, by = (int(v) for v in str(args.cell).split(","))
    # every target block (a multi-block carry fills its whole rect, which turns with --rot): the World tab's history
    # snapshots these cells before an Accept writes them, so a block missing here could not be undone
    nx, ny = (int(v) for v in str(getattr(args, "size", "1x1") or "1x1").lower().split("x"))
    tw, th = (nx, ny) if (int(getattr(args, "rot", 0) or 0) // 90) % 2 == 0 else (ny, nx)
    mid = [64.0 * (bx + tw / 2.0), -64.0 * (by + th / 2.0)]
    out = {"ok": False, "dry_run": bool(args.dry_run), "disc": args.disc, "cell": [bx, by],
           "blocks": [[(bx + i) % 24, by + j] for j in range(th) for i in range(tw)], "size": [nx, ny],   # labels (C23)
           "gates": [], "written": [], "refused": None}
    if summary is not None:
        bad = [g for g in summary.get("gates", ()) if not g.get("ok")]
        out.update(ok=bool(summary.get("clean")), gates=summary.get("gates", []),
                   written=[str(p) for p in summary.get("deployed", ())], touched=summary.get("touched"),
                   shift=summary.get("shift"), rot=summary.get("rot"), op=summary.get("op"),
                   grafted=summary.get("grafted") or [])          # (the parts the engine hosts: s178, rung C42)
        if bad:                                          # a gate that says where marks there (C16), else the middle
            where = [list(p) for g in bad for p in (g.get("where") or [])][:24]
            out["refused"] = {"gate": bad[0].get("gate", "error"), "detail": "", "where": where or [mid],
                              "message": "NOT CLEAN -- deploy refused: " + ", ".join(g.get("gate", "?") for g in bad)}
    if refused is not None:
        out["refused"] = {"gate": getattr(refused, "gate", "error"), "message": str(refused), "detail": "",
                          "where": [list(p) for p in getattr(refused, "where", [])] or [mid]}
    Path(path).write_text(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
                          encoding="utf-8")


def _cmd_world_transplant(args: argparse.Namespace) -> int:
    """VERBATIM island transplant: carry a complete real coastal block -- land + beach + the full Wang'd
    ocean, every sub-mesh -- to a custom ocean cell, with a 0-mod-4 in-cell shift + 90-degree rotation,
    offline-gated (placement census + weld audit + land fit) before any write."""
    from .world import transplant as TR

    def _fmt(v):
        if isinstance(v, float):
            return f"{v:.6g}"
        if isinstance(v, (list, tuple)):
            return "[" + ",".join(_fmt(x) for x in v) + "]"
        return str(v)

    if args.fresh and not args.in_place:
        print("--fresh re-reads a cell's own parts from stock: it applies to --in-place only", file=sys.stderr)
        return 2
    try:
        bx, by = (int(v) for v in args.cell.split(","))
        dx, dy = (int(v) for v in args.donor.split(","))
        snx, sny = (int(v) for v in args.size.lower().split("x"))
        shift = "auto" if args.shift.strip().lower() == "auto" \
            else tuple(float(v) for v in args.shift.split(","))
        strips = args.strips.strip().lower()
        if strips not in ("auto", "all", "none"):
            strips = tuple(d.strip() for d in args.strips.split(","))
        if args.in_place:
            # An in-place morph reads and writes ONE disc of the game's own map (disc 1, or disc 4 for its replay):
            # it has no separate target, so a --target-disc used to be ignored and the morph read and wrote the
            # game's own disc instead. Refuse both before anything is read (tests/test_world_inplace_guards.py).
            if args.target_disc is not None:
                raise ConfigError(
                    f"--in-place reshapes a coast of the game's own map where it stands, reading and writing the "
                    f"one disc it is given (--disc 1 or --disc 4); it cannot put the result on another disc, so "
                    f"--target-disc {args.target_disc} is not allowed with it. A blank world (disc 9) has no game "
                    f"coast to reshape.")
            if args.disc not in (1, 4):
                raise ConfigError(
                    f"--in-place reshapes a coast of the game's own map, which has two maps: disc 1's (discs 2 "
                    f"and 3 use it too) and disc 4's. Pass --disc 1 or --disc 4, not --disc {args.disc}.")
        # region grow cuts are census-validated with boundary fills + spill clips
        # auto-wired (the shared world-transplant/world-fuse core in transplant.py)
        tweaks, notes = TR.build_grow_tweaks(
            (dx, dy), (snx, sny),
            grow_cut=(args.grow_cut.split(",") if args.grow_cut else ()),
            grow_cut_z=(args.grow_cut_z.split(",") if args.grow_cut_z else ()),
            disc=args.disc, game=args.game)
        for n in notes:
            print(n)
        if getattr(args, "excise", False):
            ex_tweaks, ex_rep = TR.excise_plan(
                (dx, dy), (snx, sny), disc=args.disc, game=args.game,
                land_margin=args.land_margin)
            print(f"excise: assemblies={ex_rep['assemblies'][:6]} "
                  f"foreign={ex_rep['foreign']} dropped={ex_rep.get('dropped', {})} "
                  f"fill={ex_rep['fill_tris']} tris, weld_exact={ex_rep['weld_exact']}")
            if ex_rep.get("refused"):
                raise ConfigError(f"--excise refused: {ex_rep['refused']}")
            if not ex_tweaks:
                print("   (nothing crosses the frame -- the rect is already clean)")
            tweaks = list(tweaks) + list(ex_tweaks)
        # the cliff-coast morphs build their tweak sets from the donor bytes, every law
        # gate offline (coastmorph.py -- the in-game-proven bump/headland pair)
        if (args.cliff_bump or args.cliff_headland or args.cliff_bay or args.cliff_lobes
                or args.beach_bump or args.beach_rebuild or args.beach_reshape
                or args.beach_slide or args.strips_rebuild or args.sand_rebuild
                or args.cap_rebuild or args.beach_mint or args.band_convert):
            from .world import coastmorph as CM
            # The CLIFF verbs are REGION-CAPABLE: their window reads the whole rect and
            # frames against the REGION's outer boundary, so a coast crossing an interior
            # border is one window (adjacent stock blocks weld exactly there). The BEACH
            # verbs still use a single-cell window -- refuse those by name rather than
            # silently truncating them to the anchor cell, which is the failure mode the
            # old blanket guard existed to prevent.
            if (snx, sny) != (1, 1):
                singles = [n for n, v in (("--beach-bump", args.beach_bump),
                                          ("--beach-rebuild", args.beach_rebuild),
                                          ("--beach-reshape", args.beach_reshape),
                                          ("--beach-slide", args.beach_slide),
                                          ("--strips-rebuild", args.strips_rebuild),
                                          ("--sand-rebuild", args.sand_rebuild),
                                          ("--cap-rebuild", args.cap_rebuild),
                                          ("--beach-mint", args.beach_mint),
                                          ("--band-convert", args.band_convert)) if v]
                if singles:
                    raise ConfigError(
                        f"{', '.join(singles)} is single-cell v1 and would truncate to "
                        f"the anchor cell under --size. The CLIFF verbs "
                        f"(--cliff-bump/--cliff-headland/--cliff-bay/--cliff-lobes) are "
                        f"region-capable; drop --size for the beach verbs.")
            for spec, fn, region in ((args.cliff_bump, CM.cliff_bump, True),
                                     (args.cliff_headland, CM.cliff_headland, True),
                                     (args.cliff_bay, CM.cliff_bay, True),
                                     (args.beach_bump, CM.beach_bump, False),
                                     (args.beach_reshape, CM.beach_reshape, False),
                                     (args.beach_slide, CM.beach_slide, False)):
                if not spec:
                    continue
                s0, s1, sd = spec.split(":")
                p0 = tuple(float(v) for v in s0.split(","))
                p1 = tuple(float(v) for v in s1.split(","))
                kw = dict(disc=args.disc, game=args.game)
                if region:
                    kw["size"] = (snx, sny)
                tweaks = list(tweaks) + fn((dx, dy), p0, p1, float(sd), **kw)
            if args.beach_rebuild:
                s0, s1 = args.beach_rebuild.split(":")
                p0 = tuple(float(v) for v in s0.split(","))
                p1 = tuple(float(v) for v in s1.split(","))
                tweaks = list(tweaks) + CM.beach_rebuild(
                    (dx, dy), p0, p1, disc=args.disc, game=args.game)
            if args.strips_rebuild:
                tweaks = list(tweaks) + CM.strips_rebuild(
                    (dx, dy), disc=args.disc, game=args.game)
            if args.sand_rebuild:
                tweaks = list(tweaks) + CM.sand_rebuild(
                    (dx, dy), disc=args.disc, game=args.game)
            if args.cap_rebuild:
                tweaks = list(tweaks) + CM.cap_rebuild(
                    (dx, dy), disc=args.disc, game=args.game)
            if args.beach_mint:
                spec = args.beach_mint.strip().lower()
                wpart, _, lpart = spec.partition(":")
                w = None if wpart == "auto" else float(wpart)
                lnd = float(lpart) if lpart else None
                tweaks = list(tweaks) + CM.beach_mint(
                    (dx, dy), width=w, land=lnd, disc=args.disc, game=args.game)
            if args.band_convert:
                cspec, _, tpart = args.band_convert.strip().partition(":")
                ccx, ccz = (int(v) for v in cspec.split(","))
                tweaks = list(tweaks) + CM.band_convert(
                    (dx, dy), (ccx, ccz), tpart.strip().lower(),
                    disc=args.disc, game=args.game)
            if args.cliff_lobes:
                s0, s1, sd = args.cliff_lobes.split(":")
                p0 = tuple(float(v) for v in s0.split(","))
                p1 = tuple(float(v) for v in s1.split(","))
                tweaks = list(tweaks) + CM.cliff_lobes(
                    (dx, dy), p0, p1, [float(v) for v in sd.split(",")],
                    size=(snx, sny), disc=args.disc, game=args.game)
        # the SHORE tweaks (the productized island-B pattern): bank_lower +
        # virgin_mint ride any placement, single-cell or region -- each verb's
        # tweak block derives from its own spec coords (build_shore_tweaks)
        if args.bank_lower or args.virgin_mint:
            from .world import coastmorph as CM
            sh, sh_notes = CM.build_shore_tweaks(
                (dx, dy), (snx, sny),
                bank=(CM.parse_bank_lower_spec(args.bank_lower)
                      if args.bank_lower else None),
                mint=(CM.parse_virgin_mint_spec(args.virgin_mint)
                      if args.virgin_mint else None),
                disc=args.disc, game=args.game)
            for n in sh_notes:
                print(n)
            tweaks = list(tweaks) + sh
        # THE GROUND-FAMILY RETILE (the translation law over the whole carried block):
        # built from the donor's own bytes, every class byte-measured, strict gate
        if getattr(args, "ground", None):
            if args.in_place:
                raise ConfigError("--ground rides the transplant path, not --in-place "
                                  "(retiling a REAL cell in place is unstudied)")
            gt = TR.GroundRetile.for_donor((dx, dy), args.ground.strip().lower(),
                                           size=(snx, sny), strips=strips,
                                           extra=args.extra,
                                           disc=args.disc, game=args.game)
            print(f"ground retile {gt.src} -> {gt.dst}: sand anchors "
                  f"{[f'{s:.4f}->{d:.4f}' for (s, d) in gt.sand_anchors] or 'none'}; "
                  f"recover cells {sorted(gt.recover_cells) or 'none'} "
                  f"(budget {gt.recover_budget} tris); degenerate-sand guard "
                  f"{gt.expected.get('sand_degenerate_recovered', 0)} tris")
            tweaks = list(tweaks) + [gt]
        if args.in_place:
            if (bx, by) != (dx, dy):
                raise ConfigError("--in-place morphs the donor's own REAL cell: --cell "
                                  "must equal --donor")
            if not tweaks:
                raise ConfigError("--in-place needs at least one morph flag to apply")
            from .world import discmirror as DM

            # THE DISC-4 REPLAY (terrain study O2): where disc 4's real cell differs, this same command runs again
            # there -- every morph rebuilt from disc 4's own bytes, through the same gates -- instead of a copy
            def replay(d):
                sys.stdout.flush()
                ns = argparse.Namespace(**{**vars(args), "disc": d, "skip_mirror": DM.REPLAY, "report_json": None})
                if _cmd_world_transplant(ns) != 0:
                    raise ValueError(f"world-transplant --in-place --disc {d} refused the same morph (see above)")
            summary = TR.morph_in_place(args.mod_folder, cell=(bx, by), tweaks=list(tweaks),
                                        disc=args.disc, game=args.game,
                                        dry_run=args.dry_run, skip_mirror=args.skip_mirror,
                                        fresh=args.fresh, allow_overwrite=args.allow_mod_overwrite,
                                        allow_entrances=getattr(args, "allow_entrances", False),
                                        replay=replay, graft=getattr(args, "graft_parts", False))
        else:
            if getattr(args, "graft_parts", False):
                raise ConfigError("--graft-parts grafts a part onto a REAL block in place: it needs --in-place "
                                  "(a carried coast takes its parts from the Donor.txt prefab instead)")
            kw = dict(cell=(bx, by), donor=(dx, dy), rot=args.rot, shift=shift, strips=strips,
                      tweaks=tweaks, extra=args.extra, land_margin=args.land_margin, disc=args.disc,
                      game=args.game, census_samples=args.samples,
                      allow_mod_overwrite=args.allow_mod_overwrite,
                      allow_wang_seams=args.allow_wang_seams,
                      enforce_wang_carry=args.enforce_wang_carry,
                      allow_orphan_decals=args.allow_orphan_decals,
                      enforce_orphan_decals=args.enforce_orphan_decals,
                      redress_orphans=args.redress_orphans,
                      enforce_texture_gates=args.enforce_texture_gates,
                      allow_texture_gates=args.allow_texture_gates,
                      allow_tjunc=TR.load_tjunc_allow(args.allow_tjunc), dry_run=args.dry_run,
                      skip_mirror=args.skip_mirror, target_disc=args.target_disc,
                      all_sea_target=args.all_sea_target)
            if (snx, sny) == (1, 1):
                summary = TR.transplant(args.mod_folder, **kw)      # the byte-proven single-cell path
            else:
                summary = TR.transplant_region(args.mod_folder, size=(snx, sny), **kw)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        _morph_report_json(args, refused=e)
        return 2
    _morph_report_json(args, summary=summary)          # every op: the in-place morph and the carry alike
    if summary["op"] == "morph-in-place":
        print(f"IN-PLACE morph: real cell {tuple(summary['cell'])} "
              f"(touched parts: {', '.join(summary['touched'])})")
        if summary.get("grafted"):
            print(f"  grafted (engine patch s178, Graft.txt): {', '.join(summary['grafted'])}")
        _print_stack_notes(summary)
        for g in summary["gates"]:
            detail = "  ".join(f"{k}={_fmt(v)}" for k, v in g.items()
                               if k not in ("gate", "ok", "where"))
            print(f"  GATE {g['gate']}: {detail} -> {'ok' if g['ok'] else 'FAIL'}")
        if not summary["clean"]:
            print("NOT CLEAN -- deploy refused", file=sys.stderr)
            return 2
        if args.dry_run:
            if getattr(args, "disc4_preview", False):
                return 0                       # the disc-1 dry run that asked says what this one means
            print("dry run: " + _world_gate_headline(summary["gates"],
                  "gates CLEAN") + " -- re-run without --dry-run to deploy")
            _preview_disc4_morph(args, (bx, by))
            return 0
        print("deployed:")
        for q in summary["deployed"]:
            print("  " + q)
        _world_apply_note(needs="the CUSTOM engine (s34)", extra="revert = delete the deployed files.")
        _world_coupling_note(encounters=True)
        return 0
    sx, sz = summary["shift"]
    if summary["op"] == "transplant-region":
        (rnx, rny), (rtw, rth) = summary["size"], summary["tsize"]
        print(f"verbatim REGION transplant: donor rect {tuple(summary['donor'])}+{rnx}x{rny} -> "
              f"target rect {tuple(summary['cell'])}+{rtw}x{rth} (rot {summary['rot']} deg, "
              f"shift {sx:+g},{sz:+g}; tongue strips: {','.join(summary['strips']) or 'none'}; "
              f"coverage strips: {','.join(summary['coverage_strips']) or 'none'})")
    else:
        print(f"verbatim transplant: donor block {tuple(summary['donor'])} -> cell {tuple(summary['cell'])} "
              f"(rot {summary['rot']} deg, shift {sx:+g},{sz:+g}; tongue strips: "
              f"{','.join(summary['strips']) or 'none'}; coverage strips: "
              f"{','.join(summary['coverage_strips']) or 'none'})")
    print("  carried: " + "  ".join(f"{p}:{n}" for p, n in summary["carried"].items()))
    for key, meta in summary.get("cells", {}).items():
        blank = f"  blanked: {','.join(meta['blanked'])}" if meta["blanked"] else ""
        print(f"  cell {key}: donor prefab {tuple(meta['donor'])}  "
              + "  ".join(f"{p}:{n}" for p, n in meta["carried"].items()) + blank)
    if summary.get("blanked"):
        print(f"  blanked (all tris clipped away): {', '.join(summary['blanked'])}")
    for g in summary["gates"]:
        detail = "  ".join(f"{k}={_fmt(v)}" for k, v in g.items() if k not in ("gate", "ok", "warn", "where"))
        print(f"  GATE {g['gate']}: {detail} -> {'ok' if g['ok'] else 'FAIL'}")
        if g.get("warn") and g["gate"] == "wang-carry":
            dn, sn = g.get("incoherent_deep", 0), g.get("incoherent_shallow", 0)
            print(f"  !! WARNING {g['gate']}: {g.get('incoherent', '?')} cropped-Wang frame seam(s) on "
                  f"the carried rim ({dn} deep sea3/sea5, {sn} shallow sea1/sea2) -- shipping FF9 abuts "
                  f"neither mid nor shallow water to the deep ring, so review these in-game and re-tile "
                  f"the rim (`world-rim-retile` for sea3/sea5, the {{sea1,sea5}} ladder for sea1/sea2), or "
                  f"pass --enforce-wang-carry to refuse (--allow-wang-seams to silence).")
        if g.get("warn") and g["gate"] == "orphan-decals":
            print(f"  !! WARNING {g['gate']}: {g.get('n_orphans', '?')} orphaned transition-vocabulary "
                  f"decal(s) at cell(s) {g.get('cells')} -- a grass|desert or desert|dunes STRIPS "
                  f"fringe/straddle tile carried without the neighbourhood context that justifies it "
                  f"(a same-cell partner for straddle rows, the partner family within 2 cells for "
                  f"fringe rows), or with a topo byte breaking its own decal group's norm: "
                  f"{g.get('detail') or 'see cells above'}. Review in-game (a hard-edged ecotone seam) "
                  f"and either pass --redress-orphans to auto-fix to the wearing side's plain mains at "
                  f"build time (changes output bytes), or --enforce-orphan-decals to refuse "
                  f"(--allow-orphan-decals to silence).")
        if g.get("warn") and g["gate"] in ("tex-zero-uv", "tex-one-window", "tex-family-rect",
                                           "sea-plan"):
            print(f"  !! WARNING {g['gate']}: {g.get('detail') or 'see the gate row above'} -- the "
                  f"Rung-F UV/relief arc's own acceptance criteria (studies/overworld-topography, "
                  f"8 in-game rounds). Review in-game (a flat-sheet texture stain, a white atlas "
                  f"gutter, or a sea-plane defect) or pass --enforce-texture-gates to refuse "
                  f"(--allow-texture-gates to silence).")
    if not summary["clean"]:
        print("NOT CLEAN -- deploy refused (every gate must pass; iterate with --dry-run)", file=sys.stderr)
        return 2
    if args.dry_run:
        print("dry run: " + _world_gate_headline(summary["gates"],
              "gates CLEAN") + " -- re-run without --dry-run to deploy")
        return 0
    print("deployed:")
    for q in summary["deployed"]:
        print("  " + q)
    _world_apply_note(needs="the CUSTOM engine (s34 + Donor.txt)")
    _world_coupling_note(encounters=True)
    return 0


def _cmd_world_morphs(args: argparse.Namespace) -> int:
    """The coast window scanner: discovered morph windows + probed per-verb ceilings."""
    from .world import coastscan as CS
    verbs = tuple(v.strip() for v in args.verbs.split(",")) if args.verbs else None
    mod = args.mod_folder or "<MOD>"
    try:
        # the windows, their limits and their deploy lines are one disc's (tests/test_world_morphs_disc.py): the
        # lines run world-transplant --in-place, which takes the game's own two maps only
        if args.disc not in (1, 4):
            raise ConfigError(
                f"world-morphs scans a coast of the game's own map, which has two maps: disc 1's (discs 2 and 3 "
                f"use it too) and disc 4's. Pass --disc 1 or --disc 4, not --disc {args.disc}.")
        if args.block:
            bx, by = (int(v) for v in args.block.split(","))
            cells = [(bx, by)]
        elif getattr(args, "all", False):
            cells = [(x, y) for y in range(20) for x in range(24)]
        else:
            raise ConfigError("pass --block BX,BY or --all")
        total = 0
        for (bx, by) in cells:
            try:
                windows = CS.scan_block(bx, by, verbs=verbs, disc=args.disc,
                                        game=args.game)
            except Exception as e:                  # a corrupt/edge block never kills a sweep
                print(f"({bx},{by}): scan error -- {e}", file=sys.stderr)
                continue
            if windows:
                print(CS.format_catalog(windows, mod_folder=mod, disc=args.disc))
                total += len(windows)
            elif args.block:
                print(f"({bx},{by}): no beach or cliff windows found")
        if len(cells) > 1:
            print(f"-- {total} windows across the sweep")
    except (ValueError, ConfigError) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


def _cmd_world_beaches(args: argparse.Namespace) -> int:
    """Where a NEW beach can go on a real block (rung C42): the passing sites, each a ready-to-run command."""
    import json
    from pathlib import Path
    from .world import beachedit as BE
    from .world import beachscan as BS
    mod = args.mod_folder or "<MOD>"
    try:
        if args.disc not in (1, 4):
            raise ConfigError(
                f"world-beaches scans a coast of the game's own map, which has two maps: disc 1's (discs 2 and 3 "
                f"use it too) and disc 4's. Pass --disc 1 or --disc 4, not --disc {args.disc}.")
        bx, by = (int(v) for v in args.block.split(","))
        rows = BS.scan_block(bx, by, disc=args.disc, game=args.game, ok_only=not args.all_tries)
    except (ValueError, ConfigError) as e:
        print(str(e), file=sys.stderr)
        return 2
    ok = [r for r in rows if r.get("ok")]
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    if not ok:
        print(f"({bx},{by}): no beach fits this block's coast"
              + ("" if args.all_tries else " (--all-tries lists every span and why it refused)"))
    for r in ok:
        argv = BE.site_command(mod, r, disc=args.disc, dry_run=False)
        print(f"({bx},{by}) {BE.words(r)}, from {r['start'][0]:g},{r['start'][1]:g} to {r['end'][0]:g},"
              f"{r['end'][1]:g}")
        print("    py -m ff9mapkit " + " ".join(f'"{a}"' if (":" in a or " " in a) else a for a in argv))
    if args.all_tries:
        for r in rows:
            if not r.get("ok"):
                print(f"({bx},{by}) refused {r.get('L', 0):g} u from {r['start'][0]:g},{r['start'][1]:g}: "
                      f"{r.get('why')}")
    print(f"-- {len(ok)} site{'s' if len(ok) != 1 else ''} on block ({bx},{by}), disc {args.disc}"
          + (" (a grafted part needs the Dream World IX engine, patch s178)" if any(r.get("grafted") for r in ok)
             else ""))
    return 0


def _cmd_world_coastnav(args: argparse.Namespace) -> int:
    """Stamp VEHICLE-legality classes onto a coast's water (keel-block / standoff belt / cliff-front /
    beach-front). Navigation only -- topograph bits, geometry byte-preserved."""
    from .world import coastnav as CN
    cells = None
    if args.cells:
        cells = [tuple(int(v) for v in c.split(",")) for c in args.cells.split(";") if c.strip()]
    try:
        s = CN.stamp(args.mod_folder, disc=args.disc, cells=cells, policy=args.policy,
                     deploy=not args.dry_run, game=args.game, mirror_disc=args.mirror_disc,
                     skip_mirror=args.skip_mirror)
    except (ValueError, ConfigError, FileNotFoundError, AssertionError) as e:
        print(str(e), file=sys.stderr)
        return 2
    names = {56: "keel-block", 53: "beach-front", 55: "standoff-belt", 54: "cliff-front"}
    verb = "would stamp" if args.dry_run else "STAMPED"
    if not s["cells"]:
        print(f"no water needed reclassifying on Disc{s['disc']} "
              f"({'no sea overrides deployed there' if not cells else 'in the given cells'})")
        return 0
    print(f"{verb} coast navigation on Disc{s['disc']} (policy {s['policy']}) "
          f"across {len(s['cells'])} cell(s):")
    for c in s["cells"]:
        bits = " ".join(f"{p['part']}:{p['verts']}v" for p in c["parts"])
        print(f"  block ({c['block'][0]}, {c['block'][1]}): {bits}")
    tot = "  ".join(f"{names[k]}({k})={v}" for k, v in sorted(s["totals"].items()))
    print(f"  verts by class: {tot}")
    if s["backup_dir"]:
        print(f"  originals backed up to {s['backup_dir']}")
    if 53 not in s["totals"]:
        print("  !! NO beach-front (53) anywhere -- the get-off gate demands topo 53, so this coast "
              "can be sailed to but NOT landed on. Intended for a cliff island; give it a low shore "
              "if it should be a boat destination.")
    print("  re-enter the world map to apply.")
    return 0


def _island_report_json(args, *, summary=None, refused=None) -> None:
    """``world-island --report-json``: the mint's verdict as data, beside the unchanged printed text (the World tab's
    island card reads it). A refusal's marks are the middles of the blocks its message names."""
    path = getattr(args, "report_json", None)
    if not path:
        return
    import json
    import re
    from pathlib import Path
    out = {"ok": refused is None, "dry_run": bool(args.dry_run), "center": None, "seed": None, "blocks": [],
           "written": [], "report": None, "refused": None}
    if summary is not None:
        out.update(center=summary["center"], seed=summary["seed"], blocks=[b["block"] for b in summary["blocks"]],
                   written=[str(p) for p in summary.get("written", ())],
                   report={k: v for k, v in summary["report"].items() if k not in ("placement", "texgates")})
        if summary.get("sketch"):
            out["sketch"] = summary["sketch"]
        if summary.get("coast_edit"):                    # what each coast edit did, and the decals it took
            out["coast_edits"] = summary["coast_edits"]
            out["coast_edit"] = summary["coast_edit"]
    if refused is not None:
        cells = {(int(a), int(b)) for a, b in re.findall(r"\((-?\d+), (-?\d+)\)", str(refused))}
        where = [[64.0 * a + 32.0, -(64.0 * b + 32.0)] for a, b in sorted(cells)][:12]
        if getattr(refused, "where", None) is not None and getattr(refused, "gate", None) in ("sketch", "mint",
                                                                                              "coast-edit"):
            where = [list(w) for w in refused.where][:24]   # a sketch's or a mint gate's own marks (the report's
        #                                                     numbers are not block labels)
        # the card's banner says the reasons; the full report stays in the printed text (and in the log)
        message = str(refused).split(" Full report: ")[0].removeprefix("landmass NOT CLEAN -- refusing to deploy: ")
        out["refused"] = {"gate": getattr(refused, "gate", "error"), "message": message.rstrip("."), "detail": "",
                          "where": where}
    Path(path).write_text(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
                          encoding="utf-8")


def _cmd_world_island(args: argparse.Namespace) -> int:
    """Synthesize a fully-custom cliff ISLAND / LANDMASS: organic coastline + faithful rock wall + the real
    grass tile language (mains + verbatim meadow stamps; flat interior by default, OPT-IN rolling relief via
    --relief), gated offline (geometry, UV language, slope envelope, and the ENGINE PLACEMENT simulator)
    before deploy. Needs the custom engine (s34); re-enter the world map."""
    from .world import island as I
    from .world.grassland import GROUNDS
    gcls = GROUNDS.get(args.ground, {}).get("cls", "island")
    if gcls != "island":
        print(f"note: in stock FF9, '{args.ground}' is a {gcls.upper()} vocabulary "
              f"(scrub = grass<->dirt seam strips; brush = ~30-deg hillsides; dunes = "
              f"coast-less interior fill) -- a whole island of it reads off-language "
              f"(the 2026-07-15 ground-sampler playtest); the coast gate refuses a ground that has "
              f"no coastal wall.")
    beach = None
    if getattr(args, "beach", None):
        # the FALSIFIED-lane banner (audit rec 13): the verdict must live at the call site,
        # not only in CLAUDE.md section 8 -- modeled on the --ground off-language note above.
        print("FALSIFIED LANE: --beach is THE LADDER MINT, falsified over 4 playtests "
              "(2026-07-15) -- a statistical mint reproduces the beach's measured "
              "properties, never its LOOK. The live beach path is the (7,17) ground-retile "
              "carry: `world-transplant --ground` (NOT this flag; `world-transplant "
              "--beach-mint` is a different, live lane). Kept for the measurement + its "
              "water mechanics, which the proven carry consumes. Minting anyway.")
        parts_ = [s.strip() for s in args.beach.split(":")]
        b0, b1 = (float(v) for v in parts_[0].split(","))
        beach = {"bearing": (b0, b1)}
        if len(parts_) > 1 and parts_[1]:
            beach["width"] = float(parts_[1])
        if len(parts_) > 2 and parts_[2]:
            beach["swash"] = float(parts_[2])
        if getattr(args, "beach_pins", None):
            beach["pins_from"] = tuple(int(v) for v in args.beach_pins.split(","))
    try:
        relief_amp = args.relief_amp if args.relief else 0.0
        kw = dict(base_radius=args.radius, seed=args.seed, lobes=args.lobes, land_height=args.height,
                  rim_run=args.rim_run, n_patches=args.patches, flat=args.flat, ground=args.ground,
                  relief_amp=relief_amp, relief_seed=args.relief_seed,
                  beach=beach, disc=args.disc, game=args.game, dry_run=args.dry_run,
                  skip_mirror=args.skip_mirror, target_disc=args.target_disc,
                  all_sea_target=args.all_sea_target,
                  coastnav=not args.skip_coastnav, coastnav_policy=args.coastnav_policy,
                  allow_overwrite=args.allow_overwrite, area=args.area, prefab_frame=args.prefab_frame)
        if getattr(args, "coast_edit", None):            # (left out when none: the call is the one without them)
            from .world import sketch as SK
            kw["coast_edits"] = [SK.parse_coast_edit(t) for t in args.coast_edit]
        if getattr(args, "sketch", None):
            from .world import sketch as SK
            text = args.sketch
            if text.startswith("@"):
                from pathlib import Path
                text = Path(text[1:]).read_text(encoding="utf-8")
            summary = I.landmass(args.mod_folder, sketch=SK.parse(text), **kw)
        elif args.center:
            wx, wz = (float(v) for v in args.center.split(","))
            summary = I.landmass(args.mod_folder, center=(wx, wz), **kw)
        else:
            bx, by = (int(v) for v in args.cell.split(","))
            summary = I.landmass(args.mod_folder, cell=(bx, by), **kw)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        _island_report_json(args, refused=e)
        return 2
    _island_report_json(args, summary=summary)
    verb = "would deploy" if args.dry_run else "deployed"
    cx, cz = summary["center"]
    relief_note = ""
    if relief_amp > 0.0:
        p99 = summary["report"].get("main_slope_p99", 0.0)
        relief_note = f", rolling relief amp {relief_amp} (ground slope p99 {p99} deg)"
    shape_note = (f"sketched, {len(summary['sketch'])} corners" if summary.get("sketch")
                  else f"radius {summary['radius']}")
    print(f"{verb} a synthetic landmass at world ({cx:.0f}, {cz:.0f}) ({shape_note}, "
          f"seed {summary['seed']}{relief_note}) across {len(summary['blocks'])} block(s):")
    for b in summary["blocks"]:
        blk = tuple(b["block"])
        place = summary["report"].get("placement", {}).get(blk)
        extra = ""
        if place and "centre" in place:
            gy, nm, topo = place["centre"]
            extra = f"; centre grounds y={gy} on {nm} topo {topo}"
        print(f"  block {blk}: {b['tris']} tris ({b['verts']} verts){extra}")
    ce = summary.get("coast_edit")
    if ce:
        for k, e in enumerate(ce["edits"], 1):
            way = "out" if e["depth"] > 0 else "in"
            print(f"  coast edit {k} at {e['at'][0]:g}, {e['at'][1]:g}: {e['points']} coast points moved {way}, "
                  f"{e['most']:g}u at most, over {e['width']:g}u of shore")
        for d in ce["stamps_dropped"]:
            print(f"  !! a meadow patch at {d['at'][0]:g}, {d['at'][1]:g} ({d['cells'][0]}x{d['cells'][1]} cells) is "
                  "gone: the coast edit took its ground. The rest of the island is as it was without the edit.")
        print(f"  (the island without its edits was built first to keep the rest of it as it was: "
              f"{ce['pin_s']:.1f} s of the job)")
    if summary.get("area"):
        _print_minted_area(summary["area"])
    for g in summary["report"].get("texgates", []):
        if g.get("warn"):
            print(f"  !! WARNING {g['gate']}: {g.get('detail') or 'see the report'} -- THE TEXTURE + "
                  f"SEA GATES (studies/overworld-topography's Rung-F UV/relief arc). "
                  + ("Deploying it would need an in-game review before building on it." if args.dry_run
                     else "The mint is deployed; review it in-game before building on it."))
    cn = summary.get("coastnav")
    if cn:
        names = {53: "beach", 54: "cliff-front", 55: "standoff-belt", 56: "keel"}
        bits = " ".join(f"{names.get(c, c)}={n}" for c, n in sorted(cn["totals"].items()))
        print(f"  coast-nav stamped ({cn['policy']}): {bits or 'no water reclassified'}")
    elif not args.dry_run and args.skip_coastnav:
        print("  !! coast-nav SKIPPED (--skip-coastnav): the mint's water has no keel/standoff/"
              "landability classes -- straddling triangles are boat-permeable until stamped "
              "(ff9mapkit world-coastnav).")
    print(_world_gate_headline(summary["report"].get("texgates", []),
                               "all gates CLEAN (geometry, UV language, placement census: 0 MISS)")
          + ". ~ -> Go -> Teleport on the map, to the centre; a first-time block needs a world re-entry.")
    return 0


def _parse_world_point(args) -> tuple:
    """(point, exact) from --center / --near (one required), FOLDED into the mapped window (``frames.wrap_world_xz``).
    THE ONE SPELLING (rung C10): the relief verbs read their window round the point as given, and a point spelled
    1536u off (x -2 for x 1534) read the island in a frame 1536u away, whose float rounding wrote other bytes at the
    seam (c10_lab: one Terrain file of six). Folded first, both spellings are one carve -- the island lane's own law
    (island.landmass canonicalizes its centre)."""
    from .world.frames import wrap_world_xz
    if getattr(args, "center", None):
        wx, wz = (float(v) for v in args.center.split(","))
        return wrap_world_xz(wx, wz), True
    wx, wz = (float(v) for v in args.near.split(","))
    return wrap_world_xz(wx, wz), False


def _cmd_world_forest(args: argparse.Namespace) -> int:
    """Carry a REAL canopy blob (verbatim verts/UVs/normals/topo-37) onto a DEPLOYED kit island --
    the productized island-E forest re-home (in-game proven 2026-07-12). Gates: canopy carry + the
    comprehensive step law + the perimeter walk-in simulation + placement census."""
    from .world import interior as IN
    written = []
    try:
        (wx, wz), exact = _parse_world_point(args)
        dx, dy = (int(v) for v in args.donor.split(","))
        blocks = IN.read_deployed_blocks(args.mod_folder, near=(wx, wz), reach=args.reach,
                                         disc=args.disc, game=args.game,
                                         target_disc=args.target_disc)
        soup = IN.soup_from_blocks(blocks)
        res = IN.carve_forest(soup, center=(wx, wz) if exact else None,
                              near=None if exact else (wx, wz), donor=(dx, dy),
                              disc=args.disc, game=args.game, spread=args.spread, rot_deg=args.rot)
        IN.census_gate(res["changed"], disc=args.disc, game=args.game,
                       probe=(res["center"], 37), baseline=blocks,
                       stack=IN.read_deployed_stack(args.mod_folder, blocks, disc=args.disc, game=args.game,
                                                    target_disc=args.target_disc))
        if not args.dry_run:
            written = IN.deploy_changed(res["changed"], mod_folder=args.mod_folder, disc=args.disc,
                                        game=args.game, skip_mirror=args.skip_mirror,
                                        target_disc=args.target_disc)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        _carry_report_json(args, refused=e)
        return 2
    _carry_report_json(args, res=res, written=written)
    verb = "would deploy" if args.dry_run else "deployed"
    from .world.frames import wrap_world_xz          # a seam carve's soup frame runs past x = 0/1536
    cx, cz = wrap_world_xz(*res["center"])
    r = res["report"]
    bits = ([f"spread x{r['spread']:g}"] if r["spread"] != 1.0 else []) + \
        ([f"rot {r['rot_deg']:g}deg"] if r["rot_deg"] else [])
    shape = f" ({', '.join(bits)})" if bits else ""
    splits = f" ({r['rim_splits']} rim edges split to the donor's grain)" if r.get("rim_splits") else ""
    print(f"{verb} the canopy carry{shape} at world ({cx:.0f},{cz:.0f}): {r['blob_tris']} canopy tris{splits}, "
          f"{r['dropped']} island tris carved, {r['zip_tris']} zip tris; wall rise {r['wall_rise']} / "
          f"zip rise {r['zip_rise']} (ceiling 2.34). All gates CLEAN incl. the perimeter walk-in "
          f"simulation + placement census. re-enter the world (~ -> Go -> Reload overworld on a state), then walk INTO and OVER the canopy.")
    _world_coupling_note(coastnav=False, minimap=False, encounters=True)
    return 0


def _cmd_world_promote(args: argparse.Namespace) -> int:
    """Promote a world draft into its live folder, or revert its last promote (world.draft)."""
    import json
    from pathlib import Path
    from .world import draft as D
    out = {"ok": False, "op": "revert" if args.revert else "promote", "dry_run": bool(args.dry_run), "error": None}
    try:
        game = find_game_path(args.game)
        fn = D.revert if args.revert else D.promote
        rec = fn(Path(args.draft), game=game, dry_run=args.dry_run)
        out.update(ok=True, folder=Path(rec["source"]).name, cells=rec["cells"], promoted=rec["promoted"],
                   record=rec.get("record"), changed=sorted(set(rec.get("before", {})) | set(rec.get("after", {}))))
    except (ValueError, ConfigError, FileNotFoundError) as e:
        out["error"] = str(e)
        print(str(e), file=sys.stderr)
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(out, indent=1), encoding="utf-8")
    if not out["ok"]:
        return 2
    cells = ", ".join(f"({a},{b})" for a, b in out["cells"])
    verb = ("would revert" if args.dry_run else "reverted") if args.revert else         ("would promote" if args.dry_run else "promoted")
    print(f"{verb} {len(out['promoted'])} file(s) at block(s) {cells} in {out['folder']}"
          + ("" if args.dry_run else f" ({len(out['changed'])} file(s) at those blocks, disc 4 included)")
          + ". The game shows it on its next world load (leave the world map and come back).")
    return 0


def _carry_report_json(args, *, res=None, written=(), refused=None, extra=None) -> None:
    """``world-forest`` / ``world-mountain --report-json``: the verdict as data, beside the unchanged printed text.
    A refusal carries its gate and world points when the gate located it (:class:`interior.CarveRefused`), else
    gate "error". ``extra`` adds the verb's own keys (the mountain's home-ground note)."""
    path = getattr(args, "report_json", None)
    if not path:
        return
    import json
    from pathlib import Path
    out = {"ok": refused is None, "dry_run": bool(args.dry_run), "center": None, "report": None,
           "blocks": [], "written": [str(p) for p in written], "refused": None}
    if res is not None:
        out["center"] = [float(v) for v in res["center"]]
        out["report"] = res["report"]
        out["blocks"] = sorted([int(b[0]), int(b[1])] for b in res["changed"])
    if refused is not None:
        out["refused"] = {"gate": getattr(refused, "gate", "error"), "message": str(refused),
                          "detail": getattr(refused, "detail", ""),
                          "where": [list(p) for p in getattr(refused, "where", [])]}
    out.update(extra or {})
    Path(path).write_text(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
                          encoding="utf-8")


def _cmd_world_hill(args: argparse.Namespace) -> int:
    """Raise a raised-cosine GRASS HILL on a DEPLOYED kit island by pure-Y displacement of the deployed
    bytes -- the productized island-E hill at scale (in-game proven 2026-07-12). Gates: the measured
    grass slope envelope (p99 28.6 deg), lowland-band peak cap, cracks, placement census."""
    from .world import interior as IN
    try:
        (wx, wz), exact = _parse_world_point(args)
        blocks = IN.read_deployed_blocks(args.mod_folder, near=(wx, wz),
                                         reach=max(96.0, args.radius + 10.0),
                                         disc=args.disc, game=args.game,
                                         target_disc=args.target_disc)
        soup = IN.soup_from_blocks(blocks)
        res = IN.build_hill(soup, center=(wx, wz) if exact else None,
                            near=None if exact else (wx, wz),
                            height=args.height, radius=args.radius)
        IN.census_gate(res["changed"], disc=args.disc, game=args.game, baseline=blocks,
                       stack=IN.read_deployed_stack(args.mod_folder, blocks, disc=args.disc, game=args.game,
                                                    target_disc=args.target_disc))
        written = []
        if not args.dry_run:
            written = list(IN.deploy_changed(res["changed"], mod_folder=args.mod_folder, disc=args.disc,
                                             game=args.game, skip_mirror=args.skip_mirror,
                                             target_disc=args.target_disc) or [])
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        _carry_report_json(args, refused=e)
        return 2
    _carry_report_json(args, res=res, written=written)
    verb = "would deploy" if args.dry_run else "deployed"
    from .world.frames import wrap_world_xz          # a seam carve's soup frame runs past x = 0/1536
    cx, cz = wrap_world_xz(*res["center"])
    r = res["report"]
    print(f"{verb} a grass hill at world ({cx:.0f},{cz:.0f}) (H {args.height}, R {args.radius}): "
          f"{r['displaced_tris']} tris displaced, worst flank {r['worst_flank']} deg "
          f"(<= {IN.MAX_FLANK}), peak y {r['peak_y']} (<= {IN.PEAK_CAP}); "
          f"{len(res['changed'])} block(s) changed. All gates CLEAN. Re-enter the world (~ -> Go -> Reload overworld on a state), "
          f"then walk the hill from all sides.")
    return 0


def _ground_choices() -> tuple:
    """The ground-family names from :data:`grassland.GROUNDS` (grass first -- the default)."""
    from .world.grassland import GROUNDS
    return tuple(GROUNDS)


def _parse_block_rect(spec: str) -> list:
    """``BX,BY`` or a rect ``BX0-BX1,BY0-BY1`` (either axis may be a range) -> block list."""
    def rng(s):
        if "-" in s:
            a, b = s.split("-")
            return list(range(int(a), int(b) + 1))
        return [int(s)]
    xs, ys = spec.split(",")
    return [(x, y) for x in rng(xs) for y in rng(ys)]


def _cmd_world_prefab(args: argparse.Namespace) -> int:
    """Place a landmass PREFAB from world/data/prefabs.toml (rung P1, studies/overworld-editor/PREFABS.md): a frozen
    island + carried-relief composition, stamped on an anchor block by whole blocks with the prefab frame on, so the
    land written is the land its catalog entry names (the fingerprint). Refuses before writing on a busy window or a
    broken identity."""
    import json
    from pathlib import Path
    from .world import prefab as PF
    from .world import recipe as R
    try:
        if args.save and not args.name:
            raise PF.PrefabRefused("--save needs the new prefab's NAME (world-prefab NAME --save --from ...)",
                                   gate="catalog")
        if args.list or not args.name:
            for p in PF.load_catalog():
                tables = " + ".join(r["table"] for r in p["rows"])
                turns = PF.turns_of(p)
                print(f"{p['name']:24s} {p['status']:10s} {len(p.get('footprint') or ()):2d} blocks  {tables}"
                      + (f"  turns {', '.join(str(t) for t in turns)}" if turns != (0,) else ""))
                if p.get("note"):
                    print(f"{'':24s} {p['note']}")
            for why in PF.catalog_problems():
                print(f"SKIPPED from your catalog: {why}", file=sys.stderr)
            return 0
        if args.save:
            rep = _world_prefab_save(args, PF)
            if args.report_json:
                Path(args.report_json).write_text(json.dumps({"refused": None, **rep}, indent=1), encoding="utf-8")
            return 0
        if not args.cell:
            print("give --cell BX,BY: the anchor block the prefab is placed on", file=sys.stderr)
            return 2
        cell = tuple(int(v) for v in args.cell.split(","))
        prefab = PF.get(args.name)
        if args.fingerprint and args.turn:
            print("--fingerprint takes the walked land at turn 0 (a turn's identity is the catalog's land turned)",
                  file=sys.stderr)
            return 2
        if args.turn and args.turn not in PF.turns_of(prefab):
            raise PF.PrefabRefused(f"prefab {args.name!r} does not turn {args.turn}: its catalog entry allows "
                                   f"{list(PF.turns_of(prefab))}"
                                   + (f" ({prefab['turns_note']})" if prefab.get("turns_note") else ""), gate="turn")
        if args.recipe_out:
            if args.turn:
                # a turn is the walked land turned, not a re-run of its rows: the recipe is the one [[prefab]] row,
                # whose runner is this command's own pipeline
                rows = [{"table": "prefab", "name": args.name, "cell": list(cell), "turn": int(args.turn)}]
            else:
                rows = PF.expand(prefab, cell)
            Path(args.recipe_out).write_text(R.dumps(rows), encoding="utf-8")
            print(f"wrote the placed recipe: {args.recipe_out} (compose it with world-fuse)")
        if args.fingerprint:
            PF.check_rows_on_map(prefab, cell)
            if PF.stamped_nav(prefab):
                near = PF.stock_land_near(prefab, cell, game=args.game)
                if near:
                    print(f"not a clean site: stock land within {PF.NAV_MARGIN:g}u of the footprint at {sorted(near)} "
                          f"re-classes the island's sea (THE NAV MARGIN). Take an island prefab's fingerprint where "
                          f"no stock land is near.", file=sys.stderr)
                    return 1
            st = PF.stage(prefab, cell, game=args.game)
            print(f"fingerprint = \"{st['fingerprint']}\"")
            if PF.stamped_nav(prefab):
                print(f"fingerprint_cell = [{cell[0]}, {cell[1]}]")
            print("footprint = [" + ", ".join(f"[{a}, {b}]" for a, b in st["footprint"]) + "]")
            print("navigation: " + ("carried with the stock sea (fingerprinted)" if not PF.stamped_nav(prefab)
                                    else "settled (the coast-nav stamp would change nothing)" if not st["nav"]
                                    else f"NOT settled -- the stamp would still re-class {st['nav']}"))
            if st["nav"]:
                return 1
            if prefab.get("fingerprint"):
                same = st["fingerprint"] == prefab["fingerprint"]
                print("the catalog entry: " + ("IDENTICAL" if same else "DIFFERENT -- the catalog names other land"))
                return 0 if same else 1
            return 0
        if not args.mod_folder:
            print("give --mod-folder (or --fingerprint / --recipe-out alone)", file=sys.stderr)
            return 2 if not args.recipe_out else 0
        rep = PF.place(args.name, cell, args.mod_folder, game=args.game, dry_run=args.dry_run,
                       skip_mirror=args.skip_mirror, turn=args.turn, target_disc=args.target_disc)
    except (PF.PrefabRefused, ValueError) as e:
        refused = isinstance(e, PF.PrefabRefused)
        print(f"REFUSED: {e}" if refused else f"world-prefab: {e}", file=sys.stderr)
        if args.report_json:
            # the World tab's verdict shape (every card reads it): the gate, the words, and WHERE as world points
            where = [[64.0 * bx + 32.0, -(64.0 * by + 32.0)] for bx, by in (e.where if refused else ())]
            Path(args.report_json).write_text(json.dumps({
                "ok": False, "dry_run": bool(args.dry_run),
                "refused": {"gate": e.gate if refused else "error", "message": str(e), "where": where,
                            "blocks": [list(b) for b in (e.where if refused else ())]}}, indent=1), encoding="utf-8")
        return 1 if refused else 2
    if args.report_json:
        Path(args.report_json).write_text(json.dumps({"ok": True, "refused": None, **rep}, indent=1),
                                          encoding="utf-8")
    if args.dry_run:
        print("dry run: nothing written")
    return 0


def _world_prefab_save(args, PF) -> dict:
    """``world-prefab NAME --save --from DRAFT|RECIPE [--steps 1,3]``: the chosen rows of a World-tab draft (its
    applied steps, in order) or of a recipe TOML, saved as a new catalog prefab (``prefab.save``)."""
    from pathlib import Path
    from .world import draft as D
    from .world import recipe as R
    if not args.from_path:
        raise PF.PrefabRefused("--save needs --from: a World-tab draft folder or a recipe TOML", gate="rows")
    src = Path(args.from_path)
    if src.is_dir():
        if not D.is_draft(src):
            raise PF.PrefabRefused(f"{src} is not a World-tab draft (save a recipe and pass the .toml)", gate="rows")
        rows, what = D.recipe_rows(src), f"draft {src.name}"
    else:
        rows, what = R.loads(src.read_text(encoding="utf-8")), f"recipe {src.name}"
    if args.steps:
        try:
            idx = [int(v) for v in args.steps.split(",")]
        except ValueError:
            raise PF.PrefabRefused(f"--steps is 1-based step numbers, comma-separated, not {args.steps!r}",
                                   gate="rows") from None
        bad = [i for i in idx if not 1 <= i <= len(rows)]
        if bad or len(set(idx)) != len(idx):
            raise PF.PrefabRefused(f"--steps {args.steps}: the {what} has steps 1-{len(rows)}", gate="rows")
        idx = sorted(idx)                                # composed in the draft's own order, as it was made
        rows = [rows[i - 1] for i in idx]
        what += " steps " + ",".join(str(i) for i in idx)
    return PF.save(args.name, rows, game=args.game, note=args.note or "", turns=not args.no_turns, source=what)


def _cmd_world_donors(args: argparse.Namespace) -> int:
    """Print the read-only qualified-donor catalog (audit rec 13: the verdicts reach the
    invocable surface). The geometry modules keep their frozen literals; the drift test in
    tests/test_world_donors.py pins each literal to a row of this table."""
    from .world.donors import load_donors
    rows = load_donors()
    if getattr(args, "klass", None):
        rows = [r for r in rows if r.get("class") == args.klass]
    if not rows:
        print("no donors in this class")
        return 0
    for r in rows:
        alcove = r.get("alcove")
        print(f"{r['name']:14s} {r['blocks']:10s} {r['class']:10s} {r['status']:12s} "
              f"aperture={r.get('aperture', 'none')}"
              + (f" alcove={alcove}" if alcove else ""))
        if r.get("note"):
            print(f"               {r['note']}")
        print(f"               anatomy: {r.get('anatomy_study', '-')}")
    return 0


def _cmd_world_mountain(args: argparse.Namespace) -> int:
    """Carry a REAL rock massif (verbatim topo-49/7/62 geometry+UV+normals+aperture plugs) onto a
    DEPLOYED kit island -- the productized Uaho carry (in-game proven 2026-07-13). Gates: ROCK-RIGID +
    weld-safe lift + zip envelope + placement probes + census."""
    from .world import interior as IN
    mountain_written, note = [], None
    try:
        (wx, wz), exact = _parse_world_point(args)
        donor_blocks = _parse_block_rect(args.donor)
        from .world.donors import catalog_alcove, home_ground_note
        note = home_ground_note(donor_blocks, args.ground)
        if note:
            print(note)
        alcove = catalog_alcove(donor_blocks) or "auto"    # a catalogued donor's cave/inlet floor rides with its rock
        blocks = IN.read_deployed_blocks(args.mod_folder, near=(wx, wz), reach=args.reach,
                                         disc=args.disc, game=args.game,
                                         target_disc=args.target_disc)
        soup = IN.soup_from_blocks(blocks)
        fc_rects = None
        if args.foot_course:
            fc_rects = []
            for spec in args.foot_course:
                parts = [float(x) for x in spec.split(",")]
                if len(parts) not in (4, 5, 6):
                    raise SystemExit(f"--foot-course wants X0,Z0,X1,Z1[,PULL[,TOP]] "
                                     f"(got {spec!r})")
                fc_rects.append(tuple(parts))
        res = IN.carve_mountain(soup, max_apron_lift=args.max_apron_lift,
                                gblend=args.gblend if args.gblend is not None else IN.MTN_GBLEND,
                                foot_course_rects=fc_rects, rock_height=args.rock_height,
                                rot_deg=args.rot, spread=args.spread, prefab_frame=args.prefab_frame,
                                center=(wx, wz) if exact else None,
                                near=None if exact else (wx, wz), donor=donor_blocks, alcove=alcove,
                                ground=args.ground, disc=args.disc, game=args.game)
        # parts= (audit rec 11): census the REAL carried ensemble overrides, not hidden
        # blanks -- Object registers ahead of Terrain, so omitting it hid a defect class.
        IN.census_gate(res["changed"], disc=args.disc, game=args.game, baseline=blocks,
                       parts=IN.census_parts(res),
                       stack=IN.read_deployed_stack(args.mod_folder, blocks, disc=args.disc, game=args.game,
                                                    target_disc=args.target_disc))
        if not args.dry_run:
            # both inner writers force-skip their own auto-mirror -- the CLI unions their
            # written paths and does ONE mirror pass for the whole carve, below.
            from .world import discmirror as DM
            mountain_written = IN.deploy_changed(res["changed"], mod_folder=args.mod_folder, disc=args.disc,
                                                 game=args.game, skip_mirror=DM.DEFERRED,
                                                 target_disc=args.target_disc)
            mountain_written = list(mountain_written) + list(
                IN.deploy_mountain_parts(res, mod_folder=args.mod_folder, disc=args.disc,
                                         game=args.game, skip_mirror=DM.DEFERRED,
                                         target_disc=args.target_disc))
            DM.auto_mirror(mountain_written, mod_folder=args.mod_folder, skip_mirror=args.skip_mirror)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        _carry_report_json(args, refused=e, extra={"ground": args.ground, "note": note})
        return 2
    _carry_report_json(args, res=res, written=mountain_written, extra={"ground": args.ground, "note": note})
    verb = "would deploy" if args.dry_run else "deployed"
    from .world.frames import wrap_world_xz          # a seam carve's soup frame runs past x = 0/1536
    cx, cz = wrap_world_xz(*res["center"])
    r = res["report"]
    tx, tz = wrap_world_xz(*r["teleport"])
    rh = r.get("rock_height")
    if rh:
        print(f"rock height x{rh['scale']:g}: {rh['free']} rock positions stretched about {rh['pinned']} "
              f"pinned (the rim never moves), tallest rise +{rh['rise_max']:.2f}u; the rigidity gate measured "
              f"the carry against the stretched shape.")
    if r.get("spread", 1.0) != 1.0:
        print(f"spread x{r['spread']:g}: the whole carry {r['spread']:g} times wider in plan, heights kept; the "
              f"rigidity gate measured it against the widened shape.")
    ens = (f" + THE ENSEMBLE CARRY ({r['ensemble_tris']} falls/river/object tris riding "
           f"the same rigid map, Donor.txt -> {res['donor_ref']})") if r.get("ensemble_tris") else ""
    print(f"{verb} the massif carry at world ({cx:.0f},{cz:.0f}) rot {r['rot_deg']:g}deg across "
          f"{len(r['blocks'])} block(s): {r['blob_tris']} donor tris (+{r['plugs']} aperture "
          f"plugs), {r['dropped']} island tris carved, {r['zip_tris']} zip tris{ens}; peak y "
          f"{r['peak_y']}, rock rigidity drift {r['rock_rigid'] * 100:.1f}% (<= 3.5), apron "
          f"slope {r['apron_slope']} deg (<= {IN.MTN_APRON_SLOPE}). All gates CLEAN incl. the "
          f"placement probes + census. Re-enter the world (~ -> Go -> Reload overworld on a state), then teleport ({tx}, {tz}) and "
          f"face the massif; walk the whole rim.")
    _world_coupling_note(coastnav=False, minimap=False, encounters=True)
    return 0


def _parse_river_at(spec: str):
    """``--at DX,DZ`` -> the world translation (floats), or ``None`` for ``auto``."""
    if spec.strip().lower() == "auto":
        return None
    try:
        dx, dz = (float(v) for v in spec.split(","))
    except ValueError:
        raise ValueError(f"--at wants DX,DZ in world units (e.g. 512,128) or auto, not {spec!r}") from None
    return dx, dz


def _river_cells(cells) -> str:
    """Wrapped cells grouped by column: ``(23,12-14) (0,11-15)``."""
    from collections import defaultdict
    cols = defaultdict(list)
    for x, y in cells:
        cols[x].append(y)
    out = []
    for x, ys in cols.items():
        ys = sorted(ys)
        span = f"{ys[0]}-{ys[-1]}" if len(ys) > 1 and ys[-1] - ys[0] == len(ys) - 1 else ",".join(map(str, ys))
        out.append(f"({x},{span})")
    return " ".join(out)


def _river_report(comp, stack: dict, folder: str, rep=None, fails=()) -> list:
    """The gate report rows ``(gate, verdict, detail)``: the composition's (J1-J4, the zip, G1-G6, B1 + the stack
    read, C1), then -- when the stage was written -- its W1, sea plan and B1 on the bytes."""
    from pathlib import Path
    g = comp.report["gates"]

    def v(ok):
        return "green" if ok else ("RED" if ok is False else "skipped")
    rows = [("J1-J4 joins", "green", "; ".join(
        f"{n}: du {j['du']:.1e} dv {j['dv']:.1e} slope {j['slope']} deg" for n, j in sorted(g["J"].items())
        if isinstance(j, dict) and "du" in j))]
    z = g["zip"]
    rows.append(("zip", v(z["ok"]), f"{z['tris']} tris, max edge {z['max_edge']}u (< 9), max rise {z['max_rise']}u, "
                                    f"{z['fails']} out of envelope"))
    rows.append(("G1 crack", v(g["G1"]["ok"]), f"{g['G1']['cracks']} crack(s)"
                 + (f" at {g['G1']['where'][:3]}" if g["G1"]["where"] else "")))
    rows.append(("G3 weld audit", v(g["G3"]["ok"]), f"{g['G3']['near_miss']} near-miss pair(s) minted"))
    g4 = g["G4"]
    rows.append(("G4 census", v(g4.get("ok")), f"{g4.get('points', 0)} samples vs home: {g4.get('by', g4.get('why'))}"))
    rows.append(("G4 kit ground", v(g["G4_kit"]["ok"]), f"{g['G4_kit']['points']} samples, {g['G4_kit']['miss']} miss"))
    rows.append(("G5 skip parity", v(g["G5"]["ok"]), f"{g['G5']['flipped']} flipped ({g['G5']['skipped_carried']} "
                                                    "skipped IDALLs carried)"))
    rows.append(("G6 water", v(g["G6"].get("ok")), f"river samples moved: {g['G6'].get('river_points_moved', '-')}"))
    b1 = g["B1"]
    divert = sorted({tuple(c["divert"]) for c in comp.plan["cells"].values()})
    rows.append(("B1 binding", v(b1["ok"]), f"{b1['cells']} open-ocean cells, each diverted to prefab "
                 f"{', '.join(f'({x},{y})' for x, y in divert)}" if b1["ok"] else "; ".join(b1["fails"][:3])))
    stacked = "; ".join(f"{fo} disc {d}: {len(p)} file(s), e.g. {Path(p[0]).name}" for (fo, d), p in sorted(stack.items()))
    rows.append(("B1 stack", v(not stack), stacked or f"no folder in the stack overrides these cells ({folder} included)"))
    rows.append(("C1 budget", v(g["C1"]["ok"]), f"max {g['C1']['max']} tris per part per block (<= 5000)"
                 if g["C1"]["ok"] else "; ".join(g["C1"]["fails"][:3])))
    if rep is not None:
        w1, sp = rep["W1"], rep["sea_plan"]
        w1_red = [m for gate, m in fails if gate == "W1"]
        step = (f"; {w1['edges_introduced']} introduced band edge = THE CLIFF-CORNER BAND STEP at "
                f"{w1['edges_introduced_where']} (owner-passed, rung 4)") if w1["edges_introduced"] and not w1_red else ""
        rows.append(("W1 knit", "green" if w1["ok"] else ("RED" if w1_red else "understood"),
                     "; ".join(w1_red) if w1_red else f"{w1['quads']} quad(s) re-banded, seam under "
                                                      f"{w1['after']['seam']['under']}, contacts 0{step}"))
        sp_red = [m for gate, m in fails if gate == "sea_plan"]
        rows.append(("sea plan", "RED" if sp_red else ("warn" if sp["status"] == "warn" else "green"),
                     "; ".join(sp_red) if sp_red else f"A green, C green ({sp['C_overlap_frac']:.1%} overlap)"
                     + ("; B warns: the island's interior blocks carry little Sea4 (the island lane's class)"
                        if not sp["B_ok"] else "")))
        bb = rep["B1"]
        rows.append(("B1 bytes", v(bb["ok"]), f"{rep['files']} files over {bb['cells']} cells read back; the written "
                                              f"stacks miss nowhere home grounds" if bb["ok"] else
                     "; ".join(bb["fails"][:3])))
    return rows


def _cmd_world_river(args: argparse.Namespace) -> int:
    """Carry a stock RIVER, its bridge and its cove onto a kit island minted round them (PLAN:
    studies/terrain-malleability/watercarry/) -- the cluster-C carry proven in game (rung 4, owner-passed). Composes
    and gates offline, stages the write OUTSIDE the install and audits it there, then promotes exactly the audited
    bytes into the mod folder through the world write seam (ledger + backups) and mirrors disc 4. Needs the custom
    engine (s34); re-enter the world."""
    import os

    from pathlib import Path

    from . import config as _config
    from .world import river as R
    from .world.terrain import minted_area
    # THE FOLDER: --mod-folder > $FF9_MOD_FOLDER > this checkout's .ff9deploy.toml pin -- and never the shared field
    # folder by default: the overworld keeps its own folder because a campaign deploy wipes FF9CustomMap wholesale
    pinned = _config._read_deploy_config().get("mod_folder")
    if not (args.mod_folder or os.environ.get("FF9_MOD_FOLDER") or pinned):
        print("world-river needs a mod folder: pass --mod-folder (the overworld's is FF9CustomMap-world), set "
              "$FF9_MOD_FOLDER, or pin mod_folder in this checkout's .ff9deploy.toml. It never falls back to the "
              "shared FF9CustomMap.", file=sys.stderr)
        return 2
    folder = _config.resolve_mod_folder(args.mod_folder)
    if args.donor not in R.RIVER_DONORS:
        print(f"--donor {args.donor!r} is not a river donor: v1 carries {sorted(R.RIVER_DONORS)} "
              "(`world-donors --class river`)", file=sys.stderr)
        return 2
    donor = R.RIVER_DONORS[args.donor]
    discs = (donor.disc,) if args.skip_mirror else (donor.disc, 4)
    if args.remove:
        if args.move_from:
            print("world-river: --remove and --move-from are two ways out of one deploy; pass one", file=sys.stderr)
            return 2
        return _river_remove(args, folder, donor, discs)
    try:
        move_from = None if args.move_from is None else _parse_river_at(args.move_from)
    except ValueError as e:
        print(str(e).replace("--at", "--move-from"), file=sys.stderr)
        return 2
    if args.move_from is not None and move_from is None:
        print("world-river --move-from needs the placement the deploy printed (DX,DZ), not auto", file=sys.stderr)
        return 2

    def planned(d):
        comp, cells = d.comp, d.cells
        sx, sy = R.block_shift(comp.offset)
        print(f"world-river: {donor.name} (stock blocks {donor.blocks}) -> {folder}")
        print(f"  placement --at {comp.offset[0]:g},{comp.offset[1]:g}: block shift ({sx},{sy}), rotation 0, "
              f"{len(cells)} cells {_river_cells(cells)}")
        if d.move_from is not None:
            print(f"  moving from --at {d.move_from[0]:g},{d.move_from[1]:g}: {len(d.moved['owned'])} file(s) of that "
                  f"deploy on {len(d.moved['cells'])} cells {_river_cells(d.moved['cells'])}, free for this one")
        if d.skipped:
            print("  auto: the nearest open-ocean shift no stacked folder overrides; passed over "
                  + ", ".join(f"({a},{b}) [{n} file(s)]" for (a, b), n in d.skipped[:8])
                  + (" ..." if len(d.skipped) > 8 else ""))
        fr = d.frag.report
        print(f"  fragment: {fr['tris']} stock tris carried verbatim (river unit {fr['unit']}, cove {fr['cove']}, "
              f"coast {fr['coast']}); island ring {len(d.ol.ring)} points; apron {'on' if args.apron else 'off'}")
        _print_minted_area(minted_area(args.area))      # what compose stamped the carried ground with
        if Path(folder).is_absolute() or folder not in R.stack_folders(args.game):
            print(f"  NOTE: '{folder}' is not in Memoria.ini [Mod] FolderNames, so the game does not load it yet.")

    def gated(d):
        print("  gates:")
        for gate, verdict, detail in _river_report(d.comp, d.stack, folder, d.rep, d.fails):
            print(f"    {gate:15s} {verdict:10s} {detail}")
        tx, tz = _river_source_point(d.frag, d.comp.offset)
        # RUNG5.md: the old advice ("add a world-mountain at the source") was the not-born-here form, and it cannot seat
        print(f"  !! WARNING (decision 3): the river's SOURCE zips to lawn -- its banks close in open grass at world "
              f"({tx:.0f}, {tz:.0f}). Stock never ends a stream in lawn: every stock river rises at the foot it was "
              f"born at, and this one's is the continental escarpment, which the kit cannot carry. Do not put a "
              f"`world-mountain` there: a mountain the river was not born at is not stock's form, and the mountain's "
              f"seat keeps its rock 6.5u off the banks, so it will not seat. Leave it as lawn: `world-forest` does not "
              f"seat on this narrow island either (RUNG5.md).")
    # ONE PIPELINE (RUNG5.md 5b): river.deploy is what world-fuse's [[river]] row runs too; this only prints round it
    try:
        d = R.deploy(folder, donor=donor, offset=_parse_river_at(args.at), area=args.area, apron=args.apron,
                     dry_run=args.dry_run, skip_mirror=args.skip_mirror, game=args.game, on_planned=planned,
                     on_gated=gated, move_from=move_from)
    except R.RiverRefused as e:
        print(f"world-river refused -- {e}", file=sys.stderr)
        _river_report_json(args, refused=e)
        return 2
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        _river_report_json(args, refused=e)
        return 2
    _river_report_json(args, d=d, folder=folder)
    if d.red:
        for gate, msg in d.red:
            print(f"world-river refused -- {gate}: {msg.removeprefix(gate + ': ')}", file=sys.stderr)
        return 2
    if args.dry_run:
        print(f"would deploy {d.rep['files']} files into {folder}"
              + ("" if args.skip_mirror else " (+ the disc-4 mirror)")
              + (f", after removing the {len(d.moved['owned'])} file(s) of the deploy at "
                 f"{d.move_from[0]:g},{d.move_from[1]:g}" if d.move_from is not None else "") + ". Nothing written.")
        return 0
    if d.move_from is not None:
        print(f"moved: removed {len(d.moved['removed'])} file(s) of the deploy at {d.move_from[0]:g},"
              f"{d.move_from[1]:g} (each parked as <name>.bak-<ts> and ledgered)")
    bx, bz = _river_bridge_point(d.frag, d.comp.offset)
    print(f"deployed {len(d.written)} files into {folder} (every file the audited stage's bytes; ledgered). "
          f"Re-enter the world (~ -> Go -> Reload overworld on a state; a first-time cell needs it), then teleport to the bridge "
          f"({bx:.0f}, {bz:.0f}).")
    _world_coupling_note(coastnav=True, minimap=True, encounters=True)
    return 0


def _river_remove(args: argparse.Namespace, folder: str, donor, discs) -> int:
    """``world-river --remove``: take this verb's deploy at ``--at`` back out of ``folder`` (``river.remove_deploy``).
    B1 refuses the verb's own earlier deploy on its cells, so a redeploy is this, then the ordinary run. The cells are
    the ones a deploy there writes (the same composition, minus its census); the ledger decides what is ours."""
    from collections import Counter

    from .world import river as R
    try:
        offset = _parse_river_at(args.at)
        if offset is None:
            print("world-river --remove needs the placement the deploy printed (--at DX,DZ), not auto: auto picks a "
                  "FREE placement, and a deploy is not one", file=sys.stderr)
            return 2
        shift = R.block_shift(offset)                         # T0 / T1 before the first read
        win = R.read_window(donor, game=args.game)
        frag = R.build_fragment(win, donor)
        comp = R.compose(frag, offset=offset, ol=R.outline(frag), area=args.area, apron=args.apron,
                         disc=donor.disc, game=args.game)
        cells = sorted(tuple(int(v) for v in k.split(",")) for k in comp.plan["cells"])
        print(f"world-river --remove: {donor.name} at --at {offset[0]:g},{offset[1]:g} (block shift "
              f"({shift[0]},{shift[1]})), {len(cells)} cells {_river_cells(cells)} in {folder}, disc(s) "
              f"{', '.join(map(str, discs))}")
        rep = R.remove_deploy(cells, folder, shift=shift, discs=discs, game=args.game, dry_run=args.dry_run)
        more = {k: p for k, p in R.stack_occupancy(cells, folder, discs=discs, game=args.game).items()
                if k[0] != str(folder)}
    except R.RiverRefused as e:
        print(f"world-river refused -- {e}", file=sys.stderr)
        return 2
    except (ValueError, ConfigError, FileNotFoundError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    n = len(rep["removed"])
    nf = f"{n} file{'' if n == 1 else 's'}"
    by = ", ".join(f"disc {d}: {k}" for d, k in sorted(Counter(f["disc"] for f in rep["removed"]).items()))
    if args.skip_mirror:
        print("  disc 4 left as it is (--skip-mirror)")
    for (fo, d), p in sorted(more.items()):
        print(f"  NOTE: {fo} disc {d} also overrides these cells ({len(p)} file(s)) -- untouched; a redeploy here "
              "still refuses B1 on it")
    if args.dry_run:
        print(f"would remove {nf} ({by}), every one this verb's by the ledger. Nothing removed.")
        return 0
    print(f"removed {nf} from {folder} ({by}), each parked beside itself as <name>.bak-<ts> first and ledgered. "
          f"Re-enter the world (~ -> Go -> Reload overworld on a state). To redeploy here: world-river --mod-folder {folder} --at "
          f"{offset[0]:g},{offset[1]:g}")
    return 0


def _river_report_json(args, *, d=None, folder=None, refused=None) -> None:
    """``world-river --report-json``: the verdict as data, beside the unchanged printed text (the World tab's river
    card reads it). A refusal's marks are the middles of the cells it names, else the placement's cells."""
    path = getattr(args, "report_json", None)
    if not path:
        return
    import json
    import re
    from pathlib import Path

    def mid(c):
        return [64.0 * c[0] + 32.0, -(64.0 * c[1] + 32.0)]
    out = {"ok": refused is None and d is not None and not d.red, "dry_run": bool(args.dry_run), "at": None,
           "shift": None, "cells": [], "blocks": [], "gates": [], "red": [], "written": [], "move_from": None,
           "moved_cells": [], "removed": [], "bridge": None, "files": None, "refused": None}
    if d is not None:
        from .world import river as R
        out.update(at=list(d.comp.offset), shift=list(R.block_shift(d.comp.offset)), cells=[list(c) for c in d.cells],
                   blocks=[list(c) for c in d.cells], written=[str(p) for p in d.written],
                   bridge=list(_river_bridge_point(d.frag, d.comp.offset)),
                   files=None if d.rep is None else d.rep.get("files"),
                   gates=[{"gate": g, "verdict": v, "detail": t}
                          for g, v, t in _river_report(d.comp, d.stack, folder, d.rep, d.fails)],
                   red=[{"gate": g, "message": m} for g, m in d.red])
        if d.move_from is not None:
            out.update(move_from=list(d.move_from), moved_cells=[list(c) for c in d.moved["cells"]],
                       blocks=sorted({tuple(c) for c in d.cells} | {tuple(c) for c in d.moved["cells"]}),
                       removed=[str(f["path"]) for f in d.moved.get("removed", ())])
            out["blocks"] = [list(c) for c in out["blocks"]]
        if d.red:
            gate, msg = d.red[0]
            cells = {(int(a), int(b)) for a, b in re.findall(r"\((-?\d+), ?(-?\d+)\)", msg)}
            out["refused"] = {"gate": gate, "message": msg, "detail": "",
                              "where": [mid(c) for c in sorted(cells or set(d.cells))][:12]}
    if refused is not None:
        out["refused"] = {"gate": getattr(refused, "gate", "error"), "message": str(refused), "detail": "",
                          "where": []}
    Path(path).write_text(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
                          encoding="utf-8")


def _river_source_point(frag, offset) -> tuple:
    """Where the river rises (the fragment's ``source`` boundary), in world coords, x wrapped."""
    from .world import mesh as WM
    pts = [p for e in frag.boundary.get("source", ()) for p in e] or [p for e in frag.boundary["lawn"] for p in e]
    x = sum(p[0] for p in pts) / len(pts) + offset[0]
    z = sum(p[2] for p in pts) / len(pts) + offset[1]
    return x % (WM.GRID_COLS * 64), z


def _river_bridge_point(frag, offset) -> tuple:
    """The bridge deck (the carried Object), else the fragment's centre, in world coords, x wrapped."""
    from .world import mesh as WM
    tris = [t for t in frag.tris if t["part"] == "object"] or frag.tris
    if not tris:
        return _river_source_point(frag, offset)
    x = sum(float(t["P"][:, 0].mean()) for t in tris) / len(tris) + offset[0]
    z = sum(float(t["P"][:, 2].mean()) for t in tris) / len(tris) + offset[1]
    return x % (WM.GRID_COLS * 64), z


def _cmd_world_mirror(args: argparse.Namespace) -> int:
    """Mirror a mod folder's Disc1 WorldMap overrides into the Disc4 tree (the overworld ships TWO
    asset trees -- disc1 serves discs 1-3, disc4 has its own -- and every s34 lookup is keyed on the
    engine's currentDisc, so un-mirrored custom land VANISHES on disc 4). Free-ride donor-prefab
    parts pin as explicit source-disc-byte overrides."""
    from .world import discmirror as DM
    try:
        out = DM.mirror(args.mod_folder, src_disc=args.src_disc, dst_disc=args.dst_disc,
                        game=args.game, dry_run=args.dry_run)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    verb = "would mirror" if args.dry_run else "mirrored"
    print(f"{verb} {len(out['mirrored'])} file(s) + {len(out['pinned'])} free-ride pin(s) into "
          f"Disc{args.dst_disc}; {len(out['skipped'])} cell(s) skipped."
          + (" RELAUNCH to apply." if not args.dry_run else ""))
    for blk, why in out["skipped"]:
        print(f"  skipped {blk}: {why}")
    return 0


def _cmd_world_water(args: argparse.Namespace) -> int:
    """Synthesize graded OPEN-OCEAN water (shallow->deep) on sea cells from a built-in depth gradient -- the faithful
    marching-band synthesizer (Sea3/Sea5/Sea4 alphabet, byte-proven UVs). Needs the custom engine (s34); RELAUNCH."""
    from .world import water as W
    try:
        cells = _parse_cells(args.cells)
        if not cells:
            print("no cells parsed -- give e.g. --cells '3,17' or a range '2-4,16-18'", file=sys.stderr)
            return 2
        dx, dy = (int(v) for v in args.donor.split(","))
        if args.verbatim:
            sx, sy = (int(v) for v in args.verbatim.split(","))
            summary = W.deploy_verbatim(args.mod_folder, cells=cells, source=(sx, sy), donor=(dx, dy),
                                        disc=args.disc, height=args.height, game=args.game, dry_run=args.dry_run,
                                        skip_mirror=args.skip_mirror, allow_overwrite=args.allow_overwrite)
        elif args.reproduce:
            sx, sy = (int(v) for v in args.reproduce.split(","))
            summary = W.reproduce(args.mod_folder, cells=cells, source=(sx, sy), donor=(dx, dy), seed=args.seed,
                                  disc=args.disc, height=args.height, game=args.game, dry_run=args.dry_run,
                                  skip_mirror=args.skip_mirror, allow_overwrite=args.allow_overwrite)
        else:
            summary = W.water(args.mod_folder, cells=cells, donor=(dx, dy), deep_dir=args.deep, shallows=args.shallows,
                              threshold=args.threshold, span=args.span, noise=args.noise, seed=args.seed,
                              disc=args.disc, height=args.height, game=args.game, dry_run=args.dry_run,
                              skip_mirror=args.skip_mirror, allow_overwrite=args.allow_overwrite)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if args.verbatim:
        verb = "would place" if args.dry_run else "placed"
        print(f"{verb} VERBATIM real ocean block {tuple(summary['source'])} (donor {tuple(summary['donor'])}) "
              f"at {len(summary['cells'])} cell(s) -- the A/B reference for world-water:")
        for c in summary["cells"]:
            print(f"  cell {tuple(c['cell'])}: carried {c['carried']} ({c['verts']} verts)")
    elif args.reproduce:
        verb = "would reproduce" if args.dry_run else "reproduced"
        print(f"{verb} block {tuple(summary['source'])}'s arrangement with SYNTHESIZED tiles (donor "
              f"{tuple(summary['donor'])}) at {len(summary['cells'])} cell(s) -- the fidelity A/B for world-water:")
        for c in summary["cells"]:
            s = c["shades"]
            print(f"  cell {tuple(c['cell'])}: sea3={s['sea3']} sea5={s['sea5']} sea4={s['sea4']} "
                  f"(sea3|sea4 seams={c['adjacency_violations']})")
    else:
        verb = "would synthesize" if args.dry_run else "synthesized"
        desc = f"graded, deeper toward {summary['deep_dir']}" if summary.get("deep_dir") else "open ocean (mostly deep)"
        print(f"{verb} ocean water ({desc}, donor {tuple(summary['donor'])}) at {len(summary['cells'])} cell(s):")
        for c in summary["cells"]:
            s = c["shades"]
            print(f"  cell {tuple(c['cell'])}: sea3={s['sea3']} sea5={s['sea5']} sea4={s['sea4']} "
                  f"(sea3|sea4 seams={c['adjacency_violations']})")
        if any(c["adjacency_violations"] for c in summary["cells"]):
            print("  WARNING: a sea3|sea4 direct adjacency slipped the transition band -- report this (should be 0).",
                  file=sys.stderr)
    if not args.dry_run:
        _world_apply_note(needs="the CUSTOM engine (s34 sea->land divert)")
        _world_coupling_note()
        print("  A lone cell is reachable via the debug menu (~) -> World -> Teleport; a contiguous run of cells stays seamless.")
    return 0


def _cmd_world_atlas_reskin(args: argparse.Namespace) -> int:
    """Deploy a repainted atlas PNG as a no-DLL HD reskin (T2) -- keep the SAME UV layout, replace the pixels."""
    from .world import atlas as A
    try:
        dest = A.deploy_atlas(args.png, args.part, mod_folder=args.mod_folder, game=args.game)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"deployed the repainted {args.part} atlas -> {dest}")
    print("  RELAUNCH to apply. Keep the same UV layout (tile positions) or existing geometry will sample wrong.")
    return 0


def _cmd_world_atlas_add_tile(args: argparse.Namespace) -> int:
    """T3: paint a NEW tile into a FREE (unused) atlas region + deploy the reskinned atlas. Prints the UV rect to
    stamp on custom geometry with `world-mesh-build --tile-uv`. Give a tile PNG, or omit for a magenta test pattern."""
    from .world import atlas as A
    try:
        tile = A.load_tile_png(args.png) if args.png else A.make_test_tile(args.size)
        info = A.add_tile(tile, args.part, mod_folder=args.mod_folder, game=args.game, tile_px=args.size)
    except (ValueError, ConfigError, FileNotFoundError, ImportError) as e:
        print(str(e), file=sys.stderr)
        return 2
    u0, v0, u1, v1 = info["uv_rect"]
    print(f"painted a new {args.part} tile at atlas px {info['box']} -> reskinned atlas {info['dest']}")
    if info.get("third_party"):
        print(f"  Warning: THIRD-PARTY BASE -- the painted atlas derives from a loose override "
              f"({info.get('source_path') or 'inherited taint'}) -- e.g. Moguri's HD art, not your "
              f"game's bundle. Recorded in {info['dest']}.provenance.json. Distributing this mod "
              f"folder needs that party's permission; clean-room = extract_atlas(source='bundle') "
              f"-> repaint -> deploy_atlas (docs/PROVENANCE.md, the world chapter).")
    print(f"  UV rect: {u0:.4f},{v0:.4f},{u1:.4f},{v1:.4f}")
    print(f"  now stamp it on geometry:  world-mesh-build <obj> --into-block X Y --part {args.part} "
          f"--tile-uv {u0:.4f},{v0:.4f},{u1:.4f},{v1:.4f} --mod-folder {args.mod_folder}")
    print("  RELAUNCH to apply.")
    return 0


def _cmd_world_mesh_trim(args: argparse.Namespace) -> int:
    """Auto-remove faces from a building OBJ. `--floor` drops the low flat base courtyard-floor/apron -- the flat
    faces that read as a brown 'dirt' patch under the top-down overworld camera -- keeping walls/towers/roofs."""
    from .world import blendio as BIO
    if not args.floor:
        print("nothing to trim: pass --floor (drops the low flat base floor/apron faces)", file=sys.stderr)
        return 2
    try:
        obj = BIO.read_obj(args.obj)
        before = len(obj["faces"])
        trimmed = BIO.trim_floor(obj, base_height=args.base_height, up_threshold=args.up_threshold)
        BIO.write_obj(trimmed, args.out)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"trimmed {before} -> {trimmed['kept']} tris (dropped {trimmed['dropped']} low up-facing base floor/apron "
          f"face(s)) -> {args.out}")
    print("  walls/towers/roofs kept; deploy with `world-entrance --building <out>` (or `world-mesh-build`).")
    return 0


# [ff9mapkit netsync s167] the co-op WALK worlds (S166-DESIGN.md decision 13): the world maps where a following guest walks
# its own copy on foot -- WORLD02, WORLD10 and the kit's WORLD11. The engine's set is NetSyncWorldWalk's walk-set term.
COOP_WALK_WORLDS = (9002, 9010, 9011)


def _cmd_world_entrance(args: argparse.Namespace) -> int:
    """One-shot: author a whole custom OVERWORLD ENTRANCE -- the trigger function (into every world dispatcher that
    carries the destination case, all 7 langs), the event tiles, and (optionally) a modelled building -- all folded
    into one deploy. Reversible = delete the printed files (or re-deploy the journey)."""
    from pathlib import Path
    from .world import entrance as EN
    if not args.extend_nameplate_band and args.cell is None:
        print("--cell X Z is required (except with --extend-nameplate-band)", file=sys.stderr)
        return 2
    if args.extend_nameplate_band:
        s = EN.extend_nameplate_band(args.mod_folder, dry_run=args.dry_run)
        verb = "would extend" if args.dry_run else "extended"
        print(f"{verb} THE NAMEPLATE BAND (func-0xB range arms -> cases 65-{EN.VIRGIN_CASE_MAX}, minus "
              f"the 91-93 vehicle trio) in {len(s['written'])} dispatcher file(s); "
              f"{len(s['skipped'])} already extended. Explored words: gEventGlobal bytes 2006-2017 "
              f"(flags.NAMEPLATE_EXPLORED_FLOOR, kit-reserved). Stock cases 1-64/91-93/156+ compute "
              f"byte-equivalently (256-case interpreter proof in tests). Re-enter the world to apply.")
        return 0
    n_dest = sum(v is not None for v in (args.field, args.case, args.field_direct))
    if n_dest != 1:
        print("give a destination: exactly one of --field <id> / --case <n> (the dispatcher-case "
              "route, real base fields; see `world-locate`) or --field-direct <id> (a CUSTOM "
              "field: the trigger warps it directly)", file=sys.stderr)
        return 2
    if (args.texture or args.tile or args.tile_uv) and not args.building:
        print("--texture/--tile/--tile-uv texture the --building mesh -- pass --building <obj> too", file=sys.stderr)
        return 2
    if args.action_prompt and args.field_direct is None:
        print("--action-prompt needs --field-direct <id> (it gates a CUSTOM destination's warp on Confirm; the "
              "real dispatcher-case route already owns town-entry behavior)", file=sys.stderr)
        return 2
    if args.nameplate and not args.action_prompt:
        print("--nameplate needs --action-prompt (it rides the confirm-gated entrance -- it summons the native "
              "location nameplate + \"Enter with [X]\" HUD while the tile is stood on)", file=sys.stderr)
        return 2
    if args.nameplate_name is not None:
        if args.field_direct is None:
            print("--nameplate-name needs --field-direct <id> (the CUSTOM-name nameplate SURGERY warps a custom "
                  "field through a repointed dead AREA-switch case)", file=sys.stderr)
            return 2
        if args.action_prompt or args.nameplate:
            print("--nameplate-name is the NATIVE-FLOW surgery nameplate -- drop --action-prompt/--nameplate "
                  "(the superseded self-summon path)", file=sys.stderr)
            return 2
    building = None
    try:
        tile_area = args.tile_area or ("keep" if args.no_tile_area else "host")
        if args.tile_area and args.no_tile_area:
            raise ValueError("--no-tile-area is --tile-area keep; give one of them")
        if tile_area not in ("host", "keep", "case"):
            if not tile_area.isdigit() or not 0 <= int(tile_area) <= 63:
                raise ValueError(f"--tile-area must be host, keep, case or an area 0-63, not {tile_area!r}")
            tile_area = int(tile_area)
        if args.building:
            if args.building_idall is not None and not 0 <= args.building_idall <= 0xFFFF:
                raise ValueError("--building-idall must be 0..65535 (the raw 16-bit tangent.x IDALL)")
            building = {"obj": args.building, "at": (tuple(args.building_at) if args.building_at else None),
                        "seat": not args.no_seat, "keep_block": not args.replace_town, "topograph": args.topograph,
                        "idall": args.building_idall,
                        "texture": args.texture, "tile": (_parse_tile_spec(args.tile) if args.tile else None),
                        "tile_uv": (_parse_tile_uv_spec(args.tile_uv) if args.tile_uv else None)}
        info = EN.author_entrance(
            cell=tuple(args.cell), mod_folder=args.mod_folder, field=args.field, case=args.case,
            direct_field=args.field_direct, event=args.event,
            disc=args.disc, lod=args.lod, trigger_at=(tuple(args.trigger_at) if args.trigger_at else None),
            trigger_radius=args.trigger_radius, tile_area=tile_area, building=building,
            flatten_pad=args.flatten_pad, block_footprint=not args.hollow_building, fresh=args.fresh,
            trigger_only=args.trigger_only, prompt=args.action_prompt, nameplate=args.nameplate,
            nameplate_name=args.nameplate_name, nameplate_case=args.nameplate_case,
            dry_run=args.dry_run, game=args.game, skip_mirror=args.skip_mirror)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2

    tag = info["tag_hex"]
    fld = info["field"]
    head = "PLAN (dry run -- nothing written)" if info["dry_run"] else "authored overworld entrance"
    print(f"{head}: cell {tuple(info['cell'])} tag {tag} -> case {info['case']}"
          + (f" -> field {fld}" if fld is not None else " (case has no default field)"))
    print(f"  {info['dest_note']}")
    if args.action_prompt:
        print("  action-prompt: raises the \"!\" bubble; warps only on a Confirm press (faithful town-style entry)")
    if args.nameplate:
        print("  nameplate: SELF-PAINTS the NATIVE entrance HUD (location nameplate + \"Enter with [X]\") every "
              "frame on the tile via SetTextVariable + WindowAsync(6/7) -- no Byte[24]/Byte[38] writes; Confirm warps")
    if info.get("surgery"):
        nr = info["name_rename"]
        if info["case"] > 60:
            print(f"  VIRGIN-CASE nameplate ({info['case']}): the trigger self-summons the native HUD with its own "
                  f"case; NO stock bytes are edited (the AREA switch tops out at 60, so there is nothing to repoint)")
            print(f"    warp branch: [Byte[24]=100 mute] + [set explored word {info['explored_word']} bit "
                  f"{info['explored_bit']} (gEventGlobal bit {info['explored_bit_index']})] + zone-in + "
                  f"Field({info['field']})")
        else:
            print(f"  nameplate SURGERY: the entrance runs the game's REAL native flow; the location nameplate shows "
                  f"\"{nr['to']}\" (a CUSTOM name)")
            print(f"    dead AREA-switch case {info['case']} repointed -> [set explored word {info['explored_word']} "
                  f"bit {info['explored_bit']} (gEventGlobal bit {info['explored_bit_index']})] + Field({info['field']})")
        print(f"    name registered into world text block {nr['text_block']} at locId {nr['locid']} "
              f"(split[{info['case']}]) -- shows \"?\" until first visit, then the name (faithful)")
        for p in info.get("name_text_files", []):
            print(f"      -> {p}")
    wrote = info["dispatchers_written"]
    print(f"  trigger func -> {len(wrote)} dispatcher(s) x {len(info['langs'])} langs"
          f" = {len(wrote) * len(info['langs'])} .eb file(s): {', '.join(w['name'].replace('evt_world_', '') for w in wrote) or '(none)'}")
    if info["dispatchers_skipped"]:
        print(f"  skipped (cell already has an entrance there): {', '.join(s.replace('evt_world_', '') for s in info['dispatchers_skipped'])}")
    # [ff9mapkit netsync s167] THE WALK-ON ENTRANCE (the s167 whole-diff review, W3A-SAFE-1): on the co-op walk worlds a
    # following guest walks its own copy free, and the engine refuses its entrances at the Confirm READ (EntryRefusalRule,
    # A0's kit-cell close). An auto-warp body reads no key, so a free guest who steps on it enters the field ALONE while
    # its partner stays on the world map. Every kit cell deployed when s167 shipped reads Confirm; this keeps it so.
    walk_worlds = sorted({9000 + int(w["name"][-2:]) for w in wrote if w["name"][-2:].isdigit()} & set(COOP_WALK_WORLDS))
    if args.field_direct is not None and not args.action_prompt and args.nameplate_name is None and walk_worlds:
        print(f"  !! CO-OP WARNING: this is a walk-on (auto-warp) entrance on co-op walk world(s) "
              f"{', '.join(str(w) for w in walk_worlds)}: a following co-op guest walks those world maps on its own, "
              f"and the engine only refuses an entrance that waits for Confirm -- so a guest who steps on this one "
              f"enters field {args.field_direct} ALONE. Re-run with --action-prompt (or --nameplate-name) to keep co-op "
              f"guests with their partner.")
    if info.get("trigger_only"):
        print("  trigger-only: the deployed terrain / event tiles / building were left untouched")
    else:
        pad = f", flattened {info['pad_flattened']} pad verts" if info.get("pad_flattened") else ""
        blk = f", {info['footprint_blocked']} tiles blocked under the building" if info.get("footprint_blocked") else ""
        # report the area field HONESTLY: name what the tiles now carry and where it came from, never the case
        # by assumption -- printing a value that was not written is exactly how a wrong deploy gets believed
        got = "/".join(str(a) for a in info.get("tile_area", [])) or "-"
        mode = info.get("tile_area_mode", "host")
        src = {"host": f"the host ground's, by {(info.get('tile_area_host') or {}).get('source')}",
               "keep": "KEPT", "case": "the case"}.get(mode, "explicit")
        print(f"  event tiles: {info['tiles_set']} triangle(s) set event={info['event']} area={got} ({src}) "
              f"in block{tuple(info['block'])}{pad}{blk}")
        if info.get("tile_area_warning"):
            print(f"  !! WARNING: {info['tile_area_warning']}")
    if info.get("terrain_override"):
        print(f"    -> {info['terrain_override']}")
    if info.get("building"):
        b = info["building"]
        if b.get("planned"):
            print(f"  building (planned): {b['obj']} at {tuple(b['at'])} seat={b['seat']} keep_block={b['keep_block']}"
                  + (" texture=True" if b.get("texture") else ""))
        else:
            print(f"  building: {b['verts']} verts / {b['tris']} tris (kept stock town: {b['kept_stock']}) -> {b['dest']}")
            if args.texture or args.tile or args.tile_uv:
                print("  textured the building's UV-less faces"
                      f"{' (applied)' if b.get('textured') else ' (nothing to stamp -- OBJ already has UVs)'}")
    for note in info.get("notes", []):
        print(f"  note: {note}")
    if info.get("fresh_warning"):
        print(f"  !! WARNING: {info['fresh_warning']}", file=sys.stderr)
    if info.get("warning"):
        print(f"  WARNING: {info['warning']}", file=sys.stderr)
    if info["backups"]:
        print(f"  backed up {len(info['backups'])} pre-edit dispatcher file(s) -> {Path(info['backups'][0]).parent}")
    if not info["dry_run"]:
        _enter = ('stand on the cell -- a "!" appears; press Confirm to enter (faithful town-style)'
                  if args.action_prompt else
                  "walk ONTO the cell -- stepping on the event tile fires the warp (auto-warp)")
        _world_apply_note(needs="the WorldMeshOverride engine patch",
                          extra="reach the disc-%d overworld and %s. (The dispatcher .eb re-read via the "
                                "reload is UNTESTED -- RELAUNCH if the trigger does not fire.)"
                                % (info.get("disc", args.disc), _enter))
    return 0


def _cmd_world_fights(args: argparse.Namespace) -> int:
    """A mod's own fights on the world map (world/fights.py, engine patch s176): the land at a point gets a stock
    region's fights (--like AREA) or battles you pick (--scenes), and how often. Written into the folder's
    StreamingAssets/Data/World/Encounters.txt, read at every world load."""
    import json
    from pathlib import Path
    from .world import fights as FT

    def report(out):
        if args.report_json:
            Path(args.report_json).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")

    def refuse(msg):
        print(msg, file=sys.stderr)
        report({"ok": False, "refused": {"gate": "fights", "message": msg, "detail": "", "where": []}})
        return 2

    world = "blank" if args.disc == 9 else "main"
    if args.list:
        rows = {n: s for n, s in FT.sets(args.mod_folder, game=args.game).items() if not s["clear"]}
        report({"ok": True, "sets": [{"name": n, "cells": sorted(s["cells"]), "scenes": s["scenes"],
                                      "rate": s["rate"], "world": s["world"], "line": s["line"]}
                                     for n, s in rows.items()]})
        if not rows:
            print(f"{args.mod_folder} sets no fights of its own (no Encounters.txt line).")
            return 0
        print(f"{len(rows)} fight set{'s' if len(rows) != 1 else ''} in {args.mod_folder}:")
        for n, s in rows.items():
            who = "; ".join(dict.fromkeys(FT.monsters(sc, args.game) for sc in s["scenes"]))
            print(f"  {n}: {len(s['cells'])} cells"
                  + (" on the blank world" if s["world"] == "blank" else "")
                  + f", rate {s['rate'] if s['rate'] is not None else 'the zone' + chr(39) + 's'}: {who}")
        return 0
    if args.catalog:
        try:
            if args.at is not None:
                the_land = FT.land(args.mod_folder, args.at, disc=args.disc, game=args.game)
                rows = FT.like_options(the_land, args.game)
                print(f"the land at ({args.at[0]:g}, {args.at[1]:g}) is {FT.ground_words(the_land['topographs'])} "
                      f"({len(the_land['cells'])} cells); the game's own fights on its "
                      f"{FT.GROUND_WORDS.get(the_land['ground'], 'ground')}:")
            else:
                rows = FT.stock_sets(args.game)
                print("the game's own overworld fights, by region and ground (--like AREA[:TOPOGRAPH]):")
        except (FT.FightsRefused, ValueError) as e:
            return refuse(str(e))
        for s in rows:
            who = "; ".join(dict.fromkeys(FT.monsters(sc, args.game) for sc in s["scenes"]))
            print(f"  --like {s['areas'][0]}" + (f":{s['topograph']}" if args.at is None else "")
                  + f"  {s['place']}, {s['ground']}: {who}")
        report({"ok": True, "catalog": rows})
        return 0
    if args.remove:
        name = args.name or (FT.set_at(args.mod_folder, args.at, game=args.game, world=world)
                             if args.at is not None else None)
        if not name:
            return refuse("--remove takes a set out, named by --name or --at (a point on its land): no set there")
        out = FT.drop(args.mod_folder, name, game=args.game, dry_run=args.dry_run)
        report({"ok": True, "dry_run": bool(args.dry_run), "removed": out})
        if not out["removed"]:
            print(f"{args.mod_folder} has no fight set '{name}'.")
            return 0
        print(f"{'would take' if args.dry_run else 'took'} fight set '{name}' out of {out['path']}"
              + (" (the file is now empty, so it goes)" if out["done"] == "deleted" else ""))
        if not args.dry_run:
            print("  The game reads it at every world load: re-enter the world map.")
        return 0
    if args.at is None:
        return refuse("world-fights needs --at WX,WZ: a point on the land (or --list / --catalog)")
    scenes = None
    if args.scenes:
        try:
            scenes = [int(s) for s in args.scenes.split(",") if s.strip()]
        except ValueError:
            return refuse(f"--scenes is battle scene ids, comma separated (got {args.scenes!r})")
    try:
        the_plan = FT.plan(args.mod_folder, args.at, like=args.like, scenes=scenes, rate=args.rate,
                           name=args.name, disc=args.disc, game=args.game)
        out = FT.put(args.mod_folder, the_plan, game=args.game, dry_run=args.dry_run)
    except (FT.FightsRefused, ValueError) as e:
        return refuse(str(e))
    report({"ok": True, "dry_run": bool(args.dry_run), "plan": {k: v for k, v in the_plan.items() if k != "land"},
            "land": {"cells": the_plan["land"]["cells"], "topographs": the_plan["land"]["topographs"],
                     "ground": the_plan["land"]["ground"]}, "written": out})
    head = "PLAN (dry run -- nothing written)" if args.dry_run else "fights set"
    print(f"{head}: '{the_plan['name']}'")
    for w in the_plan["words"]:
        print(f"  {w}")
    verb = {"written": "would write" if args.dry_run else "wrote", "unchanged": "left as it was"}.get(out["done"],
                                                                                                    out["done"])
    print(f"  {verb} into {out['path']}:")
    print(f"    {out['line']}")
    if out["replaced"] and out["replaced"] != out["line"]:
        print(f"  (in place of: {out['replaced']})")
    if not args.dry_run:
        print("  The game reads it at every world load: re-enter the world map. Needs the Dream World IX engine "
              "(patch s176).")
    return 0


def _cmd_world_handling(args: argparse.Namespace) -> int:
    """How each vehicle handles on the world map (world/handling.py, rung C43): speed, turning, climb, random battles,
    the ground it goes on, its music -- the folder's StreamingAssets/Data/World/TransportControls.csv, which stock
    Memoria reads at every world load."""
    import json
    from pathlib import Path
    from .world import handling as H

    def report(out):
        if args.report_json:
            Path(args.report_json).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")

    def refuse(msg):
        print(msg, file=sys.stderr)
        report({"ok": False, "refused": {"gate": "handling", "message": msg, "detail": "", "where": []}})
        return 2

    def rows_json(rows):
        return {r["vehicle"]: {k: v for k, v in r.items() if k != "words"} for r in rows.values()}

    edit = {}
    for key in ("speed", "turn", "climb", "battles", "ground", "music"):
        v = getattr(args, key, None)
        if v is not None:
            edit[key] = v
    try:
        if not edit and not args.reset and not args.reset_all:
            cur = H.current(args.mod_folder, game=args.game)
            st = cur["standing"]
            report({"ok": True, "reads": cur["reads"], "rows": rows_json(cur["rows"]),
                    "above": [str(a) for a in st["above"]], "mine": str(st["mine"]),
                    "mine_exists": st["mine"].is_file()})
            print(f"the game reads its vehicle table from {cur['reads']}:")
            for i in range(10):
                print(f"  {H.say(cur['rows'][i])}"
                      + ("" if not cur["rows"][i]["changed"] else "  [changed]"))
            if st["above"]:
                print(f"  ({st['above'][0].parents[3].name} loads before {args.mod_folder} and owns the table)")
            return 0
        if (edit or args.reset) and not args.vehicle:
            return refuse("world-handling needs --vehicle NAME for an edit or --reset (or --reset-all)")
        mode = H.vehicle(args.vehicle) if args.vehicle else None
        out = H.put(args.mod_folder, game=args.game, edits={mode: edit} if edit else None,
                    reset=[mode] if args.reset else (), reset_all=args.reset_all, dry_run=args.dry_run)
    except (H.HandlingRefused, ValueError) as e:
        return refuse(str(e))
    report({"ok": True, "dry_run": bool(args.dry_run), "path": out["path"], "done": out["done"],
            "backup": out["backup"], "said": {H.VEHICLES[m][1]: w for m, w in out["said"].items()},
            "rows": rows_json(out["rows"]), "to_stock": out["to_stock"]})
    head = "PLAN (dry run -- nothing written)" if args.dry_run else "vehicle handling"
    print(f"{head}:")
    for m, words in out["said"].items():
        print(f"  {H.vehicle_words(m)}: {', '.join(words)}")
    for m in range(10):
        if out["rows"][m]["changed"] or m in out["said"]:
            print(f"    -> {H.say(out['rows'][m])}")
    verb = {"written": "would write" if args.dry_run else "wrote", "unchanged": "left as it was",
            "deleted": "would delete" if args.dry_run else "deleted (every vehicle is the game's own again)",
            "none": "nothing to write (every vehicle is the game's own)"}[out["done"]]
    print(f"  {verb}: {out['path']}")
    if out["backup"]:
        print(f"  (the table that was there, not written by the kit, is kept as {out['backup']})")
    if not args.dry_run and out["done"] in ("written", "deleted"):
        print("  The game reads it at every world-map load: no relaunch, the next world load takes it.")
    return 0


def _cmd_world_boat(args: argparse.Namespace) -> int:
    """A boat of your own on the world map (world/boat.py, rung C44): a point on the water, a name, and the game's own
    way aboard -- the Blue Narciss hull in every world state the game's own boat is not in, parked where you leave it."""
    import json
    from pathlib import Path
    from .world import boat as BT

    def report(out):
        if args.report_json:
            Path(args.report_json).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")

    def refuse(msg):
        print(msg, file=sys.stderr)
        report({"ok": False, "refused": {"gate": "boat", "message": msg, "detail": "", "where": []}})
        return 2

    def say_boat(b):
        gate = f", only while story flag {b['when']} is set" if b.get("when") is not None else ""
        hull = f", hull model {b['model']}" if b.get("model", BT.HULL) != BT.HULL else ""
        return (f"{b.get('name') or '?'} at ({b['at'][0]:g}, {b['at'][1]:g}) (nameplate case {b['case']}{gate}{hull}), "
                f"in world states {', '.join(str(s) for s in b.get('states', []))}")

    try:
        if args.remove:
            out = BT.remove(mod_folder=args.mod_folder, game=args.game, dry_run=args.dry_run)
            report({"ok": True, "dry_run": bool(args.dry_run), "removed": out["had"], "written": out["written"],
                    "deleted": out["deleted"], "backups": out["backups"]})
            print(("PLAN (dry run -- nothing written): take out " if args.dry_run else "took out ")
                  + say_boat(out["had"]))
            for nm in out["written"]:
                print(f"  {nm}: the boat's entry, landing function and Main_Init line out")
            for nm in out["deleted"]:
                print(f"  {nm}: {'would be deleted' if args.dry_run else 'deleted'} -- nothing of the folder's own was "
                      "left in it")
            return 0
        if args.at is None:
            b = BT.deployed(args.mod_folder, game=args.game)
            report({"ok": True, "boat": b})
            print(f"{args.mod_folder}'s boat: " + (say_boat(b) if b else "none (world-boat --at X,Z places one)"))
            return 0
        out = BT.place(args.at, mod_folder=args.mod_folder, name=args.name, when=args.when, model=args.model,
                       game=args.game, dry_run=args.dry_run)
    except (BT.BoatRefused, ValueError) as e:
        return refuse(str(e))
    w1 = out["water"][1]
    report({"ok": True, "dry_run": bool(args.dry_run), "at": out["at"], "name": out["name"], "case": out["case"],
            "stamp": out["stamp"], "when": out["when"], "water": out["water"], "disc4": out["disc4"],
            "states": [s["state"] for s in out["states"]], "skipped": out["skipped"], "written": out["written"],
            "unchanged": out["unchanged"], "backups": out["backups"], "moved": out["moved"], "had": out["had"],
            "reused": out["reused"], "model": out["model"], "rehulled": out["rehulled"]})
    print("PLAN (dry run -- nothing written):" if args.dry_run else "the boat:")
    print(f"  {out['name']} floats at ({out['at'][0]:g}, {out['at'][1]:g}) on topograph {w1['topograph']}, "
          f"ground to stand on {w1['land']:g} units away (at {w1['land_at'][0]:g}, {w1['land_at'][1]:g})")
    print(f"  its nameplate: case {out['case']}" + (" (the name it already had)" if out["reused"] else ""))
    if out["when"] is not None:
        print(f"  it appears only while story flag {out['when']} is set")
    if out["model"] != BT.HULL or out["rehulled"]:
        h = next((h for h in BT.hulls(game=args.game) if h["id"] == out["model"]), None)
        where = (f" ({h['name']}, in {h['folder']})" if h["folder"] else f" ({h['name']})") if h else ""
        print(f"  its hull: model {out['model']}{where}" + (" -- a new hull" if out["rehulled"] else ""))
    print(f"  in world states {', '.join(str(s['state']) for s in out['states'])}")
    for sk in out["skipped"]:
        print(f"    not in {sk['state']}: {sk['why']}")
    if out["moved"]:
        print("  MOVED: a save's parked place belongs to the old point, so the boat starts here again")
    verb = "would write" if args.dry_run else "wrote"
    for nm in out["written"]:
        print(f"  {verb}: {nm} (every language)")
    for nm in out["unchanged"]:
        print(f"  left as it was: {nm}")
    if not args.dry_run:
        print("  RELAUNCH the game once for the name (the world's name table is read at launch); the scripts load "
              "at the next world load.")
    return 0


def _cmd_world_landmark(args: argparse.Namespace) -> int:
    """The front door for an enterable place on the world map (world/landmark.py): a world point, the field it
    enters and its name -- the lanes, the nameplate case and the building's collision law chosen for you, every
    choice printed in words. ``world-entrance`` stays the workshop behind it."""
    import json
    from pathlib import Path
    from .world import landmark as LM

    def report(out):
        if args.report_json:
            Path(args.report_json).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")

    if args.list:
        rows = LM.deployed(args.mod_folder, game=args.game)
        report({"ok": True, "landmarks": rows})
        if not rows:
            print(f"{args.mod_folder} holds no landmarks (no entrance of its own in its world dispatchers).")
            return 0
        print(f"{len(rows)} landmark{'s' if len(rows) != 1 else ''} in {args.mod_folder}:")
        for r in rows:
            x, z = r["at"]
            what = f'"{r["name"]}"' if r.get("name") and r["route"] == "direct" else \
                (r.get("name") or "(no nameplate)")
            dest = f"field {r['enters']}" if r.get("enters") is not None else f"case {r.get('case')}"
            how = "custom" if r["route"] == "direct" else "the game's own entrance"
            where = f"; the way out of blank world {r['world']}" if r.get("world") is not None else                 f"; in {len(r['worlds'])} world state{'s' if len(r['worlds']) != 1 else ''}"
            print(f"  cell {r['cell']} about world ({x:g}, {z:g}), block {r['block']}: {what} -> {dest} ({how}"
                  + (f", nameplate case {r['case']}" if r["route"] == "direct" and r.get("case") else "")
                  + f"{where})"
                  + (f"; a dot on the world map (location {r['dot']})" if r.get("dot") is not None else ""))
        return 0
    if args.dots:
        try:
            rows = LM.write_dots(args.mod_folder, show=args.map_dot, dry_run=args.dry_run, game=args.game)
        except (LM.LandmarkRefused, ValueError) as e:
            print(str(e), file=sys.stderr)
            report({"ok": False, "refused": {"gate": "landmark", "message": str(e), "detail": "", "where": []}})
            return 2
        report({"ok": True, "dry_run": bool(args.dry_run), "dots": rows})
        if not rows:
            print(f"{args.mod_folder} holds no named custom landmark: no dot to write.")
            return 0
        head = "PLAN (dry run -- nothing written)" if args.dry_run else "dots on the world map"
        print(f"{head} for {len(rows)} landmark{'s' if len(rows) != 1 else ''} in {args.mod_folder}:")
        for r in rows:
            d, name = r["dot"], r["row"]["name"]
            if r["kept"]:
                print(f'  "{name}": already has its dot, kept: {d["line"]}')
            elif args.map_dot == "off":
                print(f'  "{name}": ' + ("dot taken out" if d.get("removed") else "had no dot"))
            else:
                print(f'  "{name}": {"would write" if args.dry_run else "wrote"} {d["line"]}')
        if not args.dry_run:
            print("  The game reads the dots at every world load (no relaunch). They need the Dream World IX engine "
                  "(patch s175).")
        return 0
    if args.remove:
        if args.enters is not None or args.building:
            print("--remove takes the landmark out: name it by --at WX,WZ or --name, nothing else", file=sys.stderr)
            return 2
        try:
            out = LM.remove(mod_folder=args.mod_folder, at=(tuple(args.at) if args.at else None),
                            name=None if args.at else args.name, keep_building=args.keep_building,
                            dry_run=args.dry_run, skip_mirror=args.skip_mirror, disc=args.disc, game=args.game)
        except (LM.LandmarkRefused, RuntimeError, FileNotFoundError, ValueError) as e:
            print(str(e), file=sys.stderr)
            report({"ok": False, "dry_run": bool(args.dry_run), "refused": {"gate": "landmark", "message": str(e),
                                                                             "detail": "", "where": []}})
            return 2
        print("PLAN (dry run -- nothing changed): would remove" if args.dry_run else "removed")
        for w in out["words"]:
            print(f"  {w}")
        report({"ok": True, "dry_run": bool(args.dry_run), "removed": out["row"], "words": out["words"],
                "dispatchers": out["dispatchers"], "deleted": out["deleted"], "tiles": out["tiles"],
                "names": out["names"], "dot": out.get("dot"), "refused": None})
        if not args.dry_run and out["row"].get("world") is not None:
            print("  In the game: re-enter the blank world, or the World tab's Show in game (an in-place reload "
                  "re-reads its script and ground: no relaunch).")
        elif not args.dry_run:
            print("  RELAUNCH the game to apply (world scripts and names are read at launch).")
        return 0
    if args.at is None or args.enters is None:
        print("give the place and what it enters: --at WX,WZ --enters FIELD (or --list, or --remove)",
              file=sys.stderr)
        return 2
    try:
        out = LM.place(tuple(args.at), args.enters, mod_folder=args.mod_folder, name=args.name,
                       building=args.building, building_at=(tuple(args.building_at) if args.building_at else None),
                       walk_on=args.walk_on, route=args.route, case=args.case, allow_shadow=args.allow_shadow,
                       disc=args.disc, map_dot=args.map_dot, game=args.game, dry_run=args.dry_run,
                       skip_mirror=args.skip_mirror)
    except (LM.LandmarkRefused, RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        report({"ok": False, "dry_run": bool(args.dry_run), "refused": {"gate": "landmark", "message": str(e),
                                                                         "detail": "", "where": []}})
        return 2
    p, info = out["plan"], out["info"]
    title = f'"{p["name"]}"' if p.get("name") else f"into field {p['enters']}"
    print(("PLAN (dry run -- nothing written): a landmark " if args.dry_run else "placed a landmark ") + title)
    for w in p["words"]:
        print(f"  {w}")
    wrote, langs = info.get("dispatchers_written") or [], info.get("langs") or []
    if wrote:
        print(f"  {'would write' if args.dry_run else 'wrote'} its trigger into {len(wrote)} world state"
              f"{'s' if len(wrote) != 1 else ''} x {len(langs)} languages")
    if info.get("dispatchers_skipped"):
        print(f"  already in place in {len(info['dispatchers_skipped'])} world state(s): unchanged")
    print(f"  {info.get('tiles_set', 0)} ground triangle{'s' if info.get('tiles_set', 0) != 1 else ''} "
          f"{'would become' if args.dry_run else 'are now'} its trigger tiles on block {tuple(info['block'])}")
    b = info.get("building")
    if b and not b.get("planned"):
        print(f"  building written: {b['verts']} vertices, {b['tris']} triangles")
    dot = out.get("dot")
    if dot and dot.get("line"):
        verb = "would write" if args.dry_run else ("left as it was" if dot["done"] == "unchanged" else "wrote")
        print(f"  {verb} its dot on the world map into {dot['path']}: {dot['line']}")
    elif dot and dot.get("removed"):
        print(f"  {'would take' if args.dry_run else 'took'} its old dot off the world map ({dot['path']})")
    warnings = list(p["warnings"]) + [info[k] for k in ("warning", "tile_area_warning", "fresh_warning")
                                      if info.get(k)] + list(info.get("notes") or [])
    for w in warnings:
        print(f"  !! {w}")
    report({"ok": True, "dry_run": bool(args.dry_run), "at": list(p["at"]), "cell": list(p["cell"]),
            "block": list(info["block"]), "blocks": [list(info["block"])], "enters": p["enters"],
            "route": p["route"], "case": p["case"], "name": p.get("name"), "words": p["words"], "world": p.get("world"),
            "dot": p.get("dot"),
            "warnings": warnings, "tiles": info.get("tiles_set", 0), "center": list(p["at"]), "refused": None,
            "written": [info["terrain_override"]] if info.get("terrain_override") else []})
    if not args.dry_run and p.get("world") is not None:          # (rung C32's lab: the in-place reload picks it up)
        print(f"  In the game: re-enter blank world {p['world']}, or the World tab's Show in game (an in-place reload "
              "re-reads its script and ground: no relaunch), then walk to "
              f"({p['at'][0]:g}, {p['at'][1]:g})" + (" and press Confirm on its tiles." if not args.walk_on else "."))
    elif not args.dry_run:
        print("  RELAUNCH the game to apply (a world script or a new name is read at launch), then walk to "
              f"({p['at'][0]:g}, {p['at'][1]:g})" + (" and press Confirm on its tiles." if not args.walk_on else "."))
    return 0


def _cmd_world_fuse(args: argparse.Namespace) -> int:
    """Validate + deploy a multi-placement transplant LAYOUT (the cross-donor FUSE): several
    verbatim landmasses in adjacent target rects, every shared border certified open water
    (see world/fuse.py -- the fuse law). Layout = a toml of [[placement]] tables."""
    import tomllib
    from .world import fuse as FU, transplant as TR
    try:
        with open(args.layout, "rb") as fh:
            doc = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as e:
        print(f"cannot read {args.layout}: {e}", file=sys.stderr)
        return 2
    # a blank world's recipe (rung C31) carries its target: compose into that world's namespace, all open sea
    if doc.get("target_disc") is not None:
        ft = int(doc["target_disc"])
        if args.target_disc is None:
            args.target_disc = ft
        elif int(args.target_disc) != ft:
            print(f"the recipe composes into disc {ft} (its target_disc), not --target-disc {args.target_disc}",
                  file=sys.stderr)
            return 2
    if doc.get("all_sea_target") and not args.all_sea_target:
        args.all_sea_target = True
    rows = doc.get("placement", [])
    compose_tables = [t for t in FU.COMPOSE_TABLES if t != "placement" and doc.get(t)]
    if not rows and not compose_tables:
        print("the layout has no [[placement]] tables (nor any compose table: "
              + ", ".join(f"[[{t}]]" for t in FU.COMPOSE_TABLES if t != "placement") + ")",
              file=sys.stderr)
        return 2
    try:
        placements = []
        for i, row in enumerate(rows):
            for req in ("cell", "donor", "size"):
                if req not in row:
                    raise ValueError(f"[[placement]] #{i}: missing '{req}'")
            pl = {"cell": tuple(int(v) for v in row["cell"]),
                  "donor": tuple(int(v) for v in row["donor"]),
                  "size": tuple(int(v) for v in row["size"]),
                  "rot": int(row.get("rot", 0))}
            sh = row.get("shift", (0.0, 0.0))
            pl["shift"] = "auto" if sh == "auto" else tuple(float(v) for v in sh)
            if "land_margin" in row:
                pl["land_margin"] = float(row["land_margin"])
            if "strips" in row:
                pl["strips"] = row["strips"]
            # tweak builders: grow cuts + the SHORE tweaks (the productized
            # island-B pattern -- optional [placement.bank_lower] /
            # [placement.virgin_mint] sub-tables, same builder as the
            # world-transplant flags). Attached as a FACTORY, not a list:
            # tweak objects are stateful and fuse_layout applies each placement
            # twice (gates + deploy), rebuilding fresh per pass.
            def _build_tweaks(row=row, donor=pl["donor"], size=pl["size"],
                              notes=None):
                tw, n = TR.build_grow_tweaks(donor, size,
                                             grow_cut=row.get("grow_cut", ()),
                                             grow_cut_z=row.get("grow_cut_z", ()),
                                             disc=args.disc, game=args.game)
                n = list(n)
                if (row.get("bank_lower") is not None
                        or row.get("virgin_mint") is not None):
                    from .world import coastmorph as CM
                    shore, n2 = CM.build_shore_tweaks(
                        donor, size,
                        bank=row.get("bank_lower"), mint=row.get("virgin_mint"),
                        disc=args.disc, game=args.game)
                    tw = list(tw) + shore
                    n += n2
                if notes is not None:
                    notes.extend(n)
                return tw
            notes = []
            tweaks = _build_tweaks(notes=notes)   # validate early, collect notes
            for n in notes:
                print(f"placement #{i}: {n}")
            if tweaks:
                pl["tweaks_factory"] = _build_tweaks
            placements.append(pl)
        if compose_tables:
            # THE COMPOSED WORLD (audit rec 16): base mint -> relief -> nav-stamp, one toml.
            out = FU.compose_layout(args.mod_folder, doc, placements=placements,
                                    disc=args.disc, game=args.game,
                                    allow_overwrite=args.allow_overwrite,
                                    dry_run=args.dry_run, skip_mirror=args.skip_mirror,
                                    target_disc=args.target_disc,
                                    all_sea_target=args.all_sea_target)
            head = "COMPOSE PLAN (dry run -- nothing written)" if out["dry_run"] else \
                ("composed layout deployed" if out["clean"] else "compose STOPPED")
            print(f"{head}: tiers base-mint -> relief -> nav-stamp")
            for g in out["gates"]:
                mark = "ok" if g["ok"] else "FAIL"
                extra = ""
                if g["gate"] == "manifest-drift":
                    if g["n_diverged"]:
                        extra = (f"  {g['n_diverged']} manifest-recorded file(s) diverged "
                                 f"on disk (e.g. {g['diverged'][0]})"
                                 + ("" if g["ok"] else " -- a hand edit or a foreign "
                                    "session; pass --allow-overwrite to build over them"))
                elif g.get("skipped"):
                    mark, extra = "SKIP", f"  {g['skipped']}"
                elif not g["ok"]:
                    extra = f"  {g.get('error', '')}"
                elif "files" in g:
                    extra = f"  wrote {g['files']} file(s)"
                print(f"  GATE {g['gate']}: {mark}{extra}")
            if not out["dry_run"] and out["clean"]:
                print(f"manifest -> {out['manifest']}")
                print("  re-enter the world map (or ~ -> Go -> Reload overworld on "
                      "a state) to apply. Needs the CUSTOM engine (s34 + Donor.txt).")
            return 0 if out["clean"] else 2
        out = FU.fuse_layout(args.mod_folder, placements, disc=args.disc, game=args.game,
                             allow_overwrite=args.allow_overwrite, dry_run=args.dry_run,
                             skip_mirror=args.skip_mirror, target_disc=args.target_disc,
                             all_sea_target=args.all_sea_target)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    head = "LAYOUT PLAN (dry run -- nothing written)" if out["dry_run"] else \
        ("fused layout deployed" if out["clean"] else "layout REFUSED -- nothing written")
    print(f"{head}: {len(out['placements'])} placement(s)")
    for i, s in enumerate(out["placements"]):
        (rnx, rny) = s["size"]
        print(f"  #{i}: donor {tuple(s['donor'])}+{rnx}x{rny} -> cell {tuple(s['cell'])} "
              f"(rot {s['rot']}, clean={s['clean']})")
    for g in out["fuse_gates"]:
        mark = "ok" if g["ok"] else "FAIL"
        extra = ""
        if g["gate"].startswith("fuse["):
            extra = f"  plane={g['plane']:g} rows={g['rows']}"
            if g["n_bad"]:
                extra += f" bad={g['n_bad']} e.g. {g['bad'][0]}"
            if g.get("grade_jumps"):
                extra += f" grade-jumps={g['grade_jumps']} (reported, not failing)"
        elif g["gate"] == "existing-overrides" and g["n_files"]:
            extra = f"  {g['n_files']} file(s) already deployed at target cells" + \
                ("" if g["ok"] else " -- pass --allow-overwrite to re-deploy over them")
        elif g["gate"].startswith("placement") and not g["ok"]:
            extra = f"  failing gates: {', '.join(g['bad'])}"
        print(f"  GATE {g['gate']}: {mark}{extra}")
    if out["deployed"]:
        print(f"deployed {len(out['deployed'])} file(s); RELAUNCH (or exit+re-enter the "
              f"overworld) to apply. Needs the CUSTOM engine (s34 + Donor.txt).")
    return 0 if out["clean"] else 2


def _cmd_world_environment(args: argparse.Namespace) -> int:
    """Emit Memoria's ``Environment.txt`` into a mod folder from a ``[world_environment]`` toml -- overworld
    weather (mist/rain/light), world effects, and place alternate-forms. No DLL (a stock-Memoria seam);
    RELAUNCH to apply."""
    import tomllib
    from .world import environment as ENV
    try:
        with open(args.config, "rb") as fh:
            doc = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as e:
        print(f"cannot read {args.config}: {e}", file=sys.stderr)
        return 2
    cfg = doc.get("world_environment", doc)             # accept a [world_environment] block or a bare doc
    problems = ENV.validate_environment(cfg)
    if problems:
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        return 2
    if args.dry_run:
        print(ENV.build_environment_txt(cfg), end="")
        return 0
    from . import config as C
    try:
        dest = ENV.write_environment(cfg, mod_folder=args.mod_folder, game=args.game)
        rep = ENV.stack_report(cfg, mod_folder=args.mod_folder, game_dir=C.find_game_path(args.game))
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"wrote {dest}")
    print("  RELAUNCH the game (or re-enter the overworld) to apply.")
    # THE STACK (terrain study defect 20): what the other stacked Environment.txt files set for the same keys
    if not rep["in_stack"]:
        print(f"  NOTE: '{args.mod_folder}' is not in Memoria.ini [Mod] FolderNames, so nothing loads this file.")
    verb = "replaces" if cfg.get("stack", "replace") == "replace" else "ORs with"
    for src, line in rep["below"]:
        print(f"  {verb} {src}: `{line}`")
    for src, line in rep["above"]:
        print(f"  !! WARNING: {src} is higher priority and is read after this file: `{line}` still applies on top "
              f"of yours (another condition ORs in; a Clear drops yours)")
    for src, line in rep["clean"]:
        print(f"  !! WARNING: {src}: `{line}` does nothing -- the parser reads `Clear`, not the `Clean` that "
              f"Memoria's shipped Environment.txt header documents")
    return 0


def _cmd_world_minimap(args: argparse.Namespace) -> int:
    """Composite the mod folder's deployed overworld land onto the in-game all-world map image."""
    from .world import navimap as NM
    try:
        s = NM.composite_world_map(args.mod_folder, disc=args.disc, dry_run=args.dry_run,
                                   target_disc=args.target_disc)
    except (ValueError, FileNotFoundError, ConfigError) as e:
        print(str(e), file=sys.stderr)
        return 2
    head = "PLAN (dry run -- nothing written)" if s["dry_run"] else "world map composited"
    print(f"{head}: {s['blocks']} deployed block(s), {s['tris']} land tris drawn "
          f"(fill {s['fill']}, art rect {tuple(s['art_rect'])})")
    print(f"  base: {s['source']}")
    charts = [("all-world", s["erased"])] + ([("Mist", s["mist"]["erased"])] if s["mist"] else [])
    for chart, sites in charts:
        for r in sites:
            x0, y0, x1, y1 = r["window"]
            where = f"{chart} chart px ({x0},{y0})-({x1},{y1})"
            if r.get("skipped"):
                print(f"  erase: {where}: {r['removed_px']} px of removed land SKIPPED -- {r['skipped']} "
                      f"(best overlap {r['iou']})")
            else:
                drift = f", its drift predicts {r['expected']}" if "expected" in r else ""
                print(f"  erase: {where}: {r['erased_px']} px repainted ({r.get('to_halo_px', 0)} as halo, "
                      f"{r.get('halo_to_sea_px', 0)} halo to open sea); the chart sits {r['shift']} px off the "
                      f"geometry here{drift} (overlap {r['iou_unshifted']} -> {r['iou']})")
    if not s["dry_run"]:
        print(f"  -> {s['out']}")
        if s["mist"]:
            print(f"  -> {s['mist']['out']}  (the Mist chart: disc 1 below scenario 5990)")
        print("  RELAUNCH to apply; the override must sit ABOVE any folder shipping its own "
              "map PNG (MoguriMain) in Memoria.ini FolderNames AND Priorities (edit BOTH, same "
              "order, game+launcher closed -- the launcher rewrites FolderNames from Priorities).")
    return 0


def _cmd_world_render(args: argparse.Namespace) -> int:
    """Offline textured render of deployed overworld blocks (``world.render``, promoted from the Path D
    render gate). READ-ONLY over the install; a report, never a build failure -- exit 0 with diffs printed."""
    import dataclasses as _dc
    from pathlib import Path
    from .world import render as R
    try:
        if args.around:
            try:
                wx, wz = (float(v) for v in args.around.split(","))
            except ValueError:
                print(f"--around wants WX,WZ (world coords), got {args.around!r}", file=sys.stderr)
                return 2
            site = R.RenderSite(cells=R.cells_around(wx, wz, radius=args.radius),
                                disc=args.disc if args.disc is not None else 9,
                                mod_folder=args.mod_folder or "FF9CustomMap-world",
                                mod_root=Path(args.mod_root) if args.mod_root else None)
            batches = R.load_batches(site, stock=args.stock)
            if not batches:
                print(f"no deployed .ff9mesh under {site.mod_root or site.mod_folder} Disc{site.disc} near "
                      f"({wx:g},{wz:g}) -- nothing to render", file=sys.stderr)
                return 2
            gy = args.ground_y if args.ground_y is not None else \
                R.ground_y_near(batches, wx, wz)
            views = R.views_around(wx, wz, ground_y=gy)
        else:
            try:
                site, views = R.PRESETS[args.preset]
            except KeyError:
                print(f"unknown preset {args.preset!r} (have: {', '.join(sorted(R.PRESETS))})",
                      file=sys.stderr)
                return 2
            if args.disc is not None or args.mod_folder or args.mod_root:
                site = _dc.replace(site, disc=args.disc if args.disc is not None else site.disc,
                                   mod_folder=args.mod_folder or site.mod_folder,
                                   mod_root=Path(args.mod_root) if args.mod_root else site.mod_root)
            batches = R.load_batches(site, stock=args.stock)
            if not batches:
                print(f"no deployed .ff9mesh under {site.mod_folder} Disc{site.disc} -- "
                      "nothing to render", file=sys.stderr)
                return 2
        if args.views:
            keep = {v.strip() for v in args.views.split(",")}
            unknown = keep - set(views)
            if unknown:
                print(f"unknown view(s) {sorted(unknown)} (have: {', '.join(views)})",
                      file=sys.stderr)
                return 2
            views = {n: v for n, v in views.items() if n in keep}
        out = Path(args.out)
        nt = sum(len(t) for _, _, _, t in batches)
        print(f"[world-render] {len(batches)} part batches, {nt} tris, {len(views)} views -> {out}")
        imgs = {vn: R.raster(v, batches, vn, site=site, out_dir=out)
                for vn, v in views.items()}
        if args.diff:
            from PIL import Image as _Img
            ref = Path(args.diff)
            print(f"[world-render] diff vs {ref} (report only -- never a failure):")
            for vn, img in imgs.items():
                rp = ref / f"{vn}.png"
                if not rp.is_file():
                    print(f"   diff {vn}: no reference {rp.name}, skipped")
                    continue
                import numpy as _np
                R.diff(img, _np.asarray(_Img.open(rp).convert("RGB")), vn, out_dir=out)
    except (ConfigError, FileNotFoundError, RuntimeError, ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(f"\n{R.BLIND_SPOTS}")
    return 0


def _story_set_by(args, when):
    """For a story change on a FLAG condition: which script the game loads sets that flag (``flagwriters.report``),
    once per command (the receipt and the report JSON share it); None for another condition or no install. Rung C30:
    a flag nothing sets never becomes true, so the change would be authored and never happen in play."""
    if when is None:
        return None
    memo = getattr(args, "_story_set_by", None)
    if memo is not None and memo[0] == when:
        return memo[1]
    from . import flagwriters as FW
    from .config import find_game_path
    from .world.forms import condition_flag
    bit, rec = condition_flag(when), None
    if bit is not None:
        try:
            game = find_game_path(getattr(args, "game", None))
            rec = FW.report(game, bit, cache=FW.default_cache(game))
        except (ConfigError, OSError, ValueError) as e:
            rec = {"flag": bit, "writers": [], "text": f"Who sets story flag {bit} could not be read: {e}",
                   "state": "warn", "scripts": 0, "error": str(e)}
    args._story_set_by = (when, rec)
    return rec


def _print_set_by(rec) -> None:
    if rec is not None:
        print(f"  {rec['text']}")


def _forms_report_json(args, cell, *, res=None, refused=None) -> None:
    """``world-forms --building2/--entrance2 --report-json``: the story change's verdict as data, in the shape the World
    tab's cards read (``{"ok", "dry_run", "center", "blocks", "written", "report", "refused"}``; the story card, rung
    C29). The printed receipt is unchanged."""
    path = getattr(args, "report_json", None)
    if not path:
        return
    import json
    x, y = cell
    centre = list(args.at) if getattr(args, "at", None) else [64.0 * x + 32.0, -(64.0 * y + 32.0)]
    out = {"ok": refused is None, "dry_run": bool(args.dry_run), "center": centre, "blocks": [[x, y]], "written": [],
           "report": None, "refused": None}
    if res is not None:
        plans = res["plans"]
        first = plans[0]
        disc4 = True if any(p["disc"] == 4 for p in plans) else (False if "refused" in str(first.get("disc4", ""))
                                                                  else None)
        rep = {"kind": first.get("kind") or first.get("mode"), "when": first.get("condition"),
               "arms": [p["disc"] for p in plans if p.get("arm")], "disc4": disc4,
               "disc4_note": first.get("disc4"), "set_by": _story_set_by(args, getattr(args, "when", None))}
        f = first.get("fill") or {}
        if "fill" in first:
            rep.update(fill_tris=f.get("fill_tris", 0), hole_u2=f.get("hole_u2"),
                       footprint_blocked=first.get("footprint_blocked", 0), entrances=first.get("entrances") or [])
        if "mode" in first:
            rep.update(tags=first["tags"], tags_before=first["tags_before"], changed=first["changed"])
        out["report"] = rep
        out["written"] = [w for p in plans for w in p.get("written", [])]
    if refused is not None:
        gate = "entrance" if isinstance(refused, ValueError) and "entrance" in str(refused) else "story"
        out["refused"] = {"gate": gate, "message": str(refused).splitlines()[0], "detail": "",
                          "where": [centre]}
    from pathlib import Path
    Path(path).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")


def _cmd_world_blank(args: argparse.Namespace) -> int:
    """``world-blank``: register a blank world in a mod folder, report it, or take it back (``world.blankworld``,
    editor rung C31)."""
    import json
    from .world import blankworld as BW
    game = find_game_path(args.game)
    out = {"ok": True, "refused": None}
    try:
        if args.status:
            out["status"] = BW.status(game, args.mod_folder)
        elif args.remove:
            out["removed"] = BW.remove(game, args.mod_folder, dry_run=args.dry_run)
        else:
            out["made"] = BW.make(game, args.mod_folder, world_id=args.id, name=args.name, dry_run=args.dry_run)
        out["status"] = out.get("status") or (BW.status(game, args.mod_folder) if not args.dry_run else None)
    except (ValueError, OSError) as e:
        out.update(ok=False, refused={"gate": "blank", "message": str(e)})
        print(f"refused: {e}", file=sys.stderr)
    if args.report_json:
        from pathlib import Path
        Path(args.report_json).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    if not out["ok"]:
        return 2
    st = out.get("status") or {}
    if "made" in out:
        m = out["made"]
        verb = "would register" if m["dry_run"] else ("registers" if m["already"] else "registered")
        print(f"{args.mod_folder} {verb} blank world {m['id']} ({m['name']}): `{m['line']}`; its dispatcher "
              f"{'would be' if m['dry_run'] else 'was'} written in {len(m['written'])} language(s)"
              + (" (the rest were there)" if m["already"] else ""))
        if m["relaunch"] and not m["dry_run"]:
            print("  RELAUNCH the game once: the world registers at launch. Its land goes under "
                  "FF9_Data/WorldMap/Disc9 (world verbs: --target-disc 9 --all-sea-target).")
    elif "removed" in out:
        r = out["removed"]
        print(f"{args.mod_folder} {'would take' if r['dry_run'] else 'took'} blank world {r['id']} ({r['name']}) back: "
              f"its WorldScene line and {len(r['removed'])} dispatcher copies"
              + (f"; kept {len(r['kept'])} edited copies: {', '.join(r['kept'])}" if r["kept"] else "")
              + ". Its land (Disc9) stays.")
    if st:
        if st["registered"]:
            print(f"  blank world {st['id']} ({st['name']}) in {st['folder']}: dispatcher in "
                  f"{len(st['scripts'])} language(s), {st['blocks']} block(s) of land"
                  + ("" if st["loaded"] else f" -- {st['folder']} is NOT in Memoria.ini's FolderNames: the game "
                                              "does not load it"))
        else:
            print(f"  {st['folder']} registers no blank world"
                  + (f" ({st['blocks']} block(s) of Disc9 land wait for one)" if st["blocks"] else ""))
        for e in st["elsewhere"]:
            print(f"  {e['folder']} registers blank world {e['id']} ({e['name']})")
    return 0


def _cmd_world_forms(args: argparse.Namespace) -> int:
    """List the 26 overworld cells that switch block form with a place, and with ``--mod-folder``/``--stack`` every
    deployed override that replaces only one form of one (terrain study defect 19). Exit 1 when a live form-1 edit
    has no form-2 override beside it."""
    from . import config as C
    from .world import forms as FM
    if getattr(args, "entrance2", None):
        # A CUSTOM FORM CELL'S ENTRANCE IN FORM 2 (engine patch s92): the event bits of its two grounds
        from .world import formentrance as FE
        if not args.mod_folder or args.stack:
            print("--entrance2 needs --mod-folder (one folder)", file=sys.stderr)
            return 2
        x, y, mode = args.entrance2
        try:
            x, y = int(x), int(y)
        except ValueError:
            print(f"--entrance2 X Y {{{'|'.join(FE.MODES)}}}: X and Y are the cell", file=sys.stderr)
            return 2
        try:
            res = FE.apply(args.mod_folder, x, y, mode, disc=args.disc, game=args.game, dry_run=args.dry_run,
                           when=args.when)
        except (ValueError, ConfigError, FileNotFoundError) as e:
            print(f"refused: {e}", file=sys.stderr)
            _forms_report_json(args, (x, y), refused=e)
            return 2
        _forms_report_json(args, (x, y), res=res)
        for line in FE.receipt(res):
            print(line)
        _print_set_by(_story_set_by(args, args.when))
        print("(dry run: nothing written)" if args.dry_run else
              "  needs the custom engine (patch s92); the change shows on the next world load")
        return 0
    if getattr(args, "building2", None):
        # A CUSTOM FORM CELL'S BUILDING IN FORM 2 (engine patches s92 + s93): Object2 + the Terrain2 it needs
        from .world import formobject as FO
        if not args.mod_folder or args.stack:
            print("--building2 needs --mod-folder (one folder)", file=sys.stderr)
            return 2
        x, y, what = args.building2
        try:
            x, y = int(x), int(y)
        except ValueError:
            print("--building2 X Y {none|keep|PATH.obj}: X and Y are the cell", file=sys.stderr)
            return 2
        try:
            res = FO.apply(args.mod_folder, x, y, what, at=tuple(args.at) if args.at else None, disc=args.disc,
                           game=args.game, dry_run=args.dry_run, when=args.when)
        except (ValueError, ConfigError, FileNotFoundError) as e:
            print(f"refused: {e}", file=sys.stderr)
            _forms_report_json(args, (x, y), refused=e)
            return 2
        _forms_report_json(args, (x, y), res=res)
        for line in FO.receipt(res):
            print(line)
        _print_set_by(_story_set_by(args, args.when))
        if args.dry_run:
            print("(dry run: nothing written)")
        else:
            print("  needs the custom engine (patches s92 + s93); the change shows on the next world load")
        return 0
    if args.arm or args.disarm:
        # ARM A CUSTOM FORM CELL (engine patch s92): its Form.txt condition; the Terrain2 comes from --form 2
        if not args.mod_folder or args.stack:
            print("--arm/--disarm need --mod-folder (one folder)", file=sys.stderr)
            return 2
        if args.arm and not args.when:
            print("--arm needs --when \"<NCalc condition>\", e.g. --when \"(GetEventGlobalByte(1089) & 1) != 0\"",
                  file=sys.stderr)
            return 2
        x, y = args.arm or args.disarm
        try:
            root = C.find_mod_root(C.find_game_path(args.game), args.mod_folder)
            dest = FM.write_condition(root, args.disc, x, y, args.when if args.arm else None)
        except (ValueError, ConfigError, FileNotFoundError) as e:
            print(str(e), file=sys.stderr)
            return 2
        if args.disarm:
            print(f"disarmed Block[{x}][{y}] (Disc{args.disc}): removed {dest.name}; its Terrain2, if any, stays (it "
                  f"never shows without a condition)")
            return 0
        print(f"armed Block[{x}][{y}] (Disc{args.disc}): {dest}")
        print(f"  it switches to its Terrain2 once per world load when: {args.when.strip()}")
        print(f"  next: edit that ground with world-terrain --form 2 (it writes Terrain2; the engine arms the cell only "
              f"once that file exists). Needs the custom engine (patch s92): stock Memoria ignores both files.")
        return 0
    print("The 26 cells that switch block form, by place (ff9.cs w_worldChangeBlockSet; default condition):")
    for place, cells in FM.PLACE_CELLS.items():
        where = "every disc" if place in FM.FLAG_PLACES else "disc 1"
        print(f"  {place:16s} {' '.join(f'({x},{y})' for x, y in cells):36s} {where}: {FM.DEFAULT_CONDITION[place]}")
    if not (args.mod_folder or args.stack):
        return 0
    try:
        game = C.find_game_path(args.game)
        if args.stack:
            from .deploystack import parse_folder_names
            ini = game / "Memoria.ini"
            folders = parse_folder_names(ini.read_text(encoding="utf-8", errors="ignore")) if ini.is_file() else []
        else:
            folders = [args.mod_folder]
        roots = [(f, C.find_mod_root(game, f)) for f in folders]
    except (ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    bad = 0
    for folder, root in roots:
        hits = FM.mod_folder_hits(root)
        live = [h for h in hits if not h["dormant"]]
        print(f"\n{folder}: {len(hits)} override(s) on a switchable cell, {len(live)} where the place switches by "
              f"default")
        for line in FM.note_lines(live):
            print(line)
        for h in hits:
            if h["dormant"]:
                (x, y) = h["cell"]
                why = ("it switches on disc 1 only" if h["disc"] == 4 else
                       "a Path D namespace copies the switch only in CLONE mode")
                print(f"  dormant: Block[{x}][{y}] {h['part']} (Disc{h['disc']}) -- {h['place']} does not switch "
                      f"here by default: {why}")
        for c in FM.custom_cells(root):
            (x, y) = c["cell"]
            state = ("armed" if c["armed"] else "NOT ARMED: no Terrain2 yet (world-terrain --form 2), so it never "
                     "switches")
            bld = {"blank": "; its building is REMOVED in form 2", "mesh": "; a new building shows in form 2",
                   None: ""}[c.get("object2")]
            print(f"  custom cell Block[{x}][{y}] (Disc{c['disc']}, engine s92): switches when {c['condition']} -- "
                  f"{state}{bld}")
        bad += sum(1 for h in live if h["form"] == 1 and not h["covered"])
    return 1 if bad else 0


def _cmd_world_ledger(args: argparse.Namespace) -> int:
    """Read the world deploy ledger: the last write per (disc, cell, part), and with ``--drift`` every deployed world
    file whose bytes its own last row does not name (``mesh.ledger_audit``: stale, foreign or unledgered); ``--repair``
    re-ledgers the stale ones (``mesh.ledger_repair``). Reconciliation, not quality scoring -- it makes no claim about
    whether the geometry is good."""
    import json
    from . import config as _config
    from .world import mesh as WM
    try:
        # the documented folder order (--mod-folder > $FF9_MOD_FOLDER > .ff9deploy.toml > FF9CustomMap): a
        # pinned checkout reads ITS OWN ledger. Read-only, so opting in costs nothing a deploy verb would pay.
        folder = _config.resolve_mod_folder(args.mod_folder)
        mod_root = find_mod_root(find_game_path(args.game), folder)
    except ConfigError as e:
        print(str(e), file=sys.stderr)
        return 2
    lp = mod_root / WM.LEDGER_NAME
    entries = []
    if lp.is_file():
        for line in lp.read_text(encoding="utf-8").splitlines():
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue
    if args.disc is not None:
        entries = [e for e in entries if e.get("write_disc") == args.disc]
    last = {}
    for e in entries:
        last[(e.get("write_disc"), tuple(e.get("cell", ())), e.get("part"))] = e
    print(f"{len(entries)} ledger line(s), {len(last)} distinct (disc, cell, part) target(s) in "
          f"{folder}/{WM.LEDGER_NAME}")
    for (d, cell, part), e in sorted(last.items()):
        argv = " ".join(e.get("argv") or []) or "(argv unrecorded)"
        gone = "  REMOVED" if e.get("op") == "remove" else ""             # world-river --remove's row
        print(f"  Disc{d} {cell} {part:8s} {e.get('utc')}  kit {e.get('kit')}{gone}  {argv[:80]}")
    if args.drift or args.repair:
        # each file judged by ITS OWN last row (meshes and Donor.txt sidecars alike) -- the row Promote, Revert and the
        # ownership reads trust; "some row anywhere names these bytes" let a file put back behind the ledger pass
        audit = WM.ledger_audit(mod_root, disc=args.disc)
        off = [a for a in audit if a["status"] != "true"]
        why = {"stale": "an earlier row names their bytes: put back behind the ledger (--repair re-ledgers them)",
               "foreign": "no row of theirs names their bytes: a hand edit or another session",
               "unledgered": "no row at all: pre-ledger deploys, expected until each is re-deployed once"}
        print(f"\ndrift: {len(off)} of {len(audit)} deployed file(s) whose bytes their last ledger row does not name")
        for status in ("stale", "foreign", "unledgered"):
            some = [a for a in off if a["status"] == status]
            if not some:
                continue
            print(f"  {status} {len(some)} ({why[status]})")
            for a in some[:40]:
                when = (a["match"] or {}).get("utc") if status == "stale" else (a["last"] or {}).get("utc")
                print(f"    {a['rel']}" + (f"  (as of {when})" if when else ""))
        if args.repair:
            new = WM.ledger_repair(mod_root, disc=args.disc, audit=audit)
            print(f"\nrepair: {len(new)} stale file(s) re-ledgered under the writer whose bytes they are"
                  + ("; the ledger was parked first" if new else ""))
    return 0


def _cmd_world_readback(args: argparse.Namespace) -> int:
    """Reconcile an s22 debug-menu block dump (engine ACTUALS) against the deployed tree."""
    from .world import readback as RB
    try:
        rep = RB.readback(args.dump_dir, mod_folder=args.mod_folder, disc=args.disc,
                          game=args.game)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    bx, by = rep["block"]
    print(f"READBACK block ({bx},{by}) Disc{rep['disc']} vs {args.mod_folder} "
          f"(engine actuals from the running game's dump):")
    for c in rep["children"]:
        if not c["deployed"]:
            print(f"  {c['child']:10s} {c.get('note')}")
        elif c["match"]:
            idn = "" if c.get("idall_match", True) else \
                f"  !! IDALL DIFFERS engine={c['idall_engine']} deployed={c['idall_deployed']}"
            print(f"  {c['child']:10s} MATCH vert-for-vert ({c['engine_verts']} verts){idn}")
        else:
            mm = c.get("first_mismatch")
            at = f" first at [{mm['index']}] engine={mm['engine']} deployed={mm['deployed']}" \
                if mm else f" vert counts differ {c['engine_verts']} vs {c['deployed_verts']}"
            print(f"  {c['child']:10s} MISMATCH --{at}")
    for w in rep["walk"]:
        tgt = w["matches_child"] or "NO deployed child (stock walkmesh, or a divergent build)"
        print(f"  {w['walkmesh']:22s} form{w['form']} {w['verts']} verts -> {tgt}")
    print("  bound materials (the EFFECTIVE-PREFAB empirical answer):")
    for mt in rep["materials"]:
        onoff = "" if mt["active"] else "  [INACTIVE]"
        print(f"    {mt['name']:14s} mat={mt['material']} shader={mt['shader']} "
              f"tex={mt['tex']}{onoff}")
    return 0


def _cmd_world_rename_markers(args: argparse.Namespace) -> int:
    """Rename overworld minimap markers: rewrite the world text block (68) txid-0 label at ``locId+1`` and shadow
    it per-language into the mod folder (``embeddedasset/text/<lang>/field/68.mes``). No DLL; RELAUNCH to apply."""
    import tomllib
    from .world import navimap as NM
    try:
        with open(args.config, "rb") as fh:
            doc = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as e:
        print(f"cannot read {args.config}: {e}", file=sys.stderr)
        return 2
    cfg = doc.get("marker_rename", [])
    try:
        renames = NM.resolve_renames(cfg)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    if not renames:
        print("no [[marker_rename]] entries found (need {name|locid, to})", file=sys.stderr)
        return 2
    if args.dry_run:
        for loc in sorted(renames):
            print(f"  locId {loc} ({NM.MARKER_NAMES.get(loc, '?')}) -> {renames[loc]!r}")
        return 0
    langs = None if args.lang == "all" else [args.lang]
    try:
        written = NM.deploy_marker_renames(cfg, mod_folder=args.mod_folder, game=args.game, langs=langs)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    lang_names = sorted({p.parent.parent.name for p in written})
    print(f"renamed {len(renames)} marker(s) -> {len(written)} .mes file(s) [{', '.join(lang_names)}]")
    for loc in sorted(renames):
        print(f"  locId {loc} ({NM.MARKER_NAMES.get(loc, '?')}) -> {renames[loc]!r}")
    print("  RELAUNCH the game to apply. The mod folder must be in Memoria.ini [Mod] FolderNames.")
    return 0


def _cmd_world_encounter_rate(args: argparse.Namespace) -> int:
    """Retune w_frameEventBattleProb -- the RAGTIME MOUSE spawn probability, NOT the ordinary encounter rate
    (case 205 is its only engine reader; ordinary battles run through ProcessEncount + the per-zone ENCRATE
    ladder, which the kit does not author yet -- see world/encounter.py). Rewrites the world dispatchers'
    RunWorldCode(26) writes per-language into the mod folder. No DLL (a plain .eb immediate rewrite, stacking
    on world-entrance); RELAUNCH or re-enter the overworld to apply."""
    from pathlib import Path
    from .world import encounter as EC
    langs = None if args.lang == "all" else [args.lang]
    try:
        summary = EC.deploy_encounter_rate(
            mod_folder=args.mod_folder, game=args.game,
            multiplier=args.multiplier, set_prob=args.set_prob, peaceful=args.peaceful,
            langs=langs, dry_run=args.dry_run)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    verb = "would retune" if args.dry_run else "retuned"
    print(f"{verb} the Ragtime Mouse probability ({summary['mode']}) across "
          f"{len(summary['dispatchers'])} dispatcher(s) -- ordinary encounters are NOT affected")
    for d in summary["dispatchers"]:
        for w in (d.get("writes") or []):
            beat = "Main_Init" if w["tag"] == 0 else "Main_Reinit" if w["tag"] == 10 else f"tag{w['tag']}"
            print(f"  {d['name']} {beat}: prob {w['from']} (p=1/{w['from']+1}) -> {w['to']} (p=1/{w['to']+1})")
    if not args.dry_run:
        lang_names = sorted({Path(p).parent.name for p in summary["written"]})
        print(f"  wrote {len(summary['written'])} .eb file(s) [{', '.join(lang_names)}]")
        print("  RELAUNCH the game (or re-enter the overworld) to apply. The mod folder must be in "
              "Memoria.ini [Mod] FolderNames.")
    return 0


def _cmd_world_encounter_frequency(args: argparse.Namespace) -> int:
    """Retune the ORDINARY overworld encounter rate -- the per-ZONE ENCRATE (0x57) ladder in the world
    dispatchers, which feeds ProcessEncount's step accumulator. This is the real rate lever; its sibling
    world-encounter-rate moves the Ragtime Mouse instead. No DLL (a plain .eb value rewrite, stacking on
    world-entrance / world-encounter-rate); RELAUNCH or re-enter the overworld to apply."""
    from pathlib import Path
    from . import config                  # the local import IS the seam tests pin (module-level names bypass it)
    from .world import encounter as EC
    from .world import entrance as WE
    from .world import worldpack as WP
    zones = sorted({int(z) for z in (args.zone or [])}) or None
    modes = [m for m in (args.multiplier, args.set_freq, args.peaceful or None) if m is not None]

    if args.list:                                                  # inspect, no edit
        try:
            alld = WE.load_all_dispatchers(args.game)
        except (ValueError, ConfigError, FileNotFoundError) as e:
            print(str(e), file=sys.stderr)
            return 2
        data = alld["evt_world_world00"]["us"]
        if args.mod_folder:                                        # show the DEPLOYED values if present
            try:
                root = config.find_mod_root(config.find_game_path(args.game), args.mod_folder)
                p = Path(root) / EC._WORLD_EB_SUBDIR / "us" / "EVT_WORLD_WORLD00.eb.bytes"
                if p.is_file():
                    data = p.read_bytes()
                    print(f"(showing the DEPLOYED override {p})")
            except (ValueError, ConfigError, FileNotFoundError):
                pass
        try:
            cur = {w["zone"]: w["value"] for w in EC.freq_writes(data) if w["kind"] == "zone"}
        except EC.EncrateStructureError as e:
            print(f"world-encounter-frequency --list: {e}", file=sys.stderr)
            return 2
        stock = {w["zone"]: w["value"] for w in EC.freq_writes(alld["evt_world_world00"]["us"])
                 if w["kind"] == "zone"}
        print("the per-ZONE ENCRATE ladder (EVT_WORLD_WORLD00; all 9 free-roam dispatchers ship it identically)")
        print("  encounter frequency goes as sqrt(encratio) -- so 4x the value is 2x the battles")
        print(f"  {'zone':>4}  {'encratio':>8}  {'vs stock':>8}   areas (the debug menu's 'area' field)")
        for z in range(EC.ZONE_COUNT):
            v, s0 = cur.get(z), stock.get(z)
            rel = f"{(v / s0) ** 0.5:.2f}x" if v and s0 else ("off" if v == 0 else "-")
            print(f"  {z:4d}  {v:8d}  {rel:>8}   {WP.zone_areas(z)}")
        print("  target one with --zone Z (repeatable); read the walked tile's area off the ~ debug menu")
        return 0

    if len(modes) != 1:
        print("world-encounter-frequency: give exactly one of --multiplier / --set / --peaceful "
              "(or --list to inspect)", file=sys.stderr)
        return 2
    if not args.mod_folder:
        print("world-encounter-frequency: --mod-folder is required to deploy", file=sys.stderr)
        return 2
    langs = None if args.lang == "all" else [args.lang]
    try:
        summary = EC.deploy_encounter_frequency(
            mod_folder=args.mod_folder, game=args.game, zones=zones,
            multiplier=args.multiplier, set_freq=args.set_freq, peaceful=args.peaceful,
            langs=langs, dry_run=args.dry_run)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    verb = "would retune" if args.dry_run else "retuned"
    scope = "all zones" if zones is None else f"zone(s) {', '.join(map(str, zones))}"
    print(f"{verb} the ORDINARY overworld encounter rate ({summary['mode']}, {scope}) across "
          f"{len(summary['dispatchers'])} dispatcher(s)")
    for d in summary["dispatchers"]:
        ws = d.get("writes") or []
        moved = [w for w in ws if w["from"] != w["to"]]
        shown = ", ".join(f"{'imm' if w['kind'] == 'immediate' else 'z' + str(w['zone'])}"
                          f" {w['from']}->{w['to']}" for w in moved[:6])
        more = f" (+{len(moved) - 6} more)" if len(moved) > 6 else ""
        print(f"  {d['name']}: {len(ws)} write(s), {len(moved)} changed{':' if moved else ''} {shown}{more}")
    if summary["skipped_no_writes"]:
        print(f"  skipped (cutscene states, no ENCRATE): {', '.join(summary['skipped_no_writes'])}")
    if not args.dry_run:
        lang_names = sorted({Path(p).parent.name for p in summary["written"]})
        print(f"  wrote {len(summary['written'])} .eb file(s) [{', '.join(lang_names)}]")
        print("  RELAUNCH the game (or re-enter the overworld) to apply. The mod folder must be in "
              "Memoria.ini [Mod] FolderNames.")
    return 0


_FRIENDLY_NAMES = ("Mu", "Ghost", "Ladybug", "Yeti", "Nymph", "Jabberwock", "Feather Circle", "Garuda", "Yan")


def _cmd_world_encounters(args: argparse.Namespace) -> int:
    """Inspect / re-table the overworld random-encounter TABLE (discmr.img sub-table 3, 355 records). `--list`
    (or no `--config`) dumps it; `--config <toml>` applies [[set]]/[remap] edits and deploys a whole-file
    discmr.img override into the mod folder. No DLL (AssetManager mod-override); RELAUNCH to apply."""
    from .world import worldpack as WP
    try:
        d = WP.load_discmr(args.disc, game=args.game)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if not args.config:                                            # inspect
        print(f"discmr.img disc{args.disc}: {len(d.encounters)} encounter records, {len(d.specials)} special rows")
        if getattr(args, "zones", False):                          # per-ZONE breakdown (the selection unit)
            print("  zone -> areas (the debug menu's 'area' field) -> record slice -> topographs:  "
                  "target with [[set]] area=N or zone=Z")
            for z in range(WP.ZONE_COUNT):
                sl = WP.zone_slice(z)
                topos = sorted({d.encounters[i].topograph for i in sl})
                s0 = sorted({d.encounters[i].scene[0] for i in sl})
                print(f"    zone {z:2}: areas {WP.zone_areas(z)}  rec {sl.start}-{sl.stop - 1}  "
                      f"topo {topos}  scene[0]={s0}")
            return 0
        if args.all:
            for i, r in enumerate(d.encounters):
                print(f"  [{i:3}] topo={r.topograph:2} fog={r.fog} scene={r.scene}")
        else:                                                      # per-topograph summary (author-friendly)
            from collections import defaultdict
            by_topo: dict = defaultdict(list)
            for i, r in enumerate(d.encounters):
                by_topo[r.topograph].append(r)
            print("  topograph -> records (distinct scene[0] ids):  [--all for every record]")
            for topo in sorted(by_topo):
                rs = by_topo[topo]
                s0 = sorted({r.scene[0] for r in rs})
                print(f"    topo {topo:2}: {len(rs):2} rec  scene[0]={s0}")
        print("  special rows (the Friendly-Monster creatures; 1-based indices into the table):")
        for i, area in enumerate(d.specials):
            live = [a for a in area if a != WP.SPECIAL_EMPTY]
            print(f"    [{i}] {_FRIENDLY_NAMES[i]}: {live}")
        return 0
    import tomllib
    try:
        with open(args.config, "rb") as fh:
            doc = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as e:
        print(f"cannot read {args.config}: {e}", file=sys.stderr)
        return 2
    cfg = doc.get("encounters", doc)                               # accept an [encounters] block or a bare doc
    try:
        summary = WP.apply_config(d, cfg)
        dest = WP.deploy_discmr(d, mod_folder=args.mod_folder, game=args.game, dry_run=args.dry_run)
    except (ValueError, ConfigError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    for s in summary["sets"]:
        m = s["match"]
        sel = ", ".join(f"{k}={v}" for k, v in m.items() if v is not None) or "all"
        print(f"  set [{sel}] -> {s['count']} record(s)")
    if summary["remapped"]:
        print(f"  remapped {summary['remapped']} scene slot(s)")
    print(f"  {'would write' if args.dry_run else 'wrote'} {dest}")
    if not args.dry_run:
        print("  RELAUNCH the game to apply. The mod folder must be in Memoria.ini [Mod] FolderNames.")
    return 0


def _cmd_battle_actions(args: argparse.Namespace) -> int:
    """List the shared PLAYER ability table (Actions.csv) + the scriptId formula catalog (read-live)."""
    _safe_console()
    from .battle import battlecsv as B
    if args.script_ids:
        for sid in sorted(B.SCRIPT_IDS):
            print(f"  {sid:>3}  {B.SCRIPT_IDS[sid]}")
        print(f"\n{len(B.SCRIPT_IDS)} stock battle-calc formulas. Re-pointing an action's scriptId at one of "
              "these is pure CSV (no DLL);\na NEW formula needs a Memoria.Scripts.<Mod>.dll (not the engine DLL).")
        return 0
    if not B.available(game=args.game):
        print("needs your FF9 install (StreamingAssets/Data/Battle/Actions.csv); set FF9_GAME_PATH "
              "or run from the game dir.", file=sys.stderr)
        return 2
    rows = B.actions(game=args.game)
    if args.filter:
        f = args.filter.lower()
        rows = [a for a in rows if f in a.name.lower()]
    for a in rows:
        print(f"  {a.id:>3}  {a.summary()}")
    print(f"\n{len(rows)} action(s) -- the PLAYER ability table. (Enemy attacks live per-scene in the raw16; "
          "see `battle-scene`.)")
    return 0


def _cmd_characters(args: argparse.Namespace) -> int:
    """List the playable characters' base combat stats (BaseStats.csv, read-live) -- the ``[[character]]``
    targets. The player side of battle tuning; the growth curve = ``[[leveling]]`` (Leveling.csv)."""
    _safe_console()
    from .battle import characterdelta as CD
    cat = CD.basestats_catalog(game=args.game)
    if cat is None:
        print("needs your FF9 install (StreamingAssets/Data/Characters/BaseStats.csv); set FF9_GAME_PATH "
              "or run from the game dir.", file=sys.stderr)
        return 2
    for name, cid, stats in cat:
        print(f"  {cid:>2}  {name:<10}  " + "  ".join(f"{s[:3].title()} {v}" for s, v in stats))
    print(f"\n{len(cat)} characters -- the [[character]] targets (BaseStats.csv, partial per-id delta). The "
          "99-step\ngrowth curve is Leveling.csv ([[leveling]] level = N, whole-file).")
    return 0


def _cmd_battle_ai(args: argparse.Namespace) -> int:
    """Disassemble a battle scene's enemy AI (EVT_BATTLE_<scene>.eb) -- the read-only 'see the enemy's AI' view:
    Main_Init spawn-binding + per-type AI functions by tag, with named commands + annotated expressions.
    With ``--asm`` instead ASSEMBLES an expression (the disassembler's inverse) -> its bytes + a re-disasm proof."""
    _safe_console()
    if args.asm is not None:                                # Phase-6c-i: assemble an AI expression -> bytes
        from .eb import exprasm, disasm
        try:
            b = exprasm.assemble(args.asm)
        except exprasm.AssembleError as e:
            print(f"assemble error: {e}", file=sys.stderr)
            return 2
        back, _ = disasm.pretty_expr(b, 0)
        print(f"bytes ({len(b)}): {b.hex(' ')}\nre-disasm: {back}")
        return 0
    from .battle import battleai as BA
    if args.asm_block is not None:                          # Phase-6c-ii: assemble a COMMAND block -> bytes
        from .eb import cmdasm
        try:
            b = cmdasm.assemble_block(args.asm_block.replace(";", "\n"))   # ';' separates lines for a 1-line arg
        except cmdasm.CmdAsmError as e:
            print(f"assemble error: {e}", file=sys.stderr)
            return 2
        print(f"bytes ({len(b)}): {b.hex(' ')}")
        for off, mn, ops in BA._decode_func_pretty(b, 0, len(b)):   # the re-disassembly proof
            print(f"  [{off}] {mn}({', '.join(ops)})")
        return 0
    if not args.donor:
        print("a scene name is required (or use --asm / --asm-block to assemble AI source)", file=sys.stderr)
        return 2
    if args.lint:                                           # Phase-6c-iii: lint a scene's enemy AI offline
        from .battle import ailint, extract, scene_data
        try:
            eb = BA._scene_eb(args.donor, game=args.game)
        except (RuntimeError, FileNotFoundError, ValueError) as e:
            print(str(e), file=sys.stderr)
            return 2
        atk = None
        try:                                                # the scene's attack count enables the Attack-idx check
            assets = extract.read_scene_assets(args.donor, game=args.game)
            if assets.get("raw16"):
                atk = scene_data.parse_counts(assets["raw16"])[2]
        except Exception:                                   # noqa: BLE001 -- atk-count is optional
            atk = None
        issues = ailint.lint_ai(eb, atk_count=atk)
        if not issues:
            print(f"# {args.donor} AI: clean ({'no attack-idx check -- ' if atk is None else ''}no issues)")
            return 0
        print(f"# {args.donor} AI: {len(issues)} issue(s)")
        for i in issues:
            print(f"  {i}")
        return 1
    try:
        print(BA.scene_ai_sites(args.donor, game=args.game) if args.sites
              else BA.analyze_scene(args.donor, game=args.game))
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


def _cmd_battle_seq(args: argparse.Namespace) -> int:
    """Disassemble a battle scene's attack SEQUENCES (btlseq.raw17) -- the read-only 'see the choreography'
    view: each sub_no (attack index) as named instructions with resolved anim ids. With ``--sites`` lists the
    patchable operands (offset/value) for ``[[scene.seq_patch]]`` instead of the disassembly."""
    _safe_console()
    from .battle import seqdis as SD
    if args.asm is not None:                            # assemble a sequence source -> bytes + a re-disasm proof
        from .battle import seqasm
        try:
            instrs = seqasm.assemble(args.asm)
        except seqasm.SeqAsmError as e:
            print(f"assemble error: {e}", file=sys.stderr)
            return 2
        b = seqasm.assemble_bytes(instrs)
        print(f"bytes ({len(b)}): {b.hex(' ')}")
        for ins in instrs:                              # the re-disassembly proof (canonical form)
            print(f"  {seqasm.to_source([ins])}")
        return 0
    if not args.donor:
        print("a scene name is required (or use --asm to assemble a sequence source)", file=sys.stderr)
        return 2
    if args.lint:                                       # lint a scene's sequences offline (anim-code range, etc.)
        from .battle import seqauthor
        try:
            raw17 = SD._scene_raw17(args.donor, game=args.game)
        except (RuntimeError, FileNotFoundError, ValueError) as e:
            print(str(e), file=sys.stderr)
            return 2
        issues = seqauthor.lint_seq(raw17)
        if not issues:
            print(f"# {args.donor} sequences: clean")
            return 0
        print(f"# {args.donor} sequences: {len(issues)} issue(s)")
        for i in issues:
            print(f"  {i}")
        return 1
    try:
        out = (SD.scene_seq_sites(args.donor, game=args.game) if args.sites
               else SD.analyze_scene_seq(args.donor, game=args.game))
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(out)
    return 2 if "<unreadable" in out else 0           # a malformed raw17 disasm exits non-zero (parity w/ --sites)


def _cmd_ability_gems(args: argparse.Namespace) -> int:
    """List the support abilities + their gem COSTS (AbilityGems.csv, read-live) -- the ``[[ability_gem]]``
    targets. Re-costing a support ability is the build-economy balance lever."""
    _safe_console()
    from .battle import characterdelta as CD
    cat = CD.ability_gems_catalog(game=args.game)
    if cat is None:
        print("needs your FF9 install (StreamingAssets/Data/Characters/Abilities/AbilityGems.csv); set "
              "FF9_GAME_PATH or run from the game dir.", file=sys.stderr)
        return 2
    f = (args.filter or "").lower()
    rows = [r for r in cat if not f or f in r[0].lower()]
    for name, aid, gems in rows:
        print(f"  {aid:>2}  {name:<16}  {gems:>3} gems")
    print(f"\n{len(rows)} support abilities -- the [[ability_gem]] targets (AbilityGems.csv, partial per-id "
          "delta).\n[[ability_gem]] ability = \"<name or id>\", gems = N (re-cost it; cheaper = stronger builds).")
    return 0


def _cmd_ability_features(args: argparse.Namespace) -> int:
    """Preview the ``AbilityFeatures.txt`` a field.toml's ``[[ability_feature]]`` blocks emit (the no-DLL
    ability-EFFECT DSL: SA/AA/CMD), or ``--tags`` for the per-kind ``[code=...]`` tag + SA-name reference. The
    actual file is written + deployed (reversibly) by build/deploy_field; RELAUNCH to apply (startup-loaded)."""
    _safe_console()
    from pathlib import Path
    from .battle import abilityfeatures as AF
    from .battle import characterdelta as CD
    if args.tags or not args.toml:
        print("Supporting abilities (>SA, id 0-63) -- the [[ability_feature]] kind=\"SA\" targets:")
        names = CD._SA_NAMES
        for r in range(0, len(names), 4):
            print("  " + "".join(f"{i:>2} {names[i]:<15}" for i in range(r, min(r + 4, len(names)))))
        print("\n>SA feature types (the first token of a body line):\n  " + " / ".join(AF._SA_FEATURE_KW))
        print("\n>AA  [code=...] tags:  " + "  ".join(sorted(AF._AA_TAGS)))
        print(">CMD [code=...] tags:  " + "  ".join(sorted(AF._CMD_TAGS)))
        print("\n[[ability_feature]] kind=\"SA\"|\"AA\"|\"CMD\"  ability=\"<name/id>\"  cumulate=true  "
              "features=\"\"\"...\"\"\"")
        print("  >AA ability = an Actions.csv id 0-191 (or a name, resolved at build); >CMD = an int command id.")
        return 0
    import tomllib
    try:
        raw = tomllib.loads(Path(args.toml).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        print(f"failed to read {args.toml}: {e}", file=sys.stderr)
        return 2
    feats = raw.get("ability_feature")
    if not feats:
        print("no [[ability_feature]] blocks in this toml.", file=sys.stderr)
        return 0
    try:
        lines, warnings = AF.build_lines(feats, game=args.game)
    except AF.AbilityFeatureError as e:
        print(str(e), file=sys.stderr)
        return 2
    print("\n".join(lines))
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    return 0


def _cmd_battle_telemetry(args: argparse.Namespace) -> int:
    """Install/remove the battle-calc TELEMETRY hook (the Scripts-DLL Overload channel) in a LIVE mod folder,
    or summarize a captured JSONL. Install compiles the mod's whole ``Scripts/Sources`` tree (existing battle
    formulas + the hook) into ``Memoria.Scripts.<folder>.dll`` -- RELAUNCH to load."""
    _safe_console()
    from pathlib import Path
    from .battle import telemetry as T
    from .battle.scriptcompile import ScriptCompileError
    if args.report is not None or args.clear:
        try:
            jsonl = Path(args.report) if args.report else T.default_jsonl_path(args.game)
        except ConfigError as e:
            print(str(e), file=sys.stderr)
            return 2
        if args.clear:
            if jsonl.is_file():
                jsonl.unlink()
                print(f"cleared {jsonl}")
            else:
                print(f"nothing to clear ({jsonl} absent)")
            return 0
        print(f"telemetry: {jsonl}")
        print(T.summarize(T.read_events(jsonl)))
        return 0
    if not args.mod_folder:
        print("battle-telemetry needs a mod folder (name or path) to install into -- or --report/--clear",
              file=sys.stderr)
        return 2
    cand = Path(args.mod_folder)
    if cand.is_dir():
        mod_root = cand.resolve()
    else:
        try:
            mod_root = find_mod_root(find_game_path(args.game), args.mod_folder)
        except ConfigError as e:
            print(str(e), file=sys.stderr)
            return 2
        if not mod_root.is_dir():
            print(f"mod folder not found: {mod_root}", file=sys.stderr)
            return 2
    try:
        if args.off:
            dll = T.remove(mod_root, game=args.game)
            print(f"telemetry hook removed from {mod_root.name}"
                  + (f" (mod DLL recompiled from its remaining battle formulas: {dll.name})" if dll
                     else " (mod DLL deleted -- no other scripted content)"))
        else:
            dll = T.install(mod_root, game=args.game)
            print(f"telemetry hook installed -> {dll}")
            print(f"  events append to <game>/{T.JSONL_BASENAME}")
            print("  RELAUNCH the game to load it (scripts DLLs load once at title; a menu reload won't).")
            print("  summarize a capture:  ff9mapkit battle-telemetry --report")
    except ScriptCompileError as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


def _cmd_battle_patch(args: argparse.Namespace) -> int:
    """Preview the ``BattlePatch.txt`` a field.toml's ``[[battle_patch]]`` / ``[[battle_enemy]]`` /
    ``[[battle_attack]]`` blocks emit (offline, no install) -- or, with ``--fields``, the catalog of tunable
    field names by token. The actual patch is written + deployed (reversibly) by build/deploy_field."""
    _safe_console()
    from .battle import battlepatch as BP
    if args.fields:
        for title, m in (("enemy   (Enemy: / EnemyByName: / AnyEnemyByName:)", BP.ENEMY_FIELDS),
                         ("attack  (Attack: / AttackByName: / AnyAttackByName:)", BP.ATTACK_FIELDS),
                         ("pattern (Pattern:)", BP.PATTERN_FIELDS),
                         ("scene   (Battle: flags)", BP.SCENE_FLAGS)):
            print(f"\n{title}")
            by_engine: dict = {}
            for k, (eng, _enc, _max) in m.items():
                by_engine.setdefault(eng, []).append(k)
            for eng, keys in by_engine.items():
                print(f"  {'/'.join(keys):<30} -> {eng}")
        print("\nelement/status fields take NAMES (weak = [\"Fire\"], auto_status = [\"Protect\"]); drop/steal "
              "take 4 item names/ids ('none'=empty); scene flags take true/false; the rest take integers.")
        return 0
    if not args.toml:
        print("give a field.toml to preview, or `--fields` for the tunable-field catalog", file=sys.stderr)
        return 2
    import tomllib
    from pathlib import Path
    try:
        raw = tomllib.loads(Path(args.toml).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        print(f"could not read {args.toml}: {e}", file=sys.stderr)
        return 2
    try:
        lines, warns = BP.build_lines(raw.get("battle_patch"), raw.get("battle_enemy"), raw.get("battle_attack"))
    except BP.BattlePatchError as e:
        print(f"battle-patch error: {e}", file=sys.stderr)
        return 1
    if not lines:
        print("no [[battle_patch]] / [[battle_enemy]] / [[battle_attack]] blocks in this field.toml")
        return 0
    print("# --- BattlePatch.txt (emitted from this field.toml; merged with BGM + deployed reversibly) ---")
    for ln in lines:
        print(ln)
    for w in warns:
        print(f"  ! {w}", file=sys.stderr)
    return 0


def _item_label(ids) -> str:
    from . import items as I
    names = [I.name_of(i) or str(i) for i in ids if i != 255]
    return "/".join(names) if names else "-"


def _cmd_battle_sim(args: argparse.Namespace) -> int:
    """Fight a written-down scenario many times outside the game and print what usually happens: who wins how
    often, how long it takes, what it costs. Read-only (the install's tables and scene files); builds nothing."""
    _safe_console()
    from .battle import sim
    from .battle.sim import data as simdata, scenario as simscenario
    try:
        label, scenarios, settings = simscenario.load(args.scenario, game=args.game)
    except (simscenario.ScenarioError, simdata.SimDataError, FileNotFoundError, RuntimeError, ValueError) as e:
        print(f"battle-sim: {e}", file=sys.stderr)
        return 2
    tries = args.tries or int(settings.get("tries", 1000))
    seed = args.seed if args.seed is not None else int(settings.get("seed", 0))
    names = args.policy or list(settings.get("policies", ("careful", "careless")))
    unknown = [n for n in names if n not in sim.policy.BUILT_IN]
    if unknown:
        print(f"battle-sim: no such player {unknown}; the built-in ones are "
              f"{', '.join(sim.policy.BUILT_IN)}", file=sys.stderr)
        return 2
    print(f"# {label}")
    for member in scenarios[0].party:
        print(f"  {member.name}: level {member.level}, HP {member.max_hp}, MP {member.max_mp}, speed {member.speed}, "
              f"strength {member.strength}, magic {member.magic}, spirit {member.spirit}, weapon {member.weapon_power}, "
              f"defence {member.phys_def}, evade {member.phys_evade}, magic defence {member.mag_def}, "
              f"{'front' if member.row else 'BACK'} row")
    timing = scenarios[0].timing
    print(f"  commands play {'one at a time' if timing.mode == 'queue' else 'together'}; gauge rate {timing.at_coef}; "
          f"animation lengths are measured in the game where an action was recorded, estimates elsewhere "
          f"(see docs/BATTLE_SIM.md)")
    if args.trace:
        import copy
        import random
        sc, policy = scenarios[0], sim.policy.BUILT_IN[names[0]]()
        rng = random.Random(seed)
        fight = sim.Fight(copy.deepcopy(sc.party), sc.foes(rng), policy=policy, statuses=sc.statuses,
                          bag=sim.Bag(dict(sc.bag)), timing=sc.timing, rng=rng, item_moves=sc.item_moves,
                          back_attack=sc.back_attack, preemptive=sc.preemptive)
        fight.trace = True
        result = fight.run()
        print()
        print(f"one fight of {sc.label}, {policy.name} player, blow by blow:")
        for line in fight.log:
            print(line)
        print(f"  -> {'won' if result.won else 'LOST'} in {result.seconds:.0f} s")
        return 0
    for name in names:
        policy = sim.policy.BUILT_IN[name]()
        for sc in scenarios:
            print()
            print(sim.simulate(sc, policy, n=tries, seed=seed).text())
        if len(scenarios) > 1:
            print()
            print(sim.run_path(scenarios, policy, n=max(1, tries // 2), seed=seed, label=f"{label}: all in a row").text())
    return 0


def _cmd_battle_scene(args: argparse.Namespace) -> int:
    """Inspect a REAL battle scene's enemy data: read-only fork its raw16 and print every enemy type's
    stats / affinities / rewards + the attack table. The 'import -> SEE it' step for battle tuning."""
    _safe_console()
    from .battle import battlecsv as B, extract as bextract, scene_codec, scenelint
    try:
        assets = bextract.read_scene_assets(args.donor, game=args.game)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    scene = scene_codec.parse_scene(assets["raw16"])
    flags = ([f for f, on in (("back-attack", scene.back_attack), ("preemptive", scene.preemptive),
                              ("no-escape", not scene.can_escape), ("no-EXP", scene.no_exp)) if on])
    print(f"scene {args.donor} (id {assets['donor_id']}): {scene.pat_count} pattern(s), "
          f"{scene.typ_count} enemy type(s), {scene.atk_count} attack(s)"
          + (f"  [{', '.join(flags)}]" if flags else ""))
    names = _best_effort_monster_names(assets["donor_id"], args.game)   # rung 8: real display names, best-effort
    for t, m in enumerate(scene.monsters):
        label = names[t] if names and t < len(names) and names[t] else None
        print(f"\n  enemy type {t}{f' -- {label}' if label else ''}:  HP {m.hp}  MP {m.mp}  Lv {m.level}  "
              f"(Spd {m.speed} Str {m.strength} Mag {m.magic} Spr {m.spirit})")
        print(f"    defence: phys {m.phys_def}/{m.phys_evade}  mag {m.mag_def}/{m.mag_evade}  hit {m.hit_rate}")
        aff = [f"{lab} {'/'.join(B.decode_elements(mask))}"
               for lab, mask in (("weak", m.weak_element), ("null", m.guard_element),
                                 ("absorb", m.absorb_element), ("half", m.half_element)) if B.decode_elements(mask)]
        if aff:
            print(f"    elements: {';  '.join(aff)}")
        st = [f"{lab} {'/'.join(B.decode_status(mask))}"
              for lab, mask in (("resist", m.resist_status), ("auto", m.auto_status),
                                ("initial", m.initial_status)) if B.decode_status(mask)]
        if st:
            print(f"    status: {';  '.join(st)}")
        print(f"    rewards: gil {m.gil}  EXP {m.exp}  card {m.win_card}  "
              f"drop {_item_label(m.drop)}  steal {_item_label(m.steal)}")
    if scene.attacks:
        print(f"\n  attack table ({scene.atk_count}):")
        for i, a in enumerate(scene.attacks):
            els = B.decode_elements(a.elements)
            extra = ("  " + "/".join(els) if els else "") \
                + (f"  rate {a.rate}" if a.rate not in (0, 255) else "") + (f"  {a.mp} MP" if a.mp else "")
            print(f"    [{i}] {B.script_name(a.script_id)}  pow {a.power}{extra}")
    aps = sorted({p.ap for p in scene.patterns})
    print(f"\n  AP reward (per formation): {', '.join(str(a) for a in aps)}")
    _print_found_in_line(assets["donor_id"], args.game)                 # rung 8: where this scene is fought
    print()
    print(scenelint.format_findings(scenelint.lint_scene(scene)))
    print(f"\n  Fork + tune:  ff9mapkit battle-import --fork-scene {args.donor} ...  "
          "then [scene]/[[scene.enemy]] in battle.toml")
    return 0


def _best_effort_monster_names(scene_id: int, game) -> "list | None":
    """``battle-scene``'s real-name enrichment (rung 8, ``battle.locate``) -- a census/locate/install hiccup
    must never break the (already-working) stat printout above it, so any failure here just falls back to
    the bare ``enemy type N`` label."""
    try:
        from .battle import locate as LOC
        return LOC.monster_names(scene_id, game=game)
    except Exception:                                        # noqa: BLE001 -- purely additive, never fatal here
        return None


def _print_found_in_line(scene_id: int, game) -> None:
    """``battle-scene``'s "found in" enrichment (rung 8): the real place(s) that fight this scene (via
    ``battle.locate``), or its honest classification bucket when the census never reached it. Best-effort,
    same non-fatal contract as :func:`_best_effort_monster_names`."""
    try:
        from .battle import locate as LOC
        places = LOC.scene_places(scene_id, game=game)
        if places:
            descs = []
            for g in places:
                loc_name = g["arc_name"] or "an unmapped field"
                fids = g["fields"]
                fdesc = f"field {fids[0]}" if len(fids) == 1 else f"fields {', '.join(str(f) for f in fids)}"
                descs.append(f"{loc_name} ({fdesc}, {'/'.join(g['kinds'])})")
            print(f"\n  found in: {'; '.join(descs)}")
        else:
            print(f"\n  found in: not reached by any real field's census [{LOC.classify(scene_id, game=game)}]")
    except Exception:                                        # noqa: BLE001 -- purely additive, never fatal here
        pass


# ------------------------------------------------------------------------------- `encounters` (rungs 7+8) ---
def _resolve_scene_ref(ref, *, strict: bool = True) -> "int | None":
    """Resolve an ``encounters`` scene reference -- a raw id, a full ``BSC_...`` name, or the short
    donor-style name the other ``battle-*`` verbs take (e.g. ``EF_R007``, no ``BSC_`` prefix) -- to a scene
    id. ``strict=False`` (auto-detecting a bare positional query) returns None instead of raising when
    nothing matches, so the caller can fall through to a place/monster search; ``strict=True`` (an explicit
    ``--scene``) re-raises :func:`catalog.resolve_scene`'s own ``ValueError`` (with its did-you-mean hints)
    for the caller's standard ``(RuntimeError, FileNotFoundError, ValueError)`` handler to report."""
    from . import catalog as C
    s = str(ref).strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    candidates = [s] if s.upper().startswith("BSC_") else [s, f"BSC_{s}"]
    last_err: "ValueError | None" = None
    for cand in candidates:
        try:
            return C.resolve_scene(cand)
        except ValueError as e:
            last_err = e
    if strict:
        raise last_err
    return None


def _match_arc_keys(query: str, arcs: dict) -> list:
    """Arc keys whose key/name/zone contains ``query`` (case-insensitive substring) -- the PLACE axis of
    ``encounters``'s query matching."""
    q = query.strip().lower()
    if not q:
        return []
    return sorted(ak for ak, meta in arcs.items()
                  if q in ak.lower() or q in (meta.get("name") or "").lower()
                  or q in (meta.get("zone") or "").lower())


def _rows_for_arcs(census: dict, field_arc: dict, arc_keys) -> list:
    """Every ``(scene_id, field_id, kind)`` triplet touched by a field in one of ``arc_keys`` -- the forward
    (place -> battles) direction, read straight off the census (no reverse index needed)."""
    arc_set = set(arc_keys)
    rows = []
    for fid, rec in census.items():
        if field_arc.get(fid) not in arc_set:
            continue
        for sid in rec["random"]:
            rows.append((sid, fid, "random"))
        for sid in rec["scripted"]:
            rows.append((sid, fid, "scripted"))
    return rows


def _place_label(field_arc: dict, arcs: dict, field_id: int) -> str:
    ak = field_arc.get(field_id)
    return (arcs.get(ak, {}).get("name") if ak else None) or "(unmapped field)"


def _print_encounters_summary(census: dict, field_arc: dict, arcs: dict, classification: dict) -> int:
    """``encounters`` with no args -- one row per PLACE with any battle content (random/scripted scene
    counts), plus the honest scene-classification totals (``--unresolved`` gives the full gap detail)."""
    from collections import Counter
    by_arc: dict = {}
    for fid, rec in census.items():
        g = by_arc.setdefault(field_arc.get(fid), {"fields": set(), "random": set(), "scripted": set()})
        g["fields"].add(fid)
        g["random"].update(rec["random"])
        g["scripted"].update(rec["scripted"])
    rows = sorted(((arcs.get(ak, {}).get("name") if ak else None) or "(unmapped field)", g)
                  for ak, g in by_arc.items())
    print(f"{len(rows)} place(s) with battle content ({len(census)} field(s) total, {len(arcs)} places known):\n")
    print(f"  {'place':<34} {'fields':>6} {'random':>7} {'scripted':>9}")
    for name, g in rows:
        print(f"  {name:<34} {len(g['fields']):>6} {len(g['random']):>7} {len(g['scripted']):>9}")
    tot = Counter(classification.values())
    print(f"\n  scene coverage: {tot.get('placed', 0)} placed, {tot.get('model-bucket', 0)} model-bucket, "
          f"{tot.get('overworld', 0)} overworld, {tot.get('unplaced', 0)} unplaced  "
          "(`--unresolved` for the honest gap detail)")
    print("\n  ff9mapkit encounters <place|monster|scene>   -- narrow to one place, monster, or scene")
    return 0


def _print_scene_detail(sid: int, field_arc: dict, arcs: dict, classification: dict, scene_sites: dict,
                         args: argparse.Namespace, names_ok: bool) -> int:
    """``--scene``/auto-detected-scene detail: places (or the honest classification if unplaced) + monster/
    attack names (skipped when ``names_ok`` is False, i.e. ``--no-names``)."""
    from . import catalog as C
    name = C.scene_name(sid) or f"scene {sid}"
    cls = classification.get(sid, "unplaced")
    print(f"scene {sid}  ({name})  [{cls}]")
    sites = scene_sites.get(sid, [])
    if not sites:
        print("  not reached by any real field's census (see `--unresolved` for the honest gap buckets)")
    else:
        groups: dict = {}
        for fid, kind in sites:
            g = groups.setdefault(field_arc.get(fid), {"fields": set(), "kinds": set()})
            g["fields"].add(fid)
            g["kinds"].add(kind)
        for ak, g in sorted(groups.items(),
                             key=lambda kv: (arcs.get(kv[0], {}).get("name") if kv[0] else None) or "~"):
            loc_name = (arcs.get(ak, {}).get("name") if ak else None) or "(unmapped field)"
            fids = ", ".join(str(f) for f in sorted(g["fields"]))
            print(f"  {loc_name:<28} field(s) {fids}  ({'/'.join(sorted(g['kinds']))})")
    if names_ok:
        from .battle import locate as LOC
        names = LOC.monster_names(sid, lang=args.lang, game=args.game)
        atks = LOC.attack_names(sid, lang=args.lang, game=args.game)
        print("  monsters: " + (", ".join(n or "?" for n in names) if names
                                 else "(no resolvable text pool for this scene)"))
        if atks:
            print("  attacks:  " + ", ".join(a or "?" for a in atks))
    print("\n  Full enemy data:  ff9mapkit battle-scene <donor-name>  (see `scenes` to find the short name)")
    return 0


def _print_encounter_matches(rows, field_arc: dict, arcs: dict, lang: str, game, names_ok: bool) -> None:
    """One line per unique ``(scene_id, field_id, kind)`` battle -- the shared printer for both
    ``encounters`` query axes (a place match and a monster match land here identically)."""
    from . import catalog as C
    from .battle import locate as LOC
    cache: dict = {}
    for sid, fid, kind in sorted(set(rows)):
        name = C.scene_name(sid) or f"scene {sid}"
        place = _place_label(field_arc, arcs, fid)
        line = f"  scene {sid:<4} {name:<18} {kind:<9} {place} (field {fid})"
        if names_ok:
            if sid not in cache:
                cache[sid] = LOC.monster_names(sid, lang=lang, game=game)
            if cache[sid]:
                line += "  -- " + ", ".join(n or "?" for n in cache[sid])
        print(line)


def _print_encounters_unresolved(rep: dict) -> int:
    """``--unresolved`` -- the honest coverage report :func:`locate.unresolved_report` already assembles."""
    print(f"battle-location coverage (cache v{rep['cache_version']}, {rep['scene_count']} scene id(s), "
          f"{rep['field_count']} field(s) with battle content):\n")
    tot = rep["classification_totals"]
    for k in ("placed", "model-bucket", "overworld", "unplaced"):
        print(f"  {k:<14} {tot.get(k, 0)}")
    if rep["computed_operand_fields"]:
        print(f"\n  computed-operand SetRandomBattles (operand not statically readable): "
              f"field(s) {rep['computed_operand_fields']}")
    if rep["junk_scene_ids"]:
        print(f"  engine-skipped 'Junk?' scene id(s): {rep['junk_scene_ids']}")
    if rep["name_gaps"]:
        extra = f"  (+{len(rep['name_gaps']) - 20} more)" if len(rep["name_gaps"]) > 20 else ""
        print(f"  scene id(s) with no resolvable name data ({len(rep['name_gaps'])}): "
              f"{rep['name_gaps'][:20]}{extra}")
    if rep["fields_without_arc"]:
        print(f"  real field id(s) never placed in a place: {rep['fields_without_arc']}")
    return 0


def _cmd_encounters(args: argparse.Namespace) -> int:
    """Browse battle LOCATIONS: what real place(s) trigger a battle scene, and where a monster appears.
    No args -> a per-place summary. A query auto-detects a place name/zone token, a monster name, or a
    ``BSC_`` scene name/id (force one axis with ``--monster``/``--place``). Differs from ``scenes`` (a bare
    ``BSC_`` name/id catalog list, no place or monster join) and ``world-encounters`` (the OVERWORLD terrain
    encounter TABLE only -- this covers field-scoped town/dungeon/boss battles)."""
    _safe_console()
    if args.monster and args.no_names:
        print("--monster needs monster-name data; drop --no-names", file=sys.stderr)
        return 2
    from .battle import locate as LOC
    try:
        if args.unresolved:
            return _print_encounters_unresolved(LOC.unresolved_report(game=args.game, force=args.force))
        if args.no_names:
            # A warm map (memo/disk) already holds the census -- reuse it (the census loop is the ~6s
            # dominant cost); only a cold miss pays the census-only private helpers, which skip the
            # raw16/text-pool name scans a full build_map() would add.
            bm = None if args.force else LOC.cached_map(game=args.game)
            if bm is not None:
                census, field_arc, arcs = bm.census, bm.field_arc, bm.arcs
                classification, scene_sites = bm.classification, bm.scene_sites
            else:
                census, _computed = LOC._census(game=args.game)
                field_arc, arcs = LOC._zone_join()
                classification, _junk = LOC._classify_scenes(census)
                scene_sites = LOC._scene_site_index(census)
            names_ok = False
        else:
            bm = LOC.build_map(game=args.game, force=args.force)
            census, field_arc, arcs = bm.census, bm.field_arc, bm.arcs
            classification, scene_sites = bm.classification, bm.scene_sites
            names_ok = True
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2

    try:
        if args.scene:
            sid = _resolve_scene_ref(args.scene)
            return _print_scene_detail(sid, field_arc, arcs, classification, scene_sites, args, names_ok)

        if not args.query:
            return _print_encounters_summary(census, field_arc, arcs, classification)

        rows: list = []
        axes: list = []
        sid = None if args.monster else _resolve_scene_ref(args.query, strict=False)
        if sid is not None and not args.place:
            return _print_scene_detail(sid, field_arc, arcs, classification, scene_sites, args, names_ok)
        if not args.monster:
            arc_hits = _match_arc_keys(args.query, arcs)
            if arc_hits:
                rows += _rows_for_arcs(census, field_arc, arc_hits)
                axes.append("place")
        if not args.place and names_ok:
            mon_hits = LOC.find_monster(args.query, lang=args.lang, game=args.game)
            if mon_hits:
                for msid in sorted({s for s, _ in mon_hits}):
                    rows += [(msid, fid, kind) for fid, kind in scene_sites.get(msid, [])]
                axes.append("monster")
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2

    if not rows:
        skip_note = " (monster search needs names -- drop --no-names)" if not names_ok and not args.place else ""
        print(f"no place, monster, or scene matches {args.query!r}{skip_note}. Try `ff9mapkit scenes "
              f"{args.query}` or `ff9mapkit encounters --unresolved`.", file=sys.stderr)
        return 1
    print(f"{len(set(rows))} battle(s) match {args.query!r}  [{'/'.join(axes)}]:\n")
    _print_encounter_matches(rows, field_arc, arcs, args.lang, args.game, names_ok)
    return 0


def _cmd_list_fields(args: argparse.Namespace) -> int:
    from . import extract
    from . import catalog
    if args.players or args.non_zidane:
        return _list_fields_with_players(args)
    try:
        rows = extract.list_fields(None, game=args.game)     # fetch all; filter below so a numeric ID query
    except (RuntimeError, FileNotFoundError) as e:            # (e.g. `list-fields 2951`) matches too, not just
        print(str(e), file=sys.stderr)                       # the FBG/MAPID name substring the index is keyed by
        return 2
    folder_ids: dict = {}                                    # a shared background folder maps to several field
    for fid, (fbg, _evt) in catalog.FIELD_BY_ID.items():     # ids (the same room at different story beats)
        folder_ids.setdefault(fbg, []).append(fid)
    for v in folder_ids.values():
        v.sort()
    pat = (args.pattern or "").lower()

    def _match(folder, mapid, ids):
        if not pat:
            return True
        if pat in folder or pat in mapid.lower():
            return True
        return any(pat in str(i) for i in ids)               # match by field ID (the id the number IS)

    shown = 0
    for folder, area, mapid in rows:
        ids = folder_ids.get(folder, [])
        if not _match(folder, mapid, ids):
            continue
        idcol = ", ".join(str(i) for i in ids) if ids else "?"
        print(f"  {idcol:<14}  area {area:>2}  {mapid:<28}  ({folder})")
        shown += 1
    print(f"{shown} field(s)")
    return 0


def _cmd_find_field(args: argparse.Namespace) -> int:
    from . import extract
    rows = extract.find_fields(args.query, archive_dir=args.archive)
    if not rows:
        print(f"no field matches {args.query!r}", file=sys.stderr)
        return 1
    for r in rows:
        label = r["name"] or r["evt"] or r["fbg"]        # friendly HW name, else EVT name, else FBG
        loc = f"  {r['folder']}" if r["folder"] else ""
        print(f"{r['id']:>5}  {label:<30}  {r['fbg']}{loc}")
    return 0


def _list_fields_with_players(args: argparse.Namespace) -> int:
    """`list-fields --players` / `--non-zidane`: enrich the list with WHO you control in each field
    (id-centric -- an alternate event script on a shared background is its own row). Reads each .eb."""
    _safe_console()
    from . import forkreport as FR
    if not args.pattern:
        print("Resolving the controlled player across all fields (reads each .eb, ~30s)...", file=sys.stderr)
    try:
        rows, scanned = FR.field_players(game=args.game, pattern=args.pattern,
                                         non_zidane_only=args.non_zidane)
    except (RuntimeError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    for fp in rows:
        label = fp.player + (" *" if fp.non_zidane else "")
        print(f"  {fp.field_id:>5}  {label:<24}  {fp.fbg}")
    nz = [fp for fp in rows if fp.non_zidane]
    cast = sum(1 for fp in nz if fp.playable)
    drivers = len(nz) - cast
    scope = " non-Zidane" if args.non_zidane else ""
    # break the non-Zidane rows into real playable-cast DONORS vs GEO cutscene-driver "players"
    if nz:
        bd = f"{cast} playable-cast donor(s)" + (f", {drivers} cutscene-driver model(s)" if drivers else "")
        tail = (f"   (* = non-Zidane: {bd}; fork a donor via --verbatim --swap-player)"
                if not args.non_zidane else f"   ({bd}; fork a donor via --verbatim --swap-player)")
    else:
        tail = ""
    print(f"{len(rows)}{scope} field(s) of {scanned} scanned{tail}")
    return 0


def _cmd_animations(args: argparse.Namespace) -> int:
    """List a character's cutscene gestures (pick one by name for `animation = "<name>"`)."""
    from . import animations as A
    if not args.character:
        print("Characters with an animation catalog (use the name as the cutscene actor's preset):")
        for c in sorted(set(A.TOKENS.values())):
            friendly = next(k for k, v in A.TOKENS.items() if v == c)
            print(f"  {friendly:<10} ({c})  {len(A.catalog(c)):>3} gestures")
        print("\nThen: ff9mapkit animations <character>   (e.g. ff9mapkit animations vivi)")
        return 0
    try:
        acts = A.actions(args.character)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    if args.filter:
        f = args.filter.lower()
        acts = [(a, i) for a, i in acts if f in a]
    print(f"{args.character}: {len(acts)} gesture(s). In a [cutscene] step write  animation = \"<name>\".")
    print(f"  core aliases (every character): {'  '.join(sorted(set(A.CORE)))}\n")
    if args.ids:
        for a, i in acts:
            print(f"  {a:<26} {i}")
    else:
        names = [a for a, _ in acts]
        for r in range(0, len(names), 3):
            print("  " + "".join(f"{n:<26}" for n in names[r:r + 3]).rstrip())
    return 0


def _cmd_flags(args: argparse.Namespace) -> int:
    """Browse the FF9 story-flag registry (named vars, reserved regions, scenario milestones, safe band)."""
    from . import flags as F
    rows = F.registry_rows()
    if args.filter:
        f = args.filter.lower()
        rows = [r for r in rows if f in r[1].lower() or f in r[3].lower()]
    print(f"{len(rows)} registry entr(ies). Author a custom story flag with a [[flag]] table "
          f"(name + index in [{F.FIRST_SAFE_FLAG}, {F.SAFE_CUSTOM_END})), then gate by name "
          f'(requires_flag = "<name>").\n')
    for kind, name, loc, meaning, tier in rows:
        print(f"  [{kind:8}] {name:24} {loc:18} ({tier})  {meaning}")
    return 0


def _cmd_flags_inspect(args: argparse.Namespace) -> int:
    """Decode + render a save's gEventGlobal story state. Reads an encrypted SavedData_ww.dat (one report
    per populated slot), a Memoria plaintext extra-save, or an open save JSON / bare Base64 gEventGlobal."""
    from . import flags as F
    from . import save as S
    try:
        reports = S.inspect(args.save)
    except Exception as e:                                              # noqa: BLE001
        print(f"could not read story state: {e}")
        return 2
    multi = len(reports) > 1
    for i, (label, rep) in enumerate(reports):
        if multi:                                                      # label each slot of a multi-save .dat
            print(("\n" if i else "") + f"=== {label} ===")
        print(F.render_report(rep, show_bits=args.all))
    return 0


def _cmd_items_inspect(args: argparse.Namespace) -> int:
    """Decode + render a save's items / equipment / gil (read-only) from the Memoria extra file -- the
    load-authoritative store. One report per populated slot of a SavedData_ww.dat, or one for a given extra."""
    from . import save_items as SI
    try:
        reports = SI.inspect(args.save)
    except Exception as e:                                              # noqa: BLE001
        print(f"could not read items/equipment: {e}")
        return 2
    multi = len(reports) > 1
    for i, (label, rep) in enumerate(reports):
        if multi:
            print(("\n" if i else "") + f"=== {label} ===")
        print(SI.render_report(rep))
    return 0


def _cmd_items_set_gil(args: argparse.Namespace) -> int:
    """Write a save's gil. Given a Memoria extra-save directly -> writes that extra (load-authoritative). Given a
    SavedData_ww.dat container + a slot -> writes the encrypted MAIN block AND mirrors to the Memoria extra when
    present (so a vanilla no-extra save is editable too). Dry-run by default; --apply performs it (backup-guarded)."""
    from . import save_items as SI
    try:
        if SI.load_extra_common(args.save)[0] is not None:             # a Memoria extra-save directly
            rep = SI.set_gil(args.save, args.gil, dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_gil_write(rep))
        else:                                                          # a SavedData_ww.dat container + slot
            block = SI._resolve_block(slot=args.slot, save=args.save_no, autosave=args.autosave)
            res = SI.set_gil_in_save(args.save, block, args.gil, dry_run=not args.apply,
                                     backup=not args.no_backup)
            print(SI.render_gil_dual(res))
    except Exception as e:                                              # noqa: BLE001
        print(f"could not set gil: {e}")
        return 2
    return 0


def _cmd_items_set_item(args: argparse.Namespace) -> int:
    """Set an item's inventory count (count 0 removes it). On a container, dual-writes the MAIN block + the
    Memoria extra mirror (so a vanilla no-extra save is editable too); on an extra-save directly, writes that.
    Dry-run unless --apply."""
    from . import save_items as SI
    try:
        if SI.load_extra_common(args.save)[0] is not None:             # a Memoria extra-save directly
            rep = SI.set_item(args.save, args.item, args.count, dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_item_write(rep))
        else:                                                          # a SavedData_ww.dat container + slot
            block = SI._resolve_block(slot=args.slot, save=args.save_no, autosave=args.autosave)
            res = SI.set_item_in_save(args.save, block, args.item, args.count, dry_run=not args.apply,
                                      backup=not args.no_backup)
            print(SI.render_item_dual(res))
    except Exception as e:                                              # noqa: BLE001
        print(f"could not set item: {e}")
        return 2
    return 0


def _cmd_items_set_equip(args: argparse.Namespace) -> int:
    """Set one equip slot of one character (item 'empty'/255 unequips). On a container, dual-writes the MAIN
    block + the Memoria extra mirror (so a vanilla no-extra save is editable too); on an extra-save directly,
    writes that. Dry-run unless --apply."""
    from . import save_items as SI
    try:
        if SI.load_extra_common(args.save)[0] is not None:             # a Memoria extra-save directly
            rep = SI.set_equip(args.save, args.character, args.equip_slot, args.item,
                               dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_equip_write(rep))
        else:                                                          # a SavedData_ww.dat container + slot
            block = SI._resolve_block(slot=args.slot, save=args.save_no, autosave=args.autosave)
            res = SI.set_equip_in_save(args.save, block, args.character, args.equip_slot, args.item,
                                       dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_equip_dual(res))
    except Exception as e:                                              # noqa: BLE001
        print(f"could not set equipment: {e}")
        return 2
    return 0


def _cmd_items_set_keyitem(args: argparse.Namespace) -> int:
    """Give / remove a KEY (important) item by name. On a container, dual-writes the MAIN block's rareItems +
    the Memoria extra's rareItemsEx (so a vanilla no-extra save is editable too); on an extra-save directly,
    writes that. Default gives it (obtained); --remove removes it, --used marks it used. Dry-run unless --apply."""
    from . import save_items as SI
    try:
        obtained = not args.remove and not args.not_obtained
        used = args.used and not args.remove
        if SI.load_extra_common(args.save)[0] is not None:             # a Memoria extra-save directly
            rep = SI.set_keyitem_extra(args.save, args.keyitem, obtained=obtained, used=used,
                                       dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_keyitem_write(rep))
        else:                                                          # a SavedData_ww.dat container + slot
            block = SI._resolve_block(slot=args.slot, save=args.save_no, autosave=args.autosave)
            res = SI.set_keyitem_in_save(args.save, block, args.keyitem, obtained=obtained, used=used,
                                         dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_keyitem_dual(res))
    except Exception as e:                                              # noqa: BLE001
        print(f"could not set key item: {e}")
        return 2
    return 0


def _cmd_items_set_stat(args: argparse.Namespace) -> int:
    """Set a character's permanent growth stat (Speed/Strength/Magic/Spirit) to a target value -- writes both the
    displayed `basis` and the hidden equipment `bonus` accumulator so the change shows immediately AND holds
    through level-ups. On a container, dual-writes the MAIN block + the Memoria extra mirror (vanilla saves
    editable too); on an extra-save directly, writes that. Dry-run unless --apply."""
    from . import save_items as SI
    try:
        if SI.load_extra_common(args.save)[0] is not None:             # a Memoria extra-save directly
            rep = SI.set_stat_extra(args.save, args.character, args.stat, args.value,
                                    dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_stat_write(rep))
        else:                                                          # a SavedData_ww.dat container + slot
            block = SI._resolve_block(slot=args.slot, save=args.save_no, autosave=args.autosave)
            res = SI.set_stat_in_save(args.save, block, args.character, args.stat, args.value,
                                      dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_stat_dual(res))
    except Exception as e:                                              # noqa: BLE001
        print(f"could not set stat: {e}")
        return 2
    return 0


def _cmd_items_set_ap(args: argparse.Namespace) -> int:
    """Set the AP of a character's ability (so it's mastered / usable). `ability` is a name, an AA:X / SA:X token,
    a numeric abil_id, or 'all'; `value` is master / max / forget / a number. On a container, dual-writes the MAIN
    block's pa array + the Memoria extra's pa_extended (so a vanilla no-extra save is editable too); on an
    extra-save directly, writes that. The editor changes abilities ALREADY in the pool. Dry-run unless --apply."""
    from . import save_items as SI
    try:
        if SI.load_extra_common(args.save)[0] is not None:             # a Memoria extra-save directly
            rep = SI.set_ap_extra(args.save, args.character, args.ability, args.value,
                                  dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_ability_write(rep))
        else:                                                          # a SavedData_ww.dat container + slot
            block = SI._resolve_block(slot=args.slot, save=args.save_no, autosave=args.autosave)
            res = SI.set_ap_in_save(args.save, block, args.character, args.ability, args.value,
                                    dry_run=not args.apply, backup=not args.no_backup)
            print(SI.render_ability_dual(res))
    except Exception as e:                                              # noqa: BLE001
        print(f"could not set AP: {e}")
        return 2
    return 0


def _cmd_flags_writers(args: argparse.Namespace) -> int:
    """``flags-writers [BIT ...]``: which script the game loads sets each story flag (rung C30; ``flagwriters``). With
    no bit, every flag in the safe band that some loaded script sets, grouped by flag."""
    import json
    import time
    from . import flagwriters as FW
    from .config import find_game_path
    from .flags import CHOICE_SCRATCH_FLOOR, FIRST_SAFE_FLAG
    game = find_game_path(args.game)
    t0 = time.time()
    rows = FW.scan(game, cache=FW.default_cache(game))
    if args.bits:
        bits = {b: FW.writers(rows, b) for b in args.bits}
    else:
        bits = FW.set_flags(rows, FIRST_SAFE_FLAG, CHOICE_SCRATCH_FLOOR - 1)
    out = {"scripts": len(rows), "unreadable": [r["name"] for r in rows if r["error"]],
           "seconds": round(time.time() - t0, 2),
           "flags": {str(b): {"writers": ws, "text": FW.describe(b, ws)[0], "state": FW.describe(b, ws)[1]}
                     for b, ws in bits.items()}}
    if args.report_json:
        from pathlib import Path
        Path(args.report_json).write_text(json.dumps(out, indent=1), encoding="utf-8")
    if args.json:
        print(json.dumps(out, indent=1))
        return 0
    print(f"{len(rows)} scripts the game loads from its mod folders, read in {out['seconds']} s"
          + (f" ({len(out['unreadable'])} unreadable: {', '.join(out['unreadable'][:5])})" if out["unreadable"] else ""))
    if not bits:
        print("no loaded script sets a story flag in the safe band")
    for b, rec in out["flags"].items():
        print(f"{b}: {rec['text']}")
        for w in rec["writers"]:
            how = ", ".join(f"{n} {k}" for k, n in (("sets", w["sets"]), ("clears", w["clears"]),
                                                     ("computed", w["computed"])) if n)
            print(f"    {w['label']} [{w['folder']}]: {how}" + (" (a whole byte)" if w["whole_byte"] else ""))
    return 0


def _cmd_flags_diff(args: argparse.Namespace) -> int:
    """Diff two saves' gEventGlobal story state (A -> B) -- what a beat / session wrote. Each arg reads the
    same forms as flags-inspect; with one save, --slot-a/--slot-b pick two slots (default: slot 0 -> slot 1)."""
    from . import flags as F
    from . import save as S
    try:
        reps_a = S.inspect(args.a)
        reps_b = S.inspect(args.b) if args.b else reps_a
    except Exception as e:                                              # noqa: BLE001
        print(f"could not read story state: {e}")
        return 2
    sa = args.slot_a if args.slot_a is not None else 0
    sb = args.slot_b if args.slot_b is not None else (1 if args.b is None else 0)
    if not 0 <= sa < len(reps_a):
        print(f"save A has {len(reps_a)} populated slot(s); --slot-a {sa} is out of range")
        return 2
    if not 0 <= sb < len(reps_b):
        print(f"save B has {len(reps_b)} populated slot(s); --slot-b {sb} is out of range "
              f"(diffing two slots of one save needs >=2 populated slots)")
        return 2
    (la, ra), (lb, rb) = reps_a[sa], reps_b[sb]
    print(f"A: {la}\nB: {lb}\n")
    print(F.render_diff(F.diff_reports(ra, rb), show_bits=args.all))
    return 0


def _cmd_journal_dash(args: argparse.Namespace) -> int:
    """T1b -- the IN-GAME paged dashboard generated from the same row catalog. `pages` prints the
    layout with every width MEASURED (content.text.measure, the kit's own proportional model), `eb`
    disassembles the emitted bytes so the shipped stream is reviewable without a build."""
    import json as _json
    from . import journal as _J
    from . import journalfield as JF
    if args.action == "pages":
        reps = JF.measure_pages()
        if args.json:
            print(_json.dumps([{"key": r.key, "title": r.title, "lines": r.lines, "slots": r.slots,
                                "eb_bytes": r.eb_bytes, "header_width": round(r.header_width, 2),
                                "widest_value_line": round(r.widest_value_line, 2),
                                "rows": [{"row": a, "kind": b, "literal_width": round(c, 2),
                                          "worst_case_width": round(d, 2)}
                                         for a, b, c, d in r.rows]} for r in reps], indent=2))
            return 0
        used, budget = JF.eb_budget()
        live = JF.live_key_item_count()
        n_off = len(_J.ROWS) - sum(1 for s in _J.ROWS if JF.renderable(s.id))
        print(f"{len(JF.PAGES)} page(s); key-item denominator {_J.KEY_ITEM_EB_COUNT} "
              f"(journal.KEY_ITEM_EB_COUNT -- the same constant the .eb sum is built from; this "
              f"install reads {live if live is not None else 'UNREACHABLE'})")
        print(f"{len(_J.ROWS) - n_off} of {len(_J.ROWS)} catalog row(s) can carry a live value and are "
              f"placed; {n_off} are unrenderable and are on NO page (they keep their reason in "
              f"`journal rows` / `journal report`)\n")
        print(f"--- the [TBLE] banks (one .mes entry each, txid assigned by the build) ---")
        for name, body in JF.table_texts().items():
            print(f"  {name}: {body!r}")
        print("\n--- the menu entry ---")
        for ln in JF.menu_text().split("\n"):
            print(f"  {_text_measure_line(ln)}")
        for p, rep in zip(JF.PAGES, reps):
            print(f"\n--- {rep.key}: {rep.lines} line(s), {rep.slots}/{JF.MES_VALUE_SLOTS} slot(s), "
                  f"{rep.eb_bytes} .eb byte(s) ---")
            text, _exprs = JF.render_page(p)
            for ln, (rid, kind, lit, worst) in zip(text.split("\n")[1:], rep.rows):
                print(f"  {_text_measure_line(ln)}  worst {worst:5.2f}  {rid} ({kind})")
            print(f"  {_text_measure_line(text.split(chr(10))[0])}   <- header (rule grown to the "
                  f"widest line -- cosmetic; the engine bakes Width from the real strings)")
        print(f"\ntotal .eb body {used} of {budget} ({100.0 * used / budget:.1f}% of the offset budget)")
        bad = JF.lint_pages(check_live_install=not args.offline)
        for msg in bad:
            print(f"journal page layout: {msg}")
        return 2 if bad else 0
    # --- eb: the decoded listing ------------------------------------------------------------------
    txids = {p.key: 700 + i for i, p in enumerate(JF.PAGES)}
    if args.page:
        pg = next((p for p in JF.PAGES if p.key == args.page), None)
        if pg is None:
            print(f"no such page {args.page!r} (have: {', '.join(p.key for p in JF.PAGES)})")
            return 2
        text, exprs = JF.render_page(pg)
        body = JF.page_body(exprs, txids[pg.key], table_slots=JF.table_slots_of(pg))
        print(f"page {pg.key!r} -- .mes entry (txid {txids[pg.key]}; a [TEXT=<name>,slot] bank is a "
              f"[[text_table]] name the build resolves to a txid):\n")
        for ln in text.split("\n"):
            print(f"    {ln}")
        print(f"\npage {pg.key!r} -- {len(body)} .eb byte(s), {len(exprs)} slot write(s) "
              f"+ 1 WindowSync:\n")
    else:
        body = JF.talk_body(txids, 699)
        print(f"the whole talk handler -- {len(body)} .eb byte(s) "
              f"(menu txid 699, page txids {txids}):\n")
    for ln in JF.pretty_listing(body):
        print(f"    {ln}")
    return 0


def _text_measure_line(ln: str) -> str:
    from .content import text as _t
    return f"{_t.measure(ln):5.2f}u  {ln}"


def _cmd_journal(args: argparse.Namespace) -> int:
    """The 100%-completion JOURNAL -- read-only. `report` decodes one save (one section per populated
    slot), `diff` shows what a session moved, `rows` dumps the row catalog (no save, no install), `lint`
    runs the schema gate (exit 2 on any violation, so it works in CI)."""
    import json as _json
    from . import journal as J
    if args.action in ("pages", "eb"):                                  # T1b: the in-game dashboard
        return _cmd_journal_dash(args)
    if args.action in ("rows", "lint"):                                 # neither touches a save or the install
        if args.action == "lint":
            bad = J.lint_rows()
            for msg in bad:
                print(f"journal row schema: {msg}")
            # The in-game half is part of the same contract, so ONE gate covers both -- a page that
            # drops a row, busts the 8-slot ceiling or wraps its header fails `journal lint`.
            # `--offline` drops ONLY the live-install read (the key-item bake): without it, a machine
            # that cannot see the install FAILS rather than passing on an unverified bake.
            from . import journalfield as JF
            pbad = JF.lint_pages(check_live_install=not args.offline)
            for msg in pbad:
                print(f"journal page layout: {msg}")
            # The walkthrough catalog (data/journal_catalog.toml) is what a writer edits by hand --
            # its laws (text budgets, measured beats, one predicate per entry) belong in the same
            # gate, so the command the authoring worksheets point to checks the strings just written.
            from . import journalcatalog as JC
            sections, entries, deferred = JC.load_catalog()
            cbad = JC.lint_catalog(sections, entries, deferred)
            for msg in cbad:
                print(f"journal catalog: {msg}")
            print(f"{len(J.ROWS)} row(s) + {len(JF.PAGES)} page(s) + {len(sections)} section(s) and "
                  f"{len(entries)} entry row(s) checked, {len(bad) + len(pbad) + len(cbad)} violation(s)")
            return 2 if (bad or pbad or cbad) else 0
        specs = J.rows_json()
        if args.json:
            print(_json.dumps(specs, indent=2))
            return 0
        print(f"{len(specs)} journal row(s) -- id / category / denominator / provenance / status\n")
        for s in specs:
            if args.category and s["category"] != args.category:
                continue
            den = f"/{s['denom']}" if s["denom"] is not None else ""
            print(f"  {s['id']:<34} {s['category']:<9} {s['label']}{den}")
            print(f"  {'':<34} {s['provenance']:<9} {s['status']:<12} {s['source']}")
        return 0
    if not args.save:
        print(f"journal {args.action} needs a save path (SavedData_ww.dat, a Memoria extra-save, a save "
              "JSON, or a bare Base64 gEventGlobal blob)")
        return 2
    try:
        reps_a = J.reports(args.save)
        reps_b = J.reports(args.b) if args.b else reps_a
    except Exception as e:                                              # noqa: BLE001
        print(f"could not read completion state: {e}")
        return 2
    if args.action == "diff":
        sa = args.slot_a if args.slot_a is not None else 0
        sb = args.slot_b if args.slot_b is not None else (1 if args.b is None else 0)
        if not 0 <= sa < len(reps_a):
            print(f"save A has {len(reps_a)} populated slot(s); --slot-a {sa} is out of range")
            return 2
        if not 0 <= sb < len(reps_b):
            print(f"save B has {len(reps_b)} populated slot(s); --slot-b {sb} is out of range "
                  f"(diffing two slots of one save needs >=2 populated slots)")
            return 2
        print(J.render_diff(J.diff_reports(reps_a[sa], reps_b[sb])))
        return 0
    if args.slot is not None:                                           # report: one slot, or all of them
        if not 0 <= args.slot < len(reps_a):
            print(f"this save has {len(reps_a)} populated slot(s); --slot {args.slot} is out of range")
            return 2
        reps_a = [reps_a[args.slot]]
    # A row whose READER RAISED is a kit bug, not missing save state, and it exits non-zero so a
    # broken reader cannot ride along inside an otherwise-fine-looking report (the `--json` path
    # carries the same fact per row as `"status": "error"` + `"error"`).
    broken = sum(len(r.broken) for r in reps_a)
    if args.json:
        print(_json.dumps([{"label": r.label, "rows": J.rows_json(r)} for r in reps_a], indent=2))
        return 2 if broken else 0
    multi = len(reps_a) > 1
    for i, rep in enumerate(reps_a):
        if multi:                                                      # label each slot of a multi-save .dat
            print(("\n" if i else "") + f"=== {rep.label} ===")
        print(J.render_report(rep, category=args.category, show_all=args.all))
    return 2 if broken else 0


def _cmd_save_edit(args: argparse.Namespace) -> int:
    """Set a real FF9 save's story state (ScenarioCounter + flags) -- the RECREATE verb. Dry-run unless
    --out or --in-place is given; --in-place backs the original up first. Never mutates other state."""
    import os
    import time
    import tomllib
    from . import flags as F
    from . import save as S
    try:
        sv = S.FF9Save.load(args.save)
    except Exception as e:                                              # noqa: BLE001
        print(f"could not read save: {e}")
        return 2

    if args.list:
        rows = sv.populated()
        print(f"{len(rows)} populated save(s) in {args.save}:\n")
        for s in rows:
            who = "autosave" if s.block == 0 else f"slot {s.slot} save {s.save}"
            print(f"  block {s.block:<3} [{who:14}]  ScenarioCounter {s.scenario:<6} {s.beat:<20} mognet locks {s.mognet_locks}")
        return 0

    # pick the target block
    if args.block is not None:
        n = args.block
    elif args.autosave:
        n = 0
    elif args.slot is not None and args.save_index is not None:
        n = S.block_index(args.slot, args.save_index)
    else:
        print("pick a save: --list to see them, then --slot S --save V (or --autosave, or --block N).")
        return 2

    # resolve edits
    name_map = {}
    if args.names:
        try:
            with open(args.names, "rb") as fh:
                name_map = F.collect_flag_defs(tomllib.load(fh))
        except Exception as e:                                         # noqa: BLE001
            print(f"--names: {e}")
            return 2

    def _bits(spec):
        out = []
        for tok in (spec or "").split(","):
            tok = tok.strip()
            if tok:
                out.append(F.resolve(tok, name_map))
        return out

    extra = S.extra_file_path(args.save, n)
    extra_exists = bool(extra and os.path.exists(extra))
    def _worldpos(spec):
        """Parse --world-pos 'X,Z' into (x, z) floats; either may be blank to leave that axis alone."""
        if not spec:
            return None, None
        parts = [p.strip() for p in spec.split(",")]
        if len(parts) != 2:
            raise ValueError("--world-pos must be 'X,Z' (two comma-separated numbers; leave one blank to keep it)")
        return (float(parts[0]) if parts[0] else None, float(parts[1]) if parts[1] else None)

    try:
        scenario = F.resolve_scenario(args.scenario) if args.scenario else None
        set_bits, clear_bits = _bits(args.set_flags), _bits(args.clear_flags)
        wx, wz = _worldpos(getattr(args, "world_pos", None))
        wactor = getattr(args, "world_actor", "player") or "player"
        # Memoria's per-slot extra file holds the AUTHORITATIVE gEventGlobal (it overrides the vanilla main
        # block on load), so read from it when present; fall back to the main block for a vanilla-only save.
        src = S.read_extra_gEventGlobal(extra) if extra_exists else None
        if src is None:
            src = sv.gEventGlobal(n)
        geg = bytearray(src)
        if wx is not None or wz is not None:               # show the current spot so the user has a reference
            print(f"current {wactor} overworld position: "
                  f"{tuple(round(v, 1) for v in S.decode_world_position(geg, wactor))} (X, Z; Y ground-snapped)")
        notes = S.edit_story_state(geg, scenario=scenario, set_flags=set_bits, clear_flags=clear_bits)
        notes += S.edit_world_position(geg, wx, wz, actor=wactor)
        sv.set_gEventGlobal(n, bytes(geg))                 # stage the vanilla main-block edit (in memory)
    except (ValueError, IndexError) as e:
        print(f"edit failed: {e}")
        return 2

    if not notes:
        print("nothing to change (give --scenario / --set / --clear).")
        return 0
    who = "autosave" if n == 0 else f"slot {(n - 1) // 15} save {(n - 1) % 15}"
    print(f"block {n} [{who}] changes:")
    for note in notes:
        print(f"  - {note}")
    print("  Memoria extra file: " + ("present (governs the loaded state)" if extra_exists else "none (vanilla save)"))

    def _backup(path):
        bak = S._unique_backup_path(f"{path}.bak.{time.strftime('%Y%m%d-%H%M%S')}")
        with open(path, "rb") as s, open(bak, "wb") as d:
            d.write(s.read())
        return bak

    if getattr(args, "in_place", False):
        print(f"  backed up -> {_backup(args.save)}")
        sv.write(args.save)
        if extra_exists:
            print(f"  backed up -> {_backup(extra)}")
            S.patch_extra_gEventGlobal(extra, bytes(geg))
            chk = S.read_extra_gEventGlobal(extra)
            print(f"  patched main block + Memoria extra ({os.path.basename(extra)}); "
                  f"verified extra ScenarioCounter now {chk[0] | chk[1] << 8}")
        else:
            print("  patched main block")
    elif args.out:
        sv.write(args.out)
        print(f"wrote edited main container -> {args.out}")
        if extra_exists:
            print("  NOTE: --out writes only the main container; the Memoria extra file GOVERNS the loaded "
                  "state and is NOT included -- use --in-place to edit a loadable save.")
    else:
        print("(dry run -- pass --in-place to edit the real save, or --out FILE for a main-container copy)")
    return 0


def _safe_console():
    """Keep dialogue output (which dumps arbitrary FF9 text -- smart quotes, box-drawing, CJK) from crashing
    a legacy console: replace any char the console encoding can't represent instead of raising. No-op on a
    UTF-8 console / when stdout can't be reconfigured."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")       # keep the console's encoding; just don't crash
        except Exception:                              # noqa: BLE001 -- redirected/older stream
            pass


def _cmd_dialogue(args: argparse.Namespace) -> int:
    """View the authored dialogue of a field.toml -- every NPC line / event message / choice prompt /
    cutscene 'say', with its FINAL on-screen wrapping (the well-formatted-text check). Read-only. A
    campaign.toml (a [campaign] manifest) instead reviews EVERY member field's dialogue in one pass."""
    _safe_console()
    import tomllib
    from . import dialogue as DLG
    from .build import FieldProject
    try:
        with open(args.field, "rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as e:
        print(f"failed to load: {e}", file=sys.stderr)
        return 2
    # a campaign manifest has a [campaign] table and [[field]] members (a list); a single field has a
    # [field] TABLE -- so a field.toml never misroutes even if it carries a stray [campaign] key.
    is_campaign = "campaign" in data and not isinstance(data.get("field"), dict)
    if is_campaign:
        return _dialogue_campaign(args, DLG)
    try:
        proj = FieldProject.load(args.field)
    except (OSError, ValueError) as e:
        print(f"failed to load: {e}", file=sys.stderr)
        return 2
    lines = DLG.project_dialogue(proj)
    if not lines:
        print(f"{args.field}: no dialogue (no NPC lines / events / choices / cutscene says).")
        return 0
    print(f"dialogue: {args.field}  ({len(lines)} line(s))\n")
    print(DLG.format_lines(lines, clean=args.clean))
    bad = DLG.flag_overflow(lines)
    if bad:
        print(f"{len(bad)} line(s) may overflow the window (an unbreakable wide word) -- check in-game:",
              file=sys.stderr)
        for ln in bad:
            print(f"  ! {ln.who}", file=sys.stderr)
    return 0


def _dialogue_campaign(args: argparse.Namespace, DLG) -> int:
    """Review every member field's authored dialogue in a campaign.toml, in member order, with a roll-up
    (total lines + which fields may overflow). A member that fails to load is noted and skipped, not fatal."""
    from pathlib import Path
    from . import campaign
    from .build import FieldProject
    try:
        plan = campaign.load_campaign(args.field)
    except (campaign.CampaignError, OSError, ValueError) as e:
        print(f"failed to load campaign: {e}", file=sys.stderr)
        return 2
    base = Path(args.field).parent
    members = []
    # the campaign's shared [[flag]] names, as build_campaign hands them to every member: loaded bare, a
    # member gating on one ("unknown flag name 'chapel_open'") was skipped and the review read 0 lines
    shared = campaign.shared_flag_names(plan, campaign._journey_of(plan, base))
    for m in plan.members:
        p = (base / m.toml_rel)
        label = f"{m.name} (id {m.new_id})"
        # a crafted/stale toml_rel must not read outside the set (lexical screen first -- _rel_is_clean)
        if not (campaign._rel_is_clean(m.toml_rel) or campaign._within(base, p)):
            members.append((label, None, f"field.toml path escapes the campaign folder ({m.toml_rel})"))
            continue
        try:
            members.append((label, FieldProject.load(p, flag_names=shared), None))
        except Exception as e:                         # noqa: BLE001 -- one broken member must not abort the review
            members.append((label, None, f"{type(e).__name__}: {e}"))
    fields = DLG.campaign_dialogue(members)
    print(f"dialogue (campaign): {plan.name}  ({len(fields)} member field(s))\n")
    total, with_dialogue, overflow = 0, 0, []
    for fd in fields:
        if fd.error:
            print(f"=== {fd.label} ===  (skipped: {fd.error})\n")
            continue
        if not fd.lines:
            print(f"=== {fd.label} ===  (no dialogue)\n")
            continue
        with_dialogue += 1
        total += len(fd.lines)
        print(f"=== {fd.label} ===  ({len(fd.lines)} line(s))")
        print(DLG.format_lines(fd.lines, clean=args.clean))
        bad = DLG.flag_overflow(fd.lines)
        if bad:
            overflow.append((fd.label, bad))
    print(f"total: {total} line(s) across {with_dialogue} field(s) with dialogue.")
    if overflow:
        print(f"{len(overflow)} field(s) may overflow the window (an unbreakable wide word) -- check in-game:",
              file=sys.stderr)
        for label, bad in overflow:
            for ln in bad:
                print(f"  ! {label}: {ln.who}", file=sys.stderr)
    return 0


def _cmd_dialogue_import(args: argparse.Namespace) -> int:
    """Read a REAL FF9 field's dialogue (or a built mod folder's, with --mod) and show 'NPC -> text' --
    the 'import from the game to prove plausibility' verb. Reading the live install needs UnityPy."""
    _safe_console()
    from . import dialogue as DLG
    try:
        if args.mod:
            lines = DLG.read_local_dialogue(args.mod, args.field, lang=args.lang)
            src = args.mod
        else:
            lines = DLG.read_field_dialogue(args.field, lang=args.lang, game=args.game, zone_id=args.zone_id)
            src = "the game install"
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    show_all = args.show_all
    shown = DLG.present(lines, show_system=show_all, dedupe=not show_all)
    print(f"dialogue-import: {args.field}  (from {src}, lang {args.lang}) -- {len(shown)} line(s)\n")
    print(DLG.format_lines(lines, clean=args.clean, show_system=show_all, dedupe=not show_all))
    hidden = len(lines) - len(shown)
    if hidden and not show_all:
        print(f"({hidden} system/duplicate window(s) hidden -- pass --all to show them)", file=sys.stderr)
    unresolved = sum(1 for ln in shown if ln.text is None)
    if unresolved and not args.mod:
        status = DLG.text_source_status(game=args.game)
        if status != "ok":
            print(f"note: {unresolved} line(s) unresolved -- {status}.", file=sys.stderr)
        else:
            print(f"note: {unresolved} line(s) had no resolvable text -- the field's text block didn't "
                  "cover them; pass --zone-id <n> to read a specific <n>.mes block directly.", file=sys.stderr)
    if args.out:
        import json
        recs = [{"source": ln.source, "who": ln.who, "txid": ln.txid, "tail": ln.tail,
                 "pos": list(ln.pos) if ln.pos else None, "text": ln.text} for ln in shown]
        from pathlib import Path
        Path(args.out).write_text(json.dumps(recs, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {args.out}  (SE-derived view -- keep it gitignored)")
    return 0


def _cmd_fork_report(args: argparse.Namespace) -> int:
    """Preview, OFFLINE, what a fork of a real field will and won't reproduce (roster / interaction
    fidelity, story gating, a suggested [startup] beat) -- the 'before you fork, is it faithful?' verb."""
    _safe_console()
    from . import forkreport as FR
    trace = getattr(args, "trace", None)
    needs_trace = [flag for flag, v in (("--fork-trace", getattr(args, "fork_trace", None)),
                                        ("--member", getattr(args, "member", None)),
                                        ("--donor", getattr(args, "donor", None)),
                                        ("--script", getattr(args, "script", None)),
                                        ("--fork-script", getattr(args, "fork_script", None)),
                                        ("--fork-root", getattr(args, "fork_root", None)),
                                        ("--lang", None if getattr(args, "explain", False)
                                         else getattr(args, "lang", None))) if v]
    if needs_trace and not trace:                   # an option that would silently do nothing is refused
        print(f"fork-report: {', '.join(needs_trace)} {'reads' if len(needs_trace) == 1 else 'read'} story traces -- give the stock side's runs with "
              f"--trace", file=sys.stderr)
        return 2
    if trace and getattr(args, "explain", False):
        print("fork-report: --trace adds an axis to the report, and --explain prints no report -- run them "
              "apart", file=sys.stderr)
        return 2
    try:
        fid = FR.resolve_field_id(args.field, game=args.game)
        if getattr(args, "explain", False):
            print(FR.format_explain(FR.explain(fid, game=args.game, lang=getattr(args, "lang", None) or "us")))
            return 0
        rep = FR.analyze(fid, game=args.game)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    text = FR.format_report(rep)
    if trace:                                       # rung 4: the traced axis (studies/story-trace/PLAN.md)
        from . import storytrace as S
        fork_trace = args.fork_trace or []
        got = _story_trace_digests(args, trace, fork_trace, who="fork-report", fork_flag="--fork-trace")
        if got is None:
            return 2
        sd, fd, members = got
        try:
            share = S.field_share(fid, sd, fd, members=members)
        except (ValueError, RuntimeError) as ex:    # TraceError is a ValueError
            print(f"fork-report: {ex}", file=sys.stderr)
            return 2

        whole = ("`ff9mapkit story-trace <the --trace runs> --fork <the --fork-trace runs>` and the same "
                 "--member/--donor/--script/--fork-script/--fork-root/--lang") if fd else ""
        text += "\n\n" + S.format_field_share(share, static=rep.story_writes, whole=whole).rstrip("\n")
    print(text)
    return 0


def _cmd_logic_map(args: argparse.Namespace) -> int:
    """Build a read-only LOGIC MAP of a real field's whole ``.eb`` -- every entry/routine, the resolved call
    graph (RunScript edges), and the dialogue/item/flag side-effects each routine performs. The legible,
    inspectable VIEW of a verbatim fork (whose declarative blocks are empty by design)."""
    _safe_console()
    from . import forkreport as FR
    from . import logic_map as LM
    try:
        fid = FR.resolve_field_id(args.field, game=args.game)
        lm = LM.logic_map(fid, game=args.game)
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if getattr(args, "json", False):
        import json
        print(json.dumps(LM.to_dict(lm), indent=2))
    else:
        print(LM.format_logic_map(lm))
    return 0


def _cmd_chocobo_export(args: argparse.Namespace) -> int:
    """Export a Chocobo Hot & Cold forest's dig PRIZE POOL + TIMER as an editable ``[chocobo]`` block --
    paste it into the verbatim fork's field.toml, edit values, build/deploy. Applying an unedited export
    is byte-identical. Source: a real field (2950/2951/2952 or an FBG selector) or a verbatim project's
    field.toml (scanned through the build's own compose, so slot coordinates match the build exactly)."""
    _safe_console()
    from .content import chocobo as CH
    src = str(args.source)
    note = ""
    try:
        if src.lower().endswith(".toml"):
            from .build import FieldProject, compose_verbatim_eb
            project = FieldProject.load(src)
            data, _suffix = compose_verbatim_eb(project)
            if data is None:
                print("that field.toml has no [verbatim_eb] block with a valid `bin` -- [chocobo] only "
                      "applies to a verbatim forest fork", file=sys.stderr)
                return 2
            note = f" ({project.name})"
        else:
            from . import forkreport as FR
            from .extract import EventBundle
            fid = FR.resolve_field_id(src, game=args.game)
            data = EventBundle(args.game).eb_for_id(fid)
            note = f" (field {fid})"
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    sc = CH.scan(data)
    if sc is None:
        print(f"no dig-prize pool found in{note or ' this field'} -- Chocobo Hot & Cold lives in fields "
              "2950 (Forest) / 2951 (Lagoon) / 2952 (Air Garden)", file=sys.stderr)
        return 2
    print(CH.export_toml(sc, field_note=note))
    return 0


def _cmd_lint_eb(args: argparse.Namespace) -> int:
    """Structurally lint a field's ``.eb`` (decode / jump bounds / switch bounds / reachable terminator /
    dangling RunScript) -- the offline soundness check for a verbatim fork or an in-place edit. Accepts a
    real field id/name OR a path to a ``.eb`` / verbatim ``.bin``. Exit 1 if any ERROR is found."""
    _safe_console()
    from . import eblint
    import os
    target = args.field
    try:
        if os.path.isfile(target):
            data = open(target, "rb").read()
            label = os.path.basename(target)
        else:
            from . import forkreport as FR
            from .extract import EventBundle
            fid = FR.resolve_field_id(target, game=args.game)
            data = EventBundle(args.game).eb_for_id(fid)
            label = f"field {fid}"
    except (RuntimeError, FileNotFoundError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if not data:
        print(f"no .eb bytes for {target} (not present in this install)", file=sys.stderr)
        return 2
    issues = eblint.lint_eb(data)
    errs = eblint.errors(issues)
    for i in issues:
        print(str(i))
    print(f"\n{label}: {len(errs)} error(s), {len(issues) - len(errs)} warning(s)")
    return 1 if errs else 0


def _cmd_find_rooms(args: argparse.Namespace) -> int:
    """Sweep all fields for the best swap/demo TEST ROOMS (single-PC + swap-clean + a close 3/4 camera).
    The 'where can I cleanly walk as a swapped character / see the model's detail?' verb -- a ~45s offline
    sweep (a cheap .eb prefilter, then a camera read on the survivors)."""
    _safe_console()
    from . import forkreport as FR
    print(f"Sweeping fields for swap/demo rooms (this takes ~45s)...", file=sys.stderr)
    try:
        sweep = FR.find_rooms(game=args.game, limit=args.limit, max_fov=args.max_fov)
    except (RuntimeError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(FR.format_room_table(sweep))
    return 0


def _cmd_items(args: argparse.Namespace) -> int:
    """List FF9 item names + ids (use a name for `give_item = ["<name>", count]`). With --abilities, list each
    character's learnable abilities (name / AA:X-SA:X token / AP-to-master) for `items-set-ap` instead."""
    if getattr(args, "abilities", False):
        from . import abilities as AB
        if not AB.available():
            print("ability names need your FF9 install (set FF9_GAME_PATH or run from the game dir). You can "
                  "still edit AP by AA:X / SA:X token or numeric id without it.")
            return 0
        want = args.filter.lower() if args.filter else None
        for mt, pname in AB.PRESET_NAMES.items():
            pool = [a for a in AB.pool_for_preset(mt) if a.abil_id != 0]
            if not pool:
                continue
            shown = [a for a in pool if not want or want in (a.name or "").lower() or want in a.token.lower()]
            if not shown:
                continue
            print(f"\n{pname} (preset {mt}):")
            for a in shown:
                print(f"  {a.token:<10} {a.ap_req:>4} AP  {a.name or '(unnamed)'}")
        print("\n  Edit with:  items-set-ap <save> <character> <name|AA:X|SA:X|id|all> <master|max|forget|N>")
        return 0
    from . import items as I
    from . import itemstats as S
    rows = [(i, n) for i, n in I.all_items() if n != "NoItem"]
    if args.filter:
        f = args.filter.lower()
        rows = [(i, n) for i, n in rows if f in n.lower()]
    print(f'{len(rows)} item(s). In an [[event]]/[[choice]] write  give_item = ["<name>", count]  '
          f"(or a numeric id).\n")
    live = S.available()
    for i, n in rows:
        s = S.summary(i) if live else None
        print(f"  {i:>3}  {n:<16}{'  ' + s if s else ''}")
    if not live:
        print("\n  (stat detail -- weapon power, armor defence, effects -- needs your FF9 install; "
              "set FF9_GAME_PATH or run from the game dir.)")
    return 0


def _print_model_detail(m) -> int:
    """One model + its animation gestures (the (group, token) join)."""
    from . import catalog as C
    formk = C.FORM_KIND.get(m.form[:1], "?")
    print(f"model {m.id}: {m.name}")
    print(f"  group {m.group} ({m.kind})  |  form {m.form} ({formk})  |  token {m.token}")
    if m.form[:1] == "W":                                        # a world-form model = an overworld actor
        who = C.world_character(m.id) or C.world_role(m.id)      # authoritative name if the engine names it
        print(f"  OVERWORLD actor{' -- ' + who if who else ''} -- reskin + .anim edits are DLL-free "
              f"(same as a field); see it on the world map. `model-gltf {m.name}` to edit.")
    ap = m.appearance
    if ap.story_evolved:
        others = [f for f in ap.forms if f != m.name]
        print(f"  story-evolved: {len(ap.forms)} field forms -- {', '.join(ap.forms)}")
        print(f"    the game loads a different form per story beat; editing THIS id leaves the others stock"
              + (f" (override each: {', '.join(others)})." if others else "."))
    if ap.scenario_gated:
        what = {"hair-swap": "the engine hides long_hair/short_hair by ScenarioCounter (name-keyed)",
                "texture-reassign": "the engine rebuilds this form's textures per story beat (name-keyed)",
                }.get(ap.gate_kind, ap.gate_kind)
        print(f"  scenario-gated look: {what}.")
        print("    an OVERRIDE (re-import at this id) preserves it; a MINT (new id) bypasses it "
              "(see `model-import`/`model-mint` for the fix).")
    acts = C.animation_actions(m.id)
    if not acts:
        print("  no animations found for this model's (group, token) "
              "-- often a numbered battle-only model.")
        return 0
    npc = C.npc_anims(m.id)
    if npc and m.field:                                          # the archetype payoff: ready to drop in
        slots = "  ".join(f"{k}={v}" for k, v in npc.items())
        print(f'  place as a field NPC:  [[npc]] model = "{m.name}"')
        print(f"    auto-resolved anims: {slots}")
    core = ("idle", "walk", "run", "turn_l", "turn_r")          # movement gestures first
    ordered = [(a, i) for a in core for (aa, i) in acts if aa == a]
    ordered += [(a, i) for a, i in acts if a not in core]
    print(f"\n  {len(acts)} animation(s). Use an id for an NPC anim slot or a cutscene `animation`:\n")
    for r in range(0, len(ordered), 2):
        print("  " + "".join(f"{a:<22}{i:<8}" for a, i in ordered[r:r + 2]).rstrip())
    return 0


def _cmd_models(args: argparse.Namespace) -> int:
    """Browse actor/field models; naming one exactly shows its animation gestures."""
    from . import catalog as C
    if args.pattern is not None:                                # exact id/name -> detail view
        m = C.model(args.pattern)
        if m is not None:
            return _print_model_detail(m)
    rows = C.models(args.pattern, group=args.group, field_only=args.field)
    if not rows:
        where = f" in group {args.group}" if args.group else ""
        print(f"no models match {args.pattern!r}{where}.", file=sys.stderr)
        return 0
    if len(rows) == 1:                                          # a unique match -> jump to detail
        return _print_model_detail(rows[0])
    print(f"{len(rows)} model(s). The id is what SetModel() / an [[npc]] `model` takes.\n")
    for m in rows:
        tag = f"{m.kind}/{m.form}"
        extra = f"   {len(C.animations_for_model(m.id))} anims" if args.anims else ""
        marks = (["gated"] if m.appearance.scenario_gated else []) + \
                (["evolved"] if m.appearance.story_evolved else [])
        ap = f"   ({'/'.join(marks)})" if marks else ""
        print(f"  {m.id:>4}  {m.name:<22} {tag:<16}{extra}{ap}".rstrip())
    print(f"\nName one to see its gestures + appearance:  ff9mapkit models {rows[0].name}")
    return 0


def _cmd_scenes(args: argparse.Namespace) -> int:
    """List FF9 battle-scene (encounter) ids -- what an [encounter] points SetRandomBattles at."""
    from . import catalog as C
    rows = C.battle_scenes(args.pattern)
    if not rows:
        print(f"no battle scenes match {args.pattern!r}.", file=sys.stderr)
        return 0
    print(f"{len(rows)} battle scene(s). The id goes in an [encounter] (e.g. scenes = [<id>, ...]).\n")
    for nm, sid in rows:
        print(f"  {sid:>4}  {nm}")
    return 0


def _cmd_sps(args: argparse.Namespace) -> int:
    """List / decode / preview a field's SPS particle effects (fire/smoke/magic). Install-gated (UnityPy)."""
    if getattr(args, "templates", False):
        from .sps import templates as T
        print("Tier-2 [[sps]] effect templates (use as: template = \"<name>\"):\n")
        for name, desc, field, sid in T.list_templates():
            print(f"  {name:<10} {desc:<34} (clones {field} #{sid})")
        return 0
    if not args.field:
        print("give a field token (or --templates). e.g. `ff9mapkit sps 303`", file=sys.stderr)
        return 2
    from .sps import catalog as SC
    rows = SC.list_field_sps(args.field)
    if not rows:
        print(f"no SPS effects for field {args.field!r} (needs the FF9 install + UnityPy, and a field that "
              "carries .sps effects). `ff9mapkit list-fields` lists field tokens.", file=sys.stderr)
        return 0
    if args.id is None and not args.png and not args.gif:
        print(f"{len(rows)} SPS effect(s) in {rows[0].folder}. Each <id> is a RunSPSCode effect:\n")
        for e in rows:
            print(f"  {e.sps_id:>5}  {e.sps_id}.sps")
        print(f"\nDecode one:  ff9mapkit sps {args.field} --id {rows[0].sps_id}"
              f"\nPreview:     ff9mapkit sps {args.field} --id {rows[0].sps_id} --png out.png")
        return 0
    target = args.id if args.id is not None else rows[0].sps_id
    entry = next((e for e in rows if e.sps_id == target), None)
    if entry is None:
        print(f"field {args.field} has no SPS effect {target} (have: {[e.sps_id for e in rows]})", file=sys.stderr)
        return 2
    sps = SC.load_sps(entry)
    print(f"SPS effect {target} in {entry.folder}:")
    for label, value in SC.effect_facts(sps):
        print(f"  {label:<16} {value}")
    if args.png or args.gif:
        tcb = SC.load_tcb(args.field)
        if tcb is None:
            print("  (no spt.tcb for this field -- cannot render a textured preview)", file=sys.stderr)
            return 2
        from .sps import render
        if args.png:
            render.save_png(render.render_strip(sps, tcb, scale=args.scale), args.png)
            print(f"  wrote {args.png} (a {sps.frame_count}-frame contact sheet)")
        if args.gif:
            render.save_gif(sps, tcb, args.gif, scale=args.scale)
            print(f"  wrote {args.gif} (~15 fps loop)")
    return 0


def _cmd_archetypes(args: argparse.Namespace) -> int:
    """List built-in NPC archetypes -- place a common NPC by one name."""
    from . import archetypes as A
    from . import catalog as C
    print('Built-in NPC archetypes -- use as  [[npc]] archetype = "<name>"  (animations auto-resolve):\n')
    for name in A.names():
        model = A.resolve(name)[0]
        if model is None:
            print(f"  {name:<12} (keeps the cloned player)")
        else:
            m = C.model(model)
            print(f"  {name:<12} {m.name if m else model}")
    print('\nAny other model:  [[npc]] model = "GEO_..."   (browse: ff9mapkit models)')
    print('Full reference (roles + where each appears in FF9):  '
          'https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/ARCHETYPES.md')
    return 0


def _cmd_catalog(args: argparse.Namespace) -> int:
    """Search every reference catalog by name -- the Info Hub 'grab anything'."""
    from . import catalog as C
    res = C.search(args.query)
    if not any(res.values()):
        print(f"nothing matches {args.query!r} in models / items / scenes / fields.")
        return 0
    lim = args.limit
    if res["models"]:
        print(f"models ({len(res['models'])}):")
        for m in res["models"][:lim]:
            print(f"  {m.id:>4}  {m.name:<22} {m.kind}")
        if len(res["models"]) > lim:
            print(f"  ... +{len(res['models']) - lim} more (ff9mapkit models {args.query})")
    if res["items"]:
        print(f"items ({len(res['items'])}):")
        for i, n in res["items"][:lim]:
            print(f"  {i:>4}  {n}")
        if len(res["items"]) > lim:
            print(f"  ... +{len(res['items']) - lim} more (ff9mapkit items -f {args.query})")
    if res["scenes"]:
        print(f"battle scenes ({len(res['scenes'])}):")
        for nm, sid in res["scenes"][:lim]:
            print(f"  {sid:>4}  {nm}")
        if len(res["scenes"]) > lim:
            print(f"  ... +{len(res['scenes']) - lim} more (ff9mapkit scenes {args.query})")
    if res["fields"]:
        print(f"fields ({len(res['fields'])}):")
        for fbg, fid, evt in res["fields"][:lim]:
            print(f"  {fid:>4}  {evt:<26} ({fbg})")
        if len(res["fields"]) > lim:
            print(f"  ... +{len(res['fields']) - lim} more (ff9mapkit list-fields {args.query})")
    return 0


def _cmd_edit(args: argparse.Namespace) -> int:
    """Launch the form-based field-logic editor (Tkinter)."""
    try:
        from .editor import app
    except Exception as e:                       # noqa: BLE001 - e.g. tkinter missing on a headless box
        print(f"could not start the editor UI (is tkinter installed?): {e}", file=sys.stderr)
        return 2
    app.main(args.field)
    return 0


def _not_yet(phase: str):
    def _run(args: argparse.Namespace) -> int:
        print(f"'{args._cmd}' is not implemented yet (coming in {phase}).", file=sys.stderr)
        return 3
    return _run


def build_parser() -> argparse.ArgumentParser:
    from . import modlist
    from .world import handles as handles_table
    from .world.args import PairArg as _PairArg         # a placement flag reads "X,Z" or "X Z" (world/args.py)
    p = argparse.ArgumentParser(
        prog="ff9mapkit",
        description="Dream World IX's command line: build, check and deploy Final Fantasy IX mods. Most people "
                    "start in the Workspace instead (Start menu: Dream World IX (Workspace), or "
                    "`ff9mapkit-workspace`). `ff9mapkit <command> --help` explains each command.")
    p.add_argument("--version", action="version", version=f"ff9mapkit {__version__}")
    p.add_argument("--game", default=None, help="path to the FF9 install (overrides $FF9_GAME_PATH and config)")
    p.add_argument("--mod-folder", default="FF9CustomMap", help="mod folder name inside the install")
    sub = p.add_subparsers(dest="_cmd", required=True)

    d = sub.add_parser("doctor", help="show resolved paths and sanity-check the install")
    d.set_defaults(func=_cmd_doctor)

    co = sub.add_parser("coop", help="two-player co-op ghost sync: set up + run a session in one command "
                                     "(needs the Dream World IX custom engine, s36)")
    co.add_argument("action", choices=["host", "join", "show", "off", "bridge"],
                    help="host = start a session (prints/copies your code) | join = join a friend's | "
                         "show = print the current co-op config | "
                         "off = disable co-op in Memoria.ini | bridge = run just the ws->wss bridge")
    co.add_argument("code", nargs="?", default=None,
                    help="the session code (join: REQUIRED, the host's ff9-XXXXXXXX; host: optional override)")
    co.add_argument("--port", type=int, default=49201, help="local bridge port (default 49201)")
    co.add_argument("--relay", default=None, help="relay URL override, ws:// or wss:// (default: built in)")
    co.add_argument("--lan", nargs="?", const="", default=None, metavar="HOST_IP",
                    help="direct-LAN mode instead of the relay (no bridge): host uses bare --lan, "
                         "join needs the host's IP, e.g. --lan 192.168.1.50")
    co.add_argument("--field", type=int, default=None,
                    help="restrict co-op to ONE field id (default: everywhere -- any screen both players share)")
    co.add_argument("--guest-slots", default=None, metavar="SLOTS",
                    help="battle co-op: which of YOUR party slots the other player commands -- "
                         "party positions 1-4 as the menu shows them ('2', '2,3', 'all', 'none'). "
                         "Only written when given; needs the s37 engine")
    co.add_argument("--guest-wait", type=int, default=None, metavar="SECONDS",
                    help="cap how long a guest's battle turn may freeze the ATB gauges "
                         "(seconds; 0 = no cap; engine default 30). Only written when given")
    co.add_argument("--ghost-as", default=None, metavar="WHO",
                    help="visitor mode -- HOST: what your guest appears as on BOTH screens (an s140+ "
                         "guest wears it itself unless its [Netsync] SelfDress=0): 'auto' (the party "
                         "member they command in battle), a playable name (vivi, dagger, ..., cinna, "
                         "marcus, blank, beatrix), moogle, or 'off' (their own model); GUEST: dresses "
                         "only your view of the host (the 8 mains) -- normally 'off': an s140+ guest "
                         "already wears the host's pick, so the same pick on both machines shows the "
                         "guest two of that character. Only written when given")
    co.add_argument("--follow-host", choices=["on", "off"], default=None,
                    help="guest side: 'on' auto-warps your game to whatever field the host is on, "
                         "pauses your own random encounters while paired, and boots the host's "
                         "battles live on your screen (render-only). On the early world maps "
                         "(9002, 9010, 9011) you walk your own copy on foot beside the host, while "
                         "places, vehicles and the full map's travel stay theirs: you rejoin them "
                         "at their next stop; elsewhere on the world map you wait for it as before. "
                         "Only written when given")
    co.add_argument("--no-bridge", action="store_true", help="write the config but don't run the bridge")
    co.add_argument("--no-room", action="store_true", help="skip the co-op room check/build")
    co.add_argument("--rebuild-room", action="store_true", help="rebuild the FF9Coop room even if a room "
                                                                "is already registered")
    co.add_argument("--new-code", action="store_true", help="host: mint a fresh session code instead of "
                                                            "reusing the saved one")
    co.add_argument("--insecure", action="store_true", help="skip TLS certificate verification (self-signed relays)")
    # bridge hang sentinel (battle co-op R3 T1) -- mirrors netsync_bridge.add_hang_arguments, inline so
    # building the CLI parser never imports the bridge (ssl et al.)
    co.add_argument("--hang-dump", action="store_true",
                    help="bridge: if the game stops sending for --hang-after seconds (a hung/suspended FF9), "
                         "write ONE full minidump of FF9.exe (1-3 GB) + copies of its logs to "
                         "%%LOCALAPPDATA%%\\ff9mapkit\\hangdumps. Default OFF (or set FF9_HANG_DUMP=1)")
    co.add_argument("--hang-dump-dir", default=None, metavar="DIR",
                    help="bridge: write hang dumps here instead (implies --hang-dump)")
    co.add_argument("--hang-after", type=float, default=None, metavar="SECONDS",
                    help="bridge: game-hop silence that counts as a hang (default 10)")
    co.add_argument("--bridge-log", default=None, metavar="FILE",
                    help="bridge: tee its timestamped log here (default: a new "
                         "%%LOCALAPPDATA%%\\ff9mapkit\\bridge-logs\\bridge-<time>.log per run)")
    co.set_defaults(func=_cmd_coop)

    ds = sub.add_parser("disasm", help="disassemble a .eb field script")
    ds.add_argument("file", help="path to a .eb / .eb.bytes file")
    ds.add_argument("-e", "--entry", type=int, default=None, help="only this entry index")
    ds.add_argument("-a", "--all", action="store_true", help="also list empty entry slots")
    ds.set_defaults(func=_cmd_disasm)

    esr = sub.add_parser("eb-src", help="decompile a field .eb to re-assemblable .ebs source "
                                        "(byte-exact round trip, self-verified)")
    esr.add_argument("target", nargs="?", help="a field id/name (extracted from the install) or a "
                                               ".eb/.eb.bytes path. A file in Memoria's version-3 "
                                               "container (a Hades Workshop 0.52+ export, whole or "
                                               "append) is read too, as '.container 3 mode=M'")
    esr.add_argument("--lang", default="us", help="language when extracting by field id/name "
                                                  "(us uk jp fr gr it es; default us). Bytecode "
                                                  "DIFFERS across languages for 71%% of fields")
    esr.add_argument("-o", "--out", help="write the .ebs here (default: stdout)")
    esr.add_argument("--plain", action="store_true",
                     help="omit the explanatory '# ...' comments (warp/model/item/scene names, "
                          "story-flag bands, routine roles, dialogue previews). Comments are "
                          "presentation only -- eb-asm strips them either way")
    esr.add_argument("--verify-all", action="store_true",
                     help="round-trip EVERY field event binary in the install (all 7 languages) "
                          "and report N/M byte-exact; exit 1 on any failure")
    esr.set_defaults(func=_cmd_eb_src)

    sse = sub.add_parser("story-seed", help="emit a [startup] block seeding ONLY the story bits "
                                            "a field READS, resolved at a target beat (rung 1 "
                                            "of the narrative-state arc)")
    sse.add_argument("target", nargs="?", default="",
                     help="a numeric field id (extracted from the install) or a .eb path")
    sse.add_argument("--beats", action="store_true",
                     help="just LIST the ScenarioCounter values this field stages (pick one "
                          "of these as --beat; a value between gates hits no scene)")
    sse.add_argument("--beat",
                     help="ScenarioCounter value, or a milestone name (flags.resolve_scenario)")
    sse.add_argument("--chain", help="a chain/campaign DIRECTORY (from import-chain): seed "
                                     "EVERY member's field.toml at --beat (each member "
                                     "resolved against its own donor's read set)")
    sse.add_argument("--hub", help="with --chain + --beat: derive ONE [[journey]] row carrying "
                                   "the chain's whole seed, install it in this journeys.toml "
                                   "(gen-hub's input), and STRIP the members to pure verbatim "
                                   "forks -- the story PICK stamps the beat hub-side, so "
                                   "progression in the story is never re-stamped at a door")
    sse.add_argument("--entry", type=int,
                     help="with --hub: the story's warp destination (a member field id, "
                          "e.g. the zone's entrance member)")
    sse.add_argument("--entrance", type=int,
                     help="with --hub: the arrival entrance the pick writes before its warp (the "
                          "member's player setup dispatches on it; e.g. 6 = Dali's inn lobby door "
                          "from the wake room)")
    sse.add_argument("--after-advance", action="store_true",
                     help="with --hub: the entry lies AFTER the beat's own advance (the SC := beat "
                          "store ran and handed control back): the row also carries what the "
                          "advance and the exit into the entry leave -- its latches and its "
                          "removes. Needs --entrance; refused unless the entry is behind one exit "
                          "gateway of the advance room (the room itself hands back in place). "
                          "VERIFIED ONLY: accepted only for a hand-over proven in the game (the "
                          "list is storyseed.PROVEN_HANDOVERS, and a refusal prints it); every "
                          "other one is refused, with no override")
    sse.add_argument("--pre-phase-control", action="store_true",
                     help="with --hub --entrance: build the PRE-phase row even though the entrance "
                          "is the advance room's exit (a deliberate calibration control; refused "
                          "otherwise)")
    sse.add_argument("--name", help="with --hub: the story's menu label (default: the nearest "
                                    "milestone and SC, plus the phase or entrance when given)")
    sse.add_argument("--census", help="path to dominance_census.json (default: found by walking "
                                      "up from cwd; build it in a source checkout with "
                                      "research/dominance_census.py)")
    sse.set_defaults(func=_cmd_story_seed)

    stc = sub.add_parser("story-trace", help="read collected story-write traces (the s88 engine's "
                                             "story.jsonl): join every script write to its instruction, "
                                             "or diff N stock runs against N fork runs")
    stc.add_argument("runs", nargs="+", metavar="RUN",
                     help="the stock side's story.jsonl files (or harness run dirs holding one); alone, "
                          "each write is listed with the instruction it joined to. A file holding several "
                          "traced runs (one per `storytrace 1`) counts each as a run; RUN#N picks the N-th")
    stc.add_argument("--fork", nargs="+", action="extend", metavar="RUN",
                     help="the fork side's runs: report STOCK ONLY / FORK ONLY / UNSTABLE / RESIDUE / "
                          "CENSUS GAPS / JOIN FAILURES over the set of (donor, entry, tag, offset, "
                          "variable, value)")
    _add_story_trace_sources(stc)
    stc.add_argument("--writers", action="store_true",
                     help="list every donor that wrote each stock value (Global.Bit[2102] := 1 <- "
                          "{450}); with --member the values no member's donor writes lead the list, marked. "
                          "Without --writers, --member still lists the writers of the values the members missed")
    stc.add_argument("--strict", action="store_true",
                     help="exit 1 on any JOIN FAILURE, any INCOMPLETE run (no `off`: the tracer faulted "
                          "or the file was cut), or (with --fork) a non-empty STOCK ONLY, a "
                          "NEIGHBOUR-BYTE CLOBBER, or (with --member) a seam crossing or a member whose "
                          "rows name another donor than the set's (a missing ForkDonorPatch row)")
    stc.add_argument("-o", "--out", help="write the report here (default: stdout)")
    stc.set_defaults(func=_cmd_story_trace)

    eas = sub.add_parser("eb-asm", help="assemble .ebs source back into a complete .eb")
    eas.add_argument("src", help="path to a .ebs source file")
    eas.add_argument("-o", "--out", help="output .eb path (default: the source path with .eb)")
    eas.add_argument("--against", metavar="DONOR.EB",
                     help="EDIT-THROUGH-SOURCE: splice ONLY the functions whose source differs into "
                          "this donor .eb's own bytes, leaving every other byte verbatim (minimal "
                          "diff; an edit to one function cannot perturb another region). Refuses any "
                          "STRUCTURAL difference from the donor -- assemble the whole file for those")
    eas.add_argument("--verify-against", metavar="EB",
                     help="also byte-compare the result against this reference .eb (exit 1 on mismatch)")
    eas.set_defaults(func=_cmd_eb_asm)

    cm = sub.add_parser("camera", help="inspect / regenerate a .bgx camera")
    cm.add_argument("bgx", help="path to a .bgx scene")
    cm.add_argument("--regen", metavar="OUT.bgx", help="rewrite with a re-synthesized camera (round-trip check)")
    cm.set_defaults(func=_cmd_camera)

    wm = sub.add_parser("walkmesh", help="convert/repair/verify a walkmesh")
    wm.add_argument("action", choices=["obj", "fix", "verify"],
                    help="obj: .obj->.bgi ; fix: rebuild neighbor links ; verify: run the checks")
    wm.add_argument("input", help="input .obj (obj), .bgi (fix), or .bgi/.field.toml (verify)")
    wm.add_argument("output", nargs="?", help="output path (.bgi); for fix defaults to input")
    wm.set_defaults(func=_cmd_walkmesh)

    gd = sub.add_parser("guide", help="emit a paint guide/template for a flat floor")
    gd.add_argument("--from-bgx", help="use an existing camera .bgx (e.g. the Blender export) "
                                       "instead of --pitch/--distance/--fov")
    gd.add_argument("--pitch", type=float, default=48.0, help="downward pitch in degrees (if not --from-bgx)")
    gd.add_argument("--distance", type=float, default=4500, help="camera distance from origin")
    gd.add_argument("--fov", type=float, default=42.2, help="horizontal FOV in degrees")
    gd.add_argument("--back", type=float, default=205, help="canvas Y of the floor back edge")
    gd.add_argument("--front", type=float, default=432, help="canvas Y of the floor front edge")
    gd.add_argument("--png", help="write a PNG here (checkerboard guide, or template with --template)")
    gd.add_argument("--template", action="store_true",
                    help="write a TRANSPARENT trace-over paint template (paint your room under it)")
    gd.add_argument("--template-layers", action="store_true",
                    help="with --template: write SEPARATE per-layer PNGs (grid / outline / height) + a "
                         "<name>.manifest.json instead of one combined PNG, so you can toggle each "
                         "guide in your paint app")
    gd.set_defaults(func=_cmd_guide)

    bd = sub.add_parser("build", help="compile field.toml project(s) into a Memoria mod")
    bd.add_argument("field", nargs="+", help="one or more field.toml files")
    bd.add_argument("--out", default="dist", help="output mod folder (default: ./dist)")
    bd.add_argument("--mod-name", default="FF9CustomMap", help="mod name / InstallationPath")
    bd.add_argument("--author", default="", help="mod author")
    bd.add_argument("--description", default="", help="mod description")
    bd.add_argument("--preserve-existing", action="store_true",
                    help="keep registrations already in --out that this build does not emit -- for "
                         "INSTALLING into a shipping mod folder that holds other fields (without it, a "
                         "build that would unregister them refuses)")
    bd.add_argument("--reflow-flags", action="store_true", dest="reflow_flags",
                    help="accept a build that MOVES an existing member's story-flag window "
                         "vs this folder's last build (refused by default -- those bits are save-persistent)")
    bd.set_defaults(func=_cmd_build)

    bh = sub.add_parser("behavior", help="the [behavior] tree surface: dry-compile + report, lint with "
                                         "route sweeps, or view the generated bytecode")
    bh.add_argument("action", choices=["compile", "lint", "view"],
                    help="compile = report (blackboard/actions/public flags); lint = static checks + "
                         "walkability sweeps of referenced route markers; view = compile + disassemble "
                         "every generated body")
    bh.add_argument("field", help="path to the field.toml")
    bh.set_defaults(func=_cmd_behavior)

    mo = sub.add_parser("motion", help="the [[prop]] motion surface: check a field's moving props and print "
                                       "the build's exact per-mover report (path, bounds, max step, ticks 0-3) "
                                       "-- pure, no build; --csv writes the predicted pose tick by tick")
    mo.add_argument("field", help="path to the field.toml")
    mo.add_argument("--csv", metavar="OUT", default=None,
                    help="write prop,label,tick,x,height,z,face rows: the exact pose each tick writes (tick 0 = "
                         "the field's first frame; prop = the [[prop]] index; height absolute, up-positive; "
                         "face blank when the prop does not turn)")
    mo.add_argument("--ticks", type=int, default=None, metavar="N",
                    help="with --csv: N ticks for every mover (default: one full cycle each -- the lcm of its "
                         "periods -- capped at the longest legal period, 8192 ticks, with a note)")
    mo.set_defaults(func=_cmd_motion)

    ln = sub.add_parser("lint", help="check a field.toml without building -- one pass over every offline "
                        "validator (schema, unknown/typo'd keys the build would silently ignore, story/flag "
                        "logic, reserved flag bands, walkmesh geometry + content placement, layer art, "
                        "camera pitch)")
    ln.add_argument("field", help="path to a .field.toml")
    ln.set_defaults(func=_cmd_lint)

    pt = sub.add_parser("paint-template", help="project a field.toml's floor + content onto per-layer "
                        "trace-over PNGs + a legend (camera-aware; covers every content type)")
    pt.add_argument("field", help="path to a .field.toml")
    pt.add_argument("--out", default=None, help="output dir (default: the field.toml's dir)")
    pt.add_argument("--basename", default="paint_template", help="output filename stem (default paint_template)")
    pt.set_defaults(func=_cmd_paint_template)

    nw = sub.add_parser("new", help="scaffold a new field project directory")
    nw.add_argument("name", help="field name (e.g. MY_ROOM)")
    nw.add_argument("--dest", default=".", help="where to create the project dir")
    nw.add_argument("--id", type=int, default=None, help="custom field id (default: suggested)")
    nw.add_argument("--area", type=int, default=11, help="area id (10-99)")
    nw.add_argument("--pitch", type=float, default=48.0, help="camera pitch for the template")
    nw.set_defaults(func=_cmd_new)

    pk = sub.add_parser("pack", help="zip a built mod for distribution")
    pk.add_argument("mod_root", help="path to a built mod folder")
    pk.add_argument("--out", default=None, help="output .zip (default: <modname>.zip)")
    pk.add_argument("--name", default=None,
                    help="the mod-folder name INSIDE the zip (what Memoria.ini FolderNames will call it; "
                         "default = the folder's own name — use this when packing a staged dist/)")
    pk.add_argument("--moguri", choices=("both", "with", "without"), default=None,
                    help="who the zip is for. A forked room's background is stored one way for games with Moguri "
                         "Mod and another for games without, and looks scrambled in the wrong one. both = write two "
                         "zips, one for each; with / without = convert the rooms for one kind of player. Default: "
                         "the rooms as they were built")
    pk.add_argument("--reflow-flags", action="store_true", dest="reflow_flags",
                    help="pack although rooms or stories have other numbers than in the last zip of this mod, so that saves "
                         "made with it don't fit (refused by default). The last zip = the newest one in the folder of --out")
    pk.set_defaults(func=_cmd_pack)

    gh = sub.add_parser("gen-hub", help="generate a World-Hub field.toml from a journeys.toml registry "
                        "(a story selector: pick a story -> warp into it) (P6)")
    gh.add_argument("journeys", help="path to a journeys.toml ([hub] + [[journey]] rows)")
    gh.add_argument("--out", default=None,
                    help="output field.toml (default: hub.field.toml beside the journeys.toml)")
    gh.add_argument("--extract-camera", dest="extract_camera", action="store_true",
                    help="pull the borrowed room's camera ([hub] borrow_field) into the workspace cache and "
                         "wire the emitted toml to it (needs the install + UnityPy)")
    gh.add_argument("--force", action="store_true", help="re-extract the camera even if already cached")
    gh.set_defaults(func=_cmd_gen_hub)

    lj = sub.add_parser("lint-journey", help="check a journeys.toml and all its campaigns without building: ids and "
                        "flags that two of them share, doors, entries, and what the build would refuse in each room")
    lj.add_argument("journeys", help="path to a journeys.toml ([hub] + [[journey]] rows, bare or multi-campaign)")
    lj.add_argument("--graph", action="store_true",
                    help="also print the resolved namespace (entry ids, campaign id bands, flag windows, links)")
    lj.set_defaults(func=_cmd_lint_journey)

    aj = sub.add_parser("assemble-journey", help="assemble a multi-campaign journeys.toml: lint + emit the "
                        "World-Hub field.toml (resolves BOTH bare and multi-campaign stories)")
    aj.add_argument("journeys", help="path to a journeys.toml ([hub] + [[journey]] rows)")
    aj.add_argument("--out", default=None,
                    help="output hub field.toml (default: hub.field.toml beside the journeys.toml)")
    aj.add_argument("--graph", action="store_true", help="print the resolved namespace before emitting")
    aj.add_argument("--dry-run", dest="dry_run", action="store_true",
                    help="lint + print the resolved plan, but DON'T write the hub field.toml")
    aj.add_argument("--extract-camera", dest="extract_camera", action="store_true",
                    help="pull the hub's [hub] borrow_field camera into the workspace cache + wire the emitted "
                         "[camera] borrow to it (needs the install + UnityPy)")
    aj.add_argument("--force", action="store_true", help="re-extract the camera even if already cached")
    aj.set_defaults(func=_cmd_assemble_journey)

    nh = sub.add_parser("new-hub", help="make a hub for your stories: a journeys.toml, and the room they start from and "
                        "lead back to")
    nh.add_argument("dir", help="the folder that holds the folders of your campaigns")
    nh.add_argument("--name", required=True, help="the hub's name, one of your own: its room and its mod folder are called "
                    "that, so two hubs of one name can't be in one game")
    nh.add_argument("--story", nargs="+", action="append", default=[], metavar="FOLDER",
                    help="a story: the folder of its campaign, or of several, the one it starts in first. Repeat it for each "
                         "story")
    nh.add_argument("--id", type=int, default=None, help="the hub's field id (default: the one its name gives, or the next "
                    "that nothing here uses)")
    nh.add_argument("--borrow-bg", default=None, dest="borrow_bg", metavar="PICTURE",
                    help="the room of the game that it looks like, from list-fields (default: Mognet Central)")
    nh.set_defaults(func=_cmd_new_hub)

    cj = sub.add_parser("convert-journey", help="make the hub a home: move how each story starts from the journeys.toml "
                        "into its campaign ([journey]), and the generated hub into a room of yours. Shows what it would "
                        "do; --apply does it")
    cj.add_argument("journeys", help="path to a journeys.toml whose rows have an `entry`")
    cj.add_argument("--apply", action="store_true", help="change the files (the old ones are kept beside them)")
    cj.add_argument("--diff", action="store_true", help="also show every line that changes")
    cj.add_argument("--room", default=None, metavar="FOLDER",
                    help="where the hub's room goes, from the journeys.toml (default: a folder named like the hub)")
    cj.add_argument("--keep-hub", dest="keep_hub", action="store_true", help="leave the [hub] table as it is")
    cj.add_argument("--keep-rows", dest="keep_rows", action="store_true", help="leave the [[journey]] rows as they are")
    cj.add_argument("--more-rooms", dest="more_rooms", action="store_true",
                    help="only this: make a campaign of the hub's one room, so that the hub can have more, such as a town")
    cj.set_defaults(func=_cmd_convert_journey)

    wn = sub.add_parser("write-numbers", help="write the numbers that saves know a hub, a campaign or a room by into its "
                        "files, so that rooms and stories can be moved, added and taken out. Shows what it would do; "
                        "--apply does it")
    wn.add_argument("path", help="a journeys.toml, a campaign.toml (one that a hub lists is written with the whole hub), or "
                                 "the field.toml of a room in no campaign")
    wn.add_argument("--apply", action="store_true", help="change the files")
    wn.add_argument("--diff", action="store_true", help="also show every line that changes")
    which = wn.add_mutually_exclusive_group()
    which.add_argument("--from", dest="source", default=None, metavar="WHERE",
                       help="write down the numbers that another copy of the mod has, where rows were moved since saves were made "
                            "with it. WHERE = game (what is in the game now), or a mod folder or a zip that the kit made")
    which.add_argument("--new-flags", dest="new_flags", action="store_true",
                       help="give a campaign other story flags wherever something near it has the same ones, as when two that "
                            "were made apart are to share a hub. Saves made in it don't fit any more")
    wn.set_defaults(func=_cmd_write_numbers)

    ra = sub.add_parser("reference-arcs", help="FF9 reference-arc scaffold: list the curated arc->seed table, "
                        "print the fork playbook, or emit a hub with the arcs as one story (the north-star harness)")
    ra.add_argument("--table", default=None,
                    help="a custom reference-arc table (default: the packaged FF9 disc-1 spine)")
    ra.add_argument("--emit", default=None, metavar="DIR",
                    help="WRITE a hub into DIR: a journeys.toml with the arcs as one story + the fork playbook, and "
                         "the hub's room")
    ra.add_argument("--playbook", action="store_true", help="print ONLY the import-chain fork commands")
    ra.add_argument("--reconcile", default=None, metavar="JOURNEYS_TOML",
                    help="for a file that kit 1.0.0b24 or an older one emitted: fill its ENTRY placeholder from the "
                         "campaigns forked beside it + clear the obsolete link templates (cross-campaign warps "
                         "auto-wire at deploy). Writes in place. Ignores --table. A newer file has nothing to fill")
    ra.add_argument("--regen", action="store_true",
                    help="REGENERATE the region PICKER's catalog (every forkable zone -> its entry seed) from the "
                         "game's real field->zone data, into the shipped data/region_catalog.toml")
    ra.add_argument("--out", default=None, help="with --regen: write the catalog here (default: the shipped data file)")
    ra.add_argument("--pattern", default=None,
                    help="with --regen: only zones whose token/area matches (e.g. 'dali', 'alex')")
    ra.add_argument("--no-split-visits", action="store_true", dest="no_split_visits",
                    help="with --regen: one region per WHOLE zone (the old behavior) instead of one per "
                         "story-state visit -- a region then forks every revisit screen (--whole-zone)")
    ra.add_argument("--gap", type=int, default=None,
                    help="with --regen: the field-id gap that separates story-state visits (default 120; "
                         "smaller = split more finely, larger = merge nearby visits)")
    ra.add_argument("--force", action="store_true",
                    help="with --emit, write an existing journeys.toml anew (the hub's room stays as it is)")
    ra.add_argument("--hub-name", default="FF9 Disc 1", dest="hub_name", help="hub field display name (--emit)")
    ra.add_argument("--hub-id", type=int, default=None, dest="hub_id",
                    help="hub field id, >=4000 (--emit; default: the one its name gives)")
    ra.add_argument("--borrow-bg", default=None, dest="borrow_bg",
                    help="hub art borrow field (--emit; default: Mognet Central, the moogles' own place)")
    ra.add_argument("--id-base", type=int, default=6000, dest="id_base",
                    help="first arc's campaign id base; arc i gets id_base + i*200 (default 6000)")
    ra.set_defaults(func=_cmd_reference_arcs)

    ef = sub.add_parser("extract-field", help="cache a real field's camera+walkmesh in the gitignored "
                        "workspace cache (reused by BG-borrow tomls / gen-hub --extract-camera)")
    ef.add_argument("ids", nargs="+", help="real field id(s) to cache (e.g. 950)")
    ef.add_argument("--force", action="store_true", help="re-extract even if already cached")
    ef.set_defaults(func=_cmd_extract_field)

    ea = sub.add_parser("export-art", help="assemble a field's per-overlay background PNGs OFFLINE -- our own "
                        "[Export] Field=1 (no in-game hang); needs UnityPy")
    ea.add_argument("target", nargs="?", default=None,
                    help="a field (FBG / mapid / unique substring), OR a campaign.toml (export every member's "
                         "donor field). Omit with --all.")
    ea.add_argument("--all", action="store_true",
                    help="export EVERY real field (the full drop-in for the in-game startup dump)")
    ea.add_argument("--pattern", default=None,
                    help="with --all: only fields whose FBG folder contains this substring (e.g. a zone: dali, iccv)")
    ea.add_argument("--composite", action="store_true",
                    help="write ONE composited background PNG per field (clean opaque art, no walkmesh "
                         "footprint) into a FLAT folder -- a browsable whole-game gallery to scroll through "
                         "while planning stories, instead of the raw per-overlay layers")
    ea.add_argument("--out", default=None,
                    help="output root (default: <install>/StreamingAssets/FieldMaps, the engine's own "
                         "location -- a true drop-in). Raw: each field -> <out>/<FBG>/Overlay{i}.png; "
                         "--composite: each field -> <out>/<FBG>.png. For a gallery use --out reference/all-fields-export.")
    ea.add_argument("--no-atlas", action="store_true", help="(raw mode) don't also dump the source atlas.png")
    ea.set_defaults(func=_cmd_export_art)

    rp = sub.add_parser("repaint-native", help="repaint a native fork's background: unpack its tile-packed "
                        "atlas into spatial layers, then --pack the edited layers back (seamless HD, no game)")
    rp.add_argument("project", help="a native fork project dir (has scene.bgs.bytes + atlas.png + a *.field.toml)")
    rp.add_argument("--pack", action="store_true",
                    help="blit the (edited) repaint/Overlay*.png layers BACK into atlas.png (else: unpack them)")
    rp.add_argument("--out", default=None,
                    help="(unpack) where to write the spatial layers + manifest (default: <project>/repaint/)")
    rp.add_argument("--from", dest="from_dir", default=None,
                    help="(--pack) the repaint dir holding the edited layers (default: <project>/repaint/)")
    rp.add_argument("--no-backup", action="store_true", help="(--pack) don't back up the current atlas.png first")
    rp.set_defaults(func=_cmd_repaint_native)

    iaa = sub.add_parser("import-all", help="bulk-import a foldered, Blender-ready archive of fields -- whole "
                         "game / a zone / a campaign (lightweight by default; needs UnityPy)")
    iaa.add_argument("target", nargs="?", default=None,
                     help="a campaign.toml (fold its members under <out>/<CAMPAIGN>/<MEMBER>/). Omit and use "
                          "--all / --pattern for the whole game.")
    iaa.add_argument("--all", action="store_true", help="import every real field")
    iaa.add_argument("--pattern", default=None,
                     help="only fields whose FBG folder contains this substring (a zone, e.g. iccv / dali / trno)")
    iaa.add_argument("--out", required=True,
                     help="archive root. Whole game -> <out>/<ZONE>/<FBG>/; campaign -> <out>/<CAMPAIGN>/<MEMBER>/. "
                          "Use a GITIGNORED path -- this is SE-derived art (e.g. reference/all-fields-import).")
    iaa.add_argument("--editable", action="store_true",
                     help="full editable custom scene per field (repaintable per-depth layers, reshapeable) "
                          "instead of the lightweight model-against project -- bigger + slower, for art-modding "
                          "a whole set at once. Default = lightweight; promote single fields with `import --editable`.")
    iaa.set_defaults(func=_cmd_import_all)

    im = sub.add_parser("import", help="fork a REAL FF9 field into an editable field.toml (needs UnityPy)")
    im.add_argument("field", help="field name: full FBG, bare mapid, or a unique substring (e.g. grgr_map420)")
    im.add_argument("--out", default=".", help="project dir to write into (default: .)")
    im.add_argument("--name", default=None, help="custom field/script id (default: <MAPID-first-token>_FORK/_EDIT)")
    im.add_argument("--id", type=int, default=None,
                    help="custom field id (default: the next id from 4100 that no mod folder in your install "
                         "registers -- never 4003, the Workspace's shared test slot)")
    im.add_argument("--editable", action="store_true",
                    help="fork as a full editable CUSTOM SCENE (re-exported walkmesh + the real art split "
                         "into one repaintable layer per depth, occlusion preserved) instead of BG-borrow; "
                         "art is assembled OFFLINE from the atlas now -- no in-game [Export] step needed")
    im.add_argument("--native", action="store_true",
                    help="fork as a NATIVE custom scene: ship the real atlas.png + .bgs (per-tile depth) + "
                         "custom walkmesh, NO .bgx -- renders via the engine's seamless native path (no tile "
                         "seams, faithful occlusion), exactly how Moguri ships. Also forks area<10 fields that "
                         "BG-borrow can't. Needs no in-game export.")
    im.add_argument("--verbatim", action="store_true",
                    help="MOST FAITHFUL: fork over a native scene AND ship the field's REAL event script WHOLE "
                         "(entry-0 + every object + every gateway, layout intact) instead of re-synthesizing -- "
                         "the field runs its own logic (story gating, rotating cast, real doors). Implies "
                         "--native; pair with a [startup] block to boot a chosen beat. (docs/FORK_FIDELITY.md)")
    im.add_argument("--swap-player", metavar="WHO", default=None,
                    help="SWAP who you WALK as to a playable (zidane/vivi/steiner/garnet/freya/quina/eiko/"
                         "amarant; aliases dagger, salamander) OR ANY model -- a GEO name or numeric id (a "
                         "moogle 199, GEO_NPC_F0_BMG, ...; `ff9mapkit models`). Patches the player entry's "
                         "SetModel + movement anims to that rig. Implies --verbatim (needs the donor player "
                         "entry); party/menu state is unchanged. CLEAN on free-roam fields; on a cutscene-heavy "
                         "field the player's scripted GESTURES glitch (warned) -- only movement clips are swapped.")
    im.add_argument("--neutralize-gestures", action="store_true",
                    help="with --swap-player: rewrite the player's scripted cutscene GESTURES to the new rig's "
                         "idle so it STANDS cleanly instead of glitching (the character won't emote -- for story "
                         "fidelity use a verbatim fork at the right beat instead). Requires --swap-player.")
    im.add_argument("--atlas", action="store_true", help="also extract the raw atlas.png (BG-borrow mode only)")
    im.add_argument("--dialogue", action="store_true",
                    help="also append the real field's NPC dialogue as editable [[npc]] stubs (commented) "
                         "for re-authoring -- the words become kit-authored content, not a faithful graft")
    im.add_argument("--graft-player-funcs", action="store_true",
                    help="also carry the donor PLAYER functions a carried object interacts with, onto the fork "
                         "player, so the interactions FIRE (a chest/cask turns to face you on examine, boxes "
                         "gesture) -- the objects carry their interactive funcs WHOLE instead of init_only. "
                         "Clean gesture funcs only; text/exotic/non-Zidane interactions stay dropped. (docs/PLAYER_GRAFT.md)")
    im.add_argument("--carry-text", action="store_true",
                    help="FAITHFULLY carry the donor field's referenced dialogue text (per language, VERBATIM) "
                         "and remap the grafted windows to it, so a carried NPC's talk + grafted text "
                         "interactions show the REAL words (vs --dialogue's editable stubs you re-author). "
                         "Implies --graft-player-funcs; the words are SE-derived (gitignored sidecar). (docs/TEXT_CARRY.md)")
    im.add_argument("--save-moogle", action="store_true",
                    help="carry the donor field's SAVE POINT (the hidden save Moogle + its book/feather/tent + "
                         "pose surgery) VERBATIM as a faithful FF9 save point -- the Moogle pops out of its barrel "
                         "+ the full save flourish, exactly as the original. Implies --graft-player-funcs; emits a "
                         "[[save_moogle]] block. Only fires on a field that actually has one. (docs/SAVEPOINT.md)")
    im.add_argument("--close-exits", action="store_true",
                    help="write every imported exit CLOSED (blocked = true): walking into one turns the player "
                         "back instead of warping into the live game. Re-open the ones you want by deleting the "
                         "line (or unticking Closed in the Workspace). Not with --verbatim.")
    im.set_defaults(func=_cmd_import)

    ic = sub.add_parser("import-chain",
                        help="walk a connected region of REAL fields from a seed (read-only door graph; P1)")
    ic.add_argument("seed", help="seed field id (e.g. 300) OR an FBG substring (e.g. iccv = seed every Ice "
                                 "Cavern screen). COMMA-SEPARATED for several (e.g. 50,100 or tshp,alxt) -> "
                                 "with --whole-zone forks multiple zones as ONE campaign (cross-zone warps "
                                 "auto-retarget in-fork); the first token stays the entry.")
    ic.add_argument("--zones", default=None,
                    help="comma-separated zone tokens to span (e.g. iccv,vgdl); default = stay in the seed's zone")
    ic.add_argument("--max-hops", type=int, default=20, dest="max_hops",
                    help="BFS depth cap (default 20; within --zones, --max-fields is the real bound)")
    ic.add_argument("--max-fields", type=int, default=25, dest="max_fields",
                    help="hard field cap; aborts LOUDLY if exceeded (default 25)")
    ic.add_argument("--stop-at", default=None, dest="stop_at", help="comma-separated field ids to not cross")
    ic.add_argument("--follow-scripted", action="store_true", dest="follow_scripted",
                    help="also follow scripted/teleport warps (default: list them as seams, don't recurse)")
    ic.add_argument("--cross-zones", action="store_true", dest="cross_zones",
                    help="don't stop at zone boundaries (follow into any zone, bounded by --max-hops/--max-fields)")
    ic.add_argument("--whole-zone", action="store_true", dest="whole_zone",
                    help="fork EVERY forkable field in the seed's zone(s), not just those door-reachable from the "
                         "seed -- captures cutscene-only / non-door-connected screens the walk misses (the seed "
                         "stays the entry). Raises --max-fields to fit the zone. Same as seeding an FBG substring.")
    ic.add_argument("--ids", default=None, dest="ids",
                    help="fork EXACTLY this set of field ids (a compact range string, e.g. 100-117 or "
                         "100-117,150-167) instead of a whole zone -- scopes the fork to ONE story-state cluster "
                         "(e.g. Alexandria's disc-1 opening, not all 48 revisit screens). The seed stays the "
                         "entry; raises --max-fields to fit. Mutually exclusive with --whole-zone.")
    ic.add_argument("--dry-run", action="store_true", dest="dry_run",
                    help="just print the discovered graph (the default when --out is omitted)")
    # P2 write mode: --out flips import-chain from the read-only dry-run to forking the chain.
    ic.add_argument("--out", default=None,
                    help="WRITE the chain: emit campaign.toml + per-member field.tomls into this dir (P2)")
    ic.add_argument("--id-base", type=int, default=None, dest="id_base",
                    help="member i gets id_base+i (default: .ff9deploy.toml campaign_id_base, else 6000; >=4000)")
    ic.add_argument("--fresh-ids", action="store_true", dest="fresh_ids",
                    help="ignore any existing <out>/campaign.toml and re-allocate every id from id_base (the old "
                         "index-based behavior). A re-fork then SHIFTS ids -> any in-fork SAVE goes stale. Default: "
                         "STABLE ids -- reuse the prior donor->id+name map, append net-new donors above the max, so "
                         "saves survive re-forking into the SAME --out.")
    ic.add_argument("--flag-base", type=int, default=None, dest="flag_base",
                    help=f"where to start looking for free story flags, {FIRST_SAFE_FLAG} or higher (default: where the "
                         f"campaign's name says, so that two campaigns rarely have the same). Each room's go into its row")
    ic.add_argument("--flags-per-field", type=int, default=None, dest="flags_per_field",
                    help="story flags for each field (default 16; a field whose rows need more gets another 16)")
    ic.add_argument("--campaign-name", default=None, dest="campaign_name",
                    help="campaign/mod name (default <SEED-ZONE>_CAMPAIGN)")
    ic.add_argument("--story-name", default=None, dest="story_name", metavar="NAME",
                    help="a story starts in this campaign: write its card ([journey] in campaign.toml) with this name for the "
                         "hub's menu. A campaign that has a card keeps it")
    ic.add_argument("--scenario", type=int, default=None, metavar="N",
                    help="... and the story point it starts at, on the same card (default: 0)")
    ic.add_argument("--name-prefix", default=None, dest="name_prefix",
                    help="prefix every member's deployed FBG/EVT name (e.g. DC -> DC_DL_ENT) so two "
                         "campaigns/worktrees forking the SAME source field don't collide on the by-name, "
                         "highest-folder-wins scene/.eb resolution. Use a short unique tag per campaign.")
    ic.add_argument("--mod-folder", default=None, dest="mod_folder",
                    help="target mod folder in campaign.toml (default: .ff9deploy.toml, else FF9CustomMap-ow)")
    ic.add_argument("--live-seams", action="store_true", dest="live_seams",
                    help="emit out-of-chain gateways as LIVE doors into the real game (default: comment as seams)")
    ic.add_argument("--verbatim", action="store_true",
                    help="MOST FAITHFUL: fork every member NATIVE + VERBATIM (ship each donor's whole .eb + "
                         ".mes, run the real logic; in-chain doors retargeted to sibling forks)")
    ic.add_argument("--swap-player", metavar="WHO", default=None,
                    help="play as one character/model across the WHOLE chain: a playable (zidane/vivi/steiner/"
                         "garnet/freya/quina/eiko/amarant; aliases dagger, salamander) OR any model (a GEO name "
                         "or id, e.g. a moogle 199). Swaps every member's player rig (SetModel + movement anims). "
                         "Implies --verbatim; party/menu unchanged; cutscene-gesture members warned. "
                         "(see import --swap-player)")
    ic.add_argument("--neutralize-gestures", action="store_true",
                    help="with --swap-player: stand cleanly through cutscene gestures across the chain "
                         "(see import --neutralize-gestures). Requires --swap-player.")
    ic.set_defaults(func=_cmd_import_chain)

    ba = sub.add_parser("build-all", help="compile a campaign.toml (all member fields) into one Memoria mod (P3)")
    ba.add_argument("campaign", help="path to the campaign.toml manifest (from import-chain --out)")
    ba.add_argument("--out", default=None, help="output mod folder (default: <campaign-dir>/dist)")
    ba.add_argument("--author", default=None, help="ModDescription author (optional)")
    ba.add_argument("--description", default=None, help="ModDescription description (optional)")
    ba.add_argument("--allow-artless", action="store_true", dest="allow_artless",
                    help="build editable members that lack exported art (they render with NO background)")
    ba.add_argument("--reflow-flags", action="store_true", dest="reflow_flags",
                    help="accept a build that MOVES an existing member's story-flag window "
                         "(refused by default -- those bits are save-persistent, so a move silently "
                         "invalidates every save made before it)")
    ba.add_argument("--newgame", action="store_true",
                    help="also write the New Game entry into the output folder (field 70's opening, ending in "
                         "the campaign's entry room), so a zip of it starts New Game in the campaign. A plain "
                         "mod file that stock Memoria reads; needs the game install to read the stock opening")
    ba.set_defaults(func=_cmd_build_all)

    vb = sub.add_parser("verify-build",
                        help="what a built/installed mod folder IS, and whether its files still match the "
                             "build that wrote them (reads its .ff9build.json)")
    vb.add_argument("target", nargs="?", default=None,
                    help="a dist dir or a live mod folder (default: every folder in Memoria.ini FolderNames)")
    vb.add_argument("--strict", action="store_true",
                    help="also exit non-zero when a folder carries NO stamp (predates it, or was hand-made)")
    vb.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    vb.set_defaults(func=_cmd_verify_build)

    ri = sub.add_parser("reid",
                        help="MOVE a campaign's field ids (manifest + every member toml + every door) and the numbers "
                             "of its own battles, in one verified transaction -- dry-run unless --apply")
    ri.add_argument("campaign", help="path to the campaign.toml manifest")
    ri.add_argument("--id-base", type=int, default=None, dest="id_base",
                    help="shift the WHOLE campaign so its lowest member lands here (gaps preserved -- a "
                         "retired id is never reused, so a stale save cannot land on the wrong field). Its own battles "
                         "move along when their numbers are in the same block")
    ri.add_argument("--map", action="append", metavar="OLD=NEW", default=None,
                    help="move only these ids, of rooms or of the campaign's own battles (repeatable), "
                         "e.g. --map 6003=6503")
    ri.add_argument("--apply", action="store_true",
                    help="actually write the files (default: dry-run, print the plan and change nothing)")
    ri.add_argument("--reserved", type=int, action="append", default=None, metavar="ID",
                    help="treat these ids as already taken (repeatable); added to the live registrations")
    ri.add_argument("--no-live-check", action="store_true", dest="no_live_check",
                    help="skip reading the live DictionaryPatch stack for cross-folder id collisions")
    ri.add_argument("--skip-lint", action="store_true", dest="skip_lint",
                    help="move even though the campaign does not lint clean (the move CARRIES the problem)")
    ri.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    ri.set_defaults(func=_cmd_reid)

    lc = sub.add_parser("lint-campaign",
                        help="check a campaign.toml and its rooms without building: ids, doors, flags, and what the "
                             "build would refuse in each room")
    lc.add_argument("campaign", help="path to the campaign.toml manifest")
    lc.add_argument("--graph", action="store_true",
                    help="also print the resolved member graph (doors/seams/dead-ends/unreachable)")
    lc.set_defaults(func=_cmd_lint_campaign)

    st = sub.add_parser("story", help="a campaign's script as data (story.toml beside campaign.toml): lint = "
                                      "check it -- every speaker in its scene's cast, every room a campaign "
                                      "member, every flag it reads set by something, every line fits its window")
    st.add_argument("action", choices=["lint", "review"],
                    help="lint = check the story file without building anything; review = write the review page, "
                         "one self-contained HTML file to read and mark the script in a browser")
    st.add_argument("path", help="the story.toml, the campaign.toml beside it, or the campaign folder")
    st.add_argument("--out", default=None, metavar="FILE.html",
                    help="review: where to write the page (default story-review.html beside the story)")
    st.add_argument("--preface", default=None, metavar="FILE.md",
                    help="review: a Markdown file shown first as 'The story' (a synopsis, say)")
    st.set_defaults(func=_cmd_story)

    nc = sub.add_parser("new-campaign", help="create an EMPTY campaign manifest to author by hand (P6)")
    nc.add_argument("dir", help="directory to create campaign.toml in")
    nc.add_argument("--name", required=True, help="campaign / mod display name")
    nc.add_argument("--mod-folder", default=None, dest="mod_folder",
                    help="Memoria mod folder (default: .ff9deploy.toml / FF9CustomMap, or one of its own when "
                         "another campaign is already in that one)")
    nc.add_argument("--id-base", type=int, default=None, dest="id_base",
                    help="first member field id (default: a block of ids nothing in the install or in the campaigns "
                         "beside this one uses, from .ff9deploy.toml's campaign_id_base when it has one)")
    nc.add_argument("--flag-base", type=int, default=None, dest="flag_base",
                    help=f"where to start looking for free story flags, {FIRST_SAFE_FLAG} or higher (default: where the "
                         f"campaign's name says, so that two campaigns rarely have the same). Each room's go into its row")
    nc.add_argument("--flags-per-field", type=int, default=16, dest="flags_per_field",
                    help="story flags for each field (default 16; a field whose rows need more gets another 16)")
    nc.set_defaults(func=_cmd_new_campaign)

    af = sub.add_parser("add-field", help="add a member to a campaign: a blank room, a fork of a real field, or a "
                                          "field you already made (--existing)")
    af.add_argument("campaign", help="path to the campaign.toml manifest")
    af.add_argument("--name", default=None, help="member name (unique; e.g. HUB). Required unless --existing, "
                                                 "which defaults to the field's own [field] name")
    af.add_argument("--existing", default=None, metavar="FIELD_TOML",
                    help="add a field project you already made, KEEPING its own id (so its gateways still "
                         "match); a project outside the campaign folder is copied in")
    af.add_argument("--source", default=None,
                    help="a real field id or unique FBG name to FORK (needs the game); omit for a blank room")
    af.set_defaults(func=_cmd_add_field)

    ab = sub.add_parser("add-battle", help="give a campaign a battle of its own: one you made (its battle.toml), or a copy of "
                                           "one of the game's to change (--fork-scene, needs UnityPy). It is then built, "
                                           "installed and packed with the campaign's rooms")
    ab.add_argument("campaign", help="path to the campaign.toml manifest")
    ab.add_argument("battle", nargs="?", default=None,
                    help="the battle.toml of a battle you made, or its folder. One from outside the campaign folder is copied in")
    ab.add_argument("--files", default=None, metavar="DIR",
                    help="the folder with the battle's map and scene files, when they are not beside its battle.toml")
    ab.add_argument("--fork-scene", default=None, dest="fork_scene", metavar="SCENE",
                    help="copy this battle of the game, e.g. EF_R007 (see `battle-list --scenes`): its enemies, their "
                         "scripts and its map")
    ab.add_argument("--name", default=None, help="with --fork-scene: what the new battle is called, e.g. MOTH")
    ab.add_argument("--map", default=None, metavar="BBG",
                    help="with --fork-scene: another map of the game, e.g. BBG_B013 (default: the one that battle has)")
    ab.add_argument("--ship-as", default=None, dest="ship_as", metavar="BBG",
                    help="with --fork-scene: what the copy of the map is called (default: a free name)")
    ab.add_argument("--id", type=int, default=None,
                    help="with --fork-scene: the battle's number (default: a free one in the campaign's block of ids)")
    ab.set_defaults(func=_cmd_add_battle)

    fa = sub.add_parser("fetch-assets",
                        help="re-materialize a campaign's gitignored SE-derived member sidecars "
                             "(camera.bgx / walkmesh.bgi / native scene / carried bins) and the map and scene files of "
                             "its own battles from your OWN install, without touching the authored tomls (regenerates "
                             "e.g. examples/stolen-ember on a fresh clone; needs UnityPy)")
    fa.add_argument("campaign", help="path to the campaign.toml manifest, or to one room's .field.toml (the camera and "
                                     "the floor of the picture it borrows), or to one battle.toml")
    fa.add_argument("--force", action="store_true",
                    help="re-extract + overwrite sidecars that already exist (authored tomls still untouched)")
    fa.set_defaults(func=_cmd_fetch_assets)

    fp = sub.add_parser("floorplan",
                        help="compose a hand-drawn multi-room floorplan.json into a wired dungeon "
                             "(click-authoring Rung 6)")
    fp.add_argument("plan", help="path to a floorplan.json (rooms + declared doors, plan-frame world units)")
    fp.add_argument("--out", default=None,
                    help="output campaign directory (default: the plan file's own directory)")
    fp.add_argument("--id-base", type=int, default=None, dest="id_base",
                    help="first room field id (default: the plan's own id_base, else .ff9deploy.toml)")
    fp.add_argument("--mod-folder", default=None, dest="mod_folder",
                    help="Memoria mod folder (default: the plan's own, else .ff9deploy.toml / FF9CustomMap)")
    fp.add_argument("--game", default=argparse.SUPPRESS,
                    help="path to the FF9 install, for the live id pre-flight (default: auto-detect)")
    fp.add_argument("--no-preflight", action="store_true", dest="no_preflight",
                    help="skip reading the live DictionaryPatch stack (offline; ids are then unchecked "
                         "against what is already registered)")
    fp.add_argument("--force", action="store_true",
                    help="regenerate each room from scratch, DISCARDING everything the composer did "
                         "not put there ([[npc]], [[prop]], [[chest]], a hand-drawn door, an extra "
                         "painted layer, and the painted PNGs). Without this a recompose MERGES: it "
                         "rewrites only the tables it owns and keeps the rest.")
    fp.set_defaults(func=_cmd_floorplan)

    lf = sub.add_parser("list-fields", help="list real FF9 fields available to import (needs UnityPy)")
    lf.add_argument("pattern", nargs="?", default=None,
                    help="filter by FBG/MAPID name OR field id substring (e.g. alxt, trno, 2951)")
    lf.add_argument("--players", action="store_true",
                    help="also show WHO you control in each field (reads each .eb; a full sweep is ~30s)")
    lf.add_argument("--non-zidane", action="store_true",
                    help="only fields you play as someone other than Zidane (the verbatim-fork donors; implies --players)")
    lf.set_defaults(func=_cmd_list_fields)

    ff = sub.add_parser("find-field",
                        help="resolve a field id / name / FBG substring -> id + friendly name + archive folder")
    ff.add_argument("query", help="a field id (exact match), or an FBG/EVT-name substring (e.g. 2934, cysw, "
                                  "treno). Friendly place names (\"Cargo Room\") need a source checkout: they come "
                                  "from its reference/field-manifest.tsv, which an installed kit doesn't carry")
    ff.add_argument("--archive", default=None,
                    help="an import-all archive dir to show each match's folder "
                         "(default: reference/all-fields-import if present). Pure lookup needs no install.")
    ff.set_defaults(func=_cmd_find_field)

    bi = sub.add_parser("battle-import",
                        help="fork a REAL FF9 battle background (BBG) into an editable battle.toml (needs UnityPy)")
    bi.add_argument("bbg", help="battle-bg name to fork GEOMETRY from, e.g. BBG_B013 (see `battle-list`)")
    bi.add_argument("--out", default=".", help="dir to write into (default: .)")
    bi.add_argument("--name", default=None, help="scene name for a minted scene (default: <BBG>_FORK)")
    bi.add_argument("--id", type=int, default=5000, help="scene id for a minted scene (default 5000)")
    bi.add_argument("--fork-scene", default=None, metavar="DONOR",
                    help="ALSO fork a battle scene's gameplay/camera/text (a tier-c MINT), e.g. EF_R007 "
                         "(see `battle-list --scenes`). Yields a brand-new, independently-triggerable battle.")
    bi.add_argument("--ship-as", default=None, metavar="BBG_B###",
                    help="ship the geometry under a NEW bbg number (e.g. BBG_B200) = a wholly original map "
                         "(the kit authors a static INB for it), instead of overriding the forked slot.")
    bi.set_defaults(func=_cmd_battle_import)

    me = sub.add_parser("model-export",
                        help="export a REAL FF9 field/character model to an editable skinned FBX (needs UnityPy)")
    me.add_argument("model", help="GEO name or model id to export, e.g. GEO_MAIN_F0_VIV or 8 (see `models`)")
    me.add_argument("--out", default=".", help="dir to write the Models/<type>/<id>/ tree into (default: .)")
    me.add_argument("--flat", action="store_true",
                    help="write <id>.fbx + textures directly in --out (for editing) instead of the engine "
                         "Models/<type>/<id>/ override layout")
    me.add_argument("--deploy", metavar="MODFOLDER", default=None,
                    help="export the UNEDITED model straight into MODFOLDER at the engine override path "
                         "(the Phase-1 fidelity test) instead of writing to --out")
    me.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    me.set_defaults(func=_cmd_model_export)

    mm = sub.add_parser("model-mint",
                        help="mint a NEW additive GEO model id (a fresh SetModel target, not an override) -- DLL-free")
    mm.add_argument("source", help="GEO name or id whose geometry to re-export to the new id (e.g. GEO_NPC_F1_BBA)")
    mm.add_argument("--id", type=int, required=True,
                    help="the new GEO id (>= 6000 -- clear of every real id, which top out at 5511)")
    mm.add_argument("--name", default=None,
                    help="the new GEO name GEO_<GROUP>_<FORM>_<TOKEN> (default: auto from source + id; the "
                         "GROUP sets the model type + path). Must NOT be a real FF9 name.")
    mm.add_argument("--deploy", metavar="MODFOLDER", default=None,
                    help="deploy into MODFOLDER: write the FBX AND append the `3DModel` directive to its "
                         "DictionaryPatch.txt (RELAUNCH to register)")
    mm.add_argument("--out", default=".", help="dir to write the Models/<type>/<id>/ tree into (default: .)")
    mm.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    mm.set_defaults(func=_cmd_model_mint)

    mg = sub.add_parser("model-gltf",
                        help="export a REAL FF9 model + its animations to a Blender-openable glTF (.glb) -- the edit loop")
    mg.add_argument("model", help="GEO name or model id to export, e.g. GEO_MAIN_F0_VIV or 8 (see `models`)")
    mg.add_argument("--out", default=None, help="output .glb path (default: <geo>.glb in the current dir)")
    mg.add_argument("--anims", default="auto",
                    help="which clips to embed: 'auto' (idle/walk/run/turns), 'all' (the model's whole folder), "
                         "'none', or a comma/space list of action labels or raw anim ids. A clip that lives in "
                         "a DONOR model's folder (the engine's AnimationDB name redirect -- e.g. most of "
                         "GEO_NPC_F1_BBA's actions live in GEO_NPC_F0_BBA's Animations/112/) is found + "
                         "embedded automatically")
    mg.add_argument("--scale", type=float, default=0.01,
                    help="uniform scale bake (default 0.01: FF9's hundreds-of-units models -> a few Blender metres)")
    mg.add_argument("--plain-bones", action="store_true",
                    help="name bones raw boneNNN instead of the default labeled bone012_R_hand form "
                         "(labels are anatomical guesses derived from the rig family's rest pose -- a "
                         "display layer only; either naming round-trips through model-import/-anim-new)")
    mg.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    mg.set_defaults(func=_cmd_model_gltf)

    mi = sub.add_parser("model-import",
                        help="bring a Blender-edited glTF back into the game as a loose-FBX override (return path)")
    mi.add_argument("gltf", help="the edited .glb/.gltf file (exported from Blender)")
    mi.add_argument("--like", default=None,
                    help="GEO name/id whose rig + textures to KEEP (v1 mesh-splice: take only edited geometry; "
                         "vertex count must match). AUTO-DETECTED from the glTF stamp if we exported it, so you "
                         "usually don't pass this; give it for a foreign glTF or to force a different source.")
    mi.add_argument("--id", type=int, default=None,
                    help="target model id to write (default: the source's id -> a straight override; a mint id "
                         ">=6000 for a new model). Only needed for a full re-rig of an unstamped glTF.")
    mi.add_argument("--deploy", metavar="MODFOLDER", default=None,
                    help="mod folder to write the override into (Models/<type>/<id>/)")
    mi.add_argument("--scale", type=float, default=None,
                    help="the scale the glTF was exported at (default: auto from the glTF stamp, else 0.01)")
    mi.add_argument("--no-anims", action="store_true",
                    help="import the mesh only -- skip writing back any edited animation clips (by default an "
                         "edited .glb round-trips mesh AND changed clips as loose .anim overrides; with a new "
                         "model's --id the changed clips are left out, since they belong to the original)")
    mi.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    mi.set_defaults(func=_cmd_model_import)

    ma = sub.add_parser("model-anim",
                        help="dump/deploy a model's animation clips as editable loose .anim JSON (DLL-free)")
    ma.add_argument("model", help="GEO name or model id whose clips to dump, e.g. GEO_MAIN_F0_VIV or 8")
    ma.add_argument("--clips", default="all",
                    help="which clips: 'all' (default: every clip in the model's OWN folder) or a comma/space "
                         "list of anim KEYS (see `models <GEO>` / `model-gltf --anims all`). A key living in a "
                         "DONOR model's folder (the engine's AnimationDB redirect) resolves + dumps at its real "
                         "Animations/<folder>/ path")
    ma.add_argument("--out", default=".", help="dir to write the Animations/<geoId>/ tree into (default: .)")
    ma.add_argument("--deploy", metavar="MODFOLDER", default=None,
                    help="write straight into MODFOLDER's StreamingAssets override path instead of --out "
                         "(the loose-override-path proof; ~ -> Reload field to apply)")
    ma.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    ma.set_defaults(func=_cmd_model_anim)

    man = sub.add_parser("model-anim-new",
                         help="author a wholly NEW animation clip for a model (a Blender .glb action, or "
                              "the built-in spin demo) -- registered via 3DModelAnimation, DLL-free")
    man.add_argument("model", help="GEO name or model id the clip animates, e.g. GEO_NPC_F1_BBA (see `models`)")
    man.add_argument("--glb", default=None, help="a .glb carrying the new action (made on this model's rig "
                                                 "via `model-gltf` -> Blender; omit for the spin demo)")
    man.add_argument("--action", default=None, help="the Blender action/animation name inside --glb")
    man.add_argument("--suffix", default="CUSTOM1",
                     help="the clip's ANH name suffix (ANH_<grp>_<form>_<tok>_<SUFFIX>; default CUSTOM1)")
    man.add_argument("--key", type=int, default=None,
                     help="the AnimationDB key to register (default: next free in the 60000-65535 band; "
                          "a FIELD anim id must fit 16 bits, so keys above 65535 are rejected)")
    man.add_argument("--deploy", metavar="MODFOLDER", required=True,
                     help="mod folder to write Animations/<id>/<key>.anim + the DictionaryPatch line into")
    man.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    man.set_defaults(func=_cmd_model_anim_new)

    se = sub.add_parser("summon-export",
                        help="export a stock summon creature's ef###.bytes -> a Blender-openable .glb "
                             "(rig + skin + motion clips). Output LOCAL-ONLY by design")
    se.add_argument("ef", help="an effect number read from your install, e.g. 227 (Bahamut) / 261 (Odin), or a "
                               "local ef###.bytes summon-creature container")
    se.add_argument("--out", default=None,
                    help="output .glb path (default: <ef-stem>.glb in your summon folder, %%LOCALAPPDATA%%\\ff9mapkit\\"
                         "summons, or $FF9MAPKIT_SUMMON_DIR). REFUSED if inside the "
                         "repo, a mod folder (StreamingAssets), or the FF9 install -- a stock export is "
                         "Square-Enix content and must stay local (there is no --force)")
    se.add_argument("--anims", default="all",
                    help="which motion clips to embed: 'all' (default), 'none', or a comma/space list of clip "
                         "INDICES (0-based, file order)")
    se.add_argument("--rest", choices=["identity", "clip0"], default="identity",
                    help="rest pose: 'identity' (default) or 'clip0' (clip 0 frame 0 -- a recognizable posed "
                         "creature instead of the straight skeleton)")
    se.add_argument("--scale", type=float, default=0.01,
                    help="uniform scale bake (default 0.01: FF9's hundreds-of-units models -> a few metres)")
    se.add_argument("--fps", type=float, default=15.0,
                    help="clip playback rate for Blender preview (default 15; a preview knob, not a measured "
                         "tick -- topology/skeleton are unaffected)")
    se.add_argument("--no-textures", action="store_true",
                    help="skip the texture decode (geometry + rig + clips only). Textures are ON by default: "
                         "the creature's id-4 texture pages + CLUTs are decoded to one RGBA PNG per material "
                         "part and embedded in the .glb. A creature whose texture block is not the "
                         "documented 8bpp layout falls back to untextured on its own, with a warning")
    se.add_argument("--geo", default=None, help="GEO name to stamp (default: SUMMON_<ef-stem>)")
    se.add_argument("--id", type=int, default=0, help="geo id to stamp in the manifest (default 0)")
    se.set_defaults(func=_cmd_summon_export)

    sr = sub.add_parser("summon-rig-ref",
                        help="export ONLY a summon's rig reference -> a .glb skeleton (bone000..bone09N, no "
                             "mesh, no clips) to skin your own mesh onto. Output LOCAL-ONLY by design")
    sr.add_argument("ef", help="an effect number read from your install (e.g. 227), or a local ef###.bytes file "
                               "(as in summon-export)")
    sr.add_argument("--out", default=None,
                    help="output .glb path (default: <ef-stem>_rig.glb in your summon folder, as summon-export). "
                         "REFUSED inside the "
                         "repo / a mod folder (StreamingAssets) / the FF9 install -- the rig is stock-derived "
                         "and must stay local (there is no --force)")
    sr.add_argument("--rest", choices=["identity", "clip0"], default="identity",
                    help="the pose the bones are in: 'identity' (default: every bone on one straight line) or "
                         "'clip0' (the first frame of the creature's first clip -- use this one to skin a mesh)")
    sr.add_argument("--geo", default=None, help="GEO name to stamp (default: SUMMON_<ef-stem>)")
    sr.add_argument("--id", type=int, default=0, help="geo id to stamp in the manifest (default 0)")
    sr.set_defaults(func=_cmd_summon_rig_ref)

    sv = sub.add_parser("summon-view",
                        help="view a stock summon CAST in Blender: play it through YOUR OWN effect plugin "
                             "(Windows x64), capture what it emits, export a .glb with the game's camera, the "
                             "summoned creature and the effect's props where they were drawn. View only, local only")
    sv.add_argument("action", choices=["make", "capture", "export"],
                    help="make = capture + export; capture = play the effect and save a .ff9cast (needs "
                         "Windows x64 and the install); export = write the cast .glb from a capture (any OS)")
    sv.add_argument("--ef", type=int, default=None, help="the effect id, e.g. 227 (Bahamut), 186 (Ramuh)")
    sv.add_argument("--from", dest="from_file", default=None,
                    help="play this container FILE instead of the install's stock one (an edited or "
                         "reskinned build)")
    sv.add_argument("--capture", default=None, help="export: the .ff9cast to read (default: --ef's capture)")
    sv.add_argument("--out", default=None,
                    help="output folder (default: a per-user folder, %%LOCALAPPDATA%%\\ff9mapkit\\summon-view\\"
                         "ef###_r<roll>_<caster>\\). REFUSED inside the repo, a mod folder or the install")
    sv.add_argument("--roll", type=int, default=0,
                    help="where the effect programs' random generator starts (0 = a fresh game, the default)")
    sv.add_argument("--caster", choices=["player", "enemy"], default="player", help="who casts (default player)")
    sv.add_argument("--timeout", type=float, default=300.0, help="seconds before a run is given up (default 300)")
    sv.add_argument("--recapture", action="store_true", help="capture again even if a matching capture exists")
    sv.add_argument("--no-props", dest="no_props", action="store_true",
                    help="leave the effect's props out: make/capture record the camera and the creature only, "
                         "export writes no props (by default a capture records them and an export places them)")
    sv.add_argument("--no-look", dest="no_look", action="store_true",
                    help="write the props as grey placeholders, exactly as before textures (by default they carry "
                         "their look: texture pages, uv, colours and blend classes as the game drew them -- Import "
                         "Cast 0.9.36 shows it)")
    sv.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    sv.set_defaults(func=_cmd_summon_view)

    def _add_summon_lane_args(sp, *, with_model_flag: bool):
        # shared [[summon]] block flags for summon-import / summon-deploy
        sp.add_argument("--donor", type=int, default=227,
                        help="the NUMERIC donor effect id whose live cast we wear (default 227 = Bahamut)")
        sp.add_argument("--lane", choices=list(_summon_lanes()), default="hybrid",
                        help="hybrid (s58 drive, needs the custom engine; DEFAULT) | overlay (DLL-free)")
        if with_model_flag:
            sp.add_argument("--model", default=None, help="the user's retargeted FBX (bone000..092 rig)")
        sp.add_argument("--textures", default=None,
                        help="comma-separated texture PNGs to deploy beside the FBX (default: PNGs beside it)")
        sp.add_argument("--id", type=int, default=None, help="mint GEO id (default: next free >=6000)")
        sp.add_argument("--name", default=None,
                        help="mint GEO name GEO_<GRP>_<FORM>_<TOK> (default: derived from id + group)")
        sp.add_argument("--group", default=None, help="silhouette family token (MON/MAIN/SUB...; default MON)")
        sp.add_argument("--private-ef", dest="private_ef", type=int, default=None,
                        help="the stock-ABSENT effect id hosting the cast .seq (default: auto-alloc; bench 84)")
        sp.add_argument("--node-count", dest="node_count", type=int, default=None,
                        help="[SfxHybrid] NodeCount = donor bone count (default 93)")
        sp.add_argument("--hide-mask", dest="hide_mask", default=None,
                        help="[SfxHybrid] HideMask (default 0x3 = Bahamut's 2 meshes)")
        sp.add_argument("--hide-meshes", dest="hide_meshes", default=None,
                        help="comma-separated mesh KEYS spliced as HideMeshes= on the host .seq (0x optional)")
        sp.add_argument("--from-toml", dest="from_toml", default=None,
                        help="read the first [[summon]] block from this TOML file instead of the flags")
        sp.add_argument("--mod-folder", dest="mod_folder", default="FF9CustomMap",
                        help="mod folder name inside the install (default FF9CustomMap)")
        sp.add_argument("--game", default=argparse.SUPPRESS,
                        help="path to the FF9 install (default: auto-detect)")
        sp.add_argument("--dry-run", dest="dry_run", action="store_true",
                        help="stage every artifact under a mirror in your summon folder "
                             "(%%LOCALAPPDATA%%\\ff9mapkit\\summons, or $FF9MAPKIT_SUMMON_DIR); the live "
                             "install is untouched")

    si = sub.add_parser("summon-import",
                        help="package YOUR retargeted summon model (a Blender .glb from summon-rig-ref, or a "
                             ".fbx) into your mod folder -- checks the bone names and single root, mints + deploys")
    si.add_argument("model_file", help="your retargeted .glb (from summon-rig-ref) or a ready .fbx")
    _add_summon_lane_args(si, with_model_flag=False)
    si.add_argument("--clips", default=None,
                    help="overlay lane only: which donor clips to bake to .anim ('all'|'none'|index list)")
    si.add_argument("--scale", type=float, default=None,
                    help="glTF import scale (default 0.01, the summon-rig-ref export scale)")
    si.set_defaults(func=_cmd_summon_import)

    sd_ = sub.add_parser("summon-deploy",
                         help="deploy a [[summon]] transplant (assets) and, with --arm, arm Memoria.ini "
                              "[SfxHybrid] (hybrid lane needs the s58 engine; overlay is DLL-free)")
    _add_summon_lane_args(sd_, with_model_flag=True)
    sd_.add_argument("--clips", default=None,
                     help="overlay lane only: which donor clips to bake to .anim ('all'|'none'|index list)")
    sd_.add_argument("--arm", action="store_true",
                     help="ALSO write Memoria.ini [SfxHybrid] (hybrid lane): backs the ini up, string-probes "
                          "the DLL for SfxHybridDrive, refuses a FF9SpecialEffectPlugin.dll build the drive's "
                          "native offsets were not derived from, prints the diff. Confirm-first -- omit to only stage "
                          "the assets + print the [SfxHybrid] block. RELAUNCH to apply.")
    sd_.set_defaults(func=_cmd_summon_deploy)

    ssl = sub.add_parser("summon-seq-lint",
                         help="lint a hand-authored SFX .seq / .sfxmodel -- THE SILENT-SKIP GUARD (the "
                              "engine drops an unknown op or arg key with no log at all)")
    ssl.add_argument("files", nargs="+", help="the .seq and/or .sfxmodel files to lint")
    ssl.add_argument("--private-ef", dest="private_ef", type=int, default=None,
                     help="cross-check every LoadSFX/PlaySFX/WaitSFX* `SFX=` id against this private "
                          "effect id (a cast must never LoadSFX a stock id from a private host folder)")
    ssl.add_argument("--particles", default=None,
                     help="comma-separated particle .sfxmodel file names that WILL be staged beside the "
                          "sequence; every `SFXModel=` path must resolve into this set")
    ssl.set_defaults(func=_cmd_summon_seq_lint)

    def _add_summon_edit_args(sp, *, lane: str, suffix: str):
        """The sub-verb ladder + the flags BOTH container-edit lanes share.

        ``--game`` and ``--mod-folder`` are declared ``default=argparse.SUPPRESS`` deliberately: a
        subparser option carrying a literal default OVERWRITES the value the ROOT parser already
        parsed, so ``ff9mapkit --mod-folder X summon-reskin deploy ...`` would silently deploy into
        FF9CustomMap.  That is not hypothetical -- ``summon-import``/``summon-deploy`` still carry it
        (retro-fitting them changes where they deploy, a separate decision).  SUPPRESS means this
        parser contributes the attribute only when the flag is actually given, so whatever the root
        already parsed is what the handler sees; the handlers read both through
        ``getattr(args, name, None)`` so they never depend on the root parser's own defaults.
        """
        # The ladder is shared; the READING verb on the end is per lane -- `read` dumps the camera
        # keyframes, `export-art` decodes the texture pages.  Neither belongs on the other lane, and
        # an action a lane cannot perform is refused by argparse rather than by a handler.
        actions = list(_SUMMON_EDIT_ACTIONS)
        actions += {"rescore": ["read"], "reskin": ["export-art"],
                    "retime": ["clocks"]}.get(lane, [])
        sp.add_argument("action", choices=actions,
                        help="scaffold: read the stock container and EMIT a guarded spec, every knob "
                             "at identity | plan: build + print every gate, write nothing | build: "
                             "stage the patched container + its scripts under a local-only root | "
                             "verify: re-read what is staged AS BYTES and diff it against a fresh "
                             "rebuild | deploy: write into the resolved mod folder through the ledger "
                             "| revert: run that ledger's own revert script"
                             + (" | read: print the full shot read-out (W1's READ-OUT -- every "
                                "keyframe in human terms), writing nothing" if lane == "rescore"
                                else "")
                             + (" | clocks: print the effect's phases on the sequence clock, the "
                                "camera keyframe locked to each boundary, and whether each phase "
                                "can be retimed (with the scaffold command) or what stops it, "
                                "writing nothing" if lane == "retime" else "")
                             + (" | export-art: decode every creature texture page, and every "
                                "scenery cell whose depth the container states, to a paintable "
                                "INDEXED PNG (+ a UV coverage overlay per creature page) + a guarded "
                                "[[reskin.texel]] scaffold that also names every cell it refuses, "
                                "under a local-only root" if lane == "reskin" else ""))
        sp.add_argument("spec", nargs="?", default=None,
                        help="the *_%s.toml (plan/build/verify/deploy, and revert when --ef is "
                             "omitted). With only --ef N, ef###_%s.toml is resolved in the CURRENT "
                             "directory -- never beside the package" % (suffix, suffix))
        sp.add_argument("--ef", type=int, default=None,
                        help="the stock effect id. REQUIRED by `scaffold`; resolves the spec (and, "
                             "for `revert`, the staging root) for the others")
        sp.add_argument("--from", dest="from_path", default=None,
                        help="read this container FILE instead of the install's resources.assets -- "
                             "for an effect this install cannot resolve, or to work offline. Honoured "
                             "by every sub-verb that reads a container, not just scaffold: the drift "
                             "guard runs on the supplied bytes exactly as it does on the install's, "
                             "so a stale file is refused rather than trusted")
        sp.add_argument("--out", default=None,
                        help="scaffold: write the emitted toml here instead of stdout. Every other "
                             "sub-verb: the STAGING ROOT (default: a per-effect dir under the kit's "
                             "local-only summon output root; the repo, a mod-asset tree and the "
                             "install are refused there, with no --force)")
        sp.add_argument("--force", action="store_true",
                        help="scaffold: overwrite an existing spec (refused by default -- replacing "
                             "an authored spec with a fresh identity scaffold is unrecoverable)")
        sp.add_argument("--root", default=None,
                        help="the mod folder, named unconditionally. deploy: without it the "
                             "destination comes from --mod-folder > $FF9_MOD_FOLDER > the nearest "
                             ".ff9deploy.toml > FF9CustomMap. revert: without it (or an explicit "
                             "--mod-folder) the revert runs where the plan RECORDED its writes -- a "
                             "revert's destination is history, not a preference, and rebasing one "
                             "onto a folder it never wrote to deletes somebody else's override")
        sp.add_argument("--dry-run", dest="dry_run", action="store_true",
                        help="deploy: stage into a local dry-run mirror instead of the mod folder "
                             "(the ledger and its revert script are still exercised). The rehearsal "
                             "gets its own staging root, <staging root>/dry-run, so it never rewrites "
                             "a live deploy's revert script or manifest; pass that root as --out to "
                             "rehearse its revert. revert: print what would be restored or deleted "
                             "and write nothing")
        sp.add_argument("--mod-folder", dest="mod_folder", default=argparse.SUPPRESS,
                        help="mod folder name inside the install (deploy/revert). SUPPRESS-defaulted "
                             "so a root-level --mod-folder survives into this subcommand")
        sp.add_argument("--game", default=argparse.SUPPRESS,
                        help="path to the FF9 install (default: auto-detect). SUPPRESS-defaulted so a "
                             "root-level --game survives into this subcommand")

    srk = sub.add_parser("summon-reskin",
                         help="RECOLOUR or REPAINT a stock summon in place -- its own CLUT palettes "
                              "([[reskin.target]], hue/saturation/value) and/or its own texture "
                              "pages ([[reskin.texel]], the indices themselves: shape, edge and "
                              "silhouette), on the id-4 CREATURE pages and on the SCENERY VRAM "
                              "page-cells at 4 / 8 / 15 bpp. No model, no donor. Every guard is "
                              "derived from the container, and a shared / multi-writer / dual-depth "
                              "/ zero-headroom palette -- or a cell whose DEPTH the container never "
                              "states, a same-bytes-two-depths cell, a program-VRAM WRITE, an "
                              "unnamed co-transform writer or spill column, or an armed texanim "
                              "table that does not DECODE -- REFUSES rather than flickers")
    _add_summon_edit_args(srk, lane="reskin", suffix="reskin")
    srk.add_argument("--previews", action="store_true",
                     help="plan: ALSO render the before/after previews (decoded stock art -- staged "
                          "local-only, never committable)")
    srk.add_argument("--no-previews", dest="no_previews", action="store_true",
                     help="build/deploy: skip the preview render")
    srk.add_argument("--art-lane", dest="art_lane", default="indexed",
                     choices=list(_SUMMON_ART_LANES),
                     help="export-art: the round-trip format. `indexed` (the default) writes a "
                          "P-mode PNG whose pixels ARE the palette indices -- byte-identical on "
                          "93/93 stock creature pages and on every 4/8bpp scenery cell. `direct15` "
                          "is the 15bpp DIRECT-colour surface (RGBA + an explicit STP sidecar), "
                          "proven offline and uncast. `paint` ALSO writes an editable RGBA render "
                          "(`<name>.paint.png`) plus a palette `<name>.swatch.png` beside the exact "
                          "indexed PNG: the QUANTIZE lane, read back onto the row the container "
                          "already carries, writing indices only and ZERO CLUT bytes -- the colours "
                          "are APPROXIMATED and `plan` prints exactly how far each texel moved. "
                          "`rgba` REFUSES with the measurement that rules it out rather than silently "
                          "not existing")
    srk.add_argument("--no-coverage", dest="no_coverage", action="store_true",
                     help="export-art: skip the UV coverage overlays (they are the instrument that "
                          "tells a painter which texels are live -- ~1/3 of a page never is)")
    srk.add_argument("--acknowledge-displacement", dest="ack_displacement", action="store_true",
                     help="export-art: ALSO export the cells W6b-3 (iv) refuses as "
                          "`displaced-readerless` / `displaced-readership-substituted` -- cells "
                          "whose every `so` reader is displaced OFF them by the measured second "
                          "array, so no reader this kit can attribute samples them. Without it "
                          "they are refused BY NAME in the scaffold, with the reason and the key; "
                          "with it you get whatever channel still speaks for the cell, and the "
                          "build still needs `acknowledge_second_array_displacement = true` on the "
                          "row. IT LIFTS THE REFUSAL, NOT THE GUARANTEE: measured over the 55 "
                          "corpus names, 39 come back identical, 6 come back as a DIFFERENT "
                          "picture (4 of them 4bpp read back as 8bpp) and 10 come back with "
                          "nothing at all. "
                          "A repaint of one of these is INVISIBLE IN GAME unless a reader this kit "
                          "cannot attribute -- one on a multi-part record -- samples it. "
                          "REFUSES with `--readership bound`, where these cells are pages already.")
    srk.add_argument("--acknowledge-drawn-depth", dest="ack_drawn_depth", action="store_true",
                     help="export-art: ALSO export the cells CHANNEL D gives a depth to -- cells no "
                          "`so` record gives a depth, that the headless draw census saw the "
                          "effect's draws read at ONE depth (on the screen or into the render "
                          "target), keyed by the CLUT those draws read them through. The scaffold "
                          "writes each as a COMMENTED block carrying `acknowledge_drawn_depth = true` "
                          "and its `expect_bpp`; uncomment it to edit. The census is the headless "
                          "stage, at Battle Speed < 3: no battle camera, the actors at the origin")
    srk.add_argument("--readership", dest="readership", default=None,
                     choices=sorted(_SUMMON_READINGS),
                     help="WHICH CELL a scenery reader is taken to read. `effective` (the default) "
                          "is the cell the hardware SAMPLES under the measured second-array "
                          "displacement (MODEL linear-add-v1): 70 corpus cells GAIN a reader that "
                          "way, licensed on the derivation alone, with no key -- and if the model "
                          "does not hold on your container a repaint there is invisible in game with "
                          "no error. `bound` DECLINES that: the cell each record BINDS, the "
                          "pre-adoption reading, where a gained cell refuses as it used to (and 54 "
                          "of the 55 cells the displacement empties are pages again, behind the "
                          "build's second-array gate). `single-part` is `effective` with the "
                          "MULTI-PART effect models declined: by default the faces of a model whose "
                          "binding record names several texture entries are readers too (85 corpus "
                          "pages exist only that way, none of them cast in game), and this reading "
                          "is the edit surface without them. export-art: the reading the art "
                          "and scaffold are written under (the scaffold states it as [reskin] "
                          "readership). plan/build/verify/deploy: a CHECK -- the spec's own "
                          "`readership` decides, and a mismatch refuses")
    srk.add_argument("--brief", action="store_true",
                     help="plan/build/verify/deploy: print the SHORT report -- the rows that are ON "
                          "(what moved, where it landed) and the self-check (its count, every gate "
                          "that failed or was skipped, the totals) -- instead of the full one. The "
                          "derivation, the palette and page lists, the depth channels and the "
                          "passing gates' measurements are left out, and a note or hazard is cut "
                          "to one line. A FAILING gate is always printed whole. Nothing about the "
                          "build, the gates or what is staged changes")
    srk.add_argument("--spec", dest="append_spec", default=None, metavar="SPEC",
                     help="export-art: APPEND the export's [[reskin.texel]] rows to this existing "
                          "spec (the one `scaffold` wrote, or your own) instead of leaving them only "
                          "in the scaffold beside the art. Append-only: every row is `enabled = "
                          "false`, each `source` is written relative to the spec, and nothing "
                          "already in the spec is rewritten. --ef may be left out (the spec names "
                          "the effect). Refuses a spec for another effect, pinned to another "
                          "container, at a non-default readership, or that already has those rows")
    srk.add_argument("--clut-only", dest="clut_only", action="store_true",
                     help="plan/build/verify: build the spec's [[reskin.target]] rows and NONE of its "
                          "[[reskin.texel]] rows -- the recolour ALONE. That is the container the "
                          "paint lane's two-step exports from (`export-art --art-lane paint --from "
                          "<it>`) when a paint row sits on a palette the same spec recolours. It "
                          "stages under its own root, <stage>/clut-only, never over the full build")
    srk.add_argument("--dither", action="store_true",
                     help="REFUSES by name, with the measurement and a better workflow. Error "
                          "diffusion is stateful across texels, so an UNEDITED page would dither and "
                          "move bytes -- the no-op dies and law 1 with it. Dither in your editor at "
                          "5-bit depth instead and the paint lane reproduces it exactly")
    srk.set_defaults(func=_cmd_summon_reskin)

    srs = sub.add_parser("summon-rescore",
                         help="RE-FRAME a stock summon's camera in place -- pose / orientation / roll "
                              "/ focal distance on its own camera blocks. Refuses any duration, any "
                              "frame word and any length change: the two clocks stay aligned")
    _add_summon_edit_args(srs, lane="rescore", suffix="rescore")
    srs.set_defaults(func=_cmd_summon_rescore)

    srt = sub.add_parser("summon-retime",
                         help="RETIME a stock summon in place -- make one phase of its cinematic "
                              "longer or shorter. Moves the effect program, the sequence, the "
                              "camera's frame words and the text Sequence.seq together; `clocks` "
                              "lists the phases that can be retimed and names what stops the rest")
    _add_summon_edit_args(srt, lane="retime", suffix="retime")
    srt.add_argument("--machine", default=None,
                     help="scaffold: the program image whose phase to retime, e.g. c0 (see `clocks`)")
    srt.add_argument("--state", type=int, default=None,
                     help="scaffold: the state number of the phase to retime (see `clocks`)")
    srt.add_argument("--brief", action="store_true",
                     help="plan/build/deploy: print each gate's title only, and the detail of any "
                          "gate that failed")
    srt.set_defaults(func=_cmd_summon_retime)

    imf = sub.add_parser("image-field",
                         help="EXPERIMENTAL: synthesize a walkable FF9 field from an image + a hand-traced "
                              "floor polygon (Pillow-only; the floor is un-projected into a walkmesh)")
    imf.add_argument("image", help="the source image (becomes the painted background)")
    imf.add_argument("--floor", default=None,
                     help="the floor outline as canvas-pixel points 'cx,cy cx,cy ...' (384x448, top-left, "
                          "Y-down; >=3 points, below the horizon); omit and use --trace to click-trace it")
    imf.add_argument("--trace", action="store_true",
                     help="emit a self-contained click-to-trace HTML page (the exact canvas crop + a pitch-"
                          "linked horizon line) instead of building; it prints the ready image-field command")
    imf.add_argument("--auto-floor", dest="auto_floor", action="store_true",
                     help="detect the floor polygon from the image (seeded region grow from the bottom-"
                          "centre; needs numpy; refuses when unsure). Combine with --trace to pre-load the "
                          "tracer with the detected polygon for hand refinement")
    imf.add_argument("--out", default=None,
                     help="output project dir (writes <name>.field.toml + walkmesh.obj + art/; with --trace, "
                          "where trace.html goes — default: next to the image)")
    imf.add_argument("--name", default="PICTURE", help="field name / project stem (default PICTURE)")
    imf.add_argument("--id", type=int, default=None,
                     help="field id to stamp in the toml (default: the next free custom id this install "
                          "has not registered, never the shared test slot 4003)")
    imf.add_argument("--pitch", type=float, default=26.0,
                     help="camera downward pitch in degrees (default 26; FF9 room band 6-48)")
    imf.add_argument("--fov", type=float, default=42.0, help="horizontal FOV (default 42)")
    imf.add_argument("--distance", type=float, default=3000.0,
                     help="camera distance (default 3000; smaller = closer/larger floor)")
    imf.add_argument("--foreground", action="append", default=None,
                     help="a near-occluder cut-out PNG: a copy of the image (or of the 384x448 frame) with "
                          "everything but the object erased to transparent; repeatable. Bare path = always in "
                          "front of the actor; 'path@cx,cy' anchors it at its floor-contact canvas pixel so "
                          "occlusion flips there (walk in front = actor on top, walk behind = occluded)")
    imf.add_argument("--gateway", action="append", default=None,
                     help="an exit zone 'to[,entrance]@cx,cy;cx,cy;cx,cy;cx,cy' (repeatable): a 4-corner "
                          "quad in canvas pixels sending the player to field 'to'; corners 0-1 become the "
                          "walk-out edge. Un-projected through the same camera as --floor")
    imf.add_argument("--event-zone", dest="event_zone", action="append", default=None,
                     help="a walk-in message zone 'message@cx,cy;cx,cy;cx,cy;cx,cy' (repeatable), same "
                          "canvas-pixel frame as --floor")
    imf.add_argument("--force", action="store_true",
                     help="discard hand-authored content in an existing project instead of merging "
                          "it (a re-run normally preserves every table the generator does not own)")
    imf.add_argument("--trace-session", dest="trace_session", default=None,
                     help="a short token (letters, digits, '-', '_') stamped into walkmesh.obj; the "
                          "Workspace Trace tab writes the same token into its .trace.json, so a "
                          "reopen can tell whether that record is the session this field was built "
                          "from")
    imf.set_defaults(func=_cmd_image_field)

    mp = sub.add_parser("model-preview",
                        help="software-render a model to a PNG still (textured, posed at its stand clip) -- no Blender")
    mp.add_argument("model", help="GEO name or model id to render, e.g. GEO_MAIN_F0_VIV or 8 (see `models`)")
    mp.add_argument("--out", default=None, help="output .png path (default: <model>.png in the current dir)")
    mp.add_argument("--size", type=int, default=256, help="image size in px (square; default 256)")
    mp.add_argument("--yaw", type=float, default=30.0, help="turntable angle in degrees (default 30: a 3/4 view)")
    mp.add_argument("--pitch", type=float, default=12.0, help="look-down angle in degrees (default 12)")
    mp.add_argument("--rest", action="store_true",
                    help="render the raw rest pose instead of frame 0 of the model's stand clip")
    mp.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    mp.set_defaults(func=_cmd_model_preview)

    mr = sub.add_parser("model-reskin",
                        help="the cheapest model edit: export a model's textures, or deploy edited PNGs "
                             "as a loose reskin (no Blender, no FBX, no DLL)")
    mr.add_argument("model", help="GEO name or model id to reskin, e.g. GEO_MAIN_F0_VIV or 8 (see `models`)")
    mr.add_argument("--export-textures", metavar="DIR", default=None,
                    help="write the model's pristine textures as editable {stem}.png files into DIR")
    mr.add_argument("--texture", metavar="PNG", nargs="+", default=None,
                    help="edited PNG file(s) to ship -- each must KEEP its {stem}.png name")
    mr.add_argument("--deploy", metavar="MODFOLDER", default=None,
                    help="mod folder to write the reskin into (the model's own override dir)")
    mr.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    mr.set_defaults(func=_cmd_model_reskin)

    mdp = sub.add_parser("model-deployed",
                         help="list (or revert) a mod folder's loose model overrides / reskins / mints / "
                              "anim overrides -- the read side of the write-only override system")
    mdp.add_argument("mod_folder", help="the mod folder to scan, e.g. <game>/FF9CustomMap")
    mdp.add_argument("--revert", type=int, metavar="ID", default=None,
                     help="delete the deployed entry at this model id (a mint also loses its 3DModel line)")
    mdp.add_argument("--kind", choices=["override", "reskin", "mint", "anims", "mint-directive"],
                     default=None, help="disambiguate --revert when an id has several entry kinds")
    mdp.set_defaults(func=_cmd_model_deployed)

    pa = sub.add_parser("playable-anims",
                        help="the Blender edit loop for a 13th character's custom_battle_anims animset -- route "
                             "edited donor clips onto the character's OWN minted animset (donor untouched)")
    pa.add_argument("field", help="the field.toml carrying the [[playable]] custom_battle_anims block")
    pa.add_argument("--export", metavar="GLB", default=None,
                    help="export the DONOR battle model + its animset to this .glb for Blender, with each Action "
                         "NAMED by its battle motion ('23_attack', '27_cast') instead of a raw clip key")
    pa.add_argument("--edit", metavar="GLB", default=None,
                    help="a Blender-edited .glb (from --export) to route onto the character's animset. Omit "
                         "both --export/--edit for INFO (the whole loop + the motion->key table).")
    pa.add_argument("--deploy", metavar="MODFOLDER", default=None,
                    help="mod folder to write the character's Animations/<mintId>/ animset into (with --edit)")
    pa.add_argument("--name", default=None,
                    help="the [[playable]] name, if the field defines more than one custom_battle_anims character")
    pa.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    pa.set_defaults(func=_cmd_playable_anims)

    # registers `music-list` and `sfx-list` -- the names are f-string-built, so a literal grep
    # for either verb finds only the help text that cites them, never this call site.
    for _snd, _label in (("music", "music"), ("sfx", "SFX")):
        sl = sub.add_parser(f"{_snd}-list", help=f"list {_label} song-id -> ResourceID (what audio-import replaces)")
        sl.add_argument("--filter", default=None, help="substring or exact-id filter")
        sl.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
        sl.set_defaults(func=_cmd_sound_list, kind=_snd)

    ai = sub.add_parser("audio-import",
                        help="import a custom MUSIC/SFX track (Ogg Vorbis): REPLACE an id or MINT a new one -- DLL-free")
    ai.add_argument("input", help="source audio (wav/mp3/ogg/flac/...) -- transcoded to Ogg Vorbis")
    _tgt = ai.add_mutually_exclusive_group(required=True)
    _tgt.add_argument("--song", type=int, help="REPLACE this existing id (see `music-list`/`sfx-list`)")
    _tgt.add_argument("--new-song", action="store_true",
                      help="MINT a NEW id (add a track, don't swap); id auto-picked (>=1000) unless --id. Trigger "
                           "it with a field's [music] song = <id>")
    ai.add_argument("--id", type=int, default=None, help="the id to mint at (with --new-song; default: auto-pick)")
    ai.add_argument("--kind", choices=["music", "sfx"], default="music", help="music (default) or sfx")
    ai.add_argument("--loop-start", type=int, default=None,
                    help="loop start SAMPLE (music auto-loops the whole track if omitted; ignored for sfx)")
    ai.add_argument("--loop-end", type=int, default=None, help="loop end SAMPLE")
    ai.add_argument("--quality", type=int, default=6, help="libvorbis quality 0-10 (default 6)")
    ai.add_argument("--no-set-priority", action="store_true",
                    help="don't touch Memoria.ini -- you must set [Audio] PriorityToOGG=1 yourself or the "
                         "bundled track wins")
    ai.add_argument("--deploy", metavar="MODFOLDER", default=None, help="mod folder to write the override into")
    ai.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    ai.set_defaults(func=_cmd_audio_import)

    ax = sub.add_parser("audio-export",
                        help="write one of the game's sounds out as a plain .ogg (edit it, then audio-import)")
    ax.add_argument("id", type=int, help="the sound's id (see `music-list` / `sfx-list`)")
    ax.add_argument("--kind", choices=["music", "sfx", "stream", "movie"], default="music",
                    help="music (default), sfx, stream (ambience / vocals) or movie (FMV audio)")
    ax.add_argument("--out", default=None, help="the .ogg to write (default: <file name>.ogg here)")
    ax.add_argument("--mod-folder", default=None,
                    help="export this mod folder's replacement of the sound, when it has one")
    ax.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    ax.set_defaults(func=_cmd_audio_export)

    bb = sub.add_parser("battle-build", help="compile a battle.toml into a Memoria mod (custom battle map)")
    bb.add_argument("battle", nargs="+", help="one or more battle.toml files")
    bb.add_argument("--out", default="dist", help="output mod folder (default: ./dist)")
    bb.add_argument("--mod-name", default="FF9CustomMap", help="mod name / InstallationPath")
    bb.add_argument("--author", default="", help="mod author")
    bb.add_argument("--description", default="", help="mod description")
    bb.add_argument("--game", default=argparse.SUPPRESS,
                    help="FF9 install dir (only needed for an enemy re-skin `[[scene.enemy]] model =`, which "
                         "reads a donor model from the install; default: $FF9_GAME_PATH / common Steam paths)")
    bb.set_defaults(func=_cmd_battle_build)

    bdp = sub.add_parser("battle-deploy",
                         help="build a battle.toml and deploy it REVERSIBLY into a live mod folder (custom battle "
                              "map / minted scene); writes a revert script")
    bdp.add_argument("battle", help="path to a battle.toml")
    bdp.add_argument("--mod-folder", default=None,
                     help="mod folder under the FF9 install to deploy into (default: $FF9_MOD_FOLDER, else "
                          ".ff9deploy.toml's mod_folder, else where the game takes this battle from now, else where it has "
                          "the rooms of the campaign that lists it, else FF9CustomMap)")
    bdp.add_argument("--trigger-field", type=int, default=None, metavar="N",
                     help="also repoint deployed field N's random encounter at the minted scene (reversible)")
    bdp.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    modlist.add_flag(bdp)
    bdp.set_defaults(func=_cmd_battle_deploy)

    bl = sub.add_parser("battle-list",
                        help="list real FF9 battle backgrounds available to fork (needs UnityPy)")
    bl.add_argument("pattern", nargs="?", default=None, help="substring filter (e.g. b013)")
    bl.add_argument("--scenes", action="store_true",
                    help="list battle SCENE names (mint donors, e.g. EF_R007) instead of map names")
    bl.set_defaults(func=_cmd_battle_list)

    bac = sub.add_parser("battle-actions",
                         help="list the shared PLAYER abilities (Actions.csv) + the scriptId formula catalog")
    bac.add_argument("-f", "--filter", help="only show actions whose name contains this")
    bac.add_argument("--script-ids", action="store_true",
                     help="dump the scriptId->formula catalog (the data-vs-DLL boundary)")
    bac.set_defaults(func=_cmd_battle_actions)

    we = sub.add_parser("world-extract",
                        help="extract an overworld block's terrain mesh (geometry + per-tile ids) -- Path C "
                             "geometry-edit foundation (needs UnityPy)")
    we.add_argument("--disc", type=int, default=1, help="world disc: 1 or 4 (default 1)")
    we.add_argument("--block", type=int, nargs=2, metavar=("X", "Y"),
                    help="block grid coords to extract, e.g. --block 3 7")
    we.add_argument("--lod", default="0_1", help="LOD dir (0_1 = the walkmesh form, default; 0_2 = far LOD)")
    we.add_argument("--list", action="store_true",
                    help="list the disc's terrain blocks instead of extracting one")
    we.add_argument("--out", help="output dir for the .obj + .mapids.json (default: current dir)")
    we.set_defaults(func=_cmd_world_extract)

    wd = sub.add_parser("world-deploy",
                        help="deploy an (optionally reshaped) overworld block/region as loose .ff9mesh override(s) "
                             "(needs the WorldMeshOverride engine patch)")
    wd.add_argument("--block", type=int, nargs=2, metavar=("X", "Y"),
                    help="a single block, e.g. --block 3 7 (faithful copy / lift / spike / a small local hill)")
    wd.add_argument("--cluster", type=int, nargs=4, metavar=("XMIN", "YMIN", "XMAX", "YMAX"),
                    help="a rectangular block span; its centre seeds a reshape (deployed as-is for --lift/--spike)")
    wd.add_argument("--disc", type=int, default=1, help="world disc: 1 or 4 (default 1)")
    wd.add_argument("--lod", default="0_1", help="LOD dir (default 0_1, the walkmesh form)")
    wd.add_argument("--mod-folder", required=True,
                    help="the stacked FolderNames mod folder to deploy into (e.g. FF9CustomMap)")
    # purposeful reshaping (seam-continuous; auto-redeploys every block the radius touches)
    wd.add_argument("--hill", type=float, default=0.0,
                    help="raise a smooth HILL of this peak height (world units), e.g. --hill 24")
    wd.add_argument("--crater", type=float, default=0.0,
                    help="sink a smooth CRATER of this depth (world units)")
    wd.add_argument("--flatten", action="store_true", help="flatten the region to a plateau/clearing")
    wd.add_argument("--height", type=float, default=None,
                    help="target height for --flatten (default: the region's mean height)")
    wd.add_argument("--radius", type=float, default=96.0,
                    help="reshape radius in world units (default 96 = 1.5 blocks)")
    wd.add_argument("--center", type=float, nargs=2, metavar=("WX", "WZ"),
                    help="reshape centre in world XZ (default: the --block/--cluster centre)")
    wd.add_argument("--falloff", choices=["smooth", "gauss", "cone"], default="smooth",
                    help="reshape falloff shape (default smooth = creaseless smoothstep dome)")
    wd.add_argument("--no-normals", action="store_true",
                    help="skip the smooth-normal recompute after a reshape (leaves stale shading)")
    wd.add_argument("--allow-entrances", action="store_true", help=_ALLOW_ENTRANCES_HELP)
    # diagnostics (single-vertex / whole-block, no auto-expand -- the override-mechanism proofs)
    wd.add_argument("--spike", type=float, default=0.0,
                    help="[diag] raise the centre vertex by N units (tears on the unindexed mesh, so it needs "
                         "--allow-tear; a hook test)")
    wd.add_argument("--lift", type=float, default=0.0,
                    help="[diag] raise the WHOLE block(s) by N units -- an unmistakable plateau (tears every seam it "
                         "moves, so it needs --allow-tear)")
    wd.add_argument("--form", type=int, choices=[1, 2], default=1,
                    help=_FORM_HELP + " (with --hill/--crater/--flatten; it runs world-terrain's reshape, so its "
                                      "one-way-wall gate applies)")
    wd.add_argument("--allow-tear", action="store_true",
                    help="[diag] deploy a --lift/--spike that tears seam welds anyway (refused by default: a slit, a "
                         "one-way wall, and round a town's walkable floor a shaft the player cannot climb out of)")
    wd.add_argument("--skip-mirror", action="store_true",
                    help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    _add_fresh_args(wd, "reshape")
    wd.set_defaults(func=_cmd_world_deploy)

    wl = sub.add_parser("world-locate",
                        help="decode which overworld cells/blocks lead to which field -- the entrance dispatch "
                             "(cell trigger -> Byte[39] case -> Field), with ScenarioCounter branches + navipos "
                             "landmark naming (the reliable place->blocks map)")
    wl.add_argument("--case", "--area", dest="case", type=int,
                    help="show only this dispatch case (Map.Byte[39]; --area is the deprecated pre-census spelling "
                         "-- the case never was the tile IDALL area)")
    wl.add_argument("--block", type=int, nargs=2, metavar=("X", "Y"),
                    help="show the entrance trigger(s) whose cells sit in this block")
    wl.add_argument("--field", type=int, help="show which cases/cells lead to this destination field id")
    wl.set_defaults(func=_cmd_world_locate)

    wr = sub.add_parser("world-retarget",
                        help="edit a world tile's IDALL (tangent.x): topograph = WALKABILITY/terrain (in-game "
                             "proven); event/area = trigger flag only -- a real entrance needs a world .eb entry")
    wr.add_argument("--block", type=int, nargs=2, metavar=("X", "Y"), required=True,
                    help="the block to edit (pick with world-locate)")
    wr.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wr.add_argument("--lod", default="0_1", help="LOD dir (default 0_1)")
    wr.add_argument("--mod-folder", required=True, help="the stacked FolderNames mod folder to deploy into")
    wr.add_argument("--area", type=int, help="set the tile's IDALL area bits -- NOT the dispatch key (the "
                                             "destination comes from the cell's dispatcher trigger; see "
                                             "world-locate / world-entrance), but NOT cosmetic: it picks the "
                                             "encounter zone, camera place, the area-12 lock, weather, the "
                                             "location labels and the beach search")
    wr.add_argument("--event", type=int, choices=[0, 1, 2, 3],
                    help="set the event-trigger bits (0=land, 1-3=fires WorldEvent) -- NOTE: bits alone do NOT make "
                         "a working entrance; the destination is a world .eb entry keyed to the cell")
    wr.add_argument("--topograph", type=int, help="set the topograph/terrain type (default: keep each tile's own)")
    wr.add_argument("--center", type=float, nargs=2, metavar=("WX", "WZ"),
                    help="limit to tiles within --radius of this world XZ (default: the whole block)")
    wr.add_argument("--radius", type=float, help="region radius in world units around --center")
    wr.add_argument("--only-entrances", action="store_true",
                    help="only retarget tiles that ALREADY carry an entrance (re-point, don't create)")
    wr.add_argument("--skip-mirror", action="store_true",
                    help="don't auto-mirror the written override to Disc4 (THE DISC-4 GAP; default: mirror)")
    _add_fresh_args(wr, "retarget")
    wr.set_defaults(func=_cmd_world_retarget)

    wme = sub.add_parser("world-mesh-export",
                         help="export a block Object/Terrain sub-mesh to OBJ for Blender mesh surgery (splice a "
                              "multi-block building, reshape, or model new) -- UVs+normals preserved, world coords")
    wme.add_argument("--block", type=int, nargs=2, metavar=("X", "Y"), action="append", required=True,
                     help="a block to export; repeatable -- e.g. --block 20 10 --block 19 10 to splice a multi-block structure")
    wme.add_argument("--part", choices=["object", "terrain", "all"], default="object",
                     help="object = buildings/structures (default); terrain = ground/walkmesh; all = every carried "
                          "part (terrain + beach/sea ring + object) with per-part materials")
    wme.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wme.add_argument("--lod", default="0_1", help="LOD dir (default 0_1)")
    wme.add_argument("--out", required=True, help="output .obj path")
    wme.add_argument("--mod-folder", default=None, dest="mod_folder",
                     help="DEPLOYED-INSPECTION mode: read each block through the deployed stack (this mod folder's "
                          "loose .ff9mesh overrides, pristine p0data as fallback) so the export shows what the "
                          "engine will actually LOAD -- kit output included. Read-only. Writes a sidecar .mtl: the "
                          "real extracted atlas for terrain/object, colour-coded flat materials for the beach/sea "
                          "ring parts (the ring ladder reads at a glance)")
    wme.set_defaults(func=_cmd_world_mesh_export)

    wmb = sub.add_parser("world-mesh-build",
                         help="rebuild an edited OBJ into a block's loose .ff9mesh override + deploy (Object = a "
                              "building; the per-triangle IDALL is stamped uniformly -- topo 59 = impassable)")
    wmb.add_argument("obj", help="the edited .obj exported from Blender")
    wmb.add_argument("--into-block", type=int, nargs=2, metavar=("X", "Y"), required=True,
                     help="the TARGET block whose local frame + override path the mesh is written into")
    wmb.add_argument("--part", choices=["object"], default="object",
                     help="object = buildings/structures. The TERRAIN rebuild lane is CLOSED (audit rec 15): the "
                          "OBJ round-trip cannot carry per-triangle IDALL, so a rebuilt terrain would wear one "
                          "uniform walk/event id -- reshape with `world-terrain`, carry with `world-transplant`, "
                          "or sculpt with `world-mountain`/`world-forest`/`world-hill` instead (exporting terrain "
                          "to LOOK at it is still fine)")
    wmb.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wmb.add_argument("--lod", default="0_1", help="LOD dir (default 0_1)")
    wmb.add_argument("--topograph", type=int, default=59,
                     help="topograph stamped on every triangle's IDALL (default 59 = the stock impassable structure "
                          "type; a building blocks on-foot)")
    wmb.add_argument("--idall", type=int, metavar="N",
                     help="stamp this RAW 16-bit IDALL on every triangle instead of encoding --topograph -- the only "
                          "way to set the area/flags bit-fields. Pass 4078 (0x0FEE) for a RENDER-ONLY marker: "
                          "WMPhysics skips 4078/4088/2040, so the mesh is walk-through and cannot shadow an entrance "
                          "trigger (a spawn/arrive sky-cast still hits it -- keep marker tris clear of those)")
    wmb.add_argument("--mod-folder", required=True, help="the stacked FolderNames mod folder to deploy into")
    wmb.add_argument("--at", type=float, nargs=2, metavar=("WX", "WZ"),
                     help="place the mesh's XZ centre at this WORLD spot (so you can MODEL AT THE ORIGIN in Blender "
                          "and drop it here); omit to treat the OBJ as already world-positioned")
    wmb.add_argument("--seat", action="store_true",
                     help="drop the mesh so its lowest point rests on the terrain surface at --at (auto-ground)")
    wmb.add_argument("--keep-block", action="store_true",
                     help="merge with the block's STOCK structures (keep e.g. the town already there) instead of "
                          "replacing them")
    wmb.add_argument("--texture", action="store_true",
                     help="stamp real atlas tiles onto UV-less new faces (a Blender model without UVs, or the "
                          "solid_base hull a world-entrance toml asks for) from the learned palette -- so they "
                          "render textured, not [0,0] white")
    wmb.add_argument("--tile", metavar="TOPO:VARIANT",
                     help="force ONE specific atlas tile on all new faces (e.g. 52:0 = a castle wall); pick it from "
                          "`world-atlas-catalog`. Implies --texture")
    wmb.add_argument("--tile-uv", metavar="Umin,Vmin,Umax,Vmax",
                     help="stamp a CUSTOM UV rect on all new faces -- the region a NEW tile you painted via "
                          "`world-atlas-add-tile` occupies (T3)")
    wmb.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override to Disc4 (THE DISC-4 GAP; default: mirror)")
    wmb.set_defaults(func=_cmd_world_mesh_build)

    wtp = sub.add_parser("world-texture-palette",
                         help="inspect the learned overworld atlas UV palette (topograph -> real donor tiles) that "
                              "`world-mesh-build --texture` stamps onto new geometry")
    wtp.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wtp.add_argument("--part", choices=["terrain", "object"], default="terrain")
    wtp.add_argument("--max-blocks", type=int, default=24, help="how many real blocks to sample (default 24)")
    wtp.add_argument("--no-cache", action="store_true", help="force a fresh scan instead of the cached palette")
    wtp.set_defaults(func=_cmd_world_texture_palette)

    wax = sub.add_parser("world-atlas-extract",
                         help="extract the shared overworld texture atlas (terrain/object) to a PNG for previewing "
                              "or repainting -- by default the atlas the ENGINE renders (mod-stack resolved)")
    wax.add_argument("--part", choices=["terrain", "object"], default="terrain")
    wax.add_argument("--out", required=True, help="output PNG path")
    wax.add_argument("--source", choices=["engine", "bundle"], default="engine",
                     help="'engine' (default) = the atlas the game renders, resolved like SearchAssetOnDisc across "
                          "the Memoria.ini FolderNames stack (e.g. Moguri's HD atlas); "
                          "'bundle' = the vanilla 1024x1024 p0data atlas")
    wax.set_defaults(func=_cmd_world_atlas_extract)

    wac = sub.add_parser("world-atlas-catalog",
                         help="render a visual tile CATALOG (each topograph's real donor tiles as labeled thumbnails) "
                              "so you can pick a texture by eye for `world-mesh-build --tile`")
    wac.add_argument("--part", choices=["terrain", "object"], default="terrain")
    wac.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wac.add_argument("--per-topo", type=int, default=8, help="thumbnails per topograph row (default 8)")
    wac.add_argument("--out", required=True, help="output PNG (contact sheet) path")
    wac.set_defaults(func=_cmd_world_atlas_catalog)

    war = sub.add_parser("world-atlas-reskin",
                         help="deploy a repainted atlas PNG as a no-DLL HD reskin (T2): same UV layout, new pixels")
    war.add_argument("png", help="the repainted atlas PNG (the size you extracted it at -- 1024x1024 vanilla, larger under an HD stack -- same tile layout)")
    war.add_argument("--part", choices=["terrain", "object"], default="terrain")
    war.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to deploy into")
    war.set_defaults(func=_cmd_world_atlas_reskin)

    wtr = sub.add_parser("world-terrain",
                         help="reshape WALKABLE overworld terrain -- raise/lower/flatten a hill or a ridge/valley by "
                              "deforming the ground across every block it touches (seamless): the deployed override where there is one, "
                              "else stock. Shows after a world reload (~ -> Go -> Reload overworld on a state, or enter any "
                              "field and come back); the first files in a new mod folder need one relaunch.")
    wtr.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to deploy into")
    wtr.add_argument("--radius", type=float, required=True, help="reshape radius (world units)")
    _shape = wtr.add_mutually_exclusive_group(required=True)
    _shape.add_argument("--at", "--center", metavar="X,Z", action=_PairArg, pair=float,
                        help="a radial hill/crater centre (world XZ)")
    _shape.add_argument("--ridge", type=float, nargs=4, metavar=("X0", "Z0", "X1", "Z1"),
                        help="a ridge/valley along the world-XZ segment (X0,Z0)->(X1,Z1)")
    _op = wtr.add_mutually_exclusive_group(required=True)
    _op.add_argument("--raise", dest="raise_h", type=float, metavar="H", help="raise by H (a hill / ridge)")
    wtr.add_argument("--target-disc", type=int, default=None, help="deploy the produced overrides into THIS disc's namespace instead of --disc's. Unlike the other split verbs the READ moves too: a synthetic world has no pristine tree, so its land is read back from the already-deployed override there and a block without one is skipped as sea. Use 9 for a Path D synthetic world.")
    _op.add_argument("--lower", type=float, metavar="H", help="lower by H (a crater / valley)")
    _op.add_argument("--flatten", action="store_true", help="flatten toward --height (default the local mean); radial")
    wtr.add_argument("--height", type=float, help="with --flatten: the target Y (default = the local mean)")
    wtr.add_argument("--falloff", default="smooth", help="edge falloff (default smooth)")
    wtr.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wtr.add_argument("--dry-run", action="store_true", help="report the blocks it would reshape, write nothing")
    wtr.add_argument("--report-json", default=None, metavar="PATH",
                     help="also write the verdict as JSON (what it moved, or which gate refused and where)")
    wtr.add_argument("--allow-steep", action="store_true", dest="allow_steep",
                     help="permit ONE-WAY WALLS: an edge the edit makes unclimbable on ground the walker "
                          "can enter (he climbs at most 2.34375u per 0.4375u step -- ~79.4 deg on a longer "
                          "edge -- and 1.171875u from canopy). Such faces are walkable DOWN but not up -- a "
                          "pit with them soft-locks the player -- so the reshape refuses without this flag. "
                          "Walls already in stock (town walls, cliffs) and rock tiles never refuse. An edge "
                          "the edit steepens past 28.6 deg (the grass-look p99) prints a stretch warning.")
    wtr.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wtr.add_argument("--seam-taper", type=float, default=None, metavar="U",
                     help="every Terrain vertex shared with another part (sea, beach, river, Object) is HELD, so "
                          "the edit cannot tear a seam; the land fades in over this many units from those seams "
                          "(default 4, one lattice step; 0 = a hard hold, which can leave a near-vertical lip)")
    wtr.add_argument("--allow-entrances", action="store_true", help=_ALLOW_ENTRANCES_HELP)
    wtr.add_argument("--form", type=int, choices=[1, 2], default=1, help=_FORM_HELP)
    wtr.add_argument("--when", default=None,
                     help="with --form 2: make every cell the edit reaches switch with the story on this NCalc "
                          "condition (as in Environment.txt), writing each cell's Form.txt once the edit has passed "
                          "its gates, on disc 4 too -- story terrain in one call (custom engine, patch s92). e.g. "
                          "\"(GetEventGlobalByte(1089) & 1) != 0\" (story flag 8712) or \"ScenarioCounter >= 6000\". "
                          "A cell armed already must hold the same condition")
    _add_fresh_args(wtr, "reshape")
    wtr.set_defaults(func=_cmd_world_terrain)

    wrc = sub.add_parser("world-reclaim",
                         help="RECLAIM ocean cells as walkable LAND (Path D -- new continent): synthesize a flat, "
                              "textured, walkable terrain override per sea cell. Needs the custom engine; relaunch.")
    wrc.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to deploy into")
    wrc.add_argument("--target-disc", type=int, default=None, help="deploy the produced overrides into THIS disc's namespace instead of --disc's. --disc stays the READ disc (which stock tree real bytes are borrowed from; only 1 or 4 exist). Use 9 for a Path D synthetic world, whose engine-side override namespace is deliberately disjoint from the real trees.")
    wrc.add_argument("--all-sea-target", action="store_true", help='the target grid is ALL SEA (a blank Path D world), so skip the open-ocean/real-land probes that read the unrelated real disc. Do NOT pass this for an s75 CLONE target -- a clone carries the stock IsSea pattern, so those probes are correct there and must keep running.')
    wrc.add_argument("--cells", required=True,
                     help="sea cells to reclaim: 'x,y;x,y' (e.g. '2,5;3,5') or a range 'x0-x1,y0-y1' (a landmass). "
                          "Grid is 24x20; a lone cell is an island, a contiguous run bridges from the coast.")
    wrc.add_argument("--profile", choices=["island", "flat", "cliff"], default="island",
                     help="'island' (default) = grass plateau ramping to a sand beach ring; 'cliff' = rolling land top "
                          "dropping via a STEEP near-vertical ROCK WALL to the waterline (FAITHFUL to 208 real cliffs: "
                          "~73deg, arc-length rock UVs); 'flat' = a bare slab of one --topograph")
    wrc.add_argument("--height", type=float, default=None,
                     help="land Y: plateau/wall height (default island 6 / cliff 3.2 ~ real interior-land Y) or flat-slab Y (default 0)")
    wrc.add_argument("--beach", type=float, default=None,
                     help="island shore ramp WIDTH in units (default 22 gentle) -- how far the drop slopes inland (island profile)")
    wrc.add_argument("--rim-run", type=float, default=None,
                     help="cliff wall RUN in units (default 1.0 -> ~73deg at height 3.2); smaller = steeper (cliff profile)")
    wrc.add_argument("--shore-topo", type=int, default=None,
                     help="island shore-edge terrain type (default 20 sand; 58 is on-foot BLOCKED)")
    wrc.add_argument("--area", type=int, default=None, metavar="N",
                     help="the ground's AREA bits 0-63 (encounter zone, camera, location name). Default: the area "
                          "of the walkable ground the cells join; out at open sea, 14, the safe road (no random "
                          "battles on kit ground with the s60 engine patch; reads \"Lindblum Plateau\")")
    wrc.add_argument("--topograph", type=int, default=0,
                     help="flat-profile terrain type (default 0 = plains; 49/58/59 are BLOCKED)")
    wrc.add_argument("--seg", type=int, default=10, help="tessellation per 64u block edge (default 10)")
    wrc.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wrc.add_argument("--dry-run", action="store_true", help="report the cells it would reclaim, write nothing")
    wrc.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wrc.add_argument("--allow-overwrite", action="store_true",
                     help="deploy even though the target cell(s) already hold another deploy's override "
                          "files. OFF by default: THE MOD-OVERWRITE GATE (world-transplant's 2026-07-15 "
                          "dunes-islet fix) refuses rather than silently replacing content this verb did "
                          "not write -- a stock-tree probe cannot see a prior mod deploy.")
    wrc.set_defaults(func=_cmd_world_reclaim)

    wct = sub.add_parser("world-coast",
                         help="FAITHFUL coast (Path D): place a REAL FF9 coastal block at ocean cells -- copies its "
                              "terrain + animated beach/sea/foam (via a Donor.txt sidecar). --list browses donors.")
    wct.add_argument("--target-disc", type=int, default=None, help="deploy the produced overrides into THIS disc's namespace instead of --disc's. --disc stays the READ disc (which stock tree real bytes are borrowed from; only 1 or 4 exist). Use 9 for a Path D synthetic world, whose engine-side override namespace is deliberately disjoint from the real trees.")
    wct.add_argument("--mod-folder", default=argparse.SUPPRESS,
                     help="the FolderNames mod folder to deploy into (default FF9CustomMap)")
    wct.add_argument("--cells", help="target ocean cells: 'x,y;x,y' or a range 'x0-x1,y0-y1'")
    wct.add_argument("--donor", help="the REAL coastal donor block 'dx,dy' to copy (e.g. 18,15; see --list)")
    wct.add_argument("--list", action="store_true", help="list real coastal donor blocks (with a beach) and exit")
    wct.add_argument("--all-coasts", action="store_true", help="with --list: include sea-fringed coasts, not just beaches")
    wct.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wct.add_argument("--dry-run", action="store_true", help="report what it would place, write nothing")
    wct.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wct.add_argument("--allow-overwrite", action="store_true",
                     help="deploy even though the target cell(s) already hold another deploy's override "
                          "files. OFF by default: THE MOD-OVERWRITE GATE (world-transplant's 2026-07-15 "
                          "dunes-islet fix) refuses rather than silently replacing content this verb did "
                          "not write -- a stock-tree probe cannot see a prior mod deploy.")
    wct.set_defaults(func=_cmd_world_coast)

    wrr = sub.add_parser("world-rim-retile", help=(
        "terminate a carried island's cropped shallow ring: re-tile its rim with the "
        "DONOR'S OWN Wang transition tiles (harvested verbatim, never synthesized)"))
    wrr.add_argument("--mod-folder", required=True)
    wrr.add_argument("--cells", required=True,
                     help="the DEPLOYED target cells: 'x,y;x,y' or a range 'x0-x1,y0-y1'")
    wrr.add_argument("--donor", required=True,
                     help="the carry's donor anchor 'dx,dy' -- the verbatim tile vocabulary")
    wrr.add_argument("--size", default="1x1", help="the donor rect NXxNY (default 1x1)")
    wrr.add_argument("--disc", type=int, default=1, help="the READ disc for the donors")
    wrr.add_argument("--target-disc", type=int, default=None,
                     help="the disc the island is DEPLOYED in (e.g. 9 for Path D)")
    wrr.add_argument("--dry-run", action="store_true")
    wrr.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wrr.set_defaults(func=_cmd_world_rim_retile)

    wtp = sub.add_parser("world-transplant",
                         help="VERBATIM island transplant: carry a complete real coastal block (land + beach + "
                              "the full Wang'd ocean, every sub-mesh) to a custom ocean cell, with a 0-mod-4 "
                              "in-cell shift + 90-degree rotation -- fully verbatim, offline-gated (placement "
                              "census + weld audit). Needs the custom engine; relaunch.")
    wtp.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to deploy into")
    wtp.add_argument("--cell", required=True, metavar="BX,BY", help="target ocean cell (grid 24x20)")
    wtp.add_argument("--donor", required=True, metavar="DX,DY",
                     help="the real donor block to carry; 7,17 is the proven beach island "
                          "(world-coast --list browses coastal donors). With --size, the donor RECT's "
                          "min-x,min-y anchor cell.")
    wtp.add_argument("--size", default="1x1", metavar="NXxNY",
                     help="carry a MULTI-CELL donor rect of NXxNY blocks as ONE rigid assembly (e.g. 2x1 = a "
                          "real 2-block landmass); --cell anchors the target rect (swaps to NYxNX under rot "
                          "90/270), each target cell gets its own overrides + Donor.txt sidecar, interior "
                          "borders re-partition watertight. Default 1x1 = the proven single-cell path.")
    wtp.add_argument("--rot", type=int, default=0, choices=(0, 90, 180, 270),
                     help="rotate about the cell (with --size: the region) centre -- 90-degree multiples keep "
                          "the 4u tile lattice (and the Wang ocean) fully verbatim (default 0)")
    wtp.add_argument("--grow-cut", default=None, metavar="X[,X..]",
                     help="RowInsert GROWTH cuts at these DONOR-frame x lattice lines (comma-separated; each "
                          "census-clean per `cut_census` -- straddle-0, no component risks). Each cut inserts "
                          "one 4u column: everything east shifts +4 and the vacated column is filled per the "
                          "learned tile laws. Composes with --size (a region cut's shift crosses interior "
                          "borders and its fill spans rows); REGION lines are census-validated here and any "
                          "empty-cell boundary fills (certified open water) are wired automatically -- a "
                          "clean pure-water line is a legal SLIDE cut. Growth eats the land margin -- "
                          "usually needs --land-margin 0.")
    wtp.add_argument("--grow-cut-z", default=None, metavar="Z[,Z..]",
                     help="z-axis growth cuts at these DONOR-frame z lattice planes (negative values -- "
                          "use --grow-cut-z=-384 form; census `cut_census axis='z'`). Each cut inserts one "
                          "4u ROW: everything SOUTH shifts -4 and the vacated row is filled per the same "
                          "tile laws (the exact-rotation adapter over the proven x-cut). Composes with "
                          "--grow-cut; region lines are census-validated + boundary fills auto-wired.")
    wtp.add_argument("--cliff-bump", default=None, metavar="X0,Z0:X1,Z1:D",
                     help="CLIFF-COAST MORPH rung 1 (in-game proven 2026-07-09): bow the cliff-base outline "
                          "run between the two DONOR-frame endpoints seaward by a sin^2 profile of depth D "
                          "(units; the conforming envelope is ~2.5 -- a depth that would fold a waterline "
                          "tile is refused offline). Land UVs drag; water re-evaluates through its own tile "
                          "map (no caustic stretch). Needs a pure-sea4 shore (the cliff seam law).")
    wtp.add_argument("--cliff-headland", default=None, metavar="X0,Z0:X1,Z1:D",
                     help="CLIFF-COAST MORPH rung 2 (in-game proven 2026-07-09): rebuild the window's wall "
                          "over a sin^2-pushed outline of depth D as a structural PROMONTORY -- one inserted "
                          "wall column per gap (the window's gap count must be a multiple of 4, the "
                          "deterministic-U-ramp law), native lattice grass re-fill, sea zipped back to the "
                          "new outline. Every law gate (crack/grain/water-density/ledger) runs offline.")
    wtp.add_argument("--beach-bump", default=None, metavar="X0,Z0:X1,Z1:D",
                     help="the BEACH conforming bow (the beach frontier's rung 1): bow a sandy shore's "
                          "WATERLINE (beach1's seaward boundary -- every vert welded with sea2) by a sin^2 "
                          "profile of depth D (+ = seaward). Foam and wash drag together; the swash ribbon "
                          "breathes within the real 3.3-6.7u envelope (the RIBBON GATE refuses a bow that "
                          "pinches or overstretches it). Endpoints = two waterline verts (donor frame).")
    wtp.add_argument("--cliff-lobes", default=None, metavar="X0,Z0:X1,Z1:D1,D2,..",
                     help="COMPOSED morphs in ONE window: a piecewise profile of sin^2 lobes, one per "
                          "signed depth (+ = seaward headland, - = landward bay; '3.5,-5,6.5' = a bay "
                          "between two headlands). One reshape = walls, fills and sea zip continuous "
                          "across the lobes by construction. Every law gate applies to the whole "
                          "composition (reach, crack/grain with the ring-extension ladder, water "
                          "density, signed ledger).")
    wtp.add_argument("--cliff-bay", default=None, metavar="X0,Z0:X1,Z1:D",
                     help="the promontory's inward mirror: carve a structural BAY of depth D into the window "
                          "-- the wedge consumes grass (crease-footprint drops + native re-fill of the rim "
                          "ring), the rebuilt wall lines the cove, the sea zips landward over the vacated "
                          "wedge (beyond-the-shore zip tiles are translate-CLONES of the nearest real tile, "
                          "never raw extrapolation). Same laws + gates as the headland; a too-deep bay that "
                          "reaches a land component is refused offline.")
    wtp.add_argument("--excise", action="store_true",
                     help="drop every landmass whose LAND crosses the donor rect frame "
                          "and re-zip deep ocean over its footprint. Unlocks rects that "
                          "land-fit refuses solely because of a NEIGHBOURING mass -- the "
                          "usual disqualifier. v1 handles a bare land crumb; it refuses "
                          "(with the reason) when the crossing mass owns a shallow-water "
                          "ladder of its own")
    wtp.add_argument("--allow-mod-overwrite", action="store_true",
                     help="waive THE MOD-OVERWRITE GATE: by default a target data cell that "
                          "already holds override files in the mod folder REFUSES unless its "
                          "Donor.txt names this deploy's own sidecar donor (a re-deploy of the "
                          "same transplant). The stock real-target gate cannot see mod content "
                          "-- this one keeps a prior islet/transplant from being silently "
                          "replaced (the dunes-islet incident, 2026-07-15).")
    wtp.add_argument("--enforce-wang-carry", action="store_true", dest="enforce_wang_carry",
                     help="ENFORCE THE WANG-CARRY GATE (default report-only): FAIL the build when the "
                          "carried region's outer frame has a mid (Sea3) / mis-oriented Sea5 tile OR a "
                          "shallow (Sea1/Sea2) tile facing the open-ocean deep ring (a cropped-Wang hard "
                          "shallow|deep seam, no transition ring; stock abuts neither mid nor shallow "
                          "water to the deep ring). Use for a fresh mint onto known-deep ocean (every "
                          "frame edge is a crop); a coastal donor's own pre-existing shelf would false-"
                          "positive, so it stays opt-in until the donor-baseline subtraction lands.")
    wtp.add_argument("--allow-wang-seams", action="store_true", dest="allow_wang_seams",
                     help="waive THE WANG-CARRY GATE even when enforced (--enforce-wang-carry).")
    wtp.add_argument("--enforce-orphan-decals", action="store_true", dest="enforce_orphan_decals",
                     help="ENFORCE THE ORPHAN-DECAL GATE (default report-only): FAIL the build when "
                          "the carried region wears a transition-vocabulary decal (a grass|desert or "
                          "desert|dunes STRIPS fringe/straddle tile) without the neighbourhood "
                          "context that justifies it -- a same-cell straddle for rows 1/3, the "
                          "partner family within 2 cells for rows 0/2 -- or with a topo byte that "
                          "breaks its own decal group's measured norm. The comp[1] orphan-decal "
                          "class (studies/overworld-topography/GROUND-FAMILY-DECODE-2026-07-19.md "
                          "Round 10 + comp1_orphan_redress.py).")
    wtp.add_argument("--allow-orphan-decals", action="store_true", dest="allow_orphan_decals",
                     help="waive THE ORPHAN-DECAL GATE even when enforced (--enforce-orphan-decals).")
    wtp.add_argument("--enforce-texture-gates", action="store_true", dest="enforce_texture_gates",
                     help="ENFORCE THE TEXTURE + SEA GATES (default report-only): FAIL the build on "
                          "a zero-UV-area / bit-identical-UV Terrain tri above the 0.0005 ceiling "
                          "(the constant-UV stamp -- the flat-sheet stain the Rung-F UV arc spent 8 "
                          "in-game rounds removing), a ground tri whose UVs escape its own family's "
                          "catalogued mains rect (a transparent atlas gutter = white in game; NOTE "
                          "measured 2026-08-04 to false-positive on real DESERT region carries -- "
                          "its stock calibration covered grass mains), or a sea-plan violation. "
                          "Report-only stays the default; the dry-run headline now says WARN "
                          "honestly instead of CLEAN.")
    wtp.add_argument("--allow-texture-gates", action="store_true", dest="allow_texture_gates",
                     help="waive THE TEXTURE + SEA GATES even when enforced "
                          "(--enforce-texture-gates).")
    wtp.add_argument("--allow-tjunc", metavar="JSON", default=None, dest="allow_tjunc",
                     help="NAMED-exception list for THE T-JUNCTION DIFFERENTIAL gate (which "
                          "FAILS the build when the carry MINTS a vertex resting in the "
                          "interior of another face's edge -- a float32 hairline crack the "
                          "weld audit cannot see; the donor's own carried T-junctions are "
                          "inherited and pass). A JSON list in the study "
                          "tjunction_allowlist.json shape: entries with a vert_edge triple "
                          "[vert, edge_a, edge_b] in the coordinates the gate's new_at "
                          "reports, each with a written reason. Deliberately NOT a boolean "
                          "waiver -- a blanket tolerance trains people to ignore a red gate.")
    wtp.add_argument("--redress-orphans", action="store_true", dest="redress_orphans",
                     help="auto-fix every ORPHAN-DECAL GATE finding to the wearing side's plain "
                          "GROUNDS mains (assign_mains + ground_uv, the proven FIX-G shape: UV "
                          "always, topo only when the tri still carries the decal's own dedicated "
                          "fringe topo) IN MEMORY at build time, before any write. Changes output "
                          "bytes vs. a plain carry -- opt-in; a byte-identical re-run needs this "
                          "flag every time.")
    wtp.add_argument("--ground", default=None, metavar="FAMILY",
                     help="RETILE the carried block to another ground family by the byte-measured "
                          "TRANSLATION LAWS (grassland.GROUNDS + coastmorph.SAND_BANDS): ground "
                          "mains and the rock wall band shift by the family deltas, the sand band "
                          "re-pins onto the target's own pins (topo 31->32), beach1 foam relabels "
                          "(30->34, the texture is universal); geometry/heights/water stay "
                          "byte-verbatim. A donor texture class with no measured translation "
                          "REFUSES offline (path strips re-uv as target mains under a prescan "
                          "budget). Beach donors need a target with a measured sand family "
                          "(currently: desert). Composes with --size (the prescan mirrors the "
                          "region gather).")
    wtp.add_argument("--strips-rebuild", action="store_true",
                     help="the STRIP-BAND identity rebuild (the sea5-emission proof): drop every "
                          "DECODABLE sea1 + sea5 Wang strip cell of the donor and re-derive its tiles "
                          "from the learned table over the same verts (fresh anti-tiling variant picks "
                          "-- indistinguishable by design). Inset-rect variants (~7%% of sea5, the "
                          "sea3-inset family) and conforming ring tris stay verbatim. Every emitted "
                          "cell self-checks by re-decode.")
    wtp.add_argument("--beach-mint", default=None, metavar="WIDTH|auto[:LAND]",
                     help="BEACH-MINT: re-mint the donor's beach sand+foam assembly from "
                          "chain specs -- interfaces pinned (land chain/waterline/end welds), "
                          "everything between synthesized (a smooth seam chain at the given "
                          "band WIDTH in world units, eased from the pinned ends; 'auto' keeps "
                          "the end-width profile), clean column topology (no fan transport), "
                          "fresh sand P/Q + foam run/BL-cap language walks. The optional "
                          ":LAND suffix (rung 2a, the free-footprint mint) synthesizes the "
                          "LAND CHAIN too: interior L verts push LAND units landward (sin^2 "
                          "eased, cap ends pinned) conforming to the berm surface, the berm "
                          "is CLIPPED at the new chain (pure real bytes, the beach_slide "
                          "machinery) and the widened band takes the strip. Gated by the "
                          "ribbon/slope/swash envelopes, the assembly-boundary gate, T-vertex, "
                          "per-tri re-decode, and (with LAND) the clip ledgers (partition/"
                          "coverage/steep-face/object-anchor/drop-don't-drag). Rung-1 class: "
                          "the block's single x-monotone column beach.")
    wtp.add_argument("--virgin-mint", default=None,
                     metavar="X0,Z0:X1,Z1[:WIDTH[:SWASH]][:pins=PX,PY][:wash=R][:landable]",
                     help="BEACH-MINT rung 3 -- THE VIRGIN-SHORE MINT: author a NEW "
                          "beach on a bare grass coast (no donor beach to pin to). "
                          "X0,Z0 / X1,Z1 = world anchors for the two cap pinch points "
                          "on the shoreline (snapped to a real shore vert within 0.6u, "
                          "else inserted on the shore edge). The chains synthesize from "
                          "the grass edge (S rides the real shoreline with the prior "
                          "height profile; L cuts landward into the topo-0 berm at the "
                          "band WIDTH target, default 2.4; W pushes SWASH seaward into "
                          "the wash, default 4.6, snapping to a real convergence vert "
                          "when in reach). The berm clips at the footprint, touched "
                          "water tiles drop and their outside fragments re-emit with "
                          "continued uvs, sand+foam emit by the proven language walks, "
                          "and the RING RE-BANDS where the mint leaves sea3 fronting "
                          "wash (conforming quads included -- the deformed-tile rect "
                          "law). Gated by the union crack gate, T-vertex, the lattice "
                          "adjacency + shade-agreement laws, per-tri re-decodes, the "
                          "band/slope/swash/column envelopes, and THE GRASS-TONGUE LAW "
                          "(4.06u to every existing beach). :pins=PX,PY byte-reads the "
                          "foam family + sand run/cap pins from a beach-bearing "
                          "reference block (REQUIRED when the mint block has no beach "
                          "of its own -- the island-B pattern). Works on regions too: "
                          "the mint block derives from the spec coords (canonical "
                          "floor(x/64), floor(-z/64)) and composes with --bank-lower "
                          "(the mint computes on the POST-bank geometry). :landable "
                          "retags the water before the new beach the way stock's beaches "
                          "are (topograph 53 on the wash and shallow band within 6u, the "
                          "55 standoff to 54 within 12u) so a boat can land there; the "
                          "look is unchanged.")
    wtp.add_argument("--graft-parts", action="store_true",
                     help="--in-place only: write a beach or sea part the REAL block's own prefab lacks (a beach "
                          "minted on a cliff coast brings foam and shallow water to a block that never had them), "
                          "with a 'Block[x][y] Graft.txt' sidecar naming it. Needs the Dream World IX engine "
                          "(patch s178), which hosts a part the sidecar names; without it the part's file is never "
                          "shown. A grafted part may not touch the block border (no neighbour to weld to).")
    wtp.add_argument("--bank-lower", default=None,
                     metavar="CX,CZ:RADIUS[:SLOPE[:CAP]][:along=AX,AZ/BX,BZ]",
                     help="THE BANK RESHAPE (the virgin mint's site preparation): sink a "
                          "mesa/cliff-top bank into a beach-capable profile -- every "
                          "terrain vert within RADIUS of CX,CZ sinks toward "
                          "min(SLOPE*d_shore, CAP) (defaults 0.55/2.2), shore- and "
                          "frame-welded verts pinned, plateau falloff at the rim. "
                          ":along=AX,AZ/BX,BZ runs the falloff from the beach CHORD "
                          "instead of the point (THE CORRIDOR LAW -- on a small islet a "
                          "radial reach flattens the far rim). Touched topo-58 walls "
                          "re-pin V per column under THE LIP ANCHOR (crest keeps the "
                          "painted lip row; the base crops at the column's own density; "
                          "the V-IN-BAND gate polices the byte-derived strip band). "
                          "Composes with --virgin-mint (bank first, mint on the post-"
                          "bank geometry); the bank block derives from CX,CZ.")
    wtp.add_argument("--band-convert", default=None, metavar="CX,CZ:PART",
                     help="THE ONE-CELL BAND-CONVERSION (rung 3's probe -- the first FRESH "
                          "deformed-tile emission): re-band one LATTICE water cell of a "
                          "non-strip band (sea3/sea4) into strip band PART (sea1/sea5) and "
                          "re-emit every affected strip neighbour under its new deep-edge-set "
                          "via THE DEFORMED-TILE RECT LAW (rects CHOSEN from the learned Wang "
                          "table for the new shade field, block-observed exact floats -- the "
                          "virgin mint's ring re-band in miniature). CX,CZ = a donor-frame 4u "
                          "cell index. Geometry/normals/IDALL transport verbatim; gated by the "
                          "shade-agreement law (pre null test + post), adjacency law, re-decode "
                          "and geometry-identity.")
    wtp.add_argument("--cap-rebuild", action="store_true",
                     help="the END-CAP identity rebuild (the cap-law completeness proof): every "
                          "lawful foam end cap and sand row-B cap re-emits through the learned "
                          "cap laws with the donor's own slot + snaps, byte-equality gated -- "
                          "caps have zero lawful freedom beyond their texel snaps, so the "
                          "round-trip IS the proof (the slot-flip experiment was falsified "
                          "in-game: the TR curl-out graphic never fades, so slots transport). "
                          "Spit/river-mouth (BR), subdivided and frame-split caps stay verbatim.")
    wtp.add_argument("--sand-rebuild", action="store_true",
                     help="the SAND-BAND identity rebuild (the beach's third discrete language, "
                          "byte-learned map-wide): drop every closed decodable topo-31 run column "
                          "group and re-derive its u's from the learned two-rect strip, FLIPPING "
                          "each group onto the other rect (lawful by the one-shade law -- the "
                          "strongest generative statement a two-rect language allows; orientation/"
                          "folds/subdivision transport through the 1-D u-affine; v/positions "
                          "byte-unchanged). Caps (row B), the conforming bend tier and frame-split "
                          "columns stay verbatim. Every emitted column self-checks by re-decode.")
    wtp.add_argument("--in-place", action="store_true",
                     help="morph the donor's own REAL cell in place (--cell == --donor): apply the "
                          "given morph flags to the cell's real parts and deploy loose per-part "
                          "overrides keyed to that same cell (the s34 override loads for any streamed "
                          "block). The route for shores no single-cell transplant can carry -- every "
                          "nose beach's landmass is a coastline fragment. No census/land-fit (the cell "
                          "keeps its real neighbours; morphs pin block-frame verts). Revert = delete "
                          "the deployed files. Each part stacks on its deployed override if the cell "
                          "has one (--fresh: from stock). Disc 4 takes the edit too: copied where its "
                          "real cell is the same, else the morph re-runs on disc 4's own coast through "
                          "the same gates (refused there = disc 1 only); the dry run says which.")
    _add_fresh_args(wtp, "--in-place morph", overwrite_flag="--allow-mod-overwrite")
    wtp.add_argument("--allow-entrances", action="store_true",
                     help="with --in-place: " + _ALLOW_ENTRANCES_HELP)
    wtp.add_argument("--beach-rebuild", default=None, metavar="X0,Z0:X1,Z1",
                     help="STRUCTURAL beach, identity mode (in-game proven ~indistinguishable): drop the "
                          "window's shore ladder (foam run tiles / sea2 wash / sea1 Wang ring) and re-derive "
                          "it from pure language over the SAME verts -- the generative proof that reshaping "
                          "is a controlled delta. Endpoints = two waterline verts (donor frame).")
    wtp.add_argument("--beach-reshape", default=None, metavar="X0,Z0:X1,Z1:D",
                     help="the STRUCTURAL beach SHAPE morph: slide the beach ASSEMBLY (sand seam + waterline "
                          "together -- THE HUG LAW: within-beach swash width is near-constant, the foam line "
                          "rides the sand edge) by a sin^2 profile of depth D (+ = seaward) and RE-LAY the "
                          "water ladder over the new footprint, strain-free: foam run tiles over the moved "
                          "chains, the wash re-laid with a width-driven lattice boundary, the sea1/sea3 "
                          "patchwork transported by a per-column pullback with the EDGE-SHADE FIELD re-solved "
                          "(transported shades preferred, flips minimized over the learned table). The berm "
                          "terrain DRAGS (the land-drag envelope caps depth at ~2.5). THE SHAPE-CLASS LAW "
                          "gates direction: a beach may deepen its own curvature (a pocket deepens landward, "
                          "a headland-nose grows seaward) but never cross its chord toward the opposite "
                          "class -- the coast behind it sets the class.")
    wtp.add_argument("--beach-slide", default=None, metavar="X0,Z0:X1,Z1:D",
                     help="the FULL-ASSEMBLY beach slide -- true beach movement past the +-2.5u drag cap: "
                          "the LAND CHAIN rides the same sin^2 profile as the sand seam + waterline (the "
                          "hug law completed), the sand band translates VERBATIM (width/texel density/chain "
                          "pins preserved by construction -- the sand census proved a widened band has no "
                          "lawful fill: one v-rect stretches 1.8-6.6u only, row B is terminal-only), the "
                          "berm strip it moves into is CLIPPED at the translated chain (pure bytes), the "
                          "band y re-conforms (slope gate 0.10-0.58), and the vacated shore re-lays through "
                          "the beach-reshape water machinery. LANDWARD ONLY v1 (D < 0, pocket deepening).")
    wtp.add_argument("--shift", default="auto",
                     help="in-cell shift 'dx,dz' in units, each a multiple of 4, clamped to what the donor's "
                          "neighbour strips can refill; default auto = centre the land in the cell")
    wtp.add_argument("--strips", default="auto",
                     help="which neighbour edge strips to carry: 'auto' = only where the donor's own land "
                          "reaches that border (the island's tongue -- neighbour blocks are FOREIGN content "
                          "otherwise), 'all', 'none', or explicit directions like 'E,N'")
    wtp.add_argument("--extra", type=float, default=8.0,
                     help="neighbour edge-strip width to carry, in units (default 8 = the proven island tongue)")
    wtp.add_argument("--land-margin", type=float, default=2.0,
                     help="land must sit this far inside the cell frame (island default 2; pass 0 for a donor "
                          "whose land legitimately reaches the block border)")
    wtp.add_argument("--samples", type=int, default=24,
                     help="placement-census grid resolution (default 24 = 576 ground probes)")
    wtp.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wtp.add_argument("--target-disc", type=int, default=None,
                     help="deploy the produced overrides (and run the mod-overwrite gate) in THIS disc's "
                          "namespace instead of --disc's. --disc stays the STOCK read disc for every donor "
                          "byte. Use 9 for a Path D synthetic world. Not with --in-place, which reshapes the "
                          "game's own disc 1 or 4 where it stands (refused).")
    wtp.add_argument("--all-sea-target", action="store_true",
                     help="the target grid is ALL SEA (a blank Path D world), so skip the open-ocean/"
                          "real-land probe that reads the unrelated real disc. Do NOT pass this for an s75 "
                          "CLONE target -- a clone carries the stock IsSea pattern, so the probe is correct "
                          "there and must keep running.")
    wtp.add_argument("--dry-run", action="store_true", help="build + run every gate, write nothing")
    wtp.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wtp.add_argument("--report-json", metavar="PATH", default=None,
                     help="with --in-place: also write the morph's verdict as JSON to PATH -- ok, the cell, every "
                          "gate, the files written, and on a refusal the failing gates (the World tab's coast card "
                          "reads it). The printed text is unchanged.")
    wtp.set_defaults(func=_cmd_world_transplant)

    wsk = sub.add_parser("world-sink",
                         help="LAND -> SEA: sink a whole REAL island into open water, in place, the way disc 4 removed "
                              "Shimmering Island: its land, its own beach water and the coastal water round it become "
                              "whole stock tiles of the water it stands in -- deep sea, mid water, or both with the "
                              "transition band carried across where it stood -- and its near-shore band open water (a "
                              "boat can sail there). Where its water joins a neighbour's (an island cluster), the "
                              "island alone goes and its footprint becomes water, the water round it and every "
                              "neighbour kept, as disc 4 kept Shimmering's islets; --cluster sinks them all instead. "
                              "Its building (Object, waterfall, river) goes with it and the hole it plugged becomes "
                              "water; its entrance needs --allow-entrances. No beach water shared with another coast, "
                              "within 9 blocks. Replayed on disc 4. --list finds them.")
    wsk.add_argument("--mod-folder", default=None, help="the mod folder to deploy into")
    wsk.add_argument("--at", metavar="WX,WZ", action=_PairArg, pair=float, default=None,
                     help="a point on the island's land (world x z)")
    wsk.add_argument("--list", action="store_true",
                     help="scan the map and list every island a sink takes, with its ready-to-run line, and why the "
                          "rest are refused")
    wsk.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wsk.add_argument("--dry-run", action="store_true", help="plan and run every gate, write nothing (and say what "
                                                            "disc 4 will get)")
    wsk.add_argument("--skip-mirror", action="store_true", help="don't mirror or replay the edit on disc 4")
    _add_fresh_args(wsk, "sink")
    wsk.add_argument("--allow-entrances", action="store_true", help=_ALLOW_ENTRANCES_HELP)
    wsk.add_argument("--report-json", metavar="PATH", default=None,
                     help="also write the verdict as JSON to PATH: ok, the blocks, the files written, the sink's "
                          "report, and on a refusal its gates and where (the World tab's sink card reads it). The "
                          "printed text is unchanged.")
    wsk.add_argument("--cluster", action="store_true",
                     help="sink the island together with every island its coastal or beach water joins (an island "
                          "cluster, within 9 blocks), re-tiled as one; without it, a joined island sinks alone and "
                          "its neighbours stay")
    wsk.set_defaults(func=_cmd_world_sink)

    wms = sub.add_parser("world-morphs",
                         help="the COAST WINDOW SCANNER: walk a real block's beach waterline runs + cliff "
                              "base runs and print the lawful morph windows with per-verb depth CEILINGS -- "
                              "probed by calling the real builders down a depth ladder (the offline gates ARE "
                              "the law) and certified via an in-place dry-run, so every line deploys as "
                              "printed with world-transplant --in-place. A verb with no lawful rung reports "
                              "its binding refusal instead.")
    wms.add_argument("--block", default=None, metavar="BX,BY",
                     help="scan one block (grid 24x20)")
    wms.add_argument("--all", action="store_true",
                     help="scan the whole map's coastal blocks (minutes; prints progress)")
    wms.add_argument("--verbs", default=None,
                     help="comma list to probe (default all): beach-bump,beach-reshape,"
                          "beach-slide,cliff-bump,cliff-headland,cliff-bay")
    wms.add_argument("--mod-folder", default=argparse.SUPPRESS,
                     help="printed into the ready-to-run deploy lines (display only; default FF9CustomMap)")
    wms.add_argument("--disc", type=int, default=1,
                     help="world disc, 1 or 4 (default 1): the windows are found, probed and deployed on it")
    wms.set_defaults(func=_cmd_world_morphs)

    wbe = sub.add_parser("world-beaches",
                         help="where a NEW beach can go on a real block's coast (rung C42): every stretch of shore "
                              "is spelled as the world-transplant --in-place --virgin-mint ...:landable command (on "
                              "a --bank-lower where the bank must come down first) and judged by the command's own "
                              "builder and in-place gates, so every printed line deploys as printed. The water "
                              "before the new sand is made landable (a boat can put in there). A block whose prefab "
                              "has no foam or shallow-water part gets them grafted (--graft-parts: the Dream World "
                              "IX engine, patch s178).")
    wbe.add_argument("--block", required=True, metavar="BX,BY", help="the block to scan (grid 24x20)")
    wbe.add_argument("--mod-folder", default=None,
                     help="printed into the ready-to-run lines (display only; default <MOD>)")
    wbe.add_argument("--disc", type=int, default=1,
                     help="world disc, 1 or 4 (default 1): the sites are found, judged and deployed on it")
    wbe.add_argument("--all-tries", action="store_true",
                     help="also list every stretch that refused, with the builder's or the gate's words")
    wbe.add_argument("--json", default=None, metavar="PATH", help="write every row the scan made to PATH")
    wbe.set_defaults(func=_cmd_world_beaches)

    wis = sub.add_parser("world-island",
                         help="synthesize a fully-CUSTOM cliff island/landmass on open ocean: organic coastline + "
                              "faithful rock wall + the real grass language (mains + verbatim meadow stamps), "
                              "offline-gated (geometry + UV + slope envelope + engine-placement census). The "
                              "interior is FLAT at --height by default; --relief adds gentle inland rolling "
                              "undulation (local prominence still = world-hill/world-forest/world-mountain). "
                              "Needs the custom engine; re-enter the world.")
    wis.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to deploy into")
    wis.add_argument("--area", type=int, default=None, metavar="N",
                     help="the island ground's AREA bits 0-63 (encounter zone, camera, location name). Default 14, "
                          "the safe road: no random battles on kit ground with the s60 engine patch; reads "
                          "\"Lindblum Plateau\". The sea keeps area 0, like the stock ocean")
    wis.add_argument("--allow-overwrite", action="store_true",
                     help="deploy even though the footprint already holds another deploy's override files. "
                          "OFF by default: THE MOD-OVERWRITE GATE (back-ported from world-transplant's "
                          "2026-07-15 dunes-islet fix) refuses rather than silently replacing content this "
                          "mint did not write -- the stock open-ocean law cannot see a prior mod deploy.")
    wis.add_argument("--target-disc", type=int, default=None,
                     help="deploy the produced overrides into THIS disc's namespace instead of --disc's. --disc "
                          "stays the READ disc (which stock tree real bytes are borrowed from; only 1 and 4 exist). "
                          "Use 9 for a Path D synthetic world, whose engine-side override namespace (s74) is "
                          "deliberately disjoint from the real trees.")
    wis.add_argument("--all-sea-target", action="store_true",
                     help="the target grid is ALL SEA (a blank Path D world), so skip THE OPEN-OCEAN TARGET LAW, "
                          "which probes the unrelated real disc. Do NOT pass this for an s75 CLONE target -- a "
                          "clone carries the stock IsSea pattern, so the law is correct there and must keep running.")
    _wtgt = wis.add_mutually_exclusive_group(required=True)
    _wtgt.add_argument("--cell", metavar="BX,BY", action=_PairArg, check=int,
                       help="centre the island on ocean block BX,BY (grid 24x20)")
    _wtgt.add_argument("--center", "--at", metavar="WX,WZ", action=_PairArg,
                       help="centre at WORLD coords (x 0..1535, z 0..-1279); a large radius spans blocks and "
                            "splits per-block automatically (a multi-cell landmass)")
    _wtgt.add_argument("--sketch", metavar='"X,Z X,Z ..."|@FILE',
                       help="mint the shape YOU draw instead of a seeded blob: 3 to 48 corner points in WORLD "
                            "coords, in order round the coast (either way), e.g. --sketch \"600,-560 700,-570 "
                            "690,-640 610,-650\"; @FILE reads them from a text file. The corners are only the "
                            "massing -- a crescent, a bar, an L: the coast between them is rounded and dressed in "
                            "the same undulation and ripple the blob mints draw with (--seed picks the wobble), and "
                            "every gate judges the island as it judges a blob. Places itself (no --cell/--center); "
                            "--radius and --lobes do not apply")
    from .world import sketch as _SK
    wis.add_argument("--coast-edit", action="append", default=None, metavar="X,Z:WIDTH:DEPTH",
                     help="shape one stretch of this island's coast: the coast point nearest X,Z (world coords, within "
                          f"{_SK.EDIT_REACH:g}u of the coast) and the coast either side of it over WIDTH units along "
                          "the shore are pushed out to sea by DEPTH units at the point, easing to nothing at the "
                          "stretch's ends (a negative DEPTH pulls the coast in). Repeat it for more stretches; they "
                          "apply in order. The rest of the island -- its rock, its grass tiles, its meadow patches, "
                          "every block the edit does not reach -- comes out exactly as the island without the edit; a "
                          "meadow patch whose ground the edit takes is dropped, and said. Either kind of island "
                          "(--sketch, or --center/--cell); not with --beach, --prefab-frame or --relief (rolling "
                          "relief eases to the cliff top, so it would move with the coast). WIDTH "
                          f"{_SK.EDIT_WIDTH[0]:g} to {_SK.EDIT_WIDTH[1]:g}, DEPTH {_SK.EDIT_DEPTH[0]:g} to "
                          f"+{_SK.EDIT_DEPTH[1]:g}")
    wis.add_argument("--radius", type=float, default=24.0,
                     help="base coastline radius in units (default 24 ~ one block; bigger spans blocks)")
    wis.add_argument("--seed", type=float, default=None,
                     help="island shape seed (deterministic; default derives from the centre)")
    wis.add_argument("--lobes", type=int, default=1,
                     help="1 = a perturbed-circle island (default); 2-3 = an ASYMMETRIC multi-lobe landmass "
                          "(elongation, waists, natural corners -- gated against the measured FF9 coastline language)")
    wis.add_argument("--height", type=float, default=3.2,
                     help="interior land height (default 3.2 = the real coastal-cliff interior median)")
    wis.add_argument("--rim-run", type=float, default=1.0,
                     help="cliff wall RUN in units (default 1.0 -> ~73deg at height 3.2); smaller = steeper")
    wis.add_argument("--patches", type=int, default=2,
                     help="max meadow patches (verbatim stamps; only perfectly-fitting ones place; default 2)")
    wis.add_argument("--flat", action="store_true",
                     help="skip the verbatim meadow stamps (no install data needed)")
    wis.add_argument("--relief", action="store_true",
                     help="OPT-IN rolling relief: gentle inland undulation from a deterministic WORLD-XZ "
                          "value-noise field (calibrated to stock lowland: slope p99 ~11 deg, wavelength "
                          "~20u), faded to 0 at the shore so the wall-top rim stays welded. Default OFF "
                          "(flat = byte-identity with prior mints). Mutually exclusive with "
                          "world-hill/forest/mountain on the same island (the 2.4u envelope gate is the backstop).")
    wis.add_argument("--relief-amp", type=float, default=1.3,
                     help="relief base amplitude in units (default 1.3 = the calibrated grass default; "
                          "GROUNDS scales it per family, e.g. desert ~1.6x). Only applies with --relief.")
    wis.add_argument("--relief-seed", type=float, default=None,
                     help="relief field seed (deterministic; default derives from the centre)")
    wis.add_argument("--prefab-frame", action="store_true",
                     help="THE PREFAB FRAME (opt-in; studies/overworld-editor/PREFABS.md): mint the SAME land, shifted, "
                          "wherever the island is placed by whole 64u blocks -- the meadow decals shuffle in sorted "
                          "cell order and the relief is read relative to the block holding the centre, its default "
                          "seed from --seed. Needs --seed; not with --beach. Off = today's bytes, which every recipe "
                          "on disk replays")
    wis.add_argument("--ground", choices=_ground_choices(), default="grass",
                     help="walkable ground family: grass (default), desert or snow -- the grounds stock ever "
                          "puts on an open-sea coast. canyon, scrub, brush and dunes are refused here (stock "
                          "never walls the sea with them); meadow patches are grass-only")
    wis.add_argument("--beach", default=None, metavar="B0,B1[:WIDTH[:SWASH]]",
                     help="[FALSIFIED -- superseded by `world-transplant --ground`, the (7,17) "
                          "ground-retile carry] "
                          "THE LADDER MINT: replace the cliff wall along the outline arc between "
                          "bearings B0..B1 (degrees CCW, east=0, south=270) with the measured beach "
                          "profile (berm -> sand band -> foam ribbon) and mint its water ladder "
                          "(wash collar -> sea1 ring -> sea5 ring, the sea4 plane cut back) -- "
                          "adjacency lawful by construction, the arc ends pinch against the "
                          "full-height flanking cliffs. v1: single-block, grass+desert families. "
                          "WIDTH = the sand band (default 2.4), SWASH = the foam ribbon (3.8-4.6).")
    wis.add_argument("--beach-pins", default=None, metavar="BX,BY",
                     help="the beach language reference block (sand v pins, foam family, strip float "
                          "dialect, AND the beach block's divert donor). Default per family: grass "
                          "(7,17), desert (20,5).")
    wis.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wis.add_argument("--coastnav-policy", choices=("land-anywhere", "cliffs-refuse"),
                     default="land-anywhere",
                     help="landability policy for the post-deploy coast-nav stamp (default "
                          "land-anywhere = the Southern Ring's get-off-at-any-beach property; "
                          "cliffs-refuse = stock grammar, a shore with no low ground can be sailed "
                          "to but never disembarked on)")
    # THE OLD ABBREVIATIONS: argparse takes any unique prefix of an option, and before --coast-edit these four named
    # --coastnav-policy alone; --coast-edit made them ambiguous (exit 2). An exact option string beats a prefix, so
    # these hidden spellings keep every command line that worked before working the same
    wis.add_argument("--co", "--coa", "--coas", "--coast", dest="coastnav_policy",
                     choices=("land-anywhere", "cliffs-refuse"), default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    wis.add_argument("--skip-coastnav", action="store_true",
                     help="don't stamp vehicle navigation classes after the deploy. The mint's water "
                          "then ships boat-permeable straddling triangles with no standoff belt and "
                          "no landability -- only for A/B work; stamp later with world-coastnav")
    wis.add_argument("--report-json", metavar="PATH", default=None,
                     help="also write the mint's verdict as JSON to PATH: ok, the centre, the seed, the blocks, and "
                          "on a refusal its message and the blocks it names (the World tab's island card reads it). "
                          "The printed text is unchanged.")
    wis.add_argument("--dry-run", action="store_true", help="build + run every gate, write nothing")
    wis.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wis.set_defaults(func=_cmd_world_island)

    wcn = sub.add_parser("world-coastnav",
                         help="stamp VEHICLE-legality classes on a coast's water (keel-block seal, "
                              "standoff belt, cliff-front, beach-front) so boats stop at the shore "
                              "instead of sailing through it. Navigation only; geometry untouched.")
    wcn.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to stamp in")
    wcn.add_argument("--disc", type=int, default=1, help="the disc NAMESPACE to stamp (9 for a Path D synthetic world)")
    wcn.add_argument("--mirror-disc", type=int, default=None,
                     help="LEGACY lockstep: also restamp an EXISTING copy on this disc in the same pass, refusing if "
                          "the two copies already differ. Not needed for Disc4 -- a real stamp auto-mirrors there")
    wcn.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wcn.add_argument("--cells", help="restrict to cells 'x,y;x,y' (default: every cell with a sea override)")
    wcn.add_argument("--policy", choices=("land-anywhere", "cliffs-refuse"), default="land-anywhere",
                     help="land-anywhere: every near-shore triangle is landable 53 (the Southern Ring's property). "
                          "cliffs-refuse: stock grammar -- 53 fronts BEACHES ONLY, water fronting high walls "
                          "becomes 54, so a cliff-ringed island can be sailed to but not disembarked on.")
    wcn.add_argument("--dry-run", action="store_true", help="report the reclassification without writing")
    wcn.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install")
    wcn.set_defaults(func=_cmd_world_coastnav)

    wfo = sub.add_parser("world-forest",
                         help="carry a REAL canopy blob (verbatim topo-37 forest) onto a DEPLOYED kit island -- "
                              "the in-game-proven canopy-carry recipe (carve a lattice hole, seat the blob, zip "
                              "a grass annulus with byte-decoded mains UVs). Gated by the CANOPY STEP LAW + a "
                              "perimeter walk-in simulation (takes a few minutes) + the placement census. "
                              "Needs the custom engine; re-enter the world.")
    wfo.add_argument("--mod-folder", required=True, help="the FolderNames mod folder holding the island")
    handles_table.add_arguments(wfo, "forest")   # the verb's handles (world/handles.py)
    wfo.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wfo.add_argument("--target-disc", type=int, default=None,
                     help="work in THIS disc's override namespace instead of --disc's. Like world-terrain, "
                          "the deployed-island READ moves too (a synthetic world's island exists only as its "
                          "overrides); --disc stays the stock read disc for the donor canopy. Use 9 for a "
                          "Path D synthetic world.")
    wfo.add_argument("--dry-run", action="store_true", help="build + run every gate, write nothing")
    wfo.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wfo.add_argument("--report-json", metavar="PATH", default=None,
                     help="also write the verdict as JSON to PATH: ok, the centre, the carve's report, the files "
                          "written, and on a refusal the gate, its message and the world points where it fails "
                          "(what the Workspace's World tab draws). The printed text is unchanged.")
    wfo.set_defaults(func=_cmd_world_forest)

    wpm = sub.add_parser("world-promote",
                         help="write a world DRAFT's edits (the World tab's Accept writes drafts, outside the install) "
                              "into its live mod folder: refuses when a file it edited changed there since the draft "
                              "was made; backs up and ledgers every write, runs the disc-4 mirror, and snapshots the "
                              "edited blocks first so --revert puts them back byte for byte. The game shows the "
                              "change on its next world load.")
    wpm.add_argument("draft", help="the draft folder (<kit cache>/world-drafts/<folder>.draft)")
    wpm.add_argument("--revert", action="store_true",
                     help="undo the draft's last promote instead: every file at its blocks back to the snapshot "
                          "(refuses when one changed after the promote); the edits stay in the draft")
    wpm.add_argument("--dry-run", action="store_true", help="check and report what would be written; write nothing")
    wpm.add_argument("--report-json", metavar="PATH", default=None,
                     help="also write the outcome as JSON to PATH (what the World tab reads)")
    wpm.set_defaults(func=_cmd_world_promote)

    whl = sub.add_parser("world-hill",
                         help="raise a raised-cosine GRASS HILL on a DEPLOYED kit island by pure-Y displacement "
                              "of the deployed bytes (mains UVs are XZ-linear, so every tile stays lawful) -- "
                              "the in-game-proven grass-hill language (slope p99 28.6 deg, lowland-band peak "
                              "cap, local normal re-smooth). Needs the custom engine; re-enter the world.")
    whl.add_argument("--mod-folder", required=True, help="the FolderNames mod folder holding the island")
    handles_table.add_arguments(whl, "hill")   # the verb's handles (world/handles.py)
    whl.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    whl.add_argument("--target-disc", type=int, default=None,
                     help="work in THIS disc's override namespace instead of --disc's. Like world-terrain, "
                          "the deployed-island READ moves too (a synthetic world's island exists only as its "
                          "overrides). Use 9 for a Path D synthetic world.")
    whl.add_argument("--dry-run", action="store_true", help="build + run every gate, write nothing")
    whl.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    whl.add_argument("--report-json", metavar="PATH", default=None,
                     help="also write the verdict as JSON to PATH: ok, the centre, the hill's report, the files "
                          "written, and on a refusal the gate, its message and the world points where it fails "
                          "(what the Workspace's World tab draws). The printed text is unchanged.")
    whl.set_defaults(func=_cmd_world_hill)

    wmt = sub.add_parser("world-mountain",
                         help="carry a REAL rock massif (verbatim topo-49/7/62 geometry+UV+normals, incl. "
                              "Object-aperture plugs) onto a DEPLOYED kit island -- the in-game-proven Uaho "
                              "carry (rock stays RIGID, the grass apron rises to meet it; hole carve + DP-zip "
                              "annulus). Gated by ROCK-RIGID + the weld-safe lift + the zip envelope + "
                              "placement probes + the census. Needs the custom engine; re-enter the world.")
    wmt.add_argument("--mod-folder", required=True, help="the FolderNames mod folder holding the island")
    handles_table.add_arguments(wmt, "mountain")   # the verb's handles (world/handles.py)
    wmt.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wmt.add_argument("--target-disc", type=int, default=None,
                     help="work in THIS disc's override namespace instead of --disc's. Like world-terrain, "
                          "the deployed-island READ moves too (a synthetic world's island exists only as its "
                          "overrides); --disc stays the stock read disc for the donor massif + ensemble "
                          "parts. Use 9 for a Path D synthetic world.")
    wmt.add_argument("--dry-run", action="store_true", help="build + run every gate, write nothing")
    wmt.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wmt.add_argument("--report-json", metavar="PATH", default=None,
                     help="also write the verdict as JSON to PATH: ok, the centre, the carve's report, the files "
                          "written, the home-ground note, and on a refusal the gate, its message and the world "
                          "points where it fails (what the Workspace's World tab draws). The printed text is "
                          "unchanged.")
    wmt.set_defaults(func=_cmd_world_mountain)

    wrv = sub.add_parser("world-river",
                         help="carry a STOCK RIVER -- its banks, bridge, beached cove and the island in the cove -- "
                              "verbatim onto a kit island minted round it on open ocean (the cluster-C carry, "
                              "in-game proven). Offline-gated (joins J1-J4, zip, G1-G6, B1 binding + the folder "
                              "stack, C1), then staged OUTSIDE the install and audited there (W1 knit, sea plan, B1 on "
                              "the bytes) before exactly those bytes deploy through the world write seam (ledger + "
                              "backups) and mirror to disc 4. The source zips to lawn (warned). Needs the custom "
                              "engine; re-enter the world.")
    wrv.add_argument("--mod-folder", default=None,
                     help="the FolderNames mod folder to deploy into (the overworld's is FF9CustomMap-world), or an "
                          "absolute scratch folder. Default: $FF9_MOD_FOLDER, else this checkout's .ff9deploy.toml "
                          "pin -- never the shared FF9CustomMap")
    wrv.add_argument("--at", required=True, metavar="DX,DZ|auto",
                     help="the TRANSLATION in world units, rotation 0: a whole 64u block shift (T1; T0 refuses one "
                          "off the 4u water lattice). The in-game-proven placement is 512,128 = block shift (8,-2), "
                          "across the world's seam. `auto` takes the nearest open-ocean shift no folder in the stack "
                          "overrides (it finds 512,128 on today's install). A negative DX needs the = form: "
                          "--at=-1024,0")
    wrv.add_argument("--donor", default="cluster-c", metavar="NAME",
                     help="the qualified river donor (`world-donors --class river`). v1 has one: cluster-c (the "
                          "default), the lowland river at blocks 16-17,14-15")
    wrv.add_argument("--area", type=int, default=None, metavar="N",
                     help="the AREA bits 0-63 stamped on the island and the carried ground (decision 1: one camera, "
                          "encounter zone and place name; the IDALLs the ground query skips keep theirs). Default 14, "
                          "the safe road, as world-island")
    wrv.add_argument("--apron", action=argparse.BooleanOptionalAction, default=True,
                     help="lift/lower the kit lawn toward the stock lowland's own heights round the fragment's land "
                          "ring (world-mountain's apron, 24u reach). ON by default -- the in-game-proven build ran "
                          "it; --no-apron seats the fragment on a level kit lawn (gates green offline on cluster C, "
                          "not yet played)")
    wrv.add_argument("--dry-run", action="store_true",
                     help="run EVERY gate, the staged write's W1 / sea plan / B1-on-the-bytes included (staged in a "
                          "temp folder, then deleted), and deploy nothing")
    wrv.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written overrides to Disc4 (THE DISC-4 GAP; default: mirror), and "
                          "don't require the disc-4 cells free. With --remove: leave disc 4 as it is")
    wrv.add_argument("--remove", action="store_true",
                     help="take this verb's deploy at --at (the placement it printed, never auto) back out of "
                          "--mod-folder: delete exactly the files the folder's ledger says world-river wrote on those "
                          "cells, on disc 1 and the disc-4 mirror, each parked as <name>.bak-<ts> first. All or "
                          "nothing: any other file there (a hand edit, another verb's, another placement's) refuses "
                          "R1 and nothing is removed. Other stacked folders are never touched. To redeploy at the "
                          "same cells: --remove, then the ordinary run. With --dry-run it only lists")
    wrv.add_argument("--move-from", metavar="DX,DZ", default=None,
                     help="MOVE this verb's own deploy at DX,DZ (the placement it printed) to --at: the old deploy's "
                          "files (the ledger's, as --remove reads them) are left out of every occupancy read, so the "
                          "new placement may overlap the old one, and every gate judges the new one as if the old "
                          "river were gone. Only when every gate is green and the stage is audited is the old one "
                          "removed (parked and ledgered, as --remove) and the new one deployed; a refused move "
                          "changes nothing. A file on the old cells that is not that deploy's refuses R1. With "
                          "--dry-run it only judges. A negative DX needs the = form: --move-from=-1024,0")
    wrv.add_argument("--report-json", metavar="PATH", default=None,
                     help="also write the verdict as JSON to PATH: ok, the placement and its cells, every gate row, "
                          "the refusing gates, the files written (and on a move, the old placement and the files it "
                          "removed), and the bridge, where the party lands (what the Workspace's World tab reads). "
                          "The printed text is unchanged.")
    wrv.set_defaults(func=_cmd_world_river)

    wpf = sub.add_parser("world-prefab",
                         help="place a landmass PREFAB (world/data/prefabs.toml): a frozen island + carried-relief "
                              "composition stamped on an anchor block by whole blocks, the prefab frame on, refused "
                              "unless the staged land is the land its catalog fingerprint names "
                              "(studies/overworld-editor/PREFABS.md). --list shows the catalog.")
    wpf.add_argument("name", nargs="?", help="the prefab's catalog name")
    wpf.add_argument("--list", action="store_true", help="list the catalog (name, status, blocks, rows)")
    wpf.add_argument("--cell", metavar="BX,BY", action=_PairArg, check=int,
                     help="the anchor block: the prefab's frame origin is its corner")
    wpf.add_argument("--mod-folder", help="the FolderNames mod folder to place into (the World tab's draft, or a "
                                          "live folder)")
    wpf.add_argument("--turn", type=int, default=0, choices=(0, 90, 180, 270),
                     help="place the walked land turned by a quarter turn: composed at its catalog site, held to the "
                          "catalog, then every block turned (the 4u lattice and every tile kept lawful); the catalog's "
                          "turns lists the turns a prefab allows")
    wpf.add_argument("--dry-run", action="store_true",
                     help="run the window check and the staged identity, write nothing into the folder")
    wpf.add_argument("--fingerprint", action="store_true",
                     help="stage the prefab at --cell and print its fingerprint + footprint (to author or re-check "
                          "a catalog entry); writes nothing into any mod folder")
    wpf.add_argument("--recipe-out", metavar="PATH",
                     help="also write the placed rows as a world-fuse recipe TOML")
    wpf.add_argument("--skip-mirror", action="store_true", help="don't auto-mirror the written overrides to Disc4")
    wpf.add_argument("--target-disc", type=int, default=None,
                     help="place it in THIS disc's namespace: 9 = a blank world (world-blank). Its open sea is the "
                          "whole map, its clear window reads that disc only, the identity is the catalog's full "
                          "fingerprint, and nothing is mirrored to disc 4")
    wpf.add_argument("--save", action="store_true",
                     help="SAVE AS PREFAB: freeze --from's rows (a base island or carried coast, then its relief) as a "
                          "new catalog prefab NAME in your own catalog: composed with the prefab frame, fingerprinted at "
                          "a clean site, proved at a second, its turns measured (a few minutes; writes no mod folder)")
    wpf.add_argument("--from", dest="from_path", metavar="DRAFT|RECIPE",
                     help="with --save: a World-tab draft folder (its applied steps) or a recipe TOML")
    wpf.add_argument("--steps", metavar="I,J,...", help="with --save: which of --from's steps, 1-based (default all)")
    wpf.add_argument("--note", help="with --save: a one-line note for the catalog entry")
    wpf.add_argument("--no-turns", action="store_true", help="with --save: skip measuring the quarter turns")
    wpf.add_argument("--report-json", metavar="PATH", help="write the verdict as JSON")
    wpf.set_defaults(func=_cmd_world_prefab)

    wdn = sub.add_parser("world-donors",
                         help="print the read-only qualified-donor catalog for the world carry verbs "
                              "(world/data/donors.toml -- massif/canopy/coast/sea-plane/river donors, their "
                              "aperture class + anatomy study + status). The table the --donor help "
                              "used to hardcode; a drift test pins it to the frozen module literals.")
    wdn.add_argument("--class", dest="klass", default=None,
                     choices=("massif", "canopy", "coast", "sea-plane", "river"),
                     help="show only this donor class")
    wdn.set_defaults(func=_cmd_world_donors)

    wmi = sub.add_parser("world-mirror",
                         help="mirror a mod folder's Disc1 WorldMap overrides into the Disc4 tree -- the "
                              "overworld ships TWO asset trees (disc1 serves discs 1-3; disc4 is its own) and "
                              "every s34 lookup keys on the engine's currentDisc, so un-mirrored custom land "
                              "VANISHES on disc 4. Copies every Block override + Donor.txt (per-cell gated: the "
                              "destination's real cell must be ocean or byte-identical) and PINS un-overridden "
                              "donor-prefab free-ride parts (falls/rivers/objects) as explicit source-disc-byte "
                              "overrides. Run after any custom-ocean world deploy. RELAUNCH to apply.")
    wmi.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to mirror")
    wmi.add_argument("--src-disc", type=int, default=1, help="source disc tree (default 1)")
    wmi.add_argument("--dst-disc", type=int, default=4, help="destination disc tree (default 4)")
    wmi.add_argument("--dry-run", action="store_true", help="report the plan, write nothing")
    wmi.set_defaults(func=_cmd_world_mirror)

    wwt = sub.add_parser("world-water",
                         help="synthesize custom GRADED open-ocean water (shallow->deep) on sea cells -- the faithful "
                              "marching-band synthesizer (Sea3/Sea5/Sea4, byte-proven UVs). Needs the custom engine; relaunch.")
    wwt.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to deploy into")
    wwt.add_argument("--cells", required=True,
                     help="target ocean cells: 'x,y;x,y' (e.g. '3,17') or a range 'x0-x1,y0-y1' (a contiguous patch "
                          "stays seamless). Grid is 24x20; reach a lone cell via the debug menu (~)->World->Teleport.")
    wwt.add_argument("--donor", default="15,4",
                     help="a real DEEP-OCEAN donor block 'dx,dy' whose base sea prefab backs the cell (default 15,4)")
    wwt.add_argument("--deep", choices=["N", "S", "E", "W"], default=None,
                     help="OMIT for faithful open ocean (mostly deep, ~94%% Sea4 like real FF9 open water); give a "
                          "direction for a graded shallow->deep RAMP toward it (a coast/bay)")
    wwt.add_argument("--shallows", type=float, default=0.05,
                     help="open-ocean shallow-patch fraction (default 0.05 ~ real; 0 = uniform deep Sea4). Ignored with --deep.")
    wwt.add_argument("--threshold", type=float, default=1.0, help="depth at the shallow|deep seam (default 1.0)")
    wwt.add_argument("--span", type=float, default=2.0, help="depth range shallow->deep across the region (default 2.0)")
    wwt.add_argument("--noise", type=float, default=0.5, help="organic wobble on the shallow|deep contour (default 0.5)")
    wwt.add_argument("--height", type=float, default=-0.1,
                     help="ocean walkmesh Y (default -0.1, just below the Y=0 surface so a boat floats on top; a bigger "
                          "negative sinks the vehicle, 0 z-fights the water)")
    _wref = wwt.add_mutually_exclusive_group()
    _wref.add_argument("--verbatim", nargs="?", const="8,4", metavar="BX,BY",
                       help="A/B REFERENCE: instead of synthesizing, deploy REAL ocean block BX,BY verbatim (default 8,4, "
                            "the byte-proven block) onto --cells -- the north-star to compare world-water against at the same spot")
    _wref.add_argument("--reproduce", nargs="?", const="8,4", metavar="BX,BY",
                       help="FIDELITY A/B: reproduce REAL block BX,BY's shallow/deep LAYOUT (default 8,4) with SYNTHESIZED "
                            "tiles -- deploy beside --verbatim of the same block; they should look alike (the 17/17 shape-match, in-game)")
    wwt.add_argument("--seed", type=int, default=0, help="anti-tiling PRNG seed (deterministic; vary for a new shuffle)")
    wwt.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wwt.add_argument("--dry-run", action="store_true", help="report the cells it would fill, write nothing")
    wwt.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written override(s) to Disc4 (THE DISC-4 GAP; default: mirror)")
    wwt.add_argument("--allow-overwrite", action="store_true",
                     help="deploy even though the target cell(s) already hold another deploy's override "
                          "files. OFF by default: THE MOD-OVERWRITE GATE (world-transplant's 2026-07-15 "
                          "dunes-islet fix) refuses rather than silently replacing content this verb did "
                          "not write -- a stock-tree probe cannot see a prior mod deploy.")
    wwt.set_defaults(func=_cmd_world_water)

    wat = sub.add_parser("world-atlas-add-tile",
                         help="T3: paint a NEW tile into a FREE atlas region + deploy the reskin; prints the UV rect "
                              "to stamp on custom geometry via `world-mesh-build --tile-uv`")
    wat.add_argument("png", nargs="?", help="a tile PNG to add (omit for a magenta test pattern)")
    wat.add_argument("--part", choices=["terrain", "object"], default="object")
    wat.add_argument("--size", type=int, default=48, help="tile size in atlas px (default 48)")
    wat.add_argument("--mod-folder", required=True, help="the FolderNames mod folder to deploy into")
    wat.set_defaults(func=_cmd_world_atlas_add_tile)

    wmt = sub.add_parser("world-mesh-trim",
                         help="auto-remove faces from a building OBJ: --floor drops the low flat base courtyard-floor/"
                              "apron that reads as a dirt patch under the overworld camera (keeps walls/towers/roofs)")
    wmt.add_argument("obj", help="the input .obj (e.g. a world-mesh-export of a castle)")
    wmt.add_argument("--out", required=True, help="output path for the trimmed .obj")
    wmt.add_argument("--floor", action="store_true",
                     help="drop the low up-facing base floor/apron faces (the flat 'dirt mound' look)")
    wmt.add_argument("--base-height", type=float, default=6.0,
                     help="how far above the mesh's lowest Y still counts as 'floor' (default 6)")
    wmt.add_argument("--up-threshold", type=float, default=0.5,
                     help="min upward normal component (0-1) for a face to count as floor (default 0.5)")
    wmt.set_defaults(func=_cmd_world_mesh_trim)

    wft = sub.add_parser("world-fights",
                         help="the fights on land you made: a stock region's (--like AREA) or battles you pick "
                              "(--scenes), and how often (--rate). The land is found from a point on it. Written "
                              "into the folder's StreamingAssets/Data/World/Encounters.txt and read at every world "
                              "load (no relaunch); needs the Dream World IX engine (patch s176)")
    wft.add_argument("--mod-folder", required=True, help="the mod folder whose land it is (usually FF9CustomMap-world)")
    wft.add_argument("--at", metavar="WX,WZ", action=_PairArg, pair=float, default=None,
                     help="a point on the land, in world coords (the debug menu's Position, a click in the World "
                          "tab's 3D view): the land is every cell of the folder's ground joined to it")
    _wftg = wft.add_mutually_exclusive_group()
    _wftg.add_argument("--like", default=None, metavar="AREA[:TOPO]",
                       help="the fights of the region with that area (the debug menu's 'area' there), on the "
                            "land's own ground kind, or on topograph TOPO. --catalog --at lists the choices")
    _wftg.add_argument("--scenes", default=None, metavar="A,B,..",
                       help="1 to 4 battle scene ids of your own pick (stock or a battle a loaded folder registers)")
    wft.add_argument("--rate", default="normal",
                     help="how often: rarely (half as often), normal (default: the game's plains), often (half "
                          "again), very-often (twice), or a ratio 0-255 (battles come about as often as its root)")
    wft.add_argument("--name", default=None,
                     help="the set's name in the file (default: land-<cx>-<cz>, from the land's top-left cell)")
    wft.add_argument("--disc", type=int, default=1, choices=[1, 9],
                     help="1 (default): the main world, discs 1-4. 9: the folder's blank world")
    wft.add_argument("--list", action="store_true", help="list the fight sets --mod-folder holds, and stop")
    wft.add_argument("--catalog", action="store_true",
                     help="list the game's own fights (with --at: the ones on that land's ground), and stop")
    wft.add_argument("--remove", action="store_true",
                     help="take a set out, named by --name or --at (a point on its land)")
    wft.add_argument("--dry-run", action="store_true", help="say the plan, write nothing")
    wft.add_argument("--report-json", default=None, metavar="PATH", help="also write the plan or refusal as JSON")
    wft.set_defaults(func=_cmd_world_fights)

    whd = sub.add_parser("world-handling",
                         help="how each vehicle handles on the world map: speed, turning, climb, random battles, the "
                              "ground it goes on, its music. With no edit, says the table the game reads. Written "
                              "into the folder's StreamingAssets/Data/World/TransportControls.csv, read at every "
                              "world load (stock Memoria, no relaunch). Speeds stop where the game's own vehicles "
                              "prove them safe (a chocobo's 200 on the ground, an airship's 500) and the boat's "
                              "measured 480")
    whd.add_argument("--mod-folder", required=True, help="the mod folder to write (usually FF9CustomMap-world)")
    whd.add_argument("--vehicle", default=None,
                     help="walking, yellow, light-blue, red, deep-blue, gold, gold-flying, boat, hilda-garde, "
                          "invincible (or the travel mode 0-9)")
    whd.add_argument("--speed", default=None, help="a speed (the game's own: walking 112, chocobo 200, the gold "
                                                   "chocobo flying 300, the boat 240, the airships 500), or a "
                                                   "percent of the game's own, e.g. 150%%")
    whd.add_argument("--turn", type=int, default=None, help="how fast it turns, 1-255 (the boat and the flyers)")
    whd.add_argument("--climb", type=int, default=None, help="how fast it climbs, 1-255 (the flyers)")
    whd.add_argument("--battles", default=None, choices=["on", "off"],
                     help="random battles while riding it (on: for the party on foot and the chocobos only)")
    whd.add_argument("--ground", default=None,
                     choices=["walking", "light-blue", "red", "deep-blue", "boat", "airship"],
                     help="where it goes, as that vehicle goes: on foot and the chocobos may take a set that holds "
                          "their own (walking < light-blue: rivers and shallows < red: mountains < deep-blue: the "
                          "sea < airship: everywhere)")
    whd.add_argument("--music", default=None,
                     help="the song while riding: world (it follows the story), chocobo, hilda-garde, "
                          "another-nightmare, kuja, desert-palace, faerie-battle, steiner (not for walking or the "
                          "Invincible: the game sets those itself)")
    whd.add_argument("--reset", action="store_true", help="put --vehicle back to the game's own handling")
    whd.add_argument("--reset-all", action="store_true",
                     help="every vehicle back to the game's own (the folder's table goes)")
    whd.add_argument("--dry-run", action="store_true", help="say the plan, write nothing")
    whd.add_argument("--report-json", default=None, metavar="PATH", help="also write the plan or refusal as JSON")
    whd.set_defaults(func=_cmd_world_handling)

    wbt = sub.add_parser("world-boat",
                         help="a boat of your own on the world map: a point on the water by a shore and a name. "
                              "It is the Blue Narciss hull in every world state the game's own boat is not in "
                              "(the engine drives one ship), boarded the game's own way (walk up, its nameplate, "
                              "Confirm), landed on a beach with Cancel, and it waits where you leave it -- across "
                              "fields, world loads and saves. With no --at, says the folder's boat")
    wbt.add_argument("--mod-folder", required=True, help="the mod folder that owns the world's scripts (usually "
                                                         "FF9CustomMap-world)")
    wbt.add_argument("--at", metavar="WX,WZ", action=_PairArg, pair=float, default=None,
                     help="where it floats, in world coords: water a boat sails (shore water, shallows, the deep "
                          "sea) with ground to stand on within 32 units. Placing it again moves it")
    wbt.add_argument("--name", default="Boat", help="what its nameplate says when you walk up to it (default: Boat)")
    wbt.add_argument("--when", type=int, default=None, metavar="FLAG",
                     help="a story flag (a gEventGlobal bit): the boat is there only while it is set")
    wbt.add_argument("--model", type=int, default=None, metavar="ID",
                     help="its hull: a world model minted from the Narciss (model-mint GEO_SUB_W0_008 --id 6000 up "
                          "--deploy FOLDER, reshaped in Blender and brought back with model-import --id) and "
                          "registered by a folder the game loads. Default: the boat's own hull, the Narciss (321) "
                          "for a new boat; 321 puts the Narciss back")
    wbt.add_argument("--remove", action="store_true", help="take the folder's boat back out")
    wbt.add_argument("--dry-run", action="store_true", help="say the plan, write nothing")
    wbt.add_argument("--report-json", default=None, metavar="PATH", help="also write the plan or refusal as JSON")
    wbt.set_defaults(func=_cmd_world_boat)

    wlm = sub.add_parser("world-landmark",
                         help="THE FRONT DOOR for an enterable place on the world map -- a town, a tower, a cave "
                              "mouth: a world point, the field it enters, its name, and (if you have one) its "
                              "building, in one plain command. It picks the lanes for you and says each choice in "
                              "words: a stock place rides the game's own entrance; a custom field gets the native "
                              "nameplate (\"Enter with [X]\") on the next free case; an unregistered field is "
                              "refused before anything is written; a building is seated, its footprint blocked "
                              "and the model kept render-only where the block needs it. --list shows what a "
                              "folder holds. (world-entrance is the workshop behind it, every flag exposed.)")
    wlm.add_argument("--mod-folder", required=True, help="the mod folder that owns the world's scripts (usually "
                                                         "FF9CustomMap-world)")
    wlm.add_argument("--at", metavar="WX,WZ", action=_PairArg, pair=float, default=None,
                     help="where it stands, in world coords (the debug menu's Position, a click in the World "
                          "tab's 3D view)")
    wlm.add_argument("--enters", type=int, default=None, metavar="FIELD",
                     help="the field id it enters: a stock place (300 = Ice Cavern; world-locate lists them) or a "
                          "custom field you deployed")
    wlm.add_argument("--name", default=None,
                     help="a custom place's name on the approach nameplate. It reads \"?\" until the first "
                          "visit, as a stock town does. Without it the place waits for Confirm under a \"!\"")
    wlm.add_argument("--building", default=None, metavar="OBJ",
                     help="an OBJ (modelled in Blender) to stand there: seated on the ground, its footprint blocked")
    wlm.add_argument("--building-at", metavar="WX,WZ", action=_PairArg, pair=float, default=None,
                     help="where the building's centre stands (default: --at)")
    wlm.add_argument("--walk-on", action="store_true",
                     help="a custom field entered the moment the party steps on it (a scripted threshold), not on "
                          "Confirm. Not for co-op worlds: a guest who steps on it enters alone")
    wlm.add_argument("--route", choices=("auto", "stock", "direct"), default="auto",
                     help="auto (default): a field the stock map enters rides the game's own entrance, any other "
                          "is warped to directly. direct forces the custom route for a field id both could mean")
    wlm.add_argument("--case", type=int, default=None, metavar="N",
                     help="the nameplate case to give a named custom place (61-155 without 91-93). Default: the "
                          "one its name already holds, else the lowest free one")
    wlm.add_argument("--allow-shadow", action="store_true",
                     help="write even though another folder the game loads already ships the world's scripts or "
                          "name table (this folder's would hide them, or be hidden)")
    wlm.add_argument("--map-dot", choices=("visited", "always", "off"), default="visited",
                     help="a named custom place's dot on the world map (Select), labelled with its name: visited "
                          "(default) shows it once the party has entered the place, as the game's own towns do; "
                          "always shows it from the start; off writes none and takes out one it had. Written into "
                          "the folder's StreamingAssets/Data/World/MapLocations.txt, read at every world load; needs "
                          "the Dream World IX engine (patch s175)")
    wlm.add_argument("--list", action="store_true", help="list the landmarks --mod-folder holds, and stop")
    wlm.add_argument("--dots", action="store_true",
                     help="give every named landmark --mod-folder already holds its dot on the world map (for "
                          "landmarks placed before dots existed; a dot already there is kept), and stop. With "
                          "--map-dot off it takes their dots out instead")
    wlm.add_argument("--remove", action="store_true",
                     help="take a landmark back out, named by --at (a point in its cell) or --name: its trigger "
                          "out of every world script, the event bits off its tiles, its name out of the table. "
                          "--dry-run says what it would undo")
    wlm.add_argument("--keep-building", action="store_true",
                     help="with --remove on a block that also carries a building: remove the entrance and leave "
                          "the building, with its blocked footprint, standing as scenery")
    wlm.add_argument("--disc", type=int, default=1,
                     help="world disc (default 1; disc 4 is mirrored). 9 = the folder's BLANK WORLD (world-blank): "
                          "the landmark is its way out, into a field of your own, under a \"!\"")
    wlm.add_argument("--dry-run", action="store_true", help="say the whole plan, write nothing")
    wlm.add_argument("--skip-mirror", action="store_true", help="do not mirror the written ground to disc 4")
    wlm.add_argument("--report-json", default=None, metavar="PATH", help="also write the plan or the refusal as JSON")
    wlm.set_defaults(func=_cmd_world_landmark)

    wen = sub.add_parser("world-entrance",
                         help="author a WHOLE custom overworld entrance in one shot: the trigger function (into "
                              "every world dispatcher that carries the destination case, all 7 langs) + the event "
                              "tiles + an optional modelled building. Needs the WorldMeshOverride engine patch.")
    wen.add_argument("--cell", type=int, nargs=2, metavar=("X", "Z"),
                     help="the overworld CELL to place the entrance (32u cells; see the debug-menu World "
                          "tab / world-locate). Required except with --extend-nameplate-band")
    wen.add_argument("--field", type=int,
                     help="destination base field id (resolved to a dispatch case; e.g. --field 300 = Ice Cavern). "
                          "A fork/journey field_remap/s28 then sends it on to your fork")
    wen.add_argument("--case", type=int,
                     help="destination dispatch case directly (== Map.Byte[39]; the AREA switch case). Alternative "
                          "to --field for power users")
    wen.add_argument("--field-direct", type=int, metavar="ID",
                     help="a CUSTOM destination field id (a registered kit field, e.g. 6500): the trigger func "
                          "warps Field(ID) directly behind the template's own vehicle/state gate -- no dispatcher "
                          "case is used or touched (the AREA switch only carries real base fields), so custom "
                          "entrances compose additively. Fires in every free-roam world state. The destination "
                          "must be DEPLOYED (a registered-but-assetless id crashes on warp)")
    wen.add_argument("--event", type=int, choices=[1, 2, 3], default=1,
                     help="the tile trigger id (default 1) -- must match the tag's low bits; the base game uses 1")
    wen.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wen.add_argument("--lod", default="0_1", help="LOD dir (default 0_1, the walkmesh form)")
    wen.add_argument("--mod-folder", required=True,
                     help="the stacked FolderNames mod folder to deploy into (e.g. FF9CustomMap)")
    wen.add_argument("--trigger-at", type=float, nargs=2, metavar=("WX", "WZ"),
                     help="world XZ centre of the event-tile cluster (default: the cell centre). Keep it INSIDE the "
                          "cell -- tiles that spill into a neighbour pack a different tag and fire nothing")
    wen.add_argument("--trigger-radius", type=float, default=14.0,
                     help="event-tile cluster radius in world units (default 14; the cell is 32u wide)")
    wen.add_argument("--tile-area", default=None, metavar="host|keep|case|N",
                     help="the trigger tiles' AREA bits (default host = the area of the walkable ground around them, "
                          "as stock's entrances carry). Dispatch never reads area, but the encounter zone, camera, "
                          "area-12 lock, weather, location labels and beach search do. keep = leave each tile's "
                          "own; case = the dispatch case & 0x3F (the old default: it imports an unrelated region); "
                          "N = an explicit area 0-63. A trigger off its host's area prints a WARNING")
    wen.add_argument("--no-tile-area", action="store_true",
                     help="deprecated alias of --tile-area keep")
    wen.add_argument("--trigger-only", action="store_true",
                     help="refresh ONLY the dispatcher trigger functions (.eb) -- leave the deployed terrain / "
                          "event tiles / building untouched. The re-deploy mode for picking up a kit upgrade to "
                          "the trigger body (e.g. the zone-in fade) on an already-authored entrance")
    wen.add_argument("--action-prompt", action="store_true",
                     help="[SUPERSEDED by --nameplate-name -- too timing-fragile in play] "
                          "FAITHFUL \"!\" entrance (--field-direct only): the tile raises the \"!\" bubble and warps "
                          "only when you press Confirm while standing on it -- the way real FF9 towns enter (a "
                          "B_KEYON(Confirm) gate, byte-copied from the real dispatcher). Default (off) = auto-warp "
                          "the instant you step on the tile")
    wen.add_argument("--nameplate", action="store_true",
                     help="[SUPERSEDED by --nameplate-name -- too timing-fragile in play] "
                          "(with --action-prompt) also summon the NATIVE overworld entrance HUD -- the location "
                          "nameplate + the \"Enter with [X]\" dialog -- via the real dispatcher handshake, so the "
                          "windows show + auto-hide natively (the warp still runs through our Confirm gate)")
    wen.add_argument("--nameplate-name", metavar="NAME",
                     help="the NATIVE-FLOW nameplate SURGERY (--field-direct only; supersedes --action-prompt/"
                          "--nameplate): the whole entrance runs the game's REAL native flow, and the approach "
                          "nameplate shows this CUSTOM location name (not \"?\", not a borrowed town). Repoints a "
                          "DEAD high AREA-switch case (--nameplate-case, default 53) to [set explored bit]+Field(ID) "
                          "in every carrying dispatcher/lang, and registers NAME into world text block 68. The name "
                          "shows \"?\" until first visit then the name -- faithful town behaviour. RELAUNCH to apply")
    wen.add_argument("--nameplate-case", type=int, default=53, metavar="N",
                     help="the nameplate case. 2-60: the SURGERY lane -- a DEAD AREA-switch case is repointed "
                          "(default 53 -> the \"???\" placeholder slot; the tool verifies + refuses a live case). "
                          "!! Switch-dead is NOT enough: case 52 is the quicksand's hardcoded main-loop "
                          "Battle(0,144) branch (the only such case; census 2026-07-26) and 43/54-59 carry real "
                          "labels -- 53 is the ONLY clean surgery slot. 61-155 (not 91-93, the vehicle HUD's): the VIRGIN band -- past the stock "
                          "table and switch entirely, no stock bytes touched (the trigger self-summons the plate, "
                          "block-68 is extended); the robust lane for additional named entrances")
    # optional building (folds world-mesh-build in)
    wen.add_argument("--building", help="an OBJ modelled/exported in Blender to place + seat as the cell's structure")
    wen.add_argument("--building-at", type=float, nargs=2, metavar=("WX", "WZ"),
                     help="world XZ to drop the building's centre (default: the cell centre)")
    wen.add_argument("--no-seat", action="store_true",
                     help="don't auto-drop the building onto the terrain surface (place at its modelled height)")
    wen.add_argument("--replace-town", action="store_true",
                     help="REPLACE the block's stock Object structures instead of merging the building alongside them "
                          "(default: keep e.g. an existing town)")
    wen.add_argument("--topograph", type=int, default=59,
                     help="topograph stamped on the building's tiles (default 59 = impassable structure)")
    wen.add_argument("--building-idall", type=int, metavar="N",
                     help="stamp this RAW IDALL on the building mesh instead of encoding --topograph. Warning: NEEDED to "
                          "keep the building RENDER-ONLY on a cell whose block prefab already HAS an Object "
                          "component (a reclaimed/Donor.txt cell, or a real town block): there the engine feeds the "
                          "Object override to AddWalkMeshForm1, so the model becomes collision and its culled walls "
                          "+ buried base become INVISIBLE COLLISION. Pass 4078 (the WMPhysics skip id) to make it "
                          "genuinely render-only; footprint collision still comes from the topo-59 terrain hull. On "
                          "a BARE block RegisterBareObjectOverride is already render-only and this is unnecessary")
    wen.add_argument("--texture", action="store_true",
                     help="stamp real atlas tiles onto the building's UV-less faces from the learned palette (same "
                          "as world-mesh-build --texture; a Blender OBJ without UVs otherwise renders [0,0] white). "
                          "Keep faces near real-tile scale (~1-2u panels) -- the stamp doesn't rescale, so a big "
                          "face smears one small tile across itself")
    wen.add_argument("--tile", metavar="TOPO:VARIANT",
                     help="force ONE specific atlas tile on the building's new faces (e.g. 52:0 = a castle wall); "
                          "pick from `world-atlas-catalog`. Implies --texture")
    wen.add_argument("--tile-uv", metavar="Umin,Vmin,Umax,Vmax",
                     help="stamp a CUSTOM UV rect on the building's new faces (a tile painted via "
                          "`world-atlas-add-tile`)")
    wen.add_argument("--hollow-building", action="store_true",
                     help="don't block the building's footprint -- by default the TERRAIN under the building is made "
                          "impassable so you stop at its edge and can't wander into a hollow 3D model (courtyards/gaps) "
                          "and get boxed. Pass this to leave the footprint walkable (a decorative walk-through prop).")
    wen.add_argument("--flatten-pad", type=float, metavar="RADIUS",
                     help="[steep ground only] flatten a pad of this radius under the building to the seat height. "
                          "Auto-capped to the building footprint so the flat ground stays UNDER the impassable "
                          "structure (a wider pad leaves walkable edge-steps you get stuck on). Usually unneeded -- "
                          "seating alone handles most spots; the building skirt hides a small float.")
    wen.add_argument("--extend-nameplate-band", action="store_true",
                     help="standalone: deploy THE EXTENDED NAMEPLATE BAND (the func-0xB range-arm "
                          "splice) into every free-roam dispatcher of --mod-folder, enabling virgin "
                          "nameplate cases 65-155 (a virgin-case deploy past 64 also runs this "
                          "automatically). Idempotent; stock cases compute byte-equivalently; "
                          "explored bits live in the kit-reserved words at gEventGlobal bytes "
                          "2006-2017. Only --mod-folder (and optionally --dry-run) apply")
    wen.add_argument("--fresh", action="store_true",
                     help="re-read this block's terrain/object from PRISTINE p0data, ignoring any already-deployed "
                          "override -- use when RE-doing a block (a flatten pad or a kept building otherwise COMPOUNDS "
                          "on each re-run). Drops other entrances' event tiles in the same block.")
    wen.add_argument("--dry-run", action="store_true",
                     help="compute + print the full plan (dispatchers, case, tiles, building) without writing anything")
    wen.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the written terrain/building override(s) to Disc4 (THE DISC-4 GAP; "
                          "default: mirror)")
    wen.set_defaults(func=_cmd_world_entrance)

    wfu = sub.add_parser("world-fuse",
                         help="validate + deploy a multi-placement transplant LAYOUT (the cross-donor FUSE) "
                              "-- or a full COMPOSED WORLD from one toml (base mint -> relief -> nav-stamp "
                              "tiers, with a world_manifest.json md5 record + foreign-overwrite refusal). "
                              "Needs the WorldMeshOverride engine patch.")
    wfu.add_argument("layout", help="a .toml of [[placement]] tables: cell=[X,Y] donor=[DX,DY] size=[NX,NY] "
                                    "(optional rot / shift / land_margin / strips / grow_cut / grow_cut_z). "
                                    "COMPOSE tables (audit rec 16, run in fixed tier order regardless of "
                                    "document position): [[island]] (the world-island mint), [[river]] "
                                    "(world-river's carry: donor, at=[DX,DZ] -- \"auto\" on --dry-run only --, "
                                    "area, apron; the same pipeline, so the same bytes), [[sink]] (world-sink: "
                                    "at=[WX,WZ], cluster, allow_entrances, fresh; with its disc-4 replay), "
                                    "[[mountain]]/[[forest]]/[[hill]] (interior relief on the DEPLOYED base), "
                                    "[[coastnav]]/[[rim_retile]] (nav stamps). Each table takes its verb's own "
                                    "argument names; unknown keys refuse. Inside a tier, rows with step = N run "
                                    "first, in step order (the World tab's saved recipes carry it). The compose "
                                    "writes world_manifest.json "
                                    "beside the deploys and REFUSES over manifest-diverged files without "
                                    "--allow-overwrite")
    wfu.add_argument("--mod-folder", required=True, help="the stacked FolderNames mod folder to deploy into")
    wfu.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wfu.add_argument("--target-disc", type=int, default=None,
                     help="deploy the layout (and run the collision pre-check) in THIS disc's namespace "
                          "instead of --disc's. --disc stays the STOCK read disc for every donor byte. "
                          "Use 9 for a Path D synthetic world.")
    wfu.add_argument("--all-sea-target", action="store_true",
                     help="the target grid is ALL SEA (a blank Path D world), so skip each placement's "
                          "open-ocean/real-land probe that reads the unrelated real disc. Do NOT pass this "
                          "for an s75 CLONE target -- the probe is correct there and must keep running.")
    wfu.add_argument("--allow-overwrite", action="store_true",
                     help="deploy even where target cells already have override files on disk (re-deploying "
                          "the same layout is the normal iteration flow; without this flag a collision refuses "
                          "so an unrelated island can't be silently clobbered)")
    wfu.add_argument("--dry-run", action="store_true",
                     help="validate the whole layout (placement gates + rect overlap + fuse borders + "
                          "collisions) and print the verdicts without writing anything")
    wfu.add_argument("--skip-mirror", action="store_true",
                     help="don't auto-mirror the deployed layout's overrides to Disc4 (THE DISC-4 GAP; default: mirror)")
    wfu.set_defaults(func=_cmd_world_fuse)

    wev = sub.add_parser("world-environment",
                         help="author overworld WEATHER / effects: emit Memoria's Environment.txt (force mist on/off, "
                              "add rain / weather-light zones, toggle world effects, force place alternate-forms) into "
                              "a mod folder from a [world_environment] toml. No DLL (stock-Memoria seam); relaunch to apply.")
    wev.add_argument("config", help="a .toml with a [world_environment] table: mist/disc4 = true|false|<NCalc>, plus "
                                    "[[world_environment.rain]] / [[..light]] / [[..effect]] / [[..place]] lists "
                                    "(a bare doc with those keys also works). Each place/effect/mist/disc4 line "
                                    "replaces what lower-priority mod folders set for it; stack = \"combine\" ORs "
                                    "with them instead")
    wev.add_argument("--mod-folder", required=True,
                     help="the FolderNames mod folder to write into (e.g. FF9CustomMap); file -> "
                          "<mod>/StreamingAssets/Data/World/Environment.txt")
    wev.add_argument("--dry-run", action="store_true", help="print the Environment.txt it would write, write nothing")
    wev.set_defaults(func=_cmd_world_environment)

    wmm = sub.add_parser("world-minimap",
                         help="draw a mod folder's deployed overworld LAND onto the in-game all-world map "
                              "image (the mod-overridable world_map_full_all.png) -- the custom continent "
                              "appears on the map -- and take off the land it REMOVED (world-sink, an in-place "
                              "coast cut), repainted as the sea round it, on the Mist map too. Data-derived: "
                              "the engine's own 1536x1280 projection onto the image's registered art rect, "
                              "colours sampled from how the map draws real islets; the erase finds each island "
                              "on the painted chart itself (it sits up to ~15px off the geometry). No DLL; "
                              "relaunch to apply. NOTE: the override must sit ABOVE any "
                              "folder shipping its own map PNG (e.g. MoguriMain) in Memoria.ini FolderNames "
                              "AND Priorities (edit BOTH, same order -- the launcher rewrites FolderNames "
                              "from Priorities when it starts).")
    wmm.add_argument("--mod-folder", required=True,
                     help="the FolderNames mod folder whose WorldMap terrain to draw + where the PNG lands")
    wmm.add_argument("--disc", type=int, default=1, help="world disc (default 1)")
    wmm.add_argument("--target-disc", type=int, default=None,
                     help="scan THIS disc's deployed-override namespace instead of --disc's (use 9 for a "
                          "Path D synthetic world). WARNING: the sprite override is per MOD FOLDER, not per "
                          "disc -- compositing one namespace overwrites the map a composite of another produced.")
    wmm.add_argument("--dry-run", action="store_true", help="report the plan, write nothing")
    wmm.set_defaults(func=_cmd_world_minimap)

    wrd = sub.add_parser("world-render",
                         help="offline textured RENDER of deployed overworld blocks (the promoted Path D "
                              "render gate): engine-faithful stills -- UNLIT, NEAREST, alpha-0=white, "
                              "game-eye cull -- so an agent can SEE geometry without a playtest. "
                              "READ-ONLY over the install; needs numpy (pip install ff9mapkit[image]). "
                              "A report, never a gate: a clean render is a regression harness, NOT an "
                              "oracle -- owner playtests remain the verdict.")
    tgt = wrd.add_mutually_exclusive_group(required=True)
    tgt.add_argument("--around", metavar="WX,WZ",
                     help="derive cameras at this world-coord target: 1 ortho top + 4 near-top-down "
                          "close_* (~60 deg, the owner_close class) + 4 low graze_* (near edge-on to "
                          "the waterline) + 1 overview, from all four azimuths (the rig cannot know "
                          "which side the sea is on)")
    tgt.add_argument("--preset", help="a committed site+camera preset (bench-vshore = the Path D "
                                      "V-shore bench, byte-comparable with the study's renders)")
    wrd.add_argument("--radius", type=float, default=96.0,
                     help="--around block-cover radius in world units (default 96 -- the target block "
                          "plus its ring; absent blocks skip free)")
    wrd.add_argument("--ground-y", type=float, default=None,
                     help="waterline/ground height anchoring the --around rig (default: median Terrain "
                          "vert height within 8u of the target)")
    wrd.add_argument("--disc", type=int, default=None, help="world disc (default 9, the Path D world)")
    wrd.add_argument("--mod-folder", default=None,
                     help="the FolderNames mod folder whose deployed WorldMap tree to read "
                          "(default FF9CustomMap-world)")
    wrd.add_argument("--mod-root", default=None, metavar="DIR",
                     help="read the overrides from DIR (laid out as a mod folder: FF9_Data/WorldMap/...) in place of "
                          "a mod folder inside the install -- a scratch build that never touched the game")
    wrd.add_argument("--views", default=None,
                     help="comma-separated subset of view names to render (default: all)")
    wrd.add_argument("--stock", action="store_true",
                     help="draw what the ENGINE binds where no override file exists: stock land under the overrides, "
                          "open sea round them, and a Donor.txt cell's free-riding donor parts (a carried river or "
                          "falls that is not an override). Default: the deployed override files only")
    wrd.add_argument("--out", default="out/world_render", help="PNG output dir (default out/world_render)")
    wrd.add_argument("--diff", default=None, metavar="DIR",
                     help="pixel-diff each view against DIR/<view>.png from a prior run; REPORTED, "
                          "never a failure (every world edit changes pixels by design)")
    wrd.set_defaults(func=_cmd_world_render)

    wlg = sub.add_parser("world-ledger",
                         help="read the world DEPLOY LEDGER (.ff9world.jsonl -- every deploy_override "
                              "write appends cell/part/discs/sha256/kit/utc/argv): the last write per "
                              "target, and with --drift every deployed .ff9mesh whose bytes match no "
                              "ledger entry (a hand edit, another session's era, or a pre-ledger "
                              "deploy). Reconciliation, never quality scoring.")
    wlg.add_argument("--mod-folder", default=None,
                     help="the FolderNames mod folder whose ledger + WorldMap tree to read (default: "
                          "$FF9_MOD_FOLDER, else this checkout's .ff9deploy.toml pin, else FF9CustomMap)")
    wlg.add_argument("--disc", type=int, default=None, help="only this write-disc namespace")
    wlg.add_argument("--drift", action="store_true",
                     help="judge every deployed world file (meshes and Donor.txt sidecars) by its own last ledger "
                          "row: stale (put back behind the ledger), foreign, or unledgered")
    wlg.add_argument("--repair", action="store_true",
                     help="re-ledger the STALE files (bytes an earlier row of theirs names) under the writer whose "
                          "bytes they are; foreign and unledgered files are never touched. Parks the ledger first")
    wlg.add_argument("--game", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    wlg.set_defaults(func=_cmd_world_ledger)

    wbl = sub.add_parser("world-blank",
                         help="start (or take back) a BLANK WORLD: a third overworld of open sea for land you make "
                              "yourself (world 9013, its land under Disc9; needs the custom engine, s71-s75)")
    wbl.add_argument("--mod-folder", default="FF9CustomMap-world",
                     help="the mod folder that registers the world (default FF9CustomMap-world)")
    wbl.add_argument("--id", type=int, default=9013, help="the world's id, 9013-9099 (default 9013)")
    wbl.add_argument("--name", default="WORLD13", help="its dispatcher's name, EVT_WORLD_<NAME> (default WORLD13)")
    wbl.add_argument("--status", action="store_true", help="say whether the folder registers one; write nothing")
    wbl.add_argument("--remove", action="store_true",
                     help="take the registration and its dispatcher copies back (the world's land stays)")
    wbl.add_argument("--dry-run", action="store_true", help="say what would be written; write nothing")
    wbl.add_argument("--report-json", default=None, metavar="PATH", help="also write the result as JSON to PATH")
    wbl.set_defaults(func=_cmd_world_blank)

    wfm = sub.add_parser("world-forms",
                         help="list the 26 overworld cells that switch block form with a story place (Alexandria "
                              "destroyed, Cleyra gone, the Water Shrine opened ...), and check a mod folder for "
                              "overrides that replace only one form: a Terrain/Object edit there vanishes when the "
                              "place switches unless a Terrain2/Object2 override covers form 2. Exit 1 on one.")
    wfm.add_argument("--mod-folder", default=None, help="check this mod folder's deployed overrides")
    wfm.add_argument("--stack", action="store_true", help="check every Memoria.ini FolderNames folder")
    wfm.add_argument("--arm", type=int, nargs=2, metavar=("X", "Y"),
                     help="make ANY other cell switch with the story (needs the custom engine, patch s92): write its "
                          "Form.txt; with --when. Then edit its alternate ground with world-terrain --form 2")
    wfm.add_argument("--when", default=None,
                     help="with --arm: the NCalc condition (as in Environment.txt); with --building2/--entrance2: arm "
                          "the block on it in the same call, discs 1 and 4, once the edit has planned (the story card, "
                          "rung C29). e.g. "
                          "\"(GetEventGlobalByte(1089) & 1) != 0\" or \"ScenarioCounter >= 6000\"")
    wfm.add_argument("--disarm", type=int, nargs=2, metavar=("X", "Y"), help="remove a cell's Form.txt")
    wfm.add_argument("--building2", nargs=3, metavar=("X", "Y", "WHAT"),
                     help="an ARMED custom cell's building in form 2 (custom engine, patches s92 + s93): 'none' removes "
                          "its stock building there (the hole under it is filled from the ground around it, or the "
                          "edit is refused); PATH.obj shows that building instead (render only; the ground under its "
                          "footprint blocks), also on a cell with no building; 'keep' undoes it (the form-1 building "
                          "stays). Replayed on disc 4 when the cell is armed there too")
    wfm.add_argument("--entrance2", nargs=3, metavar=("X", "Y", "MODE"),
                     help="an ARMED custom cell's entrance in form 2 (custom engine, patch s92): 'off' closes it when "
                          "the cell switches, 'only' opens it only then (the form-1 ground loses its entrance tiles), "
                          "'both' undoes either. Only the tiles' event bits change; replayed on disc 4 when the cell "
                          "is armed there too")
    wfm.add_argument("--at", type=float, nargs=2, metavar=("WX", "WZ"), default=None,
                     help="with --building2 PATH.obj: where the building's centre goes (default the cell centre)")
    wfm.add_argument("--dry-run", action="store_true",
                     help="with --building2/--entrance2: plan and gate, write nothing")
    wfm.add_argument("--disc", type=int, default=1,
                     help="with --arm/--disarm/--building2/--entrance2: the override namespace (default 1)")
    wfm.add_argument("--report-json", default=None, metavar="PATH",
                     help="with --building2/--entrance2: write the verdict as JSON (the World tab's story card reads it)")
    wfm.add_argument("--game", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    wfm.set_defaults(func=_cmd_world_forms)

    wrb = sub.add_parser("world-readback",
                         help="reconcile an s22 debug-menu block DUMP (engine ACTUALS: every child "
                              "mesh, the walkmeshes the Raycast reads, the bound material/shader/"
                              "texture) against the deployed override tree -- vert-for-vert at "
                              "float32 width, plus the walk IDALL set. The one instrument that "
                              "measures the ENGINE instead of our intent. Human-in-the-loop: with "
                              "the game running and the block loaded, press ~ -> Go -> Dump block, "
                              "then point this at ff9mk_dumps/block_<x>_<y>/. Read-only report.")
    wrb.add_argument("dump_dir", help="the ff9mk_dumps/block_<x>_<y>/ directory the debug menu wrote")
    wrb.add_argument("--mod-folder", required=True,
                     help="the FolderNames mod folder whose deployed overrides to reconcile against")
    wrb.add_argument("--disc", type=int, required=True,
                     help="the write-disc namespace the dumped world runs on (9 for Path D)")
    wrb.add_argument("--game", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    wrb.set_defaults(func=_cmd_world_readback)

    wrm = sub.add_parser("world-rename-markers",
                         help="rename overworld minimap MARKER labels: rewrite the world text (block 68), shadowed "
                              "per-language into the mod folder. No DLL; relaunch to apply.")
    wrm.add_argument("config", help="a .toml with [[marker_rename]] entries: {name = <current label> | locid = "
                                    "<0-63>, to = <new label>}. A name renames every slot it owns (South Gate = 6-10).")
    wrm.add_argument("--mod-folder", required=True,
                     help="the FolderNames mod folder to write into (e.g. FF9CustomMap)")
    wrm.add_argument("--lang", default="all",
                     help="language to rename in (default: all 7; or a single us/uk/jp/es/fr/gr/it)")
    wrm.add_argument("--dry-run", action="store_true", help="print `locId (old) -> new`, write nothing")
    wrm.set_defaults(func=_cmd_world_rename_markers)

    wer = sub.add_parser("world-encounter-rate",
                         help="retune w_frameEventBattleProb -- the RAGTIME MOUSE spawn probability, NOT the "
                              "ordinary encounter rate: rewrite the world dispatchers' RunWorldCode(26) writes "
                              "per-language into a mod folder. No DLL (a plain .eb immediate rewrite); relaunch "
                              "to apply.")
    wer.add_argument("--mod-folder", required=True,
                     help="the FolderNames mod folder to write into (e.g. FF9CustomMap)")
    _grp = wer.add_mutually_exclusive_group(required=True)
    _grp.add_argument("--multiplier", type=float, metavar="F",
                      help="frequency multiplier: 2.0 = the Ragtime Mouse appears twice as often, 0.5 = half "
                           "(scales the shipped 231/365 probabilities, preserving their ratio; idempotent)")
    _grp.add_argument("--set", dest="set_prob", type=int, metavar="PROB",
                      help="force an absolute w_frameEventBattleProb everywhere (advanced; p = 1/(PROB+1), so "
                           "lower = a more frequent Mouse). e.g. 231 = the vanilla standard value")
    _grp.add_argument("--peaceful", action="store_true",
                      help="the Ragtime Mouse ~never appears (prob = 65535 -> p = 1/65536). This does NOT make "
                           "the overworld encounter-free -- ordinary random battles are untouched")
    wer.add_argument("--lang", default="all",
                     help="language to retune (default: all 7; or a single us/uk/jp/es/fr/gr/it)")
    wer.add_argument("--dry-run", action="store_true",
                     help="print the per-dispatcher before->after probabilities, write nothing")
    wer.set_defaults(func=_cmd_world_encounter_rate)

    wef = sub.add_parser("world-encounter-frequency",
                         help="retune the ORDINARY overworld encounter rate: the per-ZONE ENCRATE (0x57) "
                              "ladder the world dispatchers feed to ProcessEncount. This is the REAL rate "
                              "lever (world-encounter-rate moves the Ragtime Mouse). No DLL; relaunch to apply.")
    wef.add_argument("--mod-folder",
                     help="the FolderNames mod folder to write into (e.g. FF9CustomMap); required to deploy")
    _gf = wef.add_mutually_exclusive_group()
    _gf.add_argument("--multiplier", type=float, metavar="F",
                     help="encounter-FREQUENCY multiplier: 2.0 = twice as many battles, 0.5 = half. NOTE the "
                          "engine accumulates, so frequency goes as sqrt(encratio) -- the verb applies F**2 "
                          "for you. Preserves the game's relative danger; idempotent across re-runs")
    _gf.add_argument("--set", dest="set_freq", type=int, metavar="N",
                     help="force an absolute encratio (0-255) everywhere; higher = MORE battles. Stock runs "
                          "11-32 by zone; 0 disables ordinary encounters")
    _gf.add_argument("--peaceful", action="store_true",
                     help="encratio 0 -- genuinely no ordinary overworld battles (pair with "
                          "`world-encounter-rate --peaceful` to also retire the Ragtime Mouse)")
    wef.add_argument("--zone", type=int, action="append", metavar="Z",
                     help="restrict the edit to zone Z (0-24), repeatable; skips the standalone immediates. "
                          "Use --list to see the zone->areas map")
    wef.add_argument("--list", action="store_true",
                     help="print the current per-zone ladder (+ each zone's areas) and exit; writes nothing")
    wef.add_argument("--lang", default="all",
                     help="language to retune (default: all 7; or a single us/uk/jp/es/fr/gr/it)")
    wef.add_argument("--dry-run", action="store_true",
                     help="print the per-dispatcher before->after values, write nothing")
    wef.set_defaults(func=_cmd_world_encounter_frequency)

    wet = sub.add_parser("world-encounters",
                         help="inspect / re-table the overworld random-encounter TABLE (discmr.img): which battle "
                              "scenes spawn on which terrain. --list dumps it; --config applies edits + deploys a "
                              "discmr.img override. No DLL (AssetManager mod-override); relaunch to apply.")
    wet.add_argument("--disc", type=int, default=1, choices=[1, 4],   # a REAL read disc: discmr.img only exists for 1/4
                     help="which disc's discmr.img (default 1; disc 4 has its own late-game table)")
    wet.add_argument("--list", action="store_true", help="inspect the table (per-topograph summary), write nothing")
    wet.add_argument("--zones", action="store_true",
                     help="inspect by ZONE (the selection unit): each zone's areas, record slice + topographs")
    wet.add_argument("--all", action="store_true", help="with --list: print every one of the 355 records")
    wet.add_argument("--config", help="a .toml with [[set]] (all|index|area|zone|topograph[+fog] -> scene[]/pattern/"
                                      "pad) and/or [remap] (old_scene_id = new_scene_id) edits; [encounters] or bare doc")
    wet.add_argument("--mod-folder", default=argparse.SUPPRESS,
                     help="mod folder to deploy the modified discmr.img into (default FF9CustomMap)")
    wet.add_argument("--dry-run", action="store_true", help="with --config: print the edit summary, write nothing")
    wet.set_defaults(func=_cmd_world_encounters)

    bsc = sub.add_parser("battle-scene",
                         help="inspect a real battle scene's enemy data (stats/affinities/rewards/attacks)")
    bsc.add_argument("donor", help="battle scene name to inspect, e.g. EF_R007 (see `battle-list --scenes`)")
    bsc.set_defaults(func=_cmd_battle_scene)

    bsim = sub.add_parser("battle-sim",
                          help="fight a scenario file many times outside the game: win rate, length, cost")
    bsim.add_argument("scenario", help="a scenario .toml: [[party]] members, a [bag], one or more [[fight]] scenes")
    bsim.add_argument("--tries", type=int, default=0, help="fights per result (default: the file's, else 1000)")
    bsim.add_argument("--seed", type=int, default=None, help="dice seed -- the same seed gives the same result")
    bsim.add_argument("--policy", action="append", choices=("careful", "careless"),
                      help="which simulated player (repeatable; default both)")
    bsim.add_argument("--trace", action="store_true", help="print ONE fight blow by blow instead of the statistics")
    bsim.set_defaults(func=_cmd_battle_sim)

    bai = sub.add_parser("battle-ai",
                         help="disassemble a battle scene's enemy AI (EVT_BATTLE_<scene>.eb) -- read-only")
    bai.add_argument("donor", nargs="?", help="battle scene name, e.g. EF_R007 (see `battle-list --scenes`)")
    bai.add_argument("--sites", action="store_true",
                     help="list patchable AI constants (offset/value) for [[scene.ai_patch]] instead of the disasm")
    bai.add_argument("--asm", metavar="EXPR",
                     help="assemble an AI expression (e.g. \"{B_CURHP const(50) B_LT B_EXPR_END}\") -> its bytes; "
                          "the inverse of the disassembled expression form -- no scene needed")
    bai.add_argument("--asm-block", metavar="SRC", dest="asm_block",
                     help="assemble an AI COMMAND block -> its bytes + a re-disasm proof; ';' separates lines "
                          "(e.g. \"JMP_IF(end); SET({B_CURHP const(1) B_LT B_EXPR_END}); end:; RET()\") -- no scene")
    bai.add_argument("--lint", action="store_true",
                     help="lint the scene's enemy AI offline (decode / jump bounds / reachable RET / Attack-index "
                          "range); exit 1 if any issue is found")
    bai.set_defaults(func=_cmd_battle_ai)

    bsq = sub.add_parser("battle-seq",
                         help="disassemble / lint / assemble a battle scene's attack sequences (btlseq.raw17)")
    bsq.add_argument("donor", nargs="?", help="battle scene name, e.g. EF_R007 (see `battle-list --scenes`)")
    bsq.add_argument("--sites", action="store_true",
                     help="list patchable sequence operands (offset/value) for [[scene.seq_patch]] instead of the "
                          "disasm")
    bsq.add_argument("--asm", metavar="SRC",
                     help="assemble a sequence source (e.g. \"WaitAnim; Anim(anim_code=0); Calc; End\") -> its "
                          "bytes + a re-disasm proof; the inverse of the disassembly -- no scene needed")
    bsq.add_argument("--lint", action="store_true",
                     help="lint the scene's sequences offline (Anim-code range etc.); exit 1 if any issue is found")
    bsq.set_defaults(func=_cmd_battle_seq)

    ch = sub.add_parser("characters",
                        help="list the playable characters' base stats (the [[character]] / [[leveling]] targets)")
    ch.set_defaults(func=_cmd_characters)

    ag = sub.add_parser("ability-gems",
                        help="list support abilities + gem costs (the [[ability_gem]] targets)")
    ag.add_argument("-f", "--filter", help="only show abilities whose name contains this")
    ag.set_defaults(func=_cmd_ability_gems)

    afp = sub.add_parser("ability-features",
                         help="preview the AbilityFeatures.txt a field.toml emits (SA/AA/CMD ability-effect DSL)")
    afp.add_argument("toml", nargs="?", default=None, help="field.toml to preview (omit for the tag/name reference)")
    afp.add_argument("--tags", action="store_true", help="list the SA names + the legal [code=...] tags per kind")
    afp.add_argument("--game", default=argparse.SUPPRESS, help="FF9 install dir (only needed to resolve an >AA ability by NAME)")
    afp.set_defaults(func=_cmd_ability_features)

    bp = sub.add_parser("battle-patch",
                        help="preview the BattlePatch.txt a field.toml emits (enemy/attack/scene tuning by name)")
    bp.add_argument("toml", nargs="?", default=None, help="field.toml to preview (omit when using --fields)")
    bp.add_argument("--fields", action="store_true",
                    help="list the tunable [PatchableField] names by token instead of previewing a toml")
    bp.set_defaults(func=_cmd_battle_patch)

    bt = sub.add_parser("battle-telemetry",
                        help="log every battle calc to a JSONL (the Scripts-DLL Overload hook) -- install into "
                             "a live mod folder, --off to remove, --report to summarize a capture")
    bt.add_argument("mod_folder", nargs="?", default=None,
                    help="live mod folder to instrument -- a name (resolved in the game install, e.g. "
                         "FF9CustomMap) or a path; omit with --report/--clear")
    bt.add_argument("--off", action="store_true", help="remove the hook + recompile the mod DLL without it")
    bt.add_argument("--report", nargs="?", const="", default=None, metavar="JSONL",
                    help="summarize a captured telemetry file (default: <game>/ff9mk_battle_telemetry.jsonl)")
    bt.add_argument("--clear", action="store_true", help="delete the captured JSONL (start a fresh session)")
    bt.add_argument("--game", default=argparse.SUPPRESS, help="path to the FF9 install (default: auto-detect)")
    bt.set_defaults(func=_cmd_battle_telemetry)

    an = sub.add_parser("animations", help="list a character's cutscene gestures (pick by name)")
    an.add_argument("character", nargs="?", help="vivi / zidane / garnet / steiner / freya / quina / eiko / amarant")
    an.add_argument("-f", "--filter", help="only show gestures whose name contains this")
    an.add_argument("--ids", action="store_true", help="also print each gesture's numeric anim id")
    an.set_defaults(func=_cmd_animations)

    it = sub.add_parser("items", help="list FF9 item names + ids (give_item by name); --abilities lists "
                                      "ability names for items-set-ap")
    it.add_argument("-f", "--filter", help="only show items/abilities whose name (or token) contains this")
    it.add_argument("--abilities", action="store_true",
                    help="list each character's learnable abilities (name / AA:X-SA:X token / AP) instead of items")
    it.set_defaults(func=_cmd_items)

    ar = sub.add_parser("archetypes", help="list built-in NPC archetypes (place a common NPC by name)")
    ar.set_defaults(func=_cmd_archetypes)

    md = sub.add_parser("models", help="browse actor/field models; name one to see its animations")
    md.add_argument("pattern", nargs="?", default=None,
                    help="name/token substring to filter, or an exact model name/id for detail")
    md.add_argument("-g", "--group", help="filter by group (MAIN/NPC/MON/ACC/SUB/WEP) or kind (npc/playable/...)")
    md.add_argument("--field", action="store_true", help="only field-form models (the ones you place as NPCs)")
    md.add_argument("--anims", action="store_true", help="also show each model's gesture count")
    md.set_defaults(func=_cmd_models)

    sc = sub.add_parser("scenes", help="list FF9 battle-scene (encounter) ids by name")
    sc.add_argument("pattern", nargs="?", default=None, help="name substring (e.g. ef, e006, 302)")
    sc.set_defaults(func=_cmd_scenes)

    enc = sub.add_parser("encounters",
                         help="browse battle LOCATIONS: what battles are in a real place, and where a monster "
                              "appears (joins the .eb field census + region_catalog + monster names). Unlike "
                              "`scenes` (a bare BSC_ id/name catalog list, no place or monster join) and "
                              "`world-encounters` (the OVERWORLD terrain encounter TABLE only), this covers "
                              "field-scoped town/dungeon/boss battles. No args = summary browse.")
    enc.add_argument("query", nargs="?", default=None,
                     help="a place name/zone token (e.g. 'Evil Forest'), a monster name (e.g. 'Goblin'), or a "
                          "BSC_ scene name/id -- auto-detected (force one axis with --monster/--place)")
    _enc_axis = enc.add_mutually_exclusive_group()
    _enc_axis.add_argument("--monster", action="store_true", help="force `query` to be read as a monster name")
    _enc_axis.add_argument("--place", action="store_true",
                           help="force `query` to be read as a place name/zone token")
    enc.add_argument("--scene", metavar="ID|NAME", default=None,
                     help="one scene's full detail (places it's fought + monster/attack names): a raw id, a "
                          "full BSC_ name, or the short donor-style name `battle-scene` takes (e.g. EF_R007)")
    enc.add_argument("--unresolved", action="store_true",
                     help="list the honest coverage gaps instead: scene classification totals, "
                          "computed-operand fields, junk scene ids, name gaps, and fields never placed")
    enc.add_argument("--lang", default="us", choices=["us", "uk", "fr", "gr", "it", "es", "jp"],
                     help="language for monster/attack names (default us)")
    enc.add_argument("--no-names", action="store_true", dest="no_names",
                     help="census + place data only -- reuse the cached map when one exists, else build "
                          "WITHOUT the raw16/text-pool name scan (no monster names shown, disables "
                          "--monster)")
    enc.add_argument("--force", action="store_true",
                     help="rebuild the cached battle-location map from the install instead of reusing it")
    enc.set_defaults(func=_cmd_encounters)

    sp = sub.add_parser("sps", help="list/decode/preview a field's SPS particle effects (fire/smoke/magic); needs UnityPy")
    sp.add_argument("field", nargs="?", default=None, help="a field id or FBG/mapid token (see `ff9mapkit list-fields`)")
    sp.add_argument("--templates", action="store_true", help="list the [[sps]] creator templates (fire/smoke/...)")
    sp.add_argument("--id", type=int, default=None, help="decode ONE effect by id (full facts)")
    sp.add_argument("--png", metavar="OUT", help="render the effect's frames to a contact-sheet PNG")
    sp.add_argument("--gif", metavar="OUT", help="render the effect to an animated GIF (~15 fps)")
    sp.add_argument("--scale", type=int, default=3, help="preview pixel scale (default 3)")
    sp.set_defaults(func=_cmd_sps)

    ct = sub.add_parser("catalog", help="search every reference catalog (models/items/scenes/fields) by name")
    ct.add_argument("query", help="substring to search across all catalogs")
    ct.add_argument("--limit", type=int, default=15, help="max rows per kind (default 15)")
    ct.set_defaults(func=_cmd_catalog)

    fl = sub.add_parser("flags", help="browse the FF9 story-flag registry (named vars / reserved regions / milestones)")
    fl.add_argument("filter", nargs="?", default=None, help="substring to filter by name or meaning")
    fl.set_defaults(func=_cmd_flags)

    fw = sub.add_parser("flags-writers",
                        help="which script the game loads sets a story flag (field, world and battle scripts in the "
                             "mod folders, read statically)")
    fw.add_argument("bits", nargs="*", type=int,
                    help="story flags (gEventGlobal bits); none = every flag in the safe band a loaded script sets")
    fw.add_argument("--json", action="store_true", help="print JSON instead of lines")
    fw.add_argument("--report-json", default=None, metavar="PATH", help="also write the JSON to PATH")
    fw.set_defaults(func=_cmd_flags_writers)

    fi = sub.add_parser("flags-inspect",
                        help="decode a save's story state (SavedData_ww.dat per slot, or a save JSON / Base64)")
    fi.add_argument("save", help="path to SavedData_ww.dat (per slot), a Memoria extra-save, a save JSON "
                                 "file / text, or a bare Base64 gEventGlobal blob")
    fi.add_argument("--all", action="store_true", help="also list the unmapped set bits")
    fi.set_defaults(func=_cmd_flags_inspect)

    ii = sub.add_parser("items-inspect",
                        help="decode a save's items / equipment / gil (read-only; from the Memoria extra file)")
    ii.add_argument("save", help="path to SavedData_ww.dat (per slot) or a Memoria extra-save file")
    ii.set_defaults(func=_cmd_items_inspect)

    sg = sub.add_parser("items-set-gil",
                        help="write a save's gil into the Memoria extra file (dry-run unless --apply)")
    sg.add_argument("save", help="a SavedData_ww_Memoria_*.dat extra file, OR a SavedData_ww.dat container "
                                 "(then pass --slot/--save-no or --autosave)")
    sg.add_argument("gil", type=int, help="the new gil value (0..9,999,999, the in-game cap)")
    sg.add_argument("--slot", type=int, default=None, help="0-indexed slot (container only; menu shows it +1)")
    sg.add_argument("--save-no", type=int, default=None, help="0-indexed save within the slot (container only)")
    sg.add_argument("--autosave", action="store_true", help="edit the autosave (container only)")
    sg.add_argument("--apply", action="store_true", help="actually write (default is a dry-run preview)")
    sg.add_argument("--no-backup", action="store_true", help="skip writing the <file>.bak backup on --apply")
    sg.set_defaults(func=_cmd_items_set_gil)

    def _add_save_target(p):                                            # the shared save-target flags
        p.add_argument("save", help="a SavedData_ww_Memoria_*.dat extra file, OR a SavedData_ww.dat container "
                                    "(then pass --slot/--save-no or --autosave)")
        p.add_argument("--slot", type=int, default=None, help="0-indexed slot (container only; menu shows it +1)")
        p.add_argument("--save-no", type=int, default=None, help="0-indexed save within the slot (container only)")
        p.add_argument("--autosave", action="store_true", help="edit the autosave (container only)")
        p.add_argument("--apply", action="store_true", help="actually write (default is a dry-run preview)")
        p.add_argument("--no-backup", action="store_true", help="skip the <file>.bak backup on --apply")

    si = sub.add_parser("items-set-item",
                        help="set an item's inventory count in the Memoria extra file (0 removes; dry-run "
                             "unless --apply)")
    _add_save_target(si)
    si.add_argument("item", help="item name or 0-254 id (e.g. Potion, 'Phoenix Down', 236)")
    si.add_argument("count", type=int, help="the new stack count (0 removes the item; clamps to 99)")
    si.set_defaults(func=_cmd_items_set_item)

    se = sub.add_parser("items-set-equip",
                        help="set one equip slot of one character in the Memoria extra file (dry-run unless "
                             "--apply)")
    _add_save_target(se)
    se.add_argument("character", help="CharacterId 0-11 or a name (Zidane..Beatrix, Dagger, Salamander)")
    se.add_argument("equip_slot", metavar="slot", help="weapon | head | wrist | armor | accessory (aliases "
                                                       "body, acc)")
    se.add_argument("item", help="item name/id to equip, or 'empty'/255 to unequip")
    se.set_defaults(func=_cmd_items_set_equip)

    sk = sub.add_parser("items-set-keyitem",
                        help="give / remove a KEY (important) item by name in the Memoria extra file (dry-run "
                             "unless --apply)")
    _add_save_target(sk)
    sk.add_argument("keyitem", help="key-item name (live from the install) or a 0-255 id")
    sk.add_argument("--remove", action="store_true", help="remove the key item (clear obtained + used)")
    sk.add_argument("--used", action="store_true", help="also mark it used (default: obtained, not used)")
    sk.add_argument("--not-obtained", action="store_true", help="mark known-but-not-obtained (rare)")
    sk.set_defaults(func=_cmd_items_set_keyitem)

    ss = sub.add_parser("items-set-stat",
                        help="set a character's permanent stat (Speed/Strength/Magic/Spirit) in the Memoria "
                             "extra file (dry-run unless --apply)")
    _add_save_target(ss)
    ss.add_argument("character", help="CharacterId 0-11 or a name (Zidane..Beatrix)")
    ss.add_argument("stat", help="Speed | Strength | Magic | Spirit")
    ss.add_argument("value", type=int, help="target value (Speed/Spirit cap 50, Strength/Magic cap 99)")
    ss.set_defaults(func=_cmd_items_set_stat)

    sa = sub.add_parser("items-set-ap",
                        help="set a character's ability AP / mastery in the Memoria extra file (dry-run unless "
                             "--apply)")
    _add_save_target(sa)
    sa.add_argument("character", help="CharacterId 0-11 or a name (Zidane..Beatrix)")
    sa.add_argument("ability", help="ability name, AA:X / SA:X token, numeric abil_id, or 'all'")
    sa.add_argument("value", help="master | max | forget | a number (0-255)")
    sa.set_defaults(func=_cmd_items_set_ap)

    fd = sub.add_parser("flags-diff",
                        help="diff two saves' story state (A -> B): what scenario/flags a beat changed")
    fd.add_argument("a", help="save A: SavedData_ww.dat / a Memoria extra-save / a save JSON file-or-text "
                              "/ a bare Base64 gEventGlobal blob")
    fd.add_argument("b", nargs="?", default=None,
                    help="save B (default: same source as A -- diff two slots of one save)")
    fd.add_argument("--slot-a", type=int, default=None, help="A's populated-slot index (default 0)")
    fd.add_argument("--slot-b", type=int, default=None,
                    help="B's populated-slot index (default 1 when B is omitted, else 0)")
    fd.add_argument("--all", action="store_true", help="also list the raw unmapped bit indices")
    fd.set_defaults(func=_cmd_flags_diff)

    # The 100%-completion journal. One parser + a positional `action` (the `walkmesh` idiom at :6440),
    # not nested subparsers. READ-ONLY by construction: no --apply, no write surface reachable from here.
    jr = sub.add_parser("journal",
                        # argparse %-expands help strings -> a literal percent must be doubled
                        help="read a save's 100%%-completion state (report / A->B diff / the row catalog)")
    jr.add_argument("action", choices=["report", "diff", "rows", "lint", "pages", "eb"],
                    help="report: one save ; diff: A->B ; rows: the row catalog (no save, no install) ; "
                         "lint: the row-schema + page-layout + walkthrough-catalog gate (exit 2 on a "
                         "violation) ; "
                         "pages: the in-game dashboard layout, every width measured ; "
                         "eb: the emitted .eb, disassembled")
    jr.add_argument("save", nargs="?", default=None,
                    help="SavedData_ww.dat (per slot), a Memoria extra-save, a save JSON file/text, "
                         "or a bare Base64 gEventGlobal blob")
    jr.add_argument("b", nargs="?", default=None, help="diff: save B (default: another slot of A)")
    jr.add_argument("--slot", type=int, default=None,
                    help="report: one populated-slot index (default: every populated slot)")
    jr.add_argument("--slot-a", type=int, default=None, help="diff: A's slot index (default 0)")
    jr.add_argument("--slot-b", type=int, default=None,
                    help="diff: B's slot index (default 1 when B is omitted, else 0)")
    from .journal import CATEGORIES as _J_CATEGORIES     # pure module: no game-data I/O at import
    jr.add_argument("--category", default=None, choices=list(_J_CATEGORIES),
                    help="show only one category")
    jr.add_argument("--all", action="store_true",
                    help="also show the untracked + dead rows (what the game does NOT keep)")
    jr.add_argument("--json", action="store_true", help="emit the rows as JSON (the catalog seed)")
    jr.add_argument("--page", default=None,
                    help="eb: disassemble ONE page's arm (default: the whole talk handler)")
    jr.add_argument("--offline", action="store_true",
                    help="lint/pages: skip the ONE check that reads the game install (the key-item "
                         "denominator bake). Without it, a machine that cannot read the install FAILS "
                         "rather than passing on a bake nobody verified")
    jr.set_defaults(func=_cmd_journal)

    from .save import WORLD_ACTORS as S_WORLD_ACTORS
    se = sub.add_parser("save-edit",
                        help="set a real FF9 save's story state (ScenarioCounter + flags) -- the 'recreate' verb")
    se.add_argument("save", help="path to SavedData_ww.dat (or a copy of it)")
    se.add_argument("--list", action="store_true", help="list the populated saves (slot/save, scenario, mognet locks) and exit")
    se.add_argument("--slot", type=int, help="save slot 0-9")
    se.add_argument("--save", dest="save_index", type=int, help="save 0-14 within the slot")
    se.add_argument("--block", type=int, help="raw data-block index (alternative to --slot/--save; 0 = autosave)")
    se.add_argument("--autosave", action="store_true", help="target the autosave block")
    se.add_argument("--scenario", help="set ScenarioCounter: a value (2500) or an area name (\"Ice Cavern\")")
    se.add_argument("--set", dest="set_flags", help="comma-separated flag indices (or [[flag]] names with --names) to SET")
    se.add_argument("--clear", dest="clear_flags", help="comma-separated flag indices to CLEAR")
    se.add_argument("--world-pos", dest="world_pos", metavar="X,Z",
                    help="relocate the OVERWORLD actor to world X,Z (e.g. \"272,-1142\"; leave one blank to keep "
                         "that axis). Y is ground-snapped. Only for an overworld save; pick a WALKABLE spot.")
    se.add_argument("--world-actor", dest="world_actor", choices=list(S_WORLD_ACTORS), default="player",
                    help="which overworld actor --world-pos moves: player (default) or chocobo (Choco's parked spot)")
    se.add_argument("--names", help="a field.toml/campaign.toml whose [[flag]] table names --set/--clear flags")
    se.add_argument("--out", help="write the edited save to this path (safe; leaves the original untouched)")
    se.add_argument("--in-place", action="store_true", help="overwrite the save (a timestamped .bak is made first)")
    se.set_defaults(func=_cmd_save_edit)

    ed = sub.add_parser("edit", help="open the form-based field-logic editor (no TOML hand-editing)")
    ed.add_argument("field", nargs="?", default=None, help="a .field.toml to open (optional)")
    ed.set_defaults(func=_cmd_edit)

    dl = sub.add_parser("dialogue", help="view a field.toml's authored dialogue + how each line wraps on "
                        "screen (or a campaign.toml: review every member field at once)")
    dl.add_argument("field", help="path to a .field.toml (or a campaign.toml to review the whole set)")
    dl.add_argument("--clean", action="store_true", help="strip FF9 control tags for a plain read")
    dl.set_defaults(func=_cmd_dialogue)

    di = sub.add_parser("dialogue-import",
                        help="read a REAL FF9 field's dialogue (or a built mod's, with --mod) -- 'NPC -> text'")
    di.add_argument("field", help="real field id or FBG name (e.g. 100, alxt); or a name/id in the --mod")
    di.add_argument("--lang", default="us", help="language block to read (default us)")
    di.add_argument("--mod", default=None,
                    help="read from a BUILT mod folder on disk instead of the install (no UnityPy needed); "
                         "e.g. --mod release/FF9CustomMap")
    di.add_argument("--zone-id", type=int, default=None, dest="zone_id",
                    help="the field's text-block id -> read <zone-id>.mes directly (else auto-detect by txid)")
    di.add_argument("--clean", action="store_true", help="strip FF9 control tags for a plain read")
    di.add_argument("--all", action="store_true", dest="show_all",
                    help="show ALL window calls incl. system/notification windows + repeated call sites "
                         "(default hides them: only real dialogue, de-duplicated)")
    di.add_argument("--out", default=None,
                    help="also write a JSON view here (use a .dialogue.json suffix -- SE-derived, gitignored)")
    di.set_defaults(func=_cmd_dialogue_import)

    fr = sub.add_parser("fork-report",
                        help="preview what a fork of a REAL field will/won't reproduce, offline (fidelity report)")
    fr.add_argument("field", help="real field id or FBG name (e.g. 354, dl_shp, lb_tmp) -- see `list-fields`")
    fr.add_argument("--explain", action="store_true",
                    help="decode each NPC's talk routine into readable English (dialogue + items + the funcs "
                         "it runs) -- shows WHY a render-only NPC needs --verbatim (--lang picks the dialogue's)")
    fr.add_argument("--trace", nargs="+", action="extend", metavar="RUN",
                    help="the STOCK side's story traces (the s88 engine's story.jsonl files, or harness run dirs "
                         "holding one; RUN#N picks one run of a file; repeatable): adds the TRACED story-writes "
                         "axis -- what this field's scripts actually wrote on those walks, each in how many runs, "
                         "held up against the static Story writes candidates. Give the field FIRST "
                         "(fork-report 351 --trace ...): the runs take every word after the flag")
    fr.add_argument("--fork-trace", nargs="+", action="extend", metavar="RUN",
                    help="the FORK side's traces (with --trace): the traced axis becomes the SET DIFFERENCE cut "
                         "to this field -- STOCK ONLY (the fork never wrote it here), FORK ONLY, UNSTABLE, seams, "
                         "clobbers, pre-empted values -- with the whole comparison's totals")
    _add_story_trace_sources(fr)
    fr.set_defaults(func=_cmd_fork_report)

    lmp = sub.add_parser("logic-map",
                         help="read-only legible map of a REAL field's whole .eb (entries/routines, the resolved "
                              "call graph, dialogue/item/flag effects) -- the inspectable view of a verbatim fork")
    lmp.add_argument("field", help="real field id or FBG name (e.g. 354, dl_shp) -- see `list-fields`")
    lmp.add_argument("--json", action="store_true",
                     help="emit the map as JSON (the generated [view]) instead of the readable transcript")
    lmp.set_defaults(func=_cmd_logic_map)

    chx = sub.add_parser("chocobo-export",
                         help="export a Chocobo Hot & Cold forest's dig PRIZE POOL + TIMER as an editable "
                              "[chocobo] block (paste into the verbatim fork's field.toml; unedited = byte-identical)")
    chx.add_argument("source", help="field id / FBG name (2950, ch_fst) or a verbatim project's field.toml")
    chx.set_defaults(func=_cmd_chocobo_export)

    le = sub.add_parser("lint-eb",
                        help="structurally lint a field's .eb (decode / jump+switch bounds / reachable terminator / "
                             "dangling RunScript) -- the offline soundness check for a verbatim fork or an edit")
    le.add_argument("field", help="a real field id/name OR a path to a .eb / verbatim .bin")
    le.set_defaults(func=_cmd_lint_eb)

    fdr = sub.add_parser("find-rooms",
                         help="sweep ALL fields for the best swap/demo test rooms (single-PC + swap-clean + close camera)")
    fdr.add_argument("--limit", type=int, default=20, help="max rooms to show (default 20)")
    fdr.add_argument("--max-fov", type=float, default=45.0,
                     help="upper FOV bound, degrees (default 45 = exclude wide establishing lenses; raise to widen)")
    fdr.set_defaults(func=_cmd_find_rooms)

    xt = sub.add_parser("extract-templates",
                        help="regenerate the kit's base assets from YOUR FF9 install (ships no game data)")
    xt.add_argument("--no-fixtures", action="store_true", help="skip the test fixtures (templates only)")
    xt.set_defaults(func=_cmd_extract_templates)

    su = sub.add_parser("setup",
                        help="one-shot post-install setup: find your FF9 install, remember it, extract base "
                             "assets, report Memoria status (--install-engine ZIP to install the engine bundle)")
    su.add_argument("--install-engine", metavar="ZIP", default=None,
                    help="also install the Dream World IX engine bundle (dwix-custom-memoria-*.zip) -- backs "
                         "up the originals; needed only to play FORKED real fields")
    su.add_argument("--game", default=argparse.SUPPRESS,
                    help="path to the FF9 install (default: auto-detect); remembered for every later command")
    su.add_argument("--force", action="store_true",
                    help="re-extract the base assets even if already present; with --install-engine, reinstall "
                         "the patches even if they're in place, or over a Memoria older than their base")
    su.add_argument("--no-extract", action="store_true", help="skip the base-asset extraction step")
    su.add_argument("--no-fixtures", action="store_true", help="skip test fixtures during extraction")
    su.set_defaults(func=_cmd_setup)

    dpf = sub.add_parser("deploy", aliases=["deploy-field"],
                         help="reversibly INSTALL one field.toml into the live game -- into a DEDICATED mod "
                              "folder, or with --id N merged by id into a SHARED one (the dev loop's deploy). "
                              "SAFE by default: prints the plan; --apply touches the game.")
    dpf.add_argument("field", help="path to the field.toml to install")
    dpf.add_argument("--id", type=int, default=None, dest="field_id",
                     help="deploy AT this field id, merged into a SHARED mod folder that other fields keep their "
                          "registrations in (what the Workspace's Build & Deploy does): this id's previous "
                          "deploy is reverted first, and revert_deploy_<id>.py undoes this one. Reach it in game "
                          "with ~ -> Warp to field <id>.")
    dpf.add_argument("--name", default=None, dest="slot_name",
                     help="with --id: the internal field name to deploy under (default TESTROOM at 4003, else "
                          "TEST<id>, so a test copy never overwrites the field's live files). Pass the field's own "
                          "name, with its own --id, to deploy it under its own identity.")
    dpf.add_argument("--text-block", type=int, default=None, dest="text_block",
                     help="with --id: the dialogue .mes block to deploy on (a fork deployed in place keeps its "
                          "donor's block)")
    dpf.add_argument("--mod-folder", dest="mod_folder", default=None,
                     help="mod folder to install into (default: a dedicated FF9CustomMap-<field name>; with --id, "
                          "$FF9_MOD_FOLDER > .ff9deploy.toml > the folder that the game already shows this room from > "
                          "FF9CustomMap)")
    dpf.add_argument("--out-dist", dest="out_dist", default=None,
                     help="keep the staged build here instead of a temp dir (for inspection)")
    dpf.add_argument("--allow-name-collision", action="store_true", dest="allow_name_collision",
                     help="install even when EVT/FBG names collide with another FolderNames folder (default ABORT)")
    dpf.add_argument("--allow-id-collision", action="store_true", dest="allow_id_collision",
                     help="install even when the field id collides with another FolderNames folder (default ABORT)")
    dpf.add_argument("--allow-drop", action="store_true", dest="allow_drop",
                     help="install into a folder holding OTHER fields, unregistering them (default ABORT). A "
                          "single-field install replaces its folder wholesale; iterate many fields into one "
                          "shared folder with --id instead.")
    dpf.add_argument("--game", default=argparse.SUPPRESS, help="game install path (default: auto-detect)")
    dpf.add_argument("--apply", action="store_true", help="ACTUALLY touch the game (default: dry-run, prints the plan)")
    modlist.add_flag(dpf)
    dpf.set_defaults(func=_cmd_deploy)

    dca = sub.add_parser("deploy-campaign",
                         help="reversibly INSTALL a built campaign into the live game + wire New Game (SAFE by "
                              "default: prints the plan; --apply touches the game). The installed-copy deploy.")
    dca.add_argument("target", help="path to campaign.toml (built fresh) OR a prebuilt dist/ directory")
    dca.add_argument("--mod-folder", dest="mod_folder", default=argparse.SUPPRESS,
                     help="Memoria mod folder to install into (default: the campaign's own mod_folder, else "
                          "FF9CustomMap)")
    dca.add_argument("--entry", default=None, help="New-Game entry: member name, field id, or omit for the manifest entry")
    dca.add_argument("--out-dist", dest="out_dist", default=None, help="where to stage the build (default: target/dist)")
    dca.add_argument("--allow-artless", action="store_true", dest="allow_artless",
                     help="install editable members that lack exported art (they render with NO background)")
    dca.add_argument("--no-warp", action="store_true", dest="no_warp", help="install the mod but skip New-Game wiring")
    dca.add_argument("--allow-name-collision", action="store_true", dest="allow_name_collision",
                     help="install even when EVT/FBG names collide with another FolderNames folder (default ABORT)")
    dca.add_argument("--allow-id-collision", action="store_true", dest="allow_id_collision",
                     help="install even when a field/scene id collides with another FolderNames folder (default ABORT)")
    dca.add_argument("--flag-base", type=int, default=None, dest="flag_base",
                     help="override the campaign's flag_base (how a hub's deploy keeps its campaigns' flags apart)")
    dca.add_argument("--own-text-blocks", action="store_true", dest="own_text_blocks",
                     help="file each room's dialogue under the room's own id, as a hub's deploy does: two campaigns that copy "
                          "rooms of one real place would otherwise ship the same file")
    dca.add_argument("--no-promote-csv", action="store_true", dest="no_promote_csv",
                     help="do NOT promote the entry field's start-state CSVs to the highest FolderNames folder")
    dca.add_argument("--promote-csv-to", dest="promote_csv_to", default=None,
                     help="folder to promote start-state CSVs into (default: the highest Memoria.ini FolderNames folder)")
    dca.add_argument("--apply", action="store_true", help="ACTUALLY touch the game (default: dry-run, prints the plan)")
    dca.add_argument("--reflow-flags", action="store_true", dest="reflow_flags",
                     help="deploy although rooms get other story flags than the game's copy or the last build has, so that "
                          "saves made with those don't fit (refused by default)")
    dca.add_argument("--allow-link-wipe", action="store_true", dest="allow_link_wipe",
                     help="install even though this folder carries links between campaigns that a "
                          "wholesale replace will revert (re-run deploy-journey to restore)")
    modlist.add_flag(dca)
    dca.set_defaults(func=_cmd_deploy_campaign)

    dje = sub.add_parser("deploy-journey",
                         help="deploy (or dry-run) a hub with all its stories into the live game, in one mod folder and with "
                              "one unified revert. Default = the dry-run playbook; --apply does the install.")
    dje.add_argument("journeys", help="path to a journeys.toml ([hub] + [[journey]] rows)")
    dje.add_argument("--apply", action="store_true",
                     help="ONE-SHOT: deploy every campaign + links + the hub field, one unified "
                          "revert (default is a dry-run that prints the playbook). New Game is NOT touched unless "
                          "you add --newgame hub|entry.")
    dje.add_argument("--newgame", choices=("none", "hub", "entry"), default="none",
                     help="where New Game lands (SINGLE-OWNER). none (default) = unchanged, reach "
                          "the hub via the debug menu (~). hub = the hub selector menu. entry = straight into the opening field "
                          "of the file's ONE story, which then sets the story's starting state itself, once.")
    dje.add_argument("--wire-newgame", action="store_const", const="hub", dest="newgame",
                     help="back-compat alias for --newgame hub.")
    dje.add_argument("--reflow-flags", action="store_true", dest="reflow_flags",
                     help="deploy although rooms or stories get other numbers than the game's copy or the last build has, so "
                          "that saves made with those don't fit (refused by default)")
    dje.add_argument("--apply-links", action="store_true", dest="apply_links",
                     help="WRITES to the game now (no --apply needed): re-apply ONLY the cross-campaign door links "
                          "(re-run after any campaign re-deploy); a revert script is written")
    dje.add_argument("--separate-folders", dest="single_folder", action="store_const", const=None, default="",
                     help="a mod folder for each campaign (its mod_folder) and one for the hub, instead of one for all: for "
                          "large forked campaigns that you want to deploy again one at a time")
    dje.add_argument("--single-folder", dest="single_folder", nargs="?", const="", metavar="NAME",
                     help="the name of the one mod folder (default FF9CustomMap-<hub>)")
    dje.add_argument("--allow-collision", action="store_true", dest="allow_collision",
                     help="(not with --separate-folders) install even if another mod folder has something else on one of its "
                          "ids or names, or stands above it with the same rooms")
    dje.add_argument("--hub-out", dest="hub_out", default=None,
                     help="path for the emitted hub field.toml (default: hub.field.toml beside the journeys.toml)")
    modlist.add_flag(dje)
    dje.set_defaults(func=_cmd_deploy_journey)

    ng = sub.add_parser("newgame",
                        help="point New Game at a deployed custom field id (creates the field-70 override from "
                             "stock; the opening FMV is preserved). The installed-copy New-Game wiring.")
    ng.add_argument("field_id", type=int, help="the field id New Game should land on (must be deployed/registered)")
    ng.add_argument("--mod-folder", dest="mod_folder", default=argparse.SUPPRESS,
                    help="mod folder to write the override into (default: the one New Game's entry is read from now, "
                         "such as a hub's, else FF9CustomMap)")
    ng.add_argument("--retarget", action="store_true",
                    help="PATCH an existing field-70 override instead of creating one from stock")
    ng.add_argument("--from", dest="frm", type=int, default=None,
                    help="(--retarget) the override's current target id (default: auto-detected)")
    ng.add_argument("--game", default=argparse.SUPPRESS, help="game install path (default: auto-detect)")
    ng.add_argument("--allow-unregistered", action="store_true", dest="allow_unregistered",
                    help="point New Game at a field no mod folder has yet (refused by default: New Game on it is a "
                         "black screen); deploy that field before you start the game")
    ng.add_argument("--dry-run", action="store_true", help="report only; write nothing")
    ng.set_defaults(func=_cmd_newgame)

    # Each verb's own --help says what it does: the one-line summary was only ever passed as help= (shown in the
    # top-level list), so `ff9mapkit doctor --help` printed a bare usage line. And name the verb slot plainly.
    for act in sub._choices_actions:
        sp = sub.choices.get(act.dest)
        if sp is not None and not sp.description and act.help:
            sp.description = act.help
        dep = sp._option_string_actions.get("--deploy") if sp is not None else None
        if dep is not None and dep.metavar == "MODFOLDER" and dep.help and "bare name" not in dep.help:
            dep.help += " (a bare name is that mod folder inside the game install; or give a full path)"
        part = sp._option_string_actions.get("--part") if sp is not None else None
        if part is not None and not part.help:
            part.help = "which world-map atlas: terrain (the ground) or object (structures)"
    sub.metavar = "<command>"
    return p


def _carry_global_mod_folder(args: argparse.Namespace, argv: list) -> None:
    """A root-level ``--mod-folder X`` (before the verb, as CLI.md documents global flags) reaches the verb.

    About 40 verbs define their own ``--mod-folder`` with a default (None = resolve from $FF9_MOD_FOLDER /
    .ff9deploy.toml, or a folder name), and argparse lets a subparser's default overwrite the root value -- so
    ``ff9mapkit --mod-folder MINE deploy f.toml`` planned into FF9CustomMap. The root flag can't simply be
    SUPPRESS-defaulted in each verb: its own default (FF9CustomMap) would then replace their None and skip the
    resolver. So: when the user TYPED it before the verb and not after, the typed value wins."""
    cmd = getattr(args, "_cmd", None)
    if not cmd or cmd not in argv:
        return
    i = argv.index(cmd)
    before, after = argv[:i], argv[i + 1:]

    def _given(xs):
        return any(a == "--mod-folder" or a.startswith("--mod-folder=") for a in xs)
    # Whether the user named a folder at all: a verb whose right default is its OWN (deploy-campaign: the
    # manifest's mod_folder) can't tell the root default FF9CustomMap from a typed one otherwise.
    args._mod_folder_typed = _given(before) or _given(after)
    if not _given(before) or _given(after):
        return
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--mod-folder")
    known, _ = pre.parse_known_args(before)
    if known.mod_folder is not None:
        args.mod_folder = known.mod_folder


def _resolve_deploy_folder(args: argparse.Namespace) -> None:
    """``--deploy MODFOLDER`` (the model-* / audio-import / playable-anims verbs) given as a bare NAME means the
    mod folder of that name in the game install, as ``--mod-folder`` does -- it used to be read as a path from
    the current folder, so ``--deploy FF9CustomMap`` run anywhere else quietly made ``./FF9CustomMap``. A path,
    or a name that is a folder right here, is kept as typed."""
    from pathlib import Path
    d = getattr(args, "deploy", None)
    if not isinstance(d, str) or not d or "/" in d or "\\" in d or Path(d).exists():
        return
    try:
        game = find_game_path(getattr(args, "game", None))
    except ConfigError:
        return                                            # the verb reports the missing install itself
    args.deploy = str(Path(game) / d)


def _hand_root_mod_folder_to_verb(parser: argparse.ArgumentParser, argv: list) -> list:
    """``ff9mapkit --mod-folder X <verb> ...``: when the verb has its OWN ``--mod-folder`` and the user didn't
    repeat it after the verb, pass X to the verb too -- before parsing, because two dozen world-* verbs mark
    theirs required and argparse refused the command before :func:`_carry_global_mod_folder` could run."""
    subs = next((a for a in parser._actions if isinstance(a, argparse._SubParsersAction)), None)
    if subs is None:
        return argv
    at = next((i for i, a in enumerate(argv) if a in subs.choices), None)
    if at is None:
        return argv
    before, after = argv[:at], argv[at + 1:]

    def _given(xs):
        return any(a == "--mod-folder" or a.startswith("--mod-folder=") for a in xs)
    if not _given(before) or _given(after) or "--mod-folder" not in subs.choices[argv[at]]._option_string_actions:
        return argv
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--mod-folder")
    known, _ = pre.parse_known_args(before)
    if known.mod_folder is None:
        return argv
    return argv + ["--mod-folder", known.mod_folder]


def main(argv: list[str] | None = None) -> int:
    # Before the parser prints anything: a verb's --help (world-entrance's holds a warning sign) raised
    # UnicodeEncodeError on a cp1252 console or pipe, a traceback where the help should be. Substitute, never raise.
    _safe_console()
    parser = build_parser()
    argv = _hand_root_mod_folder_to_verb(parser, sys.argv[1:] if argv is None else list(argv))
    args = parser.parse_args(argv)
    _carry_global_mod_folder(args, argv)
    _resolve_deploy_folder(args)
    try:
        from .world import mesh as _wm
        _wm.set_deploy_argv(sys.argv[1:] if argv is None else list(argv))
    except Exception:                                     # the ledger rides along; never blocks a verb
        pass
    try:
        return args.func(args)
    except FileNotFoundError as e:                        # a mistyped input path: one line, not a traceback
        print(f"ff9mapkit {getattr(args, '_cmd', '')}: file not found: {e.filename or e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
