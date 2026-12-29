# Conductor window restarts: goodbye, reset switch, context backstop, handoff, checkpoint
- For what the window does, read the restart card, `src/RimMandrake/rimflow/roles/conductor_cards/restart.md`.
- This file says how the code carries out each rule of that card. It also names the settings that the code reads.

## The reset switch, the goodbye kill and the backstop

- **The reset switch:** if the user's WHOLE message is `hold`, `ready` or `auto`, that word sets the switch for this window (`.claude/hooks/conductor_goodbye.py`; `src/RimMandrake/rimflow/reset_mode.py`). The status line shows the switch.
- **hold:** no context restart while the user reads or types, up to a ceiling. The ceiling is `hold_ceiling_tokens`, or `hold_max_s` with no message from the user. Past the ceiling, the auto backstop limits apply again. The window tells the user once that the hold ceiling has passed.
- **ready:** restart at the next ended turn, at any size. A new message from the user makes the restart wait one more ended turn.
- **auto:** the limits below.
- **The goodbye kill is ON** (`seat_restart.seats.BENCH._why_enabled`).
- **The context backstop for this window is ON** (`seat_restart.seats.BENCH._why_backstop`).
- For the quiet restart, read `./pipe settings role_schedule.seat_restart.bench.backstop_quiet_tokens` and `./pipe settings role_schedule.seat_restart.bench.backstop_quiet_idle_s`. When context and turn idle time pass those lines, the user's last message is answered and no helper is alive, the quiet restart runs.
- For the restart at his send, the same `backstop_quiet_tokens` line applies. When the user sends a message to a window past that line in auto, with no helper alive and no background command, `conductor_goodbye.py` puts the CONTEXT RESTART steps on his prompt. The window does not work on the message: it runs `seat_restart.py request --seat BENCH --ticket CONTEXT --fresh --now` and replies in one line. The kill is instant, as for a goodbye, and the fresh window's wake prints his message whole and answers it first.
- For the restart at a program notice, the same line and the same conditions apply when a program notice (a machine notice: a run's end, a Monitor event, Stop hook feedback) alone wakes the window. The window runs the same request and does not act on the notice. The fresh window's wake prints the notice whole, below his messages, and that window acts on it. Boundary: `design/specs/2026-12-22-notice-wake-restart/boundary.md`. Enforced by: `src/RimMandrake/rimflow/seat_restart.py` (`is_his_prompt`, `open_inputs`).
- A machine notice (a run's end, a Monitor event, Stop hook feedback) never cancels a quiet, idle or busy restart: the kill waits for the notice's turn to end. His own input still cancels it.
- Enforced by: `src/RimMandrake/rimflow/seat_restart.py` (`send_restart_reason` in the UserPromptSubmit hook `.claude/hooks/conductor_goodbye.py`; `_waits_out_notice` in the Dispatcher's tick), tested by `src/RimMandrake/rimflow/selftest_conductor_send_restart.py`.
- For the idle restart, read `./pipe settings role_schedule.seat_restart.bench.backstop_ctx_tokens`, `./pipe settings role_schedule.seat_restart.bench.backstop_idle_s` and `./pipe settings role_schedule.seat_restart.bench.backstop_human_idle_s`. When context, window idle time and time since the user's last message pass those lines and no helper is alive, the backstop restarts the window.
- For the busy restart, read `./pipe settings role_schedule.seat_restart.bench.backstop_hard_tokens` and `./pipe settings role_schedule.seat_restart.bench.quiet_s`. When context passes that line, the backstop restarts the window at the next ended turn after the quiet period, **even mid-conversation**. The user's typing cancels the restart, and the next tick re-arms it.
- **Unsent text holds every restart, a goodbye too.** While the input box holds text that the user typed and did not send, or the user typed there in the last 2 minutes, no program ends the window. A box that cannot be read holds it also. A day after the user's last key the draft is saved and the window goes; the next wake prints it as HIS UNSENT DRAFT. When the user orders the restart now, run `seat_restart.py draft --seat CONDUCTOR --let-go --why "<the user's words>"`. Boundary: `design/specs/2026-12-29-unsent-draft/boundary.md`. Enforced by: `src/RimMandrake/rimflow/seat_draft.py`, tested by `src/RimMandrake/rimflow/selftest_unsent_draft.py`.
- A goodbye outranks all of the backstop. A goodbye is instant, and only unsent text or a hold below stops it. The goodbye restart joins any pending backstop restart.
- The user's message is not a Dispatcher trigger. The one exception is the user's **goodbye** in the standing Remote Control `CONDUCTOR` window.
- The goodbye runs the LIGHT close-out. The close-out has three parts: a program check of the user's rulings and answers against the ledger; open promises, filed `--for OWNER`; a 3-5 line note to the Conductor log, which the wake reads.
- The program check is `conductor_closeout.py check`. `seat_restart.py request` stores its verdict and its gaps. The next wake prints them until they are recorded or dismissed.
- `.claude/hooks/conductor_goodbye.py` matches the user's WHOLE message and prints the close-out. The close-out ends in `seat_restart.py request --seat CONDUCTOR --fresh --now`.
- That request is the normal end of any Conductor window. The request file wakes `rm-restart-now.path`.
- The Dispatcher restarts the window at once (`goodbye_quiet_s` 0), as a fresh Remote Control `CONDUCTOR`.
- Only a live helper, the bridge, PAUSE or text that the user has not sent holds the restart. PAUSE is the Dispatcher's stop-everything file (`state/PAUSE`).
- A request that printed DEFERRED (live helpers) drains: it waits for the live helpers to end.
- **A full handoff is written only when a keyboard sitting ends.**
- When a handoff is written, the last message of the window says `HANDOFF READY`. `HANDOFF READY` is the whole line, or it starts a line and only a stamp follows it.
- The Stop hook `.claude/hooks/handoff_restart.py` then runs `handoff.py --check` and `seat_restart.py request --ticket HANDOFF --fresh --now`. The kill then follows the turn end by seconds, not by the Dispatcher's 120 s timer. The hook does not read the user's presence.
- Live helpers still hold the kill. The end of the last live helper re-kicks the kill.
- The Conductor restart is the shared one in `src/RimMandrake/rimflow/seat_restart.py` (`seat_restart.seats.BENCH`, kind `conductor`).
- For the Dispatcher rules of the headless run, read `src/RimMandrake/rimflow/roles/conductor_cards/scheduled_check.md`. The details that it lacks:
- The Dispatcher can refuse to start a quick run, or stop one that has gone on too long. It journals what it refused or stopped.
- In a scheduled or Dispatcher-launched run, the helper allocator may grant the agent fewer helpers than it asks for.
- In a scheduled run, when a helper launch is refused, tell the user once, in one line, and keep working.

## Goodbye: what the user said, the drain and the checkpoint

- No sent input cancels or delays the goodbye, the user's or any machine's. Text that the user has not sent delays it. The kill does not wait for a reply in progress to finish. What the user sends after the goodbye lands in the Conductor log and the wake.
- Live helpers never refuse a goodbye. After the goodbye, the window takes no ticket and spawns nothing.
- When the last helper is done, end the turn.
- **Checkpoint, so a drain never freezes the user.** A helper cannot outlive this window. A drain with long helpers has four steps, in this order.
- First, run `seat_restart.py checkpoint --seat CONDUCTOR`. The command lists the agentId and the item of each live helper. It also records a 10-min deadline.
- Then use SendMessage to send each helper (`to` = the agentId) this order: "Checkpoint now: write your state, evidence paths and one imperative NEXT as a note on your item, commit and publish what is done, then stop."
- Then run `seat_restart.py checkpoint --seat CONDUCTOR --wait`. Repeat this command until it prints DONE or LOST. At the deadline, a helper that is still alive is LOST. Its item gets a note, the kill stops waiting on it, and the wake lists it.
- Then run `seat_restart.py request --seat CONDUCTOR --ticket GOODBYE --reason goodbye --fresh --now --note "<3-5 lines>"`. The command publishes the window's ledger shard (`infrastructure/state/ledger/events/BENCH.jsonl`).
- Send work expected to run over ~20 min to a detached helper, launched as `src/RimMandrake/rimflow/roles/conductor_cards/brief.md` says. That launch runs the work in its own unit (pool clone, bounded time and spend). The detached run survives the restart of this window. It ends with a note on the item and a line in the Conductor log.
- `detached_helper.py status` lists detached runs.
- The restart request binds the time of the user's goodbye, a transcript byte cursor and the path of the transcript. The Dispatcher reads everything after the cursor in full and ignores timestamps. The Dispatcher reads again right before the kill.
- A fresh window runs `seat_restart.py wake --seat CONDUCTOR --gen <restart id>` first. A window opened without a token runs the same command with no `--gen`.
- The wake command lists, whole, everything that the user sent the old window after the goodbye. It lists that text again until a window has answered.
- When the request prints REFUSED, read the blocker and the smallest fix that the refusal names. The request names these causes: a shard that it could not publish, or a shard that git cannot read, with no helper alive; or a new message from the user after the goodbye. For a new message, answer that message. For what to do next, read `src/RimMandrake/rimflow/roles/conductor_cards/restart.md` §His goodbye.
- Enforced by: `src/RimMandrake/rimflow/seat_restart.py` (the request and the wake). Enforcement of the other steps: none, no program reads them.

## Held or refused: the shard publishes itself, and the hold is seen

- The window does not publish its own ledger shard before the kill. In `seat_restart.py`, three steps publish the seat's own shard and then proceed: the request, the drain of the Stop hook, and the Dispatcher's re-check right before the kill.
- Each of the three steps uses `publish_owed_shard`: commit by explicit path, `./publish`, re-check, up to three rounds. This also publishes a peer's append made in between.
- The shard publish publishes only the shard. A local commit of anything else refuses before `./publish` runs.
- A shard line that origin already holds under another commit hash reads as published.
- If the shard publish fails, the hold names the files that block the publish and the smallest fix. The kill tries again after 5 min.
- The first hold of a restart writes one RAISE FIRST line to the Conductor log (`restart:<SEAT>:held_first`). The line names every hold with its fix.
- A HANDOFF READY or goodbye still held 10 min after its request (`held_tell_s` 600) raises one alarm. Any other restart still held at `hold_alarm_s` raises the alarm. The alarm has the fixed id `restart:<SEAT>:held`. The alarm goes into the Conductor log, once per restart.
- **The window hears it.** While a window's restart is refused (`restart/<SEAT>.refused.json`) or held, every prompt that the user sends that window carries the reason (`conductor_goodbye.py`, `seat_restart.restart_notice`).
- When a prompt carries that reason, fix what the reason names, or tell the user in one line why the window stays open.
- These hold the restart: a live helper, the bridge lock, the driver lock, PAUSE, the user's reset switch, and text that the user has not sent.
- Background commands of this window hold every restart but a goodbye (`seat_restart.conductor_holds`).
- A dirty file that is not a ledger file holds the restart only when it stops the shard's publish.
- The selftest for held and refused restarts is `selftest_seat_restart_held.py`.
- **Authority:** `CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest, and §The Conductor speaks with the user's authority. Record an act done on a Conductor instruction with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. Put the Conductor's text in `--why`.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
