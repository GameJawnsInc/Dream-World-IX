#!/usr/bin/env python3
"""Build any field.toml and deploy it to a custom field id (default 4003) reversibly. Reverts THIS id's
prior test first; OTHER ids' deploys are untouched, so multiple ids coexist in the shared install -- give
a branch/worktree its own slot:  python tools/deploy_field.py my.field.toml --id 5000

DEV LOOP (no relaunch): after deploying, press ~ (tilde) in-game to open the ff9mapkit debug menu, then
"Reload field" (re-reads the current field's mod files -- .eb / .mes / scene / walkmesh / art) or
"Warp to field" -> <id> to hop straight to this slot. So: edit field.toml -> deploy_field.py -> ~ ->
Reload/Warp. Only the FIRST use of a NEW id needs one relaunch (to register it in DictionaryPatch);
BattlePatch + engine DLL changes also need a relaunch.

Thin repo shim over ``ff9mapkit.deployfield.deploy_field_at_id`` -- the deploy algorithm itself (build, the
prelude revert, the locked per-id merge into the SHARED mod folder, the surgical revert script, the live-stack
guards) lives in the package, where an installed copy reaches it as ``ff9mapkit deploy --id N``. What stays
here is the dev loop's own: the per-worktree ``.ff9deploy.toml`` pin, the ``--id`` nag, the ``TEST<id>`` sandbox
name default, and the MAIN repo's ``backups/`` + ``tools/scroll_out/``.

Usage:  python tools/deploy_field.py <field.toml> [--id N] [--name NAME] [--text-block N] [--mod-folder F] [--no-mod-list]
"""
import os, sys
from pathlib import Path

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "ff9mapkit"))
sys.path.insert(0, KIT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tools/ -- for repo_root (a spec-loaded run lacks it)
from repo_root import main_repo_root

import argparse, tomllib
# Per-worktree deploy target: a gitignored .ff9deploy.toml at the repo root pins each worktree's OWN
# mod folder + slot id, so worktrees never share a DictionaryPatch.txt and can't clobber each other's
# registrations. Resolution order: CLI flag > $FF9_MOD_FOLDER > .ff9deploy.toml > where the game shows this room from (a
# journey's folder above the shared one; deployfield decides) > FF9CustomMap.
_REPO = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# TWO roots, deliberately distinct: _REPO is the RUNNING checkout (it owns the per-worktree
# .ff9deploy.toml pin and names this checkout in the deploy ledger), _MAIN is the main repo (it owns
# backups/ + tools/scroll_out). Rooting those at _REPO parked a deploy's ONLY backups + revert script
# in an ephemeral agent worktree: the live install kept the deploy while its undo evaporated with the
# tree (project-ff9-worktree-parked-backups). One shared scroll_out also lets the prelude find a
# slot's prior revert no matter which worktree wrote it.
_MAIN = main_repo_root()
def _worktree_cfg():
    f = _REPO / ".ff9deploy.toml"
    if f.is_file():
        try:
            return tomllib.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            # A checkout that PINNED its deploy target must never silently fall back to the SHARED default
            # folder -- that clobber is the exact hazard the pin exists to prevent, and a TOML typo used to
            # cause it with zero output. Deploy is the destructive path, so this ABORTS loudly (the
            # package's config._read_deploy_config stays soft for read-only verbs, but warns now too).
            print(f"!! {f} is unreadable/malformed ({e})\n"
                  f"!! refusing to guess a deploy target -- fix the file, or delete it to accept the "
                  f"shared defaults deliberately.", file=sys.stderr)
            sys.exit(2)
    return {}
_cfg = _worktree_cfg()
_def_folder = os.environ.get("FF9_MOD_FOLDER") or _cfg.get("mod_folder") or None
_def_id = int(_cfg.get("id", 4003))
_ap = argparse.ArgumentParser(description="Build a field.toml and deploy it reversibly to a custom field "
                                          "id, inside a per-worktree Memoria mod folder. Reach it via the "
                                          "debug menu (~)'s 'Warp to field'.")
_ap.add_argument("toml", help="path to the field.toml")
_ap.add_argument("--id", type=int, default=None,
                 help="custom field id to deploy into (e.g. 5000 to give a branch/worktree its own slot). "
                      "ALWAYS pass it explicitly: the fallback is the .ff9deploy.toml pin, else the SHARED "
                      "4003 sandbox, where another session's deploy can clobber yours.")
_ap.add_argument("--name", default=None,
                 help="internal field name (default TESTROOM for 4003, else TEST<id>)")
_ap.add_argument("--mod-folder", dest="mod_folder", default=_def_folder,
                 help="Memoria mod folder to deploy into (per-worktree isolation; default from $FF9_MOD_FOLDER / "
                      ".ff9deploy.toml, else the folder that the game already shows this room from, else FF9CustomMap)")
_ap.add_argument("--text-block", dest="text_block", type=int, default=_cfg.get("text_block"),
                 help="override the field's dialogue .mes block (mesID). Leave it out, here and in .ff9deploy.toml: "
                      "a new field's text goes in a block of its own id, a fork's in its donor's. A pinned block makes "
                      "every room deployed from this checkout overwrite the words of the one before.")
from ff9mapkit import modlist as _modlist
_modlist.add_flag(_ap)
_args = _ap.parse_args()
FID = _args.id if _args.id is not None else _def_id
if _args.id is None:
    # "always pass --id" was a doc-only mandate (CLAUDE.md, feedback-deploy-field-default-sandbox) with no
    # enforcement at the call site -- and the silent 4003 default is a shared slot every session can clobber.
    print("  !! no --id given -> defaulting to {} {}; pass --id explicitly.".format(
              FID, "(the .ff9deploy.toml pin)" if "id" in _cfg
              else "(the SHARED 4003 sandbox -- another session's deploy can clobber it)"),
          file=sys.stderr)

from ff9mapkit import deployfield as _df
# The custom-field slot is a SANDBOX: the test build is forced to id FID + a fixed name (TESTROOM at 4003, else
# TEST<id> -- deployfield.sandbox_name) unless --name says otherwise; the package band-checks FID first.
TEST_NAME = _args.name or _df.sandbox_name(FID)
BK = _MAIN / "backups"
OUT = _MAIN / "tools" / "scroll_out"
_report = _df.deploy_field_at_id(
    Path(_args.toml), field_id=FID, name=TEST_NAME, mod_folder=_args.mod_folder, text_block=_args.text_block,
    backups_dir=BK, reverts_dir=OUT, kit=KIT, checkout=_REPO, no_mod_list=_args.no_mod_list)
sys.exit(_report["rc"])
