"""Run one room's art scene with ANOTHER kit module in place of artpass/kit.py. ``art.py kitcheck`` runs this; see there.

    HG_KIT=<a kit .py inside this folder>  HG_SCENE=<artpass/<key>.py>  blender -b --factory-startup -P with_kit.py -- <the scene's options>

The kit at $HG_KIT is loaded under the name ``kit`` before the scene runs, so the scene's ``import kit as K`` takes it.
Both sides of a comparison go through this same file, so two renders differ only by the kit. The other kit must sit in
THIS folder (kitcheck copies it here): the kit finds the village's library from its own path.
"""
import importlib.util
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
kit_path = Path(os.environ["HG_KIT"]).resolve()
scene = Path(os.environ["HG_SCENE"]).resolve()
assert kit_path.is_file() and kit_path.parent == HERE, f"the kit must be a file in {HERE}: {kit_path}"
assert scene.is_file(), scene

sys.path.insert(0, str(HERE.parent / "blockout"))            # what a scene does before it imports the kit
import hm  # noqa: E402

hm.use_our_rooms()
spec = importlib.util.spec_from_file_location("kit", str(kit_path))
kit = importlib.util.module_from_spec(spec)
sys.modules["kit"] = kit
spec.loader.exec_module(kit)
print("KIT IN USE:", kit.__file__, flush=True)
runpy.run_path(str(scene), run_name="__main__")
