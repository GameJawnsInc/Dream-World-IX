"""Adding a field the author ALREADY MADE to a campaign, at its own id (campaign.add_existing_field).

The S-track builds two rooms one at a time -- forked, edited, wired to each other by gateways and deployed
at their own ids -- and S7 then bundles them into a campaign. `add_field` could only scaffold a blank room
or fork a real one at the next free id, so there was no way to do that step at all short of hand-editing
campaign.toml. These fences hold the new route: the room is copied in, keeps its id (its gateways still
match), and the campaign lints clean.
"""
from __future__ import annotations

import os
import tomllib

import pytest

from ff9mapkit import campaign as C


def _room(folder, name, fid, to=None):
    """A minimal field project in its own folder, optionally with a gateway to ``to``."""
    folder.mkdir(parents=True, exist_ok=True)
    gw = (f'\n[[gateway]]\nto = {to}\nentrance = 0\n'
          f'zone = [[-50,-50],[50,-50],[50,50],[-50,50]]\n') if to is not None else ""
    p = folder / f"{name}.field.toml"
    p.write_text(f'[field]\nid = {fid}\nname = "{name}"\narea = 11\n\n[camera]\npitch = 45\nfov = 42.2\n\n'
                 f'[walkmesh]\nquad = [[-100,-100],[100,-100],[100,100],[-100,100]]\n{gw}', encoding="utf-8")
    (folder / "art").mkdir(exist_ok=True)
    (folder / "art" / "note.txt").write_text("a sidecar the copy must carry", encoding="utf-8")
    return p


def test_two_connected_rooms_join_a_campaign_at_their_own_ids(tmp_path):
    a = _room(tmp_path / "ROOM1", "ROOM1", 30001, to=30002)
    b = _room(tmp_path / "ROOM2", "ROOM2", 30002, to=30001)
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    m1 = C.add_existing_field(plan, camp, a)
    m2 = C.add_existing_field(plan, camp, b)
    assert (m1.name, m1.new_id, m2.name, m2.new_id) == ("ROOM1", 30001, "ROOM2", 30002), \
        "a room you made keeps its own id -- not the campaign's next free one"
    assert plan.entry_name == "ROOM1", "the first room added becomes the entry"
    assert (camp / "ROOM1" / "ROOM1.field.toml").is_file()
    assert (camp / "ROOM1" / "art" / "note.txt").is_file(), "the whole project folder is copied, sidecars too"
    assert a.is_file(), "the original project is left where it was"
    loaded = C.load_campaign(camp / "campaign.toml")                # persisted, and it round-trips
    assert [(m.name, m.new_id, m.toml_rel) for m in loaded.members] == [
        ("ROOM1", 30001, "ROOM1/ROOM1.field.toml"), ("ROOM2", 30002, "ROOM2/ROOM2.field.toml")]
    errors, _ = C.lint_campaign(loaded, camp)
    assert errors == [], "the rooms' gateways point at each other's ids, which are both members"


def test_a_room_already_inside_the_campaign_is_referenced_in_place(tmp_path):
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    inside = _room(camp / "rooms" / "HALL", "HALL", 30010)
    m = C.add_existing_field(plan, camp, inside, name="HALL")
    assert m.toml_rel == "rooms/HALL/HALL.field.toml"
    assert not (camp / "HALL").exists(), "nothing is copied when the room already lives in the campaign"


def test_an_id_another_member_has_is_refused(tmp_path):
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    C.add_existing_field(plan, camp, _room(tmp_path / "A", "A", 30001))
    with pytest.raises(C.CampaignError, match="30001"):
        C.add_existing_field(plan, camp, _room(tmp_path / "B", "B", 30001))
    assert not (camp / "B").exists(), "a refused add copies nothing"


def test_a_name_another_member_has_is_refused(tmp_path):
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    C.add_existing_field(plan, camp, _room(tmp_path / "A", "ROOM", 30001))
    with pytest.raises(C.CampaignError, match="already in this campaign"):
        C.add_existing_field(plan, camp, _room(tmp_path / "B", "ROOM", 30002))


def test_a_folder_holding_other_projects_is_refused(tmp_path):
    """Copying the folder would carry the neighbour along into the campaign."""
    shared = tmp_path / "projects"
    a = _room(shared, "A", 30001)
    _room(shared, "B", 30002)
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    with pytest.raises(C.CampaignError, match="folder of its own"):
        C.add_existing_field(plan, camp, a)
    assert plan.members == []


def test_a_campaign_inside_the_project_folder_is_refused(tmp_path):
    a = _room(tmp_path / "ROOM", "ROOM", 30001)
    camp = tmp_path / "ROOM" / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    with pytest.raises(C.CampaignError, match="copy the campaign into itself"):
        C.add_existing_field(plan, camp, a)


@pytest.mark.parametrize("field, why", [
    ('[field]\nname = "X"\narea = 11\n', "no id"),
    ('[field]\nid = 70\nname = "X"\narea = 11\n', "outside the custom band"),
])
def test_a_field_without_a_usable_id_is_refused(tmp_path, field, why):
    d = tmp_path / "X"
    d.mkdir()
    (d / "X.field.toml").write_text(field, encoding="utf-8")
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    with pytest.raises(C.CampaignError, match=why):
        C.add_existing_field(plan, camp, d / "X.field.toml")


def test_the_cli_adds_an_existing_field(tmp_path, capsys):
    from ff9mapkit import cli
    a = _room(tmp_path / "ROOM1", "ROOM1", 30001)
    camp = tmp_path / "camp"
    C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    rc = cli.main(["add-field", str(camp / "campaign.toml"), "--existing", str(a)])
    assert rc == 0, capsys.readouterr().err
    assert "keeping its id" in capsys.readouterr().out
    doc = tomllib.loads((camp / "campaign.toml").read_text(encoding="utf-8"))
    assert doc["field"] == [{"name": "ROOM1", "id": 30001, "mode": "editable",
                             "toml": "ROOM1/ROOM1.field.toml", "source": 0}] or \
        [(f["name"], f["id"], f["toml"]) for f in doc["field"]] == [("ROOM1", 30001, "ROOM1/ROOM1.field.toml")]


def test_the_cli_still_needs_a_name_for_a_blank_room(tmp_path, capsys):
    from ff9mapkit import cli
    camp = tmp_path / "camp"
    C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    assert cli.main(["add-field", str(camp / "campaign.toml")]) == 2
    assert "--name is required" in capsys.readouterr().err


# ------------------------------------------------------------------ the Workspace route
@pytest.fixture
def win(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from ff9mapkit import config, prefs
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import shell
    QApplication.instance() or QApplication([])
    game = tmp_path / "game"                           # never the developer's install
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    w = shell.Workspace(pick_palette("dark"))
    yield w
    w.close()
    w.deleteLater()


def test_the_campaign_root_offers_add_existing_field(win, tmp_path):
    camp = tmp_path / "camp"
    C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    assert win.open_campaign(camp / "campaign.toml")
    labels = [lb for lb, _ in win._context_actions(win._root_items[0])]
    assert "Add existing field…" in labels
    assert any(row[0] == "Add existing field to campaign…" for row in win._command_index()), \
        "Ctrl-K offers it too"


def test_the_workspace_adds_a_room_you_made_and_shows_it(win, tmp_path, monkeypatch):
    from ff9mapkit.workspace import shell
    a = _room(tmp_path / "ROOM1", "ROOM1", 30001)
    camp = tmp_path / "camp"
    C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    assert win.open_campaign(camp / "campaign.toml")
    monkeypatch.setattr(shell.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(a_path), "")))
    a_path = a
    win.on_add_existing_field()
    assert "ROOM1" in win.member_paths, "the room is a member, and the tree knows its file"
    assert win.member_paths["ROOM1"] == (camp / "ROOM1" / "ROOM1.field.toml").resolve()
    assert [m.new_id for m in win.plan.members] == [30001]
    assert "Added ROOM1 (id 30001)" in win.statusBar().currentMessage()


def test_a_refused_add_lands_in_problems_not_a_crash(win, tmp_path, monkeypatch):
    from ff9mapkit.workspace import shell
    camp = tmp_path / "camp"
    C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    assert win.open_campaign(camp / "campaign.toml")
    bad = tmp_path / "BAD"
    bad.mkdir()
    (bad / "BAD.field.toml").write_text('[field]\nname = "BAD"\narea = 11\n', encoding="utf-8")
    monkeypatch.setattr(shell.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(bad / "BAD.field.toml"), "")))
    shown = []
    monkeypatch.setattr(win, "_show_problems", lambda verdict, problems: shown.append(problems[0].message
                                                                                       if hasattr(problems[0], "message") else str(problems[0])))
    win.on_add_existing_field()
    assert win.plan.members == [] and shown, "a field with no id is refused, and the reason is shown"


def test_the_map_follows_a_door_as_soon_as_it_is_saved(win, tmp_path):
    """The Map, the tree's red mark and the field's card say what the rooms' files say now. They used to stay as they
    were when the campaign was opened: a door you had just made was not drawn, and its room stayed red."""
    from ff9mapkit.workspace import shell
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    for n in (1, 2):
        C.add_existing_field(plan, camp, _room(tmp_path / f"ROOM{n}", f"ROOM{n}", 30000 + n))
    assert win.open_campaign(camp / "campaign.toml")

    def shown(asked=True):
        assert win._doors_timer.isActive() is asked            # a save, a delete and an F5 each ask for it
        win._doors_timer.stop()
        win._follow_doors()
        row = win._member_items["ROOM2"]
        red = row.data(0, shell._TINT) == win.pal["error"]
        assert red is (row.foreground(0).color().name() == win.pal["error"].lower())
        assert red is any("unreachable" in ln for ln in win._field_xrefs("ROOM2"))
        return {(e.frm, e.to) for e in win.map._layout.edges}, red

    assert shown(asked=False) == (set(), True)
    door = {"name": "arch", "to": 30002, "entrance": 0, "zone": [[-50, -50], [50, -50], [50, 50], [-50, 50]]}
    win._doc("ROOM1").data["gateway"] = [door]
    assert win._save_all()
    assert shown() == ({("ROOM1", "ROOM2")}, False)
    win._confirm = lambda *a: True
    win._delete_object("ROOM1", "gateway", single=False, idx=0, label="Gateway")
    assert shown() == (set(), True)
    (camp / "ROOM1" / "ROOM1.scene.toml").write_text(
        '[[gateway]]\nname = "arch"\nto = 30002\nzone = [[-50, -50], [50, -50], [50, 50], [-50, 50]]\n', encoding="utf-8")
    win.on_refresh_scene()                                     # placed in Blender, then F5
    assert shown() == ({("ROOM1", "ROOM2")}, False)


def _doors(camp):
    """How the campaign's rooms connect, as the Map draws it: ``{(from, to, entrance, gated)}``."""
    g = C.campaign_graph(C.load_campaign(camp / "campaign.toml"))
    return {(n.name, e["to"], e["entrance"], e["gated"]) for n in g.nodes for e in n.out_edges}


def test_the_rooms_own_gateways_show_on_the_map(tmp_path):
    """S7 walk: two rooms joined by S3's gateways showed on the Map as two islands, the second "unreachable",
    because the graph read [[edge]] rows and Add existing wrote none. It reads the rooms' own doors, whichever
    room is added first, and campaign.toml holds no copy of them that could go stale."""
    a = _room(tmp_path / "ROOM1", "ROOM1", 30001, to=30002)
    b = _room(tmp_path / "ROOM2", "ROOM2", 30002, to=30001)
    stray = _room(tmp_path / "ROOM3", "ROOM3", 30003, to=100)        # a door out to the real game: no edge
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    for p in (a, b, stray):
        C.add_existing_field(plan, camp, p)
    assert _doors(camp) == {("ROOM1", "ROOM2", 0, False), ("ROOM2", "ROOM1", 0, False)}
    loaded = C.load_campaign(camp / "campaign.toml")
    assert C.campaign_graph(loaded).unreachable == ["ROOM3"], "ROOM2 is reached by ROOM1's door; ROOM3 has no door in"
    assert loaded.edges == []


def test_a_room_only_a_doors_later_row_leads_to_is_on_the_map(tmp_path):
    """``[[gateway]] later``: the street's damaged twin is reached through the same door, once the bells are down. The
    Map must draw that way in, or the twin reads as unreachable."""
    a = _room(tmp_path / "ROOM1", "ROOM1", 30001, to=30002)
    a.write_text(a.read_text(encoding="utf-8") + "later = [{ requires_flag = 8720, to = 30003, entrance = 4 }]\n",
                 encoding="utf-8")
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    for p in (a, _room(tmp_path / "ROOM2", "ROOM2", 30002), _room(tmp_path / "ROOM3", "ROOM3", 30003)):
        C.add_existing_field(plan, camp, p)
    assert _doors(camp) == {("ROOM1", "ROOM2", 0, False), ("ROOM1", "ROOM3", 4, True)}
    assert C.campaign_graph(C.load_campaign(camp / "campaign.toml")).unreachable == []


def test_a_door_split_over_two_files_is_on_the_map_with_its_own_entrance(tmp_path):
    """How a room made in Blender or by the zone tools is written: the door's `to`, entrance and zone in the
    scene.toml, its `later` rows in the field.toml, joined by name. A row without an entrance arrives by the door's,
    and that number stands in the other file."""
    a = _room(tmp_path / "ROOM1", "ROOM1", 30001)
    a.write_text(a.read_text(encoding="utf-8") + '\n[[gateway]]\nname = "street"\n'
                 "later = [{ requires_flag = 8720, to = 30003 }]\n", encoding="utf-8")
    (a.parent / "ROOM1.scene.toml").write_text(
        '[[gateway]]\nname = "street"\nto = 30002\nentrance = 5\nzone = [[-50,-50],[50,-50],[50,50],[-50,50]]\n',
        encoding="utf-8")
    camp = tmp_path / "camp"
    plan = C.new_campaign("MINE", "FF9CustomMap", camp, id_base=4000)
    for p in (a, _room(tmp_path / "ROOM2", "ROOM2", 30002), _room(tmp_path / "ROOM3", "ROOM3", 30003)):
        C.add_existing_field(plan, camp, p)
    assert _doors(camp) == {("ROOM1", "ROOM2", 5, False), ("ROOM1", "ROOM3", 5, True)}
    (camp / "ROOM1" / "ROOM1.scene.toml").write_text("[[gateway]\n", encoding="utf-8")        # it no longer parses:
    assert _doors(camp) == set()                                    # nothing raises, and the check names the file
    assert any("scene.toml unreadable" in e for e in C.lint_campaign(C.load_campaign(camp / "campaign.toml"), camp)[0])
