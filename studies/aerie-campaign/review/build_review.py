"""Build the story-review page for Highgale Heights from the sources, so it can be rebuilt whenever they change.

    py studies/aerie-campaign/review/build_review.py      -> studies/aerie-campaign/review/index.html

Reads SCRIPT.md (acts, scenes, optional ATEs, path conversations, lines that change, owner decisions), README.md
(*The story*) and every room's HG_*/hg_*.field.toml (NPC lines, examine text, choices), turns the Markdown into a
small list of blocks, and inlines it as JSON into template.html. Nothing here edits a source.
"""
from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parent

ROOM_CODES = ["M1", "M2", "M3", "M4", "P1", "P2", "P3", "P4", "P5", "P6", "G1", "G2", "G3", "G4"]  # ids 31700..31713


def blocks(lines: list[str]) -> list[dict]:
    """The Markdown subset the script uses -> blocks: p, ul, ol, table, quote, h (a bold label line like 'M4:')."""
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s or s == "---":
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in re.split(r"(?<!\\)\|", lines[i].strip())[1:-1]]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            out.append({"t": "table", "head": rows[0], "rows": rows[1:]})
            continue
        if s.startswith(">"):
            paras, cur = [], []
            while i < len(lines) and lines[i].strip().startswith(">"):
                t = lines[i].strip()[1:].strip()
                if t:
                    cur.append(t)
                elif cur:
                    paras.append(" ".join(cur))
                    cur = []
                i += 1
            if cur:
                paras.append(" ".join(cur))
            out.append({"t": "quote", "paras": paras})
            continue
        m = re.match(r"(\s*)(- |\d+\. )(.*)", ln)
        if m:
            kind = "ul" if m.group(2) == "- " else "ol"
            items = []
            while i < len(lines):
                mm = re.match(r"(\s*)(- |\d+\. )(.*)", lines[i])
                if mm and (mm.group(2) == "- ") == (kind == "ul") and len(mm.group(1)) <= len(m.group(1)):
                    items.append(mm.group(3).strip())
                    i += 1
                elif items and lines[i].startswith("  ") and lines[i].strip():
                    items[-1] += " " + lines[i].strip()
                    i += 1
                else:
                    break
            out.append({"t": kind, "items": items})
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"\s*(\||>|- |\d+\. |---$)", lines[i]):
            para.append(lines[i].strip())
            i += 1
        text = " ".join(para)
        out.append({"t": "h" if re.fullmatch(r"[A-Z][\w ()]*:", text) else "p", "text": text})
    return out


def sections(md: str, level: str) -> list[tuple[str, list[str]]]:
    """Split Markdown at headings of exactly ``level`` ('## ' or '### ') -> [(heading, body lines)]."""
    out, cur, body = [], None, []
    for ln in md.splitlines():
        if ln.startswith(level) and not ln.startswith(level + "#"):
            if cur is not None:
                out.append((cur, body))
            cur, body = ln[len(level):].strip(), []
        elif cur is not None:
            body.append(ln)
    if cur is not None:
        out.append((cur, body))
    return out


def script() -> dict:
    md = (CAMPAIGN / "SCRIPT.md").read_text(encoding="utf-8")
    top = dict(sections(md, "## "))
    glance = {}
    for b in blocks(top["The scenes at a glance"]):
        if b["t"] == "table":
            for r in b["rows"]:
                if re.fullmatch(r"(S\d\d|ATE-\w|B1-B9)", r[0]):
                    glance[r[0]] = dict(zip(["id", "title", "room", "starts", "sets", "kit"], r))
    acts = []
    for head, body in sections(md, "## "):
        m = re.match(r"Act ([IVX]+)\. (.*)", head)
        if not m:
            continue
        scenes = []
        for sh, sb in sections("\n".join(body), "### "):
            sm = re.match(r"(S\d\d)\. (.*?) \((.*?)\)(?: — (.*))?$", sh)
            if not sm:
                continue
            sid = sm.group(1)
            scenes.append({"id": sid, "title": sm.group(2), "where": sm.group(3), "note": sm.group(4) or "",
                           "meta": glance.get(sid, {}), "blocks": blocks(sb)})
        intro = blocks([ln for ln in body if not ln.startswith("### ")][: next(
            (k for k, ln in enumerate(body) if ln.startswith("### ")), len(body))])
        acts.append({"num": m.group(1), "title": m.group(2), "intro": intro, "scenes": scenes})
    how = dict(sections("\n".join(top["How scenes work in the kit (what shaped this script)"]), "### "))
    return {
        "acts": acts,
        "ates": blocks(top["Optional ATEs (press SELECT)"]),
        "paths": blocks(top["Conversations along the path"]),
        "changes": blocks(top["Lines that change"]),
        "decisions": blocks(top["Owner decisions (2026-12-09)"]),
        "leads": blocks(how.get("Who leads where", [])),
        "glance": list(glance.values()),
    }


def story() -> list[dict]:
    md = (CAMPAIGN / "README.md").read_text(encoding="utf-8")
    return blocks(dict(sections(md, "## "))["The story"])


def rooms() -> list[dict]:
    out = []
    for f in sorted(CAMPAIGN.glob("HG_*/hg_*.field.toml")):
        raw = tomllib.loads(f.read_text(encoding="utf-8"))
        fid = int(raw["field"]["id"])
        if not 31700 <= fid <= 31713:
            continue
        gate = lambda d: {k: d[k] for k in ("requires_flag", "requires_flag_clear") if k in d}  # noqa: E731
        out.append({
            "code": ROOM_CODES[fid - 31700], "id": fid, "title": raw["field"].get("title", raw["field"]["name"]),
            "npcs": [{"name": n.get("name", ""), "preset": n.get("preset", ""), "text": n["dialogue"], **gate(n)}
                     for n in raw.get("npc", []) if n.get("dialogue")],
            "events": [{"name": e.get("name", ""), "trigger": e.get("trigger", "walk"), "text": e["message"], **gate(e)}
                       for e in raw.get("event", []) if e.get("message")],
            "choices": [{"npc": c.get("npc", ""), "prompt": c.get("prompt", ""),
                         "options": [{"text": o.get("text", ""), "reply": o.get("reply", "")}
                                     for o in c.get("options", [])]}
                        for c in raw.get("choice", [])],
        })
    return sorted(out, key=lambda r: r["id"])


def main() -> None:
    data = {"story": story(), "rooms": rooms(), **script()}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (HERE / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", blob)
    (HERE / "index.html").write_text(html, encoding="utf-8", newline="\n")
    n = sum(len(a["scenes"]) for a in data["acts"])
    print(f"wrote {HERE / 'index.html'}: {n} scenes in {len(data['acts'])} acts, {len(data['rooms'])} rooms, "
          f"{len(blob) // 1024} KB of data")


if __name__ == "__main__":
    main()
