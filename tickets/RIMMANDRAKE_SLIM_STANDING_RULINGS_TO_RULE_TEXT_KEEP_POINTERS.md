---
id: RIMMANDRAKE_SLIM_STANDING_RULINGS_TO_RULE_TEXT_KEEP_POINTERS
title: Slim standing_rulings.md to rule text in place; every § pointer keeps working
project: rimmaster
type: build
status: open
owner: lukas
created: 2026-12-06T23:49:59-08:00
updated: 2026-12-06T23:49:59-08:00
source: manual
check: "{\"reason\":\"a command check needs the owner-side trusted flag; the acceptance test is in the body\",\"review_by\":\"2026-12-20\",\"type\":\"gap\"}"
---

The user's pick (card Sun Dec 6, 10:32 PM PST): "Slim it in place (Recommended)". Assessment: ~/ClaudeWork/crystallize/RimMandrake/2026-12-06-standing-rulings/assessment.md (91 sections, 56,420 words; 64 full-text, 12 unique rules, 1 provenance-only, 12 role/skill detail, 2 retired; quotes and ledger citations ~24% of words).

Work, as one crystallize pass of design/RimMandrake/standing_rulings.md:
- Keep every ## heading, so the 166 § pointers and 23 code files that read the path still resolve.
- Keep each section's rule text; replace each dated quote of the user with a pointer to its ledger event (owner_rulings.py finds it).
- Move the 12 role-file/skill sections to the file that owns the topic, leaving the heading with a one-line pointer.
- Delete the 2 retired sections (check first that no pointer names them).
- Give each of the 12 rules found nowhere else a CLAUDE.md line under the right activity heading.
- Change ruling_fast.py so a new ruling writes rule text here, not the user's quote (the quote is in the ledger).
- Update the 3 wording self-tests the assessment names to the new text.

Acceptance test: `grep -c '^## ' design/RimMandrake/standing_rulings.md` prints 89 (91 less the 2 deleted; it prints 91 before); the count of dangling § pointers to the file (a script over git grep against the headings, run before and after) does not rise; the eight self-tests that read the file exit as they did before, the three wording tests after their update; wc -w of the file falls by at least 13,000 words.

## Log
- 2026-12-06T23:49 mt-400028/ticket: new (manual)
