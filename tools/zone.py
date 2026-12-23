#!/usr/bin/env python3
"""Plan a zone, check the plan before anything is built on it, and see how far its rooms are.

A zone is a place of connected rooms made from scratch, in one folder under studies/ (Black Lantern Village, Highgale
Heights). The method is the skill ``planning-ff9-zones``; this is the part of it a program can do.

    py tools/zone.py new <folder-name> --title "The Glass Flats" --prefix GF     the plan's two files, ids and flags looked up
    py tools/zone.py check  studies/<zone> [--room KEY] [--no-floors]            every fault it can see; exit 1 on an error
    py tools/zone.py sketch studies/<zone> [KEY ...] [--png FILE]                every room as plain blocks through its camera, on one sheet
    py tools/zone.py rooms  studies/<zone> [KEY ...]                             the files the rooms start from, plan agreed
    py tools/zone.py dry    studies/<zone> KEY [--npz] [--png FILE]              a blockout scene drawn flat, without Blender
    py tools/zone.py status studies/<zone>                                       how far each room is, read from its files
    py tools/zone.py sizes  vivi quina old_man                                   how tall and wide these people are, off their models
    py tools/zone.py builders cliff ledge                                        the shared Blender builders that say those words

Nothing here starts the game or Blender, and nothing writes outside the zone's own folder.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zonekit import builders, checks, registry, scaffold, sizes, status  # noqa: E402


def _show(findings):
    count = {"error": 0, "warning": 0, "note": 0}
    for f in findings:
        count[f.level] += 1
        print(f)
    print(", ".join(f"{n} {what}{'' if n == 1 else 's'}" for what, n in count.items()))
    return 1 if count["error"] else 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")                # a title in another script must not stop the output through a pipe
    ap = argparse.ArgumentParser(prog="zone.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    p = sub.add_parser("new", help="start a zone's plan")
    p.add_argument("name")
    p.add_argument("--title", required=True)
    p.add_argument("--prefix", required=True, help="two to five letters; every room is called PREFIX_KEY in the game")
    p = sub.add_parser("check", help="check a zone's plan")
    p.add_argument("zone")
    p.add_argument("--room", action="append", help="look at these rooms' floors only")
    p.add_argument("--no-floors", action="store_true", help="leave the rooms' ground plans alone (quicker)")
    p = sub.add_parser("sketch", help="draw every room of the plan as plain blocks")
    p.add_argument("zone")
    p.add_argument("key", nargs="*")
    p.add_argument("--png")
    p = sub.add_parser("rooms", help="write the files the rooms start from")
    p.add_argument("zone")
    p.add_argument("key", nargs="*")
    p = sub.add_parser("dry", help="draw a blockout scene without Blender")
    p.add_argument("zone")
    p.add_argument("key")
    p.add_argument("--png")
    p.add_argument("--npz", action="store_true", help="write a render's file too, for artpass/art.py occlusion and artpass/people.py with --tag dry (slower)")
    p = sub.add_parser("status", help="how far each room is")
    p.add_argument("zone")
    p = sub.add_parser("sizes", help="how tall and wide people are")
    p.add_argument("name", nargs="+", help="a party member, a stand-in's name (py -m ff9mapkit archetypes), or a model (GEO_...)")
    p = sub.add_parser("builders", help="find a shared Blender builder")
    p.add_argument("word", nargs="*")
    a = ap.parse_args(argv)
    try:
        if a.do == "new":
            live = checks.live_ids()
            folder, done = scaffold.new_zone(a.name, a.title, a.prefix, live=live)
            print("\n".join(f"wrote {f}" for f in done))
            print("the ids and flags are free in this checkout" + (", and the ids in the installed game as well" if live is not None else "; there is no game install to read, so check the ids "
                  "against every FF9*/DictionaryPatch.txt before the first deploy") + ": a zone that another branch has just started is not seen, so commit the plan soon")
            print(f"next: fill in zone.toml, then py tools/zone.py check studies/{folder.name}")
            return 0
        if a.do == "builders":
            got = builders.find(a.word)
            for where, name, args, doc, _full, at in got:
                print(f"{where}.{name}({args})\n    {doc}\n    {at}")
            print(f"{len(got)} builders")
            return 0
        if a.do == "sizes":
            print(sizes.table(a.name))
            return 0
        zone = registry.load(a.zone)
        if a.do == "status":
            print(status.table(zone, checks.live_ids()))
            return 0
        if a.do == "dry":
            from zonekit import dryblock
            return dryblock.draw(zone, a.key, a.png, a.npz)
        if a.do == "sketch":
            from zonekit import sketch
            print(f"wrote {sketch.draw(zone, a.key, a.png)}")
            return 0
        if a.do == "check":
            for key in a.room or ():
                if key not in zone.rooms:
                    raise registry.ZoneError(f"no room is called {key}: one of {', '.join(zone.order)}")
            return _show(checks.run(zone, live=checks.live_ids(), plans=not a.no_floors, only=a.room))
        findings = [f for f in checks.run(zone, live=checks.live_ids(), plans=False, turns=False) if f.where != "campaign.toml" or not scaffold.written_here(zone)]
        if any(f.level == "error" for f in findings):
            _show(findings)
            print("nothing written: mend these errors first")
            return 1
        done = scaffold.make_rooms(zone, a.key)
        print("\n".join(f"wrote {f}" for f in done) or "nothing to write: every file is already there")
        return 0
    except registry.ZoneError as e:
        print(f"zone.py: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
