# Fable's assessment of the three readers, on ten records

Mandrake, 2026-12-13: "Please have Fable perform this evaluation for me instead, I authorize following its
assessment of model performance."

**Pick: Gemini 4 Neon High reads the full scan of the 4,226 records. GPT 6.1 Sol is the second reader. The two
guards of `PICK_A_READER.md` stay: a script checks every quote, and a second reader reads a fixed 10 percent.** The full scan has not started.

## What was done

Fable 5.2 read `D:\Luke\dev\RimMandrake\chronicle\record\FORM.md` and each of the ten records of
`D:\Luke\dev\RimMandrake\chronicle\record\calibration\owner\pick.json` whole, and rated every field of the form.
Fable's ten ratings were committed at 5:09 PM PST, before Fable opened any reader's rating, the agreement
numbers or `PICK_A_READER.md`. On origin/main that commit is `6e075a7df2`: the landing replayed it, so its
author time reads 5:09 PM and its commit time 5:14 PM. The author time shows when the ratings existed; that Fable had opened
no reader's file before it rests on the run's own transcript, not on git. Fable's ratings are in
`D:\Luke\dev\RimMandrake\chronicle\record\calibration\fable\`. The distances below come from
`chronicle/tools/agreement.py --cal chronicle/record/calibration --readers sonnet gpt gemini --truth fable`.

## Each reader's distance from Fable

| reader | moods (0 = same levels, 3 = opposite) | work shares (points of 100 put in a different kind) | presence | overall |
|---|---|---|---|---|
| Gemini | 0.23 | 8.0 | 10 of 10 | 0.078 |
| GPT | 0.23 | 12.8 | 10 of 10 | 0.102 |
| Sonnet | 0.25 | 22.2 | 10 of 10 | 0.153 |

- **Presence** does not separate the readers. All three match Fable on all ten records: 2 with you at
  the keyboard, 1 with you on your phone, 7 with you away.
- **Moods** do not separate the readers. Of 40 mood levels, Sonnet differs from Fable on 10, GPT on 9 and Gemini
  on 9, each time by one level. Sonnet and GPT differ almost always upward (9 of 10, 9 of 9). Gemini differs
  both ways (5 up, 4 down).
- **Work shares** separate the readers, and they decide the pick.

## Where each reader went wrong against the record's text

**Sonnet**
- Sonnet took a piece of JSON as a success. Record `2026-10-24-1458-d38583fe` is a second round of code review that
  builds nothing and reports no significant finding, only minor ones. Sonnet gave triumph 1 and quoted a piece
  of the answer's JSON, line 45: `"significant": [], "minor": [`. GPT, Gemini and Fable gave 0. A clean second
  round can be read as a small success, so this 1 can be defended; the quote does not show one.
- Sonnet gives small shares to kinds of work that the record does not hold. Record `2026-12-12-0218-2848cd01` is one
  run that builds a route of the pipeline's tick; its own result line 228 says what changed: "A card look whose end
  holds only flawed bar texts ... no longer stops the mod". GPT, Gemini and Fable gave pipeline 100. Sonnet gave
  design 5, coding 10, testing 10, pipeline 75. Sonnet gave a share to "other" on 6 of the ten records; GPT and
  Gemini on none.
- Sonnet changed 3 of its 63 quotes on these ten records, so that the quote is not in the record letter for letter.
  In one it changed a word: line 647 of `2026-10-16-0044-cccc4587` says "Sand lion" and Sonnet wrote
  "Sandlion". In all three it dropped the record's bold marks (`**`); the project's quote check
  (`agreement.py`) passes over bold marks, so that check finds only the changed word. GPT (61 quotes) and
  Gemini (60) changed none.

**GPT**
- GPT rates a small act as steady work. Record `2026-11-01-1633-64ad1e4e` holds one fix, line 70: "I started the
  `WSL Keepalive` task at 16:36Z and SSH came back at 16:36:56Z." GPT gave repair 2 ("steady building or fixing
  is the main activity"); Sonnet, Gemini and Fable gave 1.
- GPT rates the closing of a ledger item as an obstacle overcome. On `2026-10-29-0136-b9d00b5a` GPT gave triumph
  2 and quoted line 64: "`ARTPIPE_FOREIGN_COPY_AUDIT_111_DONE_JOBS` is closed at `8cea1c2d5f`".
- GPT leans to "pipeline". Record `2026-11-15-1347-93468292` is a Designer run that edits the Graffiti mod's
  design; line 440: "the wall close-up scene now has a cell whose only wall is south of it." GPT gave design 25
  and pipeline 50; Gemini gave design 50, Fable 60.

**Gemini**
- Gemini gives 0 to small things. On `2026-12-13-1729-f453bce0` Gemini gave repair 0, but line 40 says: "I released
  it for one more run (`rel-e89362225ede`)." The same record says "nothing fixed" (line 134), so this 0 can be
  defended.
- Gemini gave innovation 0 on `2026-11-15-1347-93468292`, where the run adds a new control to a scene (line 440,
  quoted above).
- Gemini gave repair 2 on `2026-12-12-0218-2848cd01` and quoted line 139: "Fixing it and rerunning the plants and
  all three suites." That quote shows the "edit after edit and test after test" of level 3.

**Fable**
- On 5 of the 40 mood levels all three readers gave the same level and Fable gave one level less: triumph on
  three records, repair on one, frustration on one. These five count the same against every reader, so they do
  not change the order.
- On one of the five the readers are probably right and Fable is wrong. In `2026-10-16-0044-cccc4587` you wrote
  (line 614): "Not an actual lion. Try again." The form puts "a blunt correction ... from the user" at
  frustration 2. Fable gave 1.

## Why Gemini

- Gemini's work shares stand nearest to Fable's (8.0 points; GPT 12.8; Sonnet 22.2), and work shares are the one
  field that separates the readers.
- Gemini's mood differences go both ways. Sonnet's and GPT's go up, so a full scan by either would lift every
  mood a little.
- Gemini changed no quote.
- The price is time. Gemini took 62 seconds per record (median on these ten), GPT 21, Sonnet 5. For 4,226
  records that is about 73 hours of reader time for Gemini, 25 for GPT and 6 for Sonnet, before any parallel
  running. The scan is run once, so the pick takes the nearer reader.
- The margin over GPT is small: the same mood distance and 4.8 points of work share, on ten records. If
  the Gemini account has no room for 4,226 records (`./acct plan`), GPT is the reader and little is lost. Sonnet is the furthest on
  work shares and overall, and it is the one reader that changed a quote.

## The two guards stay

- **The script that checks every quote stays.** The check costs nothing beside a reader's call. Gemini changed
  no quote in 30 records, and 30 records say little about 4,226.
- **The second reader on a fixed 10 percent stays, and the second reader is GPT.** This page is one reading by
  one model. The 10 percent is the only measure that continues through the full scan, and GPT is a different
  provider from Gemini and the next nearest reader.

## What this cannot show

- Fable is one model and rated each record once. A second reading by Fable can differ, and nothing here measures
  by how much. On five levels all three readers stand together against Fable, which is a reason to doubt Fable
  on those five.
- No person rated the records. "Nearest to Fable" is not "nearest to Mandrake". Fable rated as the form says, not
  as Mandrake would feel.
- Ten records are few. One level on one mood moves a reader's mood distance by 0.025, which is the whole
  gap between the three readers on moods (Sonnet 0.250, GPT and Gemini 0.225).
- The ten records were picked because the readers differ on them, so the distances here are larger than the
  distances on an ordinary record.
- Fable and Sonnet come from one maker. Sonnet still stands furthest, so that kinship did not help Sonnet here.
