"""The story-review page: one self-contained HTML file for reading and marking a campaign's script
(``ff9mapkit story review``; docs/STORY_FILES.md, *The review page*).

It shows the story file (scenes act by act with their staging and lines, optional ATEs, path talks, lines and
examine text that change), the text standing in every campaign room today (NPC lines, examine text, choices, read
from each member's ``field.toml``), and the story lint's problems. Each scene, ATE, talk and room has keep / rework /
cut and a note, kept in the reader's browser and copied out as one list. Nothing is fetched when it opens.

The page is ``data/story_review.html`` with the data inlined as JSON (:func:`page_data` builds it; :func:`render`
inlines it). Speaker colours come from the story's ``[[side]]`` rows, made readable on the page's light and dark
paper (:func:`readable`), so any colour an author picks still reads at 4.5:1.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from . import storyfile

#: the page's paper in each theme (data/story_review.html --paper) and the header's night band (--night)
LIGHT_PAPER, DARK_PAPER, NIGHT = "#ffffff", "#1c1b26", "#211f33"
TEXT_FLOOR = 4.5


# --------------------------------------------------------------------------- colour
def _rgb(hexs: str) -> tuple:
    h = hexs.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in rgb)


def _lum(rgb) -> float:
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = _lum(_rgb(a)), _lum(_rgb(b))
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def readable(color: str, grounds, floor: float = TEXT_FLOOR) -> str:
    """``color`` mixed toward black (light grounds) or white (dark grounds) in small steps until it reads at
    ``floor`` on every one of ``grounds``; the colour itself when it already does."""
    toward = (0, 0, 0) if _lum(_rgb(grounds[0])) > 0.5 else (255, 255, 255)
    base = _rgb(color)
    for step in range(0, 101):
        t = step / 100
        c = _hex(tuple(b + (w - b) * t for b, w in zip(base, toward)))
        if all(contrast(c, g) >= floor for g in grounds):
            return c
    return _hex(toward)


# --------------------------------------------------------------------------- words
def describe_gate(requires=None, requires_clear=None) -> str:
    """A gate in a reader's words: ``after `a`, until `b``` (until = while the flag is still clear)."""
    bits = [f"after `{f}`" for f in storyfile._strs(requires)] + [f"until `{f}`" for f in storyfile._strs(requires_clear)]
    return ", ".join(bits)


def describe_start(scene: dict) -> str:
    """How a scene starts, in a reader's words."""
    starts = scene.get("starts", "entry")
    head = {"entry": "On entry",
            "talk": f"Talking to {scene.get('talk_to', '?')}",
            "step": f"Stepping onto `{scene.get('zone', '?')}`",
            "press": f"Pressing at `{scene.get('zone', '?')}`",
            "after": f"Straight after {scene.get('after_scene', '?')}"}.get(starts, str(starts))
    gate = describe_gate(scene.get("requires"), scene.get("requires_clear"))
    text = f"{head}, {gate}" if gate else head
    if scene.get("ambient") is True:
        text += "; the player can walk"
    return text


def anchor(bid) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(bid).lower()).strip("-") or "x"


# --------------------------------------------------------------------------- rooms
def room_text(campaign_dir: Path, plan) -> list:
    """Every campaign member's standing text, in member order: ``{name, id, title, npcs, events, choices}``."""
    out = []
    for m in plan.members:
        raw = {}
        try:
            raw = tomllib.loads((campaign_dir / m.toml_rel).read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            pass
        fld = raw.get("field", {}) if isinstance(raw.get("field"), dict) else {}

        def gate(d):
            return {k: d[k] for k in ("requires_flag", "requires_flag_clear") if isinstance(d.get(k), str)}

        out.append({
            "name": m.name, "id": m.new_id, "title": str(fld.get("title") or m.name),
            "npcs": [{"name": str(n.get("name", "")), "text": n["dialogue"], **gate(n)}
                     for n in raw.get("npc", []) if isinstance(n, dict) and isinstance(n.get("dialogue"), str)],
            "events": [{"name": str(e.get("name", "")), "trigger": str(e.get("trigger", "walk")), "text": e["message"],
                        **gate(e)}
                       for e in raw.get("event", []) if isinstance(e, dict) and isinstance(e.get("message"), str)],
            "choices": [{"npc": str(c.get("npc", "")), "prompt": str(c.get("prompt", "")),
                         "options": [{"text": str(o.get("text", "")), "reply": str(o.get("reply", ""))}
                                     for o in c.get("options", []) if isinstance(o, dict)]}
                        for c in raw.get("choice", []) if isinstance(c, dict)],
        })
    return out


# --------------------------------------------------------------------------- the page
def page_data(story: dict, problems=(), *, rooms=(), preface: str = "", store_key: str = "",
              source: str = storyfile.FILE_NAME, verdicts=None) -> dict:
    """The JSON the page renders: the story, made ready to show (room labels, starts and gates in words, anchors),
    the rooms' standing text, the lint's problems, and the review so far (``verdicts``, story.review.toml's: the
    page starts from it; what is marked in the browser stays there and wins)."""
    title = str(story["story"].get("title") or "Untitled")
    room_rows = {r.get("name"): r for r in story["room"] if isinstance(r.get("name"), str)}
    room_titles = {r["name"]: r["title"] for r in rooms}

    def short(name):
        row = room_rows.get(name, {})
        return str(row.get("short") or name)

    def label(name):
        row = room_rows.get(name, {})
        title_ = room_titles.get(name) or (row.get("note") if row.get("planned") else None) or ""
        tag = " (planned)" if row.get("planned") is True else ""
        return f"{short(name)} · {title_}{tag}" if title_ else f"{short(name)}{tag}"

    def lines(ls):
        return [dict(ln) for ln in ls if isinstance(ln, dict)]

    sides = [{"name": str(s.get("name")),
              "light": readable(s["color"], (LIGHT_PAPER, "#fbfaf7")),
              "dark": readable(s["color"], (DARK_PAPER, NIGHT))}
             for s in story["side"] if isinstance(s.get("color"), str) and storyfile._COLOR_RE.fullmatch(s["color"])]
    side_index = {s["name"]: i for i, s in enumerate(sides)}
    chars = {c["name"]: side_index[c["side"]] for c in story["character"]
             if isinstance(c.get("name"), str) and c.get("side") in side_index}

    scenes = []
    for s in story["scene"]:
        parts = [{"label": p.get("label", ""), "room": p.get("room", ""), "room_label": label(p.get("room", "")),
                  **({"cast": p["cast"]} if isinstance(p.get("cast"), list) else {}),
                  **({"player": p["player"]} if isinstance(p.get("player"), str) else {}),
                  "lines": lines(p.get("lines", []))} for p in s.get("part", [])]
        scenes.append({"id": str(s.get("id", "?")), "anchor": anchor(s.get("id")), "act": s.get("act", ""),
                       "title": str(s.get("title", "")), "start": describe_start(s),
                       "sets": storyfile._strs(s.get("sets")), "note": s.get("note", ""),
                       "staging": s.get("staging", ""), "ending": s.get("ending", ""),
                       "rooms_short": " / ".join(short(p["room"]) for p in parts), "parts": parts})
    ates = [{"id": str(a.get("id", "?")), "anchor": anchor(a.get("id")), "title": str(a.get("title", "")),
             "gate": ("press SELECT" + (", " + g if (g := describe_gate(a.get("requires"), a.get("requires_clear")))
                                        else "")),
             "note": a.get("note", ""),
             "parts": [{"label": p.get("label", ""), "room_label": label(p.get("room", "")),
                        "gate": describe_gate(p.get("requires"), p.get("requires_clear")),
                        "lines": lines(p.get("lines", []))} for p in a.get("part", [])]}
            for a in story["ate"]]
    talks = [{"id": str(t.get("id", "?")), "anchor": anchor(t.get("id")), "room_label": label(t.get("room", "")),
              "where": t.get("where", ""), "gate": describe_gate(t.get("requires"), t.get("requires_clear")) or "always",
              "sets": storyfile._strs(t.get("sets")), "note": t.get("note", ""), "lines": lines(t.get("lines", []))}
             for t in story["talk"]]
    line_changes = [{"room_label": label(c.get("room", "")), "npc": c.get("npc", ""), "after": c.get("after", ""),
                     "say": c.get("say", ""), "absent": c.get("absent") is True, "new": c.get("new") is True,
                     "note": c.get("note", "")} for c in story["line_change"]]
    examine_changes = [{"room_label": label(c.get("room", "")), "event": c.get("event", ""),
                        "after": c.get("after", ""), "mode": c.get("mode", "replace"), "text": c.get("text", ""),
                        "note": c.get("note", "")} for c in story["examine_change"]]
    page_rooms = [{"key": short(r["name"]), "name": r["name"], "id": r["id"], "title": r["title"],
                   "npcs": r["npcs"], "events": r["events"], "choices": r["choices"]} for r in rooms]
    member_names = {r["name"] for r in rooms}
    for name, row in room_rows.items():
        if row.get("planned") is True and name not in member_names:
            page_rooms.append({"key": short(name), "name": name, "id": None,
                               "title": f"{row.get('note') or name} (planned)", "npcs": [], "events": [],
                               "choices": []})

    def n(k, one, many):
        return f"{k} {one if k == 1 else many}"

    bits = [n(len(scenes), "scene", "scenes") + (f" in {n(len(story['act']), 'act', 'acts')}" if story["act"] else "")]
    if ates:
        bits.append(n(len(ates), "optional ATE", "optional ATEs"))
    if talks:
        bits.append(n(len(talks), "conversation along the path", "conversations along the path"))
    if line_changes or examine_changes:
        bits.append(f"{len(line_changes) + len(examine_changes)} lines and examine texts that change")
    if rooms:
        bits.append(f"the text standing in {n(len(rooms), 'room', 'rooms')}")
    summary = (", ".join(bits[:-1]) + " and " + bits[-1] if len(bits) > 1 else bits[0]) + "."
    return {
        "title": title, "when": story["story"].get("when", ""), "about": story["story"].get("about", ""),
        "summary": summary, "preface": preface or "", "source": source,
        "store_key": store_key or f"ff9mapkit-story-review:{title}",
        "verdicts": {k: {"v": e.get("verdict"), "n": e.get("note") or ""} for k, e in (verdicts or {}).items()},
        "sides": sides, "chars": chars,
        "acts": [{"id": str(a.get("id", "")), "title": str(a.get("title", "")), "note": a.get("note", "")}
                 for a in story["act"]],
        "scenes": scenes, "ates": ates, "talks": talks,
        "line_changes": line_changes, "examine_changes": examine_changes, "rooms": page_rooms,
        "problems": [{"level": p.level, "text": p.text} for p in problems],
    }


def template() -> str:
    """The page (package data: works from a wheel)."""
    try:
        from importlib.resources import files
        return files("ff9mapkit").joinpath("data/story_review.html").read_text(encoding="utf-8")
    except (ImportError, FileNotFoundError, OSError):
        return (Path(__file__).parent / "data" / "story_review.html").read_text(encoding="utf-8")


def render(data: dict) -> str:
    """The page with ``data`` inlined. ``</`` is escaped so no text can close the script element."""
    import html
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = template()
    assert "/*DATA*/null" in page and "{{TITLE}}" in page
    return page.replace("{{TITLE}}", html.escape(data["title"])).replace("/*DATA*/null", blob, 1)


def write(path, out=None, *, preface: str = "", store_key: str = "") -> tuple:
    """Build the review page for the story at ``path`` (a story.toml, its campaign.toml or the campaign folder)
    and write it to ``out`` (default ``story-review.html`` beside the story). Returns ``(out, data)``. Raises
    :class:`storyfile.StoryError` when there is no readable story file."""
    from . import campaign, fsutil
    sp = storyfile.story_path(path)
    cpath = sp.with_name("campaign.toml")
    plan = campaign.load_campaign(cpath) if cpath.is_file() else None
    members = [m.name for m in plan.members] if plan else None
    story, problems = storyfile.check(sp, members=members)
    rooms = room_text(sp.parent, plan) if plan else []
    from . import storyverdicts
    verdicts, _ = storyverdicts.load(storyverdicts.review_path(sp))
    data = page_data(story, problems, rooms=rooms, preface=preface, store_key=store_key,
                     source=f"{sp.parent.name}/{sp.name}", verdicts=verdicts)
    dest = Path(out) if out else sp.with_name("story-review.html")
    fsutil.atomic_write_text(dest, render(data), encoding="utf-8", newline="\n")
    return dest, data
