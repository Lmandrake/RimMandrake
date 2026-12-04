# Would fixed machine roles fix the publish wait? A replay of the real publishes (2026-12-03)

Item `RIMMANDRAKE_REPLAY_PUBLISH_RECORDS_SLOTS_AND_ROUTING`. His question (2026-12-03, about 5:56 PM PST): "What if
Archmagi is the build machine and SteveDesktop is the publish machine. Would that help us? [...] Or are they too
mismatched in some way? Can we simulate this situation to find an answer and optimize the publish pipeline problem
away?"

## The answer

- **His version (Archmagi builds, SteveDesktop only publishes) makes the wait worse, not better.** SteveDesktop is the
  slower machine for checks. Even if it ran nothing but publishes, the replay puts the median wait at about 2 hours
  (118 min), against about 0 min with today's two slots on each machine. ESTIMATE.
- **Yes, the machines are mismatched, and the mismatch goes the other way from how it looks.** SteveDesktop's "18
  cores" are 9 physical cores with hyper-threading (i9-10900K). Archmagi has 14 cores of a newer CPU (Core Ultra 5 245K).
  The same door test takes about twice as long on SteveDesktop, even at each test's fastest readings (median ratio
  2.16 over 161 tests). A one-thread Python loop: 6.1 s on SteveDesktop, 1.7 s on Archmagi, at a similar load. Same
  Python build on both. MEASURED. SteveDesktop has more memory (62 GB against 27 GB in WSL). MEASURED.
- **The reverse role (SteveDesktop builds, Archmagi only publishes) works only if Archmagi carries no other load.** With
  Archmagi quiet, the median wait is 0 min and the 95th percentile 16 min. With each check as slow as Archmagi's checks
  in the record, the median is 93 min. ESTIMATE. A quiet Archmagi would also need its games and the Conductor window
  moved off it, which is not realistic.
- **The second slot on SteveDesktop (on since 8:25 PM PST) takes most of the gain by itself.** Wait hours fall
  from 101 to 22, and the median wait falls to 0. A third or fourth slot adds little (17 and 16 hours), because the
  machine's 9 check slots are already full. ESTIMATE.
- **Best case: both machines keep building, and each wide publish goes to whichever machine has a free slot (2 + 2
  slots).** Wait hours fall to 8.0, against 21.8 for fixed 2 + 2. The 95th percentile falls from 34 to 20 min.
  ESTIMATE. The drop in hours is larger than the replay's error. The 14-minute gain at the 95th percentile is not.
- **When a waiting publish finds its work already on main, it should leave at once.** It is cheap to build. 10 wide
  publishes waited 13.4 hours in total and then landed nothing new (MEASURED). At one slot, an exit when the work is
  on main saves up to 27% of all wait hours (a bound). At 2 + 2 slots it saves almost nothing (8.0 to 7.7 hours).
  ESTIMATE.

Recommendation: keep both machines building. Keep SteveDesktop at 2 slots, and read the trial's check seconds before
3 slots (the replay cannot see a check slowing down beside more checks). Build the free-slot router only if, with 2 + 2
slots, the 95th percentile wait stays over about 30 min for a day. Build the exit when the work is on main now, because
it is cheap.

## The cases (166 wide publishes with a measured wait, 22.2 hours of arrivals; `python3 replay.py all`)

| case | median / 95th pct wait, min | wait hours | finished an hour | last ends at, h | peak checks running (wanted): Archmagi, SteveDesktop |
|---|---:|---:|---:|---:|---|
| MEASURED: the record | 26.6 / 106.6 | 104.3 | | | |
| the past, replayed | 16.9 / 141.5 | 98.3 | 7.17 | 23.2 | 7 (24), 9 (12) |
| SteveDesktop 1 slot | 16.5 / 145.3 | 100.9 | 6.90 | 24.1 | 7 (24), 9 (12) |
| SteveDesktop 2 slots | 0.0 / 34.4 | 21.8 | 7.31 | 22.7 | 7 (24), 9 (18) |
| SteveDesktop 3 slots | 0.0 / 28.0 | 16.9 | 7.31 | 22.7 | 7 (24), 9 (21) |
| SteveDesktop 4 slots | 0.0 / 28.0 | 16.1 | 7.31 | 22.7 | 7 (24), 9 (21) |
| Archmagi builds, SteveDesktop publishes, 2 slots, as loaded | 463 / 796 | 1230 | 4.61 | 36.0 | -, 9 (18) |
| same, SteveDesktop quiet | 117.9 / 273.2 | 362.6 | 6.16 | 27.0 | -, 9 (18) |
| same, quiet, 3 slots | 55.1 / 144.2 | 175.0 | 6.73 | 24.7 | -, 9 (26) |
| SteveDesktop builds, Archmagi publishes, 2 slots, as loaded | 93.0 / 122.7 | 233.3 | 6.91 | 24.0 | 7 (30), - |
| same, Archmagi quiet | 0.0 / 15.7 | 8.8 | 7.38 | 22.5 | 7 (25), - |
| free-slot routing, 1 + 2 slots | 3.7 / 45.4 | 30.3 | 7.35 | 22.6 | 7 (26), 9 (12) |
| free-slot routing, 2 + 2 slots | 0.0 / 20.1 | 8.0 | 7.38 | 22.5 | 7 (27), 9 (18) |
| the past's slots, waiter leaves when its work is on main (bound) | 14.4 / 111.2 | 71.3 | 7.31 | 22.7 | 7 (24), 9 (12) |
| free-slot routing 2 + 2, and the same exit | 0.0 / 20.1 | 7.7 | 7.38 | 22.5 | 7 (27), 9 (18) |

Every row except the first is ESTIMATE. "Peak checks running" is capped by the door's check slots (half the logical
cores: 7 of 14 on Archmagi, 9 of 18 on SteveDesktop); "wanted" is how many checks the holders asked for at once. A
backlog shows as fewer finished an hour and a later end than 22.5 h.

## How far to trust it: the replay against the past

With the past's slot counts, the replay gives SteveDesktop 82.0 wait hours against 85.0 measured (-4%), and Archmagi
14.9 against 19.3 (-23%). Per publish, the median error is 24 min on SteveDesktop and 1 min on Archmagi. The replay
spreads the waits wider than the record (SteveDesktop median 40 against 62 min, 95th percentile 152 against 111). Read
a difference between cases only when it is larger than about 25% of the wait hours. Do not read single publishes or a
gap under about 30 min at the 95th percentile. The test (`selftest_replay.py`) holds the -4% and -23% within 10% and
30%, and goes red when SteveDesktop is wrongly given two slots all day.

## What the record measures, and what the replay derives

- MEASURED: each publish's start, wall time, lane, result, and wait for a wide slot. Each check's own seconds and its
  wait for a check slot. Both machines' records cover 2026-12-02 10:16 PM PST to 2026-12-03 8:58 PM PST (SteveDesktop
  from 11:01 PM). The input is `records.json.gz`, cut from both machines' `publish_door.jsonl`.
- NOT in the record: processor seconds (check seconds are wall time under that moment's load), and the times the slot
  was taken and dropped.
- DERIVED: the hold of a slot is the makespan of the publish's checks, run six at a time in order, plus 0 s for the
  checkout. The time around the hold (42 s on Archmagi, 52 s on SteveDesktop) is MEASURED and holds the checkout. Wall
  time minus wait is not the hold, because the push comes after the slot is dropped.
- Corrections, MEASURED: the record begins with SteveDesktop's queue already full, so its slot is seeded busy until
  the first measured take. The trial run's publishes at 7:25 and 8:01 PM PST already had two slots. 12 publishes
  killed while waiting record a wait of 0 (the door adds the wait only after the take), so their wait is UNMEASURED and
  they are left out (polish line: `design/specs/2026-12-01-publish-door-delta/polish.md`).
- A moved check takes the other machine's median for that test. "Quiet" takes the test's 25th percentile on the
  machine that runs it, and drops the extra check-slot wait of the load veto (ESTIMATE).

## What the replay cannot show

Memory, disk and I/O pressure. A check that runs slower because more checks run beside it: this matters most for 3
or 4 slots on SteveDesktop's 9 physical cores. Arrivals that would come earlier if waits were shorter: arrivals are
fixed as recorded. Publishes killed before their record line was written. The cost of sending a candidate to the other
machine (a fetch of a few commits) and the work to build a cross-machine queue. Only 26 minutes of SteveDesktop's
two-slot running are in the record, so the trial's own readings must confirm the 2-slot rows.
