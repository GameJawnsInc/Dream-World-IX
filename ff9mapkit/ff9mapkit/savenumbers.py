"""The numbers that a player's save knows a mod by, written into its files: the story flags of a room, in its ``[[field]]`` row
of campaign.toml (``flags = N``).

A file that says them can be changed in every other way, and saves go on: rooms can be added, moved and taken out, and two
people can work on it at once. In a file that says none they follow from the places of the rows.

Every function works a :class:`ff9mapkit.rearrange.Change` out and writes nothing.
"""
from __future__ import annotations

from . import campaign as _campaign
from .campaign import CampaignError
from .rearrange import Change, _edit, _room


def another_block(campaign_toml, name: str) -> Change:
    """Give the room ``name`` one more block of story flags, for it has used the ones that its row says."""
    plan, room, _there = _room(campaign_toml, name)
    if not plan.numbered:
        raise CampaignError(f"The rows of {plan.name} say no story flags. There a room gets more with a larger "
                            f"flags_per_field, which gives every room others.")
    free = _campaign.free_flag_blocks(plan, plan.root)
    if not free:
        raise CampaignError(f"There are no {plan.flag_width} story flags left for {name}, in one piece.")
    flags = [*room.flags, *free]
    made = _edit(campaign_toml, lambda raw: raw["field"][room.place].update(flags=flags if len(flags) > 1 else flags[0]))
    return Change([made])
