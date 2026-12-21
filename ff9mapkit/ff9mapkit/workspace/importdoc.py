"""The FFIX Import document for the Workspace (Phase 6b) -- the tkinter ff9_import, folded in.

Bring content in from the real FF9 install: fork a field (Verbatim = the truest fork, the default — ships the
real script + dialogue, runs the real logic; or Re-authorable, the fidelity options as plain checkboxes),
preview fork fidelity, or read a field's dialogue / inspect a save / list fields. Every action
shells out to ``py -m ff9mapkit <cmd>`` and STREAMS into the shell's Output panel via ``run`` (the shell's
run_job). Only this view is Qt -- the argv is :func:`..editor.jobs.import_args`, the streaming + verdict
are the shell's, and the commands are the same CLI the terminal loop uses.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
    QRadioButton, QScrollArea, QVBoxLayout, QWidget,
)

from . import widgets


def _documents_home() -> Path:
    """``Documents\\Dream World IX`` -- where an installed kit's forks land (matches shell._projects_home)."""
    from PySide6.QtCore import QStandardPaths
    docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return Path(docs or Path.home() / "Documents") / "Dream World IX"


# What the chosen fork mode means, under the two radios -- it FOLLOWS the effective mode (_sync_mode), since a caption
# about Verbatim sitting under a ticked Re-authorable read as a description of the wrong one.
_MODE_HINTS = {
    True: "Ships the room's own script and dialogue whole: every NPC, door and cutscene works as in the game. "
          "From New Game a fork starts at the beginning of the story; warped to from a save, it uses that save's "
          "story progress. At its own id, Startup beat in its tree sets the moment.",
    False: "Writes the room's content as entries you can move and rewrite. NPCs whose talk runs the room's shared "
           "script go quiet, and a cutscene on entering is dropped; Preview fidelity says which.",
}


class ImportDoc(QWidget):
    """Fork-from-game + read/inspect, as a Workspace document. ``run`` = ``shell.run_job`` (streams a CLI
    job to the Output panel + posts a verdict); ``problems`` = ``shell._show_problems`` (unused here -- the
    shell-outs have only a stream + a return code, so the verdict comes from run_job)."""

    # Emitted from the find-rooms worker thread with (the install the sweep READ, a forkreport.RoomSweep or
    # an Exception) so the ~45s sweep never blocks the GUI thread; handled by _on_rooms_ready on the GUI
    # thread. The key travels WITH the result (audit :102): read again at the finish, a game folder changed
    # mid-sweep filed the old install's rooms under the new one. See on_suggest_rooms.
    _rooms_ready = Signal(object, object)

    def __init__(self, pal, kit_root, *, run, problems=None, on_forked=None, thumbs=None,
                 on_open_models=None, place_ctx=None, on_place=None):
        super().__init__()
        self.pal = pal
        # Suggested-test-rooms cache: find-rooms is a ~45s sweep with no cache of its own, so remember the
        # last RoomSweep keyed on the install path -- a second Suggest click is instant, and a changed game
        # path (a different install = different fields) invalidates it. Set on the GUI thread only.
        self._rooms_cache = None
        self._rooms_cache_key = None
        self._issued_ids = set()                       # auto fork ids handed out this session (see _fork_id)
        self._rooms_busy = False
        self._rooms_ready.connect(self._on_rooms_ready)
        self.thumbs = thumbs                           # the shell's ThumbService (field art previews); optional
        self._preview_key = None                       # the thumb key we're waiting on for the fork preview
        self._on_open_models = on_open_models          # shell callback: switch to the Models tab
        if thumbs is not None:
            thumbs.ready.connect(self._on_thumb_ready)
        self.kit = Path(kit_root)                      # `-m ff9mapkit` cwd (this worktree's package)
        # Default output base: the repo parent for a checkout; an installed copy's package dir is inside a
        # venv, so write forked projects to Documents\Dream World IX -- the same folder the New dialogs use
        # (shell._projects_home) and the tutorials name -- not buried in site-packages.
        self.proj_base = (self.kit.parent if (self.kit / "pyproject.toml").is_file()
                          else _documents_home())
        self._run = run
        self._on_forked = on_forked                    # called with the output DIR on a clean fork -> shell opens it
        self._place_ctx = place_ctx                    # shell callback: {donor field id -> open member name}
        self._on_place = on_place                      # shell callback: that member on the Editor, room in Place
        # The tab body SCROLLS: this view stacks five tall group boxes, so a short window would otherwise
        # cram/overlap them (and the inflated minimum height blocks the bottom Output dock from growing). The
        # scroll area keeps THIS widget's min height small so the dock is resizable + the boxes never collide.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        root = widgets.page_column(inner)               # the centred 860 reading column + the page rung +
        #                                                 the card rhythm. Was a bare QVBoxLayout, so these
        #                                                 cards stretched to the window (1136px at 1920).
        # The crown. The intro was already here and already correct -- it just had nothing above it, so
        # the screen's most prominent object was whatever card happened to be first.
        crown, _ = widgets.nameplate(
            "", "Import",
            "Bring content in from your real FF9 install. The usual start is to fork a "
            "single real field — everything else lives under “More ways to import”.")
        root.addWidget(crown)
        # Phase 6: FOREGROUND the simple-fork path; tuck the four other jobs (region / catalog+archive /
        # repaint / models / read) behind a disclosure, so the default Import view is one clear task.
        root.addWidget(self._fork_box())
        # Cross-tab beginner lever (ASK #12): the two expert drawers on this tab (this one + the Walk-as
        # swap below) default open in Full mode and collapsed in Guided; a live flip re-defaults them via
        # apply_guided(). "More ways to import" has no computed override -- the mode default always wins.
        # Mode read from the workspace global (forms_qt._GUIDED), not prefs, so a standalone ImportDoc in a
        # test never inherits the developer's prefs file (THE DISEASE).
        from . import forms_qt
        more = widgets.disclosure("More ways to import — region · catalog · repaint · models · read",
                                  expanded=not forms_qt._GUIDED)
        for _boxfn in (self._region_box, self._archive_box, self._repaint_box, self._models_box, self._read_box):
            more.content_layout.addWidget(_boxfn())
        self._more_import = more                        # kept so the smoke can assert it's collapsed by default
        root.addWidget(more)
        root.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        self._buttons = [self.find_btn, self.field_cards_btn, self.preview_btn, self.study_btn,
                         self.rooms_btn, self.import_btn,
                         self.dryrun_btn, self.fork_region_btn, self.catalog_btn, self.arc_btn,
                         self.rp_unpack_btn, self.rp_pack_btn,
                         self.dlg_btn, self.save_btn, self.list_btn, self.songs_btn, self.sfx_btn,
                         self.tpl_btn]

    # ------------------------------------------------------------------ fork-a-field
    def _fork_box(self):
        box = widgets.section("Fork a real field")
        v = box.content_layout
        lbl = widgets.caption("One screen of the game: its number or part of its file name (e.g. 100, grgr). A whole "
                              "area of connected screens is under More ways to import ▸ Fork a region.")
        v.addWidget(lbl)
        row = QHBoxLayout()
        self.field = QLineEdit()
        self.field.setPlaceholderText("field id or name")
        self.field.setAccessibleName("Field id or name")        # no visible label to buddy
        self.find_btn = QPushButton("Find…")
        self.find_btn.setToolTip("Pick a real FF9 field from a searchable list (id · name) — the chosen id "
                                 "fills the box above. Same catalog as ‘List fields’ under Read & inspect.")
        self.find_btn.clicked.connect(self.on_find)
        self.field_cards_btn = QPushButton("Cards…")
        self.field_cards_btn.setToolTip("Browse every real field as background-art cards, divided by "
                                        "region — a visual search when you'd recognize the room but "
                                        "don't know its name. The pick fills the box.")
        self.field_cards_btn.clicked.connect(self.on_field_cards)
        # Suggest a test room: pre-scopes the SAME picker to the best swap/demo rooms (a ~45s sweep, cached +
        # off the GUI thread). Kept OUT of the advanced Walk-as drawer (chair ruling) and beside the id box it
        # fills, so both pick-and-fill entry points sit together.
        self.rooms_btn = QPushButton("Suggest a test room…")
        self.rooms_btn.setToolTip("Searches every field for small rooms that fork cleanly (one playable character, "
                                  "a close camera; a few have two) and lets you pick one; its id fills the box. About 45 s the first "
                                  "time, then remembered.")
        self.rooms_btn.clicked.connect(self.on_suggest_rooms)
        row.addWidget(self.field, 1)
        row.addWidget(self.find_btn)
        row.addWidget(self.field_cards_btn)
        row.addWidget(self.rooms_btn)
        v.addLayout(row)
        # What a sweep that ended while you were on another tab found -- said here, under the button
        # that opens it, instead of a picker popping over whatever tab is current (audit :102).
        self.rooms_note = widgets.notice("")
        self.rooms_note.setVisible(False)
        v.addWidget(self.rooms_note)
        # the pre-fork STUDY row -- 'fork/learn from a real field's bytes BEFORE authoring' as buttons
        study = QHBoxLayout()
        self.preview_btn = QPushButton("Preview fidelity")
        self.preview_btn.setToolTip("What a fork of this field keeps and what it loses, before anything is written: "
                                    "its cast, which NPCs still talk, the story beats it checks and the story flags it "
                                    "sets. The report goes to the Output console.")
        self.preview_btn.clicked.connect(self.on_preview)
        study.addWidget(self.preview_btn)
        self.explain_chk = QCheckBox("+ explain NPC logic")
        self.explain_chk.setToolTip("With Preview fidelity: decode each NPC's talk into what it says, gives and "
                                    "runs, which shows why some NPCs keep talking only in a Verbatim fork "
                                    "(fork-report --explain).")
        study.addWidget(self.explain_chk)
        self.study_btn = QPushButton("Study logic…")
        self.study_btn.setToolTip("The field's whole .eb as a read-only, legible logic map (every entry + "
                                  "routine: dialogue, rewards, flags, warps) — study the real bytes before "
                                  "you fork. Needs the install; ~2–5 s.")
        self.study_btn.clicked.connect(self.on_study_logic)
        study.addWidget(self.study_btn)
        study.addStretch(1)
        v.addLayout(study)
        self.preview_img = QLabel()                    # the room's actual background, shown by Preview fidelity
        self.preview_img.setVisible(False)
        v.addWidget(self.preview_img)

        mode = widgets.section("Fork mode")
        mv = mode.content_layout
        # NB: radio/checkbox labels can't word-wrap, so a long label forces the whole tab's minimum width
        # (horizontal scrolling at normal window sizes). Keep them SHORT; detail goes in the wrapped hints.
        self.mode_verbatim = QRadioButton("Verbatim — the truest fork (recommended)")
        self.mode_authorable = QRadioButton("Re-authorable — editable content; you rebuild the logic (advanced)")
        self.mode_verbatim.setChecked(True)
        mv.addWidget(self.mode_verbatim)
        mv.addWidget(self.mode_authorable)
        self.mode_hint = mhint = widgets.caption(_MODE_HINTS[True])   # follows the mode (_sync_mode)
        mv.addWidget(mhint)
        self.mode_verbatim.toggled.connect(self._sync_mode)
        v.addWidget(mode)

        self.art_box = widgets.section("Background art")
        av = self.art_box.content_layout
        self.art_native = QRadioButton("Native — seamless + faithful; ANY field (recommended)")
        self.art_borrow = QRadioButton("BG-borrow — reuse the real art (fast; area ≥ 10)")
        self.art_editable = QRadioButton("Editable scene — repaintable layers (seam-prone)")
        self.art_native.setChecked(True)
        for r in (self.art_native, self.art_borrow, self.art_editable):
            av.addWidget(r)
        self.art_borrow.setToolTip("Points the fork at the game's own background art instead of copying it: fast "
                                   "and small, for fields in area 10 or above.")
        art_hint = widgets.caption("Editable scene shows seams between tiles. To repaint without them, fork Native "
                                   "and use Repaint a native fork under More ways to import.")
        av.addWidget(art_hint)
        v.addWidget(self.art_box)

        self.carry_box = widgets.section("Carry from the real field")
        cv = self.carry_box.content_layout
        self.carry_npcs = QCheckBox("NPCs && props faithfully (push/talk interactions fire)")
        self.carry_text = QCheckBox("Real dialogue, verbatim (per language)")
        self.dialogue_stubs = QCheckBox("Dialogue as editable [[npc]] stubs (to RE-AUTHOR, not carry)")
        self.save_moogle = QCheckBox("Save point — hidden Moogle + flourish (if the field has one)")
        self.carry_npcs.setChecked(True)
        self.carry_text.setChecked(True)
        cv.addWidget(self.carry_npcs)
        cv.addWidget(self.save_moogle)
        cv.addWidget(self.carry_text)
        cv.addWidget(self.dialogue_stubs)
        cv.addWidget(widgets.caption("The two dialogue options can be ticked together."))
        # --close-exits: every exit written CLOSED (blocked = true) -- walking into one turns the player back
        # instead of warping. Lives in the carry box because that box hides on a verbatim fork, exactly the
        # one mode the CLI refuses it for (a verbatim fork's exits are the donor's own script).
        self.close_exits = QCheckBox("Close every exit (the player is turned back until you open it)")
        self.close_exits.setToolTip("Writes each exit with 'Closed' ticked: walking into it, the player turns "
                                    "back instead of leaving. Untick 'Closed' on a gateway's form to open it "
                                    "once you point it somewhere.")
        cv.addWidget(self.close_exits)
        v.addWidget(self.carry_box)
        # NB: the initial _sync_mode() is deferred to the END of this method -- it now reads swap_player +
        # writes mode_chip, neither of which exists yet here.

        # Walk as (player swap): who you CONTROL in the fork, decoupled from [party] MEMBERSHIP. Applies to
        # EITHER fork mode (the CLI forces --verbatim when set), so it lives OUTSIDE the verbatim-only carry
        # box -- but it's an EXPERT knob (its own hint warns the swapped rig's scripted gestures glitch), so
        # it folds behind a collapsed disclosure, the same idiom Co-op uses for its Play-style card. The
        # comes-back rule (_sync_swap_drawer) re-opens it the moment a swap is set, so a configured swap is
        # never hidden from the person who set it. NB the 'Suggest a test room…' button stays OUT of this
        # drawer (chair ruling): it's a newcomer aid that lives with the id box above.
        from . import forms_qt                  # the workspace mode global (see the 'More ways' note above)
        self.swap_drawer = widgets.disclosure("Walk as a different character — player swap (advanced)",
                                              expanded=not forms_qt._GUIDED)
        sd = self.swap_drawer.content_layout
        swap = QHBoxLayout()
        _l_swap = QLabel("Walk as:")
        swap.addWidget(_l_swap)
        self.swap_player = QComboBox()
        _l_swap.setBuddy(self.swap_player)     # see the buddy note in coopdoc
        self.swap_player.setEditable(True)
        self.swap_player.addItems(["", "zidane", "vivi", "steiner", "garnet", "freya", "quina", "eiko",
                                   "amarant"])
        self.swap_player.setCurrentText("")
        self.swap_player.currentTextChanged.connect(self._sync_mode)   # a Walk-as FORCES verbatim -> reflect it live
        self.swap_player.currentTextChanged.connect(self._sync_swap_drawer)   # + reveal the drawer when set
        self.swap_player.setMaximumWidth(180)     # a short char-name/GEO id -- don't fill the row (a full-width
        swap.addWidget(self.swap_player)          # combo is a big wheel-scroll target in the scrolling panel)
        self.neutralize = QCheckBox("Neutralize scripted gestures")
        swap.addWidget(self.neutralize)
        swap.addStretch(1)                        # left-align the compact combo + checkbox
        sd.addLayout(swap)
        swap_hint = widgets.caption("Control a different character (a party member's name) or any model (a GEO id, "
                                    "e.g. 199 for a moogle). Forks Verbatim. In a story room the character's scripted "
                                    "gestures can glitch; Neutralize keeps them standing still.")
        sd.addWidget(swap_hint)
        v.addWidget(self.swap_drawer)

        out = QHBoxLayout()
        _l_out = QLabel("Write to:")
        out.addWidget(_l_out)
        self.out = QLineEdit(str(self.proj_base / "imported"))
        _l_out.setBuddy(self.out)
        # Each source field gets its OWN default folder (imported/<source>), re-derived as the source box
        # changes until the user types or browses a path of their own (audit H5): one shared "imported"
        # folder meant a second fork overwrote the first fork's atlas / bgx / bgi / SPS.
        self._out_auto = True
        self.out.textEdited.connect(self._out_typed)
        self.field.textChanged.connect(self._auto_out)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self.browse_out)
        out.addWidget(self.out, 1)
        out.addWidget(browse)
        v.addLayout(out)
        self.mode_chip = QLabel("")             # live 'what will ACTUALLY run' -- the mode can be forced by Walk-as
        self.mode_chip.setWordWrap(True)
        v.addWidget(self.mode_chip)
        v.addWidget(widgets.caption("The new fork's id and name — not the source field above."))
        ids = QHBoxLayout()
        _l_fid = QLabel("Field id:")
        ids.addWidget(_l_fid)
        # Blank = the next free id (:meth:`_fork_id`). It used to start at 4003 -- the Build tab's shared Test
        # slot -- so a fork deployed "at its own id" landed on the test slot, and two forks shared one id.
        self.fid = QLineEdit()
        self.fid.setPlaceholderText("auto")
        self.fid.setToolTip("Leave blank for the next id no mod folder in your install registers (from 4100, "
                            "never the shared test slot 4003), or type your own.")
        _l_fid.setBuddy(self.fid)
        self.fid.setFixedWidth(80)
        ids.addWidget(self.fid)
        _l_nm = QLabel("Name (optional):")
        ids.addWidget(_l_nm)
        self.name = QLineEdit()
        _l_nm.setBuddy(self.name)
        self.name.setFixedWidth(160)
        ids.addWidget(self.name)
        ids.addStretch(1)
        self.import_btn = QPushButton("Import field")
        self.import_btn.clicked.connect(self.on_import)
        ids.addWidget(self.import_btn)
        v.addLayout(ids)
        v.addWidget(widgets.caption(widgets.BAND_HINT))    # the same band lesson the New pickers stamp
        hint = widgets.caption("→ then deploy what you made on the Build & Deploy tab.")
        v.addWidget(hint)
        self._sync_mode()       # now swap_player + mode_chip exist: set art/carry visibility + the resolved-mode chip
        return box

    def _art(self):
        return "borrow" if self.art_borrow.isChecked() else "editable" if self.art_editable.isChecked() else "native"

    def _effective_verbatim(self):
        """What the fork will ACTUALLY be. A non-empty 'Walk as' FORCES verbatim regardless of the mode radio
        (the CLI requires --verbatim for --swap-player), so the true mode is mode_verbatim OR a swap."""
        swap = self.swap_player.currentText().strip() if hasattr(self, "swap_player") else ""
        return self.mode_verbatim.isChecked() or bool(swap)

    def _sync_mode(self, *_):
        """Keep the UI honest about what will run. Verbatim carries every NPC/prop/line + implies --native, so
        the art + carry boxes are IRRELEVANT -- HIDE them (a greyed box reads as 'blocked', a hidden one as
        'not part of this choice') + pin art to Native. Crucially this keys off EFFECTIVE verbatim (mode OR a
        Walk-as), so setting 'Walk as' visibly hides the editable scene/carry options (they won't apply) -- you
        can never pick 'Editable scene' and silently get verbatim."""
        verbatim = self._effective_verbatim()
        if hasattr(self, "mode_hint"):
            self.mode_hint.setText(_MODE_HINTS[verbatim])
        self.art_box.setVisible(not verbatim)
        self.carry_box.setVisible(not verbatim)
        if verbatim:
            self.art_native.setChecked(True)
        if hasattr(self, "mode_chip"):
            self._refresh_mode_chip()

    def _sync_swap_drawer(self, *_):
        """Comes-back rule for the player-swap drawer: the moment a 'Walk as' character is set, reveal the
        (advanced, collapsed-by-default) drawer so the configured swap is never hidden. OPEN-ONLY -- clearing
        the swap, or a manual collapse of an empty drawer, leaves it collapsed (mirrors the Co-op fold)."""
        if self.swap_player.currentText().strip():
            self.swap_drawer.toggle_button.setChecked(True)

    def apply_guided(self, guided: bool):
        """Re-default both expert drawers on this tab when the cross-tab beginner mode flips (ASK #12):
        Full opens them, Guided collapses them. The Walk-as drawer's comes-back override (a configured
        swap) keeps WINNING over the mode default, so a set swap stays visible in either mode (chair
        ruling); 'More ways to import' has no override, so the mode default always wins there."""
        swap_set = bool(self.swap_player.currentText().strip())
        self.swap_drawer.toggle_button.setChecked(swap_set or not guided)
        self._more_import.toggle_button.setChecked(not guided)

    def _refresh_mode_chip(self):
        """The live 'Will fork: …' label by the Import button -- so you SEE the resolved mode before clicking,
        and the Walk-as override is never silent."""
        swap = self.swap_player.currentText().strip()
        forced = bool(swap) and not self.mode_verbatim.isChecked()
        if self._effective_verbatim():
            txt = "Will fork: Verbatim" + (" — chosen by Walk as (the art and carry options don't apply)"
                                           if forced else "")
        else:
            txt = "Will fork: Re-authorable"
        self.mode_chip.setText(txt)
        # WAS an inline `color:{accent}` -- two bugs in one line. (a) accent-as-text measures 2.44:1 on
        # nord and 3.06 on solarized-dark: sub-AA in 6 of 8 palettes, and this is a whole sentence of
        # prose, which is exactly what accent must never be. (b) an inline hex baked from self.pal at
        # build time goes STALE on a live theme switch (the same bug the Home status had).
        # Now: muted by default; `warn` ONLY when the mode was FORCED, because that is the one branch
        # that is a real diagnostic -- the user asked for one thing and is getting another.
        self.mode_chip.setProperty("role", "muted")
        widgets.set_state(self.mode_chip, "warn" if forced else "")

    # ------------------------------------------------------------------ fork-a-region (import-chain)
    def _region_box(self):
        box = widgets.section("Fork a region  (a connected multi-field chain → one campaign)")
        v = box.content_layout
        lbl = widgets.caption("Fork a whole area at once: give one or more seed fields, or pick areas with Browse FF9 "
                              "regions…. Every field they lead to is forked into one campaign, its doors wired to each "
                              "other. Dry-run first to see what it would fork.")
        v.addWidget(lbl)
        row = QHBoxLayout()
        row.addWidget(QLabel("Seeds:"))
        self.seeds = QLineEdit()
        self.seeds.setPlaceholderText("field ids/names, comma-separated — e.g. 300  or  50,100,64")
        self._region_ids = None                  # cluster member ids from the last catalog pick (-> --ids); a
        self.seeds.textEdited.connect(self._clear_region_ids)   # hand-edit clears it (the cluster no longer applies)
        self.catalog_btn = QPushButton("Browse FF9 regions…")
        self.catalog_btn.clicked.connect(self.open_region_catalog)
        row.addWidget(self.seeds, 1)
        row.addWidget(self.catalog_btn)
        v.addLayout(row)
        self.rg_whole = QCheckBox("Whole zone — fork ALL story-state visits of each seed's zone")
        self.rg_verbatim = QCheckBox("Verbatim — real script + dialogue per member (recommended)")
        self.rg_whole.setChecked(False)          # default = the catalog region's own visit (--ids, lean + fast)
        self.rg_verbatim.setChecked(True)
        v.addWidget(self.rg_whole)
        v.addWidget(self.rg_verbatim)
        scope_hint = widgets.caption("Whole zone forks every visit of the area, not just one: more fields and ids. "
                                     "Without Verbatim, the fields fork Re-authorable.")
        v.addWidget(scope_hint)
        # Walk as (player swap) for the WHOLE chain -- the region analogue of the single-fork swap.
        rswap = QHBoxLayout()
        rswap.addWidget(QLabel("Walk as:"))
        self.rg_swap = QComboBox()
        self.rg_swap.setEditable(True)
        self.rg_swap.addItems(["", "zidane", "vivi", "steiner", "garnet", "freya", "quina", "eiko", "amarant"])
        self.rg_swap.setCurrentText("")
        self.rg_swap.setMaximumWidth(180)         # compact, like the single-fork Walk-as (don't capture wheel-scroll)
        rswap.addWidget(self.rg_swap)
        self.rg_neutralize = QCheckBox("Neutralize scripted gestures")
        rswap.addWidget(self.rg_neutralize)
        rswap.addStretch(1)
        v.addLayout(rswap)
        swap_hint = widgets.caption("Play the whole area as a different character or any model (a GEO id). Forks "
                                    "Verbatim; Neutralize keeps their scripted gestures still in cutscenes.")
        v.addWidget(swap_hint)
        out = QHBoxLayout()
        out.addWidget(QLabel("Write campaign to:"))
        self.rg_out = QLineEdit(str(self.proj_base / "campaign"))
        rbrowse = QPushButton("Browse…")
        rbrowse.clicked.connect(self.browse_region_out)
        out.addWidget(self.rg_out, 1)
        out.addWidget(rbrowse)
        v.addLayout(out)
        ids = QHBoxLayout()
        ids.addWidget(QLabel("id base:"))
        self.rg_idbase = QLineEdit()
        self.rg_idbase.setFixedWidth(70)
        self.rg_idbase.setPlaceholderText("6000")     # blank -> the CLI/.ff9deploy.toml default applies
        ids.addWidget(self.rg_idbase)
        ids.addWidget(QLabel("Name prefix:"))
        self.rg_prefix = QLineEdit()
        self.rg_prefix.setFixedWidth(110)
        self.rg_prefix.setPlaceholderText("e.g. dali_  (stacking)")
        ids.addWidget(self.rg_prefix)
        self.rg_fresh = QCheckBox("Re-allocate ids (--fresh-ids)")
        ids.addWidget(self.rg_fresh)
        ids.addStretch(1)
        v.addLayout(ids)
        collide_hint = widgets.caption("Field ids are shared by every mod folder. To keep two regions side by side, "
                                       "give each its own id base and name prefix, or the second loads to a black "
                                       "screen.")
        v.addWidget(collide_hint)
        fresh_hint = widgets.caption("Forking again into the same folder keeps the earlier fork's ids, so saves made "
                                     "in it still work. Tick Re-allocate ids only to number them afresh.")
        v.addWidget(fresh_hint)
        btns = QHBoxLayout()
        self.dryrun_btn = QPushButton("Dry-run (preview blast radius)")
        self.dryrun_btn.clicked.connect(self.on_region_dryrun)
        self.fork_region_btn = QPushButton("Fork region")
        self.fork_region_btn.setObjectName("accent")
        self.fork_region_btn.clicked.connect(self.on_fork_region)
        btns.addWidget(self.dryrun_btn)
        btns.addStretch(1)
        btns.addWidget(self.fork_region_btn)
        v.addLayout(btns)
        hint = widgets.caption("→ then open the campaign on the Build & Deploy tab to compile + deploy the whole chain.")
        v.addWidget(hint)
        return box

    def _clear_region_ids(self, *_a):
        """A hand-edit of the Seeds box drops the catalog cluster (its member ids no longer describe the seeds),
        so the fork falls back to whole-zone for the typed seeds."""
        self._region_ids = None

    def _region_args(self, *, out):
        from ..editor import jobs
        idb = self.rg_idbase.text().strip()
        # Cluster scope (--ids) by default when a catalog region is picked; "Whole zone" overrides it, and a
        # raw typed seed (no cluster) always forks whole-zone (its safe default -- catches cutscene screens).
        whole = self.rg_whole.isChecked() or not self._region_ids
        ids = None if whole else self._region_ids
        swap = self.rg_swap.currentText().strip()
        return jobs.import_chain_args(
            self.seeds.text().strip(), out=out,
            whole_zone=whole, ids=ids, verbatim=self.rg_verbatim.isChecked() or bool(swap),
            id_base=int(idb) if idb.isdigit() else None,
            name_prefix=self.rg_prefix.text().strip() or None, fresh_ids=self.rg_fresh.isChecked(),
            swap_player=swap or None, neutralize_gestures=self.rg_neutralize.isChecked())

    def _region_swap_ok(self):
        """False (after a warning) if Neutralize is ticked with no 'Walk as' character -- the CLI rejects that."""
        if self.rg_neutralize.isChecked() and not self.rg_swap.currentText().strip():
            self._warn("Neutralize needs a character",
                       "Pick a 'Walk as' character first — Neutralize only applies with a swap.")
            return False
        return True

    # ------------------------------------------------------------------ FF9 region catalog
    def _apply_region_selection(self, arcset, keys):
        """Compose the chosen catalog regions (``refarc.compose_region_fork``) into the Fork-a-region box:
        seeds (one region, or several composed into one campaign) + a suggested name prefix. Returns the seeds
        string. Dialog-free so it's headlessly testable."""
        from .. import refarc as RA
        seeds, prefix, _n = RA.compose_region_fork(arcset, keys)
        self.seeds.setText(seeds)
        self._region_ids = RA.compose_region_ids(arcset, keys)   # the picked visit(s)' ids -> --ids (lean fork)
        self.rg_prefix.setText(prefix)      # ALWAYS (a composed multi-region pick clears a stale single-region tag)
        self.seeds.setFocus()
        return seeds

    def open_region_catalog(self):
        """A pickable catalog of FF9's forkable regions (refarc's ``reference_arcs.toml``). Check ONE region to
        fork it alone, or SEVERAL to compose their seeds into ONE campaign; 'Use selected' fills the Fork-a-
        region box. Replaces the old New-Journey 'FF9 reference arc' (which scaffolded an incomplete multi-
        campaign disc-1 journey) with a region-fork scaffold."""
        from .. import refarc as RA
        try:
            arcset = RA.load_region_catalog()
        except Exception as e:                          # noqa: BLE001
            return self._warn("Region catalog", f"Couldn't load the FF9 region catalog: {e}")
        dlg = QDialog(self)
        dlg.setWindowTitle("Fork FF9 regions")
        lay = QVBoxLayout(dlg)
        intro = widgets.caption(f"<b>{arcset.title}</b> — tick one region to fork it alone, or several to fork them "
                                "into one campaign. Use selected fills the Fork a region box; check its id base and "
                                "name prefix, then Dry-run or Fork.")
        lay.addWidget(intro)
        lst = widgets.region_catalog_list(arcset, show_counts=True)
        lay.addWidget(lst)
        def _set_all(checked):
            state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            for i in range(lst.count()):
                it = lst.item(i)
                if it.flags() & Qt.ItemFlag.ItemIsEnabled:
                    it.setCheckState(state)
        selrow = QHBoxLayout()
        sel_all = QPushButton("Select all")
        sel_all.clicked.connect(lambda: _set_all(True))
        sel_none = QPushButton("Select none")
        sel_none.clicked.connect(lambda: _set_all(False))
        selrow.addWidget(sel_all)
        selrow.addWidget(sel_none)
        selrow.addStretch(1)
        lay.addLayout(selrow)
        foot = widgets.caption("Each region is one visit of a place in the story (a later visit is a region of its "
                               "own); Whole zone on the Fork box takes every visit. A region's story beat isn't set "
                               "here: after forking, set Startup beat in each field's tree.")
        lay.addWidget(foot)
        bb = QDialogButtonBox()
        bb.addButton("Use selected", QDialogButtonBox.ButtonRole.AcceptRole)
        bb.addButton(QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        # Unsized, this opened 385x409: 6 of the regions visible behind TWO scrollbars. The catalog IS
        # the content -- show it (every row full-width, up to 14 rows before the list scrolls).
        widgets.fit_dialog(dlg, ch=78, list_rows=14)
        keys = widgets.exec_and_free(dlg, lambda: [lst.item(i).data(Qt.ItemDataRole.UserRole)
                                                   for i in range(lst.count())
                                                   if lst.item(i).checkState() == Qt.CheckState.Checked])
        if keys is None:                               # cancelled
            return
        if not keys:
            return self._warn("No region", "Check at least one region to fork (or Cancel).")
        self._apply_region_selection(arcset, keys)

    # ------------------------------------------------------------------ read & inspect
    def _read_box(self):
        box = widgets.section("Read & inspect  (read-only / maintenance)")
        v = box.content_layout
        dlg = QHBoxLayout()
        dlg.addWidget(QLabel("Dialogue of field:"))
        self.dlg_field = QLineEdit()
        self.dlg_field.setFixedWidth(150)
        dlg.addWidget(self.dlg_field)
        dlg.addWidget(QLabel("Lang:"))
        self.dlg_lang = QComboBox()
        self.dlg_lang.addItems(["us", "uk", "fr", "gr", "it", "es", "jp"])
        dlg.addWidget(self.dlg_lang)
        self.dlg_btn = QPushButton("View dialogue")
        self.dlg_btn.clicked.connect(self.on_view_dialogue)
        dlg.addWidget(self.dlg_btn)
        dlg.addStretch(1)
        v.addLayout(dlg)

        sav = QHBoxLayout()
        sav.addWidget(QLabel("Inspect save:"))
        self.save_path = QLineEdit()
        self.save_path.setPlaceholderText("SavedData_ww.dat, a Memoria extra-save, or a save JSON")
        browse_s = QPushButton("Browse…")
        browse_s.clicked.connect(self.browse_save)
        self.save_btn = QPushButton("Inspect")
        self.save_btn.clicked.connect(self.on_inspect_save)
        sav.addWidget(self.save_path, 1)
        sav.addWidget(browse_s)
        sav.addWidget(self.save_btn)
        v.addLayout(sav)

        lst = QHBoxLayout()
        lst.addWidget(QLabel("List fields, filter:"))
        self.list_filter = QLineEdit()
        self.list_filter.setFixedWidth(150)
        self.list_btn = QPushButton("List fields")
        self.list_btn.setToolTip("List the real FF9 fields matching the filter (id + name).")
        self.list_btn.clicked.connect(self.on_list_fields)
        lst.addWidget(self.list_filter)
        lst.addWidget(self.list_btn)
        self.songs_btn = QPushButton("List songs")
        self.songs_btn.setToolTip("The game's music table (song id → resource) — the ids the [music] "
                                  "section and the Editor's song picker use. First run extracts it from "
                                  "your install (slow once, then cached).")
        self.songs_btn.clicked.connect(lambda: self._kit(["music-list"], subject="List songs"))
        self.sfx_btn = QPushButton("List SFX")
        self.sfx_btn.setToolTip("The game's sound-effect table (id → resource).")
        self.sfx_btn.clicked.connect(lambda: self._kit(["sfx-list"], subject="List SFX"))
        lst.addWidget(self.songs_btn)
        lst.addWidget(self.sfx_btn)
        lst.addStretch(1)
        v.addLayout(lst)

        tpl = QHBoxLayout()
        self.tpl_btn = QPushButton("Regenerate base templates")
        self.tpl_btn.clicked.connect(self.on_templates)
        tplhint = widgets.caption("rebuild the kit's base assets from YOUR install (ships no game data)")
        tpl.addWidget(self.tpl_btn)
        tpl.addWidget(tplhint, 1)
        v.addLayout(tpl)
        return box

    # ------------------------------------------------------------------ import-all archive
    def _archive_box(self):
        """`ff9mapkit import-all` — the whole-game (or one-zone) Blender-ready reference archive: the
        on-disk source of truth you copy field folders out of."""
        box = widgets.section("Reference archive  (import-all — every field, foldered)")
        v = box.content_layout
        lbl = widgets.caption("Copies every field (or one zone's) into <out>/<ZONE>/<FBG>/ to browse and copy from: "
                              "camera, walkmesh and background by default, full repaintable scenes if ticked. For "
                              "browsing only; to play an area, use Fork a region.")
        lbl.setToolTip("The archive's fields are not forks: nothing is wired together or deployable. Fork a region "
                       "(or New Journey ▸ Multi-campaign arc ▸ Pick FF9 regions…) forks real fields and wires their "
                       "doors into one campaign you can deploy.")
        v.addWidget(lbl)
        row = QHBoxLayout()
        row.addWidget(QLabel("Archive root:"))
        self.arc_out = QLineEdit()
        self.arc_out.setPlaceholderText("a GITIGNORED folder — this is SE-derived art (e.g. reference/all-fields)")
        row.addWidget(self.arc_out, 1)
        ab = QPushButton("Browse…")
        ab.clicked.connect(lambda: self._pick_dir_into(self.arc_out, "Archive root (gitignored)"))
        row.addWidget(ab)
        v.addLayout(row)
        opts = QHBoxLayout()
        opts.addWidget(QLabel("Zone filter:"))
        self.arc_pattern = QLineEdit()
        self.arc_pattern.setFixedWidth(140)
        self.arc_pattern.setPlaceholderText("e.g. iccv — blank = ALL")
        self.arc_pattern.setToolTip("Only fields whose FBG folder contains this substring (a zone: iccv / "
                                    "dali / trno …). Blank imports the whole game.")
        opts.addWidget(self.arc_pattern)
        self.arc_editable = QCheckBox("Full editable scenes (bigger + slower)")
        self.arc_editable.setToolTip("Per-depth repaintable layers for art-modding a whole set at once — much larger than the lightweight default (whole-game is on the order of a few GB).")
        opts.addWidget(self.arc_editable)
        self.arc_btn = QPushButton("Build archive")
        self.arc_btn.clicked.connect(self.on_archive)
        opts.addWidget(self.arc_btn)
        opts.addStretch(1)
        v.addLayout(opts)
        hint = widgets.caption("The whole game takes seconds as is, or several minutes and a few GB with editable "
                               "scenes. Fields with no scene are listed and skipped.")
        v.addWidget(hint)
        return box

    def _pick_dir_into(self, line_edit, caption):
        d = QFileDialog.getExistingDirectory(self, caption)
        if d:
            line_edit.setText(d)

    def on_archive(self):
        out = self.arc_out.text().strip().strip('"')
        if not out:
            return self._warn("No archive root", "Pick the folder to build the archive into (keep it "
                                                 "gitignored — the art is SE-derived).")
        pat = self.arc_pattern.text().strip()
        argv = ["import-all", "--out", out] + (["--pattern", pat] if pat else ["--all"]) \
            + (["--editable"] if self.arc_editable.isChecked() else [])
        self._kit(argv, subject="Build archive",
                  ok_next=f"Archive at {out} — <ZONE>/<FBG>/ folders, each openable here or importable "
                          "in Blender (Import FF9 Field).")

    # ------------------------------------------------------------------ custom 3D models (moved)
    def _models_box(self):
        """A pointer: the model round-trip GRADUATED to its own Models tab (browser with rendered
        previews + detail + the export/import/mint/clip actions). This stub keeps the workflow
        discoverable for anyone who learned it here."""
        box = widgets.section("Custom 3D models")
        v = box.content_layout
        lbl = widgets.caption("Model browsing + the whole edit round-trip (export .glb → Blender → import / mint / "
                              "clips) moved to the Models tab — every model, with rendered previews.")
        v.addWidget(lbl)
        row = QHBoxLayout()
        self.models_tab_btn = QPushButton("Open the Models tab")
        if self._on_open_models is not None:
            self.models_tab_btn.clicked.connect(self._on_open_models)
        else:
            self.models_tab_btn.setEnabled(False)
        row.addWidget(self.models_tab_btn)
        row.addStretch(1)
        v.addLayout(row)
        return box

    # ------------------------------------------------------------------ repaint a native fork
    def _repaint_box(self):
        box = widgets.section("Repaint a native fork's art  (seamless HD round-trip)")
        v = box.content_layout
        lbl = widgets.caption("A Native fork stores its background as a packed atlas.png, which is hard to paint "
                              "directly. Unpack it into one picture per depth layer, repaint those in any editor, then "
                              "Pack them back. No game needed; the atlas changes only where you changed a layer.")
        lbl.setToolTip("Unpack writes Overlay*.png layers, the same picture the engine renders, one per depth band. "
                       "Pack writes them back into atlas.png without seams; an untouched layer leaves its tiles "
                       "byte-identical. An Editable scene fork (.bgx) is repaintable too, but shows seams.")
        v.addWidget(lbl)
        row = QHBoxLayout()
        row.addWidget(QLabel("Native project:"))
        self.rp_proj = QLineEdit()
        self.rp_proj.setPlaceholderText("the NATIVE fork folder or its .field.toml — needs scene.bgs.bytes + atlas.png")
        rb = QPushButton("Browse…")
        rb.clicked.connect(self.browse_repaint)
        row.addWidget(self.rp_proj, 1)
        row.addWidget(rb)
        v.addLayout(row)
        btns = QHBoxLayout()
        self.rp_unpack_btn = QPushButton("1. Unpack to layers")
        self.rp_unpack_btn.clicked.connect(self.on_repaint_unpack)
        self.rp_pack_btn = QPushButton("2. Pack into atlas")
        self.rp_pack_btn.setObjectName("accent")
        self.rp_pack_btn.clicked.connect(self.on_repaint_pack)
        btns.addWidget(self.rp_unpack_btn)
        btns.addStretch(1)
        btns.addWidget(self.rp_pack_btn)
        v.addLayout(btns)
        hint = widgets.caption("For Native forks only. → then deploy the fork on Build & Deploy to see the new art "
                               "in the game.")
        v.addWidget(hint)
        return box

    def browse_repaint(self):
        d = QFileDialog.getExistingDirectory(self, "The native fork project folder")
        if d:
            self.rp_proj.setText(d)

    def on_repaint_unpack(self):
        proj = self.rp_proj.text().strip()
        if not proj:
            return self._warn("No project", "Pick the native fork project folder (it has scene.bgs.bytes + "
                              "atlas.png). Forking a field above with Native art produces one.")
        self._kit(["repaint-native", str(Path(proj).resolve())], subject="Unpack repaint layers",
                  ok_next="Repaint the Overlay*.png files in the project's repaint/ folder, then Pack into atlas.")

    def on_repaint_pack(self):
        proj = self.rp_proj.text().strip()
        if not proj:
            return self._warn("No project", "Pick the native fork project folder first, then Unpack to layers.")
        self._kit(["repaint-native", str(Path(proj).resolve()), "--pack"], subject="Pack atlas",
                  ok_next="Repacked the layers into atlas.png (the old one is backed up) — deploy the project on "
                          "Build & Deploy to see the repaint in-game.")

    # ------------------------------------------------------------------ run helpers
    def _confirm(self, title, text):
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    def _warn(self, title, text):
        QMessageBox.warning(self, title, text)

    def _busy(self, b):
        for btn in self._buttons:
            btn.setEnabled(not b)

    def _kit(self, args, *, subject, ok_next="", forked=None):
        """Stream ``py -m ff9mapkit <args>`` from the kit root into the Output panel via run_job. When
        ``forked`` is the output DIR of a fork job, a clean exit fires ``on_forked`` so the shell opens the
        forked project (the Import->author handoff, instead of 'now go open it on Build & Deploy')."""
        self._busy(True)

        def _done(code):
            self._busy(False)
            if code == 0 and forked is not None and self._on_forked is not None:
                self._on_forked(forked)

        started = self._run([sys.executable, "-m", "ff9mapkit", *args], cwd=self.kit, subject=subject,
                            ok_headline=f"{subject} — done", ok_next=ok_next,
                            fail_hint="See the Output panel (importing needs UnityPy + your FF9 install).",
                            on_finished=_done)
        if not started:
            self._busy(False)                          # a job was already running; nothing started

    # ------------------------------------------------------------------ actions
    def browse_out(self):
        d = QFileDialog.getExistingDirectory(self, "Folder to write the imported field into")
        if d:
            self._out_auto = False
            self.out.setText(d)

    def _out_typed(self, _text):
        self._out_auto = False                         # a path the user chose is never re-derived under them

    @staticmethod
    def _out_slug(source):
        import re
        return re.sub(r"[^A-Za-z0-9_.-]+", "_", source.strip()).strip("._")

    def _auto_out(self, source):
        if not self._out_auto:
            return
        slug = self._out_slug(source)
        base = self.proj_base / "imported"
        self.out.setText(str(base / slug if slug else base))

    @staticmethod
    def _existing_fork(out):
        """A project file already in ``out`` (its ``*.toml``), or None. Importing there overwrites it."""
        d = Path(out)
        if not d.is_dir():
            return None
        return next(iter(sorted(d.glob("*.toml"))), None)

    def browse_save(self):
        f, _ = QFileDialog.getOpenFileName(self, "A save file (SavedData_ww.dat / extra-save / JSON)")
        if f:
            self.save_path.setText(f)

    def browse_region_out(self):
        d = QFileDialog.getExistingDirectory(self, "Folder to write the campaign into")
        if d:
            self.rg_out.setText(d)

    def on_region_dryrun(self):
        if not self.seeds.text().strip():
            return self._warn("No seeds", "Enter one or more seed field ids/names to preview the region fork.")
        if not self._region_swap_ok():
            return
        self._kit(self._region_args(out=None), subject="Region dry-run",
                  ok_next="Review the BLAST RADIUS + any under-forked zones, then Fork region.")

    def on_fork_region(self):
        seeds = self.seeds.text().strip()
        if not seeds:
            return self._warn("No seeds", "Enter one or more seed field ids/names (an id, or an FBG substring).")
        out = self.rg_out.text().strip()
        if not out:
            return self._warn("No output folder", "Pick a folder to write the campaign into.")
        if not self._region_swap_ok():
            return
        idb = self.rg_idbase.text().strip()
        if idb and not idb.isdigit():
            return self._warn("Bad id base", "id base must be a number (e.g. 6000) — or blank for the default.")
        Path(out).mkdir(parents=True, exist_ok=True)
        self._kit(self._region_args(out=str(Path(out).resolve())), subject=f"Fork region {seeds}",
                  forked=str(Path(out).resolve()),
                  ok_next=f"Forked the chain to {out} — it opens automatically here. Then Build & Deploy → Deploy; "
                          f"to make New Game start here, use Build & Deploy → New Game entry (point it at the entry "
                          f"id) and relaunch.")

    def on_find(self):
        """Pick a real FF9 field from the interactive catalog picker (the ``realfield`` Info-Hub kind) --
        the chosen id fills the source box, like every other lookup in the app, instead of dumping
        ``list-fields`` text to the console."""
        self._pick_realfield()

    def _pick_realfield(self, *, entries=None, title=None):
        """Open a CatalogPicker over real FF9 fields and, on a pick, ``setText`` the chosen id into the
        source box. ``entries`` pre-scopes it to a computed subset (Import's suggested test rooms); ``None``
        browses every real field via ``infohub`` (kind='realfield'). The shell's field ThumbService rides
        along so the picker can offer the region-divided card view."""
        from .forms_qt import CatalogPicker
        dlg = CatalogPicker(self, ["realfield"], self.field.text().strip(), None, self.pal,
                            want_id=True, entries=entries, field_thumbs=self.thumbs)
        if title:
            dlg.setWindowTitle(title)
        picked = widgets.exec_and_free(dlg, lambda: dlg.result)
        if picked:
            self.field.setText(picked)

    def on_field_cards(self):
        """The region-divided field card view, one click from the source box; the pick fills it.
        Cards whose room the OPEN project already forks offer 'Place content on this field'
        instead of a second fork (click-authoring §5 call site 2) — that path jumps to Place."""
        from .fieldcards import FieldCardPicker
        pm = {}
        if self._place_ctx is not None:
            try:
                pm = self._place_ctx() or {}
            except Exception:                          # noqa: BLE001 -- the map is an affordance, not a gate
                pm = {}
        dlg = FieldCardPicker(self, self.pal, self.thumbs, initial=self.field.text().strip(),
                              place_members=pm)
        place, picked = widgets.exec_and_free(dlg, lambda: (dlg.place_member, dlg.result), always=True)
        if place is not None and self._on_place is not None:
            self._on_place(place)
            return
        if picked:
            self.field.setText(picked)

    def on_suggest_rooms(self):
        """Suggest a test room: open the SAME picker pre-scoped to the best swap/demo rooms. The ranking is
        forkreport.find_rooms -- a ~45s install sweep with no cache of its own, so we run it OFF the GUI
        thread (busy affordance on the button) and cache the RoomSweep keyed on the install path (a second
        click is instant; a changed game path invalidates it). Never a console dump -- the result feeds the
        picker.

        The install is read ONCE, here: the sweep reads exactly that folder and hands its key back with the
        result (audit :102), so a game path changed mid-sweep can never file one install's rooms under
        another's."""
        key = self._game_key()
        self._note_rooms("")                           # the author is here and asking: the note has been read
        if self._rooms_cache is not None and self._rooms_cache_key == key:
            return self._open_rooms_picker(self._rooms_cache)   # cached -> instant
        if self._rooms_busy:
            return
        self._rooms_busy = True
        self.rooms_btn.setEnabled(False)
        self.rooms_btn.setText("Sweeping fields… (~45 s)")

        def _work():
            try:
                # the sweep is resolved HERE, inside the try: a failure to import it is an answer like
                # any other (said, the button restored). Resolved in the click, after the busy state
                # was set, it escaped the slot and left the button disabled for the session
                res = self._find_rooms_fn()(game=key or None)   # the install the key names, never a re-resolve
            except Exception as e:                     # noqa: BLE001 -- no install / UnityPy -> surfaced below
                res = e
            try:
                self._rooms_ready.emit(key, res)       # back to the GUI thread, WITH the key it was for
            except RuntimeError:
                pass                                   # the doc's C++ object was torn down mid-sweep (window
                #                                        closed during the ~45s FR.find_rooms) -> nothing to
                #                                        deliver to; a daemon-thread emit onto a deleted
                #                                        ImportDoc would otherwise raise on app-close.

        self._start_sweep(_work)

    @staticmethod
    def _find_rooms_fn():
        """The sweep itself (a seam: a test hands in its own, never the ~45 s install read)."""
        from .. import forkreport as FR
        return FR.find_rooms

    @staticmethod
    def _start_sweep(work):
        """Run ``work`` off the GUI thread (a seam: a test runs it in place)."""
        threading.Thread(target=work, name="ff9-find-rooms", daemon=True).start()

    def _is_current(self) -> bool:
        """True when this tab is the one on screen. A hidden tab's page is not visible (Qt reads the
        ancestors), so a picker is only ever opened over the Import tab itself."""
        return self.isVisible()

    def _note_rooms(self, text, state=""):
        """Say ``text`` under the Suggest button ('' hides the line)."""
        self.rooms_note.setText(text)
        widgets.set_state(self.rooms_note, state)
        self.rooms_note.setVisible(bool(text))

    def _on_rooms_ready(self, key, res):
        """GUI-thread handler for the find-rooms worker: restore the button, then cache + show, or warn.
        ``key`` is the install the sweep read. The picker (and an error box) opens only over THIS tab --
        a sweep that ends while the author is elsewhere is said under the Suggest button instead, and
        one click there opens it from the cache (audit :102)."""
        self._rooms_busy = False
        self.rooms_btn.setEnabled(True)
        self.rooms_btn.setText("Suggest a test room…")
        here = self._is_current()
        if isinstance(res, Exception):
            if not here:
                return self._note_rooms(
                    f"The sweep for test rooms failed: {res}. It needs your FF9 install and UnityPy — "
                    "check Settings ▸ Setup & health, then click Suggest a test room… again.", "error")
            return self._warn("Couldn't find test rooms",
                              f"{res}\n\n(Sweeping for test rooms needs your FF9 install + UnityPy — check "
                              "Settings ▸ Setup & health.)")
        self._rooms_cache = res                        # filed under the install it READ, never re-resolved
        self._rooms_cache_key = key
        if key != self._game_key():
            return self._note_rooms(
                "The game folder changed while the sweep ran, so its rooms are the old folder's. Click "
                "Suggest a test room… to sweep the folder set now.", "warn")
        if not here:
            n = len(self._room_entries(res))           # the rooms the picker will OFFER, not the raw list
            if not n:
                return self._note_rooms(
                    "The sweep finished and found no clean swap or demo rooms. Use Find… to pick any "
                    "real field.")
            return self._note_rooms(
                f"The sweep finished: {n} suggested test room{'' if n == 1 else 's'}. Click Suggest a "
                "test room… to pick one.")
        self._open_rooms_picker(res)

    @staticmethod
    def _room_entries(sweep):
        """The picker rows a RoomSweep's ranked room ids resolve to (best-first)."""
        from .. import infohub
        return infohub.realfield_entries(ids=[r.field_id for r in (getattr(sweep, "rooms", None) or [])])

    def _open_rooms_picker(self, sweep):
        """Pre-scope the real-field picker to a RoomSweep's ranked room ids (best-first)."""
        entries = self._room_entries(sweep)
        if not entries:
            return self._warn("No test rooms",
                              "The sweep found no clean swap/demo rooms — use Find… to pick any real field.")
        self._pick_realfield(entries=entries, title="Suggested test rooms")

    def _fork_id(self) -> int:
        """The id the next fork gets: the box's own value (band-checked), or -- blank -- the lowest free id
        that no mod folder in the install registers, that this tab has not already handed out this session
        (two forks made before either is deployed must not share one), and that is not the shared test slot.
        Raises ValueError (a bad typed id, or a full band) for the caller to show."""
        from .. import deploystack, pack
        typed = self.fid.text().strip()
        if typed:
            return pack.check_custom_id(typed)
        game = self._game_key()
        taken = deploystack.registered_field_ids(game) if game else set()
        fid = pack.suggest_free_field_id(taken | self._issued_ids)
        self._issued_ids.add(fid)
        return fid

    def _game_key(self):
        """The install path as the rooms-cache key (a different install = different fields). '' if unknown."""
        try:
            from .. import config
            return str(config.find_game_path(None))
        except Exception:                              # noqa: BLE001 -- no configured install -> a stable ''
            return ""

    def on_preview(self):
        field = self.field.text().strip()
        if not field:
            return self._warn("No field", "Enter a real field id or name to preview its fork fidelity.")
        self._request_preview_art(field)
        argv = ["fork-report", field] + (["--explain"] if self.explain_chk.isChecked() else [])
        self._kit(argv, subject="Fork preview",
                  ok_next="Read the fidelity report (it recommends a fork mode). Verbatim is the faithful "
                          "default — note its suggested [startup] scenario, Import, then add that beat in the "
                          "editor; or switch to Re-authorable to carry NPCs/dialogue as editable content.")

    def on_study_logic(self):
        """'Study logic…' — the doctrine ('fork/learn from a real field's bytes before authoring') as a
        click: decode the field's whole .eb into the read-only logic map, IN-PROCESS (a few seconds behind
        a wait cursor), into a scrollable dialog. Same output as `ff9mapkit logic-map <field>`."""
        field = self.field.text().strip()
        if not field:
            return self._warn("No field", "Enter a real field id or name to study its logic.")
        from PySide6.QtGui import QCursor
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            from .. import forkreport as FR
            from .. import logic_map as LM
            fid = FR.resolve_field_id(field)
            text = LM.format_logic_map(LM.logic_map(fid))
            try:
                rep = FR.analyze(fid)                  # the beat/roster analysis (.eb-only, ~50 ms)
            except Exception:                          # noqa: BLE001  (the map alone is still worth showing)
                rep = None
        except Exception as e:                         # noqa: BLE001  (no install / unknown field / bad .eb)
            QApplication.restoreOverrideCursor()
            return self._warn("Couldn't decode", f"{e}\n\n(Studying a real field needs your FF9 install + "
                                                 "UnityPy — check Settings ▸ Setup & health.)")
        QApplication.restoreOverrideCursor()
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Field logic — {field} (read-only)")
        dv = QVBoxLayout(dlg)
        hint = widgets.caption("The field's own script, decoded: every routine with the lines it shows, the items "
                               "it gives, the flags it sets and the fields it leads to. A Verbatim fork carries all "
                               "of it.")
        dv.addWidget(hint)
        self._mount_beat_strip(dv, rep)
        body = QPlainTextEdit()
        body.setReadOnly(True)
        body.setPlainText(text)
        dv.addWidget(body, 1)
        close = QPushButton("Close")
        close.clicked.connect(dlg.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        dv.addLayout(row)
        widgets.fit_dialog(dlg, ch=140, lines=34)      # a logic map you READ: wide page, real height
        widgets.exec_and_free(dlg)

    def _mount_beat_strip(self, dv, rep):
        """The BEAT SLIDER: on a rotating-cast field, scrub through the story beats the field gates on and
        watch the spawned roster change (fork-report's #13 director analysis, made visual). A static field
        gets a one-line note instead of a dead slider."""
        muted = f"color:{self.pal['muted']};"
        if rep is None:
            return
        if not rep.beat_roster:
            note = widgets.caption("The cast stays the same through the story"
                          + (f" (the room checks beats {', '.join(str(v) for v in rep.sc_gates)})" if rep.sc_gates
                             else " (the room checks no story beat)")
                          + (f" · suggested Startup beat: {rep.suggested_scenario}"
                             if rep.suggested_scenario is not None else ""))
            dv.addWidget(note)
            return
        from PySide6.QtWidgets import QSlider
        rows = sorted(rep.beat_roster, key=lambda r: r[0])
        strip = widgets.section("Who appears at each story beat  (drag to move through the story)")
        sv = strip.content_layout
        srow = QHBoxLayout()
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setAccessibleName("Story beat (ScenarioCounter)")   # a slider is a real Tab stop
        slider.setRange(0, len(rows) - 1)
        slider.setPageStep(1)
        slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        slider.setTickInterval(1)
        srow.addWidget(slider, 1)
        sv.addLayout(srow)
        beat_lbl = QLabel("")
        beat_lbl.setTextFormat(Qt.TextFormat.RichText)
        beat_lbl.setWordWrap(True)
        sv.addWidget(beat_lbl)

        def show(ix):
            bv, nm, entries = rows[ix]
            where = nm[1] if nm else "?"
            names = ", ".join((n[4:] if n.startswith("GEO_") else n) + (" *" if d else "")
                              for _s, n, d in entries) or "(no carried cast)"
            tags = []
            if bv == 0:
                tags.append("scenario-zero baseline")
            if rep.suggested_scenario == bv:
                tags.append("suggested [startup] beat")
            tag = f' · <span style="{muted}">{" · ".join(tags)}</span>' if tags else ""
            beat_lbl.setText(f"<b>Beat {bv}</b> — {where}{tag}<br>"
                             f'<span style="{muted}">{names}&nbsp;&nbsp;(* = a director; approximate — '
                             f"flag-gated content assumed present)</span>")

        slider.valueChanged.connect(show)
        show(0)
        dv.addWidget(strip)

    # ---- fork-preview art (SEE the room you're about to fork) ----
    def _request_preview_art(self, token):
        """Show the field's background beside the fidelity report. Numeric ids only (a name would need the
        install-side index resolved here); async + cached via the shell's ThumbService. ALWAYS resets the
        previous preview first -- stale art next to a different field's report is worse than none."""
        self._preview_key = None
        if hasattr(self, "preview_img"):
            self.preview_img.clear()
            self.preview_img.setVisible(False)
        if self.thumbs is None or not token.isdigit():
            return
        self._preview_key = f"import:{int(token)}"
        png = self.thumbs.request(self._preview_key, None, int(token))
        if png:
            self._show_preview_art(png)

    def _on_thumb_ready(self, member, png):
        if member == self._preview_key:
            self._show_preview_art(png)

    def _show_preview_art(self, png):
        from PySide6.QtGui import QPixmap
        pm = QPixmap(png)
        if pm.isNull():
            return
        self.preview_img.setPixmap(pm.scaledToWidth(300, Qt.TransformationMode.SmoothTransformation))
        self.preview_img.setVisible(True)

    def on_import(self):
        from ..editor import jobs
        field = self.field.text().strip()
        if not field:
            return self._warn("No field", "Enter a real field id or name (use Find… to look it up).")
        out = self.out.text().strip()
        if not out:
            return self._warn("No output folder", "Pick a folder to write the imported field into.")
        try:
            fid = self._fork_id()
        except ValueError as e:
            return self._warn("Bad field id", str(e))
        existing = self._existing_fork(out)
        if existing is not None and not self._confirm(
                "Overwrite a fork?",
                f"{out} already holds a project ({existing.name}).\n\nImporting here overwrites its art and "
                "files. Continue? (No: pick another folder under Write to.)"):
            return
        Path(out).mkdir(parents=True, exist_ok=True)
        swap = self.swap_player.currentText().strip()
        neutralize = self.neutralize.isChecked()
        if neutralize and not swap:
            return self._warn("Neutralize needs a character",
                              "Pick a 'Walk as' character first — Neutralize rewrites the swapped rig's "
                              "gestures, so it only applies with a swap.")
        verbatim = self.mode_verbatim.isChecked() or bool(swap)   # --swap-player forces verbatim in the CLI
        args = jobs.import_args(field, out=str(Path(out).resolve()), field_id=fid,
                                name=self.name.text().strip() or None, art=self._art(),
                                carry_npcs=self.carry_npcs.isChecked(), carry_text=self.carry_text.isChecked(),
                                dialogue_stubs=self.dialogue_stubs.isChecked(),
                                save_moogle=self.save_moogle.isChecked(), verbatim=verbatim,
                                swap_player=swap or None, neutralize_gestures=neutralize,
                                close_exits=self.close_exits.isChecked() and not verbatim)
        swapped = f", walking as {swap}" if swap else ""
        mode = "verbatim — real script + dialogue, real logic" if verbatim else "re-authorable carry"
        if self._art() == "native":                  # a native fork is repaintable -> pre-aim the repaint box at it
            self.rp_proj.setText(str(Path(out).resolve()))
        self._kit(args, subject=f"Import {field}", forked=str(Path(out).resolve()),
                  ok_next=f"Forked ({mode}{swapped}) to {out} as field {fid} — it opens automatically here; Build & Deploy is "
                          "pre-aimed at it" + ("; then select Startup beat in the tree to choose the story moment it "
                             "starts at (otherwise it uses the save's story progress, which in a New Game is the beginning)." if verbatim else "."))

    def on_view_dialogue(self):
        field = self.dlg_field.text().strip()
        if not field:
            return self._warn("No field", "Enter a real field id or name to read its dialogue.")
        self._kit(["dialogue-import", field, "--lang", self.dlg_lang.currentText()], subject="Read dialogue")

    def on_inspect_save(self):
        save = self.save_path.text().strip()
        if not save:
            return self._warn("No save", "Pick a save file to inspect.")
        self._kit(["flags-inspect", save], subject="Inspect save")

    def on_list_fields(self):
        flt = self.list_filter.text().strip()
        self._kit(["list-fields", flt] if flt else ["list-fields"], subject="List fields")

    def on_templates(self):
        if not self._confirm("Regenerate templates",
                             "Rebuild the kit's base templates from your FF9 install? "
                             "(Reads your install; writes only into the kit's data dir.)"):
            return
        self._kit(["extract-templates"], subject="Regenerate templates",
                  ok_next="Templates rebuilt from your install (ships no game data).")
