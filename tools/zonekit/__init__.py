"""The machinery behind ``tools/zone.py``: a zone's plan as data, the checks on it, its status, and a new zone's files.

    registry    zone.toml -> the rooms, and the ``rooms`` module the shared room tools import
    views       what the game shows of a room's canvas, from the plan's numbers alone
    checks      the mistakes in a plan that a program can see
    sketch      every room of a plan as plain blocks, on one sheet
    sizes       how tall and wide the cast is, off the game's models
    status      how far each room is, worked out from its files
    scaffold    a new zone's folder
    borrow      Highgale Heights' room tools, run on another zone
    dryblock    a blockout scene drawn without Blender
    builders    an index of the shared Blender builders

The method these serve is the skill ``planning-ff9-zones``.
"""
