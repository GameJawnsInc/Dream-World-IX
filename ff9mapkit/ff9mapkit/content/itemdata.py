"""``[[weapon]]`` / ``[[armor]]`` / ``[[item]]`` -- tune EXISTING item stats via partial CSV deltas (no DLL).

The engine MERGES ``Data/Items/{Weapons,Armors,Items}.csv`` by id low->high, **whole-row-wins**
(``AssetManager.EnumerateCsvFromLowToHigh``), so a mod ships a PARTIAL delta = the base file's header block
(verbatim, so ``CsvReader`` parses the same columns + ``#!`` options) + only the patched rows, each COMPLETE.

The base rows are read LIVE from the user's install (the same provenance-clean pattern as :mod:`ff9mapkit.itemstats`)
-- so the kit commits NO game data; the delta is GENERATED at build time into the mod folder. Item-data patches
therefore need a reachable install (they degrade with a clear error otherwise).

* ``[[weapon]]`` patches the item's ItemAttack (``Weapons.csv``: ``Power`` / ``Elements`` + ``category`` /
  ``status_index`` / ``rate`` -- the weapon's class, the ``StatusSets.csv`` row it inflicts on hit, and that
  status's percent chance), located via the item's ``WeaponId`` in ``Items.csv``.
* ``[[armor]]`` patches its ItemDefence (``Armors.csv``: ``P.Def`` / ``P.Eva`` / ``M.Def`` / ``M.Eva``) via ``ArmorId``.
* ``[[item]]`` patches its ItemInfo (``Items.csv``: ``Price`` / ``SellingPrice`` + ``equippable_by`` -- the list of
  characters who can equip it, which REWRITES the item's 12 equip-by-character bits) by item id directly.

    [[weapon]]
    name = "Mage Masher"
    power = 30
    elements = ["Fire"]
    category = ["short-range", "throw"]   # weapon class (here: throwable)
    status_index = 9                      # a StatusSets.csv row -> the status it can inflict on hit
    rate = 30                             # 30% chance to inflict that status

    [[armor]]
    name = "Bronze Armor"
    p_def = 20

    [[item]]
    name = "Excalibur"
    price = 5000
    equippable_by = ["Vivi", "Garnet"]   # exactly these characters can equip it (replaces the current set)

* ``[[equip_bonus]]`` patches the item's ItemStats (``Stats.csv``: the equip stat bonuses ``speed`` / ``strength`` /
  ``magic`` / ``spirit`` -- the input the engine's level-up accumulator reads, ``ff9play.cs:302-305`` -- plus the
  elemental-affinity bitmasks ``attack_element`` / ``guard_element`` / ``absorb_element`` / ``half_element`` /
  ``weak_element``), located via the item's ``BonusId`` in ``Items.csv``. ★ ``BonusId`` is SHARED: ~100 items point
  at the all-zero ``Empty`` row 0, so a block on such an item can't edit row 0 in place (it would buff every other
  no-bonus item) -- it MINTS a fresh ``Stats.csv`` row and repoints the item's ``BonusId`` in an ``Items.csv`` delta,
  isolating the edit. An item whose ``BonusId`` is dedicated (used by it alone) is edited in place.

    [[equip_bonus]]
    name = "Bone Wrist"
    strength = 3
    weak_element = ["Fire"]
"""
from __future__ import annotations

from .. import abilities as _abilities
from .. import csvlegend as _legend
from .. import items as _items
from .. import itemstats as _itemstats

POWER_CAP = 255           # weapon Power / armor defence are small byte-range values in practice
PRICE_CAP = 9_999_999     # gil cap; a price above it is pointless (you can't hold that much gil)
RATE_CAP = 100            # a weapon's status-infliction Rate is a 0-100 percent chance (the engine clamps all
                          # accuracy to 100 -- BattleCalculator.cs; physical hit is fixed 100, so Rate ONLY gates
                          # the on-hit status, applied from add_status[StatusIndex] -- SBattleCalculator.cs:188).
STATUS_INDEX_CAP = 65535  # StatusIndex references a StatusSets.csv row; the REAL membership check is install-gated
                          # in build.validate (an over-range id is a KeyNotFound crash, like the Phase-4 trap).
EFFECT_POWER_CAP = 9999   # a use-effect's Power = the heal/damage magnitude (the in-game HP cap)
_ELEM_BY_NAME = {name.lower(): bit for bit, name in _itemstats.ELEMENTS}   # "fire" -> 1, ...
_STATUS_BY_NAME = {name.lower(): bit for bit, name in _itemstats.STATUSES}  # "poison" -> 1<<16, ...
# [[item_effect]] -> the ItemEffect (ItemEffects.csv) row of a USABLE item (located via its EffectId). The gameplay
# knobs the kit tunes (ScriptId/AnimationId/Targets stay -- they ARE the effect's behavior/VFX): power = heal/damage
# magnitude; rate = status chance; element; status (the BattleStatus mask inflicted OR cured -- the DIRECTION is the
# effect's ScriptId, which we don't touch); for_dead = usable on a KO'd target (Phoenix-Down style).
_EFFECT_INT_COLS = {"power": "Power", "rate": "Rate"}
EFFECT_KEYS = ("power", "rate", "element", "status", "for_dead")


def _norm(s) -> str:
    """Loose name key: lowercased, alphanumerics only -- so "short-range" / "ShortRange" / "short range" match."""
    return "".join(ch for ch in str(s).strip().lower() if ch.isalnum())


# WeaponCategory bits (Memoria.Data.WeaponCategory) by friendly name (+ the engine enum name "OfsDim" for bit 8).
_CATEGORY_BY_NAME = {_norm(name): bit for bit, name in _itemstats.WEAPON_CATEGORY}
_CATEGORY_BY_NAME["ofsdim"] = 8
_CHAR_BY_NAME = {c.lower(): c for c in _itemstats.CHARS}   # equip-by-character names -> canonical CHARS

# Which Items.csv FK column + which target CSV a block patches, and the editable {toml key: CSV column} maps.
_WEAPON_COLS = {"power": "Power", "elements": "Elements",
                "category": "Category", "status_index": "StatusIndex", "rate": "Rate",
                "model": "Model"}   # the GEO_WEP name the engine loads (btl_eqp); a table form MINTS one
_ARMOR_COLS = {"p_def": "P.Def", "p_eva": "P.Eva", "m_def": "M.Def", "m_eva": "M.Eva"}
_ITEM_COLS = {"price": "Price", "sell": "SellingPrice"}    # equippable_by is handled separately (12-column rewrite)

STAT_CAP = 255            # equip stat bonuses (dex/str/mgc/wpr) are Byte columns in Stats.csv (ItemStats.cs)
# [[equip_bonus]] -> the ItemStats (Stats.csv) row of an EQUIPPABLE item: the 4 growth-stat bonuses (the input
# the 32-level level-up accumulator reads, ff9play.cs:302-305) + the 5 elemental-affinity bitmask columns. Keys
# map to the Stats.csv legend (★ Dexterity = FF9 "Speed", Will = FF9 "Spirit").
_EQUIP_BONUS_STATS = {"speed": "Dexterity", "strength": "Strength", "magic": "Magic", "spirit": "Will"}
# Keys 1:1 with the Stats.csv column names (so the emitted delta matches the file the user can inspect). Engine
# meaning (ItemStats.cs raw[6..10] -> p_up_attr/def_attr): attack_element = STRENGTHENS attacks/magic of that
# element (a damage boost while worn), NOT "adds the element on hit"; guard_element = NULLIFY (immune); the other
# three = absorb (heal from) / take half / take extra damage. All are Byte element bitmasks.
_EQUIP_BONUS_ELEMS = {"attack_element": "AttackElement", "guard_element": "GuardElement",
                      "absorb_element": "AbsorbElement", "half_element": "HalfElement",
                      "weak_element": "WeakElement"}
EQUIP_BONUS_KEYS = (*_EQUIP_BONUS_STATS, *_EQUIP_BONUS_ELEMS)


def encode_elements(names) -> int:
    """A list of element names (or a 0-255 bitmask int) -> the element bitmask. Raises ValueError on an unknown
    name, an out-of-range / wrong-typed value. ★ Range-checked: the Elements column is a Byte (element bits sum to
    255), so a bare int MUST be 0..255 -- else the engine's ``Byte.Parse`` OverflowExceptions and HARD-QUITS at
    weapon load. Every bad input raises ValueError so the single ``except ValueError`` in build/validate suffices."""
    if isinstance(names, bool):                           # bool is an int subclass -- reject before the int path
        raise ValueError("elements must be a list of element names or a 0-255 bitmask, not a bool")
    if isinstance(names, int):
        if not 0 <= names <= 255:
            raise ValueError(f"element bitmask {names} out of range 0..255")
        return names
    if names is None:
        return 0
    if not isinstance(names, (list, tuple)):
        raise ValueError(f"elements must be a list of element names (or a 0-255 bitmask), got {names!r}")
    mask = 0
    for n in names:
        bit = _ELEM_BY_NAME.get(str(n).strip().lower())
        if bit is None:
            raise ValueError(f"unknown element {n!r} (one of {', '.join(nm for _, nm in _itemstats.ELEMENTS)})")
        mask |= bit
    return mask


def encode_category(names) -> int:
    """A list of weapon-category names (``short-range`` / ``long-range`` / ``throw`` / ``offset``) OR a 0-255
    bitmask int -> the WeaponCategory byte. Raises ValueError on an unknown name / out-of-range value -- the
    Category column is a ``CsvParser.Byte`` so a >255 int would OverflowException + HARD-QUIT at weapon load
    (the same trap as ``elements``). ``throw`` makes the weapon eligible for Amarant's Throw command."""
    if isinstance(names, bool):
        raise ValueError("category must be a list of category names or a 0-255 bitmask, not a bool")
    if isinstance(names, int):
        if not 0 <= names <= 255:
            raise ValueError(f"category bitmask {names} out of range 0..255")
        return names
    if names is None:
        return 0
    if not isinstance(names, (list, tuple)):
        raise ValueError(f"category must be a list of category names (or a 0-255 bitmask), got {names!r}")
    mask = 0
    for n in names:
        bit = _CATEGORY_BY_NAME.get(_norm(n))
        if bit is None:
            raise ValueError(f"unknown weapon category {n!r} "
                             f"(one of {', '.join(nm for _, nm in _itemstats.WEAPON_CATEGORY)})")
        mask |= bit
    return mask


def encode_characters(names) -> list:
    """A list of party-character names -> the canonical :data:`itemstats.CHARS` subset (de-duped, validated).
    Raises ValueError on a non-list or an unknown name. ``[[item]] equippable_by`` uses this to REWRITE the 12
    equip-by-character bits of an item (the listed characters can equip it; everyone else cannot)."""
    if not isinstance(names, (list, tuple)):
        raise ValueError(f"equippable_by must be a list of character names (any of {', '.join(_itemstats.CHARS)})")
    out: list = []
    for n in names:
        c = _CHAR_BY_NAME.get(str(n).strip().lower())
        if c is None:
            raise ValueError(f"unknown character {n!r} (one of {', '.join(_itemstats.CHARS)})")
        if c not in out:
            out.append(c)
    return out


# bit index -> status name, the label an item-effect status LIST cell prints (the engine reads the index)
_STATUS_LABELS = [nm for _bm, nm in sorted(_itemstats.STATUSES)]


def encode_statuses(names) -> int:
    """A list of status names (Poison/Silence/Death/...) OR a non-negative int -> the ``BattleStatus`` mask
    (``UInt64``). Raises ValueError on an unknown name / negative / wrong type. Whether a use-effect INFLICTS or
    CURES the masked statuses is the effect's ``ScriptId`` (which the kit doesn't touch), so this only sets WHICH
    statuses the effect concerns."""
    if isinstance(names, bool):
        raise ValueError("status must be a list of status names or a non-negative bitmask, not a bool")
    if isinstance(names, int):
        if not 0 <= names < 2 ** 64:                      # Status is a UInt64 -> a >2^64-1 mask OverflowExceptions
            raise ValueError(f"status bitmask {names} out of range 0..2**64-1 (a UInt64)")   # + HARD-QUITs at load
        return names
    if names is None:
        return 0
    if not isinstance(names, (list, tuple)):
        raise ValueError(f"status must be a list of status names (or a bitmask int), got {names!r}")
    mask = 0
    for n in names:
        bit = _STATUS_BY_NAME.get(str(n).strip().lower())
        if bit is None:
            raise ValueError(f"unknown status {n!r} (one of {', '.join(nm for _, nm in _itemstats.STATUSES)})")
        mask |= bit
    return mask


def _clamp_int(value, lo, hi, what) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{what} must be an int (got {value!r})")
    return max(lo, min(hi, value))


# --- raw CSV read (preserve the header block verbatim; rows keyed by the Id column) ----------------

def read_base_csv(text: str, table: str = ""):
    """Parse a Memoria item CSV TEXT into ``(header_text, cols, id_col, rows_by_id)``. ``header_text`` is every
    leading line up to the first data row, verbatim (the ``#!`` options + ``#``-legend + separators -- so a
    re-emit parses identically). ``cols`` = column-name -> index (from the legend). ``rows_by_id`` = {id:
    raw_row_string}. The first data row is the first line whose first non-space char is NOT ``#`` (a Stats.csv
    ``Comment`` cell may itself contain ``#``, so only a LEADING ``#`` marks a comment)."""
    header, cols, id_col, rows = [], None, None, {}
    in_data = False
    lines = text.splitlines()
    # ``table`` (the file's own name) lets csvlegend map a Memoria v2026.11.09+ legend onto the names this module
    # keys on, and ``cols.options`` tells an emitter how THIS file writes an element / status cell.
    opts = _legend.options_of(l for l in lines if l.strip().startswith("#!"))
    for line in lines:
        s = line.strip()
        if not in_data and (not s or s.startswith("#")):
            header.append(line)
            if cols is None and s.startswith("#") and not s.startswith("#!"):
                fields = _legend.fields(table, s, opts)
                if "Id" in fields and len(fields) > 1:
                    cols = _legend.Cols({n: i for i, n in enumerate(fields)}, opts)
                    id_col = cols["Id"]
            continue
        in_data = True
        if id_col is None:
            continue
        parts = line.split(";")
        try:
            iid = int(parts[id_col].strip())
        except (ValueError, IndexError):
            continue
        rows[iid] = line
    return "\n".join(header), (cols if cols is not None else _legend.Cols((), opts)), id_col, rows


def join_tables(under: bytes, over: bytes, table: str) -> "tuple[bytes, list] | None":
    """Two copies of a table in one file, for a mod folder, which can only hold one: the rows of both, and ``over``'s
    where they have the same id. Returns ``(the file, the ids whose rows differ)``. None when the two can't be joined:
    the game reads that table as a whole (no ``Id`` column, or a list of what somebody learns, in its order), or they
    are not laid out alike."""
    def read(data):
        text = data.removeprefix(b"\xef\xbb\xbf").decode(CSV_ENCODING, "surrogateescape")     # any byte comes back as it was
        lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
        return *read_base_csv(text, table), len(lines)

    (_h, cols, _id, rows, n), (header, cols2, id_col, rows2, n2) = read(under), read(over)
    if (id_col is None or set(cols) == {"Id", "AP"} or (cols, cols.options) != (cols2, cols2.options)
            or (len(rows), len(rows2)) != (n, n2)):              # a row that has no number for its id would be lost
        return None
    both = {**rows, **rows2}
    text = "\n".join([header, *(both[i] for i in sorted(both))]) + "\n"
    return text.encode(CSV_ENCODING, "surrogateescape"), sorted(i for i in rows if i in rows2 and rows[i] != rows2[i])


def _set_col(row: str, idx: int, value) -> str:
    """Replace column ``idx`` of a ``;``-joined row with ``value`` (other cells -- incl. a trailing ``# name``
    comment -- preserved verbatim)."""
    parts = row.split(";")
    if idx >= len(parts):
        raise ValueError(f"row has {len(parts)} columns; cannot set column {idx}")
    parts[idx] = str(value)
    return ";".join(parts)


def _fk_of(items_rows, items_cols, item_id: int, fk_col: str, kind: str) -> int:
    """The ``WeaponId`` / ``ArmorId`` of an item (from its ``Items.csv`` row). Raises if the item is missing or
    not of that kind (FK < 0)."""
    row = items_rows.get(item_id)
    if row is None:
        raise ValueError(f"item id {item_id} has no Items.csv row")
    parts = row.split(";")
    idx = items_cols.get(fk_col)
    try:
        fk = int(parts[idx].strip())
    except (TypeError, ValueError, IndexError):
        fk = -1
    if fk < 0:
        raise ValueError(f"{_items.name_of(item_id) or item_id} is not a {kind} (no {fk_col})")
    return fk


def _edits_for(block, col_map, cols) -> dict:
    """{CSV column index: new cell value} for a patch block, applying only the keys the block sets + clamps."""
    edits = {}
    for key, csv_col in col_map.items():
        if key not in block:
            continue
        idx = cols.get(csv_col)
        if idx is None:
            raise ValueError(f"this install's CSV has no {csv_col!r} column")
        v = block[key]
        if key == "elements":
            edits[idx] = _legend.encode_elements(encode_elements(v), cols)   # a mask, or an index list (csvlegend)
        elif key == "category":
            edits[idx] = encode_category(v)
        elif key in ("price", "sell"):
            edits[idx] = _clamp_int(v, 0, PRICE_CAP, key)
        elif key == "status_index":
            edits[idx] = _clamp_int(v, 0, STATUS_INDEX_CAP, key)
        elif key == "rate":
            edits[idx] = _clamp_int(v, 0, RATE_CAP, key)
        elif key == "model":
            # by the time the delta builds, a table form was minted + normalized to its GEO name
            # (resolve_weapon_models); the Model column is a String the engine resolves via GetGEOID
            edits[idx] = str(v)
        else:
            edits[idx] = _clamp_int(v, 0, POWER_CAP, key)
    return edits


def _equip_mask_edits(names, cols) -> dict:
    """{Items.csv character-column index: 0/1} that REWRITES an item's 12 equip-by-character bits to exactly
    ``names`` (each listed character -> 1, every other -> 0). Raises if the install's Items.csv lacks a column."""
    wanted = set(encode_characters(names))
    edits = {}
    for ch in _itemstats.CHARS:
        idx = cols.get(ch)
        if idx is None:
            raise ValueError(f"this install's Items.csv has no {ch!r} equip column")
        edits[idx] = 1 if ch in wanted else 0
    return edits


def ability_tokens(entries) -> str:
    """A list of ability NAMES / ``AA:X`` / ``SA:X`` tokens / numeric ids -> the ``Items.csv`` ``AbilityIds`` cell
    text (``"AA:104, SA:19"``, or ``"0"`` for none -- the engine's no-abilities sentinel). Each entry is resolved
    to its canonical token via :func:`abilities.resolve` + :func:`abilities.decode_token` (a NAME matched against
    the live pools, a token/id decoded mod-agnostically); duplicates collapse, first-seen order kept. The cell is a
    COMMA list inside one semicolon-cell, so the commas don't clash with the CSV's ``;`` delimiter -- the engine
    reads it via ``CsvParser.AnyAbilityArray``. Raises ValueError on an unknown name / malformed token."""
    if not isinstance(entries, (list, tuple)):
        raise ValueError("teaches must be a list of ability names or AA:X / SA:X tokens")
    seen, toks = set(), []
    for e in entries:
        tok = _abilities.decode_token(_abilities.resolve(None, e))   # name (global pool) / token / id -> token
        if tok not in seen:
            seen.add(tok)
            toks.append(tok)
    return ", ".join(toks) if toks else "0"


def resolve_weapon_models(weapons, weapons_text: str, items_text: str, layout, *, game=None):
    """Normalize every ``[[weapon]]`` block's ``model`` knob BEFORE the delta builds. Returns
    ``(weapons', directives, warnings, pending_writes)`` -- blocks come back with ``model`` as a plain
    GEO name string. ``pending_writes`` is a list of ``(path, payload)`` pairs (payload = FBX text or a
    PIL Image) for a mint's FBX/PNG files -- NOT yet written to disk; the caller flushes them (see
    :func:`flush_weapon_mints`) only once the rest of the item-data plan has validated, so a later
    block's failure can't leave an earlier mint's files orphaned and unregistered.

    * a STRING = point the item at a stock ``GEO_WEP_*`` (validated against the GEO table; an unknown
      ``GEO_WEP_``-shaped token passes with a warning -- it may be a mint registered elsewhere).
    * a TABLE ``{ id = 6500, hue/tint/textures = ..., from = ..., name = ... }`` = MINT a recolored
      variant: read the source weapon model (an explicit ``from``, else the item's CURRENT ``Model``
      column), recolor its textures (:func:`ff9mapkit.models.reskin.recolor_image`; ``textures`` =
      per-stem hand-painted overrides), emit the loose FBX + PNGs at the weapon override path
      (``BattleMap/BattleModel/6/<id>/`` -- weapons are type 6), and register it via a
      ``3DModel <id> <name>`` directive (returned; rides the build's mint_lines). The engine then
      resolves the CSV ``Model`` name through ``GetGEOID`` exactly like a stock weapon
      (``btl_eqp.InitWeapon``; the loose FBX wins the disc probe). RELAUNCH to register the id.
    """
    specs = [(i, b) for i, b in enumerate(weapons) if isinstance(b, dict) and b.get("model") is not None]
    if not specs:
        return weapons, [], [], []
    from .. import catalog as _catalog
    from ..models import mint as mmint
    out = list(weapons)
    directives, warnings = [], []
    wrow_cache = None

    # pass 1 -- PURE validation of every spec (band / ops / duplicate ids / string forms) BEFORE any
    # install read or file write: a bad later block must not leave earlier mints half-emitted
    mints = []
    seen_ids: set = set()
    for i, b in specs:
        m = b["model"]
        if isinstance(m, str):
            known = _catalog.model(m)
            if known is not None and known.group != "WEP":
                raise ValueError(f"[[weapon]] {b.get('name')!r}: model {m!r} is a {known.group} model -- "
                                 f"a weapon needs a GEO_WEP_* (battle weapons are static type-6 meshes)")
            if known is None:
                if not str(m).upper().startswith("GEO_WEP_"):
                    raise ValueError(f"[[weapon]] {b.get('name')!r}: unknown weapon model {m!r} "
                                     f"(a stock GEO_WEP_* name, or a table to mint one)")
                warnings.append(f"[[weapon]] {b.get('name')!r}: model {m!r} is not a stock weapon -- "
                                f"assuming a minted name registered elsewhere (3DModel line)")
            continue                                   # a plain string passes through to the column set
        if not isinstance(m, dict):
            raise ValueError(f"[[weapon]] {b.get('name')!r}: model must be a GEO_WEP name or a mint table "
                             f"{{ id = ..., hue/tint/textures = ... }}, got {type(m).__name__}")
        sid = m.get("id")
        if (not isinstance(sid, int) or isinstance(sid, bool)
                or not mmint.MINT_BAND_START <= sid <= mmint.MINT_BAND_END):        # the ONE band owner
            raise ValueError(f"[[weapon]] {b.get('name')!r}: model.id must be an int in the mint band "
                             f"{mmint.MINT_BAND_START}..{mmint.MINT_BAND_END}, got {sid!r}")
        if sid in seen_ids:
            raise ValueError(f"[[weapon]] model id {sid} used twice -- each mint needs its own id")
        seen_ids.add(sid)
        if m.get("hue") is None and m.get("tint") is None and not m.get("textures"):
            raise ValueError(f"[[weapon]] {b.get('name')!r}: model id={sid} does nothing -- give at least "
                             f"one of hue / tint / textures")
        mints.append((i, b))

    # pass 2 -- the mints (install reads + in-memory render; the actual FBX/PNG file WRITES are deferred
    # to `pending` and only flushed by the caller once the whole item-data plan validates -- see the
    # docstring/`flush_weapon_mints`)
    pending: list = []
    for i, b in mints:
        m = b["model"]
        sid, hue, tint, textures = m["id"], m.get("hue"), m.get("tint"), m.get("textures") or {}
        src = m.get("from")
        if src is None:                                # default: the item's CURRENT Model column
            if wrow_cache is None:
                _h, wcols, _wid, wrows = read_base_csv(weapons_text, "Weapons.csv")
                _ih, icols, _iid, irows = read_base_csv(items_text, "Items.csv")
                wrow_cache = (wcols, wrows, icols, irows)
            wcols, wrows, icols, irows = wrow_cache
            iid = _items.resolve(b["name"])
            wid = _fk_of(irows, icols, iid, "WeaponId", "weapon")
            row = wrows.get(wid)
            if row is None:
                raise ValueError(f"no Weapons.csv row for WeaponId {wid} ({b['name']})")
            src = row.split(";")[wcols["Model"]].strip()

        from ..models import extract as mextract
        from ..models import fbx_skin as mfbx
        from ..models import reskin as mreskin
        from PIL import Image
        model = mextract.read_model(src, game=game)    # a weapon reads via the static 1-bone-rig path
        name = m.get("name") or mmint.derive_mint_name(model["geo"], sid)
        mmint.validate_mint_name(name)
        mextract.merge_nested_child_meshes(model, warn=warnings.append)
        text, _meta = mfbx.emit_skinned_fbx(model)
        dest = layout.model_dir(6, sid)                # -> BattleMap/BattleModel/6/<id>/
        pending.append((dest / f"{sid}.fbx", text))
        for stem, img in model["textures"].items():
            if stem in textures:
                out_img = Image.open(textures[stem]).convert("RGBA")
            elif hue is not None or tint is not None:
                out_img = mreskin.recolor_image(img, hue=hue, tint=tint)
            else:
                out_img = img
            pending.append((dest / f"{stem}.png", out_img))
        directives.append(f"3DModel {sid} {name}")
        out[i] = dict(b, model=name)                   # normalize -> the string path sets the column
        warnings.append(f"[[weapon]] {b.get('name')!r}: minted weapon model {sid} ({name}) from {src} -- "
                        f"RELAUNCH to register the id (weapons load on battle entry)")
    return out, directives, warnings, pending


def flush_weapon_mints(pending) -> None:
    """Write every ``resolve_weapon_models`` mint's FBX/PNG ``pending`` write to disk. Call this LAST --
    after the rest of the item-data plan (armor/item/stats/item_effect deltas) has built without raising --
    so a bad later block can't leave an earlier mint's files on disk, unregistered."""
    made: set = set()
    for path, payload in pending:
        if path.parent not in made:
            path.parent.mkdir(parents=True, exist_ok=True)
            made.add(path.parent)
        if isinstance(payload, str):
            path.write_text(payload, encoding="ascii", newline="\n")
        else:
            payload.save(str(path))


# --- delta builders (text) ------------------------------------------------------------------------

def _emit(header: str, rows_by_id: dict, banner: str) -> str:
    body = "\n".join(rows_by_id[k] for k in sorted(rows_by_id))
    return f"{banner}\n{header}\n{body}\n"


def build_weapons_delta(items_text: str, weapons_text: str, weapons) -> "str | None":
    """A partial ``Weapons.csv`` text from ``[[weapon]]`` blocks (or ``None`` if none patch). Each block:
    ``name`` (item name/id) + any of ``power`` / ``elements``."""
    icols_t = read_base_csv(items_text, "Items.csv")
    wheader, wcols, _wid, wrows = read_base_csv(weapons_text, "Weapons.csv")
    _iheader, icols, _iid, irows = icols_t
    patched: dict = {}
    for b in weapons:
        iid = _items.resolve(b["name"])
        wid = _fk_of(irows, icols, iid, "WeaponId", "weapon")
        base = patched.get(wid, wrows.get(wid))
        if base is None:
            raise ValueError(f"no Weapons.csv row for WeaponId {wid} ({b['name']})")
        for idx, val in _edits_for(b, _WEAPON_COLS, wcols).items():
            base = _set_col(base, idx, val)
        patched[wid] = base
    if not patched:
        return None
    return _emit(wheader, patched, "# ff9mapkit [[weapon]] -- Weapons.csv delta (merged by id, whole-row, over the base)")


def build_armors_delta(items_text: str, armors_text: str, armors) -> "str | None":
    iheader_t = read_base_csv(items_text, "Items.csv")
    aheader, acols, _aid, arows = read_base_csv(armors_text, "Armors.csv")
    _ih, icols, _iid, irows = iheader_t
    patched: dict = {}
    for b in armors:
        iid = _items.resolve(b["name"])
        aid = _fk_of(irows, icols, iid, "ArmorId", "armor")
        base = patched.get(aid, arows.get(aid))
        if base is None:
            raise ValueError(f"no Armors.csv row for ArmorId {aid} ({b['name']})")
        for idx, val in _edits_for(b, _ARMOR_COLS, acols).items():
            base = _set_col(base, idx, val)
        patched[aid] = base
    if not patched:
        return None
    return _emit(aheader, patched, "# ff9mapkit [[armor]] -- Armors.csv delta (merged by id, whole-row, over the base)")


def build_items_delta(items_text: str, items, *, bonusid_repoints=None) -> "str | None":
    """A partial ``Items.csv`` text from ``[[item]]`` blocks (keyed by item id directly). Each block: ``name`` +
    any of ``price`` / ``sell`` / ``equippable_by`` (REWRITES the 12 equip-by-character bits) / ``teaches``
    (REWRITES the ``AbilityIds`` cell -- the abilities the gear teaches). ``bonusid_repoints`` ({item_id: new
    BonusId}) additionally repoints those items' ``BonusId`` column (from :func:`build_equip_bonus_delta`'s mint
    path) -- ALL channels compose on one row (the engine merges whole-row, so price + equippable_by + teaches +
    a repointed BonusId must ship together in the same Items.csv row)."""
    header, cols, _idcol, rows = read_base_csv(items_text, "Items.csv")
    patched: dict = {}
    for b in items:
        iid = _items.resolve(b["name"])
        base = patched.get(iid, rows.get(iid))
        if base is None:
            raise ValueError(f"no Items.csv row for item id {iid} ({b['name']})")
        for idx, val in _edits_for(b, _ITEM_COLS, cols).items():
            base = _set_col(base, idx, val)
        if "equippable_by" in b:
            for idx, val in _equip_mask_edits(b["equippable_by"], cols).items():
                base = _set_col(base, idx, val)
        if "teaches" in b:                                # REWRITE the AbilityIds cell (the abilities gear teaches)
            aidx = cols.get("AbilityIds")
            if aidx is None:
                raise ValueError("this install's Items.csv has no AbilityIds column (can't set taught abilities)")
            base = _set_col(base, aidx, ability_tokens(b["teaches"]))
        patched[iid] = base
    if bonusid_repoints:
        bcol = cols.get("BonusId")
        if bcol is None:
            raise ValueError("this install's Items.csv has no BonusId column (can't repoint an equip bonus)")
        for item_id, new_bonus in bonusid_repoints.items():
            base = patched.get(item_id, rows.get(item_id))
            if base is None:
                raise ValueError(f"no Items.csv row for item id {item_id} (equip-bonus repoint)")
            patched[item_id] = _set_col(base, bcol, new_bonus)
    if not patched:
        return None
    return _emit(header, patched, "# ff9mapkit [[item]] -- Items.csv delta (merged by id, whole-row, over the base)")


# --- equip stat bonuses (Stats.csv / ItemStats) ---------------------------------------------------

def _edits_for_bonus(block, scols) -> dict:
    """{Stats.csv column index: new cell value} for an ``[[equip_bonus]]`` block (stat ints clamped 0-255;
    element keys via :func:`encode_elements`)."""
    edits = {}
    for key, csv_col in _EQUIP_BONUS_STATS.items():
        if key in block:
            idx = scols.get(csv_col)
            if idx is None:
                raise ValueError(f"this install's Stats.csv has no {csv_col!r} column")
            edits[idx] = _clamp_int(block[key], 0, STAT_CAP, key)
    for key, csv_col in _EQUIP_BONUS_ELEMS.items():
        if key in block:
            idx = scols.get(csv_col)
            if idx is None:
                raise ValueError(f"this install's Stats.csv has no {csv_col!r} column")
            edits[idx] = _legend.encode_elements(encode_elements(block[key]), scols)
    return edits


def _mint_comment(new_id: int, name) -> str:
    """The Comment cell (col 0) of a kit-minted Stats.csv row. Sanitized: ``;`` would split into extra columns
    (shifting the Id); a leading ``#`` would make CsvReader SKIP the whole line. The "Bonus NNNN # " prefix means
    the cell never starts with ``#``, so the row always parses as data."""
    safe = str(name).replace(";", ",").replace("\n", " ").replace("\r", " ").strip()
    return f"Bonus {new_id:04d} # {safe} (ff9mapkit)"


def _synthetic_stat_row(width: int, new_id: int, name, id_col: int) -> str:
    """An all-zero Stats.csv row (for an item whose current BonusId is Empty/dangling -- nothing to seed from).
    ``width`` must hold every edited column (>= the real header width, so a >11-column modded Stats.csv is safe)."""
    parts = ["0"] * max(width, 11)
    parts[0] = _mint_comment(new_id, name)
    parts[id_col] = str(new_id)
    return ";".join(parts)


def build_equip_bonus_delta(items_text: str, stats_text: str, equip_bonuses):
    """A partial ``Stats.csv`` text from ``[[equip_bonus]]`` blocks + the ``{item_id: new BonusId}`` repoints its
    mint path needs in ``Items.csv``. Returns ``(stats_delta | None, repoints)``.

    Each block: ``name`` (equippable item) + any of ``speed`` / ``strength`` / ``magic`` / ``spirit`` +
    ``attack_element`` / ``guard_element`` / ``absorb_element`` / ``half_element`` / ``weak_element``. An item whose
    ``BonusId`` is DEDICATED (used by it alone, and not the shared Empty row 0) is edited in place; otherwise a fresh
    row is minted (seeded from the item's current bonus values so unchanged stats carry) and the item is repointed,
    so the edit can NEVER leak onto another item that shared the row."""
    _ih, icols, _iid_col, irows = read_base_csv(items_text, "Items.csv")
    sheader, scols, sid_col, srows = read_base_csv(stats_text, "Stats.csv")
    bcol = icols.get("BonusId")
    if bcol is None:
        raise ValueError("this install's Items.csv has no BonusId column (can't tune equip bonuses)")
    # How many items point at each BonusId -- only a row used by exactly ONE item (and not the shared row 0) is
    # safe to edit in place; everything else mints a fresh row.
    users: dict = {}
    for row in irows.values():
        parts = row.split(";")
        try:
            bid = int(parts[bcol].strip())
        except (ValueError, IndexError):
            continue
        users[bid] = users.get(bid, 0) + 1
    used_ids = {0} | set(srows) | set(users)              # include 0 so a mint NEVER lands on the Empty row
    mint_next = max(used_ids) + 1
    row_width = max((len(r.split(";")) for r in srows.values()), default=0)
    row_width = max(row_width, len(scols), 11)            # a synthetic seed must hold every edited column

    # Coalesce blocks per resolved item FIRST -- so two [[equip_bonus]] on the SAME item MERGE (later block wins
    # per column) on BOTH the in-place and the mint path. (Without this, two blocks on a shared-row item would each
    # mint a separate row, the last repoint would win, and the first block's edits would be silently lost + orphan a
    # half-minted row.) first-seen order keeps the minted ids deterministic.
    per_item: dict = {}
    order: list = []
    for b in equip_bonuses:
        iid = _items.resolve(b["name"])
        e = _edits_for_bonus(b, scols)
        if not e:
            continue
        if iid not in per_item:
            per_item[iid] = {"name": b["name"], "edits": {}}
            order.append(iid)
        per_item[iid]["edits"].update(e)

    patched: dict = {}
    repoints: dict = {}
    for iid in order:
        name = per_item[iid]["name"]
        edits = per_item[iid]["edits"]
        irow = irows.get(iid)
        if irow is None:
            raise ValueError(f"no Items.csv row for item id {iid} ({name})")
        try:
            cur = int(irow.split(";")[bcol].strip())
        except (ValueError, IndexError):
            cur = 0
        dedicated = cur != 0 and cur in srows and users.get(cur, 0) == 1
        if dedicated:
            base = srows[cur]                             # 1:1 by definition, so touched once
            for idx, val in edits.items():
                base = _set_col(base, idx, val)
            patched[cur] = base
        else:
            new_id = mint_next
            mint_next += 1
            seed = srows.get(cur)
            if seed is None:
                seed = _synthetic_stat_row(row_width, new_id, name, sid_col)
            else:
                seed = _set_col(seed, sid_col, new_id)
                seed = _set_col(seed, 0, _mint_comment(new_id, name))
            for idx, val in edits.items():
                seed = _set_col(seed, idx, val)
            patched[new_id] = seed
            repoints[iid] = new_id
    if not patched:
        return None, {}
    return (_emit(sheader, patched,
                  "# ff9mapkit [[equip_bonus]] -- Stats.csv delta (ItemStats, merged by id, whole-row, over the base)"),
            repoints)


# --- consumable use-effects (ItemEffects.csv / ItemEffect) ----------------------------------------

def _effect_edits(block, ecols) -> dict:
    """{ItemEffects.csv column index: new cell value} for an ``[[item_effect]]`` block. ``power``/``rate`` clamped
    ints; ``element`` via :func:`encode_elements` (a Byte); ``status`` via :func:`encode_statuses` (the BattleStatus
    mask); ``for_dead`` -> the ``Dead`` bit (0/1)."""
    edits = {}
    for key, csv_col in _EFFECT_INT_COLS.items():
        if key in block:
            idx = ecols.get(csv_col)
            if idx is None:
                raise ValueError(f"this install's ItemEffects.csv has no {csv_col!r} column")
            cap = EFFECT_POWER_CAP if key == "power" else RATE_CAP
            edits[idx] = _clamp_int(block[key], 0, cap, key)
    for key, csv_col, enc in (("element", "Element", encode_elements), ("status", "Status", encode_statuses)):
        if key in block:
            idx = ecols.get(csv_col)
            if idx is None:
                raise ValueError(f"this install's ItemEffects.csv has no {csv_col!r} column")
            mask = enc(block[key])
            edits[idx] = (_legend.encode_elements(mask, ecols) if key == "element"
                          else _legend.encode_statuses(mask, ecols, _STATUS_LABELS))
    if "for_dead" in block:
        idx = ecols.get("Dead")
        if idx is None:
            raise ValueError("this install's ItemEffects.csv has no 'Dead' column")
        edits[idx] = 1 if block["for_dead"] else 0
    return edits


def build_item_effects_delta(items_text: str, effects_text: str, item_effects) -> "str | None":
    """A partial ``ItemEffects.csv`` text from ``[[item_effect]]`` blocks (or ``None`` if none patch). Each block:
    ``name`` (a USABLE item) + any of ``power`` / ``rate`` / ``element`` / ``status`` / ``for_dead``. The item's
    ``EffectId`` (from ``Items.csv``) locates its ItemEffect row, which is edited IN PLACE -- ``EffectId`` is 1:1
    with a usable item (no shared ``Empty`` row, unlike ``BonusId``), so an in-place edit never leaks onto another
    item. Whole-row merge by id (``ff9item.LoadItemEffects``), so the delta carries the base header (incl.
    ``#! IncludeId``) verbatim + only the patched rows."""
    _ih, icols, _iid, irows = read_base_csv(items_text, "Items.csv")
    eheader, ecols, _eidc, erows = read_base_csv(effects_text, "ItemEffects.csv")
    ecol = icols.get("EffectId")
    if ecol is None:
        raise ValueError("this install's Items.csv has no EffectId column (can't tune use-effects)")
    patched: dict = {}
    for b in item_effects:
        iid = _items.resolve(b["name"])
        irow = irows.get(iid)
        if irow is None:
            raise ValueError(f"no Items.csv row for item id {iid} ({b['name']})")
        try:
            eid = int(irow.split(";")[ecol].strip())
        except (ValueError, IndexError):
            eid = -1
        if eid < 0:
            raise ValueError(f"{_items.name_of(iid) or iid} has no use-effect (EffectId < 0 -- not a usable item)")
        base = patched.get(eid, erows.get(eid))
        if base is None:
            raise ValueError(f"no ItemEffects.csv row for EffectId {eid} ({b['name']})")
        for idx, val in _effect_edits(b, ecols).items():
            base = _set_col(base, idx, val)
        patched[eid] = base
    if not patched:
        return None
    return _emit(eheader, patched,
                 "# ff9mapkit [[item_effect]] -- ItemEffects.csv delta (merged by id, whole-row, over the base)")


# --- write into the mod (reads the install's base CSVs) -------------------------------------------

def _base_dir(game=None):
    from ..config import find_game_path
    return find_game_path(game) / "StreamingAssets" / "Data" / "Items"


# The base CSVs are cp1252 (e.g. byte 0x92 = the apostrophe in "What's That!?"), NOT UTF-8 -- and a delta must
# round-trip those bytes so the engine (which reads them the same non-UTF-8 way) parses it identically. We
# decode/encode cp1252 and strip a leading UTF-8 BOM at the byte level (else it would corrupt the first header
# line). Edited cells are ASCII digits; unchanged cells (incl. comment names) keep their exact bytes.
CSV_ENCODING = "cp1252"


def _read_text(path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):                   # a UTF-8 BOM -> drop it (cp1252 would mangle it)
        raw = raw[3:]
    return raw.decode(CSV_ENCODING, errors="replace")


def write_item_data(layout, weapons=(), armors=(), items=(), equip_bonuses=(), item_effects=(), *, game=None) -> tuple:
    """Emit the ``[[weapon]]`` / ``[[armor]]`` / ``[[item]]`` / ``[[equip_bonus]]`` / ``[[item_effect]]`` deltas into
    ``layout``'s mod root. Reads the base rows from the install (raises a clear ValueError if it isn't reachable --
    the deltas need the base columns). An ``[[equip_bonus]]`` mint repoints an item's BonusId, so its Items.csv
    repoints merge into the same Items.csv delta as any ``[[item]]`` price edits. Returns
    ``(mint_directives, warnings)`` -- a ``[[weapon]] model`` mint's ``3DModel`` lines ride the build's
    mint_lines (deploy appends them + ships the staged BattleMap/BattleModel/ tree)."""
    if not (weapons or armors or items or equip_bonuses or item_effects):
        return [], []
    from ..config import ConfigError                       # a RuntimeError (no resolvable install), NOT OSError --
    try:                                                  # catch it too so build.py's `except ValueError` warns+skips
        d = _base_dir(game)
        items_text = _read_text(d / "Items.csv")
    except (OSError, ConfigError) as e:
        raise ValueError("item-data patches ([[weapon]]/[[armor]]/[[item]]/[[equip_bonus]]/[[item_effect]]) need "
                         f"your FF9 install to read the base Items.csv columns: {e}") from e
    repoints: dict = {}
    stats_delta = None
    if equip_bonuses:
        try:
            stats_text = _read_text(d / "Stats.csv")
        except OSError as e:
            raise ValueError("equip-bonus patches ([[equip_bonus]]) need your FF9 install to read the base "
                             f"Stats.csv columns -- couldn't read {d / 'Stats.csv'}: {e}") from e
        stats_delta, repoints = build_equip_bonus_delta(items_text, stats_text, equip_bonuses)
    plan = []
    directives: list = []
    wmodel_warns: list = []
    pending_mints: list = []
    if weapons:
        weapons_text = _read_text(d / "Weapons.csv")
        weapons, directives, wmodel_warns, pending_mints = resolve_weapon_models(
            weapons, weapons_text, items_text, layout, game=game)
        plan.append((layout.weapons_csv, build_weapons_delta(items_text, weapons_text, weapons)))
    if armors:
        plan.append((layout.armors_csv, build_armors_delta(items_text, _read_text(d / "Armors.csv"), armors)))
    if items or repoints:
        plan.append((layout.items_csv, build_items_delta(items_text, items, bonusid_repoints=repoints)))
    if stats_delta is not None:
        plan.append((layout.stats_csv, stats_delta))
    if item_effects:
        plan.append((layout.item_effects_csv,
                     build_item_effects_delta(items_text, _read_text(d / "ItemEffects.csv"), item_effects)))
    for path, text in plan:
        if text is None:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding=CSV_ENCODING, newline="\n")
    flush_weapon_mints(pending_mints)                   # every CSV delta validated -- now safe to mint to disk
    return directives, wmodel_warns
