"""The two pictures of this study, and where each one's files live.

    house   the outside: the path up to Vivi's house          (field 31520, VIVI_HOUSE/, out/)
    room    the inside: the one round room under the hat      (field 31521, VIVI_ROOM/, out/interior/)

Every script here takes ``--room house`` (the default) or ``--room room``. ``pieces`` maps the render's
object index to the front piece cut from it: the things a character can stand behind.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent

ROOMS = {
    "house": {"id": 31520, "dir": "VIVI_HOUSE", "toml": "vivi_house.field.toml", "out": "out",
              "pieces": {10: "fence", 11: "lantern", 12: "sign", 13: "stump", 14: "mailbox", 15: "birch_front"},
              "mood": ["bv_ent", "bv_csk", "bv_abr"]},
    "room": {"id": 31521, "dir": "VIVI_ROOM", "toml": "vivi_room.field.toml", "out": "out/interior",
             "pieces": {10: "front", 11: "hanging"},
             "mood": ["bv_inn", "bv_wpn", "bv_csi"]},
}


class Room:
    def __init__(self, key="house"):
        r = ROOMS[key]
        self.key, self.id = key, r["id"]
        self.dir = HERE / r["dir"]
        self.toml = self.dir / r["toml"]
        self.art = self.dir / "art"
        self.out = HERE / r["out"]
        self.pieces = dict(r["pieces"])
        self.mood = list(r["mood"])


def from_argv(argv):
    """The room named by ``--room <key>`` in an argument list (default: the house)."""
    return Room(argv[argv.index("--room") + 1] if "--room" in argv else "house")
