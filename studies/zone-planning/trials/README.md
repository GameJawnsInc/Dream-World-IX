# The trial of 2026-12-22: four plans for two requests

*None of these plans is agreed with the owner, and nobody is building from them.*

Two requests were each planned twice, by separate planners who could not ask anything back. One planner of each pair worked with
what the repository held before; the other had the zone skills and `tools/zone.py` as well. (The three rules in `.claude/rules`
load by themselves when a zone's file is read, so the first pair had seen those.) Two readers judged each pair, in opposite
order and without knowing which plan was which. They were asked to take at least 25 statements from each plan, check them at the
source, answer a dozen questions about both, and say which they would build from.

| Request | Reader | Statements checked (without, with) | Wrong, of those serious (without, with) | Would build from |
|---|---|---|---|---|
| what is left on Highgale, in what order | 1 | 47, 50 | 7 of which 1; 7 of which 0 | the one made with the skills, clearly |
| | 2 | 52, 60 | 8 of which 2; 7 of which 0 | the one made with the skills, clearly |
| a new glassworks town on a tidal flat, ten rooms, one boss | 1 | 56, 68 | 7 of which 1; 6 of which 0 | the one made with the skills, clearly |
| | 2 | 52, 55 | 7 of which 2; 5 of which 0 | the one made with the skills, clearly |

**What made the difference.** Doors into a changed room that work in the engine; the boss's odds measured and not guessed;
subjects that are in the game's window by arithmetic; rooms, doors, flags and ids as data that the tool turns into files; the
owner playing the story before anything is painted; four questions with a suggested answer and not eight.

**What did not.** Both readers of the glassworks plans would rather have *played* the town that was planned without the skills.
What it had is now in planning-ff9-zones, references/the-plan.md, *Is it a place to play?*

**What it cannot show.** Four plans are few, one model made and judged them all, and no zone has been built from either kind.
The skills were still being corrected while the second pair read them: the plans follow an earlier text than the one that is
there now.

## What is here

| | Made | Look at it for |
|---|---|---|
| [`glasswick/`](glasswick/README.md) | with the skills | a whole plan in the form the tool reads: README, `zone.toml`, `sketch.py` and the sheet it draws |
| [`embertide/`](embertide/README.md) | without | a place one would like to walk; [how Vivi and Quina talk](embertide/research/vivi-quina.md), counted from the game |
| [`highgale-rest.md`](highgale-rest.md) | with the skills | what is left on Highgale, with the readers' corrections at the top |

The fourth plan, for Highgale without the skills, is not kept: what it had over the other is among those corrections.

**Taken further.** On the same day Glasswick was carried on in a copy, as far as one gets without Blender and the game: all
eleven rooms wired, drawn flat and linted, the real floors of the Tide Stair, the Long Ebb and the Cone (lit and dark) drawn
from its paragraphs, five rooms built, and then the plan changed under them as an owner would. The tool was mended in some
twenty places for it, and the example in two that nobody could have walked: the way past the post on the Tide Stair, and the gap
behind the third furnace.

## Glasswick: what its readers found

- **Why did Noll not go up on a float?** At an ordinary low tide the sea stands 1,200 over the glasshouse's floor and hardly
  over its roof, and tying on to a float is how Low Street has always left a drowned house.
- **The bottles do not add up.** Three came after he had stopped, so nobody was alive to stand them in the row; and the plan
  does not say how bottles, letters and Quina pass the door of a dome that lies deep under water with a dry floor.
- **Little to do after the fight.** Eight of its eighteen beats come after the boss, and in four of them, S13 to S16, the player
  only watches. `zone.py check` says so since a beat can name what the player does.
- **An antlion lives in the sea** here and nobody explains it. Its fight has no design beyond "healed by fire, weak to ice".
- **S03 lands on the Tide Stair "by entrance 3"**, and a scene cannot name an entrance: the pair would stand at the stair's
  foot, on the floor that the tide has just closed. (It can since then: `then_entrance`.)
- **The lamps under the sea and the far light are first seen at midday.** Nobody has asked whether they read by day.
- **The Long Ebb is hardly a floor.** Through its 6-degree camera the walk to the light, drawn for real, is 14 of the picture's
  448 rows high: it reads as a line.
- Noll lay sealed in his cask from the loss of the fleet (1757) to the week when the Mist came back (2750).
- Three field numbers are wrong, the facts are right: the fleet is in 1661 and 1706, not 1705; the quiet antlion in 1055, not
  1060; talk of the Mist in 350, 354 and 355, not 353.
- It never says that the last battle is over, or where Zidane is, and does not ask the owner whether two moons are still up.
- **The sea need not stand still.** Paint high water as the base with its moving patches, and lay the dry street over it as the
  layer that the flag takes away: the loops always run, and are covered at low water. (Read in the docs, not tried.)

## Embertide: what its readers found

- **The boss has no body.** The old cone that stands up is a model nobody has made, with no check, no step and no price, and the
  plan needs four more. In the room it is paint, which no script can move.
- **It is never seen whole.** On the camera it chose the cone's top is outside the game's window from everywhere on the floor,
  and on the way out to it neither the building nor the sunrise is in the picture.
- **The pair does not run out of MP.** That finding comes from the fight simulator, which knows no formula for forks: Quina
  never strikes in it.
- Aqua Breath, half of the boss's rule, always misses a target that is protected from instant death, as both parts of the copied
  fight are.
- Rooms, doors and flags are tables in prose, and the flags have no numbers. There are about ten more pictures in it than the
  twelve it counts.
- Vivi did not survive a fall from the ship: Quan caught him on a line (1953). And the village knows about the year by then
  (1452).

## What neither had

- How the second of the pair comes and goes: while the player walks, only the leader is on the field.
- Music, and what the town sounds like when the tide is in or the furnaces go out.
- How many hours it is until the owner can play it.
- That Quina can miss a spell for good: eating works only on a target nearly beaten, and a set fight is played once.
