# Freya and Steiner in the stock game

What the stock game shows of Freya and Steiner together, to help tune their voices in Highgale Heights
(`../story.toml`). It is a research note: nothing here changes the script.

**How it was found.** The kit's own text reader (`ff9mapkit/ff9mapkit/dialogue.py`: `_text_blocks` and
`parse_mes`) read all 64 US-English field text blocks from the install, about 21,000 lines. The Hades
Workshop exports (`C:\gd\FFIX\reference\test2\`) gave the field and the script function that shows each
line, and `reference/field-manifest.tsv` gave the field names. Then four sweeps were run: every line where
one speaks within a dozen lines of the other; every line of either that names the other, with or without
a title; every Steiner line followed directly by a Freya line, and the reverse; and every field in which
both speak at all. The ATE menus (the windows with the ATE flag) and the battle text blocks were checked
too. The game text stayed in a scratch folder, and nothing of it is in the repo. Below, the game's words
are summarized, with a few very short quotes, each cited by field id.

---

## The headline: they barely talk to each other

The stock game never writes a Freya–Steiner relationship. Measured:

- **Freya never says Steiner's name.** None of her roughly 330 distinct field lines names him or gives him
  a title, and she never uses Zidane's nickname "Rusty" either.
- **Steiner names her three times:** "Miss Freya" once, speaking to Dagger (802); "Freya" once in a
  monologue (1204); and once he shouts her name as he runs into a fight (1202).
- **There is one direct exchange in the whole game,** on the stairs of Alexandria Castle (1202): he
  introduces himself formally, and she tells him to stop talking and fight.
- **No ATE is about the two of them.** No title in the game's ATE menus names both, and no ATE plays a
  scene between them.
- **There is nothing in battle.** The battle text holds no exchange between them. Steiner's few battle
  lines are from disc 1, before he meets her, and the Epitaph's mirror copies of each only announce
  themselves.
- **They are never alone together.** Every scene they share has Zidane, Dagger or the whole party in it,
  and each one talks to the third person, not to the other.

Everything else is one of three things: **sharing a room** (both speak in the scene, to other people),
**one speaking of the other**, or **parallel lines** (the game writes the same moment once for each party
member, so the two voices can be read side by side). So Highgale is writing a relationship that stock
left blank. Stock gives the tone and a few facts to build on, not a model to copy.

---

## The moments, in story order

Kind: **D** direct exchange · **R** one speaks of the other · **S** sharing a scene · **V** parallel lines.

| Disc | Field | Situation | What passes between them | Kind |
|---|---|---|---|---|
| 1 | 611 L. Castle/Guest Room | Signing up for the Festival of the Hunt; Steiner and Dagger watch | Both object to Zidane in their own way: Freya gently tells him off for signing Vivi up without asking; Steiner overhears "princess" and accuses him of plotting. Nothing between the two of them. | S |
| 1 | 600 L. Castle/Royal Cham. | The hunt prizes are given out; a Burmecian soldier brings news that the city is under attack | Freya decides to go home at once. When Dagger wants to go too, Steiner tells her it is "a foreign matter" with nothing to do with Alexandria. He says it to Dagger, not Freya, but it is his stance on her homeland while it burns. | S |
| 1 | 618 L. Castle/Conf. Room | The hunters' feast; Dagger drugs the party and leaves with Steiner | Steiner fusses over the princess and thinks the food is poisoned. Freya wakes later and admires Dagger's nerve. They do not speak to each other. | S |
| 1 | 802 S. Gate/Bohden Sta. | Steiner and Dagger on the road home | Steiner guesses Zidane went to Burmecia "with Miss Freya". It is his only title for her in the game, the same "Miss" he gives "Miss Dagger" on that road. | R |
| 2 | 1205 A. Castle/Chapel → 1223 Queen's Chamber | Dagger, drained of her eidolons, is carried out | Steiner breaks down: he is not fit to be a knight, not fit to live. Freya answers with the fact that matters: "Her heart's still beating." Then she reports nobody followed them, and he turns his anger on his queen. **He feels; she grounds.** | S |
| 2 | 1225 Queen's Chamber | Beatrix turns against Brahne | Steiner refuses to believe the queen meant to kill Dagger. Freya tells Beatrix "It's too late to seek forgiveness!", then that she can still save Dagger, and that she says so because she respects Beatrix's power. Steiner is there. This is how Freya treats an Alexandrian who wronged Burmecia and repents. | S |
| 2 | 1225 → 1203/1204 Staircase, Underground | Freya stays with Beatrix to hold off Zorn and Thorn's monsters; Zidane carries Dagger out; Steiner stops on the stairs | Steiner thinks it over aloud. Beatrix is turning on the queen she served. Freya "lost her comrades" and still protects the princess. The queen will kill them both. Then he asks Zidane to take the princess and goes back. **Freya's example is part of what turns him against his queen.** It is the most telling line in the game about how he sees her. | R |
| 2 | 1202 A. Castle/Staircase | Steiner reaches Beatrix and Freya in the middle of the fight | He shouts both names, gives his full rank, and asks the honour of helping these "brave knights". Freya cuts him off: "Enough with your babble! Fight!" **The one direct exchange.** He calls her a knight without being asked; she meets his ceremony with impatience, and fights beside him. | **D** |
| 2 | 956 Gargan Roo/Last Stop; 1315 Lindblum/Town Walls; 1609 Mdn. Sari/Cove | Zidane and Dagger, separated from the others | Other people now name them together. Dagger worries about Freya, Steiner and Beatrix left behind. Zidane lists the ones who stayed to fight and ends with "even Steiner", and later counts the same three among those who helped Dagger. To the others, they are the three knights who held the castle. | R |
| 3 | 1811 Courtyard, 1823 Hallway | The coronation: the party visits Garnet | Steiner threatens Eiko and bars the party, then softens for Vivi. Freya calms Eiko and pushes Zidane to say something to Garnet. Steiner's suspicion never falls on Freya. | S |
| 3 | 2169 L. Castle/Conf. Room | The council after Alexandria is destroyed | Freya sees it as politics: four nations have fallen, and Kuja must be stopped. Steiner answers "Indeed!", **the only time he agrees aloud with something she has said.** Steiner grieves; he does not know what became of Beatrix. | S |
| 3 | 2253, 2258 Oeilvert | The faces in the walls, the runes | Steiner shrieks at the face and scoffs that Zidane is making the runes up. Freya is wary but curious, asks whether it is friend or foe, and keeps her formal turns of phrase. | V |
| 3 | 2200–2222 Desert Palace | Kuja's hostages; Cid rescues them | Locked in, Steiner swears revenge and quotes chivalry, while Freya condemns Kuja and, when it looks like the end, says Fratley's name. When Cid saves them, Steiner calls him Regent Cid and "sire"; Freya calls him Lord Cid and an angel. | V |
| 3 | 2301 Esto Gaza/Altar | The bishop who stood by and watched | Steiner is outraged that a man of the cloth would look away; Freya offers to put the man's soul to rest herself. Both angry; Freya is the more lethal. | V |
| 3 | 2500, 2504, 2512 Ipsen's Castle | Amarant goes off alone | Steiner calls Amarant a selfish fool. Freya asks Zidane if he is sure, and later pities Amarant. At the trap, Steiner stammers that he was never fooled; Freya admires how clever it was. | V |
| 3 | 2852, 2855 Hilda Garde 3, Blue Narciss | Talking to the party on the voyages | Steiner thinks of the princess and promises Kuja will pay; Freya wonders whether airships would have helped Burmecia, and why Kuja took Eiko. | V |
| 3 | 2657 Bran Bal/Storage | Dagger faints and remembers the eye in the sky that burned Madain Sari | Steiner blurts out that the same ship killed Her Majesty, and Zidane snaps "Rusty!". Freya says how terrible it is and plays it down for Eiko. Steiner tactless, Freya tactful. | S |
| 3 | 2706, 2707 Pand./Hall | Zidane goes on alone; the party follows in pairs | Freya and Amarant come first and scold him. Steiner and Quina fight for him, and Steiner reminds him he has not yet decided whether Zidane is fit for the princess. The game pairs them each with someone else. | S |
| 3 | 2711, 2715, 2717 Pandemonium | The controls; the "why we live" speeches; the escape | Steiner orders and Freya suggests (the same plan in both voices, 2711). On why they live, Steiner says who he is is his own question to answer; Freya says we live to learn from the past, not to forget it (2715). Steiner would "commandeer" the ship; Freya would "seize" it (2717). | V |
| 4 | 2753 Invincible/Core | Escaping Terra; then the party talks on the ship | Steiner leads off confidently. Freya overrules him: where is Quina, "Save it for later!", get the ship moving. Talking afterwards, Steiner says he often thought of giving up his knighthood after Alexandria fell; Freya never thought their meeting again in Lindblum would bring them this far. | S/V |
| 4 | 3059 Mage Village/Item Shop, 3050 Mage Village/Entrance | Before the end | Freya talks with Amarant about protecting the black mages' short lives; Steiner, right after, with Dagger about telling Cid. Each has an endgame partner, and it is not the other. | S |
| 4 | 2900, 2915 Memoria | Voices and visions | Freya suggests Zidane is hearing things; Steiner hears nothing. Side by side, nothing more. | V |
| 4 | 2928 Hill of Despair | Lending Zidane their strength | Steiner: unworthy as he is, he gives his power. Freya: she leaves it all in Zidane's hands. | V |
| 4 | 2930 last/cw mbg 0 (the Iifa Tree) | Zidane goes back for Kuja | Freya says first that she is coming too; Steiner follows her lead, saying the "principle of knighthood" means helping a comrade. Freya scolds Zidane for not being honest, then says goodbye. Steiner turns back to the princess. **She moves first; he follows.** It is the nearest thing to a second exchange. | S |
| end | Ending (block 187, fields 3000–3012) | The epilogue | Apart. Freya is with Fratley, who still does not remember their past, and chooses to cherish the present while Burmecia is rebuilt. Steiner chases Beatrix and swears never to lose her again; at the play he is announced as "Lord Steiner". | — |

Other people's names for them, for reference: the Cleyran oracles call her "Lady Freya" (1051); an
Alexandrian soldier calls her "Miss Freya" on Garnet's orders (1866); Tot calls him "Master Steiner"; his
knights and Brahne call him "Captain Steiner"; the ending calls him "Lord Steiner".

---

## The patterns

### How they address each other

- **Steiner to Freya:** "Miss Freya" once early (802), plain "Freya" when it is serious (1204, 1202), and
  he counts her among the "brave knights" (1202). He never calls her "Lady Freya" in stock. **He never
  insults her,** and that stands out: he calls Zidane a thief, a monkey and a scoundrel, Amarant a selfish
  fool (2500), and he threatens Eiko with the dungeon (1811).
- **Freya to Steiner:** nothing. She never names him or gives him a title. The one line aimed at him is
  an order (1202). For comparison, her other titles: "Sir Fratley", "Lord Cid", "His Majesty" (the
  Burmecian king), "Your Highness" (Puck), and "Dagger" for Garnet (seven lines to one over "Garnet").
- **Teasing Steiner is Zidane's job.** Zidane calls him "Rusty" (1225, 2500, 2657). Freya never joins in.

### What they argue about

Never anything, on screen. The friction stock sets up is never played out:

- **Loyalty and borders.** In disc 1 Steiner defends his queen to strangers (a customer in a Lindblum
  weapon shop, 562) and calls Burmecia's war "a foreign matter" (600), on the day Freya's city is attacked by that
  queen. He never takes it back to her face, and she never brings it up. **The debt is still open at the
  end of the game.**
- **Ceremony against action.** His full-rank introduction meets her "babble" (1202); his confident lead
  meets her "Save it for later!" (2753). Each time she is right and he falls in behind her.

### Where they respect each other

- **His respect is said aloud and has consequences:** her loss and her loyalty to Dagger are one of the
  two examples that turn him against Brahne (1204), and he calls her a knight (1202).
- **Her respect is never said; it shows in what she does.** She takes him at her side without comment and
  never mocks him. When she does acknowledge an Alexandrian knight out loud, it is Beatrix (1225), and
  only after refusing to forgive her.

### Humour

- **Steiner is funny without meaning to be:** the "armor collector" cover story (562); the Lindblum ATE
  where he gives his full title to a street mage, who laughs at him and tells him to scrape off the rust
  (550–572); the poisoned-food panic (618); flustered denials (2504). Plus bluster: *Hmph*, *Bah*,
  stammers, CAPITALS.
- **Freya's humour is dry and rare:** "The fruits of my training, I suppose" if she wins the hunt (600),
  a jab at Zidane during the hunt (559), laughing at Amarant for falling for a childish trick (1906). None of it is
  ever aimed at Steiner.

### How it changes over the game

1. **Disc 1, strangers in the same rooms.** She is Zidane's friend and he is the princess's guard. She is
   "Miss Freya" to him, and he never comes up for her.
2. **Disc 2, the turning point (Alexandria Castle).** He sees in her the loyalty he wants for himself,
   breaks with his queen and fights beside her. From then on other people name them as a unit.
3. **Discs 3–4, comrades in a big party.** No more personal moments. Their voices run in parallel, and
   each pairs off with someone else (Freya with Amarant; Steiner with Vivi, Quina or Dagger). At the very
   end she volunteers first and he follows, calling it a knight's duty to a comrade.
4. **Ending, apart.** Freya is in Burmecia with a Fratley who does not remember her; Steiner is at the
   queen's side with Beatrix.

### Verbal habits (counted over each one's distinct field lines)

**Steiner** (about 690 lines)
- 63% of his lines carry an exclamation mark.
- He stammers in 37 lines ("P-P-Princess!!!") and shouts whole words in capitals in 20.
- "Princess" is in 81 lines, **and he keeps using it after the coronation** (1823, 2201, 2930, 3050).
  "Master Vivi" is in 24.
- "must" is in 59 lines. He says *Hmph* and *Bah*, and has old-fashioned battle cries.
- He gives his full name and rank ("Captain Adelbert Steiner of Alexandria"), and both times it is cut
  short: laughed at (Lindblum ATE), then waved away by Freya (1202).
- He states rules of chivalry (2200, 2930), runs himself down in a crisis (1205, 2928), and calls
  outsiders names.

**Freya** (about 330 lines)
- Only 26% exclamations, almost no stammers (2) and no capitals. Ellipses are in 30% of her lines, so she
  pauses more than he does.
- She is mostly speaking to Zidane: his name is in 33 of her lines. "Burmecia" is in 22, "Fratley" in 7.
- She is a little formal and old-fashioned: word order turned round ("A strange voice I hear." 2222;
  also 2258), "Why, …" to open a line (2258, 1811), and words like "lest" (2201).
- She coins maxims (2715; in Treno, 1906, she quotes a saying about two men on one path).
- Her moral verdicts are hard: Kuja is "the worst scum alive" (2207).
- Under pressure she gives short orders **with exclamation marks** (1202, 2753).

---

## Held against Highgale's script

Suggestions only; no line of `story.toml` is changed here. Scene ids are the script's.

**Since applied:** the voice pass over `story.toml` (master 59f29aae) took all ten suggestions below, the ninth
in one direction only (Beatrix, in B8; Fratley is still unmentioned). The lines quoted in this section are the
script as it stood before that pass.

### Where it fits the stock voices

- **Steiner's full-rank introductions that keep getting cut off** (S01, S11): exactly the stock joke
  (Lindblum ATE, 1202). S11's deflating "There's a form" is in the spirit of the street mage.
- **Freya bringing his feelings back to the facts** (S17 "Steiner. Later.", B6 "Both of those are true"):
  this is the stock pattern from 1205.
- **"Sir Freya"** (S19): the one thing stock Steiner does for her is call her a knight (1202), and "Sir"
  is the Burmecian style (Sir Fratley). **"Lady Freya"** (S04, S18, S28) has stock backing too (the
  Cleyrans, 1051), and after a year of comradeship it reads as a step up from his "Miss Freya".
- **S04's confession** settles the debt stock left open: the "foreign matter" of 600.
- **The bluster** (S05 "does not lean", S09 "Let the bird remember…") and **the humour from
  circumstance** (the puddle, the form, "thank you for the escort") are his stock comedy.
- **B7 "Our soldiers"** fits how he has grown since stock: by the end of the game he speaks of protecting
  people, not obeying orders.
- **The lead passing back and forth** (Freya at the Bells, Steiner at the Spur, Freya again) matches the
  Invincible (2753): he leads with confidence, she decides.
- **Freya's maxim in S23** ("The ship that stranded them is the bridge that joins them") is in her stock
  manner (2715, 1906).

### Where it pulls away (worth a look)

1. **S12, "An order is an order!"** This is the biggest clash with canon. A year after the ending,
   Steiner has already broken his queen's orders, on the castle stairs, beside Freya, partly because of
   her (1202–1204). A flat "an order is an order" sounds like Steiner from disc 1. Two ways to keep the
   beat: let it come out as an old reflex he stops himself on, or have Freya (who was there) remind him
   of those stairs. Either way it would tie the campaign to the strongest moment the two share in stock.
2. **How much Freya teases him.** S01 "let me do the talking", S05 "will be flying", S11 "trying to say it
   since the Mist", S14 "Not mirrors", B4 "would have jumped", B5 "You'll speak first anyway": six jabs.
   Stock Freya never teases Steiner; that is Zidane's role. With this many she starts to stand in for
   Zidane. Keep the best one or two and turn the rest into plain, understated statements. S14 also
   repeats S13's "Burmecians don't read mirrors" almost word for word, so one of the two could go.
3. **The "Steiner. [Order]." habit** (S01, S08, S17, S19, B9). The script invented this. Stock Freya puts
   a name inside the sentence or in a question, and her battle orders end in exclamation marks (1202,
   2753). For S08 something like "Steiner! Your sword!" is the stock form; vary the others.
4. **Her register.** Script Freya is modern and clipped; stock Freya is formal, with old-fashioned
   phrasing. One or two touches (turned-round word order, an opening "Why, …"), perhaps with the Elder in
   S04 or in S28, would bring her voice back without slowing the scenes.
5. **S04, her answer to his confession.** "You were guarding a princess" lets him off. With Beatrix
   (1225), stock Freya refuses to forgive and points straight at what can still be done. Answering
   without a verdict, straight to the task, would be closer. (His case is gentler than Beatrix's, so this
   is the owner's call.)
6. **S13, Hilde.** Hilde echoes Beatrix: an Alexandrian officer who did harm at Burmecia and turned.
   Stock Freya met that confession with one flash of anger before the practical point. Script Freya stays
   completely still. Stillness is a choice that can work, but one hard line would be more like her.
7. **How Steiner names Garnet.** Stock Steiner still says "Princess" after the coronation. In public,
   "Her Majesty Queen Garnet" is right (S01, S11, S13). In a private B-talk, a slip like "the princess…
   Her Majesty" would sound like him. Stock Freya calls her "Dagger" in private.
8. **S03, "My knight hopes something."** It is a neat echo of Ondine's "your knight". But both of them end
   the stock game with someone (Fratley, Beatrix), and players who know the game may read it as a
   pairing. Worth checking it reads as comradeship.
9. **What is missing.** Neither one mentions Fratley or Beatrix. Stock gives them one deep thing in
   common that it never uses: both are knights whose hearts are taken, and the ending leaves Freya with a
   Fratley who has forgotten her and Steiner with Beatrix at last. One B-talk could use it, briefly, in
   either direction.
10. **Typography.** S05's `*lean*` (and Lotte's `*for*` in S19): FF9 text has no italics. Stock Steiner
    shows emphasis in CAPITALS ("A Knight of Pluto does not LEAN!"). Worth checking how the kit renders
    asterisks before it ships.
