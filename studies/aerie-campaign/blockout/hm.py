"""Run one of Black Lantern Village's blockout tools on THIS campaign's rooms.

    py studies/aerie-campaign/blockout/hm.py wire --room lift
    py studies/aerie-campaign/blockout/hm.py cams --room lift

The tools in ../../village-cave-campaign/blockout/ (wire, cams, finish, sheet; planlib and bl_block as
libraries) know a campaign only through ``import rooms``. Each puts its own folder first on sys.path, so a
plain run finds Black Lantern Village's registry. This loads OUR rooms.py as the module ``rooms`` before the
tool runs; Python then hands the tool the module it already has, and every path the tool reads comes from
our Room (plans/, scenes/, out/, the HG_* member folders). Nothing in the Black Lantern folder changes.

A plan or Blender scene of this campaign calls :func:`use_our_rooms` itself before importing planlib/bl_block.
"""
import importlib.util
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HM = HERE.parents[1] / "village-cave-campaign" / "blockout"
TOOLS = ("wire", "cams", "finish", "sheet")


def use_our_rooms():
    """Make ``import rooms`` mean this campaign's registry, and Black Lantern's libraries importable."""
    if getattr(sys.modules.get("rooms"), "__file__", None) != str(HERE / "rooms.py"):
        spec = importlib.util.spec_from_file_location("rooms", HERE / "rooms.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["rooms"] = mod
        spec.loader.exec_module(mod)
    if str(HM) not in sys.path:
        sys.path.append(str(HM))          # AFTER anything already there: our own folder wins a name clash
    return sys.modules["rooms"]


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in TOOLS:
        raise SystemExit(f"usage: hm.py {{{'|'.join(TOOLS)}}} [args]")
    tool = sys.argv.pop(1)
    use_our_rooms()
    sys.argv[0] = str(HM / f"{tool}.py")
    runpy.run_path(str(HM / f"{tool}.py"), run_name="__main__")
