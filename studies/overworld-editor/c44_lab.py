"""Rung C44's lab: a boat of your own (world/boat.py), in game.

    py studies/overworld-editor/c44_lab.py deploy              # world-boat --at 480,-1133 --name Kestrel (backups ->
                                                                # the main repo's backups/world-boat)
    py tools/play.py studies/overworld-editor/c44_lab.py --label c44-boat

THE ROUTE is c27_reach's: New Game -> scenario 4000 -> world 9000, a disc-1 state the game's own boat is not in.
The party is teleported onto the (7,17) islet (the July study's bench): the kit's boat floats off its south shore at
:data:`BOAT_AT`, beach wash (53), its sand 10 units north.

ABOARD: within 40 units the boat summons its nameplate; Confirm boards it (travel mode 7, ``world.ctl``). The parked
place (save bytes 1990-1997) must carry this placement's stamp and follow the hull while it sails.

LAND: from open water south of the islet the hull sails north at the sand's east end and is let go early by the coast
a hull carries (C43's COAST LAW: ~7 steps at the speed the vehicle table the game reads gives the boat); Cancel puts
the party ashore. The hull stops ~18 units east of where the boat was placed.

WHERE IT WAITS (the three cases of the boat's Init):
  1. on foot, ``world_reload`` (the world script's Init runs again): Confirm by the islet boards the boat where it was
     LEFT, not where it was placed;
  2. the parked place poked to a point off the C42 beach (10,18), then a reload: the boat is there (its Init READS
     the bytes -- what a save carries);
  3. the stamp poked to another placement's: after a reload the boat is back at its placed point.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = Path(r"C:\gd\Dream-World-IX")
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from harness import HarnessError                                       # noqa: E402

_spec = importlib.util.spec_from_file_location("c42_lab", HERE / "c42_lab.py")
C42 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C42)
V, reach = C42.V, C42.reach

KIT = HERE.parents[1] / "ff9mapkit"
FOLDER = "FF9CustomMap-world"
NAME = "Kestrel"
BOAT_AT = (480.0, -1133.0)        # beach wash (53) off the islet's south shore, its sand 10u north
ISLET = (493.0, -1115.0)          # the islet's middle: inside the boat's 40u box from both hull points
LAND_FROM = (498.0, -1165.0)      # open sea south of the sand's east end
LAND_BEARING = 90.0               # north (+z), at the sand
LAND_Z = -1131.0                  # where the hull should come to rest: wash (53), ground 2u ahead
POKED_AT = (676.0, -1177.0)       # wash (53) off the C42 beach on (10,18), its sand 4u north
C42_SAND = (673.9, -1166.4)
MODEL = 127.0 / 4.0 / 256.0 / 32.0
COAST_TICKS = 7
MODE = 7
PARK = list(range(1990, 1998))    # flags.BOAT_PARK_BYTE .. BOAT_PARK_END
NEAR = 2.0                        # a hull point read back from the save bytes / the boarding: this close
RIDER = True                      # the rider checks (hair-yellow on the deck / below the centre): calibrated on the
                                  # Narciss alone -- C45's sailed hull stands a tan mast in the deck band and its wood
                                  # reads as hair, so c45_lab turns them off (the hide is the anchor's, not the hull's)
ABOARD_HOOK = None                # c45_lab: ABOARD_HOOK(g, rec), once aboard and lit, before the rider stills


def _kit():
    sys.path.insert(0, str(KIT))
    import ff9mapkit
    assert Path(ff9mapkit.__file__).resolve().is_relative_to(KIT.resolve()), ff9mapkit.__file__
    from ff9mapkit.world import boat as B
    from ff9mapkit.world import handling as H
    return B, H


def deploy() -> dict:
    B, _H = _kit()
    out = B.place(BOAT_AT, mod_folder=FOLDER, name=NAME, backup_dir=MAIN / "backups" / "world-boat")
    print(json.dumps({k: out[k] for k in ("at", "name", "case", "stamp", "written", "unchanged", "backups")},
                     indent=1, default=str))
    return out


def int24(bs) -> float:
    v = bs[0] | bs[1] << 8 | bs[2] << 16
    if v & 0x800000:
        v -= 1 << 24
    return v / 256.0


def le(v: int, n: int) -> list:
    v = int(round(v)) & ((1 << (8 * n)) - 1)
    return [(v >> (8 * k)) & 0xFF for k in range(n)]


REGION_KEY = [2, 3]               # Global.Int16[2]: the world's region key, which stock's door path sets to 9999


def still_luminance(g, name: str):
    """Take a still and return its mean luminance (0-255; run c44-boat-d's black boarding read ~0, a lit world ~150+).
    ``g.shot`` returns the PNG where the engine wrote it (the run folder gets a copy later)."""
    from PIL import Image, ImageStat
    p = g.shot(name)
    return round(ImageStat.Stat(Image.open(p).convert("L")).mean[0], 1)


def parked(g) -> dict:
    b = V.read_bytes(g.state, PARK)
    vals = [b[str(i)] for i in PARK]
    if any(v is None for v in vals):
        return {"raw": vals}
    return {"x": int24(vals[0:3]), "z": int24(vals[3:6]), "face": vals[6], "stamp": vals[7], "raw": vals}


def dist(a, b) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def board_at(g, where, rec, *, wait: int = 45):
    """Teleport the party to ``where`` (land), give the boat's loop time to summon its plate, press Confirm."""
    V.tp(g, *where)
    g.wait_frames(wait)
    rec["before"] = C42.here(g)
    g.press("confirm")
    g.wait_frames(70)
    V.settle3(g)
    rec["after"] = C42.here(g)
    return rec["after"]


def land(g, rec, rate: float) -> dict:
    """Sail north at the islet's sand from open water, let go early by the coast, nudge onto the wash, Cancel."""
    let_go = LAND_Z - COAST_TICKS * rate
    rec["let_go_z"] = round(let_go, 2)
    st = C42.sail_at(g, LAND_FROM, LAND_BEARING, rec, done=lambda s: s.world_z is not None and s.world_z > let_go)
    nudges = 0
    while st.get("topo") != 53 and nudges < 8 and (st.get("z") or -9e9) < LAND_Z + 2:
        g.hold("up", 4)
        g.wait_frames(6)
        st = C42.here(g)
        V.settle3(g)
        st = C42.here(g)
        nudges += 1
    rec["nudges"], rec["stop"] = nudges, st
    return C42.cancel_and_read(g, rec)


def reload(g, rec):
    t = time.time()
    g.world_reload()
    g.no_encounters()
    V.settle3(g)
    rec["reload_s"] = round(time.time() - t, 1)
    rec["after_reload"] = C42.here(g)


WAYSTATION = (112.0, -112.0)      # the live landmark (C26): its door tiles, case 61


def plate_samples(g, frames: int = 40) -> dict:
    """Map.Byte[24] / [39] over ``frames`` frames, from the published map vars."""
    seen = []
    for _ in range(frames):
        w = (g.state.raw or {}).get("world") or {} if hasattr(g.state, "raw") else {}
        mv = bytes.fromhex(w.get("mapvar") or "") if w else b""
        if len(mv) > 40:
            seen.append((mv[24], mv[39]))
        g.wait_frames(1)
    return {"n": len(seen), "b24": sorted({a for a, _ in seen}), "b39": sorted({c for _, c in seen}),
            "share_armed": round(sum(1 for a, _ in seen if a != 100) / max(1, len(seen)), 2)}


# THE RIDER INSTRUMENT (the rider rung): Zidane's hair is the one yellow a hull's own gold does not put on its cabin
# roof. Measured on the stills before the fix: the band 28-50 px below the bow tip held 26 and 71 hair-yellow pixels on
# Kestrel (c44-boat-f) against 7 on the game's own Narciss, which hides the party (c42-boat). DECK_HIDDEN sits between.
DECK_BAND = (28, 50)              # px below the bow tip: the cabin roof, where a rider at the hull's origin shows
DECK_HIDDEN = 15                  # at most this many hair-yellow pixels there: no rider
ASHORE_SHOWN = 80                 # at least this many where the party stands ashore (c44-boat-f: 140+;
                                  # the game's boat alone in that box, rider hidden: 22-23)


def _hair(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return (r > 150) & (g > 120) & (b < 110) & (r - b > 70)


def deck_yellow(path) -> dict:
    """Hair-yellow pixels on the cabin roof of the boat the camera follows (screen centre), measured from the bow tip
    (the topmost gold on the centre line), and the bow's row."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    m = _hair(a)
    cx = a.shape[1] // 2
    col = m[:, cx - 10:cx + 10]
    rows = np.nonzero(col[a.shape[0] // 2:].any(axis=1))[0]
    if not len(rows):
        return {"bow": None, "deck": None}
    bow = int(rows[0]) + a.shape[0] // 2
    band = m[bow + DECK_BAND[0]:bow + DECK_BAND[1], cx - 20:cx + 20]
    return {"bow": bow, "deck": int(band.sum())}


def centre_yellow(path) -> int:
    """Hair-yellow pixels where the camera holds the party on foot: on the centre line, below the screen's middle (the
    first cut, a box round the centre, read 0 on a still with the party plainly there: c44-boat-f's c44-ashore)."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    h, w = a.shape[:2]
    return int(_hair(a[h // 2 + 20:h // 2 + 180, w // 2 - 40:w // 2 + 40]).sum())   # (narrow: a boat beside him
                                                                                     # is gold too)


def rider(g, rec, label: str, *, shots: int = 4) -> list:
    """Stills of the boat the party is aboard, each measured on the cabin roof."""
    out = []
    for k in range(shots):
        p = g.shot(f"c44-rider-{label}-{k}")
        out.append(deck_yellow(p))
        g.wait_frames(6)
    rec[f"rider_{label}"] = out
    return out


def calibrate(g):
    """THE INSTRUMENT: does a harness still show a plate the owner has seen (C26's Waystation, case 61)?"""
    out = {"t": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        reach.run(g)
        g.no_encounters()
        try:
            start = (96.4, -128.3)                      # C26's own still point
            g.teleport(*start)
            V.settle3(g)
            out["at_start"] = C42.here(g)
            out["start_plate"] = plate_samples(g, 20)
            g.world_face(46.0, home=start)
            g.teleport(*start)
            V.settle3(g)
            out["approach"] = {k: v for k, v in g.world_approach(46.0, 16.0).items() if k != "trace"}
        except HarnessError as e:
            out["approach_error"] = str(e)
        out["walking"] = plate_samples(g, 20)
        g.wait_frames(20)
        out["at"] = C42.here(g)
        g.shot("c44-cal-waystation")
        g.wait_frames(3)
        g.shot("c44-cal-waystation-b")
        out["plate"] = plate_samples(g)
    finally:
        (g.run_dir / "c44_cal.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")


def run(g):
    import os
    if os.environ.get("C44_PHASE") == "calibrate":
        return calibrate(g)
    B, H = _kit()
    out = {"t": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        b = B.deployed(FOLDER)
        out["deployed"] = b
        if not b or abs(b["at"][0] - BOAT_AT[0]) > 0.01 or abs(b["at"][1] - BOAT_AT[1]) > 0.01:
            raise HarnessError(f"the folder's boat is not the lab's ({b}): run `c44_lab.py deploy` first")
        gen = b["stamp"]
        speed = H.current(FOLDER)["rows"][7]["speed"]
        rate = speed * MODEL
        out["boat_speed"] = speed
        reach.run(g)
        g.no_encounters()
        V.watch_bytes(g, [190] + PARK + REGION_KEY)
        g.wait_frames(6)
        g.check(g.state.world_id == 9000, "the route is on world 9000 (no boat of the game's own)",
                json.dumps(C42.here(g)))

        # ---- aboard
        a = out.setdefault("aboard", {})
        g.teleport(*ISLET)
        V.settle3(g)
        g.wait_frames(45)
        g.shot("c44-plate")
        g.wait_frames(3)
        g.shot("c44-plate-b")                           # the plate byte cycles each frame: a second look
        pl = plate_samples(g, 40)
        a["plate"] = pl
        g.check(b["case"] in pl["b24"], f"the plate opened by the boat: entry 1 took the summon (Map.Byte[24] read the "
                f"bare case {b['case']})", json.dumps(pl))
        key0 = V.read_bytes(g.state, REGION_KEY)
        st = board_at(g, ISLET, a, wait=10)
        g.check(st.get("ctl") == MODE, "Confirm on the islet boarded the boat (travel mode 7)", json.dumps(st))
        key1 = V.read_bytes(g.state, REGION_KEY)
        g.check(key1 == key0, "boarding left the world's region key alone (stock's door path did not run)",
                json.dumps({"before": key0, "after": key1}))
        g.wait_frames(30)
        lum = still_luminance(g, "c44-aboard-lit")
        a["luminance"] = lum
        g.check(lum is not None and lum > 40, "aboard, the screen is lit (no fade to black)", str(lum))
        if ABOARD_HOOK is not None:
            ABOARD_HOOK(g, a)
        if RIDER:
            decks = rider(g, a, "placed")
            g.check(all(d["deck"] is not None and d["deck"] <= DECK_HIDDEN for d in decks),
                    f"aboard, no rider on the deck (hair-yellow on the cabin roof <= {DECK_HIDDEN} in every still, as "
                    "the game's own boat)", json.dumps(decks))
        g.check(dist((st["x"], st["z"]), BOAT_AT) <= NEAR, "aboard, the hull is where the boat was placed",
                json.dumps(st))
        p = parked(g)
        a["parked"] = p
        g.check(p.get("stamp") == gen and dist((p["x"], p["z"]), (st["x"], st["z"])) <= NEAR,
                "the parked place carries this placement's stamp and the hull's point", json.dumps(p))
        g.shot("c44-aboard")

        # ---- sailing keeps it
        s = out.setdefault("sail", {})
        start = (st["x"], st["z"])
        s["heading"] = V.hull_steer(g, start, 270.0, s)
        V.tp(g, *start)
        res = V.hold_until(g, ["up"], measure=V.along(start[0], start[1], 270.0), max_s=2.0)
        s["hold"] = res.get("outcome")
        V.settle3(g)
        h = C42.here(g)
        p = parked(g)
        s["at"], s["parked"] = h, p
        g.check(dist((h["x"], h["z"]), start) > 10 and dist((p["x"], p["z"]), (h["x"], h["z"])) <= NEAR,
                "the parked place follows the hull at sea", json.dumps({"here": h, "parked": p}))

        # ---- land at the sand's east end
        L = out.setdefault("land", {})
        after = land(g, L, rate)
        g.wait_frames(20)
        shown = centre_yellow(g.shot("c44-ashore"))
        L["ashore_yellow"] = shown
        g.check(after.get("ctl") == 0 and after.get("topo") in C42.LANDED_TOPO,
                "Cancel put the party ashore on the islet", json.dumps(after))
        if RIDER:
            g.check(shown >= ASHORE_SHOWN, f"ashore, the party shows again (hair-yellow below the screen's centre >= "
                    f"{ASHORE_SHOWN})", str(shown))
        left = parked(g)
        L["parked"] = left
        g.check(dist((left["x"], left["z"]), BOAT_AT) > 8, "the boat was left well away from where it was placed",
                json.dumps(left))

        # ---- 1. a reload: where it was left
        r1 = out.setdefault("reload_left", {})
        reload(g, r1)
        st = board_at(g, ISLET, r1)
        g.check(st.get("ctl") == MODE and dist((st["x"], st["z"]), (left["x"], left["z"])) <= NEAR,
                "after a world reload the boat waits where it was LEFT", json.dumps({"aboard": st, "left": left}))
        after = C42.cancel_and_read(g, r1)
        g.check(after.get("ctl") == 0, "and Cancel lands from there again (its facing came back too)",
                json.dumps(after))

        # ---- 2. the bytes are what it reads
        r2 = out.setdefault("reload_poked", {})
        pokes = dict(zip(PARK, le(POKED_AT[0] * 256, 3) + le(POKED_AT[1] * 256, 3) + [left["face"], gen]))
        for i, v in pokes.items():
            g.poke(i, v)
        g.wait_frames(4)
        r2["poked"] = parked(g)
        reload(g, r2)
        st = board_at(g, C42_SAND, r2)
        g.shot("c44-poked")
        g.check(st.get("ctl") == MODE and dist((st["x"], st["z"]), POKED_AT) <= NEAR,
                "with the parked place poked to the C42 beach, a reload puts the boat there", json.dumps(st))
        after = C42.cancel_and_read(g, r2)
        if after.get("ctl") != 0:                       # the poked facing may not point at the sand: sail it in
            C42.sail_at(g, C42.BEACH_FROM, C42.BEACH_BEARING, r2.setdefault("sail_in", {}),
                        done=lambda s_: s_.world_z is not None
                        and s_.world_z > C42.NEAR_FOAM_Z - COAST_TICKS * (rate - 240 * MODEL))
            after = C42.cancel_and_read(g, r2)
        r2["ashore"] = after
        g.check(after.get("ctl") == 0, "ashore again on the C42 beach", json.dumps(after))

        # ---- 3. another placement's stamp: the placed point
        r3 = out.setdefault("reload_stale", {})
        g.poke(PARK[-1], gen % 255 + 1)
        g.wait_frames(4)
        r3["poked"] = parked(g)
        reload(g, r3)
        st = board_at(g, ISLET, r3)
        g.check(st.get("ctl") == MODE and dist((st["x"], st["z"]), BOAT_AT) <= NEAR,
                "with another placement's stamp, the boat starts from its placed point", json.dumps(st))
        out["end"] = C42.here(g)
        g.wait_frames(30)
        lum = still_luminance(g, "c44-end-lit")
        key2 = V.read_bytes(g.state, REGION_KEY)
        g.check(lum is not None and lum > 40 and key2 == key0,
                "after four boardings the screen is lit and the region key is still the route's",
                json.dumps({"luminance": lum, "key": key2, "was": key0}))
    finally:
        (g.run_dir / "c44_lab.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["deploy"]:
        deploy()
    else:
        print(__doc__)
