# Archmagi 9p trial boundary

`python3 design/specs/2026-12-02-windows-drive-read-retries/check_archmagi.py`
checks the two comparisons in `archmagi.md`. It accepts the committed evidence
record and can read a separate report for an offline test.

## Promises

- **Smaller msize.** One interleaved window records raw read attempts and ENOMEM
  on each D: mount, the effective 9p mount settings and the shared kernel count.
- **Timed manual compaction.** Equal before and after windows record the same
  read workload, effective msize and background compaction setting. Both windows
  have raw ENOMEM and kernel counts. The record gives the start and end of the
  one-shot compaction and preserves both buddyinfo readings.
- **Recurrence.** Each trial cites a live order-4 allocation report whose stack
  names `p9_fcall_init`. Zero baseline failures yield an inconclusive comparison.

The host trial uses the approved one-shot helper on Archmagi during a recurrence.
An unreadable journal, unsuccessful helper command, or unexpected effective mount
setting leaves the affected comparison unmeasured. The offline check tests the
record and cannot reproduce host memory fragmentation or certify the log's origin.

## Evidence format

Keep the existing result rows and put the readings in one fenced `json` block
in `archmagi.md` with `host` set to `Archmagi`.

- `msize` includes `start`, `end`, `workload`, `recurrence`, `order4_p9`, and
  `control` and `probe` objects. Each mount object includes `findmnt`,
  `attempts` and `enomem`.
- `compaction` includes `workload`, `recurrence`, `compaction` (with `start`
  and `end`), and `before` and `after` objects. Each phase includes `start`,
  `end`, `findmnt`, `attempts`, `enomem`, `order4_p9`,
  `compaction_proactiveness` and `buddyinfo`.
- Use ISO 8601 times with UTC offsets. Each `recurrence` has `timestamp` and
  `report` from the current boot's kernel journal. `workload` names the shared
  paths, read size and cadence. Copy the output from
  `findmnt -n -o TARGET,SOURCE,FSTYPE,OPTIONS -M <mount>` into `findmnt`.
- `enomem` counts attempts that return errno 12 before any application retry.
  `order4_p9` counts order-4 allocation reports with `p9_fcall_init` in the
  same stack. A shared kernel report carries no mount attribution.
