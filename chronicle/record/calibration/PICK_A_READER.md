# Pick a reader for the chronicle's full scan

Three readers rated the same 30 conversation records on the same frozen form, each blind to the others: Claude
Sonnet 5.5, GPT 6.1 Sol and Gemini 4 Neon High. This page shows how each one rated, so that you can pick the
reader for the full scan of the 4,226 records in the draw's pool (`draw.json`, `pool`). The full scan has not
started.

- **The form:** `D:\Luke\dev\RimMandrake\chronicle\record\FORM.md` (version 1, frozen).
- **The 30 records:** a script drew them with a fixed seed, five from each two-week span that has records (Sep 30
  to Dec 13; the earliest record drawn is from Oct 9). Within each span it spread the picks over hour of day, kind
of window and length. No model chose.
  The list is `D:\Luke\dev\RimMandrake\chronicle\record\calibration\draw.json`.
- **Every answer, stored whole:** `D:\Luke\dev\RimMandrake\chronicle\record\calibration\<reader>\<record>.json`.
- **The numbers on this page:** `D:\Luke\dev\RimMandrake\chronicle\record\calibration\agreement.json`.

## How much the three agree

"Alpha" is Krippendorff's alpha. It says how much better than chance the readers agree: 1 is perfect agreement,
0 is no better than chance. Alpha suits this sample because it takes three readers at once and respects that the
mood levels are ordered (0 < 1 < 2 < 3). It also corrects for chance: most records sit at level 0 or 1, so three
readers often agree by luck. As a rough guide, 0.8 and above is good agreement and 0.67 to 0.8 is fair.

| field | all three give the same value | all three within one level | alpha |
|---|---|---|---|
| innovation and dreaming | 23 of 30 | 30 of 30 | 0.80 |
| repair and implementation | 16 of 30 | 30 of 30 | 0.87 |
| despair and frustration | 25 of 30 | 30 of 30 | 0.85 |
| triumph and overcoming | 23 of 30 | 30 of 30 | 0.87 |
| main kind of work (largest share) | 22 of 30 | — | 0.66 (just under "fair") |
| who was present | 30 of 30 | — | 1.00 |

The work shares are percentages. The table gives the average gap between the highest and lowest reader on one
record, in percentage points:

| share | average gap | alpha |
|---|---|---|
| design and inspiration | 4.2 | 0.86 |
| coding and implementation | 4.0 | 0.89 |
| testing and debugging | 12.8 | 0.75 |
| pipeline | 21.5 | 0.73 |
| hardware | 3.4 | 0.95 |
| other | 5.7 | 0.78 |

Topics are free text. The readers' topic words overlap by 31% on average.

**What this means:** the three readers never differ by more than one level on a mood. Agreement is not accuracy:
three readers can agree and all be wrong, and no person has rated these records. They disagree most on one
question: is the work "pipeline" or "testing and debugging"? Who was present was the same for all three on every
record: 9 records with you at the keyboard, 3 with you on your phone, and 18 with you away. In each phone record
your own words say so, for example "Ok, I am on my phone but available, keep going".

## How each reader rated

The seconds are the median of the `seconds` field in each reader's 30 rating files.

**Claude Sonnet 5.5** (5 seconds per record, median)
- Its average levels are close to GPT's: the same on innovation and frustration, a little lower on repair (1.53
  against 1.60) and triumph (1.13 against 1.17).
- It gave frustration a 2 on more records (6; GPT 5, Gemini 4), and it is the only reader that gave a 3 for
  triumph.
- It splits the work into several kinds: 21 of 30 records have three or more kinds (GPT 9, Gemini 12). Only 2
  records are 100% pipeline. Its average pipeline share (54%) is close to Gemini's (56%).
- It quoted 2 of its 78 extra quotes slightly wrong: it changed "Sand lion" to "Sandlion" and changed one capital
  letter. Its 86 mood quotes were all exact.

**GPT 6.1 Sol** (20 seconds per record, median)
- It gives the highest average levels on repair (1.60) and triumph (1.17), with the most 2s for triumph (11
  records); on innovation and frustration it ties Sonnet.
- It calls most work "pipeline": 12 of 30 records are 100% pipeline, with an average pipeline share of 66%.
- All its quotes are exact (86 for moods, 80 more).

**Gemini 4 Neon High** (56 seconds per record, median)
- It gives the lowest levels. It most often says "nothing here", for example 21 records at 0 for innovation (16
  and 17 for the others).
- It gave fewer quotes for moods (73) because it rated fewer moods above 0.
- All its quotes are exact.

## Eight records where the readers differ, side by side

Each case gives the record, what each reader said, and the quote that decided each rating. A line number points
into the record file.

### Your blunt words, quoted in a brief: frustration 1, 2 or 1
`D:\Luke\dev\RimMandrake\conversations\2026-11-17-1113-3a2d0efd.md`. A design review run. Its brief quotes your
words.

| reader | frustration | the quote that decided it |
|---|---|---|
| Sonnet | 1 | line 20: "ambiguity is really hurting us lately." |
| GPT | 2 | line 27: "PASS THESE THINGS THROUGH THE PIPELINE." |
| Gemini | 1 | line 358 (the agent): "I'm refusing the WeepingStones proposal on three points." |

The same record also splits the work: Gemini calls it 70% design, while Sonnet and GPT call it 35% and 40% design,
with 60% pipeline.

### A crashed machine: frustration 2, 1 or 1
`D:\Luke\dev\RimMandrake\conversations\2026-10-22-0110-d849aa29.md`. A blue-screen crash of the machine that ran the work.

| reader | frustration | the quote that decided it |
|---|---|---|
| Sonnet | 2 | line 81 (the agent): "This machine has stopped unexpectedly 8 times since May" |
| GPT | 1 | line 12 (you): "The computer was found off for the past ~3 hours. I need to know what happened." |
| Gemini | 1 | the same line 12 |

Sonnet reads the agent's history of eight crashes as clear frustration. GPT and Gemini read your calm request as
mild frustration.

### The weekly limit stops the work: frustration 2, 1 or 1
`D:\Luke\dev\RimMandrake\conversations\2026-10-13-1146-7444c21a.md`. A long build session that the weekly limit
stopped.

| reader | frustration | innovation | the quotes |
|---|---|---|---|
| Sonnet | 2 | 2 | line 484: "You've hit your weekly limit"; line 58 (you): "Make tall tanks too that double the storage." |
| GPT | 1 | 1 | line 269: "Tests are red: 3 checks fail."; the same line 58 |
| Gemini | 1 | 1 | the same line 484; the same line 58 |

Sonnet and Gemini cite the weekly limit; GPT cites the red tests. On innovation and frustration Sonnet gives one
level more; on repair (3, 3, 3) and triumph (2, 2, 2) the three agree.

### The first mod closed on proof: triumph 3, 2 or 2
`D:\Luke\dev\RimMandrake\conversations\2026-11-08-0057-4328bc3d.md`. An overnight Conductor session.

| reader | triumph | the quote that decided it |
|---|---|---|
| Sonnet | 3 | line 1724: "Graffiti is closed: the first mod done on proof, not on a judge's approval." |
| GPT | 2 | the same line 1724 |
| Gemini | 2 | the same line 1724 |

The quote is the same; only the level differs. The form gives 3 to "a major breakthrough or a celebrated win …
named as such by the user or the agent" (`FORM.md`).

### An urgent fix of the account switch: repair 2, 3 or 2; frustration 1, 1 or 0
`D:\Luke\dev\RimMandrake\conversations\2026-11-17-1939-66d4b383.md`. A run that fixed a live hazard in the
account plan.

| reader | repair | triumph | frustration | work kinds |
|---|---|---|---|---|
| Sonnet | 2 | 1 | 1 (line 14: "URGENT live hazard") | coding 25, testing 30, pipeline 45 |
| GPT | 3 (line 136: "Seven of the new ones failed on the old code and all 66 pass now.") | 2 | 1 | pipeline 100 |
| Gemini | 2 | 1 | 0 | pipeline 100 |

### A test lane brought back: triumph 2, 2 or 1; hardware 20, 0 or 0
`D:\Luke\dev\RimMandrake\conversations\2026-10-27-1101-92c3b62f.md`. A run that restarted the game on
SteveDesktop after a dead colony stopped the test lane.

| reader | triumph | work kinds |
|---|---|---|
| Sonnet | 2 (line 156: "passed the check and finished DONE with 10 PASS and 4 UNMEASURED") | testing 25, pipeline 55, hardware 20 |
| GPT | 2 (line 152: "The SteveDesktop lane is running again") | pipeline 100 |
| Gemini | 1 (the same line 152) | pipeline 100 |

### A quiet operations run: Gemini gives 0 for repair and triumph
`D:\Luke\dev\RimMandrake\conversations\2026-12-12-2242-96045c59.md`. An Operations run that answered a disk
alarm.

| reader | repair | triumph | the quote |
|---|---|---|---|
| Sonnet | 1 | 1 | line 150: "Nothing is lost, and the user has nothing to do." |
| GPT | 1 | 1 | the same line 150 |
| Gemini | 0 | 0 | none (it gave frustration 1, line 157: "I filed no item and changed no code.") |

Gemini gives 0 to small acts in this automated run, where Sonnet and GPT give 1.

### Is fixing a selftest "testing" or "pipeline"? 55/45 or 0/100
`D:\Luke\dev\RimMandrake\conversations\2026-11-20-0401-c781327c.md`. A run that worked through red selftests of
the pipeline.

| reader | testing and debugging | pipeline | repair, and its quote |
|---|---|---|---|
| Sonnet | 55 | 45 | 1, line 202: "Mutants test is green." |
| GPT | 0 | 100 | 1, line 214: "I published the note as `8c79332c97`. No code changed in this run." |
| Gemini | 0 | 100 | 0 |

The form says that testing the agents' own machinery is "pipeline" (`FORM.md`). GPT and Gemini follow that rule.
Sonnet counts the act of testing, which departs from the form.

## What this sample cannot tell

- **Each reader rated each record once.** The sample shows how the readers differ from each other. It does not show
  how much one reader differs from itself on a second reading.
- **No person rated the 30 records.** A rating from you on even ten of them would show which reader reads you best.
- **The form has no worked examples.** Examples were left out because they can hurt complex judging; whether they
  help here is untested.
- **The months before Oct 2 have no conversation records here.** The Work Laptop's copies are mostly about other
  projects, so the draw left them out. The 30 records run from Oct 9 to Dec 13.

## My recommendation

**Sonnet, with two guards.** The three readers agree well (alpha 0.80 to 0.87 on the moods), so the pick turns on
style and speed; agreement cannot show which reader is accurate. Sonnet answered about four times faster than GPT
and eleven times faster than Gemini, its levels are close to GPT's, and it is the level you asked for ("a
Sonnet-level scan"). It splits the work into more kinds, which gives the art more to show; but on selftest work
that split departs from the form's rule that the agents' own machinery is "pipeline".

The two guards answer its two weak spots:
- **Quotes:** a script checks every quote against its record and asks again when a quote is not found word for word.
- **A second reader:** GPT reads a fixed 10% of the full scan, so the record keeps a measure of how far Sonnet's
  levels and work shares stand from a second reader's.

GPT is the second choice if exact quotes and the form's work rule matter most: all its quotes are exact and it
follows the "pipeline" rule, but it calls most work "pipeline". Gemini gives the most cautious levels (the fewest
moods above 0) and is the slowest.
