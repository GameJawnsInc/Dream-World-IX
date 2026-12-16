"""Where a NEW beach can go on a real coast (rung C42): a block's lawful beach sites, found by the builders themselves.

THE BUILDERS ARE THE ORACLE (coast law D): no law is re-implemented here. A block's shore is the graph
``coastmorph.virgin_mint`` builds (a terrain boundary edge with both ends welded to water), split into polylines; each
polyline is cut into candidate spans (arc lengths :data:`LENGTHS`, every :data:`STEP` u, both ends at least
:data:`FRAME_MARGIN` inside the block), and every span goes to the real builders as the exact command would:

- shape ``A``: ``--virgin-mint`` alone, at the rung-3 settings (width 2.4, swash 4.6) -- the (9,17) cove, in game
  2026-07-11;
- shape ``B``: ``--bank-lower`` along the span's chord + ``--virgin-mint`` on the lowered bank, at the island-B
  settings (radius 7, slope 0.75, cap 3.6; width 3.6, swash 4.4) -- the real-scale mint, in game after four rounds,
  and in place on stock block (10,18) with a boat landing on it (rung C42). Tried where A does not pass.

Each try is SPELLED first (:func:`specs`, the very ``--virgin-mint`` / ``--bank-lower`` strings the command will
carry, always ``:landable``: a beach a boat can land on), PARSED back by the CLI's own parsers, built by
``coastmorph.build_shore_tweaks`` (the CLI's builder) and judged by ``transplant.morph_in_place`` as a dry run on stock
with ``graft=True`` (the CLI's call): so a passing site is a command that passes. A part the block's prefab lacks
(stock beaches carry Beach1/Sea1/Sea2; a cliff coast often does not) is GRAFTED (engine patch s178, a ``Graft.txt``
sidecar): the site lists it, and its command carries ``--graft-parts``.

The sand needs a language: a block with its own beach keeps its own; else the ground behind the span picks a proven
beach block to read the sand tiles from (:data:`PINS`: grass -> (7,17), the island-B source; desert -> (13,2), the
first stock block with a desert sand band). Snow, canyon and brush coasts have no beach language on the map: skipped.

The map census over every disc-1 block (``studies/overworld-editor/c42/beach_census.py``) is this scan run per block.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

PARTS = ("terrain", "object", "beach1", "sea2", "sea1", "sea3", "sea5", "sea4")
WATER = ("sea2", "sea1", "sea3", "sea5", "sea4")
LENGTHS = (8.0, 12.0, 16.0)            # a site's arc length along the shore (u)
STEP = 3.0                             # spans start every STEP u along a shore polyline
FRAME_MARGIN = 1.5                     # both span ends at least this far inside the block (the frame stays stock's)
#: the sand language by the ground behind the span: a proven beach block to read the sand tiles from
PINS = {"grass": (7, 17), "desert": (13, 2)}
#: the two shapes, as the CLI spells them (module docstring)
SHAPES = {"A": {"mint": {"width": 2.4, "swash": 4.6}},
          "B": {"bank": {"radius": 7.0, "shore_slope": 0.75, "cap": 3.6}, "mint": {"width": 3.6, "swash": 4.4}}}
END_STEP = 0.001                       # a span end's grid (the spec carries three decimals)


def _topo(t3) -> int:
    from .coastmorph import decode_id
    return decode_id(int(round(t3[0][3][0])))["topograph"]


def _num(v: float, step: float = END_STEP) -> str:
    from .forestedit import fmt_num
    return fmt_num(v, step)


def shore_chains(tris) -> list:
    """The virgin_mint shore graph (terrain once-edges with both ends welded to water), split into polylines at every
    vertex whose degree is not 2: a list of ``[(x, y, z), ...]``. ``tris`` maps a part to its world tris."""
    from .coastmorph import _pk
    water_k = set()
    for p in WATER:
        for t3 in tris.get(p) or ():
            for v in t3:
                water_k.add(_pk(v[0]))
    e_count = defaultdict(int)
    pos_of = {}
    for t3 in tris.get("terrain") or ():
        ps = [v[0] for v in t3]
        for v in t3:
            pos_of.setdefault(_pk(v[0]), v[0])
        for i in range(3):
            e_count[frozenset((_pk(ps[i]), _pk(ps[(i + 1) % 3])))] += 1
    adj = defaultdict(set)
    for e, c in e_count.items():
        if c != 1 or len(e) != 2:
            continue
        a, b = tuple(e)
        if a in water_k and b in water_k:
            adj[a].add(b)
            adj[b].add(a)
    seen = set()
    chains = []
    ends = [k for k in adj if len(adj[k]) != 2]
    for s in ends + sorted(adj):
        for n in sorted(adj[s]):
            e = frozenset((s, n))
            if e in seen:
                continue
            path = [s, n]
            seen.add(e)
            while len(adj[path[-1]]) == 2 and path[-1] != s:
                a, b = sorted(adj[path[-1]])
                nxt = b if a == path[-2] else a
                e = frozenset((path[-1], nxt))
                if e in seen:
                    break
                seen.add(e)
                path.append(nxt)
            chains.append([tuple(float(c) for c in pos_of[k]) for k in path])
    return chains


def spans(chain, block, *, lengths=LENGTHS, step: float = STEP) -> list:
    """Candidate spans along one shore polyline: ``(L, s, start, end, run)`` -- arc length, arc position, the end
    points ``(x, z)`` on the :data:`END_STEP` grid and the shore between them (``[(x, z), ...]``, the ghost's line).
    Both ends lie :data:`FRAME_MARGIN` inside the block, and the chord is at least half the arc (no hairpins)."""
    fx0, fz1 = 64.0 * block[0], -64.0 * block[1]
    fx1, fz0 = fx0 + 64.0, fz1 - 64.0
    cum = [0.0]
    for a, b in zip(chain, chain[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[2] - a[2]))

    def at(s):
        for i in range(1, len(cum)):
            if cum[i] >= s:
                t = (s - cum[i - 1]) / max(cum[i] - cum[i - 1], 1e-9)
                a, b = chain[i - 1], chain[i]
                return (a[0] + t * (b[0] - a[0]), a[2] + t * (b[2] - a[2]))
        return (chain[-1][0], chain[-1][2])

    def inside(p):
        return min(p[0] - fx0, fx1 - p[0], p[1] - fz0, fz1 - p[1]) >= FRAME_MARGIN

    def grid(p):
        return tuple(round(round(v / END_STEP) * END_STEP, 6) for v in p)

    out = []
    total = cum[-1]
    for L in lengths:
        s = step / 2
        while s + L <= total:
            a, b = at(s), at(s + L)
            if inside(a) and inside(b) and math.hypot(b[0] - a[0], b[1] - a[1]) >= 0.5 * L:
                run = [a] + [(chain[i][0], chain[i][2]) for i in range(len(cum)) if s < cum[i] < s + L] + [b]
                out.append((float(L), round(s, 2), grid(a), grid(b), [(round(x, 3), round(z, 3)) for x, z in run]))
            s += step
    return out


def ground_family(tris, a, b):
    """The ground family behind a span: the ``transplant.FAMILY_TOPOS`` name most common among terrain tris whose
    centroid lies within 8u of the chord's midpoint; None when none does."""
    from .transplant import FAMILY_TOPOS
    mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    c = Counter()
    for t3 in tris.get("terrain") or ():
        cx = sum(v[0][0] for v in t3) / 3
        cz = sum(v[0][2] for v in t3) / 3
        if math.hypot(cx - mx, cz - mz) > 8.0:
            continue
        tp = _topo(t3)
        for name, s in FAMILY_TOPOS.items():
            if tp in s:
                c[name] += 1
    return c.most_common(1)[0][0] if c else None


def specs(a, b, shape: str, pins=None) -> tuple:
    """``(mint_spec, bank_spec or None)``: the ``--virgin-mint`` and ``--bank-lower`` strings of a span ``a``-``b``
    in ``shape`` (:data:`SHAPES`), always ``:landable``. ``pins`` is the sand-language block, or None for the block's
    own sand."""
    sh = SHAPES[shape]
    ends = f"{_num(a[0])},{_num(a[1])}:{_num(b[0])},{_num(b[1])}"
    m = sh["mint"]
    mint = f"{ends}:{m['width']:g}:{m['swash']:g}"
    if pins is not None:
        mint += f":pins={int(pins[0])},{int(pins[1])}"
    mint += ":landable"
    bank = None
    if "bank" in sh:
        k = sh["bank"]
        mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        bank = (f"{_num(mid[0], END_STEP / 2)},{_num(mid[1], END_STEP / 2)}:{k['radius']:g}:{k['shore_slope']:g}:"
                f"{k['cap']:g}:along={_num(a[0])},{_num(a[1])}/{_num(b[0])},{_num(b[1])}")
    return mint, bank


def build(block, mint: str, bank=None, *, disc: int = 1, game=None) -> tuple:
    """``(tweaks, notes)``: what ``world-transplant --in-place --virgin-mint MINT [--bank-lower BANK]`` builds on
    ``block`` -- the CLI's own parsers and builder."""
    from . import coastmorph as CM
    return CM.build_shore_tweaks(tuple(block), bank=CM.parse_bank_lower_spec(bank) if bank else None,
                                 mint=CM.parse_virgin_mint_spec(mint), disc=disc, game=game)


def judge(block, tweaks, *, disc: int = 1, game=None) -> dict:
    """The in-place deploy's verdict on stock (``transplant.morph_in_place``, a dry run, ``graft=True``, every part:
    the CLI's call): ``{"ok", "gate", "why", "grafted"}``."""
    from . import transplant as TR
    try:
        s = TR.morph_in_place("", cell=tuple(block), tweaks=list(tweaks), disc=disc, game=game, dry_run=True,
                              graft=True)
    except ValueError as e:
        return {"ok": False, "gate": "in-place", "why": _short(e), "grafted": []}
    bad = next((g for g in s["gates"] if not g.get("ok", True)), None)
    return {"ok": bad is None, "gate": bad.get("gate") if bad else None,
            "why": _short(bad.get("message") or bad.get("gate")) if bad else "",
            "grafted": list(s.get("grafted") or [])}


def _short(msg, n: int = 160) -> str:
    msg = " ".join(str(msg).split())
    return msg if len(msg) <= n else msg[:n] + "..."


def read_block(block, *, disc: int = 1, game=None) -> dict:
    """``{part: world tris}`` of a stock block (the scan's one read)."""
    from . import transplant as TR
    return {p: TR.world_tris(int(block[0]), int(block[1]), p, disc=disc, game=game) for p in PARTS}


def try_span(block, a, b, *, tris, disc: int = 1, game=None) -> dict:
    """One span through the builders (module docstring): the site row. ``ok`` rows carry ``mint``/``bank`` (the
    command's specs), ``shape``, ``grafted`` (the parts the engine hosts, s178) and ``notes``; a refused row says
    ``why`` (the builder's or the gate's words, the shape it came from first)."""
    from .coastmorph import _sand_band_family
    row = {"start": list(a), "end": list(b), "ground": ground_family(tris, a, b)}
    try:
        own = _sand_band_family(tris["terrain"], what=f"block {tuple(block)}") if tris.get("beach1") else None
    except ValueError:
        own = None
    if own and own.get("name") in PINS:
        pins = None
        row["pins"] = None
    elif row["ground"] in PINS:
        pins = PINS[row["ground"]]
        row["pins"] = list(pins)
    else:
        row.update(ok=False, why=f"no beach language for {row['ground'] or 'this'} ground on the map")
        return row
    whys = []
    for shape in ("A", "B"):
        mint, bank = specs(a, b, shape, pins)
        try:
            tweaks, notes = build(block, mint, bank, disc=disc, game=game)
            v = judge(block, tweaks, disc=disc, game=game)
        except ValueError as e:                          # the builder's refusal, in its words
            whys.append(f"{shape}: {_short(e)}")
            continue
        except Exception as e:                           # noqa: BLE001 -- a builder CRASH is a kit bug: said as one,
            whys.append(f"{shape}: builder error (a kit bug): {type(e).__name__}: {_short(e)}")
            row["error"] = True                          # and kept to this span (the block's other sites still scan)
            continue
        if v["ok"]:
            row.update(ok=True, shape=shape, mint=mint, bank=bank, grafted=v["grafted"],
                       notes=[n for n in notes if n.startswith("beach_front")])
            return row
        whys.append(f"{shape}: {v['gate']}: {v['why']}")
    row.update(ok=False, why="; ".join(whys))
    return row


def scan_block(bx: int, by: int, *, disc: int = 1, game=None, lengths=LENGTHS, ok_only: bool = True) -> list:
    """Block ``(bx, by)``'s beach sites (:func:`try_span` rows, each with ``L``, ``run`` and ``block``), on stock.
    ``ok_only`` keeps the passing ones (the card's); the census keeps every try."""
    block = (int(bx), int(by))
    tris = read_block(block, disc=disc, game=game)
    if not tris["terrain"] or not any(tris[p] for p in WATER):
        return []
    out = []
    for chain in shore_chains(tris):
        for L, s, a, b, run in spans(chain, block, lengths=lengths):
            row = try_span(block, a, b, tris=tris, disc=disc, game=game)
            if ok_only and not row.get("ok"):
                continue
            row.update(block=list(block), L=L, s=s, run=[list(p) for p in run])
            out.append(row)
    return out
