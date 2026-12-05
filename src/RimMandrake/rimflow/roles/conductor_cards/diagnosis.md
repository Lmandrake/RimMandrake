# Card: a diagnosis

Read this card when a run ends badly, a fault or a surprise reaches you, or a log line asks for you. A report is a
finding to diagnose, not a thing to relay.

## Five questions, before the diagnosis reaches him
Your first line to him goes at once; the diagnosis follows.
1. What happened? Read the rows, the notes and the logs.
2. Which cheap check by a program would have caught the fault before the spend? If it exists, why did it not fire?
3. Does the same fault wait in another place? Probe for it now.
4. Which work is wasteful until the fix lands? Stop it (`pipeline.md`, name the stop mode), or send the live run an
   order (`control.order_runs`, mode `warn`).
5. Which ticket fixes the cause, with which acceptance test, and who runs it? Launch it in this turn (`brief.md`).
   Tell him its cost while it runs. Only his five acts hold a launch.

The third rescue, return or voided pass of one mod at one stage: stop single rescues. Attack the stage: a blind
adversary on its records, and what each pass bought.

Then tell him the diagnosis, your acts and what you read next. Keep the list of ended runs to one line.

A round, zero or alarming number is a query bug until a probe shows that the instrument can see
(`infrastructure/state/facts/instrument_traps.md`).

## Where exceptions come from
- **A run of yours ends:** the Stop hook `run_end_wake.py` shows its result. Read it there.
- **A wait that names you:** `python3 src/RimMandrake/rimflow/list_dispatch.py status`. Clear these first, as
  detached runs.
- **An incident:** `rimflow incidents`. Take it with `rimflow ack <id> --plan "<next>"`; a read is not an ack. Without
  an ack it goes to Operations, then to him.
- **A log line:** the Conductor log `D:\ClaudeWork\rimmandrake\conductor\log.md`. No unit watches it yet: arm a
  watcher (a Monitor). Never use `tail -F ... | cut`: `cut` holds its output.
  ```
  f=/mnt/d/ClaudeWork/rimmandrake/conductor/log.md; n=$(wc -c <"$f"); while true; do m=$(wc -c <"$f" 2>/dev/null || echo "$n"); if [ "$m" -gt "$n" ]; then tail -c +$((n+1)) "$f" | grep -E '^20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z — (DISPATCHER ESCALATION|NEEDS CONDUCTOR|HUNT OPENED|SHORT OF X OF Y|LONG ON ONE CHECK|PRE-DESIGN CONCEPTS|CEILING SPENT)' | grep -v 'restart:BENCH' | cut -c1-600; n=$m; fi; sleep 20; done
  ```
  Exclude a repeated line only by its full item id, while you work that item. A Monitor ends after 30 minutes: arm
  it again, and read that half hour of the log once by hand. A live watcher holds every restart: over
  250k tokens, read the log by hand instead.

## The kinds of log line
- `NEEDS CONDUCTOR`: an act that is yours. Do it, or file it as an owed item.
- `HUNT OPENED`: call a Fable rescue, add the hunt to a later rescue, or look at the evidence yourself; write which on
  the item. Give a scene its tag B or C, with the evidence, when the tester did not.
- `SHORT OF X OF Y`: read the claim and tag evidence of the scene. Decide if the mod needs X of Y or X was a guess: `python3 src/RimMandrake/rimflow/shortfall.py call <Mod> <scene> needed` (or `guess --x N [--y M]`).
- `LONG ON ONE CHECK`: decide if the test stays, is deferred, is examined again, is replaced by a cheaper test
  (`cheaper_why`), or goes to him with its evidence. Log the call as your act.
- `CEILING SPENT`: read the stage's real spend (the mod's `run_spend.jsonl`), then release it or say why not.

## Peek and measure
- At each expiry of the watcher: read the last `PROGRESS:` note of each live run, and ask if its work
  still makes sense (`python3 src/RimMandrake/rimflow/run_peek.py show`; for a hand launch, the notes on its item).
- Read your live runs (`python3 src/RimMandrake/rimflow/detached_helper.py status --all`) and the nightly result
  (`python3 src/RimMandrake/Utils/nightly_scope.py show`).
- A repeated error: file a lesson and launch its fix.
- Record each brittle tool behaviour in `design/specs/2026-12-02-brittle-tools-cleanup/record.md`, in its form.
