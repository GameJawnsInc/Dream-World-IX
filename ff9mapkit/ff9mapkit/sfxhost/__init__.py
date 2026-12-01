"""The headless effect host: play a stock summon's effect container through the USER'S OWN
``FF9SpecialEffectPlugin.dll``, outside the game, and record what the plugin emits.

Brought into the kit from ``studies/custom-summons/headless/`` for the viewing export
(``studies/summon-viewing-export/PLAN.md``, rung R1), and held equal to that calibrated study host by
``studies/custom-summons/headless/kit_host_parity.py``.

* :mod:`.core`    -- the study host's pure parts, carried verbatim (structs, request, dice, VRAM model,
  stub callback, primitive decoder, summary);
* :mod:`.memory`  -- every pinned read and the only two writes, behind a check of the loaded image;
* :mod:`.stepper` -- the frame loop;
* :mod:`.stage`   -- find, hash, refuse and copy the user's plugin into a per-user cache;
* :mod:`.child`   -- one container per throw-away child process, killed with its parent.

PROVENANCE (docs/PROVENANCE.md, "the headless effect host"): the plugin is the user's own, staged
locally, run in a throw-away child and never committed, patched or redistributed; outputs derived from a
stock container stay on the user's machine.

Deliberately imports nothing: a census child imports only what it runs (``ff9mapkit.summons`` alone costs
~96 ms of imports per child).
"""
