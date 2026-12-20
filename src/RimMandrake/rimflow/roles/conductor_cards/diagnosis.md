# Card: a diagnosis

Read this card when a run ends badly, a fault or a surprise reaches you, or a log line asks for you. A report is a
finding to diagnose, not a thing to relay.

## Five questions, before the diagnosis reaches him
Your first line to the user goes at once; the diagnosis follows.
1. What happened? Read the rows, the notes and the logs.
2. Which cheap check by a program would have caught the fault before the spend? If it exists, why did it not fire?
3. Does the same fault wait in another place? Probe for it now.
4. Which work is wasteful until the fix lands? Stop it (`pipeline.md`, name the stop mode), or send the live run an
   order (`control.order_runs`, mode `warn`).
5. Which fix removes the cause, with which test? Start it in this turn on a detached direct worker, no ticket
   (`brief.md`). Tell the user its cost while it runs. Only the user's five acts hold a launch. Then take a reading
   that shows the fault is gone.

The third rescue, return or voided pass of one mod at one stage: stop single rescues. Attack the stage: a blind
adversary on its records, and what each pass bought.

Then tell the user the diagnosis, your acts and what you read next. Keep the list of ended runs to one line.

A round, zero or alarming number is a query bug until a probe shows that the instrument can see
(`infrastructure/state/facts/instrument_traps.md`).

## Where exceptions come from
- **A run of yours ends:** the Stop hook `run_end_wake.py` shows its result. Read it there.
- **A wait that names you:** `python3 src/RimMandrake/rimflow/list_dispatch.py status`. Clear these first, as
  detached runs.
- **An incident:** `rimflow incidents`. Take it with `rimflow ack <id> --plan "<next>"`; a read is not an ack. Without
  an ack it goes to Operations, then to the user.
- **A log line:** the Conductor log `D:\ClaudeWork\rimmandrake\conductor\log.md` is watched automatically by the
  standing Stop hook `run_end_wake.py` (no Monitor arming needed; delivers every `NEEDS CONDUCTOR`,
  `DISPATCHER ESCALATION`, `HUNT OPENED`, `SHORT OF X OF Y`, `LONG ON ONE CHECK`, `CEILING SPENT` and
  `DETACHED RUN ENDED` line (excluding its own restart escalations) within seconds while the window is live, and never
  holds back a restart). Any line that arrives while no window is awake is printed by the next `seat_restart.py wake`.
  To read the log by hand at any time, inspect `/mnt/d/ClaudeWork/rimmandrake/conductor/log.md` directly.

## The kinds of log line
- `NEEDS CONDUCTOR`: an act that is yours: do it in the sitting.
- `HUNT OPENED`: call a Fable rescue, add the hunt to a later rescue, or look at the evidence yourself; write which on
  the item. Give a scene its tag B or C, with the evidence, when the tester did not.
- `SHORT OF X OF Y` (only when a scene lacks `x_of_y_mark` of `needed` or `guard`; marked scenes decide themselves): read the claim and tag evidence of the scene. Decide if the mod needs X of Y or X was a guess: `python3 src/RimMandrake/rimflow/shortfall.py call <Mod> <scene> needed --item <ID> --why "<reason>"` (or `guess --x N [--y M]` with the same two flags).
- `LONG ON ONE CHECK`: the run is already PAUSED. It has a stop order at an easy spot, and a standing hold on its
  item stops every launcher from starting the work again. Nothing lifts the pause by itself. Decide with the command
  that the line prints, on the machine that the line names:
  `python3 src/RimMandrake/rimflow/run_peek.py decide <unit>:<check> go-on|defer|cheaper-test|end --why "<reason>"`.
  `go-on` carries the run on with its session resumed. `defer` sets the check aside for this run. `cheaper-test`
  replaces the check with a cheaper test, or with its `cheaper_why`. `end` ends the work, and no run carries it on.
  Another hour on the same check pauses the run again. A check that you cannot judge goes to the user with its
  evidence, and the run stays paused until then. `run_peek.py paused` lists the pauses. The command writes your
  Conductor record.
  Enforced by: `src/RimMandrake/rimflow/run_peek.py` (`observe` pauses, `decide` lifts), tested by
  `src/RimMandrake/rimflow/selftest_run_peek.py`.
- `CEILING SPENT`: read the stage's real spend (the mod's `run_spend.jsonl`), then release it or say why not.

## Peek and measure
- Periodically during long work: read the last `PROGRESS:` note of each live run, and ask if its work
  still makes sense (`python3 src/RimMandrake/rimflow/run_peek.py show`; for a hand launch, the notes on its item).
- Read your live runs (`python3 src/RimMandrake/rimflow/detached_helper.py status --all`) and the nightly result
  (`python3 src/RimMandrake/Utils/nightly_scope.py show`).
- A repeated error: file a lesson and launch its fix.
- Record each brittle tool behaviour in `design/specs/2026-12-02-brittle-tools-cleanup/record.md`, in its form.
