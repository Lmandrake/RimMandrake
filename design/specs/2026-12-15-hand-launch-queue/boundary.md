# Hand launch queue: a hand launch refused for machine load or full slots waits, and the dispatcher starts it

Version 0.5.0.

Code: `src/RimMandrake/rimflow/hand_queue.py` (the queue and its drain), `src/RimMandrake/rimflow/detached_helper.py`
(`caller_faults`, `capacity_queue`, `forget_queued`, `open_direct`, `main`'s three refusals for room), `src/RimMandrake/rimflow/list_dispatch.py`
(`drain_hand_queue`, called by `main` before an applied tick). Tests: `src/RimMandrake/rimflow/selftest_hand_queue.py`.
Line: `RIMMANDRAKE_ROUTER_DISPATCHER_FORM_ERROR_A_HAND_LAUNCH`.

Why: on 2026-12-15 `detached_helper.py launch` refused four of the Conductor's hand launches (7:14, 7:33 and 8:28 AM
and one more) with "wait for a Claude host with room: SteveDesktop: no free Claude slots; Archmagi: 1.27 per CPU (load
17.73, 14 CPUs) is at or over the machine's line of 17.5 (1.25 per core)". The launcher kept nothing, so the Conductor
had to retry each one by hand. The owner's order is to let the Router/Dispatcher handle machine load.

## The rule

A hand launch (no `--by-program`) — and any already-queued launch replayed by the drain — is refused for room when the wait text of `work_router.py` names, for some machine, a full
Claude slot count or a load line, when this machine's own hand load hold (`machine_line.hand_hold`) holds it, or when
the launcher of its `--host` machine holds it at that machine's load line (that launcher reads the load itself, after the
router placed the launch). Such a
launch is kept in the hand queue (`<dispatcher state>/hand_queue/`, one JSON entry and one brief file each) with its
argv, its brief as given and the principal's environment (`RM_ROLE_UNIT`, `RIMFLOW_SEAT`, `AGENT_SEAT`), and the launch exits 3 with a `QUEUED:` line that names the entry. Nothing is written to the
ledger: a direct line opens only when its launch starts. The one exception is a launch that its host then holds: its line
is open by then, so the entry keeps the line (`line`), and each later try starts on that line and opens none.

Before the check for room, a hand launch reads the faults that its caller can repair (`caller_faults`): the item is not
in the ledger of this clone or on origin/main, there is no spend cap, a `--resume` names another host, or the brief has
prose faults. The launch prints them all and exits 2 (5 when only the prose is at fault); nothing is queued. A direct
line's prose faults print as notes. Before a launch is queued, the item's filing is put on origin/main (`origin_gate`),
because the drain runs in another clone (`~/rm/dispatch`). A launch that the drain runs starts with its brief as written,
and its prose faults print as a note after the start.

While a launch waits, `upkeep.py` (the metronome's `chores` phase) starts the drain at most each 2 minutes, in a unit of its
own (rm-hand-launch.service; page `design/specs/2026-12-27-stop-idle-machinery/boundary.md`). The drain runs each entry's
launch again, oldest first. A start (exit 0) takes the entry out and writes one `QUEUED LAUNCH STARTED` line in the
Conductor log. A launch that still waits for room (exit 3) stays, and no later entry is tried in that drain: first
come, first served. An entry that `--host` pins to one machine holds only the later entries pinned to that machine.
Any other refusal (an account line, a pause, a hold, a closed item) takes the entry out with one
`NEEDS CONDUCTOR (hand_queue): QUEUED LAUNCH DROPPED` line that names the refusal, since room does not end it. The Stop
hook of the Conductor window (`.claude/hooks/run_end_wake.py`) reads the Conductor log every 3 s and wakes the window on
a `NEEDS CONDUCTOR` line. A drop by hand is the Conductor's own act: its line has no such head and wakes nobody. A replay that raises or hangs keeps
the entry and stops the drain; the next drain tries again.

While the store setting `detached.claude_at_once` (`{n, until}`) stands, a launch that would be one more than `n` live
detached runs, on this machine and its hosts together, waits in the same queue (`claude_slots_hold`), before its direct
line opens. A program's launch waits there too, because `tip_check` asks for its one fix run a single time. A
continuation that the finish step starts itself is the same job going on, and is not held. Past `until` there is no
limit. Read or change it: `./pipe settings detached.claude_at_once`, `./pipe set`.

A refusal that room does not end (an account at its line, a pause, a judge that may not reuse a maker's session, a hold) is not queued and reads
as before. A fresh program's launch is queued only at the limit of Claude runs; at any other wait its program retries it. Once queued, a drain replay of that launch still waits (exit 3) on a load or slot refusal rather than dropping, since its program already exited on exit 3 and will not retry it. On a machine where the drain's timer is not
active (`systemctl --user is-active rm-metronome.timer`), nothing is queued and the refusal says so.

Offline simulation: yes. The test runs the real `detached_helper.main` with the router, the load reader, the ledger
reader and `launch()` stood in, and the real drain with its runner calling that main in the same process.

## ACCEPTS

- `hand_queue.DRAINER_CHECK`: a test's stand-in for `drainer_running` (-> (bool, why)).
- `RM_HAND_QUEUE_DIR`: the queue's folder (a test); default `<RM_DISPATCHER_STATE>/hand_queue`.
- `hand_queue.drain(runner=...)`: the runner of each replayed launch.

## DOES NOT SURVIVE (not handled)

- **a-later-launch-takes-a-slot-that-frees-in-the-same-drain.** A pinned entry waits, and a slot of its machine frees
  seconds later in the same drain: a later entry for any machine can take that slot. The pinned entry is first again on
  the next drain.
- **a-launch-started-on-another-machine.** A hand launch on SteveDesktop that starts there does not take an Archmagi
  queue entry out; the drain meets ONE LIVE RUN PER ITEM and drops the entry with its line.
- **two-launches-in-the-same-minute.** A run counts from its record, which is written when its clone stands. Two launches
  that start together can both read the last free slot, and one run more than the limit is then live.
- **the-upkeeps-two-minutes.** The drain runs at the upkeep's cadence, not the moment the load falls.

## PROMISES (each one is owed a test of the same name)

- **a-capacity-refused-hand-launch-is-queued.** A router wait that names full slots or a load line queues the launch
  (exit 3), starts nothing, keeps the brief whole in its own file, and names the entry in its output.
- **the-load-hold-is-queued.** This machine's own load hold queues the launch the same way.
- **a-launch-over-the-limit-of-claude-runs-waits-in-the-queue.** At `n` live runs a hand launch, a program's launch and a
  `--host` launch exit 3 and are queued, and the text names the live runs, the setting and its end; the drain starts it
  when a run ends. Danger: OPS DECISION OP-20270101T1505Z, the Claude accounts run out before their first refill.
- **a-continuation-is-not-held-at-the-limit-of-claude-runs.** A continuation that the finish step starts itself
  (`left_open_continue.py`, calling `detached_helper.launch`) starts even when `n` live runs stand, never held or
  queued by `detached.claude_at_once`.
- **under-the-limit-or-past-its-end-a-launch-starts.** So it does with no row in the store.
- **a-limit-that-cannot-be-read-is-said-and-the-launch-goes-on.** A broken reader never holds the work, and neither
  does a store with no row for the setting, which is read as one that cannot be read and never as a silent default.
- **the-live-claude-runs-are-counted-from-the-run-records.** Runs here and on a host count; an ended or dead one does not.
- **other-refusals-are-not-queued.** An account line, a pause and a judge that may not reuse a maker's session stay refusals (exit 2), queued nowhere.
- **a-programs-launch-is-not-queued.** A fresh `--by-program` launch keeps its refusal, except at the limit of Claude runs; once queued, a drain replay that meets a load or slot wait stays queued (exit 3) instead of dropping.
- **no-drainer-no-queue.** Where no drain runs, the refusal stands and says why.
- **a-queued-launch-starts-when-the-load-drops.** While the router still waits, a drain leaves the entry and starts
  nothing; once it routes, the drain starts the launch with its queued brief and model, takes the entry out and
  writes one Conductor log line; a second drain starts nothing more. The replay runs with the launcher's principal
  environment, never the tick's own `RM_ROLE_UNIT`, so the Conductor's launch stays the Conductor's.
- **a-hosts-own-load-hold-keeps-the-queued-launch.** A replay that the host's launcher holds at the host's load line stays
  queued, and the later start uses the direct line (or the marked ticket) of the first try, with one ledger write in all.
  Danger: at 2026-12-26T02:40:51Z the drain read Guardian's hold as a refusal that room does not end and dropped the launch.
- **a-hand-launch-held-by-its-host-is-queued.** The same hold on the first try by hand queues the launch with its open
  line; a start of the same job by hand uses that line. A host's refusal of another kind is not queued.
- **a-line-closed-while-its-launch-waits-is-not-started.** When the entry's line is closed meanwhile, the drain starts
  nothing and drops the entry with that cause; a new order of the same job opens a new line.
- **the-drop-line-names-the-refusal.** The `QUEUED LAUNCH DROPPED` line holds the refusal, not the launch's first lines.
- **first-come-first-served.** While the oldest entry waits, no later one is tried; with room they start oldest first.
- **a-wait-for-one-machine-holds-only-its-own-line.** An entry pinned to a machine by `--host` that waits for room holds
  the later entries pinned to the same machine, and no other. An entry with no `--host` that waits holds each later
  entry. Danger: on 2026-12-24 one launch pinned to a full Guardian held two launches that Archmagi could take.
- **a-refusal-of-another-kind-drops-the-entry-with-a-line.** A replay refused for a reason that room does not end takes
  the entry out with one Conductor log line each.
- **one-entry-per-item.** A second launch of a queued item replaces its entry and keeps its place; a launch of the
  item that starts another way takes its entry out.
- **a-relaunch-from-the-queue-adds-no-entry.** A launch the drain runs that still waits exits 3 and writes no entry.
- **capacity-reading.** Load and slot waits read as room; account, pause and other refusals do not.
- **a-fault-the-caller-can-repair-is-named-before-the-wait-for-room.** A fault that `caller_faults` reads is named at
  once, all faults in one answer, with the router not asked and nothing queued. An item on origin/main that this clone
  lacks is no fault. Danger: on 2026-12-26 at 03:12Z, 03:22Z and 04:22Z the drain dropped three launches for such a fault
  after the user had been told that the work was waiting.
- **a-queued-items-filing-is-on-origin.** A filed item, or a filed ticket taken as a direct line, is put on origin/main
  before its launch is queued; when that fails, the launch is refused with the cause and is not queued. Danger: the drop of
  03:12Z read "is not a ledger item" for an item that stood only in the Conductor's clone.
- **a-queued-launch-starts-with-its-brief-as-written.** A replay never returns the brief for its prose.
- **a-drop-wakes-the-conductor-window.** The window's own waiter (`run_end_wake.wait`) wakes on the line that the drain
  writes for a drop, with the refusal in the text. A drop by hand wakes nobody.
