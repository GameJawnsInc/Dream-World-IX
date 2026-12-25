#!/usr/bin/env python3
"""Reversibly install a built import-chain CAMPAIGN into the live game + wire New Game to its entry field.

Thin repo shim over :func:`ff9mapkit.deploy.deploy_campaign` (the orchestration now lives in the package so
the installed ``ff9mapkit deploy-campaign`` CLI shares it). This wrapper supplies the repo-flavored backup +
revert dirs (the MAIN repo's ``backups/`` + ``tools/scroll_out/``) and the worktree ``.ff9deploy.toml``
mod-folder default.

The model is install_tworoom's: ONE set-wide snapshot of the campaign mod folder + a WHOLESALE replace with the
built dist + ONE ``revert_campaign.py``. New Game is wired by retargeting the shared FF9CustomMap field-70
override (-> the campaign's entry id). SAFE BY DEFAULT: prints the plan and stops; pass ``--apply`` to install.

Usage:
  py tools/deploy_campaign.py <campaign.toml>                 # dry-run (prints the plan + guards)
  py tools/deploy_campaign.py <campaign.toml> --apply         # install + wire New Game (retarget field-70)
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
KIT = REPO / "ff9mapkit"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(HERE))                      # tools/ -- for repo_root (a spec-loaded run lacks it)

from repo_root import main_repo_root               # noqa: E402
from ff9mapkit import deploy, modlist              # noqa: E402
from ff9mapkit.deploy import DeployError           # noqa: E402

# TWO roots, deliberately distinct (the same split as tools/deploy_field.py): REPO is the RUNNING checkout
# and owns the per-worktree .ff9deploy.toml deploy pin; MAIN is the main repo and owns backups/ +
# tools/scroll_out. Rooting those at REPO parked an install's ONLY snapshot and its revert_campaign.py in
# an ephemeral agent worktree -- the live install kept the wholesale replace while its undo evaporated with
# the tree (project-ff9-worktree-parked-backups).
MAIN = main_repo_root()


def _worktree_cfg() -> dict:
    """The worktree's gitignored .ff9deploy.toml (mod_folder + campaign_id_base), or {}."""
    import tomllib
    f = REPO / ".ff9deploy.toml"
    try:
        return tomllib.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except Exception:
        return {}


def resolve_mod_folder(cli_value: str | None) -> "str | None":
    """--mod-folder > $FF9_MOD_FOLDER > .ff9deploy.toml mod_folder > None: the campaign's OWN folder (its manifest's
    mod_folder), as ``ff9mapkit deploy-campaign`` does. It used to fall back to FF9CustomMap, so a campaign with a folder
    of its own wholesale-replaced the one every session shares."""
    return cli_value or os.environ.get("FF9_MOD_FOLDER") or _worktree_cfg().get("mod_folder")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Reversibly install a campaign mod + wire New Game (P4).")
    ap.add_argument("target", help="path to campaign.toml (built fresh) OR a prebuilt dist/ directory")
    ap.add_argument("--mod-folder", dest="mod_folder", default=None,
                    help="Memoria mod folder to install into (default: $FF9_MOD_FOLDER / .ff9deploy.toml / the campaign's own)")
    ap.add_argument("--entry", default=None, help="New-Game entry: member name, field id, or omit for the manifest entry")
    ap.add_argument("--stock", action="store_true", help=argparse.SUPPRESS)  # deprecated/no-op
    ap.add_argument("--out-dist", dest="out_dist", default=None, help="where to stage the build (default: temp)")
    ap.add_argument("--allow-artless", action="store_true", dest="allow_artless",
                    help="install editable members that lack exported art (they render with NO background)")
    ap.add_argument("--no-warp", action="store_true", dest="no_warp", help="install the mod but skip New-Game wiring")
    ap.add_argument("--allow-name-collision", action="store_true", dest="allow_name_collision",
                    help="install even when EVT/FBG names collide with another FolderNames folder (default: ABORT)")
    ap.add_argument("--allow-id-collision", action="store_true", dest="allow_id_collision",
                    help="install even when a field/scene id collides with another FolderNames folder (default: ABORT)")
    ap.add_argument("--flag-base", type=int, default=None, dest="flag_base",
                    help="override the campaign's flag_base (the JOURNEY assembler's disjoint-window lever)")
    ap.add_argument("--text-block-base", type=int, default=None, dest="text_block_base",
                    help="put the campaign's dialogue on text blocks counted from this number (the JOURNEY assembler's)")
    ap.add_argument("--no-promote-csv", action="store_true", dest="no_promote_csv",
                    help="do NOT promote the entry field's start-state CSVs to the highest FolderNames folder")
    ap.add_argument("--promote-csv-to", dest="promote_csv_to", default=None,
                    help="folder to promote start-state CSVs into (default: the highest Memoria.ini FolderNames folder)")
    ap.add_argument("--reflow-flags", action="store_true", dest="reflow_flags",
                    help="accept a build that MOVES an existing member's story-flag window or text "
                         "block vs this folder's last build (refused by default: those bits are "
                         "save-persistent, so a move invalidates every save made before it)")
    ap.add_argument("--apply", action="store_true", help="ACTUALLY touch the game (default: dry-run, prints the plan)")
    modlist.add_flag(ap)
    args = ap.parse_args(argv)
    if args.stock:
        print("note: --stock is deprecated and ignored -- deploy_campaign now retargets the field-70 override "
              "directly (New Game -> field 70 -> Field(entry)); there is no field-100 hop.", file=sys.stderr)

    try:
        report = deploy.deploy_campaign(
            args.target, mod_folder=resolve_mod_folder(args.mod_folder), entry=args.entry, apply=args.apply,
            allow_artless=args.allow_artless, no_warp=args.no_warp,
            allow_name_collision=args.allow_name_collision, allow_id_collision=args.allow_id_collision,
            flag_base=args.flag_base, text_block_base=args.text_block_base,
            no_promote_csv=args.no_promote_csv, promote_csv_to=args.promote_csv_to,
            out_dist=args.out_dist, allow_reflow=args.reflow_flags, no_mod_list=args.no_mod_list,
            backups_dir=MAIN / "backups", reverts_dir=MAIN / "tools" / "scroll_out")
    except DeployError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return report["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
