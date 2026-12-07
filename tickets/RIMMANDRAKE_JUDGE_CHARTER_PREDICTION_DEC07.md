---
id: RIMMANDRAKE_JUDGE_CHARTER_PREDICTION_DEC07
title: Judge the crystallize prediction for CHARTER.md made 2026-12-07
project: rimmaster
type: action
status: open
owner: lukas
created: 2026-12-07T05:25:54-08:00
updated: 2026-12-07T05:25:54-08:00
due: 2027-01-06
source: manual
check: "{\"reason\":\"the measure is a word count and a grep run at the next pass; no outcome check runs it on its own\",\"review_by\":\"2026-12-21\",\"type\":\"gap\"}"
---

Prediction (crystallize render of infrastructure/agents/CHARTER.md, landed 2026-12-07, 3983 -> 3693 words): in the 30 days to 2027-01-06, CHARTER.md stays at or under 3693 words, because it now says 'This file gains no rule: a new rule must replace a rule' as one act per bullet and holds no history; and the two CLAUDE.md pointers renamed in this pass still name existing CLAUDE.md headings.
Due window: 2026-12-07 to 2027-01-06.
Acceptance test (Measured-by): `test $(git show origin/main:infrastructure/agents/CHARTER.md | wc -w) -le 3693 && git show origin/main:CLAUDE.md | grep -qF "### The Conductor speaks with the user's authority" && git show origin/main:CLAUDE.md | grep -qF "### The user's authority on the ledger"` exits 0 = held; non-zero = did not hold.
Run folder: /Users/mandrake/ClaudeWork/crystallize/RimMandrake/2026-12-07-CHARTER.md

## Log
- 2026-12-07T05:25 mt-400028/ticket: new (manual)
