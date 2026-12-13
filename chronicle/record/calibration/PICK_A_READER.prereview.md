# Pre-review of PICK_A_READER.md (fresh Opus judges, `claude -p --model opus`, no tools, 2026-12-13 13:36 PST)

Each judge got the page, agreement.json, the 24 rating files of the eight cases and the cited record lines. The page was repaired after the first look; the second look checked the repairs only. After it, one phrase it named (GPT's "highest average levels of the three") was narrowed.

## First look

**Verdict:** the page is not ready. Four claims are false, six claims cannot be checked against the data supplied, and eight more need small fixes.

**BROKEN**
- **Recommendation, "GPT … the more cautious levels … its levels sit between Sonnet's and Gemini's":** this is false. GPT's mean levels are equal to or above Sonnet's on every mood:
  - innovation: 0.6 for both
  - repair: 1.60 vs 1.53
  - frustration: 1.0 for both
  - triumph: 1.17 vs 1.13

  The cautious reader is Gemini. GPT is the second choice only for exact quotes, not for cautious levels.
- **Sonnet, "It uses the top of the scale most":** this is false.
  - GPT gives more 3s for repair (8 vs Sonnet's 7) and more 2s for triumph (11 vs 8).
  - Counting all 3s, Sonnet and GPT tie at 8 each.
  - Counting all ratings of 2 or more, GPT has 37 and Sonnet 34.

  Sonnet does lead on frustration 2s (6), innovation 2s (5), and is the only one with a triumph 3. The section heading should claim only those.
- **Case 1, Sonnet's quote:** the page shows "But it seems like ambiguity is really hurting us lately." Sonnet actually quoted only "ambiguity is really hurting us lately." The longer text is in record line 20, but it is not what Sonnet wrote.
- **Case 7 title, "Gemini sees nothing":** this is false. Gemini gave frustration 1 on that record, citing line 157. A correct title is "Gemini gives 0 for repair and triumph". The current title also tilts the reader against Gemini before the recommendation.

**UNCLEAR**
- **Recommendation, "the pick turns on style and speed, not on accuracy":** agreement between readers is not accuracy, and the page itself says no person rated the records. Say "on style and speed; agreement cannot show which reader is accurate."
- **Recommendation, "splits the work into kinds instead of calling most of it pipeline":** Sonnet still averages 53.8% pipeline, about the same as Gemini's 55.8%. Only GPT is higher, at 65.7%. Case 8 also says the form calls this work "pipeline", so Sonnet's split may be a departure from the form, not a strength. Say both.
- **Case 2, "GPT and Gemini read your calm request as calm":** both gave frustration 1, not 0. Say "as mild frustration".
- **Case 3, "All three see the same events":** GPT's frustration quote is line 269 ("Tests are red"), not the weekly-limit line 484. Also, "each event one level more" holds for only two of the four moods; repair (3, 3, 3) and triumph (2, 2, 2) are equal.
- **Speed, "ten times faster than Gemini":** 56 s ÷ 5 s = 11.2, so say "about eleven times".
- **Dates:** the page says the records "cover Sep 30 to Dec 13" and that "the months before Oct 2 have no records". The earliest drawn record is Oct 9 (`2026-10-09-1308`). Say "the draw spans start Sep 30; the earliest record is Oct 9."
- **Main kind of work, alpha 0.66:** this is below the page's own "fair" band (0.67 to 0.8). One line should say so.
- **Numbered lists:** the eight cases and the two guards are numbered, but they are unrelated items. House rule (named-not-numbered): use names, not numbers.

**Cannot be checked against this data** (not in agreement.json or the 24 rating files; cite a source or mark as unchecked)
- The median times per record: 5 s, 20 s and 56 s.
- The 4,226 records in the full scan.
- "it is the level you asked for".
- Sonnet "21 of 30 records have three or more kinds" and "only 2 are 100% pipeline", and GPT "12 of 30 are 100% pipeline". The 8 files supplied are consistent with these counts but cannot prove them.
- What FORM.md says, both the "major breakthrough … named as such" wording and the rule that testing the agents' own machinery is "pipeline". FORM.md was not supplied.
- "In each phone record your own words say so": there is no evidence for record `2026-10-09-1308-818639f9`. The exact nature of Sonnet's two inexact quotes ("Sandlion", one capital letter) is also not shown.

**OK**
- Both agreement tables, the 31% topic overlap, and the 9/3/18 presence counts.
- All level counts and means cited for each reader (6/5/4, 11, 21/16/17, 66%).
- The quote counts: Sonnet 86 mood quotes plus 76 exact and 2 not found out of 78 extra; GPT 86 + 80; Gemini 73 + 85.
- The 30-record draw: five records fall in each of the six two-week spans.
- Cases 4, 5, 6 and 8: every level, share and quoted line matches.
- The page is in plain words.

## Repair check

**Fault 1 (GPT called more cautious):** REPAIRED. The page now says Sonnet's averages are close to GPT's: the same on innovation (0.6) and frustration (1.0), and a little lower on repair (1.53 against 1.60) and triumph (1.13 against 1.17). All four pairs match `agreement.json`.

**Fault 2 (Sonnet uses the top of the scale most):** REPAIRED. The page now says Sonnet gave the most frustration 2s (6; GPT 5, Gemini 4) and is the only reader with a triumph 3 (1; GPT and Gemini have none). Both counts match `level_counts`, and the page no longer claims Sonnet leads on repair 3s, where GPT has 8 to Sonnet's 7.

**Fault 3 (Sonnet quote shown longer than written):** REPAIRED. Every Sonnet quote on the page is now an exact substring of the Sonnet rating file or the record line:
- line 20: "ambiguity is really hurting us lately."
- line 81: "This machine has stopped unexpectedly 8 times since May"
- line 484: "You've hit your weekly limit"
- line 58: "Make tall tanks too…"
- line 14: "URGENT live hazard"
- line 156: "passed the check…"
- line 150: "Nothing is lost…"
- line 202: "Mutants test is green."

**Fault 4 (Gemini "sees nothing"):** REPAIRED. The title is now "Gemini gives 0 for repair and triumph", and the table shows Gemini's frustration 1 with its line 157 quote. The levels and the quote match the Gemini rating file.

**Accuracy vs agreement:** REPAIRED. "Agreement is not accuracy: three readers can agree and all be wrong, and no person has rated these records" appears under the tables, and the recommendation repeats it.

**Pipeline share:** REPAIRED. Sonnet 54% against Gemini 56% (data: 53.8 and 55.8), GPT 66% (65.7), and 100%-pipeline records 2 for Sonnet and 12 for GPT all match.

**Case 2 wording:** REPAIRED. Line 81 is tagged as the agent's words and line 12 as yours. The levels 2/1/1 match.

**Case 3 wording:** REPAIRED. The page says Sonnet and Gemini cite line 484 and GPT cites line 269, all three cite line 58, and repair is 3/3/3 and triumph 2/2/2. All of this matches the data.

**"Ten times":** REPAIRED. The page now says "about four times" faster than GPT and "eleven times" faster than Gemini. The measured medians are 20.1/5.2 = 3.9 and 55.8/5.2 = 10.7.

**Date range:** REPAIRED. The page gives two-week spans from Sep 30 to Dec 13, with the 30 records running Oct 9 to Dec 13. The earliest drawn record is 2026-10-09-1308 and the latest is 2026-12-13-1729, and each of the six spans holds 5 drawn records.

**0.66 alpha band:** REPAIRED. The page now says "0.66 (just under 'fair')", against a stated fair band of 0.67 to 0.8.

**Numbered lists:** REPAIRED. No numbered lists remain; every list is bullets.

NEW: no false number or quote. Two minor points:
- **"Highest average levels of the three":** the GPT section's phrase is slightly overstated. GPT ties Sonnet on innovation and frustration and is highest only on repair and triumph, which the colon after the phrase does name.
- **"Oct 2":** the line "The months before Oct 2 have no conversation records here" cannot be checked against the supplied data. Nothing in the data contradicts it, but nothing confirms it either.
