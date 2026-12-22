# Glasswick: a glassworks town on a tidal salt flat

> Made on trial with the skill planning-ff9-zones, and kept as an example of a plan in the form `tools/zone.py` reads. The owner has not
> seen it. What two readers found in it: [`../README.md`](../README.md).

*A plan, not yet agreed. Nothing is built.* Ten rooms, one of which comes back changed, and one boss; Vivi and Quina on a side
quest. The commands here and in `zone.toml` say `studies/glasswick`, where a real zone would stand; for `check`, `status` and `sketch` on
this copy write `studies/zone-planning/trials/glasswick`. To go on from there (`rooms` and the room tools) copy the folder to
`studies/glasswick` first: they work only right under `studies/`. Its ids and flags are not reserved: the next real zone gets the same ones, and from then on
the check on this copy says so.

The rooms, doors, beats, flags and what each picture must show are data in [`zone.toml`](zone.toml), and `py tools/zone.py check
studies/glasswick` holds them to the rules. The tables of beats and rooms below are copies for reading: where the two differ,
`zone.toml` counts. How far each room is: `py tools/zone.py status studies/glasswick`.

Glasswick and every name in it are working names. (A wick is an old word for a village, and it is what a lamp burns.)

Contents: [What it is](#what-it-is) · [The fact the place rests on](#the-fact-the-place-rests-on) ·
[Heights and tides](#heights-and-tides) · [What the original game says](#what-the-original-game-says) · [The story](#the-story)
· [Laws](#laws) · [Who is here](#who-is-here) · [Sizes](#sizes) · [The rooms](#the-rooms) · [Cameras](#cameras) ·
[How the tide is made](#how-the-tide-is-made) · [What the story remembers](#what-the-story-remembers) ·
[Fights and rests](#fights-and-rests) · [Not yet played anywhere](#not-yet-played-anywhere) ·
[How it gets made](#how-it-gets-made) · [Four answers no program can give](#four-answers-no-program-can-give) ·
[Open questions](#open-questions) · [What the owner decided](#what-the-owner-decided) ·
[Warnings left standing](#warnings-left-standing)

## What it is

On the coast of the Mist Continent, where a salt flat meets the sea, a small town makes glass. Twice a day the tide comes in
over the lower half of it, higher than anybody's head; the people there hoist their furniture, leave by the roof and wait. The
upper half keeps three furnaces that have never been let go out. It is about a year since the Mist went, and some months before
the game's ending. Vivi and Quina come because Quina caught a fish, there was a bottle in the fish, and in the bottle was half a
letter with a pointed hat drawn on it. The town takes Vivi for Noll, a black mage it lost to the sea in the autumn. Far out
under the water there is a light that everybody can explain and nobody has been to look at. When the two leave, the beam with
the rule that kept the halves apart has become a table, the furnaces burn from Noll's fire, and a lamp post on the flat has his
name on it.

![Every picture of the zone as plain blocks, through its own camera](sketch.png)

*Every room as plain blocks, drawn to scale through its own camera from [`sketch.py`](sketch.py) by `py tools/zone.py sketch
studies/glasswick --png studies/glasswick/sketch.png`. The bright part is what the game shows from one spot. This is about where
things stand and how large they are, not about how they will look.*

## The fact the place rests on

**The sea comes in twice a day over half the town, higher than anybody's head.** It leaves a level mark on every wall, and
everybody calls it the Line. Which side of it you live on decides everything else.

| | Below the Line: Low Street | Above the Line: the Works |
|---|---|---|
| Walls | gray stone and glass brick, shells and weed as high as the water comes | furnace brick, black with soot |
| Doors | two to a house: one that lets the sea through, one in the roof to leave by | one, kept shut against the draft |
| Furniture | hangs on a hoist. What cannot hang is tied to a glass float | heavy, and has not moved in a hundred years |
| Lamps | sealed in glass; they burn on under water | none. The furnaces light everything |
| The day | goes by the tide tables | goes by the shift at the fire |
| Work | rake sand, burn saltwort for its ash, gather shells and driftwood | melt, blow, cool, sort |
| On the hooks by the door | oilskins, stiff with salt | leather aprons, black with soot |
| Where glass begins | on the sand | in the fire |

Everything that glass is made of lies on the flat: sand, shells for lime, the ash of saltwort, driftwood to burn. Only the fire
had to be brought. So neither half can make a bottle without the other, and each believes that glass begins with its own work.

**Why the furnaces never go out.** The town lay at the bottom of the Mist, and a great fire kept the Mist off its streets. (That
is our invention; nothing in the game's text speaks against it.) Then the Mist went, and the reason went with it. The town has
not agreed on a new one.

**What one object says about who left it.** Salt on it: Low Street. Soot on it: the Works. Only Noll's things have both.

### The secret, in things the player sees before anybody says it

| What is true | The thing that says so | Where it is | Said aloud |
|---|---|---|---|
| Noll came off the queen's fleet as cargo | a cask stave with "No 11" burned into it, hung up like a name board | the Hoist House | S03 |
| His fire needs nothing to burn on, and does not need him either | an orange lamp that nobody has filled for half a year | the Hoist House | S11 |
| He worked above and slept below | a stool by the middle furnace with a glass float tied to it | the Cone | S05, S06 |
| The sea is rising | marks above the Line on the post at the stair's head, each with a date, five of them from this year | the Tide Stair | S06 |
| The light began on the night he was lost | the tide log: a summer of clear nights with nothing to see, then one line | the tide house on the stair | S08 |
| Why he went | a notice asking whether to let the furnaces go out, dated the day before | Cullet Yard | S08 |
| A glass pushed down into water keeps its air | an upturned glass in the washtub, with a paper boat dry inside it | the Hoist House | S12 |
| How people leave a drowned house | everything loose in Low Street is tied to a float on a line | Low Street, the Hoist House | S14 |
| The light in the sea is his | its color. Nothing else in town burns orange but the lamp he left | the Tide Stair, the Hoist House | S04, by Tegen. She is told that the first fire was that color too |
| How long he lived | Tegen numbered her bottles. The fifth is in Vivi's pocket. By the hearth stand the first four, empty, and three later ones, never opened | the First Glasshouse | never. A player can count it |
| Something large has come to live out there, and visits with the tide | a roped-off funnel in the sand; a boat with a hole in its bottom; a glass dome rubbed clean on one side | Low Street, the Tide Stair, the Long Ebb | S10 |

## Heights and tides

![The town in section, with its four water levels](section.svg)

Every room has its own floor heights; this table ties them together. Height 0 is Low Street.

| What | Height |
|---|---|
| The floor of the Cooling House, the one dry floor in town tonight | +1,250 |
| **Tonight's high water**, the highest in the tables | **+1,150** |
| Cullet Yard and the floor of the Cone | +1,000 |
| The head of the Tide Stair | +900 |
| **The Line**: an ordinary high water. The ash pits under the furnaces are built down to it | **+700** |
| Low Street | 0 |
| An ordinary low water. The top of the first glasshouse is just below it | -400 |
| The sea bed at the first glasshouse's door | -1,600 |
| **Tonight's low water, the Long Ebb**: twice a year, in autumn and in spring | **-1,700** |

One day carries the whole story, from the forenoon of the Long Ebb to the next forenoon.

| Hour | The sea | The story |
|---|---|---|
| forenoon | out, and coming back | S01 to S03: in along the posts, until it is under the door |
| midday | in, up to the Line | S04 to S08: the town above, and the light |
| afternoon | going out | S09: supper and sleep |
| dusk | the Long Ebb: the sea bed is dry for about an hour and a half | the drain, S10, S11 |
| evening | back over the glasshouse | S12 |
| past midnight | the highest in the tables, over the sill of the Cone | S13 to S15 |
| next forenoon | out | S16 to S18 |

So the four rooms under the open sky by day are only ever seen in one forenoon light, the night is played indoors, and only the
Long Ebb is painted at dusk. That is one hour for each room.

## What the original game says

Looked up in the text of the game's fields. Battle text and the films were not searched. Glassmaking, tides and salt flats are
never mentioned there, and none of our names appears.

| Fact the plan leans on | Field | What it does to the plan |
|---|---|---|
| The Mist goes, comes back for a time near the end of the war, and people talk of it as gone or back | 2105, 2109, 2111, 350, 353 | everybody here counts from "the day the Mist went". Noll came in the week it was back. Whether it is gone for good is never said, so nobody says it here |
| It lay on this continent only, and is bad for people | 1315, 605 | a town at sea level was under it: the old reason for the furnaces |
| Black mages are made out of Mist | 1757 | the rule over the gate is aimed at him |
| The queen's fleet carried black mages, and was destroyed | 1661, 1705, 1706 | where the cask came from, and why so much good timber has come ashore |
| Some mages broke away; most stop about a year after they are made; Vivi, the first of them, may last longer | 1452, 1453, 1458 | why Noll could be here alone, and what happened to him |
| They go by numbers. None in the text has number 11 | (searched) | the stave, and the name the Gaffer read on it |
| They keep a graveyard so as to remember | 3052 | the lamp post with his name |
| Quan, one of Quina's people, fished Vivi out of the sky and brought him up; Vivi says that Quina looks like him | 1950, 1952, 1953 | the Gaffer fished Noll out of the sea. A mage and a Qu at one table again |
| Near his end Quan tells the two of them that what is imagined and shared goes on living, and that one can eat with the imagination | 1953 | why Quina lays a third place |
| Quina swam home across an ocean | 1607 | Quina can leave the first glasshouse at high water, and Vivi cannot |
| Quina divides the world into things to eat and things not to; in the ending Quina cooks for friends | 3059, 3005 | the glass frog that is not bitten stands between the two |
| Vivi and Quina have been in the antlion's pit at Cleyra; that one is usually quiet | 1052, 1060 | they know what a funnel in the sand means. The Lodger is one of its kind |
| Two moons, and their paths are thought to be shifting | 2801 | why each year's tides run higher than the tables say |
| Ships hardly come any more, since there are airships | 605, 620 | why nobody has come to this town from the sea |
| The ending: some time later, Vivi's farewell and his sons | 3000 to 3008 | the latest the story can be. Vivi may know what is coming; nobody else says it |

**Ours, not the game's:** that fire keeps Mist off; that a mage's fire burns on nothing and outlives him; that this town's fire
is sea-green. The first two are what the whole story turns on.

## The story

### Before it begins

A year ago the Mist went, and a few days later the queen's fleet burned. In the week when the Mist came back, a cask drifted in
on the tide with a black mage in it. The stave said "No 11". **Gaffer Morwen**, who runs the furnaces, read it as a name, and he
was **Noll** from then on. He fed her fires all summer with his own. The Works still sent him below the Line to sleep, because
of the old rule cut into the beam over their gate: nothing that comes out of the Mist comes in. In Low Street he had a hammock
in the Hoist House, and a friend, **Tegen**, who is nine.

In the autumn **Reeve Perran**, who keeps the tide tables, put up a notice. There was no Mist, and the sea was coming higher:
should the furnaces be let go out? A town without furnaces has no use for Noll. Tegen had told him what every child here is
told, that the first hearth, in the first town, the one the sea took, has never gone out. The next evening was the Long Ebb. He
walked out to fetch the one fire that nobody could vote on, found it dead, and lit it himself. While he did that the tide shut
the door.

The town saw a light far out in the sea and said the old story had been true all along. Only Perran, who writes down every
night, had seen it begin. He told nobody. Noll lived about ten weeks out there, on crusts that came down to him in a child's
bottles. Then he stopped, as they do. His fire did not.

So there are two fires, each kept in for somebody at the other one: the Gaffer's, for Noll to steer home by, and Noll's, for
whoever might come. In half a year nobody has crossed.

**The letter.** What is left of it is a drawn hat and three or four words, about somebody like him, and the fire. Vivi reads it
as a call. He wrote the same letter for every bottle, and by the hearth there are whole copies. It is to the Gaffer. He can see
her light from where he is; she need not keep it in for him, because he is by a fire too; and if another one like him ever comes
in on the tide, let that one sleep upstairs. The player has had half of it since the first scene.

### In thirteen turns

Under each, the simplest thing these people could do instead, and why they do not.

1. **Half a letter** (S01). Quina caught a fish that tasted of good bread, cut it open, found the bottle, and took it to the
   only person who looks like the drawing. The bottle has Glasswick's mark in its foot, so they come in along the lamp posts.
   - *Why not write back?* There is no name left on it, and no place but the mark.
2. **The wrong hat** (S02). The bell rings, Low Street runs out to meet Noll, and it is Vivi. The sea took Noll in the autumn,
   Perran says, and the letter is one of Tegen's, come back.
   - *Why does nobody wonder about it?* A child has been writing letters to the dead for half a year. They think it is kinder
     not to.
3. **The wrong letter** (S03). The bottle is Tegen's, the fifth she sent. The writing is not. So somebody opened it.
   - *Why does she not tell them?* She does, on the spot. She is nine, and they think she wrote it.
4. **The light** (S04). The sea comes in over the street, the lamps burn on under it, green, and far past the last of them one
   more burns, orange.
   - *Why has nobody been to look?* They know what it is, so nobody saw a reason to. Tegen begged all autumn to be rowed out.
     Since the winter something under the water has holed every boat that went near. On foot it can be reached at the Long Ebb
     and at no other time, and this is the first since.
   - *Does nobody remember that it was dark there all summer?* They do. Since the Mist went, they say, one sees a little farther
     every month.
   - *Does nobody know that color?* Tegen does. The others say that the first fire was orange as well, before the town burned
     wood out of the sea; it is in the story.
5. **Two fires** (S06). Tonight's tide will be over the sill of the Cone, and sea water in a hot furnace bursts it. The Gaffer
   will not draw the fires, because Noll is to find his way home by them.
   - *Why not sandbag the door?* The sea comes up by the ash drain and through the floor as well. Sacks stop a wave, not an hour
     of standing water.
   - *Why not draw them tonight and light them tomorrow?* She has three answers: pots crack when they cool, the Mist did come
     back once, and Noll. The first two are true. Only the third is the reason.
   - *Why does nobody overrule her?* It takes her crew two hours, and not one of them wants to be the one who put out Noll's
     light.
6. **What the reeve saw** (S07, S08). Quina finds out that the fish was fed on this town's crusts. Tegen puts a bottle with
   crusts and a letter down the Ash Drain at every spring tide, and the last of the ebb takes it out to him. There was no light
   before he went, she says, and the reeve writes every light down. The player opens his log at the right night, finds the one
   line, and Perran is standing in the door.
   - *Why has he not told the Gaffer?* She would ask how he knows. It was his notice that sent the boy out.
   - *Why not in the autumn?* He told himself that it could not be reached before the spring. That is not true, and he knows it
     (11).
   - *Why does he not go himself tonight?* He has the bell, and a town to get upstairs. And he does not want to be the one who
     opens that door.
7. **The walk** (S09, S10). They eat, sleep, and go out at dusk through the Ash Drain. The Lodger, an antlion nearly twice as
   tall as Quina, came for the warmth in the winter, and has dug itself in beside the first glasshouse.
   - *Why the drain and not the beach?* By now the flat beyond the street is all funnels. The drain has a brick floor and comes
     out in the first town, close to the glasshouse. It is the way the bottles go.
   - *Why not walk round it?* It lies between them and the only door, and it has felt their steps.
8. **Noll** (S11). He sits by the hearth with his back to them. Vivi speaks to him, and then goes round to the front.
   - *Why did he not walk home the next day?* No tide between then and now has gone low enough to clear the door.
9. **Supper** (S12). The bell rings, and Vivi does not get up. When he does, the drain is under and the sea is at the door.
   Quina cooks a claw of the Lodger on the hearth and lays three places, because one can eat with the imagination (Quan taught
   that), and then swims for the town with one of the whole letters.
   - *Why do they not leave at the bell?* They were told to. It rings while the letters are being read, and it is the player who
     reads on. Then Vivi does not want to leave Noll by himself again.
   - *Why does Quina not take him along?* It is a long way in the dark, over and under cold water. Only a Qu could do it, and
     not with somebody to hold up.
   - *What do they breathe?* The dome is the glass in Tegen's washtub, and this fire uses no air.
10. **The letter** (S13). Everybody is in the one dry room, both halves of the town for the first time. The Gaffer reads it,
    puts on her gloves and goes to draw the fires. Then Perran says what he did.
    - *Why now?* She does not ask how he knows. She has it from Noll.
11. **The boat** (S14). A green lamp comes over the dome, and a line comes down with a stone and a float. One ties on, cuts the
    stone away and goes up: that is how Low Street has always left a drowned house.
    - *Then Noll could have been fetched like this?* Yes, in the autumn, before the Lodger came, by a man who knew where he was.
      Tonight the Lodger is dead, and Perran proves it by doing it.
    - *So did his silence kill him?* No. Mages stop. It cost Noll his last ten weeks among people.
    - *What becomes of Noll?* Vivi sets his hat straight and takes the fire. The glasshouse goes dark and is his.
12. **One tide without a fire** (S15, S16). The sea comes in over the sill, runs down into cold ash pits, and nothing bursts.
    Then Tegen puts Noll's lamp to the wood. It burns orange, and as the wood takes, green. The old story is true from that
    night on: the town's fire is the one from the first hearth.
    - *Did the fires have to go out at all?* It is the one time the town's oldest sentence is broken, and nothing is lost by it.
13. **One table, one post more** (S17, S18). The tide has left the Lodger in Low Street. The beam with the rule is laid on
    trestles and the whole town eats off it. On the road there is a new post. Quina is given a glass frog and does not bite it.
    Vivi takes the name home, to a village where people have numbers.

### Beat by beat

Eighteen beats, and the plot needs every one, so none can be walked past. Two wait for the player: S08 starts at the right page
of the tide log, S12 at Noll's letters (or at the door, for whoever does not read them). What may be missed is small: a fight in
a cellar, four finds, and what people say.

| Beat | Room | Leads | Hour | What the player finds out | What they want next |
|---|---|---|---|---|---|
| S01 | The Post Road | Vivi | forenoon | somebody here wore a hat like his | to know who |
| S02 | Low Street | Vivi | forenoon | he was called Noll, and the sea has him | to know whether that is so |
| S03 | The Hoist House | Vivi | | a child did not write that letter, and his lamp still burns | to see the light |
| S04 | The Tide Stair | Vivi | forenoon | the light, and what the town says of it | to ask those who worked with him |
| S05 | Cullet Yard | Vivi | forenoon | he fed their fires, and was sent below the Line to sleep | to face the one he worked for |
| S06 | The Cone | Vivi | | the furnaces are kept in for him, and will burst tonight | proof, one way or the other |
| S07 | The Cooling House | Quina | | the light is no older than the autumn | to see the reeve's log |
| S08 | The Tide Stair | Vivi | forenoon | it began the night he was lost, and it can be walked to this evening | to go, fed and rested |
| S09 | The Cooling House | Quina | | the way out is open | to get through the drain |
| S10 | The Long Ebb | Vivi | dusk | what comes into town with the tide | to open that door |
| S11 | The First Glasshouse | Vivi | | he is dead | to stay a while |
| S12 | The First Glasshouse | Vivi | | what the whole letter says | to get it to the Gaffer |
| S13 | The Cooling House | Quina | | what Perran did | to get Vivi out |
| S14 | The First Glasshouse | Vivi | | how Noll could have been fetched | to bring his fire home |
| S15 | The Cone, the fires out | Vivi | | the sea does a cold furnace no harm | to light it again |
| S16 | The Cone | Vivi | | the old story is true now | to see the town |
| S17 | Low Street | Vivi | forenoon | both halves can sit at one table | to say goodbye |
| S18 | The Post Road | Vivi | forenoon | his name is on the road | |

**Who leads where.** Vivi in eight rooms, because it is his search. Quina in the Cooling House and the Ash Drain: where there is
food, Quina goes first. That is one leader a room on every visit, as the kit needs, and it gives Quina the scene in which the
letter is read.

**Two parallels, never pointed out.** Quan fished Vivi out of the air; Morwen fished Noll out of the sea. And Quina begins with
one question about anything new, whether it can be eaten, and ends by cooking a supper for somebody who cannot eat it.

## Laws

Three sentences that hold in every room, and one count.

| The sentence | Its reason in the story | Where it starts and stops | The one place it breaks | How to check it |
|---|---|---|---|---|
| **The Line is level.** 700 over Low Street in every picture, and below it nothing of wood, cloth or paper stands loose | the sea draws it twice a day | Low Street, the Hoist House, the Tide Stair. The road and the sea bed lie wholly below it, the rest above | the dark Cone, where wet brick and weed stand above it | against the table in *Heights and tides*, in each room's plan |
| **The town's fire is green, and orange is Noll's.** Nothing else is orange anywhere: no sunset, no rust, no lamplight, and the brick is a purple brown | they burn driftwood, and the salt in it colors the flame. A mage's fire burns on nothing. And amber is the one glass Glasswick has never been able to make | every room | the relighting: orange at the wick, green as the wood takes | count the orange things: the lamp in the Hoist House, the far light, the first hearth, the lamp in the dark Cone, the last post |
| **Every post on the road has a name on it**, somebody the flat has taken | the town puts one up for each of its own | the Post Road only; the lamps in the street have none | the last one: for the first time, somebody who was not born here | walk the road and read |
| *The bottles count.* Thirteen sent, one each spring tide, two a month | Tegen writes the number into the foot | thirteen strokes scratched into the wall by Noll's lamp; the fifth bottle in Vivi's pocket; the first four and three later ones by the hearth | | strokes and bottles, in both pictures |

The player meets the second law first as one odd lamp on a wall, then as a light under the sea, and by the time they see it on
the hearth they know whose it is without being told. What the characters themselves wear is not counted (Vivi's hat stays as it
is).

**What changes steadily from the first room to the last:** it gets wetter underfoot. Dry crust, a wet street, weed, drips, the
sea bed, and then the sea overhead.

## Who is here

Fifteen people besides the pair, seven at most in one room. The figures are the game's own models, standing in. All of them can
walk but the Lodger, which only stands and throws, and so it is dug in.

| Name | Side | What they want | What they hide, and the clue to it | Stand-in model, and what its clips can do |
|---|---|---|---|---|
| **Vivi** | leads | to know who drew that hat | how well he knows what "stopped" means: he asks how old Noll was | `GEO_MAIN_F0_VIV`: sits on the ground, eats, gives and takes, looks up, trips, shivers |
| **Quina** | leads | to know what that fish had eaten | that this is a friend's errand: Quina carries the supper | `GEO_MAIN_F0_KUI`: sniffs, eats, refuses, looks out, and two in water |
| **Noll** | both | somebody to come | everything: he is found in S11 | `GEO_NPC_F0_BMG`, a black mage: sits |
| **Gaffer Morwen** | the Works | to keep the fires in until he is home | that she no longer quite believes it: nobody may move his stool | `GEO_NPC_F0_BBA`, an old woman: sits in a chair, talks angrily, thanks |
| **Reeve Perran** | the stair, between the halves | everybody upstairs before the water | that he saw the light begin: the log | `GEO_NPC_F0_TMM`, a fish man. Besides standing and walking he can do one thing, say sorry. It is kept for S13 |
| **Tegen**, nine | Low Street | Noll back | nothing. Nobody listens | `GEO_NPC_F0_DAF`, a girl of Dali: sits, talks, works |
| **Jory**, her father, hoist man | Low Street | for her to stop writing | that he has not been able to take down the hammock | `GEO_NPC_F0_DAL`: turns a crank, pushes, kneels |
| **Kerra**, cullet woman, keeps the shop | the Works | peace and a fair price | nothing: she says what the others only think | `GEO_NPC_F0_DAW`: greets, works with her hands |
| **Denzil**, cook to both halves | the Cooling House | everybody fed | that he bakes for the bottles: his crusts are too good to be leavings | `GEO_NPC_F0_COK`: fries, carries dishes |
| **The Lodger** | the flat | warmth | | in the room `GEO_MON_F0_CLB`, in battle the antlion: one creature |
| **Mizzle**, **Mundy** | | | | moogles: the Cooling House, the mouth of the drain. Neither writes letters: the mod has room for one that does |

The other six: two rakers, a net mender and an old man below; two blowers above.

## Sizes

`py tools/zone.py sizes` reads the models; it finds Freya a tenth taller than she measures in the game, so the last column takes
that tenth off.

| Who | As the tool reads them, tall and wide | In the game, about |
|---|---|---|
| Vivi | 386, 234 | 350 tall |
| Quina | 505, **452** | 455 tall, 410 wide |
| Noll, a black mage, to the tip of the hat | 552, 386 | 500 tall |
| Morwen, Perran, Jory, Kerra, Denzil | 397 to 454, 219 to 341 | 360 to 410 tall |
| Tegen | 294, 152 | 266 tall |
| The Lodger | | 800 tall, 1,240 wide |

- **Doors stay 620 to 660 high and become 560 wide.** The height is the kit's own, and what two of Dali's doors measure with a
  ruler laid on the picture (an opening about 640 high and 490 wide, fields 351 and 353). The width is for Quina, who would
  brush both posts of a door of 300.
- **450 between drawn things** wherever Quina walks or stands. The kit's minimum is 200.
- **Tables stay 280, seats 180:** the townspeople use them, and Vivi looks small beside them, as he does in the game.
- **Parapets 260**, not the usual 300 to 360: a wall of 320 on the Tide Stair would hide Vivi's face.

## The rooms

| | Id | Room | The one thing its picture must show | Camera | Leads | Hour | Save, fights |
|---|---|---|---|---|---|---|---|
| 1 | 31000 | **The Post Road** `strand` | a line of lamp posts across an empty flat, and at its end a small town under a tall smoking cone | low, wide | Vivi | forenoon | |
| 2 | 31001 | **Low Street** `street` | a wet street, its walls bare and barnacled up to one level line, well over everybody's head | usual | Vivi | forenoon | one set fight, optional |
| 3 | 31002 | **The Hoist House** `hoist` | a bare stone room with all its furniture hanging overhead | usual, indoors | Vivi | | |
| 4 | 31003 | **The Tide Stair** `stair` | the edge of the sea: the street from above, dry, and then drowned to its roofs with its lamps still burning | half low, wide | Vivi | forenoon | |
| 5 | 31004 | **Cullet Yard** `yard` | heaps of broken glass, sorted by color, at the foot of the Cone | from high up | Vivi | forenoon | shop |
| 6 | 31005 | **The Cone** `cone` | three furnaces burning sea-green under a brick cone too tall to see the top of | half low | Vivi | | |
| 7 | 31006 | **The Cooling House** `lehr` | a long low oven with glass cooling at one end and supper baking at the other | usual, indoors | Quina | | save, bed |
| 8 | 31007 | **The Ash Drain** `drain` | a brick culvert hung with drips of old glass, and the evening at its far end | cave | Quina | | three set fights, save |
| 9 | 31008 | **The Long Ebb** `ebb` | a dome of glass on the bare sea floor at dusk, lit orange from inside, and something large dug in at its foot | low, wide | Vivi | dusk | the boss |
| 10 | 31009 | **The First Glasshouse** `first` | one small fire on an old hearth, and somebody in a pointed hat sitting by it with his back to the door | half low, near | Vivi | | |
| 11 | 31010 | **The Cone, the fires out** `cone_dark` | the furnaces cold and black, the wet floor shining, one orange lamp on the bench | as the Cone | Vivi | | |

31011 is kept free for a second Tide Stair, should it be needed; the battles are 31020 to 31024, the scratch rooms 31030 and up.
The whole block of a hundred was free when this was written. Read the live registrations again before the first deploy.

### How they connect

```
 land                                                                                              open sea

 Post Road --- Low Street --- Tide Stair --- Cullet Yard --- Cone --- Ash Drain --- Long Ebb --- First Glasshouse
                   |              ^                |           |        save          boss
              Hoist House - - - - +                +- Cooling -+
                     by the roof, once, in S03        House
                                                    save, bed
```

A line with one ring in its middle, where the town is, and a second way round that opens once. The town itself is four doors
across; the drain and the sea bed add three. Low Street runs north, straight at the far light. The stair climbs east out of it,
the gate leads east into the yard, and the Cone and the Cooling House stand side by side behind that. The drain goes down from
the Cone and out to sea.

| Door | Shut while | What the player is told |
|---|---|---|
| Tide Stair to Low Street | the tide is in (`tide_in`, S03 to S15) | nothing need be said: it is under water |
| Tide Stair to Cullet Yard | before S04 (`gate_open`) | a man stands in the gate, under the rule |
| Cone to Ash Drain | before S09 (`evening`) | hot ash goes down there by day |
| Cone and Cooling House to Cullet Yard | from S09 to S15 (`evening`) | the yard is full of furniture and people carrying it |
| Long Ebb to First Glasshouse | before the boss falls (`lodger_down`) | the Lodger is lying in front of it |
| First Glasshouse to Long Ebb | from S11 (`noll_found`) | the sea is behind it |

After S16 the whole town is open again at low water, with new things to say everywhere and the sea gone from the stair. That is
the walk back to S17 and S18. Walked on paper in the order of the beats, with every gate above: each scene can be reached from
the one before it, no room goes unused, and at the end the town is open and the way out to sea is shut.

### Room by room

**1. The Post Road.** *Being small under a great deal of sky, on ground that is only lent.* The player walks east on a raised
strip of cobbles, past the posts, with pools on both sides. The first half has nothing in it but posts and sky; the town comes
in with the second. The posts stand north of the strip so that their name boards face the walker, and three can be read. S01
plays two thirds of the way along and S18 at the east end, both on open floor 900 by 500 round (700, -600). A pool hides a find.
The new post is a painted piece that appears with `relit`.

**2. Low Street.** *Standing on the bottom of the sea while it is out.* The Line runs along every wall at 700, half as high
again as Quina. Back right is the Hoist House, set into the foot of the terrace; on the right the first steps of the Tide Stair;
at the back left the street runs out over the sand between two rows of lamps. The roped funnel is where the paving stops. The
middle, 1,200 by 600, stays open: six people and the pair stand there in S02, and the long table in S17 (painted, with its floor
closed, by `relit`). Front right, a cellar hatch in the paving, with two Clippers under it for whoever wants a fight.

**3. The Hoist House.** *A home that has been emptied upward.* Everything the family owns hangs at head height on one platform,
and Jory is still cranking. What is left below stands under water twice a day: the winch, a washtub with an upturned glass in
it, and on the back wall Noll's lamp on its bracket, thirteen strokes scratched beside it, and the stave with its number. S03
plays on arrival. It ends in the dark with the sound of water under the door, and the next picture is the terrace. A net on the
wall hides a find. On the last morning the bracket is empty.

**4. The Tide Stair.** *The edge.* From the street the stair climbs in two flights, 0 to 450 to 900, to a terrace with a low
parapet on its west side. Along the terrace, from left to right: the post with the dated marks, the Hoist House's roof door, a
holed boat, the tide bell, the tide house with the log on its desk, and the gate under its beam, with one low peg beside it
where Noll had to hang his apron every evening. S04 plays at the parapet. It ends by loading the room again, and the man who
stood in the gate is gone. In the tide house lies the log. Until S07 Perran sits over it himself; after that it asks which night
to turn to: a summer night (clear, nothing to see), the last spring tide, or the night of the autumn ebb. The right one loads
the room again with S08 waiting. Anybody who climbs up before S03 sees the street dry and the gate barred. Low Street lies 900
below and 1,290 across.

**5. Cullet Yard.** *The most colorful place in the zone, and nobody says good morning.* Seen from high up: a white yard, heaps
of blue, sea-green, clear and bottle-green glass, and no amber. The gate is in the west wall, the Cone's arch and the Cooling
House's door at the back, Kerra's table in front, the notice on the wall to the left. She sells what the queen's fleet has
washed in, which is why a glass town has staffs and armor. S05 plays a few steps inside the gate. The heaps stand 450 apart. The
player crosses it four times, and each time it is another yard: silent; then full of talk about tonight's tide; then with Low
Street's first bundles coming through the gate; and on the last morning empty, because everybody is down in the street. This is
the room to cut if ten are too many.

**6. The Cone.** *Opening an oven door.* Three furnaces in a half ring with green mouths, a floor that shines, and brick going
up out of the picture. In front of the middle one the bench, and beside it Noll's stool with a glass float tied to it. Back left
the arch and the grille of the Ash Drain; on the right the oven's tunnel goes through the wall into the Cooling House. The
front, 1,000 by 600, stays open for S06 and S16. A gap between the second furnace and the third hides a find.

**7. The Cooling House.** *The one room where nobody is from above or from below.* An oven the length of the back wall: glass
cools at one end and supper bakes at the other. A table, a bed, Mizzle by the warm bricks, six glass frogs on a shelf. S07, S09
and S13 play here. From S09 on it is full: the same room with Low Street's people and bundles in it, six of them and the cook.

**8. The Ash Drain.** *Quina's larder.* A brick culvert, whitewashed by ash, hung with drips of old glass that have run down
from the furnaces for two hundred years. Three creatures out of Quina's own home marsh live in it, at three fixed spots, and
Quina can learn something from each. Halfway, a wheel on the left: it empties the sump, and that is the only way across. What
was sitting in the sump is the third fight. On the shelf above it is a chest. Then the sill, Mundy, and the evening. No fight
between that save and the boss.

**9. The Long Ebb.** *The picture the zone was made for.* The drain comes out at the left edge, in a bank of old brick. The
first half is a walk over wet sand between the stubs of the first town's walls, with the lit dome ahead and its light lying
toward the walker. The sea is out of sight; two moons stand over where it went. Then the Lodger's funnel, across the way. S10
starts some 700 before it, on a strip that cannot be walked round. The floor is bare for 3,000 by 900, because the battle's
ground will be made from it. When the fight is won the room loads again and the creature is gone, with one claw standing out of
the sand (painted, by `lodger_down`): nobody stands about after losing.

**10. The First Glasshouse.** *Small, warm, and too quiet.* The nearest camera in the zone: people are drawn nearly twice as
tall as in the Cone, from the same angle, so that it reads as the same room grown small. The hearth, Noll from behind, his
letters on a chest at the left, the bottles on a ledge at the right, the glass going up into the dark. The door is behind the
player. After S11 the player has the room to themselves: the bottles can be counted and the letters read, and the reading is
what S12 waits for. S14 is Vivi alone, and when it starts there is a green lamp above the glass that was not there before
(painted, by `fires_out`).

**11. The Cone, the fires out.** One scene long. The same floor and the same camera, and a picture with one light in it. The
floor is wet from the start: the water itself is heard and told, not seen to come. The cut from here back to the Cone is the
relighting, because a scene cannot light a painted furnace.

## Cameras

Of the 25 rooms of Highgale and the village, 23 look down at between 25 and 37 degrees. A real settlement in the game goes from
looking a little upward to looking down at 54. This zone uses 6, 14, 27, 28, 36 and 48.

| Camera | Looks down | Canvas | Rooms | Why this one, and what it gives | Known? |
|---|---|---|---|---|---|
| `flat` | 6 degrees | wide | the Post Road, the Long Ebb | a flat place needs a horizon. 73 to 80 rows of sky in the window, with the floor raised to 300. Vivi 35 to 43 rows tall | Highgale's `low` (the Signal Tower), which was walked, but never on the wide canvas |
| `shore` | 14 | wide | the Tide Stair | street and horizon in one picture. 40 to 51 rows of sky from the terrace. Vivi 32 to 42 | **new** |
| `hall` | 14 | one screen | the Cone, twice | a wall 1,300 behind the walker is seen to 1,240 high: the furnaces whole, the cone going out of the picture. Vivi 31 to 39 | **new** |
| `hearth` | 14 | one screen | the First Glasshouse | the same angle from nearer. Vivi 52 to 80 | **new** |
| `ext` | 28 | one screen | Low Street | the Line has to be over people's heads and in the window. Vivi 32 to 39 | played in both zones |
| `int` | 27 | one screen | the Hoist House, the Cooling House | Vivi 40 to 54 | played in both zones |
| `cave` | 36 | one screen | the Ash Drain | Vivi 32 to 36 | played in both zones |
| `high` | 48 | one screen | Cullet Yard | the heaps are a pattern only from above. Vivi 23 to 25, the smallest he gets | played at Highgale (the Lift Landing) |

**If a new one fails on its scratch room.** `flat` falls back to Highgale's `low` on one screen, and the walk gets shorter.
`hall` and `hearth` fall back to `int`, and the Cone loses its height. **`shore` has no good way back:** from 28 degrees there
is no horizon and so no far light, and the light would need a picture of its own. So `shore` is tried first.

**Three wide canvases** (Highgale has five): the walk in, the edge of the sea, and the walk out to the boss. Each second half
has its own subject, written in its row.

**What had to be moved while planning.** The check puts every subject through its camera. It caught the hoisted furniture (cut
off at the top), the lamps under the water and the glass frogs (cut off at the edge of the window), and the far light (8 pixels
high, too small to be seen as itself). All are moved or enlarged.

## How the tide is made

Half the town goes under in one picture, the Tide Stair, seen from above. No room is flooded with the player in it, and no room
below the Line is painted twice: nobody can be there.

1. The room is painted at low water. The same scene is rendered again with the sea at 700 over the street, and what differs is
   cut out as layers that lie behind everybody on the terrace.
2. A `[[mechanism]]` with the flag `tide_in` and nothing to press shows those layers and closes the floor at the foot of the
   stair. It is replayed on every entry, so it holds through saving and loading.
3. S03 sets the flag in the Hoist House, and the stair is the next room to load. The player never sees a picture change.
4. S15 clears it, and the next morning the street lies there again.

This is the cheap way: one room, one id, no second set of doors. The kit has it, and it has worked on test rooms (30965 and
30967) but never in a painted one. **Its price is that the sea stands still:** a painted loop cannot be made to wait for a flag.
If a still sea looks dead on the scratch room, the high tide becomes a room of its own (31011), with moving water, a second id
and a second door behind the first in the yard.

The same means makes six smaller changes without a new room: the claw in the sand, the green lamp over the glass, and on the
last morning the beam off the gate, the table in the street, the empty bracket and the new post. If the block should fail, each
of them can be told by a line of text, except the table, which would have to be left out.

What a flag changes is seen when a room loads. So where a room has to change with the party standing in it (S04, S10, and the
page of the log before S08), the scene ends by loading the same room again, under a fade. Black Lantern Village does that in
HM_ELDER.

## What the story remembers

The zone is a New Game of its own, like the other two. So the game's story counter is free, and people read it: S01 sets it to
100, S02 to 200, and so on up to 1,800. A person's row can take only one flag, but a first and a last number, and in a town
where everybody has something new to say after each tide that saves a flag for every pair of lines. Doors, painted pieces and
scenes read flags: the 18 shared ones in `zone.toml`, from 11000 up. Finds, fights and the sluice use the 8 that each room has,
from 10800 up. Neither of our zones uses the counter yet (`examples/stolen-ember` does), so it is on the list of things to try.

## Fights and rests

**Working settings, as at Highgale:** hard; tuned for battle speed 5, where commands play together; a lost fight is a Game Over,
back to the last save. Set fights at named spots and no random ones: none can start in the first 2,400 units after a door, and
few of these rooms are longer. Levels and HP below are the stock fights' own; the copies get theirs in this zone's `BALANCE.md`.

| Fight, save, bed or shop | Room, and the spot | What starts it | The battle it copies | Flag |
|---|---|---|---|---|
| Two Clippers (optional) | Low Street, the cellar hatch, front right | a press, and a question first | `WM_0232`, level 7, 294 HP | the room's own |
| Gigan Toads | the Ash Drain, first bend | a step on the floor | `KM_R002`, level 7, 297 HP | the room's own |
| Sahagin | the Ash Drain, by the wheel | a step on the floor | `KM_R000`, level 18, 1,375 HP | the room's own |
| Anemone | the Ash Drain, in the emptied sump | a step on the floor | `KM_R003`, level 31, 3,586 HP | the room's own |
| **The Lodger** | the Long Ebb, 700 before its funnel | a step, across the whole way in | `CY_E018`, the antlion, level 16 | `lodger_down` |
| Save, bed | the Cooling House: Mizzle by the oven, the bed at the left wall | | | open until S11, and on the last morning |
| Save | the Ash Drain, on the sill: Mundy | | | one door from the boss, no fight between |
| Shop | Cullet Yard, Kerra's table | | | from S04 until they sleep in S09, and on the last morning. Denzil says so before they lie down |

- **The drain has a point.** All four creatures on the way are weak to Thunder, so Vivi has an answer to each. And Quina learns
  from eating them: Frog Drop from the toad, Aqua Breath from Clipper and Sahagin, Bad Breath from the Anemone. That is stock
  data, and the copies keep it.
- **The boss turns that round.** It came for the warmth, so fire heals it, and it is weak to Ice. It is the one fight in which
  Vivi's fire is no use, and the story has said why before it starts. The stock antlion is weak to Ice already.
- **It must be read before it is copied.** Its script ends the fight when 10,000 of its 13,938 HP are left, and it gives no
  experience.
- **Somebody near the start must say that Quina can heal.** At Highgale one healing skill carried both bosses. Here it is White
  Wind, which this pair would have from the start (a cost of 0 in Quina's learn list; the kit can write that, and nobody has
  played it).

**A first look, not a proposal** ([`balance/first-look.toml`](balance/first-look.toml), 400 tries each). Both at level 22 in
shop gear, in the kit's fight simulator. Against the stock antlion Vivi alone ends the fight with three Blizzaras, in 46
seconds. Given 12,000 HP it still loses every time, in about 160 seconds, and by then Vivi has spent 96 of his 106 MP. So more
HP is not the way to make this a boss: it needs sharper teeth, and the fight needs work for Quina. **Quina did no damage in
either:** the simulator does not know the formula for forks, and its careful player heals only with potions. No number for this
pair means anything until that is mended.

## Not yet played anywhere

Each gets a scratch room before any real room is blocked out. Vivi has been walked as the leader on a bench before, Quina never.
(The skill now asks for one more column, *It has worked if*: by what one sees that the test has passed. This plan is older and has none.)

| What the plan wants | Room | Scratch room | If it fails |
|---|---|---|---|
| The `shore` camera, with a drop of 900 beside the walker | the Tide Stair | 31030 | the light gets a picture of its own |
| The tide: layers and floor by a flag that another room sets; and whether a still sea will do | the Tide Stair | 31030 | a second room, 31011 |
| The `flat` camera on the wide canvas, floor at 300 | the Post Road, the Long Ebb | 31031 | one screen each |
| `hall` and `hearth` | the Cone, the First Glasshouse | 31032, 31033 | `int` |
| Vivi and Quina as a party of two; Quina as leader: doors, turning in narrow places, footsteps, the return from a battle | everywhere | 31034 | Vivi leads everywhere, and S13 is played by people |
| Levels, gear and bag set in the first room; White Wind known; a set fight from a step on the floor | | 31034 | |
| The sluice: a wheel the player presses, water gone, floor open | the Ash Drain | 31034 | the sump is dry from the start |
| A bed; a door that turns the player back with a line; people who read the story counter | the Cooling House, the doors | 31034 | a Tent; a person in the way; flags |
| The Lodger's figure in the room and the same creature in battle; the room after the win | the Long Ebb | 31035 | another boss with a body in both places |
| The page of the log: a question whose right answer loads the room again into a scene | the Tide Stair | 31030 | S08 starts when the player talks to Perran |
| The tide bell, as a sound inside a scene | S01, S12, S18 | 31035 | a line of text |
| Salt crust, wet sand, deep water with a lamp in it, green fire and orange fire, seen through every camera at the game's size | everywhere | a render, not a room | it is mended here, not in ten rooms |

**What the kit lacks, in the order it is needed:**

1. *The fight simulator:* the damage formula of forks, a careful player who casts White Wind, the antlion's Sandstorm. After
   that Vivi's and Quina's spells are timed in the game, as Freya's and Steiner's were.
2. *Footsteps* for a leader who is not Zidane. The kit hangs them on his walk; from its code Vivi and Quina would walk in
   silence. Nobody has listened yet.
3. *The art runner:* render a room twice, with one thing in it switched, and cut the difference into layers.

**What the art has to build new.** Nothing in the shared builders makes brick, a furnace, blown glass, open water with things
seen through it, wet sand and salt crust, walls with shells and weed up to a line, or heaps of broken glass. Rope, barrels, a
winch, stone steps, a bell in its frame, still water in a basin and an upturned hull are there.

## How it gets made

The order is the one the last two zones taught
([running-the-work.md](../../../../.claude/skills/planning-ff9-zones/references/running-the-work.md)). Four steps in it are a
recommendation that neither zone has followed yet, each for something that had to be done twice last time: the scene list before
the blockout, the owner playing the blockout, two pilots before the kit is frozen, one look at all rooms together.

| | Step | What it leaves | Who | Before going on |
|---|---|---|---|---|
| 1 | This plan | `README.md`, `zone.toml` | | the owner agrees the story, the rooms and who leads |
| 2 | Scratch rooms, `shore` with the tide first | an answer to every row of the table above | Opus | the owner has walked the tide room and said whether the sea may stand still |
| 3 | A study of how Vivi and Quina talk, from their own lines in the game; the scene list | `story.toml`, 18 scenes, no lines: who stands where, what starts it, what the first view is | Opus | what the scenes need and the kit lacks is listed and begun |
| 4 | The blockout, one room at a time, one commit a room | eleven rooms built in Blender on their cameras, wired and walked | Opus | no warning without a reason |
| 5 | **The owner plays the blockout**, New Game to the end, with draft lines and stand-in fights | their notes, done | the owner | this is the cheapest look at pace, scale and story there will be |
| 6 | Style guide and one brief a room | `brief/` | Fable | every picture's list goes through the check |
| 7 | Two pilots: Low Street and the Cone | two finished rooms, one from each side of the Line, two different cameras; the shared kit | Fable | the owner has walked both |
| 8 | The other eight, one art pass each, three final renders at most | the zone painted | Fable | |
| 9 | All rooms side by side, once | a list of faults by kind, each mended once at its source | Fable | |
| 10 | Final lines, staging, balance, one scene a commit | the zone | Opus, with the owner's words | the owner walks it from New Game to the ending |

- **Blockout order:** Low Street, the Hoist House, the yard, the Cone (its dark state is a copy, wired at once), the Cooling
  House, the drain, the First Glasshouse, the Long Ebb, the Tide Stair, the Post Road. Of two rooms that show each other, the
  one that settles the shared thing comes first (the `[[pair]]` rows).
- **Art order after the pilots:** the Tide Stair first, because both sides meet in it and it holds the sea; the dark Cone in the
  same sitting as the Cone; the Long Ebb once the water and the glass have been through three rooms, and not last.
- **One agent a room**, one room at a time, with a written brief. Fights and balance go to one agent for the whole zone, and to
  the owner one section at a time, one question each.
- **What it cost last time:** Highgale's scratch rooms took an hour. Its first five art passes took 106 to 190 minutes each and
  were each sent back once; its last six took 45 to 75.
- **Not without a word from the owner:** a merge to master, pointing New Game at this zone, a change to a floor that has been
  walked.

## Four answers no program can give

- **What will the player remember?** A glass dome lit from inside, on the bare sea floor at dusk. And supper in it, three places
  laid, with the tide going over the roof.
- **What do they know at the end that they could have guessed at the start?** That the light was Noll's. The lamp nobody fills,
  the log and the number on the bottle all said so. And what the other half of the letter says: that she can let the fire go
  out.
- **Which room is it all for?** The Long Ebb. It has a wide canvas, the most open floor, the only dusk and the only boss.
- **Which room could be cut?** Cullet Yard. The gate would lead straight into the Cone, and the zone would lose its shop, its
  one view from above and the cold welcome.

**Beside a real place.** A settlement in the original game has about ten rooms, one way round, four doors from end to end, 14
people, one save and two shops. Glasswick has ten rooms, one way round and a second that opens once, 15 people, two saves and
one shop. It is seven doors long, because it is a town with a road out to sea at its end, and the second save stands beside the
boss.

**What keeps it from being the lantern village again.** That story is about a light that is gone and has to be brought back.
This one is about a fire that nobody dares to put out.

## Open questions

The plan is built on the answers in the last column.

| | Question | The answer it is built on |
|---|---|---|
| 1 | May Noll be dead when they reach him, some months before the game's ending, with nobody saying aloud what that means for Vivi? | yes |
| 2 | May the town's fire be sea-green, so that orange can belong to Noll alone? | yes |
| 3 | How hard should the fights be? | as at Highgale: hard, battle speed 5, a lost boss is a Game Over |
| 4 | Who does the art? | Opus builds and wires; Fable writes the guide and the briefs, and paints |

Taken for granted, and easy to change now: a New Game of its own; ten rooms and one later state; the names; no random fights;
townspeople who speak plainly, without a dialect.

## What the owner decided

| Date | Question | Answer, with what was turned down |
|---|---|---|
| | nothing yet | |

## Warnings left standing

`py tools/zone.py check` on this plan: 0 errors, 0 warnings, 1 note.

| What it says | Why it stands |
|---|---|
| S13 to S16: nobody says what the player does in them, do they only watch? | They do. Four scenes follow each other between the supper and the morning, and the player walks in none. One reader of the trial called S11 to S16 "close to one long scene", and the other found "little to do after the fight". Whoever takes this plan up has to mend it first, for instance by letting the player draw the three fires as the Gaffer's hands, or row out with Perran |

(Two columns of a beat are younger than the plan and were filled in afterwards from its own paragraphs: `does`, and `clears`,
without which the check held that S16 plays in the Cone after the fires went out.)
