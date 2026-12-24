# Counterpane: a dream in one long picture

**Status:** built and checked offline, **never run in the game**. One field, id 31800, 2304 x 448, nearly six screens wide.
It needs its first playtest (below). It is also the first field that uses `parallax`, `tint` and `drift`
(`ff9mapkit/ff9mapkit/content/layer_motion.py`), and those were read from the engine's source, not seen.

A quilt runs off a brass bed and becomes the road. It passes a patch of hats that are looking, a table's worth of sewing things,
a hand that holds the road up, and the place where the road comes undone into an eye. Then it climbs onto the same bed again,
the other way round and with the lamp out. Somebody small is asleep in that one, and the dreamer's own hat hangs on the post.
Vivi dreams it, so it is a dream about having been made.

Method and quality are Highgale's ([`../aerie-campaign/artpass/`](../aerie-campaign/artpass/)): rendered in Blender on the
field's own camera, finished in numpy, cut by depth. Black Lantern Village was not used as a model.

## The laws of the picture

- **Hue is place.** The road's color goes once round the wheel from the first bed to the last (`colour.road`): violet, blue, teal,
  green, gold, orange, magenta, violet. One can tell where one is by the color alone, and the end is the beginning.
- **Red is the thread.** It is tied to both beds and runs the whole way, through a needle and a hand. Nothing else is pure red.
- **Warm light is the waking world.** Only the bedside lamp and what it reaches; everything else is lit by the sky.
- **Everything is sewing or sleep.** No mushrooms, melting clocks or neon: the hats are the mushrooms, the moon is a button.
- **It moves the way cloth would have to**: a picture at a time (22 stop-motion films), or as dyes that run (three pictures of
  one light, a third of a turn apart, which add up to a wave that travels: `skyplan.py`, `patchlight.py`).
- **Calm at the left, strange at the right**, and the middle of the road is always free to walk.

## What moves

| Layers | `parallax` | so |
|---|---|---|
| road, beds, hats, hand, thread, everything one can stand behind | none | they are the plate |
| the hills and the village that lives under hats | 0.28 | they lag a little |
| the cloth sky: moon, stars, sheep, scissors, the eye's lids | 0.6 | it lags more |
| what is behind the cut in it: the eyeball, the small lit room in its pupil, the patches that fly in | 0.72 | it lags most |
| the quilt under the hole | 0.45 across, 0.2 up | it lies far below |
| foot rails, lashes, the hat that looks up, blurred pins | -0.35 across, 1 up | nearer than the road, they slide past faster and keep their height in the window |

A layer stands at its authored place when the view is in the middle of its scroll. The sky is only as wide as the view needs, so
if the game ignored `parallax`, there would be black behind the first bed and the moon would hang over the hats: easy to see.

## Two nights

One saved flag, `asleep` (12000), says which one it is. Lying down in the last bed changes the night: the eye shuts under a quilted lid, the hats close
their eyes, Quina has gone and half the night is gone from the thimble, and **where the black mage stood there is one hat more**.
The view leaves the last bed and goes all the way back, and there he is on the first one, while the one it left still stands
beside the last. Lying down again wakes everything, and the mage is back and remembers it. One thing never sleeps: the hat at the
lower edge, on purpose.

The room warps to itself, so its id is written in two places. Deploy it with `--id 31800`, or change both `warp`s.

## The tune

`make/music.py`, a music-box lullaby in three-four time. Six phrases climb a whole tone each, in C, D, E, F sharp, G sharp and A
sharp; while the key rises, the upper octave thins out and a lower one fills in. After the sixth phrase it is the first again:
it always climbs and never gets any higher, as the road's colors go round. The fourth phrase is played backwards.

## Building it

Everything is in `make/`; what it writes goes to `out/`, which is not in git. It needs `bpy`, numpy, scipy, Pillow, opencv,
scikit-image and ffmpeg. From nothing, in this order (well under an hour on four cores):

```bash
cd studies/dreamscape/make
python3 floor.py                                    # the walkmesh
python3 sky.py things 3.0 36 && python3 hills.py 2.2 40
for f in "stream 2.5 24" "sheep 3 28" "scissors 3 28" "lids 3 28"; do python3 films.py $f; done
python3 final.py 40 where eyes breath key sky night # the plate
python3 cut.py && python3 near.py 48 && python3 finish.py
python3 puppets.py 28 && python3 below.py           # the dolls, and whoever walks down there
python3 assemble.py && python3 wire.py              # the PNGs, scene.toml and the marked parts of field.toml
python3 music.py                                    # the tune, on its own
```

`counterpane.field.toml` is written by hand outside its marks: people, texts, scenes, the two nights. `spots.py` says where
everybody stands. After a change of a spot that a picture shows (the new hat stands where the mage stood): `floor`, `final.py 40
night`, `finish`, `below`, `near`, `assemble`, `wire`.

To look at it without the game: `play.py` (single windows, `--tour` for every place in both nights) and `film.py` (the whole walk
as a film). They read the shipped files and take motion and timing from the kit's own modules. The people in them are cloth
dolls, not the game's models. The film's labels are set in Figtree and Caprasimo (open fonts), as `out/fonts/text.ttf`, `name.ttf` and
`title.ttf`; without them it takes a plain one.

## What has been checked, and what that is worth

`python3 checks.py` (a minute), on the files that ship: no window anywhere in either night with a hole in it; the quilt below shows
through the hole and nowhere else; no layer ever shows the edge where it was cut off; the parts laid together are the picture they
came from; nobody is drawn over something nearer (but for 0.003 % of a figure, at edges) or behind something farther; whoever has
walked up against the edge beside a thing to look at stands in its zone. 255 overlays, one fewer than the engine can hold.
`ff9mapkit lint` has two warnings, both meant: the one left behind stands where the player lay down, and the mage stands where the
new hat will be. `ff9mapkit lint-eb` on the built script warns once, of a press that takes control away and never gives it back: that is
the press on the new hat, and entry 26, which answers it, does give it back; the check does not look from one entry into another.
The deploy was rehearsed against a stand-in for the game folder, twice in a row, with other fields in it.

All of that says the files agree with each other and with what the engine's source says. It does not say it looks right.

## The showcase page

`page/` is the source of a page that shows the field to people who do not have it: one can walk the road in a browser, change the
night, pull the layers apart and hear the tune. The artifact is called "Counterpane, a sewn dream". `make/page.py` writes the rest of
it from the shipped files into `out/page/`, and that folder is the artifact (32 MB, most of it the film):

```bash
python3 clay.py 812 42 1072 420 48                  # the unpainted stretch, two minutes, once
python3 page.py                                     # after film.py and music.py; under a minute
python3 pagetest.py 3.2                             # nine moments of the page's player against play.py
```

`page/field.js` draws the field's own layers with the motion, light and film tables of the kit, tick by tick; it has no rule of its own.
Walking in it did show faults of the field: zones that ended twenty units short of the quilt's edge, and a lamp one missed by a step.

## First playtest

It needs this branch's toolkit: `master` does not know the sliding layers yet. On the computer with the game, from the main checkout
(which stays on its branch), and once only; the last line makes the templates from the game, which a new checkout does not have:

```bash
git fetch origin claude/stoic-fermat-lmaecs
git worktree add ../dwix-counterpane origin/claude/stoic-fermat-lmaecs
cd ../dwix-counterpane/ff9mapkit
py -m ff9mapkit extract-templates
```

Look at two things before the deploy, and stop if one is not so:

- 31800 is free: no `DictionaryPatch.txt` of a mod folder that `Memoria.ini` names has a line `FieldScene 31800`. The number cannot be
  another one, for the last bed leads to it.
- `FF9CustomMap/FF9_Data/EmbeddedAsset/Manifest/Sounds/MusicMetaData.txt`, if there is one, names no song from 1000 up. The deploy
  would copy this field's tune over that one, without a backup (*Found on the way*).

Then, from the root of the new checkout, with ffmpeg on PATH for the tune:

```bash
py tools/deploy_field.py studies/dreamscape/DR_COUNTERPANE/counterpane.field.toml --id 31800 --name DR_COUNTERPANE --mod-folder FF9CustomMap
```

Restart the game once (new id, new song, new text), with the music volume above 0, and warp to 31800 (~, *Warp to field*). It is
undone by `tools/scroll_out/revert_deploy_31800.py` in the main checkout. What to look at, in this order, because each needs the one
before:

1. The room is there, and he stands on the quilt, not beside it or in the air.
2. Walk right: the moon falls behind the road, the brass rail at the bottom slides past faster.
3. Stand still: the sky's colors run, light goes through the patches, pins glow, squares float up. No jump anywhere.
4. The films: sheep over the moon, eyes under the hats, the eye's blink, patches into the eye, the walker under the hole.
5. The tune: does it climb without end? Is the join after 68 seconds silent? Nobody has heard it yet.
6. Lie down: lid, white, the long way back, then the new hat. Then the whole way once more, and wake it again.
7. How it runs: 255 layers, 240 MB once unpacked.

## For the owner to decide

- A row "Wake up" for the last bed's menu stands commented out in the logic file: as it is, the dream has no way out.
- Which field leads here, if any. It is reached by warp only.
- Whether anything has to be brighter or calmer on a real screen.

## Found on the way

Two fields that each bring their own `[music] file` and go into the same mod folder get the same song number, and the later one
overwrites the earlier one's tune without a word (`sound.next_free_song_id` looks only at the game's own table). It is older than
this field and not mended here. Until it is, give one of them `song = 9` instead, or a folder of its own.
