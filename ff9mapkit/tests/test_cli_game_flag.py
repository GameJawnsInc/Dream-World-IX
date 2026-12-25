"""A root-level ``--game`` must survive into EVERY subcommand.

``build_parser()`` defines ``--game`` on the root parser; a subparser that redefines it with
``default=None`` has argparse apply that default AFTER the root parse, so ``ff9mapkit --game /x <verb>``
silently landed ``game=None`` for that verb -- the install the user typed was discarded with no message.
The cure is ``default=argparse.SUPPRESS`` on the subparser's copy: it then contributes nothing unless the
flag is typed at the subcommand, and the root value carries through (``cli.py``'s summon-reskin lane
documents the same rule in its help text). Twenty subparsers already did this; five did not. The parser
walk below is the guard that catches the next one.
"""

from __future__ import annotations

import argparse

import pytest

from ff9mapkit import campaign, cli, config, deploy


def _subparsers(p: argparse.ArgumentParser) -> dict:
    sub = next(a for a in p._actions if isinstance(a, argparse._SubParsersAction))
    seen, out = set(), {}
    for name, sp in sub.choices.items():               # an alias maps to the SAME parser object
        if id(sp) not in seen:
            seen.add(id(sp))
            out[name] = sp
    return out


def test_every_subcommand_game_flag_lets_the_root_value_through():
    clobber = sorted(
        name for name, sp in _subparsers(cli.build_parser()).items()
        for a in sp._actions
        if "--game" in a.option_strings and not a.required and a.default is not argparse.SUPPRESS)
    assert not clobber, (
        "these subcommands redefine --game with a real default, so a root-level --game is silently "
        "discarded; use default=argparse.SUPPRESS: " + ", ".join(clobber))


def test_root_game_reaches_a_verb_that_does_not_redefine_it():
    assert cli.build_parser().parse_args(["--game", "/x", "doctor"]).game == "/x"


def test_root_game_reaches_a_verb_that_redefines_it():
    a = cli.build_parser().parse_args(["--game", "/x", "world-coastnav", "--mod-folder", "M"])
    assert a.game == "/x"                              # was None


def test_the_subcommands_own_game_still_wins():
    a = cli.build_parser().parse_args(["world-coastnav", "--mod-folder", "M", "--game", "/y"])
    assert a.game == "/y"


def test_no_game_anywhere_is_the_root_default():
    a = cli.build_parser().parse_args(["world-coastnav", "--mod-folder", "M"])
    assert a.game is None


# ---------------------------------------------------------------- ... and what the verb then does with it
def _asked(monkeypatch, argv) -> list:
    """The folders that ``ff9mapkit --game <the typed one> <argv>`` looks for the game in; it stops at the first one."""
    asked = []

    def look(explicit=None):
        asked.append(explicit)
        raise config.ConfigError("no install here")
    for module in (config, deploy):
        monkeypatch.setattr(module, "find_game_path", look)
    monkeypatch.setattr(deploy, "deploy_campaign", lambda *_a, game=None, **_kw: asked.append(game) or {"rc": 0})
    monkeypatch.setattr(deploy, "deploy_journey", lambda *_a, game=None, **_kw: asked.append(game) or {"rc": 0})
    monkeypatch.setattr(cli, "_deploy_cfg", lambda: {})
    monkeypatch.setattr(cli, "_has_unitypy", lambda: True)
    cli.main(["--game", "typed", *map(str, argv)])
    return asked


@pytest.mark.parametrize("argv", [
    ("deploy-campaign", "campaign.toml"), ("deploy-campaign", "campaign.toml", "--apply"),
    ("deploy-journey", "journeys.toml"), ("deploy-journey", "journeys.toml", "--apply"),
    ("lint-campaign", "campaign.toml"), ("lint-journey", "journeys.toml"),
    ("new-campaign", "cave", "--name", "Cave"),
    ("add-battle", "campaign.toml", "--fork-scene", "EF_R007", "--name", "MOTH"),
])
def test_a_verb_of_campaigns_and_journeys_uses_the_game_that_was_typed(tmp_path, monkeypatch, argv):
    """They parsed it and went on without it: a campaign was put into the install that the kit found by itself, and where
    it found none, its message advised to type ``--game``."""
    monkeypatch.chdir(tmp_path)
    campaign.new_campaign("Lamp", "FF9CustomMap-lamp", tmp_path, id_base=6000)
    campaign.add_field(campaign.load_campaign(tmp_path / "campaign.toml"), tmp_path, name="LAMP")
    (tmp_path / "journeys.toml").write_text('[hub]\nid = 5000\n\n[[journey]]\nid = "lamp"\nname = "Lamp"\n'
                                            'campaigns = ["."]\nentry = { campaign = ".", field = "LAMP" }\n', encoding="utf-8")
    assert set(_asked(monkeypatch, argv)) == {"typed"}


def test_a_new_hub_too(tmp_path, monkeypatch):
    campaign.new_campaign("Lamp", "FF9CustomMap-lamp", tmp_path / "lamp", id_base=6000)
    campaign.add_field(campaign.load_campaign(tmp_path / "lamp/campaign.toml"), tmp_path / "lamp", name="LAMP")
    assert set(_asked(monkeypatch, ("new-hub", tmp_path, "--name", "Home", "--story", "lamp"))) == {"typed"}
