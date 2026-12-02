# RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD

## spec

Note for the Work Desktop worker (the Conductor, 2026-12-02 10:01 AM PST): you took this ticket at 9:59 AM PST. The brief below was written for a reader on Archmagi. On your machine: text and record edits land on main as you land them today; a code fix or a new test goes on a branch `outside-review/RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD` for the Archmagi reader, as `roles/outside_reviewer.md` says. Where the brief says `./publish`, read "your landing route". You wrote none of these four commits, so you are a fresh reader of them.


Item: `RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD`. You are one fresh reader, on the Conductor's order.
You made none of these commits. The Conductor speaks with the owner's authority. Ledger flag for your acts:
`--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "<the Conductor's text and your reason>"`.
Start no helper of your own.

## Why

Proof step 1 of the slender pipeline (`design/specs/2026-12-01-slender-pipeline/proof_2026-12-02.md` §Blind reads)
reads FAIL: 12 of 36 slender commits have no finished read on record. Four of the 12 changed pipeline code that every
mod run passes through. Those four get their one fresh read now. The other eight are wording, records, outlines or a
data baseline, or are covered by a later read of the same code; they get no read.

## Your role file

Read `src/RimMandrake/rimflow/roles/code_review.md` whole and follow it: the meaning of significant, the stop level,
the polish route. Read `CLAUDE.md` §Code is clean when its promises are tested. Skills, by path:
`~/dev/MandrakeWorkflows/skills/mutate-your-checker/SKILL.md`, `skills/clone-landing-commits/SKILL.md`,
`skills/using-rimflow/SKILL.md`.

## The four reads

Read each file as it stands on origin/main now, whole, once, against its page and its tests. Use `git show <sha>`
only to learn which part the commit touched; judge the code of now. Before each file, run
`python3 src/RimMandrake/Utils/code_review_status.py check <path>`: a FLAGGED file gets no read (write "FLAGGED, not
read" in the record). A file that no live path reaches gets no read (say what you checked).

| commit | what it did | code to read | page |
|---|---|---|---|
| `84424a737f` | retired the ticket pickup preflight | `src/RimMandrake/rimflow/ticket_preflight.py`; the preflight calls in `src/RimMandrake/rimflow/cli.py` | the boundary page that the commit changed (`git show --stat 84424a737f`) |
| `29bb4a34f1` | names unreadable records in the walk brief | the walk brief functions of `src/RimMandrake/rimflow/maturation.py` and `maturation_autonomy.py` that the commit touched | `design/specs/2026-12-01-pass-and-walk/boundary.md` |
| `d8d51d6437` | records an unreadable version tag lookup | the pass and tag functions of `src/RimMandrake/rimflow/maturation.py` that the commit touched | `design/specs/2026-12-01-pass-and-walk/pass/boundary.md` |
| `d62530632e` | card launch and resume proof, with a cap repair | the part of `src/RimMandrake/rimflow/judge_beside.py` that the commit touched; `selftest_report_cards.py` | `design/specs/2026-12-01-stages-are-report-cards/boundary.md` |

`maturation.py`, `cli.py` and `judge_beside.py` are large. For those three, the read is the functions that the commit
touched and what they call inside the same file, not the whole file. Say so in the record.

## What you do with a finding

- **Significant** (measured, or predicted with a concrete case, this input, this wrong result, to break a stated
  promise or cause a failure): fix it in this run. First write a test and see it fail. Then fix it and see the test
  pass. Land with `./publish`. Then flag the file: `python3 src/RimMandrake/Utils/code_review_status.py flag <path>
  --why "<the finding>"`. Nobody reads a flagged file again; there is no third read.
- **A test gap** (the code keeps the promise, but no test would go red if it broke): write the test, red on a planted
  fault, green on the real code. A test gap does not flag the file.
- **Anything else**: one line on the `polish.md` beside the page. Never a ticket.
- Another live run may hold `judge_beside.py` (the judge brief calibration job, item
  `RIMMANDRAKE_CALIBRATE_BLIND_ROUND_AND_LIVE_GAME_JUDGE_BRIEFS`). If your fix needs a file that
  `infrastructure/agents/gemini_worker/hands_off.txt` or a live run holds, write the finding and its red test on this
  item as a `LEFT OPEN:` note instead of the fix. That is the one allowed hand-on.

## Level and stop

One read of each of the four. Enough is: each commit has a verdict (nothing significant; or the finding, its test and
its fix sha), recorded with `code_review_status.py mark-clean` where the read found nothing significant. Stop there.
No limit of time or count is set; none is needed for four single reads.

## Record and close

- Add one line for each of the four to the Blind reads table of the proof page (replace its `NO READ FOUND` cell with
  your read's record and verdict), and publish that edit.
- Close: `rimflow close RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD --sha <sha>` with the ruling flag
  above. If a stop reaches you, the mode is `--at-easy-spot`: finish the read in hand, write a `LEFT OPEN:` note, end.

## Report (short)

Four lines: commit, verdict, sha of any fix or test, flag or clean.

## verify

The four rows of the Blind reads table in `design/specs/2026-12-01-slender-pipeline/proof_2026-12-02.md` for `84424a737f`, `29bb4a34f1`, `d8d51d6437` and `d62530632e` no longer say `NO READ FOUND`; each holds the read record and its verdict.

## criteria

Each of the four commits has one fresh read with a recorded verdict. A significant finding has its red test and its fix (or its branch). No third read.

## refs

file: design/specs/2026-12-01-slender-pipeline/proof_2026-12-02.md
file: src/RimMandrake/rimflow/roles/code_review.md
