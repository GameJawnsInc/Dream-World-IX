"""How the story of one campaign starts, as the boxes of a dialog: the ``[journey]`` card of its campaign.toml
(:class:`ff9mapkit.journeystart.Card`), and the room and the entrance it begins by.

:class:`StoryStart` reads the file, says what each box holds, and gives the file's text once somebody has changed them. A
box that still says what it said is not written, and what the dialog does not show (``flags``, ``words``, comments) stays
as it is. No windows, and nothing here writes a file.
"""
from __future__ import annotations

from pathlib import Path

from .. import campaign as _campaign
from .. import flags as _flags
from .. import journey as _journey
from .. import journeystart as _start
from .. import tomltext
from .boxes import BadInput, whole_number

#: What a box is called on the dialog, for a sentence about it.
CALLED = {"party": "Party", "beat": "Story beat", "entrance": "Entrance"}


class StoryStart:
    """The start of the story that begins in the campaign of this campaign.toml. ``joined`` = what a ``journeys.toml``
    adds to it (:class:`ff9mapkit.journey.Joined`), None when none names it."""

    def __init__(self, path, joined=None):
        self.path, self.joined = Path(path), joined
        self.plan = _campaign.load_campaign(self.path)
        self.card = dict(self.plan.journey or {})
        self.campaigns = [(self.plan, self.path.parent), *(joined.leads_on if joined else [])]
        #: whether its rooms are the real game's: a story like that begins anew at every pick, unless its card says else
        self.slice = _journey.is_slice(self.campaigns)
        self.rooms = [m.name for m in self.plan.members]

    @property
    def unread(self) -> str:
        """Why nothing reads this card, as the end of a sentence, or ``""``."""
        return self.joined.card_unread({m.new_id for m in self.plan.members}) if self.joined else ""

    def boxes(self) -> dict:
        """What the boxes hold. An empty one stands for what the file does not say."""
        c, party = self.card, self.card.get("party")
        party = [] if party is None else party if isinstance(party, list) else [party]
        return {"name": str(c.get("name") or ""), "blurb": str(c.get("blurb") or ""), "room": self.plan.entry_name,
                "entrance": str(self.plan.entry_entrance or 0), "party": ", ".join(map(str, party)),
                "beat": "" if c.get("scenario") is None else str(c["scenario"]),
                "resume": not self.slice if c.get("resume") is None else bool(c["resume"]),
                "start_over": c.get("start_over") is not False}

    def also(self) -> str:
        """What else the card sets, which the dialog does not show: ``2 flags, 1 word``, or ``""``."""
        try:
            card = _start.read_card(self.card, "")
        except ValueError:                           # the file's own check says what is wrong with it
            return ""
        return _start.describe(_start.Start(flags=card.start.flags, words=card.start.words))

    def room_sets(self, name: str) -> str:
        """What the room ``name`` changes about the start by itself, as a sentence, or ``""``: its own ``[party]`` and
        ``[startup]`` run when it loads, which is after the card. Only what the boxes are about."""
        room = next((m for m in self.plan.members if m.name == name), None)
        if room is None:
            return ""
        own, when = _journey.room_start(_journey._member_raw(self.plan, self.path.parent, room), custom=self._custom)
        does = [f"{verb} {_start.people(who, self._custom())}"
                for verb, who in (("adds", own.party_add), ("takes out", own.party_remove)) if who]
        if own.scenario is not None:
            does.append(f"sets the story beat to {own.scenario}")
        return f"{name} itself {', and '.join(filter(None, (', '.join(does[:-1]), *does[-1:])))}, {when} somebody walks in." if does else ""

    def changed(self, **now) -> str:
        """The file's text with these answers (:meth:`boxes`' keys). Raises :class:`BadInput` naming the box with a value
        that can't be used, or None when the file can't be edited safely."""
        was, card = self.boxes(), {}
        for key in ("name", "blurb"):
            if now[key].strip() != was[key].strip():
                card[key] = now[key].strip() or None
        if now["party"].strip() != was["party"]:
            card["party"] = [int(p) if p.isdecimal() else p for p in map(str.strip, now["party"].split(",")) if p] or None
            self._check("party", card)
        beat = now["beat"].strip()
        if beat != was["beat"]:
            card["scenario"] = int(beat) if beat.isdecimal() else beat or None
            try:
                _flags.resolve_scenario(beat or 0)
            except ValueError:                       # its own words list every place there is
                raise BadInput("beat", f"{CALLED['beat']}: {beat!r} is no number, and no place in the game's story. Browse… "
                                       f"lists them all.") from None
            self._check("beat", card)
        for key, unsaid in (("resume", not self.slice), ("start_over", True)):
            if now[key] != was[key]:
                card[key] = None if now[key] == unsaid else now[key]
        entrance = whole_number(now["entrance"], box="entrance", what=CALLED["entrance"], lo=0, hi=32767, default=0)
        try:
            return _campaign.set_start(tomltext.read(self.path), room=now["room"] or was["room"], entrance=entrance, card=card,
                                       folder=self.path.parent)
        except _campaign.CampaignError as e:
            raise BadInput(None, f"{self.path.name}: {e}") from None

    def _custom(self) -> dict:
        return _journey.custom_characters(self.campaigns)

    def _check(self, box: str, card: dict) -> None:
        key = {"party": "party", "beat": "scenario"}[box]
        if card[key] is None:
            return
        try:
            read = _start.read_card({key: card[key]}, "")
            wrong = _start.resolve_card(read, custom=self._custom)[1]
        except ValueError as e:
            wrong = [str(e)]
        if wrong:
            said = wrong[0].lstrip(": ").removeprefix(f"{key}: ").removeprefix(key).strip()
            raise BadInput(box, f"{CALLED[box]}: {said}{'' if said.endswith(('.', ')')) else '.'}")
