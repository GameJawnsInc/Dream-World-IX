"""The field's files, from what the other builders made: python3 wire.py  (assemble.py and floor.py first)

    DR_COUNTERPANE/art/*.png               the pictures, copied from out/art; what is no longer used goes
    DR_COUNTERPANE/counterpane.scene.toml  the camera, the floor, every still layer, where everybody and everything is
    DR_COUNTERPANE/counterpane.field.toml  only the parts between its marks: the films, what the sleeping night shows, two zones

What is said and what happens is written by hand in counterpane.field.toml, outside the marks, and is never touched here.
"""
from __future__ import annotations

import json
import re
import shutil

import layout as L
import spots

ART = L.OUT / "art"
SCENE, FIELD = L.ROOM / f"{L.KEY}.scene.toml", L.ROOM / f"{L.KEY}.field.toml"
ADD = "PSX/FieldMap_Abr_1"                                       # added to what lies behind it
MARK = "# >>>> {} (written by make/wire.py: do not edit between these marks)", "# <<<< {}"


def num(v):
    return f"{v:g}" if isinstance(v, float) else str(v)


def table(d):
    return "{ " + ", ".join(f'{k} = {json.dumps(v) if isinstance(v, str) else v if isinstance(v, list) else num(v)}' for k, v in d.items()) + " }"


def motion(r):
    out = []
    if "parallax" in r:
        p = r["parallax"]
        out.append(f"parallax = {p if isinstance(p, list) else num(p)}")
    if "tint" in r:
        out.append(f"tint = {table(r['tint'])}")
    if "drift" in r:
        out.append(f"drift = {table(r['drift'])}")
    return out


def place(r):
    return [f"position = [{r['x']}, {r['y']}]", f"size = [{r['w']}, {r['h']}]", f"z = {r['z']}"]


def layer(r, last):
    """One still layer; a comment only where the reason is a new one."""
    head = "[[layers]]" + (f"{'':15s}# {r['what']}" if r["what"] != last else "")
    return "\n".join([head, f'image = "art/{r["images"][0]}"'] + place(r) + ([f'shader = "{ADD}"'] if r["add"] else []) + motion(r)) + "\n"


def film(r, last):
    ims = [f'"art/{n}"' for n in r["images"]]
    rows = [", ".join(ims[k:k + 6]) for k in range(0, len(ims), 6)]
    head = "[[tile_animation]]" + (f"{'':7s}# {r['what']}" if r["what"] != last else "")
    body = "images = [" + (rows[0] if len(rows) == 1 else "\n  " + ",\n  ".join(rows) + "\n") + "]"
    return "\n".join([head, f'name = "{r["name"]}"', body] + place(r) + ([] if r.get("once") else [f"rate = {r['rate']}"])
                     + ([f'shader = "{ADD}"'] if r["add"] else []) + motion(r)) + "\n"


def corners(q):
    return "[" + ", ".join(f"[{a}, {b}]" for a, b in q) + "]"


def scene(rows):
    out = [f"""# {L.NAME} -- Counterpane. PLACEMENT ONLY, written by studies/dreamscape/make/wire.py from layout.py (the camera, the road),
# spots.py (who and what is where) and the pictures assemble.py made. Do not edit: change those and run wire.py again.
# What is said and what happens is {FIELD.name}, joined to these rows by name.

[camera]
pitch = {L.PITCH}
distance = {L.DISTANCE}
proj = {L.PROJ}
depth_offset = {L.DEPTH_OFFSET}
range = [{L.W}, {L.H}]
[camera.scroll]
enabled = true

[walkmesh]
obj = "walkmesh.obj"

[player]
spawn = {spots.ground(spots.SPAWN["col"], spots.SPAWN["T"])}
face = {spots.SPAWN["face"]}

[[player.arrival]]          # beside the one asleep in the last bed
entrance = 1
pos = {spots.ground(spots.BESIDE["col"], spots.BESIDE["T"])}
face = {spots.BESIDE["face"]}

"""]
    for n, col, T in spots.MARKS:
        out.append(f'[[marker]]\nname = "{n}"\npos = {spots.ground(col, T)}\n')
    for n, who, col, T, face, night, _ in spots.PEOPLE:
        out.append(f'[[npc]]\nname = "{n}"\npos = {spots.ground(col, T)}\nface = {face}\n')
    for n, a, b, c, d, night in spots.LOOK:
        out.append(f'[[event]]\nname = "{n}"\nzone = {corners(spots.corners(a, b, c, d))}\n')
    last = None
    for r in rows:
        if r["kind"] == "layer":
            out.append(layer(r, last))
            last = r["what"]
    return "\n".join(out)


def between(text, name, body):
    """``text`` with what stands between the marks of ``name`` replaced."""
    a, b = (m.format(name) for m in MARK)
    assert text.count(a) == 1 and text.count(b) == 1, f"{FIELD.name} needs its two marks for {name!r}:\n{a}\n{b}"
    return re.sub(re.escape(a) + ".*?" + re.escape(b), lambda _: a + "\n" + body.rstrip() + "\n" + b, text, flags=re.S)


def field(rows, text):
    films, last = [], None
    for r in rows:
        if r["kind"] == "film":
            films.append(film(r, last))
            last = r["what"]
    text = between(text, "the films", "\n".join(films))
    names = [f'"{r["images"][0]}"' for r in rows if r.get("night")]
    lines = [", ".join(names[k:k + 4]) for k in range(0, len(names), 4)]
    text = between(text, "what the sleeping night shows", "show = [\n  " + ",\n  ".join(lines) + "\n]\nclose = { zone = " + corners(spots.close_ring()) + " }")
    text = between(text, "the new hat", 'trigger = { zone = ' + corners(spots.corners(*spots.NEW_HAT[1:])) + ', on = "press", bubble = true }')
    return between(text, "where one lies down", "zone = " + corners(spots.corners(*spots.LIE_DOWN[1:])))


if __name__ == "__main__":
    rows = json.load(open(L.OUT / "stack.json"))
    use = {n for r in rows for n in r["images"]}
    dst = L.ROOM / "art"
    dst.mkdir(parents=True, exist_ok=True)
    gone = [p for p in dst.glob("*.png") if p.name not in use]
    for p in gone:
        p.unlink()
    new = 0
    for n in sorted(use):
        a, b = ART / n, dst / n
        if not b.exists() or a.read_bytes() != b.read_bytes():
            shutil.copyfile(a, b)
            new += 1
    SCENE.write_text(scene(rows), encoding="utf-8")
    FIELD.write_text(field(rows, FIELD.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"{len(use)} pictures ({new} new or changed, {len(gone)} gone), {sum(r['kind'] == 'layer' for r in rows)} layers, {sum(r['kind'] == 'film' for r in rows)} films")
