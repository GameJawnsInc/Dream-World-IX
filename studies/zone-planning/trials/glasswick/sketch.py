"""Glasswick's rooms as plain blocks: where things stand and how large they are, not how they will look.

    py tools/zone.py sketch studies/glasswick [KEY ...] --png studies/glasswick/sketch.png

One function a room; the shapes and what ``p`` can do are in tools/zonekit/sketch.py. Points are (east, north, up). The places are those
of the [[show]] rows in zone.toml: call ``p.posts()`` at the end of a room to lay the rows over its blocks and see that they agree.
"""
import math

import numpy as np

from zonekit.sketch import rgb

LINE = 700.0                                                    # the Line, over the floor of Low Street
GREEN, ORANGE = rgb("#7df0bd"), rgb("#ff9a35")                  # the town's fire, and Noll's
STONE, SHELL, BRICK, SOOT = rgb("#8b8f88"), rgb("#c3c5bb"), rgb("#7c564a"), rgb("#463a38")
SAND, WET, CRUST = rgb("#b9ad98"), rgb("#7f7a70"), rgb("#ddd8cc")
TIMBER, IRON, DARK, GAPE = "#7a6248", "#4a4f55", "#15181c", "#c9ffe6"


# ---- what several rooms share
def wall(q):
    """A wall's color: bare and shelled up to the Line, brick above it, with a pale band where the two meet."""
    up, along = q[..., 2], q[..., 0] + q[..., 1]
    speck = np.sin(along / 23.0 + 2.0 * np.sin(up / 61.0)) * np.sin(up / 19.0 + 1.7 * np.sin(along / 83.0)) > 0.62
    low = np.where(speck[..., None], SHELL * 0.95, STONE)
    return np.where((up < LINE - 45)[..., None], low, np.where((up < LINE)[..., None], SHELL, BRICK))


def indoors(p, ambient):
    """Lit by its lamps alone, and black where nothing is drawn."""
    p.dark(ambient)
    p.rgb[:] = 0.03


def door(p, west, east, north, up, high):
    p.face([(west, north, up), (east, north, up), (east, north, up + high), (west, north, up + high)], DARK)


def lamp_post(p, x, n, up, color=GREEN, name=False):
    p.box(x - 32, x + 32, n - 32, n + 32, up, up + 470, TIMBER if name else STONE)
    p.face([(x - 55, n - 40, up + 470), (x + 55, n - 40, up + 470), (x + 55, n - 40, up + 560), (x - 55, n - 40, up + 560)], color, glow=True)
    if name:
        p.face([(x - 60, n - 40, up + 210), (x + 60, n - 40, up + 210), (x + 60, n - 40, up + 300), (x - 60, n - 40, up + 300)], CRUST)


def flame(p, x, n, up, high=140):
    """Noll's fire in a lamp."""
    p.card(x, n, up, [(-45, 0), (45, 0), (45, high), (-45, high)], ORANGE, glow=True)


# ---- people, at their measured sizes
def vivi(p, x, n, up=0):
    p.card(x, n, up, [(-95, 0), (95, 0), (60, 215), (-60, 215)], "#3f62a8")
    p.card(x, n - 1, up, [(-45, 170), (45, 170), (45, 245), (-45, 245)], DARK)
    p.card(x, n - 2, up, [(-105, 225), (105, 225), (45, 262), (30, 350), (-45, 262)], "#c79a55")


def quina(p, x, n, up=0):
    p.card(x, n, up, [(-170, 25), (170, 25), (110, 330), (-110, 330)], "#e4c9c6")
    p.card(x, n - 1, up, [(-205, 130), (-110, 310), (110, 310), (205, 130), (150, 120), (-150, 120)], "#cf7a6a")
    p.card(x, n - 2, up, [(-70, 300), (70, 300), (85, 455), (-85, 455)], "#eef0f0")


def noll(p, x, n, up=0):
    p.card(x, n, up, [(-150, 0), (150, 0), (95, 270), (-95, 270)], "#2c2f45")
    p.card(x, n - 1, up, [(-150, 262), (150, 262), (40, 330), (15, 480), (-55, 330)], "#b28a50")


def folk(p, *people):
    """Townspeople: (east, north, color, height), standing on the ground."""
    for x, n, color, high in people:
        p.person(x, n, 0, color, high)


def leader(p, x, n, up):
    (quina if p.zone.rooms[p.key]["leader"] == "quina" else vivi)(p, x, n, up)


TEGEN, MORWEN, PERRAN = ("#8a6f9c", 270), ("#8a5a52", 370), ("#587080", 400)
ONE, TWO, THREE = ("#6d7a72", 390), ("#7c6a5a", 390), ("#6d6a7a", 390)


# ---- the rooms
def strand__last_morning(p):
    p.haze = ("#dfe3df", 90000.0)
    p.flat(-90000, 90000, -8600, 60000, 290, lambda q: np.where((np.sin(q[..., 1] / 130.0 + np.sin(q[..., 0] / 700.0)) > 0.72)[..., None], CRUST, SAND))
    p.flat(-400000, 400000, 60000, 400000, 290, "#7fa3aa")
    p.flat(-90000, 1700, -900, -260, 300, "#a3937a")                        # the road, and on toward the town
    p.face([(1700, -900, 300), (1700, -260, 300), (9300, 46000, 300), (9900, 46000, 300)], "#a3937a")
    for x, n, r in ((-1700, -1500, 330), (700, -1350, 260), (2300, 700, 420), (-600, 900, 500)):
        p.disc(x, n, r, 296, "#c5d6da", squash=0.5)
    x, n, k = 9500, 52000, 1.25                                             # the town: its mound, its roofs, the Cone
    p.drum(x, n, 5200 * k, 3000 * k, 0, 700 * k, "#8f948e")
    for dx, high in ((-3900, 900), (-3000, 1150), (-2100, 980), (1500, 1500), (2300, 1250), (3200, 1000)):
        p.box(x + (dx - 420) * k, x + (dx + 420) * k, n - 3600 * k, n - 2600 * k, 0, high * k, BRICK if high > 1000 else STONE)
    p.drum(x, n - 1500 * k, 1050 * k, 430 * k, 600 * k, 3400 * k, BRICK)
    for i in range(9):                                                      # and its smoke
        p.glow((x + 420 * i, 50100, 4400 + 260 * i), "#8d9293", 900 + 260 * i, 0.30)
    p.glow((x, 50100, 4250), GREEN, 1000, 0.8)
    for x, n in ((9300, 44000), (7900, 34000), (6100, 23000), (4700, 14500), (3700, 8600), (2950, 4700), (2400, 2200), (1950, 500)):
        lamp_post(p, x, n, 300)
    for x in (-3000, -2300, -1600, -900, -200, 500):
        lamp_post(p, x, -150, 300, name=True)
    lamp_post(p, 1250, -150, 300, ORANGE, name=True)                        # Noll's
    p.glow((1250, -190, 815), ORANGE, 260, 0.8)
    quina(p, 30, -560, 300)
    p.stand = (350, -600, 300)


def street(p):
    p.ambient, p.sunlit, p.haze = 0.58, 0.30, ("#cfd8d6", 60000.0)          # in the upper town's shadow
    p.flat(-6000, 6000, -4000, 400, 0, WET)
    p.flat(-6000, 6000, 400, 40000, -4, SAND)
    p.box(30, 3200, 380, 1700, 0, 900, wall, SAND)                          # the Hoist House, under the stair's terrace
    door(p, 180, 740, 378, 0, 620)
    p.box(-3200, -1000, -250, 5000, 0, 1250, wall, SOOT)
    p.box(-3200, -960, -2600, -1000, 0, 1250, wall, SOOT)
    p.box(1000, 3200, -330, 380, 0, 900, wall, SAND)
    p.stairs(880, 1700, -930, -380, 0, 450, 8, STONE)                       # the foot of the Tide Stair
    p.box(900, 3000, -2600, -980, 0, 900, wall, SAND)
    for x, n in ((-900, 480), (-110, 480), (-900, 1500), (-110, 1500), (-900, 2700), (-110, 2700), (-860, -310), (880, -310)):
        lamp_post(p, x, n, 0)
        if n < 1000:
            p.glow((x, n - 40, 515), GREEN, 230, 0.7)
    for r, up, color in ((400, 3, SAND), (270, 6, WET * 0.75), (110, 9, DARK)):                    # the funnel and its rope
        p.disc(-480, 70, r, up, color, squash=0.8)
    for a in range(0, 360, 60):
        x, n = -480 + 430 * math.cos(math.radians(a)), 70 + 345 * math.sin(math.radians(a))
        p.box(x - 16, x + 16, n - 16, n + 16, 0, 230, TIMBER)
    quina(p, -400, -640)
    folk(p, (330, 60, *ONE), (620, 110, *TWO), (330, -430, *PERRAN), (130, -400, *TEGEN), (720, -260, *THREE))
    p.stand = (-60, -650, 0)


def hoist(p):
    indoors(p, 0.30)
    p.lamp((-610, 120, 380), ORANGE, 1.35, 330), p.lamp((600, -700, 500), "#cfe6ea", 0.9, 800)
    p.flat(-900, 900, -1700, 330, 0, WET)
    p.box(-1000, 1000, 330, 420, 0, 1250, wall), p.box(-1000, -900, -900, 330, 0, 1250, wall), p.box(900, 1000, -900, 330, 0, 1250, wall)
    p.box(-330, 370, -520, 60, 600, 640, TIMBER)                            # the hoist, with everything on it
    p.box(-290, 70, -420, -60, 640, 800, "#a9977c"), p.box(110, 340, -380, -120, 640, 860, TIMBER), p.box(-40, 100, -200, -40, 800, 900, "#6f7f9a")
    for x in (-310, 350):
        p.box(x - 7, x + 7, -240, -226, 640, 1500, CRUST)
    p.box(-690, -530, 250, 320, 420, 440, TIMBER), flame(p, -610, 246, 300, 130), p.glow((-610, 240, 365), ORANGE, 460, 0.8)
    p.box(440, 760, 290, 325, 330, 510, TIMBER), p.box(462, 738, 286, 290, 348, 492, "#d8c9a6")
    p.text((600, 285, 420), "No 11", "#3c281c")
    p.drum(-560, -560, 165, 180, 0, 230, TIMBER, lid="#6fa0aa"), p.dome(-560, -560, 72, 205, 140, "#cfe9ea")
    p.box(740, 890, -620, -380, 0, 380, IRON)                               # the winch
    quina(p, 400, -760), folk(p, (-330, -300, *TEGEN))
    p.stand = (-60, -650, 0)


ROWS = (-900, 200, 1400, 2800, 4400, 6300)                                  # the lamps of Low Street, going out to sea


def way(n, off):
    """Low Street seen from the stair: it runs out a little west of north."""
    return -1900 - 0.2 * n + off


def stair__low_water(p):
    p.ambient, p.sunlit, p.haze = 0.50, 0.62, ("#d9e0dd", 60000.0)
    p.flat(-60000, 60000, -6000, 20000, -6, SAND * 0.8), p.flat(-400000, 400000, 20000, 300000, -6, "#7fa3aa")
    p.face([(way(-1500, -625), -1500, 0), (-1000, -1500, 0), (-1000, 0, 0), (way(9000, 625), 9000, 0), (way(9000, -625), 9000, 0)], WET * 0.8)
    for n0, n1, high in ((-250, 850, 1450), (1150, 2150, 1120), (2450, 3600, 1300), (4000, 5300, 1080)):       # the far side of the street
        a, b = way(n0, -640), way(n1, -640)
        p.prism([(a, n0), (b, n1), (b - 1500, n1), (a - 1500, n0)], 0, high, wall, SOOT)
        p.box(a - 620, a - 330, n0 + 260, n0 + 540, high, high + 330, BRICK)                                  # each with its roof door
    p.prism([(-1250, 0), (6000, 0), (6000, 2600), (500, 2600), (500, 1050), (-1250, 1050)], 0, 900, wall, SAND)
    p.box(-1250, -760, -480, 0, 0, 900, wall, SAND)                         # the head of the stair, over the street
    p.stairs(-760, 40, -900, -480, 0, 450, 8, STONE), p.box(40, 460, -900, -60, 0, 450, wall, STONE)
    p.stairs(40, -760, -480, -60, 450, 900, 8, STONE)
    p.box(-1250, -1190, -480, 1050, 900, 1160, STONE)                       # the parapet
    p.box(-620, -300, 560, 860, 900, 1260, BRICK), door(p, -560, -360, 558, 900, 300)                         # the Hoist House's roof door
    p.box(-1020, -950, 270, 330, 900, 1430, TIMBER)                         # the post with the dated marks, clear of the way up
    for i in range(6):
        p.box(-1014, -956, 267, 270, 960 + 72 * i, 984 + 72 * i, CRUST)
    p.box(-86, -34, 300, 352, 900, 1700, TIMBER), p.box(174, 226, 300, 352, 900, 1700, TIMBER), p.box(-90, 230, 294, 358, 1640, 1700, TIMBER)
    p.drum(70, 326, 120, 62, 1370, 1600, "#9c9a6e")                         # the bell
    p.box(480, 1080, 420, 1000, 900, 1500, BRICK, SOOT), door(p, 640, 930, 418, 900, 550)                     # the tide house
    p.box(1330, 1430, 420, 520, 900, 1660, BRICK), p.box(1930, 2030, 420, 520, 900, 1660, BRICK)
    p.box(1280, 2080, 400, 540, 1560, 1700, TIMBER), p.box(1240, 1310, 408, 420, 1230, 1254, IRON)            # the beam with the rule, the low peg
    p.drum(3600, 3300, 1300, 700, 900, 4300, BRICK)
    for n in ROWS:
        for off in (-520, 520):
            lamp_post(p, way(n, off), n, 0), p.glow((way(n, off), n - 40, 515), GREEN, 200, 0.55)
    quina(p, -790, 260, 900), p.person(330, 200, 900, *PERRAN)
    p.stand = (-1120, -260, 900)


def stair__high_water(p):
    stair__low_water(p)
    p.water([(-60000, -9000, LINE), (60000, -9000, LINE), (400000, 300000, LINE), (-400000, 300000, LINE)], "#2f6670", clear=1500.0, least=0.42)
    for n in ROWS:
        for off in (-520, 520):
            p.glow((way(n, off), n - 40, 515), GREEN, 330 + 0.02 * max(n, 0), 0.9 if n < 3000 else 0.65, sunk=True)
    p.glow((way(40000, 0), 40000, 1000), ORANGE, 1150, 1.0, sunk=True)      # the one light, far past the last of them


def yard(p):
    p.ambient, p.sunlit = 0.50, 0.66
    p.flat(-4000, 4000, -4000, 3000, 0, "#a29a8f")
    p.drum(-150, 2150, 1350, 1220, 0, 1500, BRICK, sides=60)                # the Cone and its arch
    p.face([(-430, 806, 0), (130, 806, 0), (130, 806, 600), (-150, 806, 700), (-430, 806, 600)], DARK)
    p.box(560, 1600, 430, 1300, 0, 640, SOOT * 1.3, "#6c5a52"), p.box(1330, 1500, 600, 800, 640, 1050, BRICK)  # the Cooling House
    door(p, 630, 1190, 428, 0, 580)
    p.box(-1040, -960, -3000, -640, 0, 420, BRICK), p.box(-1040, -960, -160, 900, 0, 420, BRICK)              # the wall, and the way in from the gate
    p.box(-1075, -925, -700, -580, 0, 620, BRICK), p.box(-1075, -925, -220, -100, 0, 620, BRICK)
    for x, n, r, high, color in ((-640, 330, 300, 360, "#3768b5"), (-620, -1130, 320, 330, "#d9e6e4"), (960, -260, 350, 390, "#2c6f80"), (960, -1130, 330, 330, "#3f8f62")):
        p.drum(x, n, r, 25, 0, high, color, sides=14)
    p.box(180, 520, -1160, -940, 0, 270, TIMBER), p.box(-1010, -720, 700, 720, 180, 400, "#d8c9a6")           # Kerra's table, the notice
    quina(p, 330, -200), folk(p, (350, -860, "#8a5a52", 410), (-420, -560, *ONE), (330, 330, *TWO), (560, -520, *THREE))
    p.stand = (0, -150, 0)


FURNACES = ((-420, 760), (330, 840), (1240, 730))      # the third against the wall: the gap with the find lies between it and the second


def cone_walls(p, floor, mouths):
    p.flat(-3000, 3000, -3000, 1900, 0, floor)
    p.drum(0, 60, 1720, 1130, 0, 3400, BRICK, arc=(0, 180), sides=56)
    p.face([(-1500, 850, 0), (-1090, 1260, 0), (-1090, 1260, 600), (-1295, 1055, 700), (-1500, 850, 600)], DARK)                    # down to the Ash Drain
    for x, n in FURNACES:
        p.drum(x, n, 310, 310, 0, 620, "#9a7a68"), p.dome(x, n, 310, 620, 400, "#9a7a68"), p.box(x - 60, x + 60, n - 40, n + 80, 980, 2600, "#7a5c50")
        p.card(x, n - 312, 200, [(-120, 0), (120, 0), (120, 180), (0, 240), (-120, 180)], mouths, glow=True)
        p.box(x - 150, x + 150, n - 380, n - 312, 0, 60, IRON)
    p.box(80, 580, -40, 120, 0, 240, TIMBER), p.drum(720, 60, 80, 80, 0, 185, TIMBER, lid=TIMBER), p.dome(850, 10, 62, 20, 100, "#7fc6c0")   # bench, stool, float
    p.box(1330, 1900, -420, 260, 0, 520, "#6d5a50")                         # the oven's tunnel to the Cooling House
    p.face([(1328, -330, 60), (1328, 180, 60), (1328, 180, 400), (1328, -330, 400)], DARK)


def cone(p):
    indoors(p, 0.13)
    for x, n in FURNACES:
        p.lamp((x, n - 420, 330), GREEN, 1.55, 520)
    cone_walls(p, "#8b7f76", GAPE)
    for x, n in FURNACES:
        p.glow((x, n - 314, 320), GREEN, 780, 0.62)
    quina(p, -400, -600), folk(p, (330, -170, *MORWEN), (-560, 180, *ONE), (1040, 160, *TWO))
    p.stand = (0, -550, 0)


def cone_dark__the_fires_out(p):
    indoors(p, 0.07)
    p.lamp((330, 60, 420), ORANGE, 1.7, 460)
    cone_walls(p, "#6e747a", DARK)
    for x, n, r in ((-700, -500, 330), (420, -700, 420), (900, -250, 300), (-250, -900, 260)):
        p.disc(x, n, r, 3, "#5a4a42", squash=0.5)
    flame(p, 330, -45, 240), p.glow((330, -48, 315), ORANGE, 760, 0.85)
    quina(p, -280, -420), folk(p, (560, -230, *TEGEN), (20, -160, *MORWEN), (-260, 120, *TWO), (-560, 40, *ONE), (950, 120, *TWO), (1150, -40, *THREE))
    p.stand = (120, -330, 0)


def lehr(p):
    indoors(p, 0.30)
    p.lamp((-480, -60, 300), GREEN, 0.9, 420), p.lamp((640, -200, 600), "#ffe9c8", 0.55, 600), p.lamp((0, -900, 700), "#dfe9e6", 0.55, 900)
    p.flat(-1400, 1400, -2000, 430, 0, "#8d7c6d")
    p.box(-1200, 1200, 420, 480, 0, 1200, BRICK), p.box(-1300, -1080, -900, 420, 0, 1200, BRICK), p.box(1080, 1300, -900, 420, 0, 1200, BRICK)
    p.box(-620, 760, 120, 420, 0, 500, "#a18672", "#8b7262")                # the oven: hot at the left, for supper at the right
    for x, color in ((-520, GAPE), (-210, "#3f6f5e"), (100, DARK), (410, DARK)):
        p.face([(x, 118, 120), (x + 220, 118, 120), (x + 220, 118, 320), (x, 118, 320)], color, glow=color != DARK)
    p.glow((-410, 110, 220), GREEN, 420, 0.6)
    p.box(-760, -340, 330, 420, 600, 625, TIMBER)
    for i in range(6):
        p.dome(-720 + 66 * i, 350, 25, 625, 62, "#8fe0c0")                  # six glass frogs
    p.box(300, 780, -560, -260, 0, 270, TIMBER), p.dome(540, -410, 120, 270, 70, "#e8dcc4"), p.box(-1060, -640, -620, -200, 0, 170, "#a9977c")   # table, pie, bed
    vivi(p, -330, -760), folk(p, (540, -170, "#e8e2d8", 360), (230, -170, *TEGEN), (-820, -120, "#d8b8c8", 350))
    p.stand = (0, -650, 0)


def drain(p):
    indoors(p, 0.16)
    p.lamp((260, 300, 420), "#8f9ad0", 1.5, 520), p.lamp((-520, -200, 420), GREEN, 0.8, 330), p.lamp((0, -1500, 500), GREEN, 0.7, 700)
    p.flat(-1400, 1400, -2600, 460, 0, lambda q: np.where((np.abs(q[..., 0] - 40) < 90)[..., None], rgb("#4f6a70"), rgb("#74685f")))
    p.box(-1500, 20, 440, 900, 0, 1500, BRICK), p.box(520, 1500, 440, 900, 0, 1500, BRICK), p.box(20, 520, 440, 900, 660, 1500, BRICK)
    p.face([(20, 440, -4), (520, 440, -4), (1500, 9000, -4), (-900, 9000, -4)], "#767ba6", glow=True)         # the evening outside
    p.box(-1500, -760, -2600, 440, 0, 1300, BRICK), p.box(860, 1500, -2600, 440, 0, 1300, BRICK)
    p.flat(-760, 860, -260, 160, 5, "#3c6d74")                              # the sump, and the wheel that empties it
    p.drum(-560, -330, 26, 26, 0, 260, IRON), p.drum(-560, -345, 120, 120, 250, 280, "#6fc6b2", lid="#6fc6b2")
    some = np.random.default_rng(4)
    for _ in range(16):                                                     # drips of old glass
        x, n, long = some.uniform(-720, 820), some.uniform(-200, 420), some.uniform(120, 380)
        p.drum(x, n, 5, 26, 1200 - long, 1200, "#7fd0b0", sides=7)
    vivi(p, -300, -640), folk(p, (690, 330, "#d8b8c8", 350))
    p.stand = (0, -500, 0)


def ribs(p, east, north, radius, foot, high, angles, half, color):
    """A dome's ribs, as strips from its foot to its crown."""
    for a in angles:
        t = math.radians(a)
        for d in range(0, 90, 6):
            e, f = math.radians(d), math.radians(d + 6)
            p.face([(east + radius * math.cos(v) * math.cos(t + s), north + radius * math.cos(v) * math.sin(t + s), foot + high * math.sin(v))
                    for v, s in ((e, -half), (e, half), (f, half), (f, -half))], color)


def ebb(p):
    p.dark(0.40), p.sky("#20294a", "#77799c")
    p.haze = ("#6e7296", 70000.0)
    p.lamp((500, 1450, 620), ORANGE, 2.4, 1050)
    p.flat(-90000, 90000, -8600, 90000, 296, lambda q: np.where((np.sin(q[..., 1] / 160.0 + np.sin(q[..., 0] / 900.0)) > 0.35)[..., None], rgb("#7d82a4"), rgb("#4d5068")))
    p.flat(-400000, 400000, 90000, 400000, 296, "#5c638c")
    p.box(-6000, -2350, -300, 5200, 0, 1700, "#3b3a44")                     # the bank of old brick, and the drain's mouth in it
    p.face([(-2349, -150, 300), (-2349, 350, 300), (-2349, 350, 880), (-2349, -150, 880)], DARK)
    some = np.random.default_rng(7)
    for x, n in ((-1900, 700), (-1500, 1700), (-1050, 600), (-700, 2300), (2000, 1900), (2500, 700), (2950, 2600), (1900, 3600), (-300, 3900)):
        high = some.uniform(160, 460)                                       # stubs of the first town, with weed on them
        p.box(x - 130, x + 130, n - 60, n + 60, 296, 296 + high, "#4a5358"), p.box(x - 140, x + 140, n - 66, n - 60, 296 + high * 0.45, 306 + high, "#33503f")
    p.dome(500, 1500, 900, 300, 1150, lambda q: ORANGE * (0.42 + 0.5 * np.exp(-((q[..., 2] - 420) / 420.0) ** 2))[..., None], glow=True)
    ribs(p, 500, 1500, 912, 300, 1162, range(180, 361, 18), 0.02, "#2d3340")
    p.box(290, 710, 540, 640, 300, 900, "#2d3340"), p.card(500, 538, 300, [(-170, 0), (170, 0), (170, 550), (-170, 550)], "#ffb765", glow=True)
    p.disc(-420, 260, 720, 300, "#3a3c50", squash=0.6), p.disc(-420, 260, 430, 303, "#22232f", squash=0.6)    # the Lodger in its funnel, 1,240 wide and 800 high
    p.dome(-420, 240, 430, 300, 560, "#d9d2c0"), p.dome(-420, -60, 230, 380, 300, "#b9ac94")
    for x, out in ((-850, -60), (10, 60)):
        p.drum(x, 60, 95, 80, 420, 860, "#d9d2c0"), p.dome(x + out, 20, 130, 820, 260, "#efe9da"), p.box(x - 60, x + 60, -330, 0, 420, 520, "#9fc7b4")
    for i in range(14):                                                     # the light on the wet sand, toward the walker
        p.glow((500 + 60 * math.sin(i * 2.1), 480 - 110 * i, 300), ORANGE, 520 - 18 * i, 0.20)
    p.glow((500, 1450, 700), ORANGE, 1900, 0.42)
    p.glow((33000, 200000, 13500), "#e9ecff", 5400, 1.0), p.glow((41500, 200000, 10200), "#cfb4e6", 3600, 1.0)                     # two moons
    quina(p, 720, -600, 300)
    p.stand = (350, -650, 300)


def first(p):
    indoors(p, 0.10)
    p.lamp((60, 200, 330), ORANGE, 1.9, 420)
    p.flat(-2500, 2500, -2500, 1000, 0, "#9a8d80")
    p.dome(0, 0, 960, 0, 1500, lambda q: np.where(((np.sin(q[..., 2] / 46.0) > 0.93) | (np.sin(np.arctan2(q[..., 1], q[..., 0]) * 40.0) > 0.95))[..., None], rgb(IRON), rgb("#2c5c66")),
           arc=(0, 180), sides=60, rings=16)
    ribs(p, 0, 0, 950, 0, 1490, range(15, 180, 30), 0.028, IRON)
    p.drum(60, 300, 230, 210, 0, 190, "#8f7768", lid=DARK), p.drum(60, 330, 230, 150, 190, 330, "#8f7768", arc=(0, 180))           # the hearth
    p.card(60, 240, 175, [(-95, 0), (95, 0), (60, 120), (15, 230), (-20, 130), (-70, 150)], ORANGE, glow=True)
    p.card(60, 238, 180, [(-50, 0), (50, 0), (20, 130), (-25, 90)], "#fff0c0", glow=True), p.glow((60, 236, 270), ORANGE, 620, 0.62)
    p.box(420, 860, 180, 330, 0, 290, "#7f7268")                            # Tegen's bottles: four open, three stoppered
    for i in range(7):
        p.box(452 + 56 * i, 484 + 56 * i, 196, 226, 290, 370, "#9fdccc")
        if i > 3:
            p.box(460 + 56 * i, 476 + 56 * i, 203, 219, 370, 398, "#4a78d0")
    p.box(-860, -480, 120, 300, 0, 210, TIMBER), p.box(-790, -550, 118, 220, 210, 226, CRUST)                 # his letters
    noll(p, -190, 40), quina(p, -600, -420)
    p.stand = (90, -430, 0)
