---
id: RIMMANDRAKE_JUDGE_DELEGATION_POLICY_PREDICTION_DEC07
title: Judge the crystallize prediction for delegation_policy.md made 2026-12-07
project: rimmaster
type: action
status: open
owner: lukas
created: 2026-12-07T05:48:33-08:00
updated: 2026-12-07T05:48:33-08:00
due: 2027-01-06
source: manual
check: "{\"reason\":\"the numbered-section citations are a grep count, but whether an agent read the restored lines right is judged by the next pass\",\"review_by\":\"2026-12-21\",\"type\":\"gap\"}"
---

Prediction (crystallize render of design/RimMandrake/delegation_policy.md, landed 2026-12-07): in the 30 days to 2027-01-06, every live citation of delegation_policy §2.N or §4.N in the repo still resolves to a numbered item of that section, and the user corrects no delegation_policy rule restored in this pass (unanswered card, enact why, class-authorised call, standing_rulings pointers).
Due window: 2026-12-07 to 2027-01-06.
Measured-by: `git grep -nE 'delegation_policy(\.md)? ?§[24]\.[0-9]' | wc -l` equals the count of those citations whose number N is 1-5 for §2 and 1-7 for §4 (no dangling number), plus `python3 ~/dev/MandrakeWorkflows/skills/crystallize/scripts/owner_objections.py <conversations dir> 2026-12-07 2027-01-06` finding 0 objections naming delegation_policy.
Run folder: /Users/mandrake/ClaudeWork/crystallize/RimMandrake/2026-12-07-delegation_policy.md

## Log
- 2026-12-07T05:48 mt-400028/ticket: new (manual)
