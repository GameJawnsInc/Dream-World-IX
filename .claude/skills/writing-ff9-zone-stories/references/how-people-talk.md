# How people talk in a zone's script

Open this before you write or change a spoken line, a look-at text or a sign, and again before you show a draft. The
model to write to is the owner's own scenes in `studies/aerie-campaign/story.toml`: S01 to S06, S08 to S12, S13 as
far as "letting the wind speak for us", and three lines of S14 (its first two, and the one that ends in "Friendly."). The
rest of that file is a draft they have still to revise.

Contents: the size of a window; eight lines before and after; what they teach; marks and spelling; characters from the
game; look-at texts, signs and standing lines; the owner's own lines; the check before you show a draft.

## The size of a window

A window is one `say` line. The script at the end of this page counted these at commit f1e2d3159 (2026-12-22): a word
is a run of letters, digits and apostrophes, and a sentence ends at a full stop, question mark or exclamation mark
before a space, "..." included. The first two columns are S01 to S06 and S08 to S12, before (a5c9be78c) and after the
owner's rewrite. The last is every distinct spoken line of the game's US field text, inside its quotes: background, not
the target.

|  | The draft they rewrote (101 windows) | The owner's scenes (108) | S15 to S28, a later draft (160) | The game (about 12,100) |
| --- | --- | --- | --- | --- |
| Words in a window, mean | 9.9 | 9.2 | 9.3 | 7.9 |
| Longest window, in words | 22 | 20 | 23 | 35 |
| Sentences in a window, mean | 1.9 | 1.6 | 1.8 | 1.4 |
| Windows with three sentences or more | 23% | 10% | 14% | 4% |
| Sentences of three words or fewer | 41% | 31% | 33% | 32% |
| Windows with an exclamation mark (more where a scene has action) | 11% | 8% | 23% | 32% |
| Windows with a question mark | 9% | 9% | 19% | 26% |

- Write about nine words a window and 20 at most, in one or two sentences; allow three in one window out of ten.
- Split a full window in two rather than cut the scene: S01 went from 15 windows to 18 (138 words, then 137).
- Look past the mean: the later draft has it too, and far more windows of three sentences.

## Eight lines before and after

From the owner's commit c6e2c754a and the draft before it. `\u2500` stands for the game's long dash.

| Scene | The draft | The owner's version | What it shows |
| --- | --- | --- | --- |
| S08 | "Freya. That cloth in the nest. That is an Alexandrian tabard." | "Freya. That cloth in the nest is an Alexandrian tabard." | Fragments become one whole sentence. |
| S13 | "Because you'd find out. Because they'll find out. And because I'm so tired of hiding it from the wind." | "I need to tell every Burmecian what we've done." | She gives her reason once, in plain words. |
| S01 | "I am Adelbert Steiner, Captain of the Knights of Pluto, here on the orders of Her Majesty Queen Garnet--" | "I am Adelbert Steiner, Captain of the Knights of Pluto." Then: "Here by order of Queen Garnet Til Alexandros\u2500" | A full window is split. (The owner's line first had "XVII"; the game never numbers her, 35d513c98.) |
| S02 | "Sir Corvin. So you live." | "Sir Corvin, what a relief to see you." | People who know each other show it. |
| S12 | "You taught it to ME." "I did." "And you DESERTED!" | "I've known Konrad since I was just a squire." "He was just as loyal to Alexandria as I." | Who they are to each other is told, not hinted at. |
| S05 | "A Knight of Pluto does not LEAN!" "Then a Knight of Pluto will be flying." | Both cut. It ends on "Lean into it. And keep a hand on the rock." | No comebacks. |
| S06 | "That makes no sense at all." "Not yet." | Both cut. It ends on the cables in front of them. | No closing line that sounds wise. |
| S05 | A narrator: "The wind comes up the cliff all at once, and every flag on the stair snaps straight out." | Cut. The room shakes and Steiner says: "Gah! Freya! The wind... it nearly had me off my feet!" | It happens on screen and somebody reacts. |

## What they teach

- People say what they want, know or regret in whole plain sentences. No line is a puzzle for the player.
- Give an errand or a warning its reason: "If you want to gain the trust of the diaspora, start there." (S02)
- Cut sayings, and any exchange whose point is who has the last word (S01, S02, S05, S06, S10, S12). End on an
  instruction, a fact or an act: "The captain's in her cabin. She'll know why you've come." (S12)
- Use no narrator while a scene plays; all six such lines in S01 to S10 went. Story lint passes `narration`,
  `blackout` and `caption`, so search for them and use `direction` or `do` ([scenes-in-rooms.md](scenes-in-rooms.md)).
  Give the cut line's job to the screen: in S08 Freya now turns and takes her stance before "Steiner! Your sword!"
- Keep courtesy and rank, also in distrust: "I have great respect for you, Lady Freya, but how can we expect to trust our
  oppressors?" (S02). Look titles up: "Sir Freya" is nowhere in the game's field text. The owner made it "Lady Freya" in
  S01; S19 still has it.
- Leave grave speakers a little formal: "But we mustn't let fear deter us." (S04)
- Let humor come from where people stand and what they want, and keep it rare. The owner kept the puddle (S04) and the
  gate sentry's form (S11) and cut the clever answers.
- Where one person speaks four windows running, let somebody ask a question, as the draft of S13 now does (afb204986).
  Watch the words a draft leans on: "Then" opened 17 of the script's 336 lines before that commit, against one in 300 in
  the game.

## Marks and spelling

- For a word or sentence cut off, join the game's long dash, U+2500, to the last letter. Type the character, or
  `\u2500` inside double quotes, in `story.toml` and in a room's `field.toml`. The game has it in 73 spoken lines and
  never writes "--", an em dash or a hyphen between spaces in speech.
- For trailing off, a pause or a late start, use three dots. "..." can be a whole window (Steiner in S13).
- Write a shouted question "!?", not "?!" (508 spoken lines in the game against one).
- Put a word in capitals rarely: 3 of the owner's 108 windows, 69 of the game's 12,127 lines.
- Spell the American way, as the game's US text does: armor, color, honor, rumor, gray, traveled, while (not whilst).
- Leave out asterisks, the speaker's name and quotes round speech: the kit adds the name and the quotes, but only where
  the step or the `[[npc]]` row has a `speaker` (`ff9mapkit/docs/FORMAT.md`). Give every standing line one: none of
  Highgale's 22 has it yet, so they show as bare text, like a sign.

## Characters from the game

- Use a voice study to refuse wrong lines, not to add clever ones. A pass made from the one on Freya and Steiner
  (`studies/aerie-campaign/research/freya-steiner.md`) wrote 17 lines into S01 to S13; the owner kept five, such as "I
  know." The study rules out Freya teasing Steiner or shouting in capitals, Steiner insulting Freya, and "An order is
  an order!" from a man who has broken with his queen.
- Check the manner too (`studies/aerie-campaign/research/dialogue-analysis.md`): the game's Freya asks in 23% of her
  lines and raises her voice in 26%, against 6% and 3% in the owner's scenes, so let her do both in new scenes.
- Look up every game event, name and title a line rests on, first in `studies/aerie-campaign/research/game-lore.md`: S04
  had Steiner in the wrong place when Burmecia fell (dfae94ff2).
- To study someone else, read all their lines first. In `ff9mapkit/ff9mapkit/dialogue.py`, `_text_blocks()` gives the
  field text by block and language, `parse_mes` its entries and `strip_tags` a readable line: the name (Freya and
  Steiner show as Frya and Stnr), a line break, the words in curly quotes. SKILL.md has the command for one room.
- Count questions, pauses, exclamation marks and capitals; list what they call people and what they would never say.
  For a pair, count how often they speak to each other (Freya and Steiner: once, so their bond is ours to write).
- Commit counts, field ids and your own summaries, and keep any quote to a few words. The lines themselves stay in a
  scratch folder: `ff9mapkit/docs/PROVENANCE.md` allows two committed exceptions and no others.

## Look-at texts, signs and standing lines

- A look-at text says what the thing is, then one thing worth knowing, in about 15 words. The owner turned "An iron
  lantern-cage on a stone pillar. It is cold, and empty. Something was torn out of it." into "An empty lantern-cage.
  Looks like something belongs here." (a0d4d36a5). Highgale's 50 average 25 words, unedited by the owner.
- It may name what the picture cannot show, such as fresh grease or a date. It may not contradict the picture, add
  lore nobody agreed to, tell what happens, or hold a person's words without a `speaker`. Read each again after every
  art pass: nine texts in eight Highgale rooms had to change, and one lost an invented line (87937be18).
- A sign keeps its form: the place's name between equals signs, then directions or a notice.
- A standing line, said when you talk to somebody, is one fact or feeling in about 15 words; thanks after a quest are
  shorter still ("You've done it! I missed this light so.", a0d4d36a5). It must not repeat a scene that has played,
  and it must move on with the story: five people in Highgale did not (541339d04).

## The owner's own lines

- Read their uncommitted edits first, carry them over word for word, and never re-polish a line of theirs
  ([SKILL.md](../SKILL.md), "First, whose words are on the page").
- Show slips as a list and let them choose: five were accepted at once (a948abaa4), a sixth was not.
- A remark goes in `studies/<zone>/story.review.toml`: a `[[verdict]]` with the scene's `id` and a `note` that quotes
  the line, says what it contradicts and gives another to try. The owner kept a line of S04 that was called a spoiler,
  and changed it on seeing that Freya tells the Elder what she has just hidden from Ondine (dfae94ff2).
- When a line changes, change the room's copy and look for its words in the standing lines too: two lines cut from S01
  and S02 were still spoken in the rooms nine days later (541339d04).

## Check a draft before you show it

1. From `ff9mapkit/`, run `py -m ff9mapkit story lint ../studies/<zone>`: speakers, casts and flags, but not style.
2. Save this in a scratch folder and run it from the repo root: `py -X utf8 <file> studies/<zone>/story.toml S15 S16` (no
   ids: all of it). It lists windows to look at again (47 of the 101 the owner rewrote, 19 of their own 108), then the
   table's figures. It reads scenes, optional scenes and talks, not look-ats or standing lines.

```python
import re, sys, tomllib
story, ids = tomllib.load(open(sys.argv[1], "rb")), sys.argv[2:]
said = [(b["id"], n["who"], n["say"]) for t in ("scene", "ate", "talk") for b in story.get(t, [])
        if not ids or b["id"] in ids for p in b.get("part") or [b] for n in p.get("lines", []) if "say" in n]
words = lambda t: len(re.findall(r"[\w'\u2019]+", t))
sents = lambda t: [words(s) for s in re.split(r"(?<=[.!?])\s+", t) if words(s)]
LOOK = r"--|[\u2014*]| [-\u2500]|\?!|^\W*Then\b|\b(?![IVX]+\b)[A-Z]{3,}\b|(?i:(arm|col|hon|rum)our|grey|travell|whilst)"
for scene, who, t in said:
    if words(t) > 20 or len(sents(t)) > 2 or re.search(LOOK, t): print(scene, who, t, sep=" | ")
if not said: sys.exit("no spoken lines in " + (" ".join(ids) or "this file"))
n, texts, each = len(said), [t for *_, t in said], [w for *_, t in said for w in sents(t)]
print(f"{n} windows, {sum(each) / n:.1f} words each, longest {max(map(words, texts))}; {len(each) / n:.1f} sentences "
      f"each, three or more in {sum(len(sents(t)) > 2 for t in texts) / n:.0%}; of three words or fewer "
      f"{sum(w < 4 for w in each) / len(each):.0%}; ! and ? in", *(f"{sum(m in t for t in texts) / n:.0%}" for m in "!?"))
```

3. Ask of each line: does its speaker want, know or feel this, and may they tell this person yet? Does it only answer
   back, sum up or sound wise? Do names, numbers, dates and the time of day match the plan (`planning-ff9-zones`)?
4. Give the scenes and the rooms' own texts to an agent that has not read the plan, and ask only for contradictions.
   Such a cold read found most of the holes closed in afb204986.
