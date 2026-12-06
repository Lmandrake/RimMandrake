# Direct-line tools: handoff state (2026-12-05)

The job: make the pipeline tools obey the owner's principle of 2026-12-05, "Known work is done directly; the pipeline is
for what must be found out", in parts A to F, plus the owner's three card answers of the same afternoon
(`design/RimMandrake/standing_rulings.md` §Card answers, owner, 2026-12-05). The builder stopped here on the
coordinator's order (the Conductor window runs no subagents). Work clone: `/home/mandrake/rm/scratch/BENCH/direct-line`
(sparse, branch `main`). No local branch holds unpublished work. All shas below are on origin/main.

## Parts

- **A DONE 238865ed00de.** `detached_helper.py launch --direct` opens a direct line and starts its one worker on the
  short path (no Shape, no bundle, no claim ceremony). Fresh-read repair: a68240de5fe.
- **B DONE dea0b5bf2cd8.** A direct line is a ledger item of kind `direct`, marked `mine`, `open` or `taken`. The lane
  and the Maturation tick never start a `mine` line, and no bundle takes one. Fresh-read repair: 748e0fb188e (quoted
  git paths in `read_owed`; `list_shape.facts()` now carries the mark).
  Replay: before the change, the lane launched both duplicate items (Oddu, Ignition). After it, a `mine` line reads
  "owed" with no launch, no shape and no bundle, and an `open` line gets exactly one short-path launch.
- **C DONE 7efbc4a01a82, dad26aa1409d.** `direct_record.py check` prints what a direct commit still owes. `./publish`
  prints it for each commit with a `Direct:` trailer and never fails the landing. Fresh-read repair: 5e890cac11a.
- **D DONE f3b580597142.** `direct_record.py count` gives the direct fixes per mod and component, and the 14-day
  Workshop table (below). Fresh-read repair: 33d3dcb38c8.
- **E DONE f91a04b90f43.** Known work no longer asks for tickets and prose. The changed lines:
  - `infrastructure/agents/CONDUCTOR.md`: two lines;
  - the Conductor cards `brief.md`, `design_talk.md`, `diagnosis.md` and `walk.md`;
  - four bullets each in `CLAUDE.md`, `infrastructure/agents/CHARTER.md` and `standing_rulings.md`;
  - `ticket_preflight.py` and the `conductor_goodbye.py` hook.

  `operations.md:350` is left as it was, because it is about find-out work. Fresh-read repair: f7c0c1bfaf8.
- **F DONE c4eaa6d04dcd.** It adds the boundary pages `design/specs/2026-12-05-direct-{line,launch,record}/boundary.md`
  (8/8, 10/10 and 21/21 promises tied), two promises on the list-dispatch page, and the glossary words "direct line",
  "the account lines", "the load line of a machine" and "the spend stop of a run". Fresh-read repair: 1d7a5d31f89, on
  origin. The builder's 520 s timeout then killed the reader, before it wrote its `.repair.json` seal. The
  folder `/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/c4eaa6d04dcd.../` holds only the decision JSON and a
  `lock`.

## Card rulings

- **"Code yes, the rest no" DONE** (B, C). A close asks for one fresh read only when it changed code. A state that
  cannot be looked up reads COULD NOT LOOK, never clear.
- **"Known now, rest measured" DONE** (A to E). Known jobs get the one-line open and close and one worker now.
  Find-out work keeps today's process until the 14-day table is before the Conductor and the owner.
- **"I mark each line" DONE** (B). Every line is `mine` (the default) or `open`. `rimflow direct mark` changes the
  mark, and a run's start of an `open` line makes it `taken`, once.

## Usage

    rimflow direct open [mine|open] "<line>"
    rimflow direct mark <id> mine|open [why]
    rimflow direct release <id>
    rimflow direct close <id> <sha|evidence>
    python3 src/RimMandrake/rimflow/detached_helper.py launch --seat BENCH --direct "<one line>" --brief-file F --budget-usd USD --model M [--item <id>]
    python3 src/RimMandrake/rimflow/direct_record.py check <sha>... [--root DIR]
    python3 src/RimMandrake/rimflow/direct_record.py count [--days 14 | --since YYYY-MM-DD] [--until YYYY-MM-DD]

A direct commit carries the trailer `Direct: <what the pipeline did not find>`.

## The 14-day Workshop table (2026-11-21 .. 2026-12-05)

There was 1 direct commit in the window. The table covers 3351 pipeline tickets and 0 direct lines; 196 mod tickets
are left out.

| | value |
|---|---|
| events per ticket (median / mean / max) | 7 / 10.1 / 1216 |
| runs per ticket (median / mean / max) | 0 / 0.5 / 13 |
| tickets that ran again | 158 |
| restarts | 241 |

Restarts by cause (tickets / restarts):

| cause | tickets | restarts |
|---|---|---|
| the run left it open (LEFT OPEN) | 37 | 50 |
| no cause recorded | 33 | 48 |
| relaunched by list_dispatch | 28 | 28 |
| waited, then ran again | 20 | 24 |
| work bundle moved on | 20 | 24 |
| launch refused or failed | 12 | 16 |
| killed | 10 | 15 |
| spend stop | 12 | 13 |
| pipe stop --kill | 7 | 7 |
| voided | 5 | 6 |
| ended open and silent | 3 | 4 |
| exit code | 3 | 3 |
| continue alarm | 1 | 3 |

## Left for the detached worker

1. Run `python3 src/RimMandrake/rimflow/new_machinery_review.py file 238865ed00de dea0b5bf2cd8 7efbc4a01a82
   dad26aa1409d f3b580597142 f91a04b90f43 c4eaa6d04dcd`. The builder did not run it.
2. The read of c4eaa6d04dcd has no seal. Run `python3 src/RimMandrake/rimflow/new_machinery_review.py holds <paths>` on its
   six paths. If they do not hold, run the read again with a timeout longer than 520 s, and remove the stale `lock`
   only if no reader is running.

## Untested, and what still contradicts the principle

- No live direct run has been made yet.
- `owner_objections` reads COULD NOT LOOK in a scratch clone.
- The owner has not yet read the 14-day count.
- The `tickets` part of `direct_record.py check` is noisy on the shared rule files. Over A..F it listed 110 lines, 43 of
  them naming `CLAUDE.md` and 25 naming `standing_rulings.md`.
- By the card ruling, find-out work keeps the old ceremony.
- A close that changed code still waits on a fresh read of about 3.5 minutes.
