# The result template: what every job of this plan writes at its end

Written by the Conductor on 2026-12-07, on the user's order: "give deep thought into the output template for each
so we can enforce compliance and debug what's wrong rapidly."

## Why one template

A reader of a job's end has three questions. Did the job do what the ticket asked? How do I know? Where do I
look when the result breaks next week? Free text answers these questions in a different place each time. The
template gives each answer one fixed line, so a person finds the answer in seconds and a program can read the line.

## Where the template is strict, and where nothing refuses

- The writer is strict. The job checks its own result before it ends, with
  `python3 src/RimMandrake/rimflow/job_result.py check <file>`. The check prints each missing or malformed line
  with its repair. The job repairs the file and checks again, in the same run.
- No reader refuses. The end step of the launcher runs the same check and writes its one `RESULT FORM:` line on
  the run record and the Conductor's line (`job_result.end_reading`). The end step of the launcher, the lanes and the
  Conductor read what is there. A line that
  is absent reads `COULD NOT LOOK`. The work still moves, and the gap is one note on the ticket.
- A fault in the template is a fault of form. A fault of form never voids a run, never spends a trial and never
  sends work back (`CLAUDE.md` §A fault of form is repaired where it is found).

Until `job_result.py` exists (ticket `RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END`), a job fills the
template by hand from this page.

## The template

The job writes the block below as the file `RESULT.md` in its job folder. A Gemini job also copies the block
into `DONE.md`. The same block is the job's last message. Each key is at the start of its line, in capitals,
with a colon. A key that has several values repeats on several lines. A key with nothing to say has the value
`none`, or `none, <reason>`; no key is left out. `ACCEPTANCE` of a `DONE` job is the one key whose `none` needs the
reason and a job that changed no code (§What each line is for).

```
RESULT: <ticket id>
STATUS: DONE | LEFT OPEN | BLOCKED
SUMMARY: <one sentence: what is different now for the user of the pipeline>
LANDED: <sha on origin/main> | none
ACCEPTANCE: <the exact command> | RED at <sha or "before the change"> | GREEN at <sha>
            or, for a job that changed no code: none, <why a job that changed no code has no test>
UNIT: <test file>::<test name> | <the promise that the test decides> | RED FIRST: yes | no, <why>
STAYS GREEN: <test file>::<test name> | <the correct case that must not go red>
PROMISE PAGE: <path of the boundary page> | <count of promises added>
CHANGED: <path> | <one line: what changed and why>
SWITCH: <setting or config key> | SHIPPED: <value> | ON: <command> | OFF: <command>
LIVE: <command> | <the line that the command printed> | <local time>
NOT SEEN LIVE: <what was not seen in real use> | READ IT WITH: <command>
UNTESTED: <one thing that no test covers>
DIFFERENT FROM THE TICKET: <where the code or the facts differed from the ticket, and what the job did>
FRESH READ: SEALED <path or sha> | NOT RUN: <why>
IF IT BREAKS: <the symptom a person would see> | LOOK AT: <file, function, log or command>
NEXT: <one act that another run or the Conductor must do> | none
```

## The words of a result

The user's ruling of 2026-12-07 (`design/RimMandrake/standing_rulings.md` §A record that a pipeline component
writes stands alone): a result stands alone, for another program and for a person who debugs with no context.

- Each line names its subject. A line uses no pronoun for a thing outside the line. A line uses no term that the
  run coined; a file, a function, a setting and a ticket are written by their full names.
- A field with a fixed set of values takes one of those values and no other. `STATUS` has three. `RED FIRST` is
  `yes` or `no, <why>`. `FRESH READ` starts with `SEALED` or `NOT RUN:`.
- A reading that failed is written `NOT READ: <the plain cause>`, for example `NOT READ: the clone is behind
  origin` or `NOT READ: the file is missing`. The older words `COULD NOT LOOK` mean the same and are read as the same.
- The job runs the binding-language check on the free text of its result before the job ends:
  `python3 src/RimMandrake/Utils/guiding_prose.py check <file>`. `job_result.py check` runs the same check. The
  job repairs each fault that the check returns, in the same run.
- No reader refuses a result for a fault of language, and no run is resumed for one.
- A worker whose brief names Truestore pages adds one line for each fact that a page did not hold: `TRUESTORE PAGE: <page> | NOT
  THERE: <the fact>`, or `TRUESTORE PAGE: <page> | NOT THERE: nothing`. The line is no key of the template: a worker with no
  page writes none (`src/RimMandrake/Utils/truestore.py`).

## What each line is for

- `STATUS` has three values and no others. `DONE`: the acceptance command is green on origin/main, or the job changed no
  code and `ACCEPTANCE` says `none, <reason>`. `LEFT OPEN`:
  the job set the work down; `NEXT` names the next step. `BLOCKED`: something outside the job stops the work;
  `NEXT` names what and who.
- `LANDED` names a sha that stands on origin/main. `job_result.py check` fetches origin and fails a sha that is not
  on origin/main, or that a later revert takes back (a tip-check eject) when no later commit takes that revert back.
  After an eject, write the sha of the commit that landed the change again, or `LANDED: none` with `STATUS: LEFT OPEN`.
- `ACCEPTANCE` carries both readings, red and green. One green reading alone shows nothing about the change.
  A job that changed no code (it read bars in a game, wrote a page, or changed records, text, art or data) writes
  `ACCEPTANCE: none, <reason>` and invents no test: a `git grep` of the job's own ledger line proves nothing.
  `job_result.py` looks for code files in each `LANDED` commit and among the files that the `CHANGED` lines name. One code
  file refuses the `none`. A job in another repository (HanSolo) names each changed file, with its
  extension, on a `CHANGED` line: a `CHANGED` line that names no file refuses the `none` too.
- `UNIT` has one line for each promise. The test has the same name as the promise on the boundary page.
- `STAYS GREEN` names at least one correct case that the new check must leave alone. A check that only goes red
  is not yet a good check.
- `SWITCH` gives the way back in one command. A change with no switch says `SWITCH: none` and says in `IF IT
  BREAKS` which commit to revert.
- `LIVE` and `NOT SEEN LIVE` keep "tested" apart from "seen in real use". A job never writes `LIVE` for a test run.
- `DIFFERENT FROM THE TICKET` is the line that finds a wrong ticket. A ticket is written from a reading that can
  be old. The job follows the code and says so here.
- `FRESH READ` records the one read of the changed files by a run that did not make the change
  (`python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`). `SEALED <path or sha>` names the
  sealed record of that read. `NOT RUN: <why>` says why no read ran, for example a change of text only.
- `IF IT BREAKS` is written for the person who debugs the change with no context. Give at least two lines: the
  most likely wrong result, and the most costly one.
- `NEXT` has one act for one owner. Several acts are several `NEXT` lines.

## What the template never holds

- No spend, cap or remainder figure.
- No narrative of the work. The commit messages hold the history.
- No claim without its command. "All tests pass" is not a line; the `ACCEPTANCE` and `UNIT` lines are.
