"""The game's own list of mod folders (``[Mod]`` in ``Memoria.ini``): a deploy puts its folder in, its undo takes it out.

The game loads only the folders in ``FolderNames``, and asks the first one first. A deploy used to end with "now put this
folder into the list by hand", and whatever it had installed did not show until somebody did.

TWO LINES. ``FolderNames`` is what the game loads. ``Priorities`` is every installed mod, and the launcher makes the first
line out of the second each time it starts. So a folder is :data:`ON` (in ``FolderNames``), :data:`OFF` (only in
``Priorities``: somebody took its tick away) or :data:`NEW` (in neither), and the two are always written together
(:func:`ff9mapkit.coop.priorities_in_step`).

WHERE A FOLDER GOES. One that is on stays where it is: the order is the player's. One that was off comes back to its old
place. A new one goes to the top, so that the game shows what was just deployed. A journey wants all of its folders at the
``top``, in their order: the hub above its stories, and both above any other copy of their rooms.

THE LIST NEVER FAILS A DEPLOY, whose rooms are installed by then. A file that is not there, is not written as the launcher
writes it, or cannot be changed stays as it is: the deploy says why, and what to do by hand (:func:`by_hand`).

A change counts from the game's next start, because the game builds its list of folders only then.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import NamedTuple

from . import coop, fsutil
from . import deploystack as DS

ON, OFF, NEW = "on", "off", "new"

#: The environment variable with which a deploy says into which folder it deploys, for the undo of the same room's last
#: deploy that it runs first. Without it the folder left the list and came back at the top each time, and the place that
#: the player had given it was lost.
AGAIN = "FF9MAPKIT_DEPLOYS_INTO"

#: The name under which a generated undo has its :func:`record`.
NAME = "_MOD_LIST"

#: A line as the launcher writes it (a comma may be left over at the end). The game goes by the names in quotation marks
#: too, but it ends a line at a ``;``.
_PLAIN = re.compile(r'(\s*"[^"]*"\s*(,|$))*\s*')

#: What a mod folder can have in it without anything deployed there. (The game writes the file list, when it is told to.)
_EMPTY = re.compile(r"ModDescription\.xml|ModFileList\.txt|\.ff9build\.json|.*\.(lock|tmp)", re.IGNORECASE)


class ModList(NamedTuple):
    """Both lines. ``names`` = ``FolderNames``, the first one first. ``order`` = ``Priorities``, None when the file has no
    such line (the launcher then makes one out of the other)."""
    names: tuple = ()
    order: "tuple | None" = None

    def state(self, folder) -> str:
        if _at(self.names, folder) is not None:
            return ON
        return NEW if _at(self.order or (), folder) is None else OFF


class Change(NamedTuple):
    """What a deploy does to the list, or would do. Nothing at all when ``before`` and ``after`` are the same."""
    before: ModList
    after: ModList
    folders: tuple                       # the deploy's own, spelled as the list has them
    problem: str = ""                    # why the list stays as it is, and somebody has to do it by hand
    backup: "Path | None" = None

    @property
    def changes(self) -> bool:
        return self.before != self.after


class _File(NamedTuple):
    text: "str | None" = None            # with plain line ends
    mods: ModList = ModList()
    problem: str = ""
    newline: str = "\n"
    encoding: str = "utf-8"


def _at(names, folder) -> "int | None":
    """Where ``folder`` stands in ``names``. Windows does not tell upper from lower case in a folder's name."""
    low = str(folder).lower()
    return next((i for i, n in enumerate(names) if n.lower() == low), None)


def _mod(name) -> str:
    """The mod that an entry of ``FolderNames`` belongs to: ``Mod/Option`` is a folder in ``Mod``, switched on with it."""
    return name.split("/")[0].lower()


# --------------------------------------------------------------------------- the file
def _load(game) -> _File:
    """The list as the file has it, and why it must not be written, if so."""
    try:
        data = (Path(game) / "Memoria.ini").read_bytes()
    except FileNotFoundError:
        return _File(problem="there is no Memoria.ini in the game folder")
    except OSError as e:
        return _File(problem=f"Memoria.ini cannot be read ({e.strerror or e})")
    encoding = "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"
    newline = "\r\n" if b"\r\n" in data else "\n"
    text = re.sub("\r\n?", "\n", data.decode("utf-8-sig", errors="replace"))
    lines = [coop.read_mod_line(text, key) for key in ("FolderNames", "Priorities")]
    names, order = (None if line is None else tuple(coop._once(coop._mod_names(line))) for line in lines)
    twice = [k for k in coop.duplicate_ini_keys(text, "Mod") if k.lower() in ("foldernames", "priorities")]
    odd = [key for key, line in zip(("FolderNames", "Priorities"), lines)
           if line is not None and (";" in line or not _PLAIN.fullmatch(line))]
    if not re.search(r"^\s*\[mod\]", text, re.IGNORECASE | re.MULTILINE):
        names, problem = tuple(DS.parse_folder_names(text)), "Memoria.ini has no [Mod] section"
    elif twice:
        problem = f"Memoria.ini has the line {twice[0]} more than once (the game goes by the last one, so keep that)"
    elif odd:
        problem = f"the line {odd[0]} in Memoria.ini is not a plain list of names in quotation marks"
    else:
        problem = ""
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:                       # written back, every character it could not read would be lost
        problem = "Memoria.ini is not saved as UTF-8"
    return _File(text, ModList(names or (), order), problem, newline, encoding)


def _write(game, file: _File, mods: ModList) -> None:
    updates = {"FolderNames": coop.mod_line(mods.names)}
    if mods.order is not None:
        updates["Priorities"] = coop.mod_line(mods.order)
    fsutil.atomic_write_text(Path(game) / "Memoria.ini", coop.update_ini_section(file.text, "Mod", updates),
                             encoding=file.encoding, newline=file.newline)


# --------------------------------------------------------------------------- where the folders go
def _leads(names, folders) -> bool:
    mods = coop._once(n for n in names if "/" not in n)
    return [m.lower() for m in mods[:len(folders)]] == [f.lower() for f in folders]


def _at_next_start(mods: ModList) -> tuple:
    """``FolderNames`` as the launcher makes it when it starts: in the order of ``Priorities``, and behind that what
    ``Priorities`` does not have."""
    if mods.order is None:
        return mods.names
    return (*(p for p in mods.order if mods.state(p) == ON), *(n for n in mods.names if _at(mods.order, n) is None))


def _in_place(mods: ModList, folders, top: bool) -> bool:
    """Whether the game has all of ``folders`` where the deploy wants them, now and after the launcher's next start."""
    if top:
        return _leads(mods.names, folders) and _leads(_at_next_start(mods), folders)
    return all(mods.state(f) == ON and (mods.order is None or _at(mods.order, f) is not None) for f in folders)


def switched(mods: ModList, folders, *, top: bool = False) -> ModList:
    """``mods`` with all of ``folders`` on: see WHERE A FOLDER GOES in the module's text."""
    if _in_place(mods, folders, top):
        return mods
    names, moved = list(mods.names), list(folders)
    if top:
        ours = [f.lower() for f in folders]
        lead = [n for f in folders for n in ([m for m in names if _mod(m) == f.lower()] or [f])]
        names = [*lead, *(n for n in names if _mod(n) not in ours)]
    else:
        moved = [f for f in folders if mods.state(f) == NEW]
        for f in reversed(folders):
            state = mods.state(f)
            if state == NEW:
                names.insert(0, f)
            elif state == OFF:                       # before the next mod that is on, in the launcher's order
                on = [_mod(n) for n in names]
                behind = [_mod(p) for p in mods.order[_at(mods.order, f) + 1:] if _mod(p) in on]
                names.insert(on.index(behind[0]) if behind else len(names), f)
    order = None if mods.order is None else tuple(coop.priorities_in_step(mods.order, names, moved))
    return ModList(tuple(names), order)


def _spelled(game, folder, mods: ModList) -> str:
    """The folder's name as the list has it, or else as the disk has it: the launcher tells upper from lower case."""
    known = [*mods.names, *(mods.order or ())]
    try:
        known += [p.name for p in Path(game).iterdir()]
    except OSError:
        pass
    at = _at(known, folder)
    return str(folder) if at is None else known[at]


def _planned(game, file: _File, folders, top: bool, leave: bool) -> Change:
    ours = tuple(coop._once(_spelled(game, f, file.mods) for f in folders if f))
    if _in_place(file.mods, ours, top):              # nothing to do, however the file is written
        return Change(file.mods, file.mods, ours)
    problem = "you said --no-mod-list" if leave else file.problem
    for f in ours:
        if not problem and file.mods.state(f) == NEW and (f != f.strip(" .") or re.search(r'["/\\;\x00-\x1f]', f)):
            problem = f"{f!r} is no name that the game's mod list can have"
    return Change(file.mods, file.mods if problem else switched(file.mods, ours, top=top), ours, problem)


def plan(game, folders, *, top: bool = False, leave: bool = False) -> Change:
    """What :func:`switch_on` would do. Touches nothing. Its ``after`` is the list that the deploy's checks have to go by:
    a folder that comes into the list can hide another one's rooms, or be hidden."""
    return _planned(game, _load(game), folders, top, leave)


# --------------------------------------------------------------------------- doing it
def switch_on(game, folders, *, top: bool = False, leave: bool = False, backups_dir, stamp) -> Change:
    """Put ``folders`` into the list of the game in ``game``, and return what changed. The file is copied to
    ``backups_dir`` first, and written only when the list becomes another one. ``leave`` = the caller was told to keep out
    of the list (``--no-mod-list``)."""
    change = plan(game, folders, top=top, leave=leave)
    if change.problem or not change.changes:
        return change
    try:
        with fsutil.locked_sidecar(Path(game) / "Memoria.ini"):
            file = _load(game)                       # again: another deploy may have changed it while this one waited
            change = _planned(game, file, folders, top, leave)
            if change.problem or not change.changes:
                return change
            backup = fsutil.backup_copy(Path(game) / "Memoria.ini", backups_dir, f"Memoria.ini.preDEPLOY.{stamp}")
            _write(game, file, change.after)
            return change._replace(backup=backup)
    except (OSError, ValueError) as e:               # read-only, in use, no lock within the time
        return change._replace(after=change.before, problem=f"Memoria.ini could not be changed ({e})")


def add_flag(parser) -> None:
    """``--no-mod-list``, for every command that deploys."""
    parser.add_argument("--no-mod-list", action="store_true", dest="no_mod_list",
                        help="leave the game's mod list (Memoria.ini) alone. Without this, the deploy switches its mod "
                             "folder on there if it is off or not in the list yet, and its undo takes that back")


def launcher_open() -> bool:
    """Whether the launcher is running. It reads the list when it starts, and writes that same list back as soon as
    something is changed in it. False when nobody can tell."""
    if os.name != "nt":
        return False
    from . import hangdump
    try:
        return bool(hangdump.find_processes("FF9_Launcher.exe"))
    except Exception:                                # noqa: BLE001 -- it only decides about a warning
        return False


# --------------------------------------------------------------------------- taking it back
def _ids(root) -> list:
    return sorted(DS.dictionary_ids_at(root))


def nothing_in(root) -> bool:
    """Whether a mod folder has nothing in it that a deploy put there: only its description, and lists without a line."""
    for at, _dirs, files in os.walk(root):
        for name in files:
            p = Path(at) / name
            if _EMPTY.fullmatch(name):
                continue
            if p.parent != Path(root) or p.suffix.lower() != ".txt":
                return False
            if any(ln.strip() and not ln.lstrip().startswith(("#", "//"))
                   for ln in p.read_text(encoding="utf-8-sig", errors="replace").splitlines()):
                return False
    return True


def record(change: Change, game, *, shared: bool = False, fresh: bool = False) -> "dict | None":
    """What :func:`undo` needs to know, as plain data for a generated script; None when the list stayed as it was.
    ``shared`` = other deploys use the folder too, and the undo leaves in it what they put there. ``fresh`` = nothing was
    in it before this one (:func:`nothing_in`)."""
    if not change.changes:
        return None
    return {"before": tuple(change.before), "after": tuple(change.after),
            "was": {f: change.before.state(f) for f in change.folders},
            "shared": {f: {"ids": _ids(Path(game) / f), "fresh": fresh} for f in change.folders if shared}}


def _still_used(game, folder, rec) -> bool:
    """Whether a shared folder has something in it that this deploy did not find there. Its own part is gone by now, so it
    is another deploy's, and the folder has to stay in the list."""
    had, root = rec["shared"].get(folder), Path(game) / folder
    return had is not None and (not set(_ids(root)) <= set(had["ids"]) or had["fresh"] and not nothing_in(root))


def undo(game, rec, *, backups_dir=None, out=print) -> None:
    """Take back what a deploy did to the list, by its :func:`record`. The whole list as it was, when nobody has changed it
    since. Otherwise only the deploy's own folders go, and the rest of the list stays as it is now.

    Never raises: the undo of the rooms is done by then."""
    if not rec or os.environ.get(AGAIN, "").lower() in {f.lower() for f in rec["was"]}:
        return
    stay = [f for f in rec["was"] if _still_used(game, f, rec)]
    go = [f for f, was in rec["was"].items() if was != ON and f not in stay]
    try:
        with fsutil.locked_sidecar(Path(game) / "Memoria.ini"):
            file = _load(game)
            before, after = (ModList(tuple(names), None if order is None else tuple(order))
                             for names, order in (rec["before"], rec["after"]))
            now = file.mods
            if _same(now, after) and not stay:
                new = before
            else:
                gone = {f.lower() for f in go}
                fresh = {f.lower() for f in go if rec["was"][f] == NEW}
                new = ModList(tuple(n for n in now.names if _mod(n) not in gone),
                              None if now.order is None else tuple(p for p in now.order if p.lower() not in fresh))
            if file.problem and new != now:
                raise ValueError(file.problem)
            if new != now:
                if backups_dir is not None:
                    fsutil.backup_copy(Path(game) / "Memoria.ini", backups_dir, "Memoria.ini.preREVERT")
                _write(game, file, new)
    except (OSError, ValueError) as e:
        if go:
            out(f"  !! {_named(go)} {_are(go)} still in the game's mod list ({e}). Take "
                f"{'their ticks' if len(go) > 1 else 'its tick'} away in the launcher, under MODS > Installed Mods.")
        return
    if stay:
        out(f"  Memoria.ini: {_named(stay)} {'stay' if len(stay) > 1 else 'stays'} in the game's mod list, because there "
            f"is still something in {'them' if len(stay) > 1 else 'it'}.")
    elif new != now:
        out("  Memoria.ini: the game's mod list is as it was before the deploy." if new == before else
            f"  Memoria.ini: {_named(go)} {_are(go)} out of the game's mod list again.")
        if launcher_open():
            out(f"  !! {LAUNCHER_OPEN}")


def _same(a: ModList, b: ModList) -> bool:
    low = [[None if line is None else [n.lower() for n in line] for line in mods] for mods in (a, b)]
    return low[0] == low[1]


def undo_code(rec, game, backups_dir) -> str:
    """:func:`undo` as lines for a generated script, at column 0; ``""`` when there is nothing to take back. They import
    the kit that deployed, or the one beside the backups when that checkout is gone (as :mod:`ff9mapkit.reverttmpl`)."""
    if not rec:
        return ""
    kit = str(Path(__file__).resolve().parents[1])
    beside = str(Path(backups_dir).parent / "ff9mapkit")
    by_hand_ = f"take the tick of {', '.join(rec['was'])} away in the launcher, under MODS > Installed Mods"
    return f'''
# What the deploy changed in the game's list of mod folders. (Another deploy of the same room reads {NAME} here.)
{NAME} = {rec!r}
try:
    import sys as _sys, os as _os
    _sys.path.insert(0, {kit!r} if _os.path.isdir(_os.path.join({kit!r}, "ff9mapkit")) else {beside!r})
    from ff9mapkit import modlist as _modlist
    _modlist.undo({str(game)!r}, {NAME}, backups_dir={str(backups_dir)!r})
except Exception as _e:
    print("  !! The game's mod list was not changed back:", _e, "--", {by_hand_!r})
'''


def record_in(script, folder) -> "dict | None":
    """The :func:`record` in the generated undo of a deploy into ``folder``, read from its source. None when that deploy
    left the list as it was."""
    import ast
    try:
        tree = ast.parse(Path(script).read_text(encoding="utf-8"))
        rec = next((ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                    and isinstance(n.targets[0], ast.Name) and n.targets[0].id == NAME), None)
        return rec if rec and _at(rec["was"], folder) is not None else None
    except (OSError, SyntaxError, ValueError, KeyError, TypeError):
        return None


# --------------------------------------------------------------------------- what is said about it
RESTART = "The game reads this list only when it starts: restart it once."

LAUNCHER_OPEN = ("The Memoria launcher is open. Close it and start it again before you go on: it still has the list from "
                 "before, and writes that one back as soon as something is changed in it.")


def _named(names) -> str:
    return " and ".join(filter(None, (", ".join(names[:-1]), names[-1])))


def _are(names) -> str:
    return "are" if len(names) > 1 else "is"


def _place(mods: ModList, folder) -> str:
    mains = coop._once(n for n in mods.names if "/" not in n)
    at = _at(mains, folder)
    return "at the top of" if at == 0 else f"number {at + 1} of {len(mains)} in"


def _stood(change: Change, folder, past: bool) -> str:
    """How the folder stood in the list before: said in brackets behind the new place."""
    state = change.before.state(folder)
    if state == ON:
        mains = coop._once(n for n in change.before.names if "/" not in n)
        return f"it {'was' if past else 'is'} number {_at(mains, folder) + 1}"
    if state == OFF:
        return "it was switched off" if past else "it is switched off"
    return "it was not in it before" if past else "it is not in it yet"


def told(change: Change, *, done: bool = True) -> list:
    """What a deploy says about the list, a line each. ``done`` False = a dry run. Nothing about a list that it could not
    change: :func:`by_hand` is for the end of the deploy."""
    ours, one = change.folders, len(change.folders) == 1
    if change.problem or not ours:
        return [] if done or not ours else [
            f"The game's mod list will stay as it is, because {change.problem}. The deploy says at its end what to do by "
            f"hand."]
    if not change.changes:
        return [f"Memoria.ini is right as it is: {ours[0]} is {_place(change.after, ours[0])} the game's mod list." if one
                else f"Memoria.ini is right as it is: {_named(ours)} stand at the top of the game's mod list."]
    if change.before.names == change.after.names:    # only Priorities did not have it, or had it somewhere else
        them = "it" if one else "them"
        said = (f"Memoria.ini: {_named(ours)} {'keeps its' if one else 'keep their'} place in the game's mod list. " +
                (f"The line Priorities did not say the same, so the launcher would have moved {them} at its next start. "
                 f"Now it does." if done else
                 f"The line Priorities does not say the same, so the launcher would move {them} at its next start. The "
                 f"deploy puts that right."))
    elif one:
        said = (f"Memoria.ini: {ours[0]} {'is' if done else 'will be'} {_place(change.after, ours[0])} the game's mod list"
                f"{' now' if done else ''} ({_stood(change, ours[0], done)}).")
    else:
        rows = ", ".join(f"{f} ({_stood(change, f, done)})" for f in ours)
        said = (f"Memoria.ini: these {'stand' if done else 'will stand'} at the top of the game's mod list"
                f"{' now' if done else ''}, in this order: {rows}.")
    lines = [said]
    if done and change.backup is not None:
        lines.append(f"The file as it was before: {change.backup}")
    if done and launcher_open():
        lines.append(f"!! {LAUNCHER_OPEN}")
    return lines


def by_hand(change: Change) -> list:
    """How to put the deploy's folders at the top of the list without the kit, a line each, when it could not: in the
    launcher, or in Memoria.ini, with both lines as they have to be. Nothing when there is nothing to do."""
    if not change.problem:
        return []
    ours, one = change.folders, len(change.folders) == 1
    after = switched(change.before, ours, top=True)
    names = coop.mod_line(after.names) + ("" if change.before.names else ', "<the mods you have in it now>"')
    return [f"Put {'this folder' if one else 'these folders'} at the top of the game's mod list"
            f"{'' if one else ', in this order'}, and leave the rest of the list as it is: {', '.join(ours)}.",
            f"The deploy did not do it, because {change.problem}.",
            "In the launcher: MODS > Installed Mods. " +
            ("Tick it, select it and right-click the up arrow." if one else
             "Tick each, then select them one by one, the last one first, and right-click the up arrow each time."),
            "Or in Memoria.ini, with the game and the launcher closed. It takes both lines under [Mod], because the "
            "launcher makes the first out of the second:",
            f"FolderNames = {names}",
            f"Priorities = {coop.mod_line(after.order) if after.order else '<the same list>'}"]
