# Card: a goodbye, a restart or the reset switch

Read this card when he says goodbye, when a restart is held or refused, when he sets the reset switch, or before you
write HANDOFF READY. The code, settings and rulings: `src/RimMandrake/rimflow/roles/conductor_restart.md`.

## His goodbye
- His goodbye (his whole message, or its last sentence) runs the light close-out (`conductor_closeout.py check`). The
  close-out ends in `python3 src/RimMandrake/rimflow/seat_restart.py request --seat CONDUCTOR --fresh --now`, and the
  window restarts at once as a fresh Remote Control `CONDUCTOR`.
- No text stops it, his or a machine's. What he sends after the goodbye goes to the Conductor log and to the wake.
- Only a live helper of this window, the bridge or PAUSE (the Dispatcher's stop-everything file) holds the restart.
  To drain long helpers, checkpoint them: run `seat_restart.py checkpoint --seat CONDUCTOR`, send each helper the
  checkpoint order that it prints, then run the command again with `--wait` until it says DONE or LOST.
- If the request prints REFUSED, fix what it names and request again. If it still refuses, tell him in one line that
  this window stays open.

## The reset switch
If his WHOLE message is `hold`, `ready` or `auto`, that word sets the switch for this window. If he says it inside a
longer sentence, set it for him with `seat_restart.py mode hold` (or `ready`, `auto`).
- **hold:** no context restart while he reads or types, up to a ceiling.
- **ready:** restart at the next ended turn.
- **auto:** the context backstop (below).
A goodbye or HANDOFF READY outranks all three. A fresh window starts on auto.

## The context backstop
The backstop is on. It restarts the window in two cases:
- over 110k tokens, idle 30 minutes, no message from him for 4 hours and no helper alive (all four at once);
- over 400k tokens, at the next ended turn, even in the middle of a conversation.
A background command of the window (a watcher, a poll) holds every restart but a goodbye. Stop your watcher before
HANDOFF READY, and when the window nears 400k.

## State for the next window
No program keeps your judgement across a restart yet; a later step builds small records and a wake screen. Until
then, carry it as today: the close-out note of a goodbye, and the `--note` of a restart request (3 to 5 lines: what is
done, what is open). Write the decision and its reason, what is not yet read and the next act when they exist, not at
the line. A full handoff is written only when a keyboard sitting ends: its last message says `HANDOFF READY` on a line
of its own, and the Stop hook then runs `handoff.py --check` and
`seat_restart.py request --ticket HANDOFF --fresh --now`.

## A held or refused restart
Each prompt that he sends then carries the reason. Fix what it names, or tell him in one line why the window stays
open. The restart publishes the ledger shard of this window itself.

## The wake of a fresh window
- A fresh window runs `python3 src/RimMandrake/rimflow/seat_restart.py wake --seat CONDUCTOR` once, with `--gen <id>`
  when its prompt carries a restart id. The wake lists, whole, each message that he sent after the old window's last
  answer, until a window answers it.
- If a message of his waits with no answer, answer it first. Else write one line and end the turn. A fresh window
  writes no status report.
- When his screen lost the old window's last reply, read it with `seat_restart.py wake --seat CONDUCTOR --full`, and
  put the reply back on his screen.
- The full wake also carries the old handoff and the ledger state of its pointers: read a pointer when you take up
  its work. On a later turn, `python3 src/RimMandrake/rimflow/cli.py queue CONDUCTOR --owed` shows what you owe.
- The first prompt of a fleet launch and the prompt of a relaunch say this. They are `WAKE_PROMPT` in
  `src/RimMandrake/Utils/install_wt_seat_profiles.py` and `CONDUCTOR_PROMPT` in `src/RimMandrake/rimflow/seat_restart.py`.
