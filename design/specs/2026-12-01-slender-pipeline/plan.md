# The slender pipeline: the build plan

For Mandrake, and for each run that builds a part. Written by the Conductor on 2026-12-01. The findings and the fused
table are in `report.md` beside this page. Read `report.md` first.

## The goal and the date

- When the system account resets on Wed 2026-12-02 at 12:00 PM PST, game content starts again on a pipeline that has
  the cuts of `report.md` built, tested and on main.
- The first real user is FlowWorks 0.2.0. Its run is the test of this plan.
- Nothing in this plan removes one of the five things that hold the quality (`report.md`, "What holds the quality").

## Who builds, and where

No Claude helper builds tonight. The steven account must last to its reset, and Codex and Gemini have room.

| machine | builder | its part |
|---|---|---|
| Archmagi | Gemini (`run_gemini_job.py`) | Cards (in flight), Readings, the reviewer on the held fix reads |
| SteveDesktop | Codex (`run_codex_job.py`, the copy with the 24 h hang guard) | Router, Shape, In-game delta, Gates, Door form, Warm runs, Read beside, Pass and walk |
| Work Desktop | Gemini, started by the owner | Rules: the crystallize run of tonight. Afterwards, the tickets that the Conductor marks for it |
| Work Laptop | Gemini, started by the owner | The cold read of this plan against the code (section "Work Laptop") |
| the Conductor window | Fable | this plan, the launches, the reading of each result, the proof at the end |

## The workstreams

Each workstream is one whole-item job. It owns the files in its row. No other job changes those files while it runs.
`infrastructure/agents/gemini_worker/hands_off.txt` is the one list of files that live jobs hold; the Conductor keeps
it true.

| workstream | what it builds (row of the fused table) | files it owns | state at 6:00 PM PST | starts when |
|---|---|---|---|---|
| Cards | one run carries a mod version across its stages; no steward run for a reading that a program made; the judge beside the run | `maturation.py`, `maturation_dispatch.py`, `maturation_autonomy.py`, `maturation_hands.py`, `control.py`, `report_cards.py`, `judge_beside.py` | ticket 5 of 6 landed | running |
| Router | one command sends a whole job to the machine with room; the page and the graph show such jobs; the 24 h hang guard in the repo runners | `run_codex_job.py`, `run_gemini_job.py`, `codex_lane.py`, the work-router pages | running; hang guard landed | running |
| Shape | no shape-only run; no run that only reads old tickets again | `list_dispatch.py`, `list_shape.py`, `list_home.py` | running | running |
| In-game delta | in-game acceptance runs only the checks that the change touches | `rerun_relation.py`, `judge_certificate.py` | not started | now |
| Gates | the filing gate reads new work tickets only; no "three theories" clause; no preflight at the claim; no lease; a run that closed its own ticket reports nothing; the Conductor wake holds 8 KB at most; the close fills its own live-check line; the watcher waits for two failures | `filing_gate.py`, `run_end_wake.py`, `seat_restart.py`, `deadman_check.py`, and the claim, lease and close paths of `cli.py` | not started | now |
| Door form | a form lint at the publish door repairs or prints and never refuses; the whole set runs nightly | `publish.py`, `publish_tree_checks.json`, the lints | not started | now |
| Readings | one command prints the readings of "How we know it worked"; tonight's values are committed as the baseline | a new `efficiency_readings.py` and its selftest | not started | now |
| Warm runs | a run resumes in its own session after an account switch; no cold restart from a LEFT OPEN note where a resume can serve | `left_open_continue.py`, `detached_helper.py`, `role_launch.py` | not started | when the remote-launch fix job ends (it holds `detached_helper.py`) |
| Pass and walk | one command records his pass from any stage, with a note of what was not checked; nothing sends a mod back from "his walk"; a program writes the walk brief; it records his pass of Gimme Some Slack 0.3.0 | `maturation.py` and the walk files | not started | when Cards ends (the same files) |
| Read beside | the fresh read of a fix beside the fixing run, no ticket; the same read covers a new pipeline file | `fresh_reader.py`, `fixer_rule.py`, the rule text in `CLAUDE.md` | paused at his order; one commit waits in its clone | when the crystallize run has landed (it holds `CLAUDE.md`) |
| Rules | less rule text for every run to load | `CLAUDE.md`, the lessons, the skills | his crystallize run, from the Work Desktop | his start |
| Hooks | one gate process for each shell command | `.claude/hooks/`, `.claude/settings.json` | the trial starts tonight on SteveDesktop only; the fleet changes after its reading | now (his answer by card) |
| Designer chain | one warm Designer session with one blind judge beside it | `designer_stage.py`, `coverage_judge.py` | not started | after the first slender version passes (his answer by card) |

The order has one rule: jobs that own different files run at the same time, and jobs that own the same files run one
after the other. That gives two chains (Cards, then Pass and walk; the crystallize run, then Read beside) and the
rest in parallel.

## The rails

Each rule here binds every workstream. A brief points at this section and does not repeat it.

1. **A way back.** Two tags mark main. `pipeline/before-cards-2026-12-01` is the commit before the first cut of the
   day (the first Cards ticket). `pipeline/pre-slender-2026-12-01` is main when the jobs of this plan started, at
   5:57 PM PST; the cuts that landed between the two tags are the Cards tickets 1 to 5, the publish door of today
   and the 24 h hang guard. From the second tag on, each cut lands as its own commit, and its subject starts
   `slender:`. So `git log --grep '^slender:'` lists every cut of this plan, and a revert of one commit takes one cut
   back.
2. **One writer for a file.** A job does not change a file that another row owns. If it must, it stops and says so
   in its summary. It fetches before each publish.
3. **Test first.** Each change has a test that is red before it and green after it. Each new or changed machine of
   states answers "offline simulation: yes or no, and why" on its boundary page.
4. **Delete with the evidence.** A commit that removes a check says in its body what the check caught in the week
   (from `report.md`) and how to bring it back. A check with a catch on the record is never removed by this plan; it
   may only move to where it costs less.
5. **The plan eats its own cooking.** Each job gets its fresh read beside the run: it asks Gemini for one blind read
   of what it lands (`agy --print`, the files and never the verdict). The read finishes before the job closes its
   item. A significant finding is fixed and tested again in the same job; a nit goes to `polish.md`. The job files no
   fresh-read ticket and no machinery-review ticket for work of this plan.
6. **No new ceremony.** A job adds no gate, no ticket kind, no stage and no alarm. A nit in a file that it changed,
   it fixes. Any other nit is one line on the `polish.md` beside its page.
7. **Red main stops the night.** If a test of behaviour goes red on main after a `slender:` commit, the job that
   landed it reverts that commit first and repairs in its clone after. Nobody repairs forward on main.
8. **Old clients keep working.** A job that removes a verb, a flag or a record that a live run may still use (a
   lease call, a preflight call) keeps the old call accepted, as an act that does nothing, until the jobs of this
   night have ended. What a removed record guarded stays guarded: one run for a ticket, by an atomic claim.
9. **A watch through the night.** A loop on Archmagi, with no model in it, takes main each 10 minutes in a clone of
   its own. When main moved, it compiles every Python file of the pipeline and runs the read commands that every
   agent needs (`rimflow show`, `rimflow queue`, `list_dispatch.py status`, `./pipe show`, `detached_helper.py
   status`). A failure ends the loop and wakes the Conductor window, which reverts the newest `slender:` commit
   that touches the failed part. The loop is `D:\ClaudeWork\rimmandrake\scratch\slender_watch\watch.sh`.
10. **His holds bind.** The owner's holds, the `./pipe` stops and his five acts stay as they are. No job starts a mod
   run. No job starts a Claude run.

## The proof, before game content starts

The Conductor runs these on the morning of 2026-12-02, in this order, and reports each result.

1. Each workstream's own tests are green on main, and each `slender:` commit has its finished blind read, with no
   significant finding left open.
2. One Tweak lands through `./tweak` on a passed mod.
3. One small pipeline ticket goes through the Workshop Pipeline from filing to close. No shape-only run starts, no
   fresh-read ticket is filed, and its lead time is read.
4. His pass of Gimme Some Slack 0.3.0 goes on the record by the new command.
5. The changed mod path runs offline, on main: the simulation of the report-cards design (its section 13) carries a
   fixture version across its cards with a resume in the middle, and the in-game plan is printed for two cases. For
   a first version the plan holds every check. For the real change of Gimme Some Slack 0.3.0 the plan holds only
   the touched checks, each with its reason, and a check whose relation cannot be read is in the plan.
6. `efficiency_readings.py` prints the baseline of tonight.
7. The companion with the bridge fixes of today is deployed to a free game, and the bridge answers.
8. Last, on the commit that holds all of the above: the whole selftest suite runs once. This is a named full pass,
   because many parts of the machinery changed in one night. A landing after it runs its own touched checks.

The first in-game acceptance of FlowWorks 0.2.0 is the first real use of the changed path. The Conductor reads its
plan of checks and its result before the judge certificate of that version is taken.

A part that is not built by then does not hold the rest. Each workstream stands alone, with two exceptions that
FlowWorks 0.2.0 needs before its in-game stage: In-game delta, and Pass and walk. FlowWorks 0.2.0 starts at its
offline build, so those two have hours more.

## How we know it worked

`efficiency_readings.py` prints these from the records. The Conductor reads them one week after game content
restarts and brings him the two columns.

| reading | the week to 2026-12-01 | worked if |
|---|---|---|
| a ticket, filing to close, mean | 8.5 h | under 4 h |
| the wait before a run touches a ticket, share of the lead | 70% | under 40% |
| fresh-read tickets filed in a week | 482 | under 20 |
| pipeline code, commit to main, median | 10 min | under 3 min |
| a minor mod version, lock to his walk, active time | 29 h | under 20 h |
| refusals of his pass | 9 | 0 |
| tickets filed from a failure that happened, in a week | the baseline of tonight | not above the baseline by more than a quarter |

The last row is the guard on the noise floor. If it rises, the Conductor finds the cut that let the faults through
and reverts that one commit.

## What the owner does

- Work Desktop: start the crystallize run as planned. It must read
  `infrastructure/agents/gemini_worker/hands_off.txt` first and leave those files alone.
- Work Laptop: tell Gemini "Read `design/specs/2026-12-01-slender-pipeline/plan.md`, section Work Laptop, and do it."
- His three answers, by card at about 6:00 PM PST 2026-12-01: every fix gets a fresh read; the Designer chain is
  collapsed after the first slender version passes; the tool hooks get a trial on SteveDesktop first.

## Work Laptop

You are a cold reader of this plan. Change no code and no rule file.

1. Read `report.md` and this page whole. Read the two audits that `report.md` names.
2. For each row of "The workstreams", read the files that it owns. Find each place where two rows must change the
   same file or the same function, and each place where a cut would remove a check that some other code still
   relies on. Give the file and the line.
3. Find each step of the fused table that no workstream builds.
4. Write your findings to `design/specs/2026-12-01-slender-pipeline/cold_read.md`: at most 40 lines, the significant
   ones first, each with its concrete case. A finding with no concrete case is not significant; leave it out.
5. Commit that one file by its path and push it. Stop.
