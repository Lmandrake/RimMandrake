# Card: a brief for a worker that you launch

Read this card before you launch a worker by hand. Do small deterministic acts yourself (a close, a resume); never
launch a worker for an act that costs less than its brief.

## The launch
- `python3 src/RimMandrake/rimflow/detached_helper.py launch --seat CONDUCTOR --item <ID> --brief-file <F>
  --budget-usd <cap> --model <opus|sonnet|fable>`; with no `--model` it runs on Sonnet. It survives your restart; its end
  wakes this window. Start no in-window subagent, unless the user orders it in the sitting.
- With no `--host` the run starts on this machine. `--host SteveDesktop` starts it on Guardian. Read both loads first (`./now`).
- Tickets of one mod or one file set go in one brief.
- A worker for the user's typed words: add `--said <key>`. The brief then carries his words whole, and you copy none
  by hand (`design/specs/2026-12-14-his-words-stay-open/boundary.md`).
- Size the cap to the job; there is no default. A `--resume` without `--budget-usd` keeps the earlier cap. Never tell
  the worker its spend (`CLAUDE.md` §No launched agent is told its spend).
- Each limit you set (a cap, `--max-s`, a count, a cut of text) names its danger and the evidence the danger happens,
  in the brief or the launch note. Else leave it off.
- A Fable worker only for design or a very hard problem; a Fable Rescue takes `--effort high`. Ladder:
  `infrastructure/agents/Agent_Policy.md`.
- No program starts a ticket by itself: an open ticket waits until you launch it.
- A load hold on a hand launch is a machine brake, no gate to repair: use `--host` for a machine under its line, or
  wait. `--despite-load` is only for a run that lowers the load or works on another machine. The user's order is no
  such reason; a subagent is no way past it.

## What every brief says
- The SKILL.md paths for its kind of work (`skills/BY_WORK.md`); a worker sees only the skills its brief names.
- The two tests, when the work can touch code, file a ticket or judge (`CLAUDE.md` §Touching code has a cost). One
  brief per cause or file set.
- Never forbid a worker to fix a fault that it finds and understands. A brief may withhold a fix only when the change is big or has parts that nobody has measured; then the worker writes what must be measured first.
- A defect with a known fix is fixed in that run: The pipeline fixes its own defects (`CLAUDE.md` §Stops that the work did not cause).
- `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` with your text in `--why`. Never the ruling
  RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS: rimflow refuses it for a launched run.
- That the worker starts no workers, and which stop mode applies to any run it can stop.
- For a by-card item, the picked description word for word (`card_for_owner.md`).

## A brief that reviews, judges or audits
- It states the level that is enough, when to stop looking, and the polish route that files no ticket. A judge refuses
  flaws, not polish. A flaw that the judge can fix, it fixes in its run, test first, and a new blind judge validates
  the fix: for pipeline code never a third look; for a mod, until a judge passes (`CLAUDE.md` §Touching code has a cost).
- A code review names the boundary page, and the reviewer fixes (`CLAUDE.md` §Code is clean when its promises are
  tested). One fresh reader reads a fix once, with the file, page and tests, never the diff.

## What you owe
- A promise kept in the sitting needs no item; unfinished at its end, it is `rimflow direct open "<act>"`; a
  find-out one is owed: `rimflow file <ID> --for CONDUCTOR --kind owed --title "<act>" --caused-by <item>`, with what
  wakes it: `--wait-until <date>`, `--effect <check>`, `--wakes <unit>.timer`, or its class `--wakes SHOW|HIS`. A line
  with none reads NO TRIGGER in the owed view.
- Park an owed item only on a trigger outside you (a date, a run end). Discharge it with evidence: `close --sha`, or
  `--no-code` with a sha, run id, path or `told him at <time>`.
- A brief whose decision is yours (a census, a study) tells the worker to close its item with the sha of its page. File
  your reading of the page as a separate owed item first.
