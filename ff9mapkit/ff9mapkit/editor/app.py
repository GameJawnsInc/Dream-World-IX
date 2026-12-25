"""The FF9 Map Kit field-logic editor (Tkinter UI).

A friendly form-based front-end so authors edit a field's LOGIC (dialogue, events, story flags,
encounters, music, cutscenes) without hand-writing TOML. Spatial placement (camera / walkmesh /
positions / zones) stays in Blender; this edits the ``<field>.field.toml`` and never touches a sibling
``<field>.scene.toml``.

All the non-UI logic lives in the tk-free :mod:`.model` (load/save/serialize) and :mod:`.forms`
(specs/parsers), which are unit-tested; this file is the thin Tk wiring over them. Launch with
``ff9mapkit edit [field.toml]``.
"""

from __future__ import annotations

import copy
import queue
import subprocess
import sys
import threading
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import forms, jobs, picker
from .model import FieldDoc, comments_kept_note, protected_reason
from .theme import apply_theme

# single-table logic sections and their specs; the rest are arrays-of-tables.
SINGLE_SPECS = {"field": forms.FIELD_SPEC, "encounter": forms.ENCOUNTER_SPEC,
                "music": forms.MUSIC_SPEC, "dialogue": forms.DIALOGUE_SPEC}
LIST_SPECS = {"npc": forms.NPC_SPEC, "gateway": forms.GATEWAY_SPEC, "event": forms.EVENT_SPEC,
              "surface": forms.SURFACE_SPEC, "marker": forms.MARKER_SPEC}
LIST_LABELS = {"npc": "NPCs", "gateway": "Gateways", "event": "Events", "surface": "Surfaces",
               "marker": "Markers"}
OPTIONAL_SINGLES = ("encounter", "music", "cutscene", "dialogue")     # add/remove-able
# what Check / Build say after a scene file that cannot be read (build.SceneFileError). It is a ValueError, and
# the flag-name handler below it used to catch it and send the author to fix flags.
_SCENE_FIX = "fix that file by hand or export it from Blender again, then reopen the field"


def _default_repo():
    """The checkout this module runs from: the nearest parent holding the deploy scripts (``tools/``), else
    the source-layout root. Only a dev checkout has the tools; a distributed kit just won't show the
    in-game test buttons. :func:`jobs.resolve_dev_repo` then applies the Workspace's own precedence
    (``$FF9_REPO`` > this checkout > a walk up from the CWD)."""
    here = Path(__file__).resolve()
    for base in here.parents:
        if jobs.has_deploy_tools(base):
            return base
    return here.parents[min(3, len(here.parents) - 1)]


def _find_app(name):
    """Locate a GUI app (e.g. ff9_dialogue.pyw) under a repo-root ``apps/`` dir, or None (a packaged
    install without the apps/ dir just won't offer the standalone hand-off)."""
    here = Path(__file__).resolve()
    for base in here.parents:
        cand = base / "apps" / name
        if cand.is_file():
            return cand
    return None


def shared_files_note(out) -> str:
    """The sentence "Build to game" owes about the MOD-WIDE files already in the live folder ``out``, or ``""``.

    An install keeps the folder's other fields REGISTERED (``preserve_existing``), but ``build.build_mod``
    still writes the mod-wide files from the one field it builds: the Scripts tree (the folder's battle-formula
    DLL) is replaced, or REMOVED when this field has no scripts, and BattlePatch.txt, TextPatch.txt and the
    game-data tables are replaced wherever this field has its own. In a folder shared with other fields those
    can be theirs, so the confirm names the ones that are there instead of implying they come through
    untouched. (The merge belongs in build_mod; until it lands, the user is told.)"""
    from ..config import ModLayout
    lay = ModLayout(Path(out))
    scripts = lay.scripts_dir.is_dir()
    files = [n for n, p in (("BattlePatch.txt", lay.battle_patch), ("TextPatch.txt", lay.text_patch))
             if p.is_file()]
    if (lay.root / "StreamingAssets" / "Data").is_dir():
        files.append("the game-data tables under StreamingAssets/Data")
    if not scripts and not files:
        return ""
    parts = []
    if scripts:
        parts.append("the battle-formula DLL under StreamingAssets/Scripts is replaced, or removed if this "
                     "field has none")
    if files:
        listed = files[0] if len(files) == 1 else ", ".join(files[:-1]) + " and " + files[-1]
        parts.append(f"{listed} {'is' if len(files) == 1 else 'are'} replaced wherever this field has its own")
    return ("But the folder's mod-wide files are written from this one field alone, so what other fields put "
            "in them can be lost: " + "; ".join(parts) + ".")


class EditorApp:
    def __init__(self, parent, path=None, *, repo=None, game_mod_fn=None):
        """``repo`` (the dev checkout: deploy scripts, deploy pin, undo home) and ``game_mod_fn`` (the live
        mod folder "Build to game" installs into) are seams: a test pins both to a scratch tree, so nothing
        here can fall through to the developer's real install."""
        self.container = parent                       # where the UI mounts (a window OR a notebook tab)
        self.root = parent.winfo_toplevel()           # the real Tk root (after / dialogs / theme)
        # The SAME deploy target the Workspace's Build tab reads (jobs.detect_deploy_target): the test slot is
        # the checkout's pinned id, else the shared 4003, and the label, the deploy (--id) and the revert all
        # derive it from test_slot_id() -- the label used to say 4003 while the deploy, run without --id,
        # could land in the pinned slot instead.
        self.repo = Path(repo) if repo is not None else jobs.resolve_dev_repo(_default_repo())
        self.has_tools = jobs.has_deploy_tools(self.repo)
        self.mod_folder, self.worktree_id = (jobs.detect_deploy_target(self.repo) if self.has_tools
                                             else (None, None))
        self._game_mod_fn = game_mod_fn
        self.doc: FieldDoc | None = None
        self.active = None                 # {"type":..., "index":...} currently-edited node
        self.getters = {}                  # key -> widget reader for the active form
        self.step_widgets = None           # cutscene step editor state
        self.opt_widgets = None            # choice-options sub-editor state
        self.active_choice = None          # index of the choice whose options are being edited
        self.campaign_idmap = None         # optional {field_id: member_name} set by the Campaign workspace
        self.campaign_plan = None          # optional CampaignPlan -> flag picker source + name resolution
        self.dialogue_opener = None        # optional hook: hand the current field to the Dialogue tab (unified window)
        self.busy = False
        self._job_note = None              # what a running job is writing, said when the window is closed under it
        self.q: queue.Queue = queue.Queue()

        self.palette = apply_theme(self.root)        # modern look (auto light/dark) -> palette colours
        self._build_toolbar()
        ttk.Separator(self.container, orient="horizontal").pack(fill="x")
        panes = ttk.PanedWindow(self.container, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=8, pady=8)
        left = ttk.Frame(panes)
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        self.tree.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        sb.pack(fill="y", side="right")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        panes.add(left, weight=1)
        self.form = ttk.Frame(panes)
        panes.add(self.form, weight=3)

        self.status = self._build_log(self.container)
        self._log("Open a .field.toml, or New. Edit logic on the right; placement stays in Blender. "
                  "New here? Click Help for a 30-second tour.")
        self.root.after(120, self._drain)
        if self.container is self.root:               # standalone window: closing it must not drop edits
            self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        if path:
            self._load(Path(path))
        else:
            self._show_welcome()

    # --------------------------------------------------------------- toolbar
    def _build_toolbar(self):
        bar = ttk.Frame(self.container)
        bar.pack(fill="x", padx=6, pady=6)
        ttk.Button(bar, text="Open", command=self.on_open).pack(side="left")
        ttk.Button(bar, text="New", command=self.on_new).pack(side="left", padx=(6, 0))
        self.btn_save = ttk.Button(bar, text="Save", command=self.on_save, style="Accent.TButton")
        self.btn_save.pack(side="left", padx=(6, 0))
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        self.btn_check = ttk.Button(bar, text="Check logic", command=self.on_check)
        self.btn_check.pack(side="left")
        self.btn_build = ttk.Button(bar, text="Build to game", command=self.on_build_game)
        self.btn_build.pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="Dialogue...", command=self.on_open_dialogue).pack(side="left", padx=(6, 0))
        if self.has_tools:
            self.btn_test = ttk.Button(bar, text=f"Build & Test ({self.test_slot_id()})", command=self.on_test,
                                       style="Accent.TButton")
            self.btn_test.pack(side="left", padx=(6, 0))
            # always offered with the tools: WHAT it reverts is resolved at click time (the slot's own
            # revert_deploy_<id>.py), and a slot with nothing deployed says so instead of hiding the button
            self.btn_revert = ttk.Button(bar, text="Revert test", command=self.on_revert)
            self.btn_revert.pack(side="left", padx=(6, 0))
        self.title_lbl = ttk.Label(bar, text="(no file)")
        self.title_lbl.pack(side="right")
        ttk.Button(bar, text="Help", command=self.on_help).pack(side="right", padx=(0, 8))

    def on_help(self):
        messagebox.showinfo(
            "FF9 Map Kit - Field Editor",
            "WHAT THIS IS\n"
            "A form-based editor for a field's LOGIC: dialogue, NPCs, events, story flags, "
            "encounters, music, and cutscenes. No hand-writing TOML.\n\n"
            "WHERE PLACEMENT LIVES\n"
            "The camera, the walkmesh, and where things stand are SPATIAL -- you set those in "
            "Blender (the FF9 Map Kit add-on). This editor only touches the logic file "
            "(<name>.field.toml) and never your Blender scene (<name>.scene.toml).\n\n"
            "GETTING A FILE TO OPEN\n"
            "  - ff9mapkit new MY_ROOM      scaffold a blank room\n"
            "  - ff9mapkit import <field>   fork a real FF9 field (add --editable to repaint it)\n"
            "  - the Blender add-on's Export\n\n"
            "WORKFLOW\n"
            "Open -> pick a section on the left -> fill the form -> Save -> Check logic -> Build.\n"
            "A section marked (+) can be added; NPCs / Gateways / Events / Markers each hold a list.\n\n"
            "SECTIONS\n"
            "  - NPCs / Gateways / Events: people, exits, and walk-in triggers.\n"
            "  - Markers: named floor points a cutscene can walk to by name.\n"
            "  - Choices: talk to an NPC -> a menu -> branch (each option: reply / item / gil / flag).\n"
            "  - Cutscene: ordered steps (control locks). A cast ('actors') can walk / emote.\n"
            "  - Dialogue: auto-wrap width for long lines. Encounter / Music: battles + BGM.\n\n"
            "CUTSCENE STEPS\n"
            "  - walk/teleport: a marker name, @player, or \"x, z\" (walk auto-routes around things).\n"
            "  - path: a route, \"a; b; c\".   animation: a gesture name (glad) or id.   say: a line.\n\n"
            "A FEW FIELDS\n"
            "  - Field ID: any unique number >= 4000.\n"
            "  - Area: must be >= 10 (lower areas don't render).\n"
            "  - Text block: leave EMPTY -- it derives from the field id and registers itself.\n"
            "  - NPC preset: vivi or zidane is the easy path (a custom model also needs anims set "
            "in the .toml).")

    def on_open_dialogue(self):
        """Hand the current field to the Dialogue editor (the focused word-smithing + stock-dialogue view).
        In the unified Campaign Editor the host wires ``dialogue_opener`` to flip to the Dialogue tab (which
        shares this very doc); standalone, it saves + launches the Dialogue app on the file."""
        if self.doc is None:
            messagebox.showinfo("No field", "Open or create a field first.")
            return
        if not self._commit_active():
            return
        if self.dialogue_opener is not None:           # unified window: same shared doc, just flip tabs
            self.dialogue_opener()
            return
        if not self._ensure_saved():                   # standalone: persist, then open the app on the file
            return
        app = _find_app("ff9_dialogue.pyw")
        if app is None:
            messagebox.showinfo("Dialogue editor",
                                "The standalone Dialogue app wasn't found (apps/ff9_dialogue.pyw).")
            return
        subprocess.Popen([sys.executable, str(app), str(self.doc.path)])
        self._log("opened the Dialogue editor on this field.")

    # --------------------------------------------------------------- logging
    def _build_log(self, root):
        """A flat console log (Text + ttk scrollbar) with severity colour tags."""
        pal = self.palette
        wrap = ttk.Frame(root)
        wrap.pack(fill="x", padx=8, pady=(0, 8))
        txt = tk.Text(wrap, height=7, state="disabled", wrap="word", relief="flat", borderwidth=0,
                      background=pal["log_bg"], foreground=pal["log_fg"], padx=10, pady=8,
                      highlightthickness=1, highlightbackground=pal["border"],
                      highlightcolor=pal["border"], insertbackground=pal["text"])
        txt.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=txt.yview)
        sb.pack(side="right", fill="y")
        txt.configure(yscrollcommand=sb.set)
        for tag, col in (("error", pal["error"]), ("warn", pal["warn"]),
                         ("ok", pal["success"]), ("muted", pal["muted"])):
            txt.tag_configure(tag, foreground=col)
        return txt

    def _log(self, msg):
        text = str(msg).rstrip() + "\n"
        probe = text.strip()
        if probe.startswith(("ERROR", "INVALID")) or "  ERROR  " in text:
            tag = "error"
        elif probe.startswith("warn") or probe[:12].startswith("warning"):
            tag = "warn"
        elif probe.startswith(("OK", ">>>")):
            tag = "ok"
        elif probe.startswith("---"):
            tag = "muted"
        else:
            tag = None
        self.status.configure(state="normal")
        self.status.insert("end", text, (tag,) if tag else ())
        self.status.see("end")
        self.status.configure(state="disabled")

    def post(self, msg):
        self.q.put(msg)

    def _drain(self):
        try:
            while True:
                self._log(self.q.get_nowait())
        except queue.Empty:
            pass
        self.root.after(120, self._drain)

    # --------------------------------------------------------------- file io
    def on_open(self):
        f = filedialog.askopenfilename(title="Open field.toml",
                                       filetypes=[("Field project", "*.field.toml"),
                                                  ("TOML", "*.toml"), ("All files", "*.*")])
        if f:
            self.open_path(Path(f))

    def open_path(self, path) -> bool:
        """Load a field.toml -- the SINGLE load entry point (the toolbar Open and the campaign navigator
        both route here). If another file is already open, offers to save it first; returns False if the
        user cancels the switch (or a requested save fails) so a caller can keep the prior selection."""
        path = Path(path)
        cur = getattr(self.doc, "path", None) if self.doc is not None else None
        if cur is not None and not self._offer_save_before_switch(path):
            return False
        self._load(path)
        return True

    def _offer_save_before_switch(self, newpath) -> bool:
        """Give the user a chance to save the open doc before it's replaced by ``newpath`` -- including by the
        SAME file read again from disk: re-opening the open file used to skip the gate and drop every unsaved
        edit without a word."""
        newpath = Path(newpath)
        same = self.doc is not None and Path(self.doc.path) == newpath
        return self._offer_save("before reloading it from disk" if same else f"before opening {newpath.name}")

    def _offer_save(self, before, *, closing=False) -> bool:
        """THE one save-or-discard gate, spent by every path that drops the open doc: Open (a switch or a
        reload of the same file), New, and closing the window. ``before`` finishes the question ("before
        closing"). Returns False to abort (Cancel, a value in the open form that does not parse, an unapplied
        sub-editor edit the user goes back for, or a save the user asked for that then failed); no prompt when
        nothing changed since load/save.

        A form value that does not parse keeps Open and New where they are (fix it, then go on). CLOSING asks
        instead -- drop this form's edits and close, or go back -- so a bad value can never trap the window
        open; the rest of the doc's unsaved edits still get the Save question."""
        if self.doc is None:
            return True
        err = self._fold_form()                       # fold the open form in first
        if err is not None:
            if not closing:
                messagebox.showerror("Invalid value", err)
                return False
            if not self._ask_yes_no(
                    "Invalid value",
                    f"The open form has a value that can't be read:\n\n{err}\n\n"
                    "Close anyway and drop this form's edits? Other unsaved changes are still offered for "
                    "saving. Choose No to go back and fix the value."):
                return False
            self._remount_form()                      # the form shows the doc again: its edits are dropped
        pending = self._unapplied_subedit()
        if pending is not None:
            what, button = pending
            if not self._ask_yes_no(
                    "Unapplied edit",
                    f"{what}. It is lost if you go on.\n\nGo on anyway? Choose No to go back and press "
                    f"{button} to keep it."):
                return False
        if not self._dirty():                         # unchanged since load/save -> go freely, no nag
            return True
        ans = self._ask_yes_no_cancel(
            "Save changes?",
            f"Save changes to {self.doc.path.name} {before}?\n\n"
            "Unsaved edits are lost if you don't.")
        if ans is None:                               # Cancel -> stay on the current file
            return False
        if ans:                                       # Yes -> save (abort if the save fails)
            return self.on_save()
        return True                                   # No -> discard and go

    def _remount_form(self):
        """Re-draw the mounted form from the doc, dropping what was typed into it (and into its sub-editor)."""
        iid = self._active_iid()
        if iid is not None:
            self._show(iid)

    def _unapplied_subedit(self):
        """``(what, button)`` when the cutscene step editor or the choice option editor holds text that was
        typed but never applied with its own button, else ``None``. Those sub-editors are not the form, so
        folding the form never saves them: closing used to drop a typed step or option without a word."""
        w = self.step_widgets
        if w is not None:
            kind, val = w["kind"].get(), w["val"].get()
            steps = (forms.single_block(self.doc.data, "cutscene") or {}).get("steps", [])
            sel = w["listbox"].curselection()
            if sel and sel[0] < len(steps):
                st = steps[sel[0]]
                if kind != forms.step_key(st) or val != forms.step_value_text(st):
                    return (f"The cutscene step editor holds a change to step {sel[0]} that was never applied "
                            f"({kind}: {val})", "Update selected")
            elif val.strip():
                return (f"The cutscene step editor holds a step that was never added ({kind}: {val})", "Add step")
        w = self.opt_widgets
        if w is not None:
            spec = forms.CHOICE_OPTION_SPEC
            typed = {k: v.get() for k, v in w["vars"].items()}
            chs = self.doc.data.get("choice", [])
            ch = chs[self.active_choice] if isinstance(self.active_choice, int) and self.active_choice < len(chs) \
                else {}
            opts = ch.get("options", []) if isinstance(ch, dict) else []
            sel = w["listbox"].curselection()
            if sel and sel[0] < len(opts):
                try:
                    shown = forms.entity_to_values(spec, opts[sel[0]])
                except ValueError:                # the boxes never showed this option (_opt_load), so they
                    shown = None                  # cannot hold it either: ask, never raise out of the close gate
                if typed != shown:
                    return (f"The choice's option editor holds a change to option {sel[0] + 1} that was never "
                            f"applied", "Update sel.")
            elif typed != forms.entity_to_values(spec, {}):
                text = typed.get("text") or ""
                return (f"The choice's option editor holds an option that was never added"
                        f"{f' ({text})' if text else ''}", "Add new")
        return None

    def on_close(self):
        """The window's close button (WM_DELETE_WINDOW). It used to destroy the window outright, so every
        unsaved edit -- including the one still in the open form -- was silently lost. A job still writing
        (an install, a deploy, a revert) is asked about first: closing ends the process, and the job with it."""
        if self.busy and self._job_note and not self._ask_yes_no(
                "Still working",
                f"{self._job_note} Closing now can stop it partway and leave that folder half-written, and "
                "its log is lost.\n\nClose anyway?"):
            return
        if not self._offer_save("before closing", closing=True):
            return
        self.root.destroy()

    # prompts are INSTANCE seams so a test can answer them without a real modal
    def _ask_yes_no_cancel(self, title, message):
        return messagebox.askyesnocancel(title, message, parent=self.root)

    def _ask_yes_no(self, title, message):
        return messagebox.askyesno(title, message, parent=self.root)

    def _mark_clean(self):
        """Snapshot the doc's data as the 'saved' baseline -- :meth:`_dirty` compares against this."""
        self._clean = copy.deepcopy(self.doc.data) if self.doc is not None else None

    def _dirty(self) -> bool:
        """True if the (committed) doc differs from its last load/save baseline. Used to skip the
        save-before-switch prompt when the user only navigated. Commit the active form before calling."""
        return self.doc is not None and self.doc.data != getattr(self, "_clean", None)

    def _load(self, path):
        try:
            self.doc = FieldDoc.load(path)
        except Exception as e:               # noqa: BLE001
            messagebox.showerror("Open failed", f"{path}\n\n{e}")
            return
        self.active = None
        self._mark_clean()
        split = (" (+ scene.toml)" if self.doc.scene_data is not None
                 else f" ({self.doc.scene_path.name} unreadable)" if self.doc.scene_error else "")
        self.title_lbl.configure(text=path.name + split)
        self._log(f"opened {path.name}{split}")
        if self.doc.scene_error:                 # opened WITHOUT its scene file (it used to refuse to open, under
            self._log("warning: " + self.doc.scene_notice())   # an error that did not name the file): say which
        self._refresh_tree(reselect="field")     # land on the Field form (clears the welcome)

    def on_new(self):
        f = filedialog.asksaveasfilename(title="New field.toml", defaultextension=".field.toml",
                                         filetypes=[("Field project", "*.field.toml")])
        if not f:
            return
        p = Path(f)
        reason = protected_reason(p)
        if reason:
            messagebox.showerror("Can't create here", f"{p}\n\n{reason}.\n\nPick a folder of your own.")
            return
        if not self._offer_save(f"before creating {p.name}"):   # New drops the open doc, like Open does
            return
        name = p.name[:-len(".field.toml")] if p.name.endswith(".field.toml") else p.stem
        self.doc = FieldDoc.new(p, name=name.upper())
        self.active = None
        self._mark_clean()
        self.title_lbl.configure(text=p.name + " (new, unsaved)")
        self._refresh_tree(reselect="field")     # land on the Field form (clears the welcome)
        self._log(f"new field {name.upper()} -- fill in [field], add content, then Save.")

    def on_save(self):
        if not self._commit_active():
            return False
        if self.doc is None:
            return False
        reason = protected_reason(self.doc.path)
        if reason:
            messagebox.showerror("Can't save here", f"{self.doc.path}\n\n{reason}.\n\n"
                                 "Save a copy in a folder of your own first.")
            return False
        # the file moved since this editor read or wrote it (another editor saved it -- the "cannot be shown"
        # page sends the author there to fix a row by hand): writing now would put this editor's stale copy
        # back over that fix, unsaid. Ask, as the Workspace's save does (FieldDoc.changed_on_disk).
        if self.doc.changed_on_disk() and not self._ask_yes_no(
                "File changed on disk",
                f"{self.doc.path.name} was changed on disk since this editor opened or saved it (another editor "
                "saved it).\n\nWrite this editor's copy over it? What was changed on disk is lost.\n\n"
                "Choose No to keep the file as it is on disk: nothing is written. Open the file again and "
                "choose not to save to see the change here."):
            self._log(f"not saved: {self.doc.path.name} changed on disk")
            return False
        try:
            self._cleanup_empty()
            kept = self.doc.save()           # refused (nothing written, the reason said below) if it would not
            self._mark_clean()               # read back as the form's data
            self._log(f"saved {self.doc.path.name}")
            if kept is not None:             # the rewrite dropped the file's comments: they are in <name>.bak
                self._log("warning: " + comments_kept_note(self.doc.path, kept))
        except Exception as e:               # noqa: BLE001
            self._log(f"ERROR not saved: {e}")
            messagebox.showerror("Save failed", str(e))
            return False
        return True

    def _cleanup_empty(self):
        """Drop empty array sections so we don't write ``npc = []`` etc."""
        for key in list(self.doc.data.keys()):
            v = self.doc.data[key]
            if isinstance(v, list) and not v:
                self.doc.data.pop(key)

    # --------------------------------------------------------------- tree
    def _refresh_tree(self, reselect=None):
        self.tree.delete(*self.tree.get_children())
        if self.doc is None:
            return
        self.tree.insert("", "end", iid="field", text="Field")
        self.tree.insert("", "end", iid="camera", text="Camera (Blender)")
        for key in ("dialogue", "encounter", "music", "cutscene"):
            present = key in self.doc.data
            label = {"dialogue": "Dialogue", "encounter": "Encounter",
                     "music": "Music", "cutscene": "Cutscene"}[key]
            self.tree.insert("", "end", iid=key, text=label + ("" if present else "  (+)"))
        for key in LIST_SPECS:
            parent = self.tree.insert("", "end", iid=key, text=f"{LIST_LABELS[key]}  (+)", open=True)
            for i, e in enumerate(self.doc.data.get(key, [])):
                # a surface row has no name (the build reads none): it is labelled by what it does
                nm = forms.surface_summary(e) if key == "surface" else (e.get("name") or f"#{i}")
                self.tree.insert(parent, "end", iid=f"{key}:{i}", text=nm)
        cparent = self.tree.insert("", "end", iid="choice", text="Choices  (+)", open=True)
        for i, ch in enumerate(self.doc.data.get("choice", [])):
            self.tree.insert(cparent, "end", iid=f"choice:{i}", text=forms.choice_summary(ch))
        if reselect and self.tree.exists(reselect):
            self.tree.selection_set(reselect)
            self.tree.see(reselect)

    def _active_iid(self):
        """The tree row the mounted form edits (``None`` when no editable form is mounted) -- the inverse of
        the iids :meth:`_refresh_tree` mints: ``<section>:<index>`` for a list row, else the section."""
        a = self.active
        if not a:
            return None
        return f"{a['section']}:{a['index']}" if "index" in a else a["type"]

    def _on_select(self, _evt):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        mounted = self._active_iid()
        # THE RE-ENTRANCY GUARD: selecting the row whose form is already mounted is a no-op. Restoring the
        # selection below fires <<TreeviewSelect>> again (queued, so a flag cleared on return would miss it);
        # without this the restore re-ran the failing commit -> another error box -> another restore, forever.
        if mounted is not None and iid == mounted:
            return
        if self.active and not self._commit_active():
            # a parse error -- stay put, and SAY so in the tree: it used to highlight the clicked row while
            # the form went on editing the old one, so the next fix landed on a row the user wasn't looking at.
            # The FOCUS item comes back too: a click moves it with the selection, and the arrow keys walk
            # from the focus item, so leaving it on the clicked row kept the mismatch for keyboard users.
            if mounted is not None and self.tree.exists(mounted):
                self.tree.focus(mounted)
                self.tree.selection_set(mounted)
                self.tree.see(mounted)
            return
        self._show(iid)

    # --------------------------------------------------------------- forms
    # The mounted form's readers, and what they read when the form was mounted. Assigning ``getters`` (every
    # form mount, and _clear_form) re-takes the snapshot, so no mount path can forget it: _fold_form parses
    # and writes back only the values TYPED since, which is what lets a value from the FILE that the form
    # cannot read back (a gateway's ``to = "the docks"``) ride along untouched instead of blocking every way
    # off the row -- a row switch, Save, Open, New, and the window's close button.
    @property
    def getters(self):
        return self._getters

    @getters.setter
    def getters(self, readers):
        self._getters = readers
        self._mounted = {k: g() for k, g in readers.items()}

    def _clear_form(self):
        for w in self.form.winfo_children():
            w.destroy()
        self.getters = {}
        self.step_widgets = None
        self.opt_widgets = None
        self.active = None

    def _show_welcome(self):
        """Empty-state guidance shown before any file is open (newcomer's first screen)."""
        self._clear_form()
        msg = (
            "FF9 Map Kit - Field Editor\n\n"
            "This edits a field's LOGIC: dialogue, NPCs, events, story flags, encounters, music, and "
            "cutscenes. The SPATIAL side -- the camera, the walkmesh, and where things stand -- is "
            "authored in Blender; this editor never changes it.\n\n"
            "Open a .field.toml to start. You can get one from:\n"
            "    - ff9mapkit new MY_ROOM       a blank room\n"
            "    - ff9mapkit import <field>    fork a real FF9 field\n"
            "    - the Blender add-on's Export\n\n"
            "Then: pick a section on the left, fill in the form, Save, Check logic, Build.\n\n"
            "On the left, a section marked (+) is one you can add (Encounter, Music, Cutscene) or add "
            "items to (NPCs, Gateways, Events). Click Help in the toolbar any time."
        )
        ttk.Label(self.form, text=msg, justify="left", wraplength=560).pack(anchor="nw", padx=14, pady=14)

    def _show(self, iid):
        self._clear_form()
        try:
            self._show_row(iid)
        except ValueError as e:                   # forms.entity_to_values: a value no box can show (it names it)
            self._show_unshowable(e)

    def _show_unshowable(self, err):
        """The page for a row holding a value no form box can show: what and where, and no form. The raise
        used to escape the Tk callback (a traceback on stderr) and leave a bare title with no fields and no
        reason. No form is built around such a value -- it would write a guess back on Save -- so the row
        rides along untouched. Same words as the Workspace's page (``shell._unshowable_form``)."""
        self._clear_form()
        fname = Path(self.doc.path).name if self.doc is not None else "the field.toml"
        self._header("This row cannot be shown as a form")
        ttk.Label(self.form, text=(f"The form cannot show this row -- {err}. Nothing was changed. "
                                   f"Edit this row in {fname} by hand."),
                  foreground=self.palette["error"], wraplength=580,
                  justify="left").pack(anchor="w", padx=10, pady=(0, 4))

    def _show_row(self, iid):
        if iid == "field":
            self._show_single("field", forms.FIELD_SPEC, "Field")
        elif iid == "camera":
            self._show_camera()
        elif iid in ("encounter", "music", "dialogue"):
            self._show_optional_single(iid, SINGLE_SPECS[iid], iid.capitalize())
        elif iid == "cutscene":
            self._show_cutscene()
        elif iid == "choice":
            self._show_choice_list()
        elif iid.startswith("choice:"):
            self._show_choice(int(iid.split(":", 1)[1]))
        elif iid in LIST_SPECS:
            self._show_list_parent(iid)
        elif ":" in iid:
            kind, idx = iid.split(":")
            self._show_entity(kind, int(idx))

    def _header(self, text, key=None):
        ttk.Label(self.form, text=text, font=("", 11, "bold")).pack(anchor="w", padx=8, pady=(8, 2))
        note = forms.SECTION_HELP.get(key) if key else None
        if note:
            ttk.Label(self.form, text=note, foreground=self.palette["muted"], wraplength=580,
                      justify="left").pack(anchor="w", padx=10, pady=(0, 4))

    def _form_grid(self):
        g = ttk.Frame(self.form)
        g.pack(fill="x", padx=8, pady=4)
        return g

    def _render_spec(self, parent, spec, values, vars_out=None):
        getters = {}
        for r, f in enumerate(spec):
            ttk.Label(parent, text=f.label + ":").grid(row=r, column=0, sticky="ne", padx=4, pady=2)
            if f.kind == forms.BOOL:
                var = tk.BooleanVar(value=bool(values.get(f.key, f.default)))
                ttk.Checkbutton(parent, variable=var).grid(row=r, column=1, sticky="w")
            else:
                var = tk.StringVar(value=str(values.get(f.key, "") or ""))
                if f.kind == forms.PRESET:
                    mk = (lambda h, v=var: ttk.Combobox(h, textvariable=v, values=forms.PRESETS))
                elif f.kind == forms.ENUM:              # a fixed set: read-only, blank = omit the key (a
                    # hand-authored word outside the set still SHOWS, and the parser refuses it on save)
                    mk = (lambda h, v=var, ff=f: ttk.Combobox(h, textvariable=v, state="readonly",
                                                              values=("",) + tuple(ff.choices or ())))
                elif f.choices:                         # a number, or one of these words in its place
                    mk = (lambda h, v=var, ff=f: ttk.Combobox(h, textvariable=v, values=ff.choices))
                else:
                    mk = (lambda h, v=var: ttk.Entry(h, textvariable=v))
                # a catalog-backed field gets a "Browse..." picker -- but only for the kinds THIS editor's
                # Info-Hub picker actually indexes (forms.tk_browsable): the Workspace-only kinds (a clip
                # preview dialog) would otherwise grow a button here whose picker answers nothing.
                if getattr(f, "catalog", None) and forms.tk_browsable(f):
                    host = ttk.Frame(parent)
                    host.grid(row=r, column=1, sticky="we")
                    host.columnconfigure(0, weight=1, minsize=130)   # don't let the button squash the widget
                    mk(host).grid(row=0, column=0, sticky="we")
                    ttk.Button(host, text="Browse...", width=9,
                               command=lambda fk=f, v=var: self._pick_catalog(fk, v)).grid(
                        row=0, column=1, padx=(4, 0))
                else:
                    mk(parent).grid(row=r, column=1, sticky="we")
            getters[f.key] = var.get
            if vars_out is not None:          # expose the vars so a caller can re-populate (option editor)
                vars_out[f.key] = var
            if f.help:
                ttk.Label(parent, text=f.help, foreground=self.palette["muted"]).grid(
                    row=r, column=2, sticky="w", padx=6)
        parent.columnconfigure(1, weight=1, minsize=230)   # the widget column stays usable even with a Browse button
        return getters

    def _pick_catalog(self, field, var):
        """Open the Info Hub picker for a catalog-backed field; write the chosen name into its widget.
        Passes the open campaign so a ``catalog="flag"`` field can pick a shared [[flag]] by name. An
        ID-BEARING field (battle scene, song, model) takes the entry's ID instead -- see
        :func:`forms.wants_id`, the one owner of that rule (the Qt form asks the same question)."""
        kinds = [k.strip() for k in field.catalog.split(",")] if field.catalog else None
        # search for the part of the box the catalog knows ("Potion, 5" -> Potion), and keep the rest of
        # the box when the pick lands (Ether -> "Ether, 5") -- forms.pick_query / merge_pick, as the Qt form
        name = picker.pick(self.root, kinds=kinds, title=f"Pick {field.label}",
                           initial=forms.pick_query(field.kind, var.get(), field.choices),
                           campaign_context=self.campaign_plan, want_id=forms.wants_id(field))
        if name:
            var.set(forms.merge_pick(field.kind, var.get(), name))

    def _campaign_flag_names(self):
        """The open campaign's shared [[flag]] name->index map (or None standalone), so Check/Build resolve
        cross-field flag NAMES exactly as the campaign build does -- else a name would choke _gate_of's int()."""
        plan = self.campaign_plan
        if plan is None:
            return None
        try:
            from ..flags import collect_flag_defs
            return collect_flag_defs({"flag": getattr(plan, "flags", [])})
        except ValueError as e:               # a malformed campaign [[flag]] -- surface it, don't hide it
            self.post(f"  warn   campaign [[flag]] table invalid: {e}")
            return {}

    def _show_single(self, key, spec, title):
        self._header(title, key)
        values = forms.entity_to_values(spec, self.doc.data.get(key, {}))
        self.getters = self._render_spec(self._form_grid(), spec, values)
        self.active = {"type": key, "section": key}

    def _show_optional_single(self, key, spec, title):
        if key not in self.doc.data:
            self._header(title + " (not set)", key)
            ttk.Label(self.form, text=f"No {title.lower()} on this field.").pack(anchor="w", padx=10)
            ttk.Button(self.form, text=f"Add {title}",
                       command=lambda: self._add_single(key)).pack(anchor="w", padx=10, pady=6)
            self.active = None
            return
        self._header(title, key)
        values = forms.entity_to_values(spec, self.doc.data.get(key, {}))
        self.getters = self._render_spec(self._form_grid(), spec, values)
        self.active = {"type": key, "section": key}
        ttk.Button(self.form, text=f"Remove {title}",
                   command=lambda: self._remove_single(key)).pack(anchor="w", padx=10, pady=8)

    def _add_single(self, key):
        self.doc.data.setdefault(key, {} if key != "cutscene" else {"steps": []})
        self._refresh_tree(reselect=key)
        self._show(key)

    def _remove_single(self, key):
        self.active = None
        self.doc.remove_section(key)
        self._refresh_tree(reselect=key)
        self._show(key)

    def _show_list_parent(self, kind):
        self._header(LIST_LABELS[kind], kind)
        ttk.Button(self.form, text=f"Add {kind}", command=lambda: self._add_entity(kind)).pack(
            anchor="w", padx=10, pady=6)
        n = len(self.doc.data.get(kind, []))
        ttk.Label(self.form, text=f"{n} {kind}(s). Select one on the left to edit, or Add.").pack(
            anchor="w", padx=10)
        self.active = None

    def _add_entity(self, kind):
        defaults = {"npc": {"name": "NPC", "preset": "vivi", "dialogue": "..."},
                    "gateway": {"name": "door", "to": 100, "entrance": 0},
                    "event": {"name": "event", "message": "..."},
                    # THE DEFAULT-VALUE LAW: an empty row is LOUDLY invalid (Check: "sets nothing") --
                    # any quiet default would re-mark every triangle of the field
                    "surface": {},
                    "marker": {"name": "spot", "pos": [0, 0]}}[kind]
        lst = self.doc.list_section(kind)
        new = dict(defaults)
        if kind == "npc":                     # a fresh FF9-flavoured compound, never a twin
            from . import names               # named "NPC" (behavior + scene merge key on it)
            new["name"] = names.fresh_npc_name(n.get("name") for n in lst)
        lst.append(new)
        self._refresh_tree(reselect=f"{kind}:{len(lst) - 1}")
        self._show_entity(kind, len(lst) - 1)

    def _show_entity(self, kind, idx):
        spec = LIST_SPECS[kind]
        lst = self.doc.data.get(kind, [])
        if idx >= len(lst):
            return
        entity = lst[idx]
        title = (f"#{idx + 1} ({forms.surface_summary(entity)})" if kind == "surface"
                 else entity.get('name') or '#' + str(idx))
        self._header(f"{LIST_LABELS[kind][:-1]}: {title}", kind)
        self.getters = self._render_spec(self._form_grid(), spec, forms.entity_to_values(spec, entity))
        self.active = {"type": kind, "section": kind, "index": idx}
        # show the Blender-placed spatial value (read-only hint) if it's in the scene file
        scene_e = self.doc.scene_entities(kind).get(entity.get("name", ""))
        if scene_e:
            spatial = scene_e.get("pos") or scene_e.get("zone")
            ttk.Label(self.form, text=f"placed in Blender: {spatial}",
                      foreground=self.palette["success"]).pack(anchor="w", padx=10, pady=(2, 0))
        # in a campaign, resolve a gateway's numeric target to the member it leads to (read-only hint)
        if kind == "gateway" and self.campaign_idmap:
            member = self.campaign_idmap.get(entity.get("to"))
            if member:
                ttk.Label(self.form, text=f"→ leads to campaign member: {member}",
                          foreground=self.palette["success"]).pack(anchor="w", padx=10, pady=(2, 0))
        ttk.Button(self.form, text=f"Delete this {kind}",
                   command=lambda: self._delete_entity(kind, idx)).pack(anchor="w", padx=10, pady=8)

    def _delete_entity(self, kind, idx):
        self.active = None
        lst = self.doc.data.get(kind, [])
        if idx < len(lst):
            lst.pop(idx)
        self._refresh_tree(reselect=kind)
        self._show(kind)

    def _show_camera(self):
        self._header("Camera & placement", "camera")
        msg = ("Camera, walkmesh, layers, and entity positions/zones are SPATIAL — author them in "
               "Blender (FF9 Map Kit add-on), which writes the sibling scene.toml. This editor owns "
               "the logic only.")
        ttk.Label(self.form, text=msg, wraplength=520, justify="left").pack(anchor="w", padx=10, pady=8)
        cam = (self.doc.merged() if self.doc else {}).get("camera", {})
        if cam:
            ttk.Label(self.form, text=f"current: {cam}", foreground=self.palette["muted"],
                      wraplength=520, justify="left").pack(anchor="w", padx=10)
        self.active = None

    # --------------------------------------------------------------- cutscene (steps)
    def _show_cutscene(self):
        if "cutscene" not in self.doc.data:
            self._show_optional_single("cutscene", forms.CUTSCENE_SPEC, "Cutscene")
            return
        self._header("Cutscene", "cutscene")
        # a [[cutscene]] DISPATCH (several beat-gated scenes on one field) reaches this form as BLOCK 0.
        # Reading the raw list here used to draw an all-blank form (entity_to_values reads misses as
        # defaults) and then die on `cs.get("steps")` -- AttributeError on both shipped examples.
        cs = forms.single_block(self.doc.data, "cutscene")
        n_scenes = forms.block_count(self.doc.data, "cutscene")
        pal = self.palette
        self.getters = self._render_spec(self._form_grid(), forms.CUTSCENE_SPEC,
                                         forms.entity_to_values(forms.CUTSCENE_SPEC, cs))
        if n_scenes > 1:                              # say which one, like the Qt editor does
            ttk.Label(self.form, foreground=pal["warn"], wraplength=520,
                      text=(f"This field has {n_scenes} [[cutscene]] scenes. This form edits scene #1 "
                            f"— edit the rest in the .toml.")).pack(anchor="w", padx=10, pady=(8, 0))
        # --- the step list ---
        ttk.Label(self.form, text="Steps (run in order; control is locked):",
                  font=("", 10, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        body = ttk.Frame(self.form)
        body.pack(fill="both", expand=True, padx=10)
        lb = tk.Listbox(body, height=8, exportselection=False, relief="flat", borderwidth=0,
                        background=pal["field"], foreground=pal["text"], activestyle="none",
                        selectbackground=pal["accent"], selectforeground=pal["accent_fg"],
                        highlightthickness=1, highlightbackground=pal["border"],
                        highlightcolor=pal["accent"])
        lb.pack(side="left", fill="both", expand=True)
        for i, st in enumerate(cs.get("steps", [])):
            # 0-BASED, matching how the build's own lint addresses steps (parity with the Qt editor)
            lb.insert("end", f"{i}   {forms.step_summary(st)}")
        side = ttk.Frame(body)
        side.pack(side="left", fill="y", padx=(8, 0))
        kind = tk.StringVar(value="say")
        ttk.Label(side, text="Type:").pack(anchor="w")
        ttk.Combobox(side, textvariable=kind, values=list(forms.STEP_KIND),
                     state="readonly", width=14).pack(anchor="w")
        val = tk.StringVar()
        ttk.Label(side, text="Value:").pack(anchor="w", pady=(6, 0))
        ttk.Entry(side, textvariable=val, width=16).pack(anchor="w")
        hint = ttk.Label(side, text=forms.STEP_HELP.get(kind.get(), ""), foreground=pal["muted"],
                         wraplength=150, justify="left")
        hint.pack(anchor="w", pady=(3, 0))
        kind.trace_add("write", lambda *_: hint.configure(text=forms.STEP_HELP.get(kind.get(), "")))
        ttk.Label(side, text="(walk/path/teleport/animation/\nturn/face need an actor)",
                  foreground=pal["muted"], justify="left").pack(anchor="w", pady=(4, 0))
        self.step_widgets = {"listbox": lb, "kind": kind, "val": val}
        ttk.Button(side, text="Add step", command=self._step_add).pack(fill="x", pady=(8, 2))
        ttk.Button(side, text="Update selected", command=self._step_update).pack(fill="x", pady=(0, 2))
        ttk.Button(side, text="Remove", command=self._step_remove).pack(fill="x", pady=2)
        ttk.Button(side, text="Up", command=lambda: self._step_move(-1)).pack(fill="x", pady=2)
        ttk.Button(side, text="Down", command=lambda: self._step_move(1)).pack(fill="x", pady=2)
        lb.bind("<<ListboxSelect>>", self._step_selected)
        ttk.Button(self.form, text="Remove Cutscene",
                   command=lambda: self._remove_single("cutscene")).pack(anchor="w", padx=10, pady=8)
        self.active = {"type": "cutscene", "section": "cutscene"}

    def _steps(self):
        # a [[cutscene]] dispatch reaches this form as BLOCK 0 (forms.single_block) -- without the
        # normalization this was `list.setdefault` -> AttributeError on every shipped example.
        return forms.single_block(self.doc.data, "cutscene", create=True).setdefault("steps", [])

    def _step_selected(self, _evt):
        w = self.step_widgets
        sel = w["listbox"].curselection()
        if not sel:
            return
        st = self._steps()[sel[0]]
        w["kind"].set(forms.step_key(st))
        w["val"].set(forms.step_value_text(st))

    def _read_step(self):
        """The step the sub-editor describes, or None (having told the user why)."""
        try:
            return forms.make_step(self.step_widgets["kind"].get(), self.step_widgets["val"].get())
        except ValueError as e:
            messagebox.showerror("Bad step", str(e))
            return None

    # TWO VERBS, NOT ONE -- the Qt editor's split, mirrored. One button that guessed update-vs-append
    # from the step KIND could not change a step's type (it left the original alone and appended a
    # stray one), and could not write two steps of the same kind while a row stayed selected.
    def _step_add(self):
        """Append a NEW step after the selected row (so you can author into the middle)."""
        step = self._read_step()
        if step is None:
            return
        steps = self._steps()
        sel = self.step_widgets["listbox"].curselection()
        at = sel[0] + 1 if sel else len(steps)
        steps.insert(at, step)
        self._reload_steps(select=at)

    def _step_update(self):
        """Overwrite the SELECTED step, whatever its kind, keeping the keys the form can't edit."""
        sel = self.step_widgets["listbox"].curselection()
        if not sel:
            messagebox.showinfo("Select a step",
                                "Pick a row in the step list first, or press “Add step”.")
            return
        step = self._read_step()
        if step is None:
            return
        steps = self._steps()
        keep = {k: v for k, v in steps[sel[0]].items() if k not in forms.STEP_KIND}
        steps[sel[0]] = {**keep, **step}                  # keep actor / with_prev / speaker / tail
        self._reload_steps(select=sel[0])

    def _step_remove(self):
        w = self.step_widgets
        sel = w["listbox"].curselection()
        if sel:
            self._steps().pop(sel[0])
            self._reload_steps()
            w["val"].set("")              # the removed step is gone: its text is not a step waiting to be added

    def _step_move(self, d):
        w = self.step_widgets
        sel = w["listbox"].curselection()
        if not sel:
            return
        i = sel[0]
        steps = self._steps()
        j = i + d
        if 0 <= j < len(steps):
            steps[i], steps[j] = steps[j], steps[i]
            self._reload_steps(select=j)

    def _reload_steps(self, select=None):
        w = self.step_widgets
        lb = w["listbox"]
        lb.delete(0, "end")
        for i, st in enumerate(self._steps()):
            # 0-BASED, matching how the build's own lint addresses steps (parity with the Qt editor)
            lb.insert("end", f"{i}   {forms.step_summary(st)}")
        if select is not None and 0 <= select < lb.size():
            lb.selection_set(select)

    # --------------------------------------------------------------- choices (npc + options)
    def _show_choice_list(self):
        self._header("Choices", "choice")
        ttk.Button(self.form, text="Add choice", command=self._add_choice).pack(anchor="w", padx=10, pady=6)
        n = len(self.doc.data.get("choice", []))
        ttk.Label(self.form, text=f"{n} choice(s). Select one on the left to edit, or Add. A choice "
                  "attaches to an NPC by name; talking to it shows the menu.").pack(anchor="w", padx=10)
        self.active = None

    def _add_choice(self):
        lst = self.doc.data.setdefault("choice", [])
        lst.append({"npc": "", "prompt": "What'll it be?", "options": [{"text": "Yes"}, {"text": "No"}]})
        self._refresh_tree(reselect=f"choice:{len(lst) - 1}")
        self._show_choice(len(lst) - 1)

    def _show_choice(self, idx):
        lst = self.doc.data.get("choice", [])
        if idx >= len(lst):
            return
        ch = lst[idx]
        pal = self.palette
        self.active_choice = idx
        self._header(f"Choice: {ch.get('npc') or '#' + str(idx)}", "choice")
        self.getters = self._render_spec(self._form_grid(), forms.CHOICE_SPEC,
                                         forms.entity_to_values(forms.CHOICE_SPEC, ch))
        self.active = {"type": "choice", "section": "choice", "index": idx}
        # --- the options list + a per-option form ---
        ttk.Label(self.form, text="Options (top-to-bottom; Cancel/B picks the LAST):",
                  font=("", 10, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        row = ttk.Frame(self.form)
        row.pack(fill="x", padx=10)
        lb = tk.Listbox(row, height=5, exportselection=False, relief="flat", borderwidth=0,
                        background=pal["field"], foreground=pal["text"], activestyle="none",
                        selectbackground=pal["accent"], selectforeground=pal["accent_fg"],
                        highlightthickness=1, highlightbackground=pal["border"], highlightcolor=pal["accent"])
        lb.pack(side="left", fill="both", expand=True)
        for o in ch.get("options", []):
            lb.insert("end", forms.option_summary(o))
        side = ttk.Frame(row)
        side.pack(side="left", fill="y", padx=(8, 0))
        ttk.Button(side, text="Add new", command=lambda: self._opt_apply(True)).pack(fill="x")
        ttk.Button(side, text="Update sel.", command=lambda: self._opt_apply(False)).pack(fill="x", pady=2)
        ttk.Button(side, text="Remove", command=self._opt_remove).pack(fill="x", pady=2)
        ttk.Button(side, text="Up", command=lambda: self._opt_move(-1)).pack(fill="x", pady=2)
        ttk.Button(side, text="Down", command=lambda: self._opt_move(1)).pack(fill="x", pady=2)
        ttk.Label(self.form, text="Edit the selected option below, then Update (or Add new):",
                  foreground=pal["muted"]).pack(anchor="w", padx=10, pady=(6, 0))
        ovars = {}
        og = self._render_spec(self._form_grid(), forms.CHOICE_OPTION_SPEC,
                               forms.entity_to_values(forms.CHOICE_OPTION_SPEC, {}), vars_out=ovars)
        self.opt_widgets = {"listbox": lb, "getters": og, "vars": ovars}
        lb.bind("<<ListboxSelect>>", self._opt_load)
        ttk.Button(self.form, text="Delete this choice",
                   command=lambda: self._delete_choice(idx)).pack(anchor="w", padx=10, pady=8)

    def _opt_options(self):
        return self.doc.data["choice"][self.active_choice].setdefault("options", [])

    def _opt_load(self, _evt):
        w = self.opt_widgets
        sel = w["listbox"].curselection()
        if not sel:
            return
        try:
            vals = forms.entity_to_values(forms.CHOICE_OPTION_SPEC, self._opt_options()[sel[0]])
        except ValueError as e:                   # a value no box can show: the raise left the PREVIOUS option's
            # text in the boxes with this one selected, so "Update selected" wrote it over this option, and the
            # close gate's own read of this option raised and kept the window open. Drop the selection and the
            # boxes instead, and say why; the option rides along untouched.
            w["listbox"].selection_clear(0, "end")
            vals = forms.entity_to_values(forms.CHOICE_OPTION_SPEC, {})
            self.post(f"  Option {sel[0] + 1} cannot be shown here -- {e}. Nothing was changed. "
                      f"Edit it in {Path(self.doc.path).name} by hand.")
        for k, var in w["vars"].items():
            var.set(vals.get(k, ""))

    def _opt_apply(self, append):
        w = self.opt_widgets
        try:
            opt = forms.build_entity(forms.CHOICE_OPTION_SPEC, {k: g() for k, g in w["getters"].items()})
        except ValueError as e:
            messagebox.showerror("Bad option", str(e))
            return
        if not opt.get("text"):
            messagebox.showerror("Bad option", "An option needs 'text' (the menu row shown to the player).")
            return
        opts = self._opt_options()
        sel = w["listbox"].curselection()
        if append or not sel:
            opts.append(opt)
            self._reload_opts(select=len(opts) - 1)
        else:
            opts[sel[0]] = opt
            self._reload_opts(select=sel[0])

    def _opt_remove(self):
        sel = self.opt_widgets["listbox"].curselection()
        if sel:
            self._opt_options().pop(sel[0])
            self._reload_opts()
            # the removed option is gone: blank the sub-form, or its text reads as an option waiting to be added
            for k, v in forms.entity_to_values(forms.CHOICE_OPTION_SPEC, {}).items():
                self.opt_widgets["vars"][k].set(v)

    def _opt_move(self, d):
        sel = self.opt_widgets["listbox"].curselection()
        if not sel:
            return
        i = sel[0]
        opts = self._opt_options()
        j = i + d
        if 0 <= j < len(opts):
            opts[i], opts[j] = opts[j], opts[i]
            self._reload_opts(select=j)

    def _reload_opts(self, select=None):
        lb = self.opt_widgets["listbox"]
        lb.delete(0, "end")
        for o in self._opt_options():
            lb.insert("end", forms.option_summary(o))
        if select is not None and 0 <= select < lb.size():
            lb.selection_set(select)

    def _delete_choice(self, idx):
        self.active = None
        lst = self.doc.data.get("choice", [])
        if idx < len(lst):
            lst.pop(idx)
        self._refresh_tree(reselect="choice")
        self._show("choice")

    # --------------------------------------------------------------- commit
    def _commit_active(self) -> bool:
        """Write the active form back into the doc. Returns False (and reports) on a parse error."""
        err = self._fold_form()
        if err is not None:
            messagebox.showerror("Invalid value", err)
            return False
        return True

    def _fold_form(self):
        """Fold the mounted form into the doc: ``None`` when it folded (or nothing is mounted), else the parse
        error's text, with the doc untouched. Only the values TYPED since the form mounted (the ``getters``
        snapshot) are parsed and written; an untouched key keeps the doc's own value. Re-parsing the lot made
        a value from the file that the form cannot read back -- a gateway's ``to = "the docks"`` -- an error on
        every row switch, Save, Open and New, and the close button could never close."""
        if not self.active or not self.getters:
            return None
        a = self.active
        spec = (SINGLE_SPECS.get(a["type"]) or LIST_SPECS.get(a["type"])
                or {"field": forms.FIELD_SPEC, "cutscene": forms.CUTSCENE_SPEC,
                    "choice": forms.CHOICE_SPEC}.get(a["type"], forms.CUTSCENE_SPEC))
        values = {k: g() for k, g in self.getters.items()}
        typed = [f for f in spec if f.key in values and values[f.key] != self._mounted.get(f.key)]
        if not typed:                                     # nothing typed since the mount: the doc already holds it
            return None
        try:
            entity = forms.build_entity(typed, values)
        except ValueError as e:
            return str(e)
        if "index" in a:                                  # an array-of-tables entity
            lst = self.doc.data.get(a["section"], [])
            if a["index"] < len(lst):
                _apply(lst[a["index"]], typed, entity)
        elif a["type"] == "cutscene":
            cs = forms.single_block(self.doc.data, "cutscene", create=True)   # the dispatch: block 0
            steps = cs.get("steps", [])
            _apply(cs, typed, entity)
            cs["steps"] = steps                           # keep the steps the list editor manages
        else:                                             # a single table (field/encounter/music)
            _apply(self.doc.data.setdefault(a["section"], {}), typed, entity)
        self._mounted = values                            # the doc holds these now: next time, only newer typing
        return None

    # --------------------------------------------------------------- build / check / deploy
    def _ensure_saved(self):
        if self.doc is None:
            messagebox.showinfo("No field", "Open or create a field first.")
            return False
        return self.on_save() is not False and self.doc is not None

    def on_check(self):
        if self.busy or not self._ensure_saved():
            return
        self._run(self._check)

    def _check(self):
        from ..build import FieldProject, SceneFileError, lint_logic, validate
        self.post(f"\n--- check {self.doc.path.name} ---")
        try:
            p = FieldProject.load(self.doc.path, flag_names=self._campaign_flag_names())  # resolve names
        except SceneFileError as e:            # a ValueError too: said for what it is, never as a flag name
            self.post(f"  ERROR  {e}")
            self.post(f"         ({_SCENE_FIX})")
            return
        except ValueError as e:
            self.post(f"  ERROR  flag name didn't resolve: {e}")
            self.post("         (a campaign-shared flag? open its campaign in the Campaign Editor, or define "
                      "it in a [[flag]] table / use a numeric index.)")
            return
        probs, lints = validate(p), lint_logic(p)
        for m in probs:
            self.post("  ERROR  " + m)
        for m in lints:
            self.post("  warn   " + m)
        self.post("  OK — no problems." if not (probs or lints)
                  else f"  {len(probs)} error(s), {len(lints)} warning(s)")

    def _install_target(self):
        """The live mod folder "Build to game" installs into -- ``<game>/<folder>`` with the folder from the
        documented order (``$FF9_MOD_FOLDER`` > the checkout's ``.ff9deploy.toml`` > ``FF9CustomMap``), the
        resolver the Workspace's Install to game uses (:func:`jobs.detect_game_mod`) -- or ``None`` when no
        install is found. It used to hard-code ``FF9CustomMap``, so a checkout that pinned its own folder
        still installed into the shared one. The pin is keyed on the dev checkout; an installed copy has
        none, so it reads from the CWD like the CLI verbs."""
        if self._game_mod_fn is not None:
            return self._game_mod_fn()
        return jobs.detect_game_mod(self.repo if self.has_tools else None)

    def _revert_dirs(self):
        """``(backups_dir, reverts_dir)`` for the pre-install snapshot -- the MAIN repo's ``backups/`` +
        ``tools/scroll_out/`` on a dev checkout, else the installed copy's per-user cache. The Workspace's
        own split (builddoc ``_revert_dirs``), so its Revert and Deployed-here ledger find this undo too."""
        if self.has_tools:
            return jobs.install_backups_dir(self.repo), jobs.scroll_out_dir(self.repo)
        from .. import provision
        return provision.deploy_backups_dir(), provision.deploy_reverts_dir()

    def on_build_game(self):
        if self.busy or not self._ensure_saved():
            return
        fid = (self.doc.data.get("field") or {}).get("id")
        out = self._install_target()
        if out is not None:
            shared = shared_files_note(out)
            ok = self._ask_yes_no(
                "Build to game",
                f"Install this field into the game mod folder?\n\n{out}\n\n"
                f"It is written at its real id{f' ({fid})' if fid is not None else ''}, replacing any field "
                "already installed there under that id. Other fields in the folder stay registered."
                f"{' ' + shared if shared else ''}\n\n"
                + ("The folder is backed up first, and the log names the script that undoes this."
                   if Path(out).is_dir() else
                   "The folder does not exist yet: the install creates it, and the log names the script "
                   "that removes it again."))
            if ok:
                self._run(self._build, str(out), True, note=f"This field is still being installed into {out}.")
            return
        d = filedialog.askdirectory(title="No game install found -- pick a build output folder")
        if not d:
            return
        if self._ask_yes_no("Build", f"Build this field into:\n{d}\n\nFields already registered in that "
                                     "folder stay registered. No game install was found, so this folder "
                                     "is not backed up first."):
            self._run(self._build, d, False, note=f"This field is still being built into {d}.")

    def _build(self, out, install=False):
        """Build into ``out``. Every refusal THIS editor makes happens before a byte reaches ``out``: a flag
        name that does not resolve, a field that does not validate, and (``install``) a backup that could not
        be written. An install snapshots the whole folder first (Hard-Constraint 2,
        :func:`jobs.install_snapshot`), names the undo script BEFORE the build starts writing, then builds
        with ``preserve_existing``: without it a populated folder was refused only AFTER this field's files
        were written, leaving them orphaned and unregistered. A build that stops partway (a BuildError past
        the first write -- no C# compiler for a scripted field, say) says so and names the undo again, rather
        than leaving only a traceback under a folder that may be half-written."""
        from .. import build as _build_mod
        out = Path(out)
        self.post(f"\n--- build {self.doc.path.name} -> {out} ---")
        try:
            p = _build_mod.FieldProject.load(self.doc.path, flag_names=self._campaign_flag_names())
        except _build_mod.SceneFileError as e:   # a ValueError too: said for what it is, never as a flag name
            self.post(f"INVALID: {e}  ({_SCENE_FIX})")
            return
        except ValueError as e:
            self.post(f"INVALID: flag name didn't resolve: {e}  (open its campaign, or use a [[flag]]/index)")
            return
        probs = _build_mod.validate(p)
        if probs:
            self.post("INVALID:\n  - " + "\n  - ".join(probs))
            return
        revert = None
        if install:
            # the Workspace install job's own words (editor/installjob.py), so the two front ends agree: a wait
            # on another deploy's folder lock is said as it starts, a refusal names its CAUSE (the lock, a full
            # disk, a file it may not write), and the backups kept -- never pruned -- are counted after each one
            from . import installjob
            backups_dir, reverts_dir = self._revert_dirs()
            try:
                snap, revert = jobs.install_snapshot(
                    out, backups_dir, reverts_dir, on_wait=lambda: self.post("  " + installjob.waiting_text(out)))
            except OSError as e:
                kind, sentence = installjob.refusal(e, out, backups_dir)
                self.post(f"ERROR: refused -- {sentence}")
                if kind == "space":
                    for line in installjob.kept_lines(backups_dir, out.name):
                        self.post("  " + line)
                return
            if snap is None:                              # nothing to copy: the undo REMOVES the folder again
                self.post(f"  {out} does not exist yet -- the install creates it, and its undo removes it again. "
                          f"To undo this install, run {revert}")
            else:
                self.post(f"  Backed up {out} first. To undo this install, run {revert}")
            for line in installjob.kept_lines(backups_dir, out.name):
                self.post("  " + line)
        try:
            # mod_name = the folder's own name, as tools/deploy_field.py does (a pinned folder is not
            # FF9CustomMap): the engine loads Memoria.Scripts.<FolderNames entry>.dll and no other
            info = _build_mod.build_mod([p], out, mod_name=out.name if install else "FF9CustomMap",
                                        preserve_existing=True)
        except Exception as e:                            # noqa: BLE001 -- said in the log, with the undo
            detail = str(e) if isinstance(e, _build_mod.BuildError) else traceback.format_exc()
            self.post(f"ERROR: the build stopped: {detail}")
            if revert is not None:
                self.post(f"  Nothing, or only part of this field, was written to {out}. To put the folder back "
                          f"as it was before this install, run {revert}")
            return
        self.post("OK:  " + info["dictionary"][0])
        for w in info.get("warnings", []):
            self.post("  warning: " + w)
        if revert is not None:
            for line in jobs.list_installed_folder(out, revert, backups_dir):
                self.post("  " + line)
            self.post(f"  To undo this install, run {revert}")

    def test_slot_id(self):
        """The test slot's id -- the one place this editor derives it (the label, the deploy's --id and the
        revert agree): the checkout's pinned id, else the shared 4003. The Workspace's own rule."""
        return 4003 if self.worktree_id is None else self.worktree_id

    def on_test(self):
        if self.busy or not self._ensure_saved():
            return
        tid = self.test_slot_id()
        if self._ask_yes_no("Build & Test",
                            f"Build and deploy this field to the test slot {tid} ({self.mod_folder})? "
                            "It replaces whatever is there now (reversible)."):
            # --id = the label's number, explicitly: without it deploy_field.py re-read the pin itself
            self._run(self._deploy, jobs.deploy_field_argv(self.repo, self.doc.path, field_id=tid), tid,
                      note=f"Test field {tid} is still being deployed into the {self.mod_folder} mod folder.")

    def _deploy(self, argv, tid):
        self.post(f"\n--- deploy {self.doc.path.name} -> test field {tid} ---")
        r = subprocess.run(argv, cwd=str(self.repo), capture_output=True, text=True)
        if r.stdout:
            self.post(r.stdout)
        if r.returncode:
            self.post("ERROR:\n" + (r.stderr or "(no detail)"))
        else:                              # (the test slot is no longer reached through a hut door)
            self.post(f">>> In-game: ~ -> Warp to field {tid}.")

    def on_revert(self):
        """Undo the test slot's OWN deploy, resolved now: ``revert_deploy_<id>.py`` (jobs.revert_field_argv).
        It used to be resolved once at startup to the generic ``revert_deploy.py``, which every deploy of
        every id from every worktree rewrites -- so it could undo another session's room."""
        if self.busy:
            return
        tid = self.test_slot_id()
        argv = jobs.revert_field_argv(self.repo, tid)
        if not Path(argv[-1]).is_file():
            self._log(f"Nothing to revert: no deploy of test field {tid} to undo yet.")
            return
        if self._ask_yes_no("Revert", f"Undo the last deploy to test field {tid}?"):
            self._run(self._do_revert, argv, tid,
                      note=f"Test field {tid} is still being reverted in the {self.mod_folder} mod folder.")

    def _do_revert(self, argv, tid):
        self.post(f"\n--- revert test field {tid} ---")
        r = subprocess.run(argv, cwd=str(self.repo), capture_output=True, text=True)
        self.post(r.stdout or "")
        if r.returncode:
            self.post("ERROR:\n" + (r.stderr or "(no detail)"))

    def _run(self, fn, *args, note=None):
        """Run ``fn(*args)`` on a worker thread. ``note`` says what the job is WRITING (None for a read-only
        job such as Check): closing the window while it runs asks first, because the thread is a daemon and
        dies with the window, mid-write."""
        self.busy = True
        self._job_note = note

        def work():
            try:
                fn(*args)
            except Exception:                              # noqa: BLE001
                self.post("ERROR:\n" + traceback.format_exc())
            finally:
                self.busy = False
                self._job_note = None
        threading.Thread(target=work, daemon=True).start()


def _apply(target: dict, spec, entity: dict):
    """Update ``target`` in place: clear the keys this spec owns, set the present ones, keep any others
    (so a single-file project's spatial keys and unknown future keys survive an edit). "Owns" is
    :func:`forms.owned_keys` -- a field's key plus a sibling it FOLDS into its box (a chest's ``count``),
    the Workspace's rule: clearing only the field keys left a folded ``count = 5`` beside the new item."""
    for k in forms.owned_keys(spec):
        target.pop(k, None)
    target.update(entity)


def main(path=None):
    root = tk.Tk()
    root.title("FF9 Map Kit - Field Editor")
    root.minsize(960, 600)
    root.geometry("1180x720")                    # roomy default: tree + form + the help column + pickers
    try:
        EditorApp(root, path)
    except Exception:                                      # noqa: BLE001
        messagebox.showerror("FF9 Map Kit", traceback.format_exc())
        raise
    root.mainloop()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
