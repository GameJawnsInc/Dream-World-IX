#!/usr/bin/env python3
"""Deploy a multi-campaign JOURNEY manifest in-game -- the orchestration step above ``deploy_campaign``.

Thin repo shim over :func:`ff9mapkit.deploy.deploy_journey` (the orchestration now lives in the package so
the installed ``ff9mapkit deploy-journey`` CLI shares it). This wrapper supplies the repo-flavored backup +
revert dirs (the MAIN repo's ``backups/`` + ``tools/scroll_out/``).

DEFAULT = a DRY-RUN: lint + print the resolved namespace + the ordered deploy PLAYBOOK. ``--apply`` runs the
whole playbook in one shot (each campaign -> the link rewrites -> the hub field) with ONE unified revert; it
does NOT touch New Game unless you add ``--newgame hub|entry`` (the field-70 override is SINGLE-OWNER). Its folders go
to the top of the game's mod list, unless you add ``--no-mod-list``. The hub and all its stories go into ONE mod folder;
``--separate-folders`` gives each campaign its own. ``--apply-links`` re-applies only the link ``.eb`` remaps. I cannot see the game (Hard Constraint §2): after --apply, relaunch it once and PLAYTEST.

Usage:
  py tools/deploy_journey.py <journeys.toml>                         # dry-run: lint + the deploy playbook
  py tools/deploy_journey.py <journeys.toml> --apply                 # ONE-SHOT: campaigns + links + hub (~ to reach)
  py tools/deploy_journey.py <journeys.toml> --apply --newgame hub    # ...and New Game -> the hub selector menu
  py tools/deploy_journey.py <journeys.toml> --apply-links           # apply ONLY the cross-campaign link .eb remaps
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
KIT = REPO / "ff9mapkit"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(HERE))                      # tools/ -- for repo_root (a spec-loaded run lacks it)

from repo_root import main_repo_root               # noqa: E402
from ff9mapkit import deploy, modlist              # noqa: E402

# The backup + revert dirs root at the MAIN repo, never at the RUNNING checkout (REPO): a journey --apply
# is the widest install we have (every campaign + the links + the hub) under ONE revert_journey.py, and
# rooting that at the checkout parked the whole set's only undo in an ephemeral agent worktree -- the game
# kept every installed folder while its undo evaporated with the tree (project-ff9-worktree-parked-backups).
MAIN = main_repo_root()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Deploy a multi-campaign journey manifest (orchestrator).")
    ap.add_argument("journeys", help="path to a journeys.toml ([hub] + [[journey]] rows)")
    ap.add_argument("--apply", action="store_true",
                    help="ONE-SHOT: deploy every campaign + links + the hub field, with one "
                         "unified revert (default is a dry-run that prints the playbook). New Game is NOT "
                         "touched unless you add --newgame hub|entry.")
    ap.add_argument("--newgame", choices=("none", "hub", "entry"), default="none",
                    help="where New Game lands (SINGLE-OWNER). none (default) = unchanged, reach "
                         "the hub via the debug menu (~). hub = the hub selector menu. entry = STRAIGHT into the opening field "
                         "(single-journey only; keeps the real opening FMV), which then sets the journey's starting "
                         "state itself, once.")
    ap.add_argument("--wire-newgame", action="store_const", const="hub", dest="newgame",
                    help="back-compat alias for --newgame hub.")
    ap.add_argument("--apply-links", action="store_true", dest="apply_links",
                    help="EXECUTE ONLY the cross-campaign link .eb remaps (re-run after any campaign re-deploy)")
    ap.add_argument("--separate-folders", dest="single_folder", action="store_const", const=None, default="",
                    help="a mod folder for each campaign (its mod_folder) and one for the hub, instead of one for all: for "
                         "large forked campaigns that you want to deploy again one at a time")
    ap.add_argument("--single-folder", dest="single_folder", nargs="?", const="", metavar="NAME",
                    help="the name of the one mod folder (default: FF9CustomMap-<hub>)")
    ap.add_argument("--allow-collision", action="store_true", dest="allow_collision",
                    help="(not with --separate-folders) install even if another mod folder has something else on one of its "
                         "ids or names, or stands above it with the same rooms")
    ap.add_argument("--hub-out", dest="hub_out", default=None,
                    help="path for the emitted hub field.toml (default: hub.field.toml beside the journeys.toml)")
    ap.add_argument("--reflow-flags", action="store_true", dest="reflow_flags",
                    help="deploy although rooms or stories get other numbers than the game's copy or the last build has, so "
                         "that saves made with those don't fit (refused by default)")
    modlist.add_flag(ap)
    args = ap.parse_args(argv)

    report = deploy.deploy_journey(
        args.journeys, apply=args.apply, newgame=args.newgame, apply_links=args.apply_links,
        single_folder=args.single_folder, allow_collision=args.allow_collision, hub_out=args.hub_out,
        allow_reflow=args.reflow_flags, no_mod_list=args.no_mod_list,
        backups_dir=MAIN / "backups", reverts_dir=MAIN / "tools" / "scroll_out")
    return report["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
