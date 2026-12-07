"""Fences for the region-divided FIELD card picker (the sibling of the model cards).

The data is baked and offline (the ``realfield`` Info-Hub kind + the place prefix of each field's
human name); the ART rides the shared field ThumbService under a namespaced member key, requested
only for the viewport (a cold composite is seconds EACH — flooding the queue is the failure mode).
Entry points: the Import tab's Cards… and the realfield picker's Card view….

Headless (offscreen), FF9MAPKIT_NO_THUMBS=1 throughout — the picker itself is pure over baked data;
every service here is a stub with the real signal surface and NO install reach.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from pathlib import Path                                              # noqa: E402

from PySide6.QtCore import QEvent, QObject, Qt, Signal                # noqa: E402
from PySide6.QtGui import QPixmap                                     # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QWidget          # noqa: E402

from ff9mapkit.editor.theme import pick_palette                       # noqa: E402
from ff9mapkit.workspace import fieldcards                            # noqa: E402
from ff9mapkit.workspace import thumbs as thumbs_mod                  # noqa: E402
from ff9mapkit.workspace.fieldcards import FieldCardPicker            # noqa: E402
from ff9mapkit.workspace.forms_qt import CatalogPicker                # noqa: E402
from ff9mapkit.workspace.importdoc import ImportDoc                   # noqa: E402

_REPO = Path(__file__).resolve().parents[2]
_KIT = _REPO / "ff9mapkit"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class _StubFieldThumbs(QObject):
    """The field ThumbService's signal surface with NO worker and NO install reach. The bulk lane is a
    list a test can read ("queued" is all it means here)."""
    ready = Signal(str, str)
    missed = Signal(str)

    def __init__(self):
        super().__init__()
        self.requests = []
        self.bulk = []

    def cached(self, member):
        return None

    def request(self, member, project_toml, real_id):
        self.requests.append((member, real_id))
        return None

    def request_many(self, jobs):
        fresh = [j for j in jobs if j[0] not in {b[0] for b in self.bulk}]
        self.bulk.extend(fresh)
        return len(fresh)

    def bulk_pending(self):
        return len(self.bulk)

    def cancel_bulk(self):
        n = len(self.bulk)
        self.bulk.clear()
        return n

    def invalidate(self, member=None):
        pass

    def hold(self):
        pass

    def release(self):
        pass


def _png(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    pm = QPixmap(4, 4)
    pm.fill(Qt.GlobalColor.white)
    p = tmp_path / "art.png"
    pm.save(str(p), "PNG")
    return str(p)


# ------------------------------------------------------------------ the data (baked, offline)
def test_field_entries_cover_every_real_field_with_a_region():
    es = fieldcards.field_entries()
    assert len(es) > 800
    assert len({e.id for e in es}) == len(es), "field ids must be unique"
    assert all(e.region for e in es), "every field lands in a region (a no-slash name IS its region)"


def test_regions_are_story_ordered_and_account_for_everything():
    es = fieldcards.field_entries()
    regs = fieldcards.regions_of(es)
    assert regs[0][0] == "Prima Vista", "the first region by first-field-id is the opening airship"
    assert sum(c for _r, c in regs) == len(es), "region counts must partition the catalog"


# ------------------------------------------------------------------ the picker
def test_picker_populates_and_a_region_row_filters(app):
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs())
    total = dlg.listw.count()
    assert total > 800
    # row 1 = the first real region (row 0 is All); its label carries the same count the grid shows
    dlg.regions.setCurrentRow(1)
    label = dlg.regions.item(1).text()
    assert dlg.listw.count() < total
    assert str(dlg.listw.count()) in label, "the region row's count must match what the grid shows"
    assert f" in {label.split('  ·  ')[0]}" in dlg.info.text()


def test_picker_search_and_exact_id(app):
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs())
    dlg.q.setText("cargo")
    assert 0 < dlg.listw.count() < 100
    dlg.q.setText("50")
    assert 50 in dlg._items, "an exact id query must surface that field"


def test_picker_returns_the_field_id_as_a_string(app):
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs())
    dlg.q.setText("50")
    dlg.listw.setCurrentItem(dlg._items[50])
    dlg._ok()
    assert dlg.result == "50"


def test_picker_requests_only_the_visible_cards(app, monkeypatch, tmp_path):
    # PIN the cache dir: the grid now probes the disk cache at row build, and unpinned this test read
    # the developer's REAL composites (0 cold cards visible -> 0 requests -> a false red).
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path))
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    svc = _StubFieldThumbs()
    dlg = FieldCardPicker(None, pick_palette("dark"), svc)
    dlg.show()
    app.processEvents()
    svc.requests.clear()
    dlg._request_visible()
    uniq = {m for m, _rid in svc.requests}
    assert 0 < len(uniq) <= fieldcards._VISIBLE_BATCH, \
        "a cold composite is seconds each -- the grid must never flood the queue"
    assert len(uniq) < dlg.listw.count()
    assert all(m.startswith(fieldcards._KEY) for m in uniq), "requests ride the namespaced key"
    dlg.close()


def test_ready_routes_by_the_namespaced_key(app, tmp_path):
    svc = _StubFieldThumbs()
    dlg = FieldCardPicker(None, pick_palette("dark"), svc)
    png = _png(tmp_path)
    svc.ready.emit("some_campaign_member", png)      # the SHARED service also serves the Map/Inspector
    assert 50 not in dlg._icons, "a foreign member key must not paint a card"
    svc.ready.emit(f"{fieldcards._KEY}50", png)
    assert 50 in dlg._icons
    assert not dlg._items[50].icon().isNull()


# ------------------------------------------------------------------ THE REOPEN HOLE (the playtest bug)
def test_a_fresh_dialog_paints_art_rendered_last_session(app, monkeypatch, tmp_path):
    """The reported symptom: quit + reopen showed NONE of the art rendered last time, and each browse
    'picked up further down the list'. Root cause: the field service's cached() is in-memory only and
    its disk fast path answers request() WITHOUT a ready() emit -- so nothing ever painted warm cards.
    The grid must probe the warm disk cache itself at row build."""
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path))
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    (tmp_path / "thumbs").mkdir(parents=True)
    pm = QPixmap(4, 4)
    pm.fill(Qt.GlobalColor.white)
    pm.save(str(tmp_path / "thumbs" / "real_50.png"), "PNG")     # last session's composite of field 50
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs())   # a FRESH (empty) service
    assert 50 in dlg._icons, "a reopened dialog must paint previously-rendered art at refill"
    assert not dlg._items[50].icon().isNull()


def test_visible_batch_is_not_spent_on_already_painted_cards(app, monkeypatch, tmp_path):
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path))
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    (tmp_path / "thumbs").mkdir(parents=True)
    pm = QPixmap(4, 4)
    pm.fill(Qt.GlobalColor.white)
    pm.save(str(tmp_path / "thumbs" / "real_50.png"), "PNG")
    svc = _StubFieldThumbs()
    dlg = FieldCardPicker(None, pick_palette("dark"), svc)
    dlg.show()
    app.processEvents()
    svc.requests.clear()
    dlg._request_visible()
    assert all(m != f"{fieldcards._KEY}50" for m, _rid in svc.requests), \
        "a warm-painted card must not consume the cold-render budget"
    dlg.close()


def test_a_warm_synchronous_request_paints_immediately(app, monkeypatch, tmp_path):
    """The other half of the hole: when request() answers synchronously (the service's own disk fast
    path), no ready() will ever come -- the return value must paint the card on the spot."""
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path))    # pinned EMPTY: the row-build disk probe must
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")         # miss, so the REQUEST branch is what paints
    png = _png(tmp_path / "elsewhere")

    class _WarmFor50(_StubFieldThumbs):
        def request(self, member, project_toml, real_id):
            super().request(member, project_toml, real_id)
            return png if real_id == 50 else None

    dlg = FieldCardPicker(None, pick_palette("dark"), _WarmFor50())
    dlg.show()
    app.processEvents()
    dlg._request_visible()                       # field 50 is the first card -- in the viewport
    assert 50 in dlg._icons and not dlg._items[50].icon().isNull()
    dlg.close()


# ------------------------------------------------------------------ the doorways
def test_realfield_picker_offers_the_card_view(app):
    pal = pick_palette("dark")
    with_cards = CatalogPicker(None, ["realfield"], "", None, pal, want_id=True,
                               field_thumbs=_StubFieldThumbs())
    assert with_cards.cards_btn is not None
    no_service = CatalogPicker(None, ["realfield"], "", None, pal, want_id=True)
    assert no_service.cards_btn is None, "no field art service -> no card view"


def test_realfield_card_pick_answers_the_picker(app, monkeypatch):
    def _fake_exec(self):
        self.result = "300"
        return 1
    monkeypatch.setattr(FieldCardPicker, "exec", _fake_exec)
    pal = pick_palette("dark")
    pk = CatalogPicker(None, ["realfield"], "", None, pal, want_id=True,
                       field_thumbs=_StubFieldThumbs())
    accepted = []
    monkeypatch.setattr(pk, "accept", lambda: accepted.append(True))
    pk._open_field_cards()
    assert pk.result == "300" and accepted


def test_import_tab_cards_button_fills_the_source_box(app, monkeypatch):
    def _fake_exec(self):
        self.result = "300"
        return 1
    monkeypatch.setattr(FieldCardPicker, "exec", _fake_exec)
    doc = ImportDoc(pick_palette("dark"), _KIT, run=lambda *a, **k: True,
                    problems=lambda *a, **k: None, thumbs=_StubFieldThumbs())
    assert doc.field_cards_btn is not None
    doc.on_field_cards()
    assert doc.field.text() == "300"


def test_import_tab_realfield_picker_carries_the_art_service(app, monkeypatch):
    """THE CALL-SITE LAW fence: the Card view lives behind field_thumbs= -- an Import picker opened
    without it silently ships no card button."""
    carried = []

    def _fake_exec(self):
        carried.append(self.field_thumbs)
        return QDialog.DialogCode.Rejected
    monkeypatch.setattr(CatalogPicker, "exec", _fake_exec)
    svc = _StubFieldThumbs()
    doc = ImportDoc(pick_palette("dark"), _KIT, run=lambda *a, **k: True,
                    problems=lambda *a, **k: None, thumbs=svc)
    doc._pick_realfield()
    assert carried and carried[0] is svc


def test_the_field_thumb_double_covers_the_whole_field_service_surface():
    """Every public member the real service ships must exist on the double, or a picker fence proves
    nothing about it (the model double has had this fence since the Previews menu)."""
    real = {n for n in dir(thumbs_mod.ThumbService) if not n.startswith("_") and n not in dir(QObject)}
    stub = {n for n in dir(_StubFieldThumbs) if not n.startswith("_")}
    assert real <= stub, f"the double is missing {sorted(real - stub)}"


# ------------------------------------------------------------------ Render all field art
@pytest.fixture
def warm_cache(tmp_path, monkeypatch):
    """Previews ON over a pinned cache dir holding last session's composites of fields 50 and 51 --
    the narrow accessor is patched, never FF9MAPKIT_DATA (which also moves the templates)."""
    from ff9mapkit import provision
    monkeypatch.setattr(provision, "cache_dir", lambda: tmp_path)
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    (tmp_path / "thumbs").mkdir(parents=True)
    pm = QPixmap(4, 4)
    pm.fill(Qt.GlobalColor.white)
    for fid in (50, 51):
        pm.save(str(tmp_path / "thumbs" / f"real_{fid}.png"), "PNG")
    return tmp_path


def test_no_render_all_button_when_previews_are_off(app):
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs())
    assert dlg.render_btn is None, "previews off -> there is nothing to render"
    dlg = FieldCardPicker(None, pick_palette("dark"), None)
    assert dlg.render_btn is None


def test_render_all_queues_every_field_in_id_order_and_the_same_button_stops_it(app, warm_cache):
    svc = _StubFieldThumbs()
    dlg = FieldCardPicker(None, pick_palette("dark"), svc)
    assert dlg.render_btn.text() == "Render all field art"
    dlg.render_btn.click()
    ids = [rid for _m, _t, rid in svc.bulk]
    assert ids == sorted(ids) and len(ids) == len(fieldcards.field_entries()), \
        "every real field, in id order (the service itself skips the ones already on disk)"
    assert all(m == f"{fieldcards._KEY}{rid}" and t is None for m, t, rid in svc.bulk)
    assert dlg.render_btn.text() == f"Stop rendering ({len(ids)} to go)"
    assert "in the background" in dlg.info.text()
    dlg.render_btn.click()                                       # the SAME button stops it
    assert svc.bulk == [] and dlg.render_btn.text() == "Render all field art"
    assert dlg.info.text().startswith("Stopped") and "stays" in dlg.info.text()


def test_render_all_on_a_finished_cache_says_so(app, warm_cache):
    class _AllWarm(_StubFieldThumbs):
        def request_many(self, jobs):
            return 0
    dlg = FieldCardPicker(None, pick_palette("dark"), _AllWarm())
    dlg.render_btn.click()
    assert dlg.info.text() == "Every field's art is already rendered."
    assert dlg.render_btn.text() == "Render all field art"


def test_the_progress_ticks_on_art_and_on_fields_with_no_art(app, warm_cache):
    svc = _StubFieldThumbs()
    dlg = FieldCardPicker(None, pick_palette("dark"), svc)
    svc.bulk = [("fieldcards:60", None, 60), ("fieldcards:61", None, 61)]
    svc.bulk.pop(0)
    svc.ready.emit("fieldcards:60", str(warm_cache / "thumbs" / "real_50.png"))
    assert dlg.render_btn.text() == "Stop rendering (1 to go)"
    svc.bulk.pop(0)
    svc.missed.emit("fieldcards:61")                             # a field with nothing to composite
    assert dlg.render_btn.text() == "Render all field art", "a miss must tick the count too"


def test_a_dialog_opened_mid_render_shows_the_running_lane(app, warm_cache):
    """The lane belongs to the shared service and outlives the dialog that started it."""
    svc = _StubFieldThumbs()
    svc.bulk = [("fieldcards:60", None, 60)] * 3
    dlg = FieldCardPicker(None, pick_palette("dark"), svc)
    assert dlg.render_btn.text() == "Stop rendering (3 to go)"


def test_opening_on_a_warm_cache_decodes_no_art(app, warm_cache, monkeypatch):
    """A warm card is FILE-BACKED: QIcon(path) defers the PNG decode to first paint. Decoding at row
    build was ~3.8ms a card on the GUI thread -- ~3s per open once all 818 fields are cached."""
    decoded = []

    class _Counting(QPixmap):
        def __init__(self, *a, **k):
            if a and isinstance(a[0], str):
                decoded.append(a[0])
            super().__init__(*a, **k)
    monkeypatch.setattr(fieldcards, "QPixmap", _Counting)
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs())
    assert 50 in dlg._icons and 51 in dlg._icons, "the warm cards still get their art"
    assert decoded == [], f"the open decoded {len(decoded)} PNG(s) on the GUI thread"


def test_a_render_landing_in_an_open_dialog_is_not_decoded_until_painted(app, warm_cache, monkeypatch):
    decoded = []

    class _Counting(QPixmap):
        def __init__(self, *a, **k):
            if a and isinstance(a[0], str):
                decoded.append(a[0])
            super().__init__(*a, **k)
    monkeypatch.setattr(fieldcards, "QPixmap", _Counting)
    svc = _StubFieldThumbs()
    dlg = FieldCardPicker(None, pick_palette("dark"), svc)
    svc.ready.emit("fieldcards:300", str(warm_cache / "thumbs" / "real_50.png"))
    assert 300 in dlg._icons and not dlg._items[300].icon().isNull()
    assert decoded == [], "a real field's art never changes on disk -- no eager decode needed"


def test_a_closed_picker_is_freed(app):
    """Every call site parents the picker to a long-lived widget. It used to live on for the whole
    session after closing -- its decoded art held, its slot still answering every landed render."""
    parent = QWidget()
    for close in ("reject", "accept"):
        dlg = FieldCardPicker(parent, pick_palette("dark"), _StubFieldThumbs())
        dlg.result = "kept"
        getattr(dlg, close)()
        assert dlg.result == "kept", "the caller still reads its answer after the close"
        QApplication.sendPostedEvents(dlg, QEvent.Type.DeferredDelete)
    assert not [c for c in parent.children() if isinstance(c, QDialog)], "a closed picker survived"


def test_the_render_button_holds_its_width_as_the_count_ticks(app, warm_cache):
    """The live count must not make the bar dance (the counter law, for a button): every label the
    button wears hints the SAME width -- the widest's. Offscreen widths are fiction, EQUALITY is not."""
    svc = _StubFieldThumbs()
    dlg = FieldCardPicker(None, pick_palette("dark"), svc)
    widths = set()
    for bulk in ([], [("fieldcards:1", None, 1)] * 818, [("fieldcards:1", None, 1)] * 7):
        svc.bulk = list(bulk)
        dlg._update_render_btn()
        widths.add(dlg.render_btn.sizeHint().width())
    assert len(widths) == 1, f"the button's width moved with its label: {sorted(widths)}"
    longer = "Stop rendering (88888 to go) and some"            # past the reserved widest: grows, never clips
    dlg.render_btn.setText(longer)
    assert dlg.render_btn.sizeHint().width() > widths.pop()


def test_the_bar_caption_keeps_a_floor_of_half_its_text(app, warm_cache):
    """The caption is STRETCHED beside the Render all button, and Qt derives the shown dialog's minimum
    HEIGHT from the layout's minimum WIDTH -- where an unfloored stretched caption is a sliver many lines
    tall (measured native: the floor went 526 -> 825px at 100%). Half its own text keeps it at two lines."""
    from ff9mapkit.workspace import widgets
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs())
    cap = next(w for w in dlg.findChildren(widgets.Prose) if "field index" in w.text())
    assert cap.minimumWidth() >= cap.fontMetrics().horizontalAdvance(cap.text()) / 2, \
        "the stretched caption lost its width floor -- the dialog's minimum height balloons"
