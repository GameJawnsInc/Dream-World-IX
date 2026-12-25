"""The Build & Deploy document for the Workspace (Phase 6b) -- the tkinter ff9_build_gui, folded in.

Pick a project file; its kind is auto-detected (:func:`..editor.jobs.detect_kind`) and the matching target
panel shows: a single field (test slot / install to game / build to a folder), a whole campaign
(deploy / build-only), a multi-campaign journey (dry-run playbook / one-shot deploy / re-apply links), or a
battle map (deploy + optional trigger field). **Check** validates in-process (structured Problems); **Build /
Deploy / Revert** stream through the shell's ``run_job`` into the Output panel. Only this view is Qt --
detection + argv are jobs.py, verdicts are editor.feedback, and the deploys are the same ``tools/deploy_*.py``
the CLI loop uses (the journey path = ``tools/deploy_journey.py``, the orchestrator above deploy_campaign).
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidgetItem, QMessageBox, QPushButton, QRadioButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from . import widgets
from .. import prefs
from ..editor import feedback as fb
from ..editor import jobs
from ..stamp import GAMES, MOVES

INSTALL_CAPTION = ("At the field's own id, in the mod folder players use. Other fields there are left as they are; the "
                   "folder is backed up first, so Revert undoes it.")


class BuildDoc(QWidget):
    """Build / deploy a field, campaign, journey, or battle map, as a Workspace document. ``run`` =
    ``shell.run_job`` (streams a subprocess to Output + posts a verdict); ``problems`` =
    ``shell._show_problems`` (the in-process Check verdict + problems list)."""

    def __init__(self, pal, repo_root, *, run, problems, on_coop=None, before_go=None, after_go=None, job_text=None):
        super().__init__()
        self.pal = pal
        self._on_coop = on_coop        # shell nav: switch to the Co-op tab (a quiet header cross-link)
        # Resolve the DEV repo: a repo launch passes its own root; an INSTALLED launch passes the venv dir,
        # but can still light up dev mode if $FF9_REPO (or the cwd) points at a checkout -> resolve_dev_repo.
        self.repo = jobs.resolve_dev_repo(repo_root)
        self.kit = self.repo / "ff9mapkit"             # `-m ff9mapkit build` cwd (local pkg shadows)
        self.kit_cwd = self.kit if self.kit.is_dir() else None   # None -> run_job falls back to KIT (always valid)
        # A repo checkout has the deploy scripts at <repo>/tools/; an installed copy (pip/uv/.exe) does NOT, so
        # there every field route (test slot / own id / in place), campaign/journey and New Game deploys through
        # the package CLI instead (`ff9mapkit deploy --id`, deploy-campaign, ...), undo scripts in the per-user
        # cache. Only the battle deploy still needs a checkout.
        self.has_tools = jobs.has_deploy_tools(self.repo)
        self._suppress_dest_persist = False             # True while a PROGRAMMATIC dest pick runs (restore /
        #                                                 legality fallback) -- only a user click is a pref
        self._run = run
        self._problems = problems
        # The shell's save-first hook (False refuses): Build / Deploy / Check read the file on DISK, so an
        # unsaved edit was deployed stale -- F9 saved first, these buttons did not.
        self._before_go = before_go
        # ...and its end-of-click hook: Build / Deploy has ended, whether or not a job started (the shell drops
        # the save's .bak notes a click that started nothing left queued -- shell._after_build_go)
        self._after_go = after_go
        self._job_text = job_text or (lambda: "")      # what the job that just ended printed (_stream reads why it stopped)
        self.kind = "field"
        self.invalid_reason = ""                       # why the target is kind "invalid" (jobs.detect_kind says)
        self.plan = None                               # the campaign plan when kind == "campaign"
        self.manifest = None                           # the journey manifest when kind == "journey"
        self.field_id = None
        self.field_name = None
        self.inplace_target = None                      # {donor,name,text_block,is_forest} for a verbatim fork of a real field
        self._inplace_available = False                 # in-place radio is live (a verbatim fork of a real field)
        self._inplace_autoselected_for = None            # donor id we last auto-checked In-place FOR (see _sync_inplace)
        self.hub_target = None                          # {folder} for the room that is the hub of a journeys.toml
        self.town_target = None                         # ... and for the campaign that is one
        self._shown_from = ""                           # another folder that the game shows it from (jobs.room_shown_from)
        self._own_for = ""                              # the file for which the kit picked "its own id" (see _sync_there)
        self.mod_folder, self.worktree_id = jobs.detect_deploy_target(self.repo)
        self.game_mod = jobs.detect_game_mod(self.repo)        # follows THIS checkout's .ff9deploy.toml pin
        self._build_ui()
        self._render_kind()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        # SCROLL the body: five target group boxes + the New-Game box stack tall, so a short window would
        # cram them and inflate the central minimum height (blocking the bottom Output dock from growing).
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        v = widgets.page_column(inner)                  # the centred 860 reading column + the page rung +
        #                                                 the card rhythm. Was a bare QVBoxLayout, so these
        #                                                 cards stretched to the window (1102px at 1920).
        # THE CROWN, and the answer to the study's OQ#2 ("what is under the lamp on Build & Deploy?").
        # Nothing was: this screen opened straight into "Project file:" with no title at all, six cards
        # deep, and its card titles are 11px overlines -- SMALLER than the 13px body they label. The
        # screen was not flat, it was typographically inverted. The lamp had been aimed at an empty room.
        crown, _ = widgets.nameplate("", "Build & Deploy",
                                     "Turn a project file into a playable mod folder — check it, build "
                                     "it, put it in the game.")
        v.addWidget(crown)
        if self._on_coop is not None:                   # quiet cross-link: Co-op deploys the same mod (wayfinding)
            xlink = QLabel('Playing with a friend? → <a href="coop">Co-op</a>')
            xlink.setObjectName("headerXlink")              # carries a :focus ring -- a keyboard Tab stop must show it
            xlink.setTextFormat(Qt.TextFormat.RichText)
            xlink.setProperty("role", "muted")
            xlink.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                          | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)  # a Tab stop, not mouse-only
            xlink.linkActivated.connect(lambda _=None: self._on_coop())
            v.addWidget(xlink)
        row = QHBoxLayout()
        row.addWidget(QLabel("Project file:"))
        self.path = QLineEdit()
        self.path.setAccessibleName("Project file to build or deploy")
        self.path.setPlaceholderText("a .field.toml, campaign.toml, journeys.toml, or battle.toml")
        self.path.textChanged.connect(self._on_path)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self.browse)
        row.addWidget(self.path, 1)
        row.addWidget(browse)
        v.addLayout(row)

        self.status = QLabel("Pick a field, campaign, journey, or battle file.")
        self.status.setWordWrap(True)
        self.status.setProperty("role", "muted")
        v.addWidget(self.status)

        v.addWidget(self._field_box())
        v.addWidget(self._campaign_box())
        v.addWidget(self._journey_box())
        # Phase 6: the routine deploy is field / campaign / journey (the F9 button drives these). The niche
        # battle target and the New-Game footgun (single-owner -- a wholesale campaign re-deploy WIPES it) are
        # fenced behind an Advanced drawer so they're not visually co-equal with routine deploy.
        # Cross-tab beginner lever (ASK #12): the drawer's default open/shut tracks the mode -- Guided
        # collapses it (the routine deploy stays front-and-centre), Full opens every expert drawer inline.
        # A live flip re-defaults it via apply_guided() below. builddoc has no computed auto-expand
        # override, so the mode default always wins here. The mode is read from the workspace's live global
        # (forms_qt._GUIDED, which the shell keeps synced to prefs), NOT prefs.guided() -- so a standalone
        # BuildDoc in a test never inherits the developer's prefs file (THE DISEASE).
        from . import forms_qt
        adv = widgets.disclosure("Advanced — battle deploy · where New Game starts (one mod at a time)",
                                 expanded=not forms_qt._GUIDED)
        adv.content_layout.addWidget(self._battle_box())
        adv.content_layout.addWidget(self._newgame_box())
        self._advanced = adv
        v.addWidget(adv)

        btns = QHBoxLayout()
        self.chk = QPushButton("Check logic")
        self.chk.clicked.connect(self.on_check)
        self.go = QPushButton("Build / Deploy")
        self.go.clicked.connect(self.on_go)
        self.rev = QPushButton("Revert test deploy")
        self.rev.clicked.connect(self.on_revert)
        self.pack_btn = QPushButton("Package (zip)…")
        self.pack_btn.setProperty("role", "quiet")     # the ladder's bottom rung -- see style.py
        self.pack_btn.setToolTip("Zip a BUILT mod folder into a shareable release — the last step of the "
                                 "funnel. Unzipping it next to FF9_Launcher.exe installs the mod.")
        self.pack_btn.clicked.connect(self.on_pack)
        btns.addWidget(self.chk)
        btns.addWidget(self.go)
        btns.addWidget(self.rev)
        # The stretch sits BETWEEN the build verbs and Package, not after all four -- it used to trail the
        # row, which packed four equally-filled buttons flush left with no entry point. Package is a
        # different job (ship a BUILT folder), so it belongs across the gap, quiet.
        btns.addStretch(1)
        btns.addWidget(self.pack_btn)
        v.addLayout(btns)
        v.addWidget(self._deployed_box())
        v.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        self._refresh_deployed()               # populate the ledger on open (refresh() re-scans on tab-show)
        self._refresh_newgame_status()         # and the 'New Game currently points at ...' line

    def apply_guided(self, guided: bool):
        """Re-default the Advanced drawer when the cross-tab beginner mode flips (ASK #12): Full opens it,
        Guided collapses it. Called by the shell's ``_apply_guided`` on the live Preferences/Ctrl-K flip
        (and on the Cancel-revert path). The one computed auto-expand override -- a BATTLE target (whose
        Deploy-battle box lives inside this drawer, revealed in ``_update_dest``) -- keeps WINNING over the
        mode default (chair ruling), so a battle deploy's controls never vanish in Guided mode."""
        self._advanced.toggle_button.setChecked(getattr(self, "kind", None) == "battle" or not guided)

    def _field_box(self):
        box = widgets.section("Where the field goes")
        gv = box.content_layout
        self.tg = QButtonGroup(self)
        tid = self.test_slot_id()
        # In-place: only meaningful for a verbatim fork of a REAL field -> hidden until such a project loads
        # (set_field fills the label + shows it). Placed FIRST so it reads as the preferred route for a fork.
        self.rb_inplace = QRadioButton("In-place on the real field")
        self.rb_inplace.setVisible(False)
        self.tg.addButton(self.rb_inplace)
        self.rb_inplace.toggled.connect(self._update_dest)
        self.rb_inplace.toggled.connect(lambda ch: self._persist_dest("inplace", ch))
        # SAY where the number came from: a pin in this checkout's .ff9deploy.toml renames this radio for
        # whoever launches the Workspace here (CLAUDE.md §3's costliest incident -- a session's scratch pin
        # became the owner's default slot). A number that is not the one expected must read as a pin.
        self.rb_test = QRadioButton(f"Test slot {tid}  ({'pinned in .ff9deploy.toml' if self.worktree_id is not None else 'the shared default'})")
        self.rb_test.setChecked(self.has_tools)        # installed copy: defaults to Install to game (below)
        # label = the folder NAME only; the full path lives in the tooltip. (An unwrappable radio label
        # carrying the whole install path forced the tab's minimum width past the pane -> h-scrolling.)
        # KEEP the ternary -- jobs.detect_game_mod() returns None and Path(None) raises TypeError.
        self.rb_game = QRadioButton(f"Install to game: {Path(self.game_mod).name}"
                                    if self.game_mod else "Install to game — (game install not found)")
        if self.game_mod:
            self.rb_game.setToolTip(str(self.game_mod))
        else:
            self.rb_game.setEnabled(False)
        # Own id, REVERSIBLE -- the combination the other three modes leave out (test slot = reversible but
        # overrides the id; install = the real id but a wholesale build with no revert script). Its caption
        # is filled by set_field, which knows the id (tools/deploy_field.py on a checkout, `ff9mapkit deploy --id`
        # on an installed copy -- the same package code either way).
        self.rb_own = QRadioButton("Deploy at its own id")
        self.rb_own.setEnabled(False)                  # until set_field knows the id (_sync_own_id)
        self.tg.addButton(self.rb_own)
        self.rb_own.toggled.connect(self._update_dest)
        self.rb_own.toggled.connect(lambda ch: self._persist_dest("own", ch))
        of = QHBoxLayout()
        self.rb_other = QRadioButton("Build only — to a folder:")
        self.other = QLineEdit()
        self.other.setAccessibleName("Build output folder")   # its label is the RADIO, not a QLabel
        self.other.setProperty("mono", True)                  # a path is a machine token, not prose
        ob = QPushButton("Browse…")
        ob.clicked.connect(self.browse_other)
        of.addWidget(self.rb_other)
        of.addWidget(self.other, 1)
        of.addWidget(ob)
        for rb in (self.rb_test, self.rb_game, self.rb_other):
            self.tg.addButton(rb)
            rb.toggled.connect(self._update_dest)
        # Persist a USER click on any of the four persistable modes (the squeeze law: a checked radio the
        # user toggled is a preference; a programmatic pick under _suppress_dest_persist is not).
        self.rb_test.toggled.connect(lambda ch: self._persist_dest("test", ch))
        self.rb_game.toggled.connect(lambda ch: self._persist_dest("game", ch))
        self.rb_other.toggled.connect(lambda ch: self._persist_dest("other", ch))
        self.other.textChanged.connect(self._update_dest)
        gv.addWidget(self.rb_inplace)                 # its caption is filled by set_field (donor-dependent)
        widgets.option(self.rb_test,
                       "Quick, and Revert undoes it. The field plays at this slot, not its own id: reach it "
                       "with ~ → Warp.", gv)
        widgets.option(self.rb_own,
                       "At the id your field declares. Other fields in the folder are left as they are, and "
                       "Revert undoes it.", gv)
        widgets.option(self.rb_game, INSTALL_CAPTION, gv)
        # "Build only — to a folder:" keeps its sentence: it is a FIELD LABEL for the adjacent QLineEdit,
        # not prose. Cutting it orphans the input.
        gv.addLayout(of)
        # The consequence caption its three siblings get from option(); option() can't run here because
        # rb_other already lives in `of` (its radio is the line edit's field label), so mirror option's body.
        _other_cap = "Compiles the field into a plain folder — nothing is deployed to the game."
        oc = widgets.OptionCaption(self.rb_other, _other_cap)   # on the radio's text column at any dial
        gv.addWidget(oc)
        self.rb_other.setAccessibleDescription(_other_cap)
        self.rb_other.description_label = oc
        # WAS role="accent" -- a ~140-char sentence in accent blue, the loudest thing on the card and the
        # least important. style.py documents that role as "an actionable VALUE (e.g. a deploy target)", and
        # measured, accent-as-text is sub-AA in 6 of 7 palettes (NORD 2.44:1 on surface_2). It is now a
        # short muted value line; the per-option captions above carry the explanation, and the rev tooltips
        # keep the detail. Every destination is reversible now (even Install-to-game snapshots first), so no
        # branch is a "danger" diagnostic -- the value line is uniformly muted.
        self.dest = QLabel("")
        self.dest.setWordWrap(True)
        self.dest.setProperty("role", "muted")
        self.dest.setProperty("mono", True)                   # it is all ids, folders and paths
        gv.addWidget(self.dest)
        if not self.has_tools:                         # installed: every route works (the package deploys it),
            # but the test slot is reached through the ~ debug menu, which only the Dream World IX engine bundle
            # ships -- so an installed copy still STARTS on Install to game. A default, not a user pick: never
            # persisted as a preference.
            self._set_dest_checked(self.rb_game if self.game_mod else self.rb_other)
        self.field_box = box
        return box

    def _campaign_box(self):
        box = widgets.section("Deploy campaign")
        cv = box.content_layout
        self.cg = QButtonGroup(self)
        self.rb_camp_deploy = QRadioButton("Deploy to game (reversible)")
        self.rb_camp_deploy.setChecked(True)
        self.rb_camp_build = QRadioButton("Build only — compile every member to the campaign's dist/")
        self.cg.addButton(self.rb_camp_deploy)
        self.cg.addButton(self.rb_camp_build)
        # THE THIRD LAW: a check/radio label is a NAME (widgets.option). This was a sentence, and a
        # QCheckBox does not word-wrap -- its minimumSizeHint IS the whole string, so it pins its card open.
        self.wire_newgame = QCheckBox("Wire New Game entry (experimental)")
        cv.addWidget(self.rb_camp_deploy)
        cv.addWidget(self.rb_camp_build)
        widgets.option(self.wire_newgame,
                       "New Game starts in the entry room. With Build only, the entry goes into dist/, so a "
                       "zip carries it. Off = reach the chain via a gateway, or ~ → Warp with the Dream World "
                       "IX engine.", cv)
        self.campaign_box = box
        return box

    def _journey_box(self):
        box = widgets.section("Deploy journey")
        jv = box.content_layout
        self.jg = QButtonGroup(self)
        self.rb_jour_preview = QRadioButton("Preview deploy playbook (dry-run — no game files touched)")
        self.rb_jour_preview.setChecked(True)
        self.rb_jour_apply = QRadioButton("Deploy journey to game (one-shot: campaigns → links → hub, reversible)")
        self.rb_jour_links = QRadioButton("Re-apply cross-campaign links only (after a campaign re-deploy)")
        for rb in (self.rb_jour_preview, self.rb_jour_apply, self.rb_jour_links):
            self.jg.addButton(rb)
            rb.toggled.connect(self._update_journey_hint)
            jv.addWidget(rb)
        # all of it goes into ONE mod folder, unless this is ticked (the deploy, and its preview)
        # THE THIRD LAW: a check/radio label is a NAME (widgets.option) -- this was a sentence, and a
        # QCheckBox does not word-wrap, so its minimumSizeHint pinned the card open at the full string.
        self.cb_separate = QCheckBox("A mod folder for each campaign")
        self.cb_separate.setToolTip("Off: the hub and all its stories go into one mod folder, which you can also zip for "
                                    "players.")
        widgets.option(self.cb_separate,
                       "For large forked campaigns that you want to deploy again one at a time.", jv)
        self.cb_separate.toggled.connect(self._update_journey_hint)   # the hint describes the layout
        # New-Game landing: meaningful only for the one-shot deploy and its preview (single-owner) -> disabled otherwise
        self.ng_group = widgets.section("New Game landing (one-shot deploy — one mod at a time)")
        ngv = self.ng_group.content_layout
        self.ngg = QButtonGroup(self)
        self.rb_ng_none = QRadioButton("Don't wire New Game — reach the hub via ~ → Warp")
        self.rb_ng_none.setChecked(True)
        self.rb_ng_hub = QRadioButton("Wire New Game → the hub (the player picks a story there)")
        self.rb_ng_entry = QRadioButton("Wire New Game → straight into the opening (no menu; keeps the real FMV)")
        self.rb_ng_entry.setToolTip("Single-journey arc only — a multi-journey hub has no single opening to land in.")
        for rb in (self.rb_ng_none, self.rb_ng_hub, self.rb_ng_entry):
            self.ngg.addButton(rb)
            ngv.addWidget(rb)
        self.ng_group.setEnabled(False)
        jv.addWidget(self.ng_group)
        self.journey_hint = widgets.caption("")
        jv.addWidget(self.journey_hint)
        self.journey_box = box
        return box

    def _newgame_box(self):
        # always-visible: point New Game straight at a deployed field id (the hub-less single destination).
        box = widgets.section("New Game entry  (skip the hub — land straight on a field)")
        gv = box.content_layout
        row = QHBoxLayout()
        row.addWidget(QLabel("Field id:"))
        self.newgame_id = QLineEdit()
        self.newgame_id.setProperty("mono", True)   # a field id is a machine token
        self.newgame_id.setFixedWidth(90)
        self.newgame_id.setPlaceholderText("4100")
        self.set_ng = QPushButton("Point New Game here")
        self.set_ng.clicked.connect(self.on_set_newgame)
        self.rev_ng = QPushButton("Revert New Game")
        self.rev_ng.clicked.connect(self.on_revert_newgame)
        row.addWidget(self.newgame_id)
        row.addWidget(self.set_ng)
        row.addWidget(self.rev_ng)
        row.addStretch(1)
        gv.addLayout(row)
        hint = widgets.caption("New Game starts on this field, in place of any entry set before (the opening movie "
                               "still plays). Deploy the field first, then relaunch the game to test.")
        self.set_ng.setToolTip("Writes field 70's opening script, made from the game's own, so New Game ends on this "
                               "field. One entry at a time: it replaces the current one and skips any World Hub. "
                               "Works on a clean install too. The field has to be deployed already.")
        gv.addWidget(hint)
        # A persistent read of where New Game currently lands -- so a wholesale campaign/journey deploy's
        # 'casualty' has a name here, not just in the deploy confirm. Refreshed on every tab-show + after every
        # job that can change it (jobs.newgame_entries reads the deployed field-70 overrides).
        self.newgame_status = QLabel("")
        self.newgame_status.setWordWrap(True)
        self.newgame_status.setProperty("role", "muted")
        gv.addWidget(self.newgame_status)
        self.newgame_box = box
        return box

    def _refresh_newgame_status(self):
        """Show where New Game goes: the entry the game reads, whichever mod folder has it (a hub's is in the hub's
        own), or the stock opening."""
        if hasattr(self, "newgame_status"):
            self.newgame_status.setText(jobs.newgame_status(
                jobs.newgame_entries(Path(self.game_mod).parent if self.game_mod else None)))

    def _battle_box(self):
        box = widgets.section("Deploy battle map")
        bv = box.content_layout
        # The same folder either way: a checkout's pinned test folder, or an installed copy's mod folder
        # ($FF9_MOD_FOLDER, else FF9CustomMap). Installed, the deploy runs `ff9mapkit battle-deploy` (the
        # package function tools/deploy_battle.py shims) -- it was "(dev repo only)" before the promotion.
        self.battle_dest = QLabel(self._battle_line(self.mod_folder))   # a campaign's battle goes to its rooms: _render_kind
        self.battle_dest.setProperty("role", "muted")
        bv.addWidget(self.battle_dest)
        tf = QHBoxLayout()
        tf.addWidget(QLabel("Trigger field (optional):"))
        self.trigger = QLineEdit()
        self.trigger.setProperty("mono", True)   # a field id is a machine token
        self.trigger.setFixedWidth(90)
        tf.addWidget(self.trigger)
        self.trigger_hint = widgets.caption("repoint a deployed field's encounter at this project's own scene "
                                            "(one with a Mint scene id); a plain map override ignores it.")
        tf.addWidget(self.trigger_hint, 1)
        bv.addLayout(tf)
        self.battle_box = box
        return box

    def _deployed_box(self):
        """The read side of the reversible test mod folder: every field registered there, paired with the
        per-id undo script deploy_field wrote for it, plus the folder-wide campaign / New-Game reverts.
        The single Revert button reaches only the LATEST deploy; these accumulate, so this lists them all
        with a confirm-first per-entry revert. Styled on modelsdoc._deployed_box (the proven read-inventory
        widget language)."""
        box = widgets.section("Deployed here")
        v = box.content_layout
        # five whole rows of its own font at any text size (was a fixed 170px, which cut the last row)
        self.dep_list = widgets.WholeRowList(5)
        self.dep_list.setAccessibleName("Fields deployed in this mod folder")   # no visible label to buddy
        v.addWidget(self.dep_list)
        row = QHBoxLayout()
        self.dep_refresh = QPushButton("Refresh")
        self.dep_refresh.clicked.connect(self._refresh_deployed)
        row.addWidget(self.dep_refresh)
        self.dep_revert = QPushButton("Revert selected…")
        self.dep_revert.setToolTip("Run this deploy's own undo script, restoring the field's previous "
                                   "contents in the mod folder.")
        self.dep_revert.clicked.connect(self.on_deployed_revert)
        row.addWidget(self.dep_revert)
        row.addStretch(1)
        v.addLayout(row)
        self.dep_hint = QLabel("")
        self.dep_hint.setWordWrap(True)
        self.dep_hint.setProperty("role", "muted")
        v.addWidget(self.dep_hint)
        self.deployed_box = box
        return box

    def _dep_row_label(self, r):
        base = f"field {r['id']} ({r['name']})" if r["kind"] == "field" else r["name"]
        return base if r["script"] else base + "   · no undo script"

    def _refresh_deployed(self):
        """Re-scan the reversible test mod folder's DictionaryPatch + tools/scroll_out and repaint the
        ledger. Read-only informational rows (a registration with no revert script) are non-selectable so
        Revert can only target an entry it can actually undo."""
        if not hasattr(self, "dep_list"):
            return
        dp = None
        try:
            from .. import config
            dp = config.find_game_path() / self.mod_folder / "DictionaryPatch.txt"
        except Exception:                                # noqa: BLE001 -- no install found -> no field rows
            dp = None
        # the undo scripts: tools/scroll_out on a checkout, the per-user cache on an installed copy (per-id field
        # deploys AND Install to game write there -- without it, nothing here was revertable on an installed copy)
        scroll = jobs.scroll_out_dir(self.repo) if self.has_tools else jobs.field_reverts_dir_pkg()
        # install_live: every checkout's pinned folder shares the main repo's scroll_out, so the install
        # row is THIS tab's install folder's newest undo, never another checkout's folder's
        rows = jobs.scan_deployed_reverts(dp, scroll, install_live=self.game_mod)
        self.dep_list.clear()
        for r in rows:
            it = QListWidgetItem(self._dep_row_label(r))
            it.setData(Qt.ItemDataRole.UserRole, r)
            if not r["script"]:                          # informational only -> not selectable / revertable
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.dep_list.addItem(it)
        n_undo = sum(1 for r in rows if r["script"])
        # THREE situations, three messages. The mixed case's "select one and Revert selected" is a DEAD
        # instruction when nothing is revertable -- it pointed at a button this same method disables, and
        # a worktree launch used to land every row in that state (empty scroll_out; caught by gui_snap
        # deployed:orphaned). Say what is true instead of repeating the happy path.
        if not rows:
            self.dep_hint.setText(f"Nothing registered in {self.mod_folder} yet.")
        elif n_undo == 0:
            self.dep_hint.setText(f"{len(rows)} deployed here · none has an undo script, so nothing here "
                                  "can be reverted from this tab.")
        else:
            self.dep_hint.setText(f"{len(rows)} deployed here · {n_undo} with an undo script — select one "
                                  "and Revert selected to undo it.")
        self.dep_revert.setEnabled(n_undo > 0)

    def on_deployed_revert(self):
        it = self.dep_list.currentItem()
        if it is None:
            return self._warn("Nothing selected", "Pick a deployed entry with an undo script first.")
        r = it.data(Qt.ItemDataRole.UserRole)
        if not r or not r.get("script"):
            return self._warn("No undo script", "This entry has no revert script on disk — it's "
                                                "informational only.")
        what = f"field {r['id']}" if r["kind"] == "field" else r["name"]
        script, folder = r["script"], self.mod_folder
        if r["kind"] == "install":
            # RESOLVE AT CLICK TIME. The row was painted at its last refresh; an install since -- one whose
            # backup landed and whose build failed, or another Workspace's -- armed a NEWER undo, and running
            # the cached one would restore an older state and drop every install after it.
            s = jobs.latest_install_revert(Path(script).parent, live=self.game_mod)
            if s is None:
                self._refresh_deployed()
                return self._warn("No undo script", "The Install-to-game undo script is no longer on disk, "
                                                    "so there is nothing to revert.")
            script, folder = str(s), jobs.install_revert_live(s) or self.game_mod
        if self._confirm(f"Revert {what}",
                         f"Run the undo script for {what}?\n\nThis restores the previous contents in "
                         f"{folder} (reversible deploys only)."):
            if r["kind"] == "install":
                jobs.upgrade_legacy_install_revert(script)   # the run path only (a lookup never rewrites it)
            self._busy(True)
            if not self._run([sys.executable, script], cwd=self.repo if self.has_tools else self.kit_cwd,
                             subject=f"Revert {what}",
                             ok_headline=f"Reverted {what}",
                             ok_next="Relaunch the game (or ~ → Reload field) to load the restored state.",
                             on_finished=lambda _c: (self._busy(False), self._refresh_deployed())):
                self._busy(False)                        # a job was already running; nothing started

    # ------------------------------------------------------------------ kind detection + rendering
    def crumb_label(self):
        """A short 'you are deploying X' label for the breadcrumb when the Build & Deploy tab is active --
        the detected kind + the target file name (or a no-target hint)."""
        p = self.path.text().strip().strip('"')
        kind = "cannot build" if self.kind == "invalid" else self.kind   # never the internal word "invalid"
        return f"{kind} · {Path(p).name}" if p else "no build target"

    def set_target(self, path):
        """Point the doc at a project file (the shell calls this when a campaign/field opens, so Build &
        Deploy is pre-aimed at what you're working on)."""
        self.path.setText(str(path))

    def refresh(self):
        """Re-read the current target file from disk (field id/name, campaign plan, journey manifest, ...).
        ``self.path`` only re-detects on a TEXT change, so an edit-and-Save on the SAME path (e.g. bumping a
        field's own id in the Author form) left this tab showing stale bytes until the file was re-Browse'd.
        The shell calls this when the Build & Deploy tab becomes current -- same fix as story_state's
        `_refresh_flag_names` on tab-show, so the view is current no matter the open/edit order."""
        self._on_path()
        self._refresh_deployed()               # the 'Deployed here' ledger is a live inventory -> re-scan on show
        self._refresh_newgame_status()         # so is 'New Game currently points at ...'

    def _on_path(self, _text=None):
        path = self.path.text().strip().strip('"')
        kind, payload = ("field", None)
        if path and Path(path).is_file():
            kind, payload = jobs.detect_kind(path)
        self.kind = kind
        self.invalid_reason = payload if kind == "invalid" else ""   # a broken campaign / journey / TOML file:
        #                                                     Check and Deploy say this, never run a FIELD check
        self.plan = payload if kind == "campaign" else None
        self.manifest = payload if kind == "journey" else None
        self.town_target = jobs.hub_room_target(path) if kind == "campaign" else None
        if kind == "field":
            self.field_id, self.field_name = jobs.field_id_name(path) if path else (None, None)
            self.inplace_target = jobs.field_inplace_target(path) if path else None
            self.hub_target = jobs.hub_room_target(path) if path else None
            self._shown_from = "" if self.hub_target else jobs.room_shown_from(
                self.mod_folder, self.field_id, self.field_name, path=path, repo=self.repo)
            if self.field_id is not None and not self.newgame_id.text().strip():
                self.newgame_id.setText(str(self.field_id))   # convenience: prefill the New-Game target once
        self._render_kind()

    def _render_kind(self):
        self.field_box.setVisible(self.kind == "field")
        self.campaign_box.setVisible(self.kind == "campaign")
        self.journey_box.setVisible(self.kind == "journey")
        self.battle_box.setVisible(self.kind == "battle")
        if self.kind == "battle" and hasattr(self, "_advanced"):
            self._advanced.toggle_button.setChecked(True)   # the battle box lives in the Advanced drawer -> reveal it
        self.rev.setEnabled(True)                  # default; _update_dest disables it for a field's no-undo destinations
        self.rev.setToolTip("Undo the last deploy and restore the previous state.")
        if self.kind == "campaign" and self.plan is not None:
            ids = [m.new_id for m in self.plan.members]
            rng = f"{min(ids)}-{max(ids)}" if ids else "?"
            fights = f" and {n} battle{'s' * (n != 1)}" if (n := len(self.plan.battles)) else ""
            self.status.setText(f"Campaign '{self.plan.name}': {len(self.plan.members)} fields "
                                f"(ids {rng}){fights} → {self.plan.mod_folder}")
            self.go.setText("Build / Deploy campaign")
            self.rev.setText("Revert campaign")
            self.chk.setText("Check campaign")
            self.rb_camp_deploy.setText(f"Deploy to game (reversible) → {self.plan.mod_folder}")
        elif self.kind == "journey" and self.manifest is not None:
            m = self.manifest
            hub_id = m.hub.get("id") if m.hub else None
            name = (m.hub.get("name") if m.hub else None) or Path(self.path.text().strip()).stem
            self.status.setText(f"Journey '{name}': {len(m.journeys)} journey(s), hub field {hub_id} "
                                "→ each campaign stacks into its own mod folder.")
            self.go.setText("Build / Deploy journey")
            self.rev.setText("Revert journey")
            self.chk.setText("Check journey")
            self._update_journey_hint()
        elif self.kind == "battle":
            folder = self._battle_folder()
            self.battle_dest.setText(self._battle_line(folder))
            deployed = jobs.detect_deployed_fields(folder)
            avail = ("deployed: " + ", ".join(f"{i} ({n})" for i, n in deployed) + " — ") if deployed \
                else "no fields deployed here yet — "
            # battle/deploy.py wires the trigger whenever the project MINTS a scene (scene_id + scene_name):
            # a forked scene (Fork a battle… with a scene) mints one too -- only a plain map override ignores it
            self.trigger_hint.setText(avail + "repoint a deployed field's encounter at this project's own "
                                              "scene (one with a Mint scene id) so you can fight it now; a "
                                              "plain map override ignores it.")
            self.status.setText(f"Battle map: {Path(self.path.text().strip()).name} → {folder}")
            self.go.setText("Build / Deploy battle")
            self.rev.setText("Revert battle")
            self.chk.setText("Check battle")
        elif self.kind == "invalid":                   # it is not a field: run nothing as one, say why
            self.go.setText("Build / Deploy")
            claimed = self._revert_kind()              # a campaign / journey file still undoes ITS deploy
            self.rev.setText(f"Revert {claimed}" if claimed != "invalid" else "Revert")
            self.chk.setText("Check")
            self.status.setText(f"Cannot build this file — {self.invalid_reason}")
        else:
            self.go.setText("Build / Deploy")
            self.rev.setText("Revert test deploy")
            self.chk.setText("Check logic")
            p = self.path.text().strip()
            if p and self.field_id is not None:
                self.status.setText(f"Field: {self.field_name or Path(p).stem} (its own id: {self.field_id})"
                                    f" — {Path(p).name}")
            elif p:
                self.status.setText(f"Field project: {Path(p).name}")
            else:
                self.status.setText("Pick a field, campaign, journey, or battle file.")
            self._sync_there()
            self._sync_own_id()
            self._sync_inplace()
            self._apply_saved_dest()
            self._update_dest()

    def _default_dest(self):
        """The destination of a field for which neither the user nor the file asks for another one."""
        return self.rb_test if self.has_tools else self.rb_game if self.game_mod else self.rb_other

    def _there(self) -> str:
        """The other mod folder that the game shows this room from: the hub's, or one above this tab's folder that a
        campaign or a journey was deployed into. ``""`` for any other room."""
        return (self.hub_target or {}).get("folder") or self._shown_from

    def _battle_folder(self) -> str:
        """The mod folder that the battle goes into: this tab's, or where the game has the campaign that lists it."""
        return jobs.battle_folder(self.path.text().strip().strip('"'), self.mod_folder, repo=self.repo)

    def _battle_line(self, folder) -> str:
        return f"{'Test mod folder' if self.has_tools and folder == self.mod_folder else 'Mod folder'}: {folder}"

    def _own_folder(self) -> str:
        """The mod folder a field goes into at its own id: where the game has it, when that is not this tab's."""
        return self._there() or self.mod_folder

    def _pick_own(self):
        self._own_for = self._project_path()
        self._set_dest_checked(self.rb_own)

    def _sync_there(self):
        """A room that the game has in another folder goes there, at its own id: the doors to it lead to that copy.
        Install to game would put a second one below it, which the game never shows."""
        there = self._there()
        if self._own_for and (not there or self._own_for != self._project_path()):
            if self.rb_own.isChecked():
                self._set_dest_checked(self._default_dest())  # the kit's own pick ends with the room it was for
            self._own_for = ""
        self.rb_game.setEnabled(bool(self.game_mod) and not there)
        caption = f"Not for this room: the game has it in {there}. Deploy it at its own id." if there else INSTALL_CAPTION
        self.rb_game.description_label.setText(caption)
        self.rb_game.setAccessibleDescription(caption)
        if there and self.rb_game.isChecked():
            self._pick_own()

    def _sync_own_id(self):
        """Label the own-id radio with the id the loaded field declares, and keep it selectable only when
        that id is actually known -- an unreadable/absent id would deploy nowhere meaningful. Never changes
        the selection: unlike In-place this is not a mode the kit should pick for you (installing at the
        real id is a deliberate act), so it only falls BACK when it is checked and becomes unusable."""
        known = self.field_id is not None
        self.rb_own.setText(f"Deploy at its own id {self.field_id} — reversible" if known
                            else "Deploy at its own id")
        self.rb_own.setEnabled(known)
        if not known and self.rb_own.isChecked():        # a forced fallback, not a user pick -> don't persist
            self._set_dest_checked(self._default_dest())

    def _sync_inplace(self):
        """Show/label the In-place radio for a verbatim fork of a real field, and DEFAULT to it the FIRST time
        a given donor is seen (the usual intent for such a fork -- and mandatory for a Chocobo forest, whose
        HUD is hardcoded on the donor id). Works on an installed copy too (the package deploys it).

        Only auto-CHECKS on a new donor (``_inplace_autoselected_for`` tracks the last one) -- this also runs
        from :meth:`refresh` on every Build & Deploy tab-show (so an id/name edit+Save is reflected live), and
        without the guard that re-render would silently stomp a deliberate "Install to game" pick back to
        In-place on every revisit, since the donor (and so `show`) doesn't change across such an edit."""
        t = self.inplace_target
        show = bool(t)
        self._inplace_available = show                  # the logic gate (isVisible() is unreliable off-screen / off-tab)
        self.rb_inplace.setVisible(show)
        if not show:
            self._inplace_autoselected_for = None
            if self.rb_inplace.isChecked():            # a prior fork's default -> fall back to a live option
                self._set_dest_checked(self._default_dest())
            return
        forest = " (Chocobo forest — keeps the dig HUD)" if t["is_forest"] else ""
        self.rb_inplace.setText(f"In-place on field {t['donor']} — replaces the real room in the game{forest}")
        self.rb_inplace.setToolTip(
            f"Deploys under the real field's own id {t['donor']} (text block {t['text_block']}) into "
            f"{self.mod_folder}, so the game loads this in place of the real room, keeping anything tied to its id. "
            f"Reach it the normal way, or ~ → Warp {t['donor']}. Reversible. Players reach it with their own story "
            f"progress, so leave out a Startup beat: it would rewrite their story.")
        if self._inplace_autoselected_for != t["donor"]:      # the preferred route for a fork of a real field --
            mine = prefs.deploy_dest_for(self._project_path())
            # ...unless its [startup] would rewrite every entering save's story there: then the kit never PICKS
            # in-place (the own id is where a Startup beat belongs); a user's own in-place pick still stands, warned
            if mine == "inplace" or (mine is None and not t.get("startup")):   # unless the user picked
                self._set_dest_checked(self.rb_inplace)       # another one for THIS project (S1-S3 deploy at
            self._inplace_autoselected_for = t["donor"]       # the own id); only ONCE per donor, not per render

    def _update_dest(self, *_):
        if self.kind != "field" or not hasattr(self, "rev"):
            # no Revert button yet: the installed copy's default pick (_field_box) toggles a radio while the
            # tab is still being built -- it raised AttributeError there; _render_kind paints it once built
            return
        tid = self.test_slot_id()
        own = self.field_id if self.field_id is not None else "?"
        # The Revert button NAMES the undo it runs (_revert_plan picks it from the same radios): it read "Revert
        # test deploy" on every field route, so an Install-to-game user was told to press a test-slot button.
        # Each branch resolves to a short VALUE LINE (the option's caption above already explains the mode,
        # and the rev tooltip keeps the fine print) -- say each fact exactly once. There is no longer a
        # "danger" branch: Install-to-game became reversible this wave (it snapshots the whole mod folder
        # before the write), so every destination's value line is muted -- save ONE warn: an in-place deploy of a
        # fork whose [startup] would rewrite the story of every save entering the real room (build.startup_*).
        warn = False
        if self._inplace_available and self.rb_inplace.isChecked():
            t = self.inplace_target
            # KEEP "in place" + the donor id unsplit: test_builddoc_inplace.py:58 asserts on dest.text().
            msg = f"→ in place on field {t['donor']} in {self.mod_folder} · reversible"
            if t["is_forest"]:
                msg += " · keeps the Chocobo dig HUD"
            if t.get("startup"):
                warn = True
                msg += (" · its Startup beat would rewrite the story of every save that enters: remove it, or "
                        "deploy at its own id")
            self.rev.setText("Revert in-place deploy")
            self.rev.setEnabled(True)              # the deploy writes a per-id revert script
            self.rev.setToolTip(f"Undo the last in-place deploy on field {t['donor']} (restores its previous "
                                "contents).")
        elif self.rb_test.isChecked():
            msg = f"→ field {tid} in {self.mod_folder} · reversible"
            self.rev.setText("Revert test deploy")
            self.rev.setEnabled(True)              # the test deploy writes a revert script
            self.rev.setToolTip("Undo the last test-slot deploy (restores the slot's previous contents).")
        elif self.rb_own.isChecked():
            msg = f"→ field {own} in {self._own_folder()} · reversible"
            self.rev.setText("Revert own-id deploy")
            self.rev.setEnabled(True)              # the deploy writes revert_deploy_<own id>.py
            self.rev.setToolTip(f"Undo the last deploy of field {own} (restores its previous contents).")
        elif self.rb_game.isChecked():
            where = self.game_mod or "(game install not found)"
            # Reversible now: Install-to-game snapshots the whole folder first (backup law, §2) and writes
            # revert_install_<tag>.py. Still an overwrite in the shipping folder, so the value line names that.
            msg = f"→ field {own} in {where} · overwrites (backed up — Revert undoes it)"
            self.rev.setText("Revert install")
            self.rev.setEnabled(True)
            self.rev.setToolTip(f"A direct game install overwrites field {own} in place. The whole mod "
                                "folder is backed up before the write, so Revert restores it.")
        else:
            folder = self.other.text().strip() or "(pick a folder)"
            msg = f"→ field {own} → {folder} · no game change"
            self.rev.setText("Revert")
            self.rev.setEnabled(False)             # building into a plain folder deploys nothing to revert
            self.rev.setToolTip("Builds into a plain folder — nothing was deployed to the game to revert.")
        if self.hub_target and not self.hub_target["folder"] and (self.rb_own.isChecked() or self.rb_game.isChecked()):
            warn = True                            # alone it is a menu whose every row leads to a black screen
            msg += " · this hub is not in your game yet: open the hub and deploy that, its stories come with it"
        self.dest.setText(msg)
        widgets.set_state(self.dest, "warn" if warn else "")

    # ------------------------------------------------------------------ destination persistence
    # THE SQUEEZE LAW, applied to a radio: a value the user CLICKED is a real preference; a value COMPUTED
    # under duress (a legality fallback, the installed-copy default, the restore itself) is not. So the four
    # persistable modes persist only from a user toggle, and every programmatic pick runs through
    # _set_dest_checked (which suppresses the persist). In-place is excluded entirely -- it is donor-driven
    # and auto-selects, so remembering it would fight that auto-selection (prefs.set_deploy_dest drops it too).
    def _set_dest_checked(self, rb):
        """Select a destination radio WITHOUT persisting it -- for a programmatic pick (fallback / default /
        restore), which is not a user preference."""
        self._suppress_dest_persist = True
        try:
            rb.setChecked(True)
        finally:
            self._suppress_dest_persist = False

    def _project_path(self):
        return self.path.text().strip().strip('"') if hasattr(self, "path") else ""

    def _persist_dest(self, mode, checked):
        """Remember the destination the user clicked (a checked radio, a real toggle -- not a suppressed
        programmatic pick): globally (In-place excepted, see prefs.set_deploy_dest) and for this project."""
        if checked and not self._suppress_dest_persist:
            prefs.set_deploy_dest(mode)
            if self.kind == "field":
                prefs.set_deploy_dest_for(self._project_path(), mode)

    def _apply_saved_dest(self):
        """Restore the remembered destination for a loaded field -- but only when its radio is legal and
        In-place is not auto-selecting (a verbatim fork's donor-driven route wins). Falls back legally by
        doing nothing (leaving the has_tools default / a fallback in place) when the saved mode is unusable,
        e.g. an installed copy where the test slot is disabled.

        A choice the user clicked for THIS project wins over both (prefs.deploy_dest_for)."""
        radios = {"test": self.rb_test, "own": self.rb_own, "game": self.rb_game, "other": self.rb_other}
        mine = prefs.deploy_dest_for(self._project_path()) if self.kind == "field" else None
        if mine == "inplace" and self._inplace_available:
            if not self.rb_inplace.isChecked():
                self._set_dest_checked(self.rb_inplace)
            return
        if mine in radios and radios[mine].isEnabled():
            if not radios[mine].isChecked():
                self._set_dest_checked(radios[mine])
            return
        if (self.hub_target or {}).get("folder"):
            self._pick_own()                             # the ways home lead to that id: this is where to see it
            return
        if self._inplace_available and self.rb_inplace.isChecked():
            return                                       # don't override the fork's auto-selected In-place
        mode = prefs.deploy_dest()
        if mode is None:
            return
        rb = {"test": self.rb_test, "own": self.rb_own,
              "game": self.rb_game, "other": self.rb_other}[mode]
        if rb.isEnabled() and not rb.isChecked():
            self._set_dest_checked(rb)                   # programmatic: restoring is not a fresh user choice

    def _journey_newgame_mode(self) -> str:
        """The selected New-Game landing for the one-shot deploy: ``"hub"`` / ``"entry"`` / ``"none"``."""
        if self.rb_ng_hub.isChecked():
            return "hub"
        if self.rb_ng_entry.isChecked():
            return "entry"
        return "none"

    def _update_journey_hint(self, *_):
        if self.kind != "journey":
            return
        whole = not self.rb_jour_links.isChecked()        # the preview shows the deploy that is set up here
        if self.rb_jour_preview.isChecked():
            msg = ("→ lints the manifest + prints the steps of the deploy, with the settings above. No game files are "
                   "touched — safe to run anytime; review the steps, then switch to 'Deploy journey to game'.")
        elif self.rb_jour_links.isChecked():
            msg = ("→ re-applies ONLY the cross-campaign link .eb remaps (run after a campaign re-deploy "
                   "wholesale-replaces its folder and wipes the links). The campaigns must already be deployed.")
        elif self.cb_separate.isChecked():
            msg = ("→ one-shot: each campaign → its own stacked folder, the cross-campaign links, then the hub "
                   "field — one unified revert. The folders go to the top of the game's mod list: relaunch once.")
        else:
            msg = ("→ one-shot: every campaign and the hub go into one mod folder, with the cross-campaign links — one "
                   "unified revert. The folder goes to the top of the game's mod list: relaunch once. For a change to one "
                   "room, deploy only that room.")
        self.cb_separate.setEnabled(whole)
        self.ng_group.setEnabled(whole)
        # "straight into the opening" needs a single-journey manifest (a multi-journey hub has no single opening)
        single = self.manifest is not None and len(self.manifest.journeys) == 1
        self.rb_ng_entry.setEnabled(whole and single)
        if not single and self.rb_ng_entry.isChecked():
            self.rb_ng_none.setChecked(True)
        self.journey_hint.setText(msg)

    # ------------------------------------------------------------------ pickers
    def browse(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Pick a field.toml, campaign.toml, journeys.toml, or battle.toml", self.path.text().strip(),
            "Field / campaign / journey / battle (*.toml);;All files (*)")
        if f:
            self.path.setText(f)

    def browse_other(self):
        d = QFileDialog.getExistingDirectory(self, "Output folder")
        if d:
            self.other.setText(d)
            self.rb_other.setChecked(True)

    # ------------------------------------------------------------------ helpers
    def _confirm(self, title, text):
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    def _confirm_reversible(self, title, text):
        """A REVERSIBLE deploy (the test slot / an in-place fork) skips the modal by default, so F9 is a
        true one-keystroke loop; ``prefs.confirm_reversible_deploys`` opts the confirm back IN. The no-undo
        Install-to-game and the wholesale campaign/journey deploys never route through here -- they keep
        their unconditional :meth:`_confirm`."""
        if not prefs.confirm_reversible_deploys():
            return True
        return self._confirm(title, text)

    def _warn(self, title, text):
        QMessageBox.warning(self, title, text)

    def _info(self, title, text):
        QMessageBox.information(self, title, text)

    def _require_tools(self, what):
        """Installed (non-repo) copies don't ship the deploy SCRIPTS (tools/). Show a clear, actionable
        message instead of a cryptic 'no such file' and return False; True when the repo tools are present."""
        if self.has_tools:
            return True
        self._warn(
            f"{what} needs a dev checkout",
            f"'{what}' uses the development deploy loop (the repo's tools/ + the debug-menu dev engine), which an "
            "installed copy doesn't ship.\n\n"
            "Two options:\n"
            "  - Point this Workspace at your source checkout: set the FF9_REPO environment variable to your "
            "Dream World IX repo (or launch apps\\ff9_workspace.pyw from it), then reopen.\n"
            "  - Or use the Build tab's other destinations, which all work on an installed copy.")
        return False

    def _picked(self):
        f = self.path.text().strip().strip('"')
        if not f or not Path(f).is_file():
            self._warn("No file", "Pick a .field.toml, campaign.toml, journeys.toml, or battle.toml first.")
            return None
        return f

    def _busy(self, b):
        for w in (self.chk, self.go, self.rev, self.pack_btn, self.set_ng, self.rev_ng,
                  self.dep_refresh, self.dep_revert):
            w.setEnabled(not b)

    def _revert_dirs(self):
        """(backups_dir, reverts_dir) for the Install-to-game snapshot -- the MAIN repo's ``backups/`` +
        ``tools/scroll_out/`` on a dev checkout, else the installed copy's per-user cache (Install-to-game
        works on both, so this can't assume repo tools).

        MAIN, not ``self.repo``: this snapshot IS the live install's only undo, and a Workspace launched
        from an agent worktree used to park it there, so cleaning the tree destroyed the backup while the
        game kept the install (project-ff9-worktree-parked-backups). Same rooting the deploy scripts use."""
        if self.has_tools:
            return jobs.install_backups_dir(self.repo), jobs.scroll_out_dir(self.repo)
        from .. import provision
        return provision.deploy_backups_dir(), provision.deploy_reverts_dir()

    # ------------------------------------------------------------------ Package for sharing
    def _pack_guess(self):
        """(mod_root, name) prefill for the pack dialog, per the open target kind: the staged dist/ beside
        the project file, and the REAL mod-folder name (Memoria identifies a mod by its folder name, so a
        zip must not unpack as 'dist')."""
        f = self.path.text().strip().strip('"')
        base = Path(f).parent if f else None
        if self.kind == "campaign" and self.plan is not None:
            return (base / "dist" if base else None), (self.plan.mod_folder or "FF9CustomMap")
        if self.kind == "journey" and self.manifest is not None:
            return self._hub_in_the_game()
        out = self.other.text().strip().strip('"')     # game folder -- pack THAT (the hint says so)
        if out:                                        # a field: the folder Build only wrote, under its own name
            return Path(out), Path(out).name
        if base is not None:
            # Never FF9CustomMap: a shared zip that unpacks as the player's own FF9CustomMap replaces that
            # folder's DictionaryPatch, and every field the player already had black-screens.
            return base / "dist", base.name
        return None, ""

    def _hub_in_the_game(self):
        """The same for a hub: its deploy puts all of it together in the game's folder, so that is what to zip."""
        from .. import config, deploy
        name = deploy.one_folder_of(self.manifest)
        with contextlib.suppress(config.ConfigError, OSError):
            root = Path(config.find_game_path()) / name
            if root.is_dir():
                return root, name
        return None, name

    def on_pack(self):
        """'Package (zip)…' — zip a built mod folder for sharing (`ff9mapkit pack`). A small dialog:
        the folder to zip (prefilled with the staged dist/ when one is knowable), the mod-folder name
        inside the zip, and the destination .zip."""
        guess_root, guess_name = self._pack_guess()
        dlg = QDialog(self)
        dlg.setWindowTitle("Package mod for sharing")
        v = QVBoxLayout(dlg)
        hint = widgets.caption("Zips a built mod folder, so unzipping it next to FF9_Launcher.exe installs it. "
                               "Build first, then pick the folder the build wrote.")
        hint.setToolTip("A built mod folder holds DictionaryPatch.txt and StreamingAssets/. A hub with its stories is built "
                        "in the game: deploy it first, and its folder there is the one to zip.")
        v.addWidget(hint)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Mod folder:"))
        root_edit = QLineEdit(str(guess_root) if guess_root else "")
        row1.addWidget(root_edit, 1)
        b1 = QPushButton("Browse…")

        def _pick_root():
            d = QFileDialog.getExistingDirectory(dlg, "Built mod folder (a dist/ or a deployed mod folder)")
            if d:
                root_edit.setText(d)
                _rooms_changed()
        b1.clicked.connect(_pick_root)
        row1.addWidget(b1)
        v.addLayout(row1)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Folder name in the zip:"))
        name_edit = QLineEdit(guess_name)
        name_edit.setToolTip("What Memoria.ini FolderNames will call the mod — a staged dist/ must NOT "
                             "ship as a folder literally named 'dist'.")
        row2.addWidget(name_edit, 1)
        v.addLayout(row2)
        both = QCheckBox("Make two zips: for players with and without Moguri Mod")
        v.addWidget(both)

        def _rooms_changed():
            """Offer the two zips only for a folder whose forked rooms need them; ticked, since one zip would
            look scrambled to half the players."""
            from ..deploystack import native_tile_sizes
            root = root_edit.text().strip().strip('"')
            need = bool(root) and Path(root).is_dir() and bool(native_tile_sizes(root))
            both.setEnabled(need)
            both.setChecked(need)
            both.setToolTip("The rooms you forked store their background one way for games with Moguri Mod and "
                            "another for games without, and look scrambled in the wrong one." if need else
                            "This mod has no forked room that depends on Moguri Mod, so one zip suits everyone.")
        root_edit.editingFinished.connect(_rooms_changed)
        _rooms_changed()
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText("Pack…")
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        widgets.fit_dialog(dlg, ch=84)                 # the mod-folder PATH is this form's whole subject
        got = widgets.exec_and_free(dlg, lambda: (root_edit.text().strip().strip('"'), name_edit.text().strip(),
                                                  both.isChecked()))
        if got is None:
            return
        root, name, two = got
        if not root or not Path(root).is_dir():
            self._warn("No mod folder", "Pick the BUILT mod folder to zip (run Build / Deploy first).")
            return
        from .. import pack as _pack
        try:
            _pack.require_mod_folder(root)
        except ValueError as e:
            self._warn("Not a mod folder", str(e))
            return
        warns = _pack.unfinished_mod_warnings(root)
        name = name or Path(root).name
        out, _ = QFileDialog.getSaveFileName(self, "Save the release zip as",
                                             str(Path(root).parent / f"{name}.zip"), "Zip (*.zip)")
        if not out:
            return
        stem = str(Path(out).with_suffix(""))
        share = f"{stem}-with-moguri.zip and {stem}-without-moguri.zip" if two else out
        self._stream(jobs.pack_argv(root, out, name=name, moguri="both" if two else None), cwd=self.kit_cwd,
                     subject="Package",
                     ok_headline="Packed, but check the warning before you share it" if warns
                                 else "Packed — ready to share",
                     ok_next=f"Share {share} — unzipping one next to FF9_Launcher.exe installs the mod "
                             f"(folder '{name}'; add it to Memoria.ini FolderNames AND Priorities, or the launcher "
                             f"undoes a FolderNames-only edit).")

    def _stream(self, argv, *, cwd, subject, ok_headline, ok_next="", field_id=None, then=None, always=None):
        # field_id (a real/test/own field-deploy target) rides to run_job so the shell's post-deploy spine
        # can offer a one-click Copy-warp receipt; None on build/campaign/journey (no single warp id).
        # `then` (called on a code==0 finish) chains a follow-on job -- e.g. 'Deploy & re-wire' runs the
        # New-Game re-wire after a campaign deploy succeeds. run_job's proc is NotRunning by the time
        # on_finished fires, so starting the next job here is legal. `always` runs on EVERY finish, whatever
        # the exit code -- a repaint that must follow a job which can change the disk and still fail (an
        # install whose backup landed and whose build then failed armed a new undo).
        self._busy(True)

        def _fin(code):
            self._busy(False)
            if always is not None:
                always()
            if then is not None and code == 0:
                then()
            if code != 0 and "--reflow-flags" not in argv and MOVES in self._job_text() and self._confirm(
                    subject, "Some rooms or stories would get other numbers than they had until now: the ones that saves know "
                    "them by. With those saves, a chest could fill again, a scene play again, or Continue lead into another "
                    "story. The Output lists the rooms.\n\n"
                    f"Go on with the new numbers? {self._keeping_them()}"):
                self._stream([*argv, "--reflow-flags"], cwd=cwd, subject=subject, ok_headline=ok_headline,
                             ok_next=ok_next, field_id=field_id, then=then, always=always)
        if not self._run(argv, cwd=cwd, subject=subject, ok_headline=ok_headline, ok_next=ok_next,
                         field_id=field_id, on_finished=_fin):
            self._busy(False)                          # a job was already running; nothing started

    def _keeping_them(self) -> str:
        """What to do instead of going on with other numbers, for the question that asks."""
        from .. import savenumbers
        try:
            here = GAMES in self._job_text() and savenumbers.unwritten(self.path.text().strip().strip('"'))
        except (OSError, ValueError):                    # a file that a job stopped at before it got to the numbers
            here = False
        return ("To keep the old ones, choose No. Then right-click the hub or the campaign in the tree and choose "
                "\"Write the save numbers down…\"." if here else
                "With No, nothing changes, and the Output says how to keep the old ones.")

    def _revert_kind(self):
        """The kind whose deploy Revert undoes: :attr:`kind`, or -- for an ``'invalid'`` campaign / journey
        file -- the kind it claims (``jobs.Unreadable.claimed``). That kind's revert script never reads the
        file, so a campaign.toml that broke after its deploy can still undo that deploy. ``'invalid'`` when the
        file claims nothing (it does not parse): which deploy it was is unknowable."""
        if self.kind == "invalid":
            return getattr(self.invalid_reason, "claimed", None) or "invalid"
        return self.kind

    def _refuse_invalid(self, action, *, claimed_ok=False) -> bool:
        """True -- and the reason posted to Problems -- when the target cannot be read as a project file
        (``jobs.detect_kind`` said ``'invalid'``: a campaign or journey that does not load, or a file that is
        not TOML). Check and Build / Deploy stop here; so does Revert (``claimed_ok``) only when the file does
        not even say which kind it is. Before, the file fell through to "field", and Check ran a FIELD check on
        a campaign.toml, reporting a missing [field] instead of its bad row. Re-reads the file first: one fixed
        in another editor since the tab last looked is not refused."""
        if self.kind == "invalid":
            self._on_path()
        if self.kind != "invalid" or (claimed_ok and self._revert_kind() != "invalid"):
            return False
        name = Path(self.path.text().strip().strip('"')).name
        verdict = fb.Verdict(fb.ERROR, f"{action} did not run — {name} cannot be read as a project file",
                             "Fix the file, then try again.")
        if self._problems is not None:
            self._problems(verdict, [fb.Problem(fb.ERROR, self.invalid_reason)])
        else:
            self._warn(f"{action} did not run", self.invalid_reason)
        return True

    # ------------------------------------------------------------------ Check (in-process, structured)
    def on_check(self):
        f = self._picked()
        if not f:
            return
        if self._before_go is not None and not self._before_go(f):
            return
        if self._refuse_invalid("Check"):
            return
        if self.kind == "campaign":
            self._check_campaign(f)
        elif self.kind == "journey":
            self._check_journey(f)
        elif self.kind == "battle":
            self._check_battle(f)
        else:
            self._check_field(f)

    def _verdict(self, errs, warns, *, subject, clean):
        self._problems(fb.classify(errs, warns, subject=subject, clean_headline=clean),
                       fb.problems(errs, warns))

    def _check_field(self, field):
        try:
            from ..build import FieldProject, lint_all     # every offline check, as `ff9mapkit lint` runs them
            rep = lint_all(FieldProject.load(field))
            self._verdict(list(rep.errors), list(rep.warnings), subject=f"Check {Path(field).name}",
                          clean=f"{Path(field).name} — no problems")
        except Exception as e:                         # noqa: BLE001
            self._verdict([f"{type(e).__name__}: {e}"], [], subject="Check", clean="")

    def _check_campaign(self, path):
        try:
            from ..campaign import lint_campaign, load_campaign
            from ..health import find_game
            plan = load_campaign(path)
            errs, warns = lint_campaign(plan, Path(path).parent, rooms=True, game=find_game()[0])
            self._verdict(errs, warns, subject=f"Campaign lint ({plan.name})", clean=f"{plan.name} — no problems")
        except Exception as e:                         # noqa: BLE001
            self._verdict([f"{type(e).__name__}: {e}"], [], subject="Campaign lint", clean="")

    def _check_journey(self, path):
        try:
            from ..health import find_game
            from ..journey import lint_manifest, load_journeys
            m = load_journeys(path)                     # re-load from disk (the file may have changed)
            errs, warns = lint_manifest(m, rooms=True, game=find_game()[0])
            name = (m.hub.get("name") if m.hub else None) or Path(path).stem
            self._verdict(errs, warns, subject=f"Journey lint ({name})", clean=f"{name} — no problems")
        except Exception as e:                         # noqa: BLE001
            self._verdict([f"{type(e).__name__}: {e}"], [], subject="Journey lint", clean="")

    def _check_battle(self, battle):
        try:
            from ..battle.build import BattleProject, validate_battle
            p = BattleProject.load(battle)
            self._verdict(validate_battle(p), [], subject=f"Check {Path(battle).name}",
                          clean=f"{Path(battle).name} — no problems")
        except Exception as e:                         # noqa: BLE001
            self._verdict([f"{type(e).__name__}: {e}"], [], subject="Battle check", clean="")

    # ------------------------------------------------------------------ Build / Deploy
    def on_go(self):
        f = self._picked()
        if not f:
            return
        if self._before_go is not None and not self._before_go(f):
            return
        try:
            if self._refuse_invalid("Build / Deploy"):
                return
            if self.kind == "campaign":
                self._go_campaign(f)
            elif self.kind == "journey":
                self._go_journey(f)
            elif self.kind == "battle":
                self._go_battle(f)
            else:
                self._go_field(f)
        finally:
            if self._after_go is not None:
                self._after_go()

    def _field_deploy_job(self, field, *, field_id, name=None, text_block=None, mod_folder=None, dev_argv):
        """``(argv, cwd)`` for a per-id field deploy: ``dev_argv`` (the checkout's tools/deploy_field.py, run from
        the repo) on a dev checkout, else the package's ``ff9mapkit deploy --id`` -- the same deploy code either
        way (tools/deploy_field.py is a shim over ff9mapkit.deployfield), into the folder this tab names."""
        if self.has_tools:
            return dev_argv, self.repo
        return (jobs.deploy_field_pkg_argv(field, field_id=field_id, mod_folder=mod_folder or self.mod_folder, name=name,
                                           text_block=text_block), self.kit_cwd)

    @staticmethod
    def _reach_line(reach):
        """How to see a field deploy. The id's (or, in place, the script name's) first deploy registers it, and
        the game reads registrations only at launch."""
        return f"The first time, relaunch the game, then {reach}. After that, ~ → Reload field."

    def _go_field(self, field):
        if self._inplace_available and self.rb_inplace.isChecked():
            t = self.inplace_target
            hud = "\n\nKeeps the Chocobo dig HUD (hardcoded on the real forest id)." if t["is_forest"] else ""
            if self._confirm_reversible(f"Deploy in place on field {t['donor']}",
                             f"Build and deploy this fork IN PLACE on field {t['donor']} ({self.mod_folder})? "
                             f"The engine loads it instead of the real field (reversible).{hud}"):
                argv, cwd = self._field_deploy_job(field, field_id=t["donor"], name=t["name"],
                                                   text_block=t["text_block"],
                                                   dev_argv=jobs.deploy_field_inplace_argv(self.repo, field, t))
                self._stream(argv, cwd=cwd,
                             subject=f"Deploy in place on field {t['donor']}",
                             ok_headline=f"Deployed in place on field {t['donor']} ({self.mod_folder})",
                             ok_next=self._reach_line(f"reach it the normal way, or ~ → Warp to field {t['donor']}"),
                             field_id=t["donor"])
            return
        if self.rb_test.isChecked():
            tid = self.test_slot_id()
            reach = f"~ → Warp to field {tid}"
            if self._confirm_reversible(f"Deploy to test field {tid}",
                             f"Build and deploy this field to the test slot {tid} ({self.mod_folder})? "
                             "It replaces whatever is there now (reversible)."):
                argv, cwd = self._field_deploy_job(            # the label's number, explicitly (--id)
                    field, field_id=tid, dev_argv=jobs.deploy_field_argv(self.repo, field, field_id=tid))
                self._stream(argv, cwd=cwd,
                             subject=f"Deploy to test field {tid}",
                             ok_headline=f"Deployed to test field {tid} ({self.mod_folder})",
                             ok_next=self._reach_line(reach), field_id=tid)
        elif self.rb_own.isChecked():
            own = self.field_id
            nm = self.field_name or Path(field).stem
            there = self._there()
            argv, cwd = self._field_deploy_job(field, field_id=own, name=nm, mod_folder=there,
                                               dev_argv=jobs.deploy_field_own_id_argv(self.repo, field, own, nm,
                                                                                      mod_folder=there))
            self._stream(argv, cwd=cwd,
                         subject=f"Deploy to field {own}",
                         ok_headline=f"Deployed field {own} ({self._own_folder()})",
                         ok_next=self._reach_line(f"~ → Warp to field {own}") + " Undo this deploy any time.",
                         field_id=own)
        elif self.rb_game.isChecked():
            if not self.game_mod:                      # rb_game is disabled without an install; belt-and-braces
                return self._warn("No game install", "No game install was found, so there is no mod folder "
                                                     "to install into.")
            if self._confirm("Install to game",
                             f"Build this field into the game mod folder?\n\n{self.game_mod}\n\n"
                             "Writes the field at its real id, replacing any field already installed "
                             "there under that id. Other fields in the folder stay registered.\n\n"
                             "The folder is backed up first, so you can undo this with Revert. If the "
                             "backup cannot be written, nothing is installed."):
                # HONOR THE BACKUP LAW (§2). Install-to-game is the one GUI write into the real shipping
                # folder, so the WHOLE folder is snapshotted before the build (the build rewrites the
                # folder's DictionaryPatch + patches wholesale, so a per-id write-set isn't reliable here).
                # The snapshot is the JOB'S first step (jobs.install_argv -> editor/installjob.py), never
                # this click's: a refused start (another job running) copies nothing, the ~540 MB copy is
                # off the UI thread, and a failed backup stops the job before the build writes a byte.
                # preserve_existing (inside install_argv): a build writes the folder's WHOLE
                # DictionaryPatch, so without it every other field in a shipping folder is silently
                # unregistered -- their files stay, and the engine black-screens on them (2026-07-18).
                # mod_name = the folder's REAL name: the build writes it into ModDescription.xml
                # (<Name>/<InstallationPath>) and the Scripts DLL's name, so a pinned folder called anything
                # but FF9CustomMap used to be described as FF9CustomMap.
                backups_dir, reverts_dir = self._revert_dirs()
                self._stream(jobs.install_argv(field, str(self.game_mod), backups_dir, reverts_dir,
                                               mod_name=Path(self.game_mod).name),
                             cwd=self.kit_cwd, subject="Install to game",
                             ok_headline=f"Built into {self.game_mod}",
                             ok_next="Undo this deploy any time (the folder was backed up first).",
                             # EVERY exit: a backup that landed before a failed/stopped build armed a new undo
                             always=self._refresh_deployed)
        else:
            out = self.other.text().strip()
            if not out:
                return self._warn("No folder", "Pick an output folder.")
            # The folder's own name is the mod's name (ModDescription): stamping a shared name like FF9CustomMap
            # into a build meant for sharing made the zip unpack over a player's own FF9CustomMap.
            self._stream(jobs.build_argv(field, out, mod_name=Path(out).name or "FF9CustomMap"),
                         cwd=self.kit_cwd, subject="Build", ok_headline=f"Built into {out}",
                         ok_next="To share it: Package (zip)… zips this folder.")

    def _current_newgame_target_for(self, mod_folder_name):
        """The field id New Game currently lands on for a given mod-folder NAME, resolved against the
        detected game install -- or ``None`` when there is no install, no override, or it can't be parsed."""
        if not self.game_mod:
            return None
        try:
            return jobs.current_newgame_target(Path(self.game_mod).parent / mod_folder_name)
        except Exception:                              # noqa: BLE001 -- best-effort read; never blocks a deploy
            return None

    def _confirm_campaign_deploy(self, casualty, route):
        """The named 3-button confirm shown when a wholesale campaign deploy would WIPE a live New-Game
        entry: 'Deploy & re-wire' / 'Deploy anyway' / 'Cancel'. Returns ``"rewire"`` / ``"anyway"`` /
        ``"cancel"``. A QDialog (not a QMessageBox) so it wears the app's dialog grammar and is grab-testable
        by tools/gui_snap.py (dlg:campaign-newgame)."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Deploy campaign")
        v = QVBoxLayout(dlg)
        head = QLabel(f"Deploy campaign ‘{self.plan.name}’")
        head.setProperty("role", "head")
        v.addWidget(head)
        body = widgets.Prose(
            f"Reversibly installs {len(self.plan.members)} fields into {self.plan.mod_folder}. {route}\n\n"
            f"Heads up: a wholesale campaign deploy replaces that folder, which wipes the New Game entry — "
            f"it currently points at field {casualty}. Re-wire it back after the deploy, or deploy and "
            f"leave New Game unwired.", widgets.CAPTION_W)
        v.addWidget(body)
        result = {"choice": "cancel"}

        def _pick(choice):
            result["choice"] = choice
            dlg.accept()
        rewire = QPushButton("Deploy && re-wire")      # && -> a literal '&' (a single & is a Qt mnemonic)
        anyway = QPushButton("Deploy anyway")
        cancel = QPushButton("Cancel")
        rewire.clicked.connect(lambda: _pick("rewire"))
        anyway.clicked.connect(lambda: _pick("anyway"))
        cancel.clicked.connect(lambda: _pick("cancel"))
        rewire.setDefault(True)                         # the recommended path; quiet/default tier (no accent)
        row = QHBoxLayout()
        row.addWidget(cancel)
        row.addStretch(1)
        row.addWidget(anyway)
        row.addWidget(rewire)
        v.addLayout(row)
        widgets.fit_dialog(dlg, ch=74)
        widgets.exec_and_free(dlg)                     # the choice is a plain dict entry, set before it closed
        return result["choice"]

    def _rewire_newgame_after_deploy(self, target, mod_folder=None):
        """The 'Deploy & re-wire' follow-on: re-point New Game back at ``target`` (the id the wholesale
        deploy just wiped) via the from-stock wiring. Runs after the deploy job finishes cleanly.

        The re-wire MUST target the SAME folder the casualty was read from (``self.plan.mod_folder``, via
        :meth:`_current_newgame_target_for`): left to itself the writer takes the folder that New Game's entry
        is read from now, which may be another campaign's."""
        if target is None:
            return
        # ``mod_folder`` is captured when the deploy STARTS: by its end another project may be open (plan
        # None -> an AttributeError Qt swallowed) or another campaign (the wrong folder re-wired).
        if mod_folder is None:
            mod_folder = self.plan.mod_folder
        if self.has_tools:
            argv, cwd = jobs.newgame_from_stock_argv(self.repo, target, mod_folder=mod_folder), self.repo
        else:
            argv, cwd = jobs.newgame_from_stock_pkg_argv(target, mod_folder=mod_folder), self.kit_cwd
        self._stream(argv, cwd=cwd, subject="Re-wire New Game",
                     ok_headline=f"Re-wired New Game to field {target}",
                     ok_next="Relaunch the game, then New Game. Undo with 'Revert New Game'.",
                     always=self._refresh_newgame_status)

    def _go_campaign(self, path):
        if self.rb_camp_build.isChecked():
            ng = self.wire_newgame.isChecked()           # ticked with Build only: the entry goes INTO dist/, so
            self._stream(jobs.build_campaign_argv(path, newgame=ng), cwd=self.kit_cwd,   # a zip carries it
                         subject="Build campaign", ok_headline=f"Built campaign {self.plan.name}",
                         ok_next=("dist/ includes the New Game entry: Package (zip)… now gives players New Game "
                                  "straight into your campaign." if ng else ""))
            return
        wire = self.wire_newgame.isChecked()
        route = ("It also wires New Game to enter the chain (experimental)." if wire
                 else "Reach each screen in-game via ~ → Warp." if self.has_tools
                 else "Reach the chain via New Game (if wired) or a door from an early field.")
        # A wholesale campaign deploy REPLACES the mod folder, which WIPES the field-70 New-Game override.
        # When one is live, name the casualty in a 3-button dialog and offer to re-wire it after the deploy;
        # with none live there is nothing to warn about, so keep the plain reversible confirm.
        casualty = self._current_newgame_target_for(self.plan.mod_folder) if not wire else None
        rewire_after = False
        if casualty is not None:
            choice = self._confirm_campaign_deploy(casualty, route)
            if choice == "cancel":
                return
            rewire_after = (choice == "rewire")
        elif not self._confirm("Deploy campaign",
                               f"Reversibly install campaign '{self.plan.name}' ({len(self.plan.members)} "
                               f"fields) into:\n\n{self.plan.mod_folder}\n\n{route}"):
            return
        entry = next((m.new_id for m in self.plan.members if m.name == self.plan.entry_name),
                     min((m.new_id for m in self.plan.members), default="?"))
        # Repo checkout -> the dev tool (reverts to tools/scroll_out); installed copy -> the package CLI
        # (ff9mapkit deploy-campaign; reverts to a per-user cache). Same in-game-proven orchestration.
        if self.has_tools:
            argv, cwd = jobs.deploy_campaign_argv(self.repo, path, wire_newgame=wire,
                                                  mod_folder=self.plan.mod_folder), self.repo
        else:
            argv, cwd = jobs.deploy_campaign_pkg_argv(path, wire_newgame=wire,
                                                      mod_folder=self.plan.mod_folder), self.kit_cwd
        reach = (f"Relaunch once (new DictionaryPatch), then ~ → Warp → {entry} to walk the chain." if self.has_tools
                 else "Relaunch once, then reach the chain via New Game (if wired) or a door from an early field.")
        # 'Deploy & re-wire' chains the New-Game re-wire after the deploy succeeds -- re-pointing New Game
        # back at the casualty id the wholesale replace wiped (the existing wire-from-stock path).
        then = ((lambda mf=self.plan.mod_folder: self._rewire_newgame_after_deploy(casualty, mod_folder=mf))
                if rewire_after else None)
        self._stream(argv, cwd=cwd, subject="Deploy campaign",
                     ok_headline=f"Deployed campaign '{self.plan.name}' → {self.plan.mod_folder}",
                     ok_next=reach, then=then, always=self._refresh_newgame_status)

    def _go_journey(self, path):
        # Repo checkout -> the dev tool (cwd=repo, reverts to tools/scroll_out); installed copy -> the package
        # CLI (ff9mapkit deploy-journey, reverts to a per-user cache). Same orchestration either way.
        def _jargv(**kw):
            return (jobs.deploy_journey_argv(self.repo, path, **kw) if self.has_tools
                    else jobs.deploy_journey_pkg_argv(path, **kw))
        jcwd = self.repo if self.has_tools else self.kit_cwd
        mode = self._journey_newgame_mode()
        apart = self.cb_separate.isChecked()
        if self.rb_jour_preview.isChecked():           # dry-run: print the playbook, no game writes -> no confirm
            self._stream(_jargv(newgame=mode, separate_folders=apart), cwd=jcwd,
                         subject="Journey deploy playbook (dry-run)",
                         ok_headline="Printed the journey deploy playbook (no game files touched)",
                         ok_next="Review the ordered steps above, then choose 'Deploy journey to game' to run them.")
            return
        if self.rb_jour_links.isChecked():
            if self._confirm("Re-apply cross-campaign links",
                             "Re-apply ONLY the cross-campaign link .eb rewrites?\n\nRun this after re-deploying "
                             "a campaign — deploy_campaign wholesale-replaces its folder, wiping the boundary "
                             "links. The campaigns must already be deployed."):
                self._stream(_jargv(apply_links=True), cwd=jcwd,
                             subject="Re-apply journey links",
                             ok_headline="Re-applied the cross-campaign links",
                             ok_next="Relaunch and playtest the campaign boundary.")
            return
        name = (self.manifest.hub.get("name") if self.manifest and self.manifest.hub else None) or Path(path).stem
        njourneys = len(self.manifest.journeys) if self.manifest else "?"
        route = {"hub": "New Game will land in the hub (only one mod can own New Game: this replaces the "
                        "current target).",
                 "entry": "New Game will land STRAIGHT in the opening field, no menu (only one mod can own New "
                          "Game: this replaces the current target; keeps the real opening FMV).",
                 "none": "New Game stays as it is. Reach the hub via ~ → Warp."}[mode]
        layout = ("every campaign into its own stacked mod folder" if apart else "every campaign into one mod folder")
        folders_note = (f"{'Those folders go' if apart else 'That folder goes'} to the top of the game's mod list, and "
                        f"the rest of the list stays as it is. Reversible via one unified revert.")
        if self._confirm("Deploy journey",
                         f"Deploy journey '{name}' ({njourneys} journey(s)) in one shot — {layout}, the "
                         f"cross-campaign links, then the hub field?\n\n{route}\n\n{folders_note}"):
            reach = {"hub": "New Game → the hub", "entry": "New Game → straight into the opening",
                     "none": "~ → Warp to the hub"}[mode]
            stackmsg = f"Do what the end of the log says is left, relaunch once, then {reach}. Playtest."
            self._stream(_jargv(apply=True, newgame=mode, separate_folders=apart),
                         cwd=jcwd, subject="Deploy journey",
                         ok_headline=f"Deployed journey '{name}'" + (" (a folder for each campaign)" if apart else ""),
                         ok_next=stackmsg, always=self._refresh_newgame_status)

    def _go_battle(self, battle):
        trig = self.trigger.text().strip()
        if trig and not trig.isdigit():
            return self._warn("Bad trigger field", "Trigger field must be a field id number (or blank).")
        tmsg = (f"\n\nAlso repoint field {trig}'s encounter at the minted scene." if trig else "")
        folder = self._battle_folder()
        if self._confirm("Deploy battle map",
                         f"Build and deploy this battle map into:\n\n{folder}\n\n"
                         "Replaces any prior deploy of the same map (reversible). A minted scene or a "
                         "BattlePatch line needs one relaunch." + tmsg):
            # checkout -> the repo shim (its .ff9deploy.toml pin, backups/ + tools/scroll_out/); installed ->
            # `ff9mapkit battle-deploy` into the same folder, its undo in the per-user cache. ONE deploy body.
            if self.has_tools:
                argv, cwd = jobs.deploy_battle_argv(self.repo, battle, trigger=trig or None), self.repo
            else:
                argv, cwd = jobs.deploy_battle_pkg_argv(battle, folder, trigger=trig or None), self.kit_cwd
            self._stream(argv, cwd=cwd,
                         subject="Deploy battle map",
                         ok_headline=f"Deployed battle map → {folder}",
                         ok_next="A minted scene / BattlePatch line needs one relaunch; a texture/FBX override "
                                 "loads on the next battle.")

    # ------------------------------------------------------------------ New Game entry (hub-less)
    def on_set_newgame(self):
        fid = self.newgame_id.text().strip()
        if not fid.isdigit():
            return self._warn("Bad field id", "Enter the numeric field id New Game should land on "
                                              "(e.g. a deployed slice's entry, 4100).")
        problem = jobs.newgame_target_problem(Path(self.game_mod).parent, fid) if self.game_mod else None
        if problem:
            return self._warn("New Game was not changed", problem[0].upper() + problem[1:] + ".")
        if self._confirm("Point New Game here",
                         f"Point New Game straight at field {fid}?\n\nThis CREATES the field-70 override from "
                         "stock (the opening FMV is preserved) and REPLACES the current New-Game landing "
                         "(only one mod can own it), skipping any World Hub. Works even on a clean install / a fresh fork. "
                         "Relaunch the game to test."):
            # repo -> the dev tool; installed -> ff9mapkit newgame (same from-stock override, revert to cache)
            if self.has_tools:
                argv, cwd = jobs.newgame_from_stock_argv(self.repo, fid), self.repo
            else:
                argv, cwd = jobs.newgame_from_stock_pkg_argv(fid), self.kit_cwd
            self._stream(argv, cwd=cwd, subject="Set New Game entry",
                         ok_headline=f"New Game's entry is set to field {fid}",
                         ok_next="Relaunch the game, then New Game. Undo with 'Revert New Game'.",
                         always=self._refresh_newgame_status)

    def on_revert_newgame(self):
        argv = (jobs.revert_newgame_argv(self.repo) if self.has_tools else jobs.revert_newgame_pkg_argv())
        if argv is None or not Path(argv[-1]).exists():
            return self._info("Nothing to revert", "No New-Game change to undo yet.")
        cwd = self.repo if self.has_tools else self.kit_cwd
        if self._confirm("Revert New Game", "Restore the previous New-Game landing?"):
            self._stream(argv, cwd=cwd, subject="Revert New Game",
                         ok_headline="Reverted the New-Game retarget",
                         ok_next="Relaunch to load the restored New-Game landing.",
                         always=self._refresh_newgame_status)

    # ------------------------------------------------------------------ Revert
    def _revert_plan(self):
        """``(argv, what, needs_tools)`` for reverting the CURRENT destination -- PURE (no dialogs), so it
        is shared by :meth:`on_revert` (which prompts + streams) and :meth:`revert_available` (a silent
        predicate the shell reads to decide whether to offer an Undo). ``argv`` is ``None`` when no revert
        applies; ``needs_tools`` says the revert runs only from a dev checkout. Every revert today is False:
        field (each id's own script), battle, campaign, journey and install all run on an installed copy too,
        through the package-cache revert scripts."""
        # an installed copy reverts every kind: the package deploys write their undo scripts to a per-user cache
        # (jobs.revert_*_pkg_argv), a checkout's tools/ scripts to the main repo's tools/scroll_out/.
        kind = self._revert_kind()                     # an unloadable campaign / journey: the kind it claims
        if kind == "invalid":                          # unreadable: which deploy it was is unknowable -- never
            return None, "deploy", False               # a FIELD revert guessed from the radios
        if kind == "campaign":
            argv = jobs.revert_campaign_argv(self.repo) if self.has_tools else jobs.revert_campaign_pkg_argv()
            return argv, "campaign", False
        if kind == "journey":
            argv = (jobs.revert_journey_argv(self.repo) if self.has_tools else jobs.revert_journey_pkg_argv())
            what = ("journey links" if argv and Path(argv[-1]).name == "revert_journey_links.py" else "journey")
            return argv, what, False
        if self.kind == "field" and self.rb_game.isChecked():
            # live=: only an undo for THIS tab's install folder (the revert cache is shared by every
            # checkout's pinned folder -- the newest overall may restore some other folder)
            argv = (jobs.revert_install_argv(self.repo, live=self.game_mod) if self.has_tools
                    else jobs.revert_install_pkg_argv(live=self.game_mod))
            return argv, "install", False
        if self.kind == "battle":                     # both homes now: the repo cache, or the per-user one
            argv = jobs.revert_battle_argv(self.repo) if self.has_tools else jobs.revert_battle_pkg_argv()
            return argv, "battle", False
        # EVERY field destination reverts by its OWN id's script: the generic "latest" one is rewritten by any
        # deploy from any worktree, so the test slot / in-place reverting through it could undo another
        # session's room (jobs.revert_field_argv). The id is the one _go_field deploys to.
        if self._inplace_available and self.rb_inplace.isChecked() and self.inplace_target:
            fid, what = self.inplace_target["donor"], f"in-place field {self.inplace_target['donor']}"
        elif self.rb_own.isChecked():
            fid, what = self.field_id, f"field {self.field_id}"
        elif self.rb_test.isChecked():
            fid = self.test_slot_id()
            what = f"test field {fid}"
        else:                                          # "Build only -- to a folder" deploys nothing to undo
            fid = None
        if fid is None:
            return None, "field", False
        return (jobs.revert_field_argv(self.repo, fid) if self.has_tools else jobs.revert_field_pkg_argv(fid)), \
            what, False

    def test_slot_id(self):
        """The test slot's id -- the one place the Build tab derives it (label, deploy and revert agree)."""
        return 4003 if self.worktree_id is None else self.worktree_id   # 0 is a pin too (the tool refuses it aloud)

    def deploy_dest_key(self):
        """A hashable snapshot of the CURRENT deploy destination (kind + radio + id). The shell captures it
        at deploy time and compares it live, so moving the destination radio AFTER a deploy retires the
        spine's stale 'Undo this deploy' (which reverts the LIVE destination) instead of offering an undo for
        a destination the deploy never touched."""
        if self.kind != "field":
            return (self._revert_kind(),)              # a campaign broken since its deploy is still that campaign
        if self._inplace_available and self.rb_inplace.isChecked():
            return ("inplace", self.inplace_target["donor"] if self.inplace_target else None)
        if self.rb_own.isChecked():
            return ("own", self.field_id)
        if self.rb_game.isChecked():
            return ("install",)
        return ("test",)

    def revert_available(self):
        """True when :meth:`on_revert` would find a revert script to run for the CURRENT destination (mirrors
        its argv-exists check, no dialogs). The shell reads this at deploy time so it never offers 'Undo this
        deploy' for a deploy that cannot be undone (a deploy that wrote no revert script)."""
        try:
            argv, _what, needs_tools = self._revert_plan()
        except Exception:                              # noqa: BLE001 -- a bad radio state is not a crash here
            return False
        if needs_tools and not self.has_tools:
            return False
        return argv is not None and Path(argv[-1]).exists()

    def on_revert(self, *, then=None):
        if self._refuse_invalid("Revert", claimed_ok=True):
            return
        argv, what, needs_tools = self._revert_plan()
        # No revert needs a dev checkout today (_revert_plan returns needs_tools False for every kind); the gate
        # stays for any future revert that only the repo's tools/ can run.
        if needs_tools and not self._require_tools("Revert"):
            return
        if argv is None or not Path(argv[-1]).exists():
            return self._info("Nothing to revert", f"No {what} deploy to undo yet.")
        cwd = self.repo if self.has_tools else self.kit_cwd
        ask = f"Restore the game to before the last {what} deploy?"
        if what == "install":                          # name the folder the script restores, not just "the game"
            folder = jobs.install_revert_live(argv[-1]) or self.game_mod
            ask = (f"Put {folder} back as it was before the last Install to game?\n\nAnything written into "
                   "it since then, by any deploy, is undone too.")
        if self._confirm(f"Revert {what}", ask):
            if what == "install":
                jobs.upgrade_legacy_install_revert(argv[-1])   # the run path only (a lookup never rewrites it)
            # `then` (fires on a code==0 finish) lets the shell's spine Undo self-dismiss the JUST-DEPLOYED
            # state once the deploy it advertised is actually gone (the Build tab's own Revert passes none).
            self._stream(argv, cwd=cwd, subject=f"Revert {what}",
                         ok_headline=f"Reverted the last {what} deploy",
                         ok_next="Relaunch the game to load the restored state.", then=then,
                         always=self._refresh_newgame_status)
