# MONOLITH_HANDOFF_202612280152 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612260322`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
The HanSolo text-voice pass (the owner, 2026-12-26: "Then you will have ALL of Nomad and Monolith to get this done today") is finished. Every run is judged and every rewrite is on HanSolo origin/main. Every run except FlowWorks is rebuilt and in a game. Gemini is off text by the owner's word (2026-12-27 ~8:05 AM PST: "Ok, enough on text for Gemini, thanks. Finish the rest on Claude here."). The rules for the next text pass: (filed: lessons)
- Gemini may rewrite plain texts, settings, panes and letters, but never a description (harness/agy_text_reader.py drop_descriptions). (filed: lessons)
- Claude writes descriptions, using harness/claude_c_reader.py for voice C. (filed: lessons)
- Each run is levelled with origin/main before it is read (harness/gemini_text_fanout.sh). (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Six deployed runs load with red errors that predate this work: CampaignQuests 166 distinct, Factions 90, Bestiary 52, Inhabited 33, Wastes 12, TerminalBiomes 3. Each list is in its run's FINDINGS.md (HanSolo cfe8621419). Earlier notes recorded 0 errors for some of these runs, possibly on other mod lists, so some errors may be new.
- CampaignQuests' StructureInjectionsRUT selftest does not build (SpireEntry.cs(63,30) CS0103 'GenTypes').
- Judges sampled at most 25 rewrites per run. The unsampled rewrites were never judged, and neither were Bazaar's 85 Gemini keyed rewrites.
- The Gemini week has 28% left until Jan 2. No text round is scheduled.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HANSOLO_FLOWWORKS_TEXT_DEPLOY` — FlowWorks' new text is on origin (HanSolo 28bce49539, 800f05861c) but not in its DLL or in a game, because its own pipeline run owns the DLL; NEXT: when that FlowWorks run ends, rebuild its DLL with tools/build.sh and deploy it by the method in /Users/mandrake/ClaudeWork/scratch/deploy-20261226/progress.md.
- `HANSOLO_MONOLITH_STALE_RUN_EDITS` — 124 files under /Users/mandrake/dev/HanSolo/runs differ from origin/main, most in FlowWorks and Faces: other writers' edits, or Gemini edits held back over files that moved. They are tarred with their list in /Users/mandrake/ClaudeWork/backups/gemini-night-20261226/monolith_differ_20261227.{tar,list}; NEXT: compare each listed file with origin/main, and where origin holds the newer text, write origin's copy into the work tree with git archive (never a reset).
- `HANSOLO_TERMINALBIOMES_CHILL_PATCH` — one TerminalBiomes text still fails, because the patch puts the Chill sound in the Scald-only Return Gallery (HanSolo dbd6ad8a1e); NEXT: fix the patch so the Chill sound is where the text says, then run text_pass.py check on TerminalBiomes-20261223T230411Z.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- A text pass reads a stale checkout unless it first levels the run with origin/main (filed: HanSolo recall/20261228T015503Z-text-pass-must-read-each-run.md)
- Killing a text reader left its agy child running and spending Gemini; 19 such orphans were found (filed: HanSolo recall/20261228T015503Z-killing-text-pass-reader-wrapper-left.md)
- The agy Gemini 5-hour meter lags the real window; stop on the first 429 burst (filed: HanSolo recall/20261228T015503Z-agy-gemini-5-hour-meter-reads.md)
- text_pass.py ties a fault to the text's own words, so a fix made elsewhere still reads as a fault (filed: HanSolo recall/20261227T200519Z-text-pass-py-keeps-reader-s.md)
- A HanSolo run's tools/deploy claims a game and restarts it, so a text-only landing cannot deploy without taking a game (filed: HanSolo recall/20261226T203724Z-text-only-landing-rebuilt-dll-new.md)

## Commits

```
33e755f4e1 ledger: OPS_MACHINE_LOAD_SHED_OVER_LINE_TVCL close
2657fb7db0 Weekly Crystallize pass: a scan for dumb things that ran, cost much and happened twice
23efe19e44 said: 1 event(s) of his words from Archmagi (said.py lander)
bda0d74e95 said: 1 event(s) of his words from Archmagi (said.py lander)
21895cf5bb said: 1 event(s) of his words from Archmagi (said.py lander)
ea18956202 said: 1 event(s) of his words from Archmagi (said.py lander)
0af2580056 ledger: RIMMANDRAKE_START_THE_BUILD_OF_THE_SHARED_BURIED_PART direct
2dcdf043e8 said: 1 event(s) of his words from Archmagi (said.py lander)
def2710679 ledger: ops_watch alarm(s) note:MACHINE_LOAD:disk.load_over_line
0ebf99f0d9 said: 1 event(s) of his words from Archmagi (said.py lander)
5b35518b9d Bestiary: the grown fambaa swims as the painted animal it walks as
14c5245500 ledger: detached run on RIMMANDRAKE_REDRAW_YOUNG_FAMBAA_SWIMMING_AND_PACK_TO_MATCH ended
e837bc87ed ledger: RIMMANDRAKE_REDRAW_YOUNG_FAMBAA_SWIMMING_AND_PACK_TO_MATCH direct
26a1d06109 Young fambaa: a second fresh judge passes the pictures that are installed after the reader's repair
f017dd9525 Repair pack fitting safeguards and preserve dry swimming pixels
90f8064dd5 ledger: RIMMANDRAKE_FIT_PAINTED_CLOTHES_TO_THE_HULKS_SHOULDERS direct
cbbd3f2abc Bestiary: the young fambaa swims and carries a pack as the same painted animal that walks
3b32ee812f ledger: detached run on RIMMANDRAKE_MAKE_OUR_OWN_GARMENTS_FROM_HIS_APPARELLO_PICKS ended
0a45ac9afe seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
3cebf49a9b ledger: RIMMANDRAKE_MAKE_OUR_OWN_GARMENTS_FROM_HIS_APPARELLO_PICKS direct
... 1619 more: git log --oneline 4a4742b040..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

