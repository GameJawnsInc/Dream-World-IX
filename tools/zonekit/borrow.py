"""Highgale Heights' room tools, run on another zone.

The tools that make a room (the blockout runner, the art-pass tools, the dry run, the people sheet, the walk) were written
in ``studies/aerie-campaign/`` and work out every path from where their own file stands. So a new zone keeps a small file
of the same name in the same place, and this runs Highgale's text in it: ``__file__`` stays the new zone's, and with it
every folder the tool reads or writes. One copy of each tool, and one place to change when the tools move somewhere
neutral: ``SOURCE`` below.

Two things a borrowed tool still carries from Highgale: its environment variables are called HG_*, and it looks for the
deployed game files in the mod folder ``FF9CustomMap``. (Highgale's own ``run.py`` has no guard for finished art: only the
borrowed one does, below.)
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

SOURCE = "aerie-campaign"        # the study folder whose tools are run
TOOLS = ("blockout/hm.py", "blockout/run.py", "blockout/walk_room.py", "artpass/art.py", "artpass/dryrun.py",
         "artpass/with_kit.py", "artpass/people.py")


def _spare_the_art(zone, argv):
    """The blockout's ``finish`` writes the blockout's picture into <NAME>/art, over an art pass that is already there and committed.
    So a room that has an art scene needs the word before it may, from ``run.py`` and from ``hm.py finish``."""
    if "--over-art" in argv:
        argv.remove("--over-art")
        os.environ["ZONE_OVER_ART"] = "1"                       # run.py starts hm.py finish as a program of its own
    if os.environ.get("ZONE_OVER_ART"):
        return
    ap = argparse.ArgumentParser(add_help=False)                # read as the tools themselves read it (--room=cave, --ro cave, the last of two)
    ap.add_argument("--room")
    if Path(argv[0]).name == "hm.py":
        steps = argv[1:2]
        for name in ("--tag", "--exposure", "--warm"):
            ap.add_argument(name)
    else:
        steps = None
        ap.add_argument("--all", action="store_true")
        for name in ("--only", "--spp", "--res"):
            ap.add_argument(name)
    a = ap.parse_known_args(argv[1:])[0]
    if steps is None:
        steps = ["finish"] if a.only is None else a.only.split(",")
    keys = [p.stem for p in (zone / "blockout" / "plans").glob("*.py")] if getattr(a, "all", False) else [a.room]
    done = [k for k in keys if (zone / "artpass" / f"{k}.py").is_file()]
    if "finish" in steps and done:
        raise SystemExit(f"{', '.join(done)}: there is an art scene, and the step 'finish' writes the blockout's picture over its art. Name the steps "
                         "you want (--only rewire,build,lint,probe), or add --over-art")


def borrow(file, ns):
    """Run Highgale's tool of the same name and place as ``file`` in the namespace ``ns`` (the caller's ``globals()``)."""
    here = Path(file).resolve()
    rel = here.relative_to(here.parents[1]).as_posix()          # e.g. blockout/run.py
    if rel not in TOOLS:
        raise SystemExit(f"{rel} is not one of the tools a zone can borrow: {', '.join(TOOLS)}")
    src = here.parents[2] / SOURCE / rel
    if not src.is_file():
        raise SystemExit(f"{src} is not there: a zone's folder must stand right under studies/, beside {SOURCE}")
    if rel in ("blockout/run.py", "blockout/hm.py") and ns.get("__name__") == "__main__":
        _spare_the_art(here.parents[1], sys.argv)
    try:
        exec(compile(src.read_text(encoding="utf-8"), str(src), "exec"), ns)   # noqa: S102 -- our own tool, by a fixed path
    except FileNotFoundError as e:
        name = Path(str(e.filename or "")).name
        how = next((h for start, h in (("render_", "say --tag blockout after blockout/run.py --room <key>, --tag dry after tools/zone.py dry <zone> <key> --npz; without --tag it is the art pass's, and artpass/art.py render"), ("cam.json", "blockout/hm.py cams --room <key>"),
                                       ("plan.npz", "blockout/hm.py wire --room <key>"), ("brief.json", "studies/field-painting/brief.py, art pass step 1")) if name.startswith(start)), None)
        raise SystemExit(f"{rel}: " + (f"{e.filename} is not there yet" + (f" ({how} makes it)" if how else "") if e.filename else
                                       "a program it starts is not there: Blender, by $BLENDER or on the PATH")) from None
