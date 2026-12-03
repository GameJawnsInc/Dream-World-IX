"""Does the Odd Jobs Guild (bench 30990) work in a real battle? The mechanical half of the playtest.

    py tools/play.py studies/playable-characters/bench/oddjobs_check.py

New Game -> warp 30990 (Main_Init recruits Pell 26, Grumbol 40, Kestrel 63) -> a real Evil Forest battle (67):

  1. the battle roster carries all three by NAME (ids past the old 12-15 cap fight as their own slots);
  2. each one's command list is its two MINTED commands, by name -- Kestrel's second is command 100, the
     first id above Memoria's reserved 48-99;
  3. each one's ability list holds its ten custom spells -- Kestrel's include 224 and 225 (Margin Call, Bottom
     Line), past the old 192-223 band;
  4. each casts one of them and pays its MP (the menu offered it AND the battle executed it): Pell "Signed For"
     (Protect, 4 MP), Grumbol "Second Pour" (Regen, 8 MP), then Kestrel "Margin Call" (Flare, 20 MP, ability 224);
  5. no engine exception in either log.

Equipment (the ItemEquipPatch half) and the look (portraits, tints) are the human's: open Equip / the party menu.
"""
from __future__ import annotations

FIELD = 30990
SCENE = 67
GUILD = {
    "Pell": {"commands": ["Airmail", "Reeds"], "cast": ("Signed For", 4),
             "spells": ["Gale Parcel", "Priority Post", "Signed For", "Return Post", "Dead Letter",
                        "Marsh Tide", "Bog Mist", "Mudskipper", "Heron's Watch", "Reed Song"]},
    "Grumbol": {"commands": ["Brew", "Spice"], "cast": ("Second Pour", 8),
                "spells": ["Chamomile", "Steeped Cure", "Second Pour", "Ginger Kick", "Bitter Oolong",
                           "Pepper Burst", "Frost Garnish", "Smoked Salt", "Hot Mustard", "Chili Hex"]},
    "Kestrel": {"commands": ["Collect", "Audit"], "cast": ("Margin Call", 20),
                "spells": ["Late Fee", "Repossess", "Garnish Wages", "Interest", "Final Notice",
                           "Write-Off", "Frozen Assets", "Cooked Books", "Margin Call", "Bottom Line"]},
}
ORDER = ["Pell", "Grumbol", "Kestrel"]      # Kestrel's Flare goes last so the fight lasts for the other two


def _names(rows):
    return [str(r.get("name", "")).strip() for r in rows or []]


def _unit(g, slot):
    return next((u for u in g.state.units(player=True) if u.get("slot") == slot), {})


def run(g):
    mark = g.log_mark()
    g.newgame()
    g.warp(FIELD)
    g.wait_control(timeout=60)
    g.wait_frames(60)
    g.shot("guild-hall")

    g.start_battle(SCENE)
    g.wait_turn(timeout=90)
    party = {str(u.get("name", "")).strip(): u.get("slot") for u in g.state.units(player=True)}
    g.check(all(n in party for n in GUILD), "all three join the battle by name",
            f"party slots: {party}")

    # 2 + 3: each member's own menu, read once
    for name in GUILD:
        if name not in party:
            continue
        menu = g.menus(party[name])
        cmds = [c for c in menu.get("commands", []) if c.get("offered", True)]
        abil = _names(menu.get("abilities"))
        want = GUILD[name]
        g.check(all(c in _names(cmds) for c in want["commands"]),
                f"{name}: the minted commands {want['commands']} are on the menu",
                f"commands: {[(c.get('name'), c.get('id')) for c in cmds]}")
        g.check(all(s in abil for s in want["spells"]), f"{name}: all ten custom spells are listed",
                f"abilities: {abil}")
        if name == "Kestrel":
            ids = {c.get("name"): c.get("id") for c in cmds}
            g.check(ids.get("Audit") == 100, "Kestrel's 'Audit' is command id 100 (above the reserved 48-99)",
                    f"command ids: {ids}")
    g.shot("battle-start")

    # 4: one cast each, paid in MP; everyone else defends until it is their turn
    done = set()
    for _ in range(60):
        if not g.state.in_battle or len(done) == len(ORDER):
            break
        slot = g.wait_turn(timeout=90)
        who = next((n for n, s in party.items() if s == slot), None)
        nxt = next((n for n in ORDER if n not in done), None)
        if who != nxt:
            g.act("Defend", slot=slot)
            continue
        spell, cost = GUILD[who]["cast"]
        before = int(_unit(g, slot).get("mp", -1))
        g.act(spell, slot=slot)
        try:
            g.wait_for(lambda s: int(next((u for u in s.units(player=True) if u.get("slot") == slot), {})
                                     .get("mp", -1)) == before - cost,
                       timeout=45, what=f"{who}'s MP to drop by {cost}")
            paid = True
        except Exception:                                      # noqa: BLE001 -- recorded as a failed check below
            paid = False
        after = int(_unit(g, slot).get("mp", -1))
        g.check(paid, f"{who} casts {spell!r} and pays {cost} MP", f"MP {before} -> {after}")
        g.shot(f"cast-{who.lower()}")
        done.add(who)

    if g.state.in_battle:
        g.fight()
    g.check(not [e for e in g.exceptions_since(mark)], "no engine exception in either log",
            "; ".join(f"{e.type}: {e.message}" for e in g.exceptions_since(mark))[:2000])
