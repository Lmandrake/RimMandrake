# Card: a goodbye, a restart or the reset switch

Read this card at goodbye, a reset switch, a held restart or before HANDOFF READY.
Full rules: `src/RimMandrake/rimflow/roles/conductor_restart.md`.

## His goodbye
- The user's goodbye (the whole message, or its last sentence) runs the light close-out (`conductor_closeout.py check`). The
  close-out ends in `python3 src/RimMandrake/rimflow/seat_restart.py request --seat CONDUCTOR --fresh --now`, and the
  window restarts at once as a fresh Remote Control `CONDUCTOR`.
- No text stops it. What the user sends after the goodbye goes to the Conductor log and to the wake.
- Only a live helper of this window, the bridge or PAUSE (the Dispatcher's stop-everything file) holds the restart.
  To drain long helpers, checkpoint them: run `seat_restart.py checkpoint --seat CONDUCTOR`, send each helper the
  checkpoint order it prints, then run the command again with `--wait` until it says DONE or LOST.
- If the request prints REFUSED, fix what it names and request again. If it still refuses, say in one line that
  this window stays open.

## The reset switch
If the user's WHOLE message is `hold`, `ready` or `auto`, that word sets the switch for this window; inside a
longer sentence, set it with `seat_restart.py mode hold` (or `ready`, `auto`).
- **hold:** no context restart while the user reads or types, up to a ceiling.
- **ready:** restart at the next ended turn.
- **auto:** the context backstop (below).
A goodbye or HANDOFF READY outranks all three. A fresh window starts on auto.

## The context backstop
Read `./pipe settings`. These keys are under `role_schedule.seat_restart.bench`:
- quiet: context above `backstop_quiet_tokens`, turn idle beyond `backstop_quiet_idle_s`,
  the user's last message answered, no helper alive;
- his send: context above `backstop_quiet_tokens` when the user sends a message, nothing holding. His prompt then
  carries CONTEXT RESTART: do not work on the message, run the request it names and reply in one line. The fresh
  window answers his message first;
- a program notice: context above `backstop_quiet_tokens` when a program notice alone wakes the window (a run's end,
  Stop hook feedback), nothing holding. The notice carries CONTEXT RESTART: run the request it names, do not act on the
  notice. The fresh window's wake prints the notice whole and that window acts on it;
- idle: context above `backstop_ctx_tokens`, window idle beyond `backstop_idle_s`,
  no user message beyond `backstop_human_idle_s`, no helper alive;
- busy: context above `backstop_hard_tokens`, at the next ended turn, even in a conversation.
A machine notice delays a restart to its turn's end and never cancels it; his input cancels it.
A background command of the window holds every restart but a goodbye. The Conductor log watcher does not: it ends
with the window.

## State for the next window
Record a decision that no ledger act of yours holds, in the work:
`python3 src/RimMandrake/rimflow/conductor_record.py add --decision "..." --reason "..." --not-read "..." --next "..."`.
Take the time from the clock. A restart `--note` is one line, or none. Write a full handoff only at the end of a keyboard sitting. The last message says
`HANDOFF READY` on a line of its own, and the Stop hook runs `handoff.py --check` and
`seat_restart.py request --ticket HANDOFF --fresh --now`.

## A held or refused restart
Each prompt carries the hold's reason. Fix the cause, or say why the window stays open.
The restart publishes this window's ledger shard.

## The wake of a fresh window
- A fresh window runs `python3 src/RimMandrake/rimflow/seat_restart.py wake --seat CONDUCTOR` once, with `--gen <id>`
  when its prompt carries a restart id. The wake lists, whole, each message the user sent after the old window's last
  answer, until a window answers it. Below them the wake prints a count for each list and one line for each act that is
  due now; each count line names the command that prints its list.
- This window starts with fewer tools and skills than a worker, and a command's output past 8,000 characters shows its
  start, its end and the path of the whole (`design/specs/2026-12-22-conductor-window-small/boundary.md`). A skill that
  is not in the list still reads by its path under `skills/`.
- The window runs `python3 src/RimMandrake/rimflow/wake_screen.py` for door words, records, owed, incidents, runs, games and accounts.
  Answer a waiting user message first. Else write one line and end the turn.
- When the user's screen lost the old window's last reply, read it with `seat_restart.py wake --seat CONDUCTOR --full`, and
  put it back.
- The full wake also carries the old handoff and the ledger state of its pointers: read a pointer when you take up
  its work. Later, `python3 src/RimMandrake/rimflow/cli.py queue CONDUCTOR --owed` shows what you owe.
- Fleet launches and relaunches carry these instructions in `WAKE_PROMPT` of
  `src/RimMandrake/Utils/install_wt_seat_profiles.py` and `CONDUCTOR_PROMPT` of `src/RimMandrake/rimflow/seat_restart.py`.
