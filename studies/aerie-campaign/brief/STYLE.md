# Highgale Heights: the art style guide

For whoever makes a room's art pass. Read this once, then the room's own brief (`brief/<key>.md`). Written from the
fourteen blockout renders (`out/<key>/flat_blockout.png`), the in-game walk frames and the campaign plan
(`../README.md`). It decides the look of the whole place so that fourteen rooms made one at a time come out as one cliff
on one afternoon.

**What is fixed and what is not.** The plan (`blockout/plans/<key>.py`), the camera and the front pieces' indices are
fixed: the floor has been walked in the game at every height. The picture is open. Where this guide and a blockout scene
disagree about how something looks, the guide wins; where the guide would move the walkable floor, the plan wins, and
the room's brief says so. The tools and the method are Black Lantern Village's (`../village-cave-campaign/README.md`,
*For the art pass* and *The art pass*): the occlusion audit first, the render, the grade against the mood rooms, depth
slices for front pieces, the in-game probe.

---

## The picture in one paragraph

Pale limestone standing out of a lavender sea of Mist, in clear, hard afternoon sun, with the wind always blowing the
same way. At the west end, an old monastery in blue-grey dressed stone: verdigris bells, slate-blue tiles, lines of
prayer flags, nets that comb water out of the fog. At the east end, a neat, tired army camp built out of its own
wrecked airship: pink-red hull planks, cream trim, whitewashed kerb stones. Between them a bare cliff path where both
have left things. **Red means Alexandria and nothing else.**

## The light

- **One sun for every outdoor room.** Keep the blockout's: `direction=(0.55, 0.30, -0.78)`, warm white. That is a sun
  in the west-south-west about 50 degrees up: early-to-mid afternoon. On the usual camera (looking north) the light
  comes from behind the viewer's left shoulder and **shadows fall to the right and up the picture**. A room may tilt the
  sun's height by up to 10 degrees for its composition, never its compass direction: the Bell Loft sees the Spur and the
  Shrine sees the Watch Steps, and their shadows must agree.
- **Shade is blue-violet, never grey-brown.** The sky fills every shadow. A lit face is warm and pale; the same rock in
  shade is two steps darker and clearly cooler. This is what the blockouts lack most: they are one beige.
- **The air is clear near and blue far.** Anything more than a few thousand units away loses contrast and goes toward
  the Mist's lavender. Use it to push far cliffs, pinnacles and the other town back. No fog on the walkable floor.
- **Cloud shadows are allowed, and wanted.** The Heights stand in open sky with a strong wind: big soft-edged shadows
  cross cliffs and yards. Use one or two per room to break a large lit surface and to leave the light on the room's
  subject. They are the fix for "a third of the picture is pale rock".
- **West to east, the place dries out.** Same sun, different air:
  - *The Bells* (M1-M4, P1): moisture off the fog nets. Cooler, greener, shadows a little deeper, moss where water
    runs, damp-dark stone under every net and channel.
  - *The Gale Walk* (P2-P6): bare. The palest rock, the hardest shadows, almost no colour but what people left.
  - *The Spur* (G1-G4): dry and dusty. Warmer ground, bleached timber, pink where there used to be red, dust in the
    air low to the ground.
- **Interiors have their own light and say so in their brief.** The Rain Hall is cool and wet with small warm lamps;
  the Bell Loft is daylight through arches; the Windpipe is dark with shafts; the Captain's Quarters is sun through
  five cracked windows and a stove.
- **Lamps.** Burmecian lamps are small oil flames in stone niches or brass bowls (warm, weak, `#ffb45a`). The camp's
  are iron lanterns with horn panes. Outdoors in this sun a lamp is a prop, not a light, except in a doorway's dark.
  Any lamp that visibly lights the picture gets a lamps-on / lamps-out render pair and its own light layer, as Cliff
  Hollow's did.

**The later rooms change the light on purpose** (they are re-renders of these scenes, made after these fourteen):
- HG_YARD_H, the hunters landed: the weather has turned. High grey cloud, flat cold light, no cast shadows but the
  airship's bulk over the drill square.
- HG_SHRINE_E, HG_GATE_E, HG_YARD_E, the epilogue: **dawn, the sun low in the east**. Every shadow that pointed east
  for the whole game now points west, long, toward the Bells. Gold light, the Mist pink.

## How the picture is seen

- **The game shows a window of the picture, not the picture.** The window is the picture's full width on an ordinary
  room (half of it on a wide one) and **224 rows of its 448**. It follows a point about 300 units above the player's
  feet and stops at the picture's edges (measured on the Signal Tower; `../README.md`, *Left open by the blockout*).
  So from any floor spot the player sees roughly 150 rows above their feet and 70 below.
- **Compose for the window.** Each room's brief names the rows that matter. Whatever lies more than about 170 rows
  above the highest floor or 80 below the lowest is never on screen: make it right and plain, and spend nothing on it.
  The room's signature must sit inside the window from the spots where the player stands to look at it. Check on the
  walk frames (`.harness-runs/*-walk_room/shots/`), not on the whole plate.
- **Values.** The walkable floor is the readable middle. The brightest values are small and belong to the subject (a
  lit bell, whitewash, a mirror, a white flag). Large surfaces are never the brightest thing: a big lit cliff gets a
  cloud shadow, its own cast shadows, or distance. Below a floor's lip the rock goes into the lip's shade and cools
  toward the Mist.
- **Nothing tall near the bottom edge of the floor,** as on Black Lantern Village: it hides walkers and it is the
  occlusion audit's first finding every time.

## The rock

Limestone, the grey of old teeth where the sun is on it. Not sandstone: the blockout's beige is too warm and too even.

- **Structure first.** Thick near-level beds, each a slightly different grey, stepped back or standing out by a hand's
  breadth, cut by vertical joints into blocks and flutes. Reuse and extend Black Lantern Village's `Strata`,
  `rock_block` and `face_strip` (`../village-cave-campaign/artpass/lib.py`). A face is planes, ledges and cracks, not a
  curtain of ripples: several blockouts' cliffs read as hanging cloth.
- **Colour.** Lit `#cfc6b4`, turning `#a59c8e`; shade `#6f7388`; cracks and undercuts `#3c3f52`. Rain streaks run
  dark down from ledges, pale drip-stains under overhangs. Ochre and grey-green lichen in patches on faces the wind
  does not scour (the lee side of buttresses, under ledges).
- **Worked stone is the same rock, squared.** Steps, kerbs and walls cut from it are a shade paler on their worn tops
  and darker in their joints. A stair must read as a stair: a lit tread, a shaded riser, a worn pale stripe up the
  middle. Several blockout flights read as slats.
- **Scale it with something human** in every room: a step, a rope, a cairn, a rag, so a cliff reads as a cliff.

## The Mist

A sea of cloud far below, seen from above. It is the Mist Continent's Mist, so it is faintly violet, never white and
never grey water.

- Top surface `#e9e6ee` where the sun strikes it, body `#c9c6d8`, in gorges and under overhangs `#8e90ad`. Toward the
  horizon it pales into the sky's haze.
- **Soft and slow.** Long low swells and a few towers of vapour, with shadowed troughs between them; wisps climbing
  the faces where the wind lifts it. No hard lumps (they read as snow, as on the Cloister and the Bell Loft blockouts),
  no ripples (they read as sea, as on the Signal Tower's), no discs.
- **It is light but quiet.** Inside the Mist nothing differs from its neighbour by more than a few points of value.
  Its edge against rock is always soft: the rock fades into it over a long gradient.
- **Things stand in it.** Bare pinnacles of the same limestone, far off, cool and pale, give the eye a distance. One
  or two per outdoor room that looks out.
- Where a room looks down a gorge (the Ledge's cleft, the Shrine's gorge), the Mist is the floor of the gorge, in
  shade, and the gorge's walls go blue as they go down.

## The wind

It blows from the west-south-west, off the Mist and up the faces, **the way the shadows point**. Everything loose
streams east-north-east: to the right and a little into the picture on a north-looking camera.

- Flags, pennants, washing, rags, smoke, rope ends, grass heads, a banner's free edge, dust off a yard, feathers.
- Trees and bushes are shaped by it for life: every pine leans east and carries its branches on its east side.
- Nothing hangs plumb outdoors except what is heavy. Indoors, things hang plumb, and that is how a room says it is
  sheltered.
- The Signal Tower's camera looks east, so there the wind blows away from the viewer and to the left; its brief says
  how the pennants are turned to read.
- The Windpipe's frieze shows monks walking east with the wind **behind** them (cloaks and hoods blown forward). The
  blockout has them bowed into it; the art pass re-cuts it.

## Colour

| What | Colour | Where |
|---|---|---|
| Limestone, lit / shade | `#cfc6b4` / `#6f7388` | everywhere |
| The Mist | `#e9e6ee` to `#8e90ad` | below everything |
| Sky, high / at the horizon | `#5f8fc4` / `#c6d8e6` | white cumulus with lavender undersides |
| Burmecian dressed stone, lit / shade | `#9fb0b8` / `#62727f` | the monastery: bluer and smoother than the cliff |
| Burmecian blue | `#2f5f8f` | doors, cloth, banners, the path's rags |
| Slate-teal tile | `#3f6f7c` | Burmecian roofs and caps, in fish-scale courses |
| Verdigris bronze | `#5f9a86` over `#6b4a2a` | bells; brown-gold where hands and clappers rub |
| Prayer flags | blue `#2f6fb0`, white `#efe9dc`, saffron `#e0a83a`, sage `#7fa06a` | the Bells and the path; **no red** |
| Alexandrian red, fresh | `#b3262a` | signal pennants, the crest's rim, cloth kept indoors |
| Alexandrian red, weathered | `#d9958c` to `#e8c4b8` | every plank and awning that has stood in this sun |
| Cream trim | `#e9dcc0` | the stripe on the hull planks |
| Ship timber, bare / silvered | `#8c7a66` / `#a9a39a` | ribs, decks, posts |
| Whitewash | `#f0ede4` | the camp's kerb stones and marks |
| Iron, brass | `#3b3d44`, `#b08a3a` | fittings |
| Rope | `#cdb98a` | Burmecian rope is pale; the camp's is tarred dark `#4a3f35` |
| Cushion plants, moss | `#8fa35a`, `#5f7f3a` | moss only where a net drips |
| Thistle | `#8a5fa8` heads on `#7f927a` | the Spur, and one at the Shrine |
| Lichen | `#c59a3a`, `#9fae98` | sheltered rock |

**The red law.** In the blockouts the prayer flags are a third red. Take it out. A player who has walked the Bells
and the first half of the path without seeing red will notice the red cloth in the Roost's nests without being told,
and will know whose camp the Spur is before the gate. West of the Roost, red appears exactly once, on purpose: the tiny
pennant on the far spur seen from the Bell Loft. Burmecian warmth comes from saffron, bronze and lamp flame.

**Saturation.** The real rooms this is graded against (below) are low in colour: grey rock, pale sky. Keep the
ground and rock near neutral and let cloth, tile and bronze carry the colour, in small areas.

## Plants

Few, low and wind-shaped. This is above the tree line in spirit.

- **Cushion plants and tufts** in cracks and on ledges, pale green, round. The blockout's lime blobs become these:
  smaller, greyer, more of them in the cracks and none on open floor.
- **Waxy rosettes** on the Gale Walk (the Long Ledge's look-at plant): grey-green, thick-leaved, a pale flower spike.
- **Dwarf pines** at the Bells only, growing out of walls and ledges, every one bent east, dark `#2f5a44`. The
  blockout's upright cones become these. None east of the Flag Stair.
- **Moss and fern** only under fog nets, along the stone channels and round cisterns: it marks where the water is.
- **Thistles** from the Shrine eastward, more of them toward the Spur, thick round the camp's edges and the Signal
  Tower. They are the camp's emblem and half of the settlement's final name.
- **Vegetables** in the camp's terraces: rows, stakes, netting against the wind. The only lush green in the east.

## The Bells' kit (Burmecian)

Build each of these once, in a shared library for this campaign (`artpass/lib.py` here, beside Black Lantern
Village's, which stays as it is), and use it in every room it appears in.

- **Two ages of stone.** The monks' work is old, plain and square, lichen-crusted, its carving worn shallow (hooded
  figures, the great bird, bells). The Burmecians' additions are newer, bluer and rounder: scalloped copings, curled
  rain motifs, teardrop finials, cut **over** the older work. Wherever both show, the newer is crisper.
- **Doors.** A keel-topped stone arch, a plank door in Burmecian blue with bronze studs, a lamp niche above it. The
  blockout's lit rectangle with a white square becomes this.
- **Roofs and caps.** Fish-scale tile in slate-teal, a teardrop finial. The blockout's purple pyramids become these.
- **Bells.** Verdigris, a band of raised drops round the shoulder, the clapper tied with a strip of blue cloth so the
  wind cannot ring it. There are nine, and a player who counts must find nine:

  | Bell | Where | Seen in |
  |---|---|---|
  | 1 | the great wind bell | the Bell Loft |
  | 2 | the terrace bell in its frame | the Cloister |
  | 3, 4 | one in a niche each side of the tower's door | the Cloister |
  | 5 | the lift gate's bell | the Lift Landing, the Cloister |
  | 6 | the gale gate's bell | the Cloister |
  | 7 | the rain-shrine's bell, over its lintel | the Rain Hall |
  | 8 | the last bell, on the flagpost | the Flag Stair |
  | 9 | the farthest bell, under the cairn's roof | the Offering Shrine |

  The Windpipe's frieze shows the same nine in a row under the bird's wings. No other bells anywhere (the Bell
  Loft's chimes are armour scraps, and read as scraps).
- **Fog nets.** A fine mesh on a timber frame set across the wind, beaded with water, a split-bamboo or stone gutter
  along its foot running into a carved channel and on to a cistern. Under and along it: damp-dark stone, moss, fern.
  The blockout's white grids become these. They are the reason the Bells can live here; give them care.
- **Prayer flags.** Small squares on a pale cord, each with a faint printed bell or raindrop, frayed on the lee edge,
  the windward flags of a line faded palest. Lines sag and belly east. Blue, white, saffron, sage.
- **The blue rag.** A strip of Burmecian blue tied to a post, a cairn or a peg marks the monks' way along the path.
  It appears at the Flag Stair, the Long Ledge (twice), the Shrine's cleft, the Windpipe's lever, and nowhere on the
  Spur's side past the Roost. Same cloth, same knot.
- **Rope and timber.** Pale rope, pegged pine, iron-capped pegs. Burmecian carpentry is light and lashed.
- **Refugee life.** These are people who fled with what they could carry: bedrolls, clay jars, baskets, a child's
  toy spear, washing in blue and undyed cloth. Nothing matches.

## The Spur's kit (Alexandrian)

- **Hull planks.** Broad planks once red, now pink, each with a cream stripe at the same height where it sat on the
  ship (so on a palisade the stripes wander: the planks were set upright in any order). Rivet heads in rows, rust
  tears under them. Bare silvered wood where paint has gone.
- **Ribs.** The ship's curved frames reused as posts, shores and porch arches. Darker, heavier than the planks.
- **The name.** "THI" on the stern cabin's transom, "STLE" on a palisade plank, in the same cream block letters.
  A painted thistle beside it.
- **Whitewashed stones** edging every path and square, evenly spaced. The camp is kept like a parade ground because
  keeping it is all the soldiers have. Swept earth, straight lines, tools on pegs, everything squared.
- **Whitewash marks every edge they must find in the dark.** The soldiers carry the offerings at night without
  lamps, so the monastery will not see: step nosings, the lip of a drop, a post, the winch's handles are all dabbed
  white. It starts at the Watch Steps' top landing and runs through the camp. West of there, none.
- **Tarred rope.** The camp's rope is dark. The old bridge's and the monks' is pale. At the Shrine's hidden pulley
  and on the cables, dark rope on pale posts says who rigged it.
- **Where the badge was.** Uniform cloth has faded to pink except for a darker square on the chest, where the
  insignia sat before it was cut off. On the washing lines, on a tabard hung on a peg.
- **The crest.** Alexandria's shield, taken down, leaning face to the stone at the gate; its pale outline on the
  cabin's bulkhead. Nobody has thrown it away.
- **Signal pennants.** Long red swallowtails at the gate and the tower: the one fresh red on the cliff, because they
  are replaced. Signal flags in hoists of red, yellow, blue and white at the tower.
- **Dry-stone walls,** dead level, with a cap course. Reed or canvas windbreak screens on timber frames.
- **Lanterns.** Iron, square, horn panes, a ring on top.
- **What is missing on purpose.** No insignia on any soldier's kit or banner. The spear dummies are put away.

## The Gale Walk's kit

- **Plank walks** pegged into the face: runners on joists driven into the rock, struts below, a rope rail on the
  drop side only. Grey, split, patched with newer boards.
- **Cairns** of flat stones as way-marks, a blue rag on top.
- **Old rope work**: the cut bridge's ends, bleached and frayed, the cut itself clean.
- **The monks' carving** on any dressed face along the way, worn nearly flat.
- **What the bird leaves**: white streaks under ledges, a grey feather caught in a crack, from the Long Ledge on, more
  toward the Roost. The Stormroc's feathers are slate grey with a pale shaft, as long as a person; the flock's are
  hand-length.

## Sizes

A standing person is **560** tall in the art (the brief tool's own figure). Several blockouts drew props against a
smaller person. Use:

| Thing | Size |
|---|---|
| Door opening | 420 wide, 720 high |
| Stair | 55 to 65 rise, 100 to 120 going |
| Handrail, parapet | 330 to 360 high |
| Table / stool / bed | 300 / 180 / 200 high |
| Window sill | 320 |
| Prayer flag | 90 square, 140 apart on the cord |
| Hull plank | 200 wide, 1,100 to 1,500 long |
| Fog net frame | 700 high, bays 500 wide |
| Great wind bell | 900 across the mouth |
| A lesser bell | 260 across |

## Rooms that see each other

Each pair must agree in what stands where, its colour and its light. The room named first is the one to change.

| Seen | From | What must match |
|---|---|---|
| The Spur and its tower | the Bell Loft's arches | a rock spur east across the Mist, a timber tower with a mirror's glint and one red pennant; tiny, blue with distance. Use the Tower's proportions, not the first sketch's. |
| The bell tower | the Cloister | the same arches and bell the Bell Loft has inside |
| The monastery's lower gate | the Lift Landing, the Flag Stair | the Burmecian door and cap from the kit |
| The Watch Steps' rim: anchor post, winch ledge, cables, basket | **the Shrine** | the Shrine gains the winch ledge under the far rim and its cables end at that ledge, about 300 south of the bridge line, as the Watch Steps built them |
| The Shrine's prow: posts, stub, hanging walkway, pulley | the Watch Steps | drawn from the Shrine's plan already; match its timber and rope |
| The Roost's bowl and the Mist | the Windpipe's far mouth | pale daylight, a pinnacle, a grey feather on the sill |
| **The camp over the palisade** | **the Spur Gate** | redraw from `plans/yard.py`: the hull's place and size, the stern cabin, the terraces on the east rim at their heights, the tower beyond |
| The Signal Tower | the Drill Yard | deck at 700, mirror 410 across, ladder, mast with hoists: as the Tower was rebuilt |
| The stern cabin's outside | the Captain's Quarters' inside | five stern windows, the second from the east lit, the door on the east, rolled 12 degrees west |

## The real rooms each room is graded against

`blockout/rooms.py` carries these as each room's `mood`; `../field-painting/brief.py --mood` turns them into the
value, saturation and warmth bands the grade pulls the picture onto. They were chosen by eye from the game's own
pictures for light and colour, not for subject.

| Room | Mood rooms | Why |
|---|---|---|
| M1 the Lift Landing | 455, 2300, 851 | Observatory Mountain's crag over cloud; Esto Gaza's cold terrace above a drop; the Burmecian arch in mountain haze |
| M2 the Cloister Terraces | 851, 1058, 455 | Burmecian stone in sun; Cleyra's cathedral yard, blue tile and green in clear light |
| M3 the Rain Hall | 707, 1059, 766 | Gizamaluke's carved teal hall with water; Cleyra's cathedral inside; Burmecia's wet palace stone |
| M4 the Bell Loft | 705, 1059, 502 | the great bell in its carved room; pale stone with tall lights; a timber room with sky in its windows |
| P1 the Flag Stair | 455, 851, 1500 | crag and steps; Burmecian stone; Conde Petie's bright ridge with far peaks |
| P2 the Long Ledge | 455, 456, 1500 | the crag; the summit against sky and cloud |
| P3 the Offering Shrine | 455, 851, 456 | as the ledge, with dressed stone |
| P4 the Windpipe | 703, 707, 705 | Gizamaluke's dark carved cavern to its lit bell room: a wide band, for a dark hall with shafts |
| P5 the Roost | 455, 853, 456 | the crag; the Treno arch's bleached rock and dead trees, for a harsher, bonier light |
| P6 the Watch Steps | 455, 800, 856 | the crag; South Gate's stair up to a citadel; Melda Arch, a mountain gate with red pennants |
| G1 the Spur Gate | 856, 801, 501 | Melda Arch; Bohden Gate's yard of stone and timber; the Cargo Ship's weathered deck in open sky |
| G2 the Drill Yard | 856, 801, 350 | the same two, so the Yard and the Gate grade alike; Dali's village road for pale stone, green and warm earth |
| G3 the Captain's Quarters | 52, 502, 357 | the Prima Vista's meeting room, a ship's cabin with a table; the Cargo Ship's bridge; Dali's windmill loft, a timber room in daylight |
| G4 the Signal Tower | 505, 456, 501 | the Cargo Ship's stern against sky and cloud; the summit's weathervane; the deck |

The caves and interiors use the cool grade (`--warm 0`, neutral gains), as Black Lantern Village's caves did. The
Spur's outdoor rooms may keep a little of the default warmth; the Bells' and the path's should not.

## Order of work

1. **Two pilots that build the kits:** the Cloister Terraces (Burmecian stone, doors, tiles, bells, fog nets, flags,
   the Mist, bent pines) and the Drill Yard (hull planks, ribs, whitewash, dry stone, the tower as seen from afar).
   Everything else reuses what they make.
2. The Bells: the Flag Stair, the Lift Landing, the Bell Loft, the Rain Hall.
3. The path: the Long Ledge, then **the Shrine and the Watch Steps together** (one gorge), the Windpipe, the Roost.
4. The Spur: the Spur Gate (after the Yard), the Captain's Quarters, the Signal Tower.

One or two rooms rendering at a time. A follow-up pass only where the in-game frames show a room is weak.
