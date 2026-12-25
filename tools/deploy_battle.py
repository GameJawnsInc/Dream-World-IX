#!/usr/bin/env python3
"""Build a battle.toml and deploy the custom battle map / minted scene reversibly into the per-worktree
mod folder.

Thin repo shim over :func:`ff9mapkit.battle.deploy.deploy_battle` (the deploy itself lives in the package, so
the installed ``ff9mapkit battle-deploy`` verb and the Workspace share it). This wrapper supplies the repo
flavor: the MAIN repo's ``backups/`` + ``tools/scroll_out/`` and the worktree ``.ff9deploy.toml`` folder pin.

Mirrors tools/deploy_field.py for the battle pillar: reads the gitignored .ff9deploy.toml (mod_folder) at
the repo root, builds into a temp mod, then copies EVERY emitted file (the FBX/textures slot AND -- for a
tier-c MINT -- the raw16/raw17 scene assets, per-lang battle eb + .mes, and the static INB) into the live
mod folder, backing up anything it overwrites. It splices any BattleScene / BattleBackground patch lines
and writes a revert script.

--trigger-field N: also repoint field N's deployed encounter (SetRandomBattles) at the minted scene_id so
you can immediately fight it (reversible). The field must already be deployed with an encounter.

A pure FBX/texture override needs NO relaunch. A MINT (new BattleScene id), a BattlePatch line, or a mod folder that
the deploy switches on in the game's mod list needs ONE relaunch (the game reads all three only when it starts).

Usage:  py tools/deploy_battle.py <battle.toml> [--mod-folder NAME] [--trigger-field N] [--no-mod-list]
"""
import argparse
import os
import sys
import tomllib
from pathlib import Path

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "ff9mapkit"))
sys.path.insert(0, KIT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tools/ -- for repo_root
from repo_root import main_repo_root  # noqa: E402
from ff9mapkit import modlist  # noqa: E402
from ff9mapkit.battle.deploy import BattleDeployError, deploy_battle  # noqa: E402

# TWO roots, deliberately distinct (the same split as tools/deploy_field.py): REPO is the RUNNING checkout
# and owns the per-worktree .ff9deploy.toml deploy pin; MAIN is the main repo and owns backups/ +
# tools/scroll_out. Rooting those at REPO parked a deploy's ONLY pre-deploy backups and its revert script
# in an ephemeral agent worktree -- the live install kept the deploy while its undo evaporated with the
# tree (project-ff9-worktree-parked-backups). One shared scroll_out also means a battle's prior
# revert_battle_<BBG>.py is findable no matter which worktree wrote it.
REPO = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
MAIN = main_repo_root()


def _mod_folder_default():
    """CLI flag > $FF9_MOD_FOLDER > .ff9deploy.toml [mod_folder] > None -- the SAME order as tools/deploy_field.py and
    config.chosen_mod_folder. None = nobody named one: the deploy looks where the game has this battle, or the rooms of the
    campaign that lists it, before it takes FF9CustomMap (battle.deploy.folder_for). This once read the pin FIRST, so with
    both set a field landed in the env folder and its BattleScene in the pinned one, silently. The pin is still READ
    before the env is consulted: a malformed pin aborts whatever else is set (deploy_field's rule too)."""
    pinned = None
    f = REPO / ".ff9deploy.toml"
    if f.is_file():
        try:
            pinned = tomllib.loads(f.read_text(encoding="utf-8")).get("mod_folder")
        except Exception as e:
            # a malformed pin must not silently drop this checkout into the SHARED default folder --
            # that clobber is the exact hazard the pin exists to prevent (same rule as deploy_field).
            print(f"!! {f} is unreadable/malformed ({e})\n"
                  f"!! refusing to guess a deploy target -- fix the file, or delete it to accept the "
                  f"shared defaults deliberately.", file=sys.stderr)
            raise SystemExit(2)
    return os.environ.get("FF9_MOD_FOLDER") or pinned or None


_ap = argparse.ArgumentParser(description="Deploy a custom battle map / minted scene reversibly into the "
                                          "per-worktree mod folder (.ff9deploy.toml).")
_ap.add_argument("battle", help="path to a battle.toml")
_ap.add_argument("--mod-folder", dest="mod_folder", default=_mod_folder_default(),
                 help="Memoria mod folder to deploy into (default from $FF9_MOD_FOLDER / .ff9deploy.toml, else the folder "
                      "that the game takes this battle from or has its campaign's rooms in, else FF9CustomMap)")
_ap.add_argument("--trigger-field", type=int, default=None, metavar="N",
                 help="repoint field N's deployed encounter at the minted scene_id (reversible)")
modlist.add_flag(_ap)
_args = _ap.parse_args()

try:
    deploy_battle(_args.battle, mod_folder=_args.mod_folder, trigger_field=_args.trigger_field,
                  no_mod_list=_args.no_mod_list,
                  backups_dir=MAIN / "backups", reverts_dir=MAIN / "tools" / "scroll_out")
except BattleDeployError as _e:
    print(str(_e), file=sys.stderr)
    sys.exit(2)
