# BOUNDARY: one SteveDesktop ticket per lane cause

Code: `src/RimMandrake/Utils/testq/lane_ticket.py`, `src/RimMandrake/Utils/testq/steward.py`; the offer is read by `src/RimMandrake/rimflow/list_dispatch.py`.

## ACCEPTS

- A lane state and a reason reported by the lane, incident times in epoch seconds, and a ledger of tickets and claims.
- The steward and heartbeat watcher write the incident clock for Operations. Ingest reads finished jobs from the test queue.

## DOES NOT SURVIVE

- A restore that loses both queue and ledger loses their history. An unreadable incident time is unmeasured.

## LIFE CYCLES

- The steward waits for the existing recovery proof, or a fresh heartbeat for the watcher. A different fault starts its own incident while carrying the unowned escalation time of a continuous outage.
- A seat keeps work it holds. The steward lifts only its own cause wait. Terminal items keep their ledger keys and remain terminal.
- Operations reads time from the current incident's first rung, including when a due rung could not file. Old incident records use the ledger reading.
- Ingest notes sub-threshold self-healing sightings on the filler host. Those sightings still carry no verdict for the affected chain.

## LIMITS

- Three distinct jobs in the 24 hours through the current finish. The ticket counted 31 repair items in 21 days, including one-off faults the lane now heals.
- The steward's existing 10, 30 and 120 minute ladder and Operations' 30 minute target guard an unowned stall like the recorded 166-minute brake.
- `FILL_PASS_GRACE_S` (3000 s) is two ticks: the filler's next pass must come in that time. It guards a filler that stops passing; the longest tick is 1386 s.

## PROMISES

- **cause-identity.** A changed state or cause gets a different ticket, even during a continuous outage.
- **one-lane-cause-seen-twice-gets-one-cause-id-and-a-work-run.** A cause is the words of the lane's reason, not its
  parameters. `cause_key` drops job ids, commit hashes (7 or more hex digits with a digit and a letter), ISO times,
  numbers, and capitalised names (a mod, a machine). A pick reason names its chains, so the steward keys a pick by a
  fixed cause text (`cause_of`), the same for a pick that the filler did not queue and for one that it did not see in
  time. So two incidents of one cause at other commits, mods or chains note the same ticket, and its two ended incidents
  offer a Work run. The ticket's title names the cause's reason, also when it is spawned while a job RUNs again.
- **one-ssh-outage-is-one-cause-and-ends-when-ssh-answers.** UNREACHABLE is keyed by the fixed text `SSH_CAUSE`; the ssh
  error of each probe stays in the reason and the title. An UNREACHABLE incident also ends with no DONE job, when two
  things hold (`ssh_answered`). A probe later than the incident's start was answered. The lane reads a settled state
  that is not RUNNING. No ssh reading, or one older than the outage, ends nothing. Evidence: one hang of 2026-12-22 gave
  three keys and two tickets. The 8-minute reboot of 2026-12-07 opened a ticket 38 hours after ssh was back.
- **the-watcher-ages-steward-json-from-its-write.** `steward.json` carries `written`, the end of the pass that wrote it
  (the pass's `epoch` is its start, and a pass takes minutes). The watcher ages the record from `written`, and from
  `epoch` only when a record has no `written`.
- **the-steward-outwaits-a-watcher-pass.** The steward's pass and the watcher's pass share one lock. A skipped steward
  pass writes no heartbeat, so the steward's pass waits for the lock up to `STEWARD_LOCK_WAIT_S`, longer than the
  watcher unit's `TimeoutStartSec`; the watcher still skips after `LOCK_WAIT_S` and looks again at its next beat.
- **a-reboot-is-no-stopped-steward.** No tick can write while the machine is off, so the watcher counts the age of
  `steward.json` from the later of its last write and the boot. The first tick after a boot is thus excused like any
  running tick, and a tick that dies each time is not. An incident that was open before the boot is held: it ends only on
  a real write. Evidence: the alarms of 2026-12-16T07:48:59Z (442 s) and 2026-12-26T02:56:37Z came 3 min after a boot.
- **an-unreadable-steward-json-has-no-made-up-age.** `schema.dump` syncs the bytes before the rename, so a crash leaves the
  old record or the new one. When `steward.json` still cannot be read, the watcher uses `last_write`, the last write that
  it read. With none on record the reason says that the last write is unknown. The lane's first day is never the write
  time (on 2026-12-26 it read as 60 days and fired three rungs at once).
- **incident-lifecycle.** Recovery ends the incident and leaves its cause ticket on a named wait. A return lifts the wait and notes the same ticket when the unowned clock reaches 10 minutes (`L1_S`).
- **pick-the-filler-has-not-seen.** A pick that the filler's last pass did not see (its `fill_seen.json` record names another verdict) is not a fault until `FILL_PASS_GRACE_S` passes with no newer filler pass. A pick that the filler chose and did not queue, or one with no filler record, is a fault at once.
- **pick-of-a-mod-the-filler-did-not-walk-this-tick.** A filler record older than the last steward pass (`steward.json`
  `written`) was not written by this tick's fill loop (its mod list was read before a hold was lifted mid-tick). A pick of
  that mod is not a fault until `FILL_PASS_GRACE_S` after the pass that first saw it unwalked; that clock rides on
  `steward.json` `unwalked`, so a filler that leaves its loop for good is still a fault. A pick record that the filler
  wrote since the last steward pass stays a fault at once.
- **a-lane-cause-ticket-seen-in-two-incidents-gets-one-work-run.** `incidents(events)` reads a cause ticket's own ledger
  events: a steward block (`WAIT`) is one ended incident, with the alarm text and the recovery note before it, and an
  `unblock` is a live one. `offer(inc, run_times)` returns `offer` for two ended incidents, no live one and no Work run
  after the latest end; `blocked` for fewer than two ended; `live` while an incident is live; `spent` after that one run
  (the next ended incident offers one more); `could_not_look` for an event time that cannot be read, never zero incidents.
  A spawn begins a live incident, so the events of a ticket's copies can be read as one record.
  Tested in `selftest_list_dispatch.py` (the ticket lane acts on it). The steward still blocks the ticket at each recovery.

The two reboot promises are tested in `selftest_testq_steward_watch_long_tick.py`.
`selftest_testq_steward.py` exercises pure key identity and incident timing. The Operations clock and ingest threshold are exercised in `selftest_ops_watch.py` and `selftest_ingest.py`.
