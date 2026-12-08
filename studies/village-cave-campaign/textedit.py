"""Hollowmere's spoken and shown text: export every string to JSON for the text-editor page, apply edits back.

    py studies/village-cave-campaign/textedit.py export  out/text_export.json
    py studies/village-cave-campaign/textedit.py apply   edits.json            # dry run: says what would change
    py studies/village-cave-campaign/textedit.py apply   edits.json --write    # rewrites the field.toml strings

The text lives in each room's `HM_*/hm_*.field.toml`. A string is found by its KEY (dialogue, message, prompt, text,
reply, say, announce) and its ORDER in the file, so an edit names the file and the nth such string, and carries the
original text: an edit whose original no longer matches the file is refused (the file changed since the export).
Only the string literal is rewritten; every comment, every other line and the file's line endings stay as they are.
The scene.toml carries none of this text. Names (an NPC's `name`, a cutscene's `speaker`) are identifiers or labels and
are not editable here.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = ("dialogue", "message", "prompt", "text", "reply", "say", "announce")
# one basic string after a text key, on a line that is not a comment
RX = re.compile(r'(?<![\w.])(' + "|".join(KEYS) + r')(\s*=\s*)"((?:[^"\\\n]|\\.)*)"')
HEADER = re.compile(r"^\s*\[\[?([\w.]+)\]\]?")
NAME = re.compile(r'^\s*(?:name|actor|zone)?\s*name\s*=\s*"([^"]*)"')

KIND = {
    "dialogue": "talk", "message": "sign / event message", "prompt": "prompt", "text": "choice option",
    "reply": "choice reply", "say": "cutscene line", "announce": "battle announcement",
}


def decode(lit):
    return json.loads('"' + lit + '"')          # TOML basic-string escapes used here are JSON's


def encode(text):
    return json.dumps(text, ensure_ascii=False)[1:-1]


def room_order():
    import importlib.util
    spec = importlib.util.spec_from_file_location("rooms", HERE / "blockout" / "rooms.py")
    sys.path.insert(0, str(HERE / "blockout"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def field_files():
    out = []
    for p in sorted(HERE.glob("HM_*/*.field.toml")):
        out.append(p)
    return out


def scan(path):
    """Every text string in the file, in file order: [{n, key, text, span, table, label}]."""
    src = path.read_bytes().decode("utf-8")
    items, table, label, count = [], "", "", {}
    block, when = 0, {}
    pos = 0
    for line in src.splitlines(keepends=True):
        stripped = line.lstrip()
        if stripped.startswith("#"):
            pos += len(line)
            continue
        h = HEADER.match(line)
        if h:
            table, label = h.group(1), ""
            block += 1
        nm = re.match(r'\s*name\s*=\s*"([^"]*)"', line)
        if nm and not label:
            label = nm.group(1)
        fl = re.match(r'\s*(requires_flag_clear|requires_flag|set_flag|once_flag)\s*=\s*"([^"]*)"', line)
        if fl and fl.group(1).startswith("requires"):
            when.setdefault(block, []).append(("until " if fl.group(1).endswith("clear") else "once ") + fl.group(2))
        for m in RX.finditer(line):
            key = m.group(1)
            count[key] = count.get(key, 0) + 1
            items.append({"n": count[key], "key": key, "text": decode(m.group(3)), "table": table, "label": label,
                          "block": block, "span": (pos + m.start(3), pos + m.end(3)), "line": src.count("\n", 0, pos) + 1})
        pos += len(line)
    for it in items:
        it["when"] = "; ".join(when.get(it["block"], []))
    return src, items


def export(out):
    R = room_order()
    rooms = []
    for key in R.ORDER:
        r = R.ROOMS[key]
        folder = [f for f in field_files() if f.parent.name.upper().startswith("HM_") and
                  _field_id(f) == r["id"]] if isinstance(r, dict) and "id" in r else []
        rooms.append((key, r, folder))
    return rooms


def _field_id(path):
    m = re.search(r'^\s*id\s*=\s*(\d+)', path.read_text(encoding="utf-8"), re.M)
    return int(m.group(1)) if m else None


def build_export():
    R = room_order()
    reg = R.ROOMS
    out = []
    for key in R.ORDER:
        r = reg[key]
        rid = getattr(r, "id", None) if not isinstance(r, dict) else r.get("id")
        name = r.get("title") or r.get("name")
        folder = None
        for p in field_files():
            if _field_id(p) == rid:
                folder = p
        if folder is None:
            continue
        _, items = scan(folder)
        out.append({
            "room": key, "id": rid, "name": name or key, "file": folder.relative_to(HERE).as_posix(),
            "items": [{"id": f"{folder.relative_to(HERE).as_posix()}|{i['key']}|{i['n']}",
                       "kind": KIND[i["key"]], "who": i["label"], "table": i["table"], "line": i["line"], "when": i["when"],
                       "text": i["text"]} for i in items],
        })
    return out


def apply(edits, write):
    by_file = {}
    for e in edits:
        f, key, n = e["id"].split("|")
        by_file.setdefault(f, []).append((key, int(n), e["old"], e["new"], e["id"]))
    bad, changed = [], 0
    for f, lst in by_file.items():
        path = HERE / f
        src, items = scan(path)
        look = {(i["key"], i["n"]): i for i in items}
        reps = []
        for key, n, old, new, eid in lst:
            it = look.get((key, n))
            if it is None:
                bad.append(f"{eid}: no such string in the file now")
            elif it["text"] != old:
                bad.append(f"{eid}: the file's text is no longer the one you edited from -- got {it['text'][:60]!r}")
            elif new != old:
                reps.append((it["span"], encode(new)))
                changed += 1
        for (a, b), lit in sorted(reps, reverse=True):
            src = src[:a] + lit + src[b:]
        if write and reps:
            path.write_bytes(src.encode("utf-8"))
        if reps:
            print(f"{f}: {len(reps)} string(s) {'rewritten' if write else 'would change'}")
    for b in bad:
        print("REFUSED", b)
    print(f"{changed} string(s) {'written' if write else 'would change (dry run; --write to apply)'}, {len(bad)} refused")
    return 0 if not bad else 1


def main(argv):
    if len(argv) >= 3 and argv[1] == "export":
        data = build_export()
        Path(argv[2]).parent.mkdir(parents=True, exist_ok=True)
        Path(argv[2]).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        n = sum(len(r["items"]) for r in data)
        print(f"{n} strings in {len(data)} rooms -> {argv[2]}")
        return 0
    if len(argv) >= 3 and argv[1] == "apply":
        raw = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
        edits = raw["edits"] if isinstance(raw, dict) else raw
        return apply(edits, "--write" in argv)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
