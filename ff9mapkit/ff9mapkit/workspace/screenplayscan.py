"""The Screenplay tab's Qt-free half: what it reads, and the words and pages it shows (studies/story-editor/PLAN.md).

The tab shows a campaign's ``story.toml`` (docs/STORY_FILES.md): a route of its scenes, an outline of every beat,
one beat at a time as a page, the text standing in that beat's rooms, and the story lint's problems. Everything
here is pure, so the tests that pin it run headless:

- :func:`load` -- the one read (the doc runs it on a worker): the story, its problems, each member room's text.
- :func:`outline` / :func:`route` -- the rows the outline and the route strip show.
- :func:`beat_html` / :func:`room_html` / :func:`changes_html` -- the pages, as Qt rich text. Colours are passed
  in already made readable on the page's ground (:func:`speaker_colors`), so a theme change is a re-render.
- :func:`matches` -- the outline's filter (text and speaker).
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from .. import campaign as _campaign
from .. import dialogue as _dialogue  # noqa: F401  (imported here, on the GUI thread: the lint's lazy import
#                                      must be a cache hit on the worker -- a half-imported module there is a
#                                      roaming test failure, the Qt trap table's parked-timer row)
from .. import storyfile, storyreview, storyverdicts

TEXT_FLOOR = storyreview.TEXT_FLOOR
GRAPHIC_FLOOR = 3.0
# Act colours are palette TOKENS, so they follow a theme switch (a hex here would not, and the package's colour
# fence refuses one): blue, green, red, violet, gold -- the review page's own order -- each lifted to 3:1 on the
# route's ground by :func:`act_colors`.
ACT_TOKENS = ("accent", "success", "error", "help", "warn")


# --------------------------------------------------------------------------- reading
def load(campaign_path, plan=None) -> dict:
    """Read the story beside ``campaign_path``: ``{"state", "path", "story", "problems", "rooms", "members",
    "sig", "error"}``. ``state`` is ``"ok"``, ``"nostory"`` (no story.toml) or ``"error"`` (it is there and cannot be
    read). ``members`` are the campaign's room names (the lint's, again after each edit); ``sig`` is the file as read
    (:func:`file_sig`), so a save can tell the file was changed outside the tab. Pure apart from the reads; never
    raises for a bad file."""
    cpath = Path(campaign_path)
    sp = storyfile.story_path(cpath)
    out = {"state": "nostory", "path": sp, "story": None, "problems": [], "rooms": [], "members": [], "sig": None,
           "review": {}, "review_problems": [], "error": ""}
    if not sp.is_file():
        return out
    try:
        if plan is None:
            plan = _campaign.load_campaign(sp.with_name("campaign.toml"))
        members = [m.name for m in plan.members]
        sig = file_sig(sp)
        story, problems = storyfile.check(sp, members=members)
    except (storyfile.StoryError, _campaign.CampaignError, OSError, ValueError) as e:
        out.update(state="error", error=str(e))
        return out
    review, review_problems = storyverdicts.load(storyverdicts.review_path(sp))   # keep / rework / cut so far
    out.update(state="ok", story=story, problems=problems, rooms=storyreview.room_text(sp.parent, plan),
               members=members, sig=sig, review=review, review_problems=review_problems)
    return out


def file_sig(path):
    """What the file on disk is now: its bytes' digest, or None when it is not there (or cannot be read)."""
    import hashlib
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def relint(story: dict, members) -> list:
    """The story lint again, after an edit (the room names are the load's: an edit does not change them)."""
    return storyfile.lint(story, members=list(members) if members is not None else None)


# --------------------------------------------------------------------------- colour
def speaker_colors(story: dict, *grounds: str) -> dict:
    """Character name -> its side's colour, made readable as text on every one of ``grounds`` (4.5:1): the
    page, and the tint a marked line sits on."""
    sides = {s.get("name"): storyreview.readable(s["color"], grounds, TEXT_FLOOR)
             for s in story.get("side", [])
             if isinstance(s.get("color"), str) and storyfile._COLOR_RE.fullmatch(s["color"])}
    return {c["name"]: sides[c["side"]] for c in story.get("character", [])
            if isinstance(c.get("name"), str) and c.get("side") in sides}


def act_colors(story: dict, pal: dict) -> dict:
    """Act id -> a colour for its stretch of the route: the palette's ``ACT_TOKENS`` in turn, readable as a mark
    on the route's ground ``pal["bg"]`` (3:1)."""
    return {a.get("id"): storyreview.readable(pal[ACT_TOKENS[i % len(ACT_TOKENS)]], (pal["bg"],), GRAPHIC_FLOOR)
            for i, a in enumerate(story.get("act", []))}


# --------------------------------------------------------------------------- the outline and the route
def short_room(story: dict, name) -> str:
    for r in story.get("room", []):
        if r.get("name") == name and isinstance(r.get("short"), str) and r["short"]:
            return r["short"]
    return str(name or "?")


def beat_rooms_short(story: dict, kind: str, beat: dict) -> str:
    return " / ".join(short_room(story, r) for r in storyfile.beat_rooms(kind, beat))


def outline(story: dict) -> list:
    """The outline's groups, in order: ``(group_key, title, rows)``; a row is ``(key, label, detail)`` with
    ``key = (kind, id)``. Acts first (their scenes), then scenes in no act, the ATEs, the path talks, and one
    row for the lines and examine text that change."""
    groups = []
    acts = [a for a in story.get("act", []) if isinstance(a.get("id"), str)]
    known = {a["id"] for a in acts}

    def scene_row(s):
        return (("scene", s.get("id")), f"{s.get('id', '?')}  {s.get('title', '')}",
                f"{beat_rooms_short(story, 'scene', s)} · {storyreview.describe_start(s)}")

    for a in acts:
        rows = [scene_row(s) for s in story.get("scene", []) if s.get("act") == a["id"]]
        groups.append((("act", a["id"]), f"Act {a['id']}. {a.get('title', '')}", rows))
    loose = [scene_row(s) for s in story.get("scene", []) if s.get("act") not in known]
    if loose:
        groups.append((("act", None), "Scenes in no act", loose))
    if story.get("ate"):
        groups.append((("group", "ate"), "Optional ATEs",
                       [(("ate", a.get("id")), f"{a.get('id', '?')}  {a.get('title', '')}",
                         beat_rooms_short(story, "ate", a)) for a in story["ate"]]))
    if story.get("talk"):
        groups.append((("group", "talk"), "Conversations along the path",
                       [(("talk", t.get("id")), f"{t.get('id', '?')}  {t.get('where') or ''}".rstrip(),
                         beat_rooms_short(story, "talk", t)) for t in story["talk"]]))
    if story.get("line_change") or story.get("examine_change"):
        n = len(story.get("line_change", [])) + len(story.get("examine_change", []))
        groups.append((("group", "changes"), "Lines that change",
                       [(("changes", None), f"{n} lines and examine texts", "from a flag on")]))
    return groups


def route(story: dict) -> list:
    """The route strip's acts, in order: ``(act_id, title, stops)``; a stop is ``(scene_id, title, rooms)``.
    Scenes in no act come last under an act id of None."""
    acts = [a for a in story.get("act", []) if isinstance(a.get("id"), str)]
    known = {a["id"] for a in acts}
    out = []
    for a in acts + ([{"id": None, "title": "No act"}] if any(s.get("act") not in known
                                                              for s in story.get("scene", [])) else []):
        stops = [(str(s.get("id", "?")), str(s.get("title", "")), beat_rooms_short(story, "scene", s))
                 for s in story.get("scene", [])
                 if (s.get("act") == a["id"]) or (a["id"] is None and s.get("act") not in known)]
        if stops:
            out.append((a["id"], str(a.get("title", "")), stops))
    return out


def find_beat(story: dict, kind: str, bid):
    for b in story.get(kind, []) if kind in ("scene", "ate", "talk") else []:
        if b.get("id") == bid:
            return b
    return None


# --------------------------------------------------------------------------- the filter
def beat_words(kind: str, beat: dict) -> str:
    """Every word a beat shows, lower-cased, for the outline's search."""
    bits = [str(beat.get(k, "")) for k in ("id", "title", "where", "note", "staging", "ending")]
    parts = [beat] if kind == "talk" else beat.get("part", [])
    for p in parts:
        bits.append(str(p.get("label", "")))
        bits.extend(" ".join(str(v) for v in ln.values()) for ln in p.get("lines", []) if isinstance(ln, dict))
    return " ".join(bits).lower()


def speakers(kind: str, beat: dict) -> set:
    parts = [beat] if kind == "talk" else beat.get("part", [])
    return {ln["who"] for p in parts for ln in p.get("lines", [])
            if isinstance(ln, dict) and isinstance(ln.get("who"), str)}


def all_speakers(story: dict) -> list:
    """Everyone who speaks anywhere, most lines first."""
    counts: dict = {}
    for _k, _b, _j, _i, ln in storyfile.all_lines(story):
        if isinstance(ln.get("who"), str):
            counts[ln["who"]] = counts.get(ln["who"], 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def matches(story: dict, key, text: str = "", speaker: str = "") -> bool:
    """Whether an outline row stays under the filter: ``text`` (any word the beat shows) and ``speaker``."""
    kind, bid = key
    if kind == "changes":
        words = " ".join(" ".join(str(v) for v in c.values())
                         for c in story.get("line_change", []) + story.get("examine_change", [])).lower()
        return (not text or text.lower() in words) and not speaker
    beat = find_beat(story, kind, bid)
    if beat is None:
        return False
    if speaker and speaker not in speakers(kind, beat):
        return False
    return not text or text.lower() in beat_words(kind, beat)


# --------------------------------------------------------------------------- pages
_E = html.escape


def inline(s) -> str:
    """Script prose to rich text: `code`, **bold**, *italic*, a kit [PAGE] tag as a window break."""
    t = _E(str(s or ""))
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", t)
    t = t.replace("[PAGE]", '<br><span class="soft">(next window)</span><br>')
    return t.replace("\n", "<br>")


def prose(s) -> str:
    """Multi-line prose: paragraphs on blank lines, ``- `` lines as a list."""
    out = []
    for par in re.split(r"\n\s*\n", str(s or "").strip()):
        if not par:
            continue
        rows = par.split("\n")
        if all(r.lstrip().startswith("- ") or r.startswith("  ") for r in rows):
            items: list = []
            for r in rows:
                if r.lstrip().startswith("- "):
                    items.append(r.lstrip()[2:])
                elif items:
                    items[-1] += " " + r.strip()
            out.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
        else:
            out.append(f"<p>{inline(chr(10).join(rows))}</p>")
    return "".join(out)


def css(pal: dict) -> str:
    """The pages' stylesheet over the theme (QTextDocument's CSS subset)."""
    return (f"body {{ color: {pal['text']}; }}"
            f"h2 {{ margin: 0 0 4px 0; }} h3 {{ margin: 12px 0 2px 0; color: {pal['muted']}; }}"
            f".soft {{ color: {pal['muted']}; }} .who {{ font-weight: 600; }}"
            f".dir {{ color: {pal['muted']}; font-style: italic; }}"
            f"code {{ font-family: Consolas, 'Courier New', monospace; }}"
            f"td {{ padding: 2px 6px 2px 0; vertical-align: top; }}"
            f"th {{ color: {pal['muted']}; font-weight: 400; text-align: left; padding: 2px 12px 2px 0; }}")


def _meta(rows) -> str:
    cells = "".join(f'<tr><th>{_E(k)}</th><td>{v}</td></tr>' for k, v in rows if v)
    return f"<table cellspacing='0'>{cells}</table>" if cells else ""


def _line_row(ln: dict, colors: dict, anchor: str, hl: str | None) -> str:
    bg = f" bgcolor='{hl}'" if hl else ""
    note = f'<br><span class="soft">{inline(ln["note"])}</span>' if isinstance(ln.get("note"), str) else ""
    a = f"<a name='{anchor}'></a>"
    if isinstance(ln.get("who"), str):
        col = colors.get(ln["who"])
        style = f" style='color:{col}'" if col else ""
        did = f'<span class="dir">({inline(ln["do"])})</span>' if isinstance(ln.get("do"), str) else ""
        said = inline(ln["say"]) if isinstance(ln.get("say"), str) else ""
        return (f"<tr{bg}><td align='right' class='who'{style}>{a}{_E(ln['who'])}</td>"
                f"<td>{did}{' ' if did and said else ''}{said}{note}</td></tr>")
    for kind in ("narration", "blackout", "caption"):
        if isinstance(ln.get(kind), str):
            return (f"<tr{bg}><td align='right' class='soft'>{a}{kind}</td>"
                    f"<td><i>{inline(ln[kind])}</i>{note}</td></tr>")
    if isinstance(ln.get("direction"), str):
        return f"<tr{bg}><td>{a}</td><td class='dir'>{inline(ln['direction'])}{note}</td></tr>"
    if "wait" in ln:
        said = f": {inline(ln['note'])}" if isinstance(ln.get("note"), str) else ""
        return f"<tr{bg}><td>{a}</td><td class='dir'>wait {_E(str(ln['wait']))} frames{said}</td></tr>"
    return ""


def line_anchor(part, line) -> str:
    return f"p{part if part is not None else 0}l{line}"


def _lines(lines, colors, part, hl_line, hl_color) -> str:
    rows = "".join(_line_row(ln, colors, line_anchor(part, k), hl_color if k == hl_line else None)
                   for k, ln in enumerate(lines) if isinstance(ln, dict))
    return f"<table cellspacing='0' width='100%'>{rows}</table>" if rows else '<p class="soft">No lines yet.</p>'


def room_label(story: dict, rooms: list, name) -> str:
    titles = {r["name"]: r["title"] for r in rooms}
    row = next((r for r in story.get("room", []) if r.get("name") == name), {})
    title = titles.get(name) or (row.get("note") if row.get("planned") else "") or ""
    tag = " (planned)" if row.get("planned") is True else ""
    s = short_room(story, name)
    return f"{s} · {title}{tag}" if title else f"{s}{tag}"


def beat_html(story: dict, kind: str, beat: dict, *, colors: dict, rooms=(), hl=None, hl_color="") -> str:
    """One scene, ATE or talk as a page. ``hl`` = ``(part, line)`` to mark a line (a problem's)."""
    hl_part, hl_line = hl if hl else (None, None)
    rooms = list(rooms)
    head = f"<h2>{_E(str(beat.get('id', '?')))} · {_E(str(beat.get('title') or beat.get('where') or ''))}</h2>"
    if kind == "talk":
        meta = _meta([("Where", _E(room_label(story, rooms, beat.get("room")))
                       + (f" · {inline(beat['where'])}" if beat.get("where") else "")),
                      ("Plays", inline(storyreview.describe_gate(beat.get("requires"), beat.get("requires_clear"))
                                       or "always")),
                      ("Sets", ", ".join(f"<code>{_E(f)}</code>" for f in storyfile._strs(beat.get("sets")))),
                      ("Note", inline(beat.get("note", "")))])
        body = _lines(beat.get("lines", []), colors, None, hl_line, hl_color)
        return head + meta + body
    parts = beat.get("part", [])
    where = "<br>then ".join(_E(room_label(story, rooms, p.get("room"))) for p in parts)
    if kind == "scene":
        meta = _meta([("Where", where), ("Starts", inline(storyreview.describe_start(beat))),
                      ("Sets", ", ".join(f"<code>{_E(f)}</code>" for f in storyfile._strs(beat.get("sets")))),
                      ("Note", inline(beat.get("note", "")))])
    else:
        gate = storyreview.describe_gate(beat.get("requires"), beat.get("requires_clear"))
        meta = _meta([("Where", where), ("Shows", inline("press SELECT" + (f", {gate}" if gate else ""))),
                      ("Note", inline(beat.get("note", "")))])
    out = [head, meta]
    if beat.get("staging"):
        out.append(prose(beat["staging"]))
    many = len(parts) > 1
    for j, p in enumerate(parts):
        bits = []
        if many or p.get("label"):
            bits.append(_E(str(p.get("label") or room_label(story, rooms, p.get("room")))))
        if isinstance(p.get("cast"), list):
            bits.append("cast: " + _E(", ".join(p["cast"])) if p["cast"] else "no cast")
        elif kind == "scene":
            bits.append("narration (no cast)")
        if isinstance(p.get("player"), str):
            bits.append("player: " + _E(p["player"]))
        gate = storyreview.describe_gate(p.get("requires"), p.get("requires_clear"))
        if gate:
            bits.append(inline(gate))
        if bits:
            out.append(f"<h3>{' · '.join(bits)}</h3>")
        if p.get("staging"):
            out.append(prose(p["staging"]))
        out.append(_lines(p.get("lines", []), colors, j, hl_line if hl_part == j else None, hl_color))
    if beat.get("ending"):
        out.append(f"<p><b>End:</b> {inline(beat['ending'])}</p>")
    return "".join(out)


def act_html(story: dict, act_id, rooms=()) -> str:
    """An act as a page: its title, its note, and its scenes in order with where each plays and how it starts."""
    act = next((a for a in story.get("act", []) if a.get("id") == act_id), None)
    if act is None:
        return ""
    head = f"<h2>Act {_E(str(act_id))} · {_E(str(act.get('title', '')))}</h2>"
    meta = _meta([("Note", inline(act.get("note", "")))])
    rows = [(f"{s.get('id', '?')} · {s.get('title', '')}",          # (_meta escapes a row's key itself)
             f"{_E(beat_rooms_short(story, 'scene', s))} · {inline(storyreview.describe_start(s))}")
            for s in story.get("scene", []) if s.get("act") == act_id]
    body = _meta(rows) if rows else "<p>No scene is in this act yet.</p>"
    return head + meta + body


def changes_html(story: dict, rooms=()) -> str:
    """The lines and examine text that change, as two tables."""
    rooms = list(rooms)
    out = ["<h2>Lines that change</h2>"]
    if story.get("line_change"):
        out.append("<h3>What people say later</h3><table cellspacing='0' width='100%'>"
                   "<tr><th>Room</th><th>Who</th><th>From</th><th>Says</th></tr>")
        for c in story["line_change"]:
            says = '<i class="soft">(not here)</i>' if c.get("absent") is True else inline(c.get("say", ""))
            note = f'<br><span class="soft">{inline(c["note"])}</span>' if c.get("note") else ""
            new = ' <span class="soft">(new)</span>' if c.get("new") is True else ""
            out.append(f"<tr><td>{_E(short_room(story, c.get('room')))}</td><td>{_E(str(c.get('npc', '')))}{new}"
                       f"</td><td><code>{_E(str(c.get('after', '')))}</code></td><td>{says}{note}</td></tr>")
        out.append("</table>")
    if story.get("examine_change"):
        out.append("<h3>What examining shows later</h3><table cellspacing='0' width='100%'>"
                   "<tr><th>Room</th><th>What</th><th>From</th><th>Text</th></tr>")
        for c in story["examine_change"]:
            add = '<i class="soft">(adds)</i> ' if c.get("mode") == "add" else ""
            note = f'<br><span class="soft">{inline(c["note"])}</span>' if c.get("note") else ""
            out.append(f"<tr><td>{_E(short_room(story, c.get('room')))}</td><td><code>{_E(str(c.get('event', '')))}"
                       f"</code></td><td><code>{_E(str(c.get('after', '')))}</code></td>"
                       f"<td>{add}{inline(c.get('text', ''))}{note}</td></tr>")
        out.append("</table>")
    return "".join(out)


def room_html(story: dict, rooms: list, names) -> str:
    """The text standing in each of ``names``' rooms today (NPC lines, examine text, choices)."""
    by = {r["name"]: r for r in rooms}
    out = []
    for name in dict.fromkeys(names):
        r = by.get(name)
        out.append(f"<h3>{_E(room_label(story, rooms, name))}</h3>")
        if r is None:
            out.append('<p class="soft">Not built yet: no room file to read.</p>')
            continue
        if not (r["npcs"] or r["events"] or r["choices"]):
            out.append('<p class="soft">No text in this room yet.</p>')

        def gate(d):
            if d.get("requires_flag"):
                return f' <span class="soft">after <code>{_E(d["requires_flag"])}</code></span>'
            if d.get("requires_flag_clear"):
                return f' <span class="soft">until <code>{_E(d["requires_flag_clear"])}</code></span>'
            return ""

        for n in r["npcs"]:
            out.append(f"<p><b>{_E(n['name'])}</b>{gate(n)}<br>{inline(n['text'])}</p>")
        for e in r["events"]:
            how = "" if e.get("trigger") == "action" else ' <span class="soft">(walked into)</span>'
            out.append(f"<p><b>{_E(e['name'])}</b>{how}{gate(e)}<br>{inline(e['text'])}</p>")
        for c in r["choices"]:
            opts = "<br>".join(f"{inline(o['text'])}" + (f" → {inline(o['reply'])}" if o.get("reply") else "")
                               for o in c["options"])
            out.append(f"<p><b>Choice: {_E(c['npc'])}</b><br>{inline(c['prompt'])}<br>{opts}</p>")
    return "".join(out)


def problem_text(p) -> str:
    return f"{'Error' if p.level == 'error' else 'Warning'}: {p.text}"


def problem_target(p):
    """Where a problem points in the tab: ``(kind, id, part, line)`` for a beat, ``("changes", ...)`` for a
    change, None for the story as a whole."""
    ref = p.ref
    if ref and ref[0] in ("scene", "ate", "talk"):
        return (ref[0], ref[1], ref[2] if len(ref) > 2 else None, ref[3] if len(ref) > 3 else None)
    if ref and ref[0] in ("line_change", "examine_change"):
        return ("changes", None, None, None)
    return None
