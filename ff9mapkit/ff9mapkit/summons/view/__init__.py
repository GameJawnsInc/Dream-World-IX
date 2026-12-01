"""Viewing a stock summon cast in Blender -- the kit side of ``studies/summon-viewing-export/PLAN.md``.

VIEWING ONLY: nothing in this package goes back into the game. Its glTF files are written in a proper,
correctly handed frame (:mod:`.frame`) that differs from the round-trip frame of ``models/gltf.py``, are
stamped view-only, and are refused by every kit importer.

Modules land rung by rung; R0 ships the conventions every later writer and gate shares:

* :mod:`.frame` -- the view frame (``(x,y,z) -> (x,-y,-z)*s``), the 15 fps time base, the view-only stamp;
* :mod:`.gte`   -- the plugin's integer GTE projection, the reference the view gates score against.

Deliberately imports nothing here: a submodule is imported by name.
"""
