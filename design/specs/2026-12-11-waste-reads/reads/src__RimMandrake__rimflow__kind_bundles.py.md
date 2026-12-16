# Whole waste read: kind_bundles.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 168.
Read all 122 lines (4,870 bytes) at origin/main `e1885e67f3daea457ca8a40d11ffa2d3ed2d0eda` on
2026-12-16 at about 09:18 PST, on the Work Desktop (macOS). Source SHA256:
`2dc436749255048817396b7f8df5b2f07b1ba04d04b0f1325ea6aaff3f0914a5`. Newest source commit:
`a07af9f77ad46f38690bf0d266ea0dee80775eff`.

## Before the read

No `reads/` report and no clean record dated after 2026-12-11 covered this file. The queue's older
read is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1312` (2026-12-03). The file is not flagged.

## Recurring callers

- Static timer chain (from queue.json): `rm-clone-return.timer` → `rm-clone-return.service` →
  `detached_helper.py` → `list_dispatch.py` → `kind_bundles.py`. The timer runs on SteveDesktop; whether it is
  enabled was not measured here (macOS, no systemd).
- `list_dispatch.py`: `ledger_stamp` per shape/OWNER ledger event (line 3952–3955); `kind_facts` → `ticket`
  once per open item per gather (line 4676); `launch_kinds` → `pack`, `threshold`, `system`, `LIMITS` once per tick.
- `bundle_replay.py` (offline replay), `work_bundle.py` (`run_kind` on run systems).

## Measured findings

All five categories were read. Nothing met the bar for a significant finding, so nothing was fixed.

- **Wasteful work, none significant.** On the live ledger (13,487 items folded by `list_effect._world()`,
  51 of them classed as art or Tweak work), `kind_facts` over every item took 6.93 ms in total. `pack` over
  1,000 synthetic ready tickets with the shipped settings (`N_INSTALL` 5, `N_MECH` 3, `heavy` 1, `hold_hours` 0,
  `N_T2` 5, `N_T3` 3) took 0.290 ms a call (mean of 100). Both run once per dispatch tick. `pack` calls
  `threshold` once for each chunk rather than once for each class. The cost is a few dict lookups. Polish only.
- **Growth with no bound, none.** The module keeps no state between calls. `pack` holds its input and
  output for one call only.
- **Dead code, none.** Callers use every public name: `install_route`, `ledger_stamp`, `art_class` (through
  `ticket`), `ticket`, `threshold`, `pack`, `system`, `run_kind`, `LIMITS`, and `MOVES`/`PICTURE_WORK`/`INSTALL`
  inside the module.
- **Two deciders of one fact, none found.** The class is decided only in `art_class`/`ticket`. The Tweak/art
  home test is imported from `list_home`, not repeated. `list_dispatch.kind_facts` drops install routes
  through `install_route`, which is the same decider.
- **A requirement that is gone, none found.** The legacy-event fallback in `ledger_stamp` (no `tsn`) still
  has a reader: older ledger events have no nanosecond stamp.

Polish (listed, not fixed): `art_class` imports `list_shape` and `model` inside the function. After the
first call each import is a dict lookup, which is not measurable at 51 classed items a tick.

## Tests

`python3 src/RimMandrake/rimflow/selftest_kind_bundles.py`: 8 PASS, 0 FAIL, rc 0. Unchanged, because no code changed.

## NOT READ

- Whether `rm-clone-return.timer` is enabled, and how often it fires on SteveDesktop: COULD NOT LOOK (macOS
  workstation, no systemd). The costs per tick above do not depend on how often the timer fires.
- The live `pack` input size (the real number of ready tickets in a tick) was not measured. Instead, 1,000
  synthetic tickets were used, which is more than the 51 classed items in the ledger today.
- `selftest_kind_bundles.py` is a separate queue entry (position 300) and was not read for waste here.
