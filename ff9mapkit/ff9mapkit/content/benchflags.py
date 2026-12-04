"""``BenchFlags.txt`` -- which story flag puts a custom ``[[playable]]`` character on the bench (engine patch s172).

The engine has one bench flag per character (``PLAYER.info.party``): ``partyadd`` sets it and only the story's
``SetPartyReserve`` (0xB4) clears it, with a mask that cannot name an id past 31. Custom engine patch s171 makes that
reset skip ids 12+, so a recruited custom character stays on the bench for good; and ``partyadd`` with a full party
fails silently, so it cannot bench one either. ``available_when`` hands the bench place to a story flag instead::

    [[flag]]
    name  = "grumbol_in_guild"
    index = 8712

    [[playable]]
    id = 40
    name = "Grumbol"
    borrow = "steiner"
    available_when = "grumbol_in_guild"     # on the bench exactly while this flag is set

The build writes ``Data/Characters/BenchFlags.txt`` (``<CharacterId> <gEventGlobal bit>``). s172 reads it once at
launch from every mod folder (a higher folder's line wins) and syncs the bench place at field load, after a
SetPartyReserve, and before the Party menu or a shop reads it. A character in the active four is left alone: taking
it out of the party is still the script's job (``[party] remove``). Stock Memoria ignores the file."""
from __future__ import annotations

HEADER = ("# [ff9mapkit] the story flag that puts each custom character on the bench (custom engine patch s172;\n"
          "# stock Memoria ignores this file). <CharacterId> <gEventGlobal bit>\n")


def sets_flag(raw, bit: int) -> bool:
    """Does anything in a project's (flag-resolved) tables SET ``bit``: a ``set_flag = [bit, 1]``, or a
    ``{flag = bit, value = 1}`` entry of a ``set_flags`` / ``[startup] flags`` list, at any depth."""
    if isinstance(raw, list):
        return any(sets_flag(v, bit) for v in raw)
    if not isinstance(raw, dict):
        return False
    sf = raw.get("set_flag")
    if isinstance(sf, list) and len(sf) >= 2 and sf[0] == bit and sf[1] == 1:
        return True
    for key in ("set_flags", "flags"):
        lst = raw.get(key)
        if isinstance(lst, list) and any(isinstance(e, dict) and e.get("flag") == bit and e.get("value", 1) == 1
                                         for e in lst):
            return True
    return any(sets_flag(v, bit) for v in raw.values() if isinstance(v, (dict, list)))


def build_file(specs) -> str:
    """Parsed ``[[playable]]`` specs -> the ``BenchFlags.txt`` body, or "" when no character names a flag."""
    rows = sorted((s["id"], s["available_when"]) for s in specs if s.get("available_when") is not None)
    if not rows:
        return ""
    return HEADER + "".join(f"{cid} {bit}\n" for cid, bit in rows)
