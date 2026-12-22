"""The whole campaign as it stands agreed after the Regen check (BALANCE.md, section 7, *After the Regen check*).

Section 7's walk (section7_whole.check) with the two changes agreed since section 5 was written:
the Stormroc uses her tail one time in two (section7_whole.TAIL), and Commander Eisenhild has 14,000 HP, not
15,000 (the owner, 2026-12-09: "Yes, 14,000", after the pair's skills were timed in the game).

    py studies/aerie-campaign/balance/section7_as_agreed.py [tries] [check ...]

section5_bosses.EISENHILD keeps the 15,000 section 5 was agreed on, so that section's evidence can be re-run;
this script is where the agreed number is applied.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import section5_bosses as s5      # noqa: E402
import section7_whole as s7       # noqa: E402

EISENHILD_HP = 14000
EISENHILD_SPEED = 24                                      # agreed 2026-12-22, with her own attacks timed (eisenhild_timed.py)
EISENHILD_TIMED = {0: (49, 27), 3: (81, 36), 6: (84, 45)}

# (title, shopper, player, battle setting, level shift, the tail change)
CHECKS = {
    "careful": ("AS AGREED: the plain shopper, careful, commands together", "spear", "careful", "together", 0, True),
    "full": ("AS AGREED: the shopper who fills the bag before each boss, careful, together", "all-in", "careful", "together", 0, True),
    "late": ("AS AGREED: the plain shopper, HEALS LATE, together", "spear", "heals late", "together", 0, True),
    "noregen": ("AS AGREED: the plain shopper, NO REGEN, together", "spear", "no Regen", "together", 0, True),
    "noregen-full": ("AS AGREED: the shopper who fills the bag, NO REGEN, together", "all-in", "no Regen", "together", 0, True),
    "middling-full": ("AS AGREED: the shopper who fills the bag, MIDDLING, together", "all-in", "middling", "together", 0, True),
    "queue": ("AS AGREED: the plain shopper, careful, one command at a time (the stock setting)", "spear", "careful", "queue", 0, True),
    "full-queue": ("AS AGREED: the shopper who fills the bag, careful, one at a time", "all-in", "careful", "queue", 0, True),
    "behind": ("AS AGREED: the plain shopper, careful, together, every level one late", "spear", "careful", "together", -1, True),
    "ahead": ("AS AGREED: the plain shopper, careful, together, every level one early", "spear", "careful", "together", 1, True),
}


def main(tries, wanted):
    s5.EISENHILD[2]["Beatrix"]["max_hp"] = EISENHILD_HP          # the walk's plan reads it when it is built
    s5.EISENHILD[2]["Beatrix"]["speed"] = EISENHILD_SPEED
    for i, (whole, lands) in EISENHILD_TIMED.items():
        s5.EISENHILD[2]["Beatrix"]["attacks"][i].update(ticks=whole, hit_ticks=lands)
    s7.CHECKS.update(CHECKS)
    print(f"Commander Eisenhild at {EISENHILD_HP} HP; the Stormroc with the tail change: {s7.TAIL}")
    for key in CHECKS:
        if not wanted or key in wanted:
            s7.check(key, tries)


if __name__ == "__main__":
    args = sys.argv[1:]
    main(int(args[0]) if args and args[0].isdigit() else 200, [a for a in args if not a.isdigit()])
