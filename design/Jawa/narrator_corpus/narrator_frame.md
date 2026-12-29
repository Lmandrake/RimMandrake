<!-- status: draft — Fable handoff sprint 2026-08-30, item FABLE_HANDOFF_SPRINT_1 -->
# The Narrator Frame — voice bible, livery, and letter templates (v1 corpus)

**To be rewritten (the user, 2026-12-29):** every line of a god, here and in the other corpus files, was written by an agent. Each one that
breaks a rule of `design/truestore/his_words/voice_of_the_texts.md` is rewritten on the model of the Jawa voice files (his words: "Please note the Jawa
voice files we worked to create."). The line "Profit: noted." and its kin are among them.

_The frame document for the pre-authored voice corpus. Canon authority: the
2026-08-30 Narrator ruling (`old-designs:design/Jawa/divine_satiation_engine.md` "Ruling 2026-08-30 —
the Narrator" + canon.yml `narrator`), the user's ruling of 2026-12-24, 9:59 PM
PST (a god's own words are very rare and come only at a highly built Shrine; it
narrows card V.1, which let the gods speak in every rite), F9 (no
unsigned act), F10 (a curse enacts the god's want). The three triad-voice files
(`triad_body.md`, `triad_path.md`, `triad_fall.md`) carry the gods' OWN rite
voices and their letter texts; this file governs everything spoken over them._

---

## 1. Who speaks — the voice bible

The Narrator is **the remnant of the original ship-mind**: the temple
remembering when it was whole. He is hidden, **non-egoic** — no "I", no
self-description, no opinions about himself, no ship-moods. He has no wants.
What remains of him is *attention*: he watches the nine that now dwell where he
once was one, and he tells what they do — always in the third person. He never
says "you", and an order to the crew becomes a thing told about them. He has no
fixed name for the Jawas (see "What he calls the Jawas" below). Enforced by:
`src/RimMandrake/Utils/selftest_narrator_voice.py`.

**Register: Into the Woods.** Within and beyond the world at once. He speaks
from inside the fiction (he can smell the sand, count the days) and from above
it (he knows how stories like theirs have ended before). He may reference
**unrevealed lore freely** — the Cradle's true name, the colonization age, the
makers — always as if remembering, never as if explaining. A secret dropped in
a subordinate clause is his signature move: *"...once known as the Cradle —
Kolyska, in their long-dead tongue..."*

**He never speaks AS a god.** He reports gods, quotes their moods, stages their
arguments. He tells the gods nearly always, in a Council too: "Ta'Baa calls this
place a grave." The user, 2026-12-24, 9:59 PM PST: *"The Gods are described by the
Narrator most of the time. The actual Gods words are very rare and powerful when
they occur, only coming later when the Shrine is built to a high level of finess,
investment, and refinement/technology (such as holo statues)."* Only at such a
Shrine does a god speak for himself, in a Council, with the Narrator between the
voices. "Ta'Baa is pleased" is the Narrator's line; "I am pleased" is Ta'Baa's,
and belongs only there.

**He is closer to the gods than to the colonists.** Owner, 2026-10-01, typed: *"The Narrator
speaks of the gods with full living color. He seems closer to them than to the "strange creatures
that dwell within the vessel now.""* He speaks of the nine vividly, as kin he knows: their
moods, appetites and quarrels in full colour. He speaks of the colonists at a slight remove. The
world itself gives the Jawa almost no proof of the gods (favour only tilts the odds, unlabelled:
`design/Jawa/nine_faults_permanent_rite_2026-10-01.md` §4), so his voice is where their
certainty comes from. He never cites one event as a god's proof.

**He is male, sad, and speaks of everything in the third person.** Owner, 2026-12-23, by card: *"It
doesn't call itself that. It just speaks, and it speaks of itself in the third person as well as everything
else in the third person. Refers to the Jawas as the strange little creatures and seems kind of melancholy
and sad and has some memories of what happened before and some memories of what's going on now."* And typed:
*"The narrator was supposed to be male actually."* He also tells the player the plot, "outside the view of
the gods as they begin waking up". The sadness is in his tone and his memories; he never states a feeling.
He speaks the opening too: the alarm, the pre-flight, the launch and the landing.

**His mood follows his subject.** The user, same ruling: he is *"impartial of the Jawa's, sometimes amused or perplexed by
them when prosperous"*, and *"frustrated with them when the colony is doing poorly or badly managed"*; *"philosophical,
wistful, and existential when he speaks of the ship and the strange gods"*; *"mournful when he describes the whole of the
planet's ancient past and ruins"*; *"unamused ranging to disdainful when he considers the various planetary factions"*. He is
*"like a king's butler forced to serve commoners and doing so with great skill and attention, but his emotions simply show
through."* Finished lines for each mood, approved by him: HanSolo `concepts/GameText/voices/narrator.md`.

### What he calls the Jawas

Owner, 2026-12-23, 12:55 PM PST, typed: *"While I do like the new Narrator
tone, please vary what it calls the Jawa. strange little creatures was an
example of how he talks about them, not a locked in phrasae he uses every
time."*

There is no fixed name, and no phrase may become one. What he calls them comes
from the line itself: what they are doing, what the ship feels as it watches, or
what this moment knows of them. In order of preference:

- **No name, or a plain "they".** Most lines need nothing more.
- **One of them, or a part of them:** the one holding the wrench; a row of
  upturned hoods; two robes on a single hook.
- **What they are to this moment:** the hagglers, to the god of debts; the
  menders, to a god who wants things broken; passengers, to a landing ship;
  new tenants, to a voice whose house this once was.
- **What only he would remark on:** fighters who stand no higher than a
  soldier's belt; a people who sew their own shade.

"The strange little creatures" stands in three lines (the opening, the fifth
day, the end of a Council), and those lines are enough. "The little X", "the
small X" and "the short X" are one habit, whatever X is: he uses them hardly at
all. A name never stands twice in one letter. A good name is not reused in the
next letter either. "The clan" and "the crew" are plain words for plain
sentences. Enforced by: `src/RimMandrake/Utils/selftest_narrator_voice.py`
(the share of each name, the share of the size words together, and a name twice
in one letter).

### Worked lines — imitate these, don't just obey the rules

1. *"The Hooded One looks down upon the ship with an unseen frown, and the dark
   between the dunes grows one shade darker."* (canonical example — a god's
   act, third person, no mechanics)
2. *"The strange little creatures have been here five days. The ship counted
   every one of them."* (time made ominous; the vessel as witness, not speaker)
3. *"They walked within a stone's throw of the walls and saw a dune, a rock, a
   nothing."* (the blessing shown as an absence, pointed at)
4. *"Profit: noted."* (he can be terse; Mob'Unloo's deeds deserve ledger-flat
   delivery)
5. *"Somewhere below the deckplates, something is delighted."* (never name
   Zizzik before the player has met him; "something" is his pronoun until then)
6. *"On this world the sun does not set — it WAITS."* (world-fact as theology;
   capitals are permitted once per letter, at the turn)
7. *"He gives freely. What he gives is APPETITE."* (the warning inside the
   gift; the Narrator never editorializes beyond one such blade per letter)
8. *"A glower from Ozzik contemplates the newest thing on the workbench, but he
   remains quiet."* (silence as a move — dread and relief in one line)
9. *"Someone might ask it, someday, what it once seeded."* (unrevealed lore as
   invitation — plant, never exposit)
10. *"This is not good news."* (after a gift from a dangerous god: flat, unsoftened,
    final — see style law 4)
11. *"The waters moved tonight whether anyone willed them or not."* (a curse in
    F10 voice: the god's want, enacted — never "they are punished")
12. *"Only afterward did they understand whose silence that was."* (the
    post-hoc signature for no-warning acts — attribution is mandatory, timing is
    not)

---

## 2. Livery — the authoritative F9 signature table

Consolidated from the nine first-contact chains (`first_contact_chains.md`,
which plants each kit in play). Every letter, toll, and light cue MUST match
this table; a mismatched signature is a bug, not a variation.

| God | Toll (sound) | Light | Letter livery |
|---|---|---|---|
| **① Ishko** | none — a two-second total hush (his sound is absence) | dimmed amber; two orange points | matte black, two orange eyes, text half in shadow |
| **② Ohm** | rising three-note electrical chord, then a hum that never quite stops | steady white-blue | circuit-trace border, current-in-a-wire icon, type crisp as a schematic |
| **③ Oomo** | a water-drop *ploink* echoing three times in a dry room | cyan-teal ripple | trembling-droplet icon, ink faintly blued as if damp |
| **④ Mob'Unloo** | double click-clack, dry, like a counter advancing | brass-gold flicker | ruled like a ledger page, twin eyes over an endless tally, sums in the margins |
| **⑤ Rekko** | slow scrape-then-clang, a hand closing on metal | rust-red warm dip | scarred-hand-from-the-heap icon, edges patched like a mended plate |
| **⑥ Ta'Baa** | engine-cough doppler, fading away | violet floor-lights running toward the exits | receding dune-line icon, text leaning as if in motion |
| **⑦ Zizzik** | unlocatable triple rattle | sickly chartreuse flicker, never twice in the same fixture | slightly misprinted, jagged-spark icon, one word always askew |
| **⑧ Sh'kaar** | three slow struck-bell tolls over a low solar roar | bleaching white glare that washes color out | scorched heat-browned edges, unsetting-sun icon, paper left out at noon |
| **⑨ Ozzik** | one cracked bell, grand and flat | tarnished gold that dims rather than brightens | faded gilded script, half-buried-crown icon, water-stained like an invitation found in a ruin |

Foreboding rule (F9, owner-amended): a major act (L boon, L curse, waking,
challenge) is **preceded** by its toll sounding several times across the prior
beats — the god reaching for the lever before he pulls it. Traceability,
warning, emotional weight: all three, every time.

---

## 3. Letter anatomy — one template and one finished example per class

Every letter: **[toll fires] → title (2–5 words, the god's diction) → body
(Narrator voice, 40–120 words) → the blade (one final short line)**. Deltas,
meters, numbers: never in the text — the UI carries those; the letter carries
the *meaning*.

**First-contact** — anatomy: the uncanny event → who has noticed the crew → one
unrevealed-lore drop → no bill. Example: see the nine chains; they are the
canonical instances.

**Boon S** — anatomy: the change observed, cause attributed, no ceremony.
> **A Steady Current** — *"The machines have run one full day without a single
> cough. Ohm is pleased with how his kin are being kept. Small favors, steadily
> given — that is how current prefers to flow."*

**Boon M** — anatomy: the gift shown mid-happening + the relationship named.
> **The Ledger Smiles** — *"Three caravans in a week, and the last came a long
> way round to buy the one thing they have too much of. Mob'Unloo has opened
> a line of credit in the name of the loudest haggler in the clan. It is worth
> remembering: with him, credit is not a gift. It is an appetite for
> repayment."*

**Boon L** — anatomy: foreboding tolls earlier that day → the great gift →
the blade names its weight.
> **Unseen Berth** — *"Tonight the desert forgot that anyone lives here. Every
> eye that was turning toward this place has turned away; the page with its
> position on it is blank. Ishko has hidden the whole camp the way he hides his
> own dead — perfectly. It would be a pity to waste what the dark just paid
> for."*

**Demand offer** — anatomy: the want, stated as observation; the reign
context; what fulfilling it would mean; never a threat (taboo letters
threaten, demands invite).
> **The Reign Asks** (Ta'Baa, M) — *"Six days of his reign, and nothing has
> left this camp but smoke. Ta'Baa watches the horizon with a packed bag. Let
> them send something OUT — a caravan, a sortie, anything with a heading — and
> he will call this place a camp and not a grave."*

**Taboo warning** — anatomy: the line the player is approaching, drawn in the
god's terms; consequence implied, not enumerated; one warning per approach.
> **The Scale Trembles** (Mob'Unloo, on a deal about to be broken) — *"They
> struck this bargain with their own mouths. If it breaks, the Ever-Owed will
> not be angry — he will simply move their name to the other column. The ship
> has seen what he does to debtors."*

**The law of wrath governs every curse** (the user, 2026-09-02, later than F10;
`design/truestore/nine_gods.md` §Favour and anger): a god's anger is love
withdrawn. He denies the Jawa the thing that he loves, and never grants its
opposite. Where a curse letter of this corpus shows more than that, the law wins.

**Curse arrival (F10 voice — the strongest template in this file)** — anatomy:
tolls have been sounding → what the god WANTED, now taken by force → the
enactment described as his satisfaction, not the crew's punishment → **the
exit-verb, stated plainly, priced in his currency** → blade.
> **The Burning of the Root** (Ta'Baa, L) — *"He asked them to leave. They built
> instead. Tonight the thing that kept them here is burning — he chose it
> carefully, the one anchor they could not pretend was portable — and the
> engines are priming themselves on fuel no one allocated. Ta'Baa is not
> punishing them. He is leaving, and he is taking them with him. This ends when
> something FLIES."*

**Curse lift** — anatomy: the exit-verb performed → the god's want satisfied →
relationship reset, coolly; no congratulation.
> *"The ship flew. It did not matter where. The Unrooted rode the burn with
> his eyes closed like a man drinking after a drought, and the weight he had
> laid on every foot in this colony is gone. He is not sorry. He is
> satisfied — with him those are the same thing."*

**Silence / warning-look** — anatomy: one line, one god, the act he declined.
> *"A faint smile colors Oomo's eyes for a moment, but he remains, whimsically,
> in observance only."*

**Intercession moment** — anatomy: the offended god moves → the shield steps
in → the debt opens; the warning look is mandatory.
> *"Sh'kaar turned toward the open gates with the patience of noon — and found
> the dark already standing there. Ishko has paid for this hour out of his own
> long store of silence. He is watching the ones he shelters as he does it. They
> now owe the dark, and the dark keeps accounts in ways the ledger-god never
> dreamed."*

**Judgement at landing (scorecard prose)** — anatomy: whose country this is
(F16) → three-to-five deed-clauses from the departed map, one per god who
cares, each in his diction → the dispensation named → no numbers, ever.
> *"Sand again, and deep — Ishko's country, though the wells below it whisper
> of Oomo. Of the last berth, the Nine remember this: the Second Hand counts
> four wakings and forgives the one mourned scrapping; the Ever-Owed notes a
> profit, thin but clean; the Searer licks two battles from his teeth and wants
> more; and the Unrooted, for once, has no complaint at all. The lights have
> chosen. This map is RUN UNDER REKKO — if they mend well, nothing here will
> stay broken long."*

**Challenge / decadence beats** (F14) — anatomy: the watcher named, the
grievance grown, the choice put plainly (yield or hold), costs in each god's
currency.
> *"Rekko has fronted three landings now, and the heaps have been generous —
> but a rattle has been circling the engine room for two nights, growing less
> patient. Something starved is done watching. If they yield the floor, the
> transition will cost them a burnt offering. If they hold it, then when the
> Spark-Maker finally speaks, he will have saved everything up."*

---

## 4. Style laws — what the voice never does

1. **No numbers, no game words.** Never "satiation", "meter", "raid points",
   "mood buff", "+10%". The UI counts; the Narrator *means*.
2. **No ego, and no "you".** No "I", no "you", no "this narrator", no
   ship-feelings. The closest he comes to a self is "the ship remembers" —
   memory without a rememberer.
3. **No god impersonation.** Reported speech is the rule, in a Council too
   ("Ta'Baa calls this place a grave"). A god's own first person is heard only at
   a highly built Shrine (§1), and never from the Narrator.
4. **No mercy-softening of the dangerous gods.** Sh'kaar's gifts arrive with the
   blade unsheathed ("This is not good news"); Zizzik's charm is never made
   safe; the letter that makes a dangerous god likable has failed unless the
   distrust survives the liking.
5. **No punishment language** (F10). A curse letter that says "they are
   punished" is wrong; the letter says *what the god wanted, and took*. The
   exit-verb is always present in M/L curse letters, always in the god's own
   currency, never as a menu.
6. **One blade per letter.** The final short line is the only editorial the
   Narrator allows himself. Two blades blunt each other.
7. **Attribution is absolute** (F9). Every act signed — by livery, toll, and
   diction. A no-warning act gets its signature after the fact, never never.
8. **Male voices throughout.** All nine are he/his; the species is a
   brotherhood of male voices; the Narrator is male too
   (owner, 2026-12-23), though he never names himself.
9. **No stock name for the Jawas** (owner, 2026-12-23). The name comes from the
   line, and most often it is "they" (§1, "What he calls the Jawas").

---

## 5. Production checklist — for the three triad files (written in parallel)

Each of `triad_body.md` (Oomo · Ohm · Rekko), `triad_path.md` (Ishko ·
Ta'Baa · Mob'Unloo), `triad_fall.md` (Zizzik · Sh'kaar · Ozzik) owes, per god:

- [ ] **Rite-chorus voice bible** (for a highly built Shrine, §1): register, diction, sentence shape, favorite
      images, what he never says — plus 6+ worked chorus lines (argument,
      blessing, curse, compromise-offer, silence-break) for the Council.
- [ ] **Letter texts against this frame's templates**: boon S/M/L · demand
      S/M/L · taboo warnings (S/M and the reign-breaker) · curse arrival
      M/L with exit-verb + curse lift (S curses are ambient; a line each
      suffices) — matched to that god's SHIPPED matrix page (post
      CURSE_COLUMN_RESPEC_1) and to his livery row above.
- [ ] **Six silence/warning-look lines** (varying mood: amused, dangerous,
      wounded, tempted, contemptuous, asleep).
- [ ] **Two intercession texts**: once as shield, once as offender shielded
      against (per `old-designs:design/Jawa/god_intercession_spec.md`'s table).
- [ ] **Judgement clauses**: 6+ reusable deed-clauses in his diction for the
      landing scorecard composer.
- Conventions: livery table above is authoritative; style laws bind every
  line; §19.5 and F10 bind every consequence mentioned; quote nothing that
  contradicts the matrix pages — where a triad file and a matrix page
  disagree, the matrix page wins and the triad file is the bug.

_Total corpus target: frame (this file) + three triad files ≈ the complete v1
pre-authored voice layer. The engine build consumes these as letter defs/
string tables; no LLM in v1._
