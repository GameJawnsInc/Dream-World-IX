"""Highgale Heights' room tools, run on another zone.

The tools that make a room (the blockout runner, the art-pass tools, the dry run, the people sheet, the walk) were written
in ``studies/aerie-campaign/`` and work out every path from where their own file stands. So a new zone keeps a small file
of the same name in the same place, and this runs Highgale's text in it: ``__file__`` stays the new zone's, and with it
every folder the tool reads or writes. One copy of each tool, and one place to change when the tools move somewhere
neutral: ``SOURCE`` below.

Two things a borrowed tool still carries from Highgale: its environment variables are called HG_*, and it looks for the
deployed game files in the mod folder ``FF9CustomMap``.
"""
from __future__ import annotations

import sys
from pathlib import Path

SOURCE = "aerie-campaign"        # the study folder whose tools are run
TOOLS = ("blockout/hm.py", "blockout/run.py", "blockout/walk_room.py", "artpass/art.py", "artpass/dryrun.py",
         "artpass/with_kit.py", "artpass/people.py")


def _spare_the_art(zone, argv):
    """The blockout runner's ``finish`` writes the blockout's picture into <NAME>/art, over an art pass that is already there
    and committed. So a room that has an art scene needs the word before it may."""
    if "--over-art" in argv:
        argv.remove("--over-art")
        return
    steps = argv[argv.index("--only") + 1].split(",") if "--only" in argv[:-1] else ["finish"]
    keys = [p.stem for p in (zone / "blockout" / "plans").glob("*.py")] if "--all" in argv else argv[argv.index("--room") + 1:][:1] if "--room" in argv else []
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
    if rel == "blockout/run.py" and ns.get("__name__") == "__main__":
        _spare_the_art(here.parents[1], sys.argv)
    exec(compile(src.read_text(encoding="utf-8"), str(src), "exec"), ns)       # noqa: S102 -- our own tool, by a fixed path
