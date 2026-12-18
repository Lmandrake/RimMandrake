---
id: RIMMANDRAKE_REWRITE_TEST_ONE_CARE_LINE_MANDRAKE_CANNOT_PARSE
title: "Rewrite RimMandrake's Test 1 line: Mandrake cannot parse 'show that someone would care'"
project: rimmaster
type: repair
status: done
owner: lukas
created: 2026-11-25T01:20:27-08:00
updated: 2026-12-17T23:53:13-08:00
source: agent
check: "{\"reason\":\"owner wording decision\",\"review_by\":\"2026-12-09\",\"type\":\"gap\"}"
close_reason: "evidence: commit:51c0a7a9d"
closed: 2026-12-17T23:53:13-08:00
---

~/dev/RimMandrake/CLAUDE.md line 434: 'Test 1 comes before you touch code, a def, a test, a hook or a brief. Show that someone would care about the fix.' Mandrake, 2026-11-25 (speed crystallize card): 'I like the speed rule. I do NOT like RimMandrake's. Show that someone would care about the fix? What the heck does that even MEAN?' It also clashes with the global speed rule's 'Just do it on anything uncontested (... one-line fix ...)'. Find what Test 1 means in RimMandrake's own docs, then put a rewrite to Mandrake. Acceptance test: none, an owner wording decision.

2026-12-17: the line moved. CLAUDE.md:407 now says 'Apply Test 1 (worth the touch) before changing code'; the phrase lives in design/RimMandrake/standing_rulings.md:175: 'Change code, a def, a test, a hook, or a brief only when someone would care about the fix—namely when at least one holds:' followed by three conditions (a significant finding that ordinary operation reaches; a failure that happened; a ticket carrying a red test). 'Someone would care' means exactly those three. Proposed rewrite of :175: 'Test 1, asked before you change code, a def, a test, a hook or a brief: change it only when one of these holds:' (drop 'someone would care about the fix—namely'). The clash with the global 'just do it on a one-line fix': Test 1 asks whether the fix is worth making at all; the global rule says do not pre-check an uncontested fix you already decided to make. Not applied: owner wording decision, and RimMandrake lands only via ./publish from a seat clone. NEXT: put the proposed :175 rewrite to Mandrake on a question card and, on his word, land it with ./publish from a RimMandrake seat clone.

## Log
- 2026-11-25T01:20 mt-400028/ticket: new (agent)
- 2026-12-17T20:58 mt-515497/ticket: note
- 2026-12-17T23:53 mt-515497/ticket: close (evidence: commit:51c0a7a9d)
