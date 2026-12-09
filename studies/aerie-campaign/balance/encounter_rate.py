"""How many random fights a walk through a room gives, by the engine's own rule.

    py studies/aerie-campaign/balance/encounter_rate.py > studies/aerie-campaign/balance/evidence/encounter-rate.txt

The rule (Memoria, EventEngine.ProcessEncount, with this install's settings EncounterInterval = 960 and
EncounterInitial = -1440):

- A distance counter starts at -1440 on entering a room AND after every battle (the room is loaded again).
- Each time it passes 960 it goes back to 0, the room's frequency (0 to 255) is added to a "danger" number, and
  a fight starts if a roll of 0 to 255 is under danger / 8. A fight puts danger back to 0.

So nothing can happen in the first 2,400 units after entering a room or after a fight, and the first roll at the
highest frequency (255) is 31 in 256.
"""
from __future__ import annotations

import random
import statistics

INTERVAL, INITIAL = 960, -1440

# door to door, in the rooms' own units, from each room's scene.toml (arrival point to arrival point)
ROOMS = {"the Long Ledge": 4190, "the Windpipe": 3190, "the Roost": 4270}
FREQS = (32, 64, 128, 255)


def walk(length: float, freq: int, rng: random.Random) -> int:
    """Fights met walking ``length`` units through one room."""
    fights, timer, danger, gone = 0, float(INITIAL), 0, 0.0
    while True:
        step = INTERVAL - timer + 1e-9                 # the distance to the next roll
        if gone + step > length:
            return fights
        gone += step
        timer, danger = 0.0, danger + freq
        if rng.randrange(256) < danger >> 3:
            fights, timer, danger = fights + 1, float(INITIAL), 0


def to_first(freq: int, rng: random.Random) -> float:
    """Units walked from a fresh start (a door, or the end of a fight) to the next fight."""
    timer, danger, gone = float(INITIAL), 0, 0.0
    while True:
        gone += INTERVAL - timer
        timer, danger = 0.0, danger + freq
        if rng.randrange(256) < danger >> 3:
            return gone


def main(tries: int = 20000) -> None:
    rng = random.Random(4)
    print("units walked between fights (a door or a fight's end, to the next fight):")
    for freq in FREQS:
        d = [to_first(freq, rng) for _ in range(tries)]
        print(f"  frequency {freq:3d}: average {statistics.mean(d):6.0f}, half are under {statistics.median(d):6.0f}")
    print()
    print("fights met in one walk through a room (average; and the share of walks with none):")
    print(f"  {'':46s}" + "".join(f"| freq {f:3d}        " for f in FREQS))
    for label, factor in (("door to door", 1.0), ("looking around (twice as far)", 2.0),
                          ("four times as far", 4.0)):
        for room, length in ROOMS.items():
            cells = []
            for freq in FREQS:
                n = [walk(length * factor, freq, rng) for _ in range(tries)]
                cells.append(f"| {statistics.mean(n):4.2f}  {100 * n.count(0) / tries:3.0f}% none ")
            print(f"  {room + ', ' + label:46s}" + "".join(cells))
    total = sum(ROOMS.values())
    print()
    print(f"the three rooms once, straight through ({total} units), at the highest frequency: "
          f"{statistics.mean(sum(walk(length, 255, rng) for length in ROOMS.values()) for _ in range(tries)):.2f} fights")


if __name__ == "__main__":
    main()
