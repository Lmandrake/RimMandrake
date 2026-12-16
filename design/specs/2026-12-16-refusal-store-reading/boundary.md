# BOUNDARY: refusal record appends share one line count

Code: `src/RimMandrake/rimflow/refusal_contract.py` (`submit`, `_store`). Tests:
`src/RimMandrake/rimflow/selftest_refusal_store_reads.py`.

`submit` appends one full record for each fresh refusal while holding the existing exclusive store lock. Previously,
each append recounted every line to produce its pointer. A synthetic four-clause submission with four recorded seed
rows made four whole record-file reads. The live file measured 15,113,250 bytes on 2026-12-16; a recorded four-refusal
Cold Storage verdict shows that this branch is reached. Reuse the count within one locked submission; a later one
observes the file again.

Offline simulation: yes. Temporary stores isolate all writes; four recorded refusal rows test whole-record spelling.
The synthetic verdict uses an unproven fixture family, so it runs no calibration or model and creates no alarm.

## ACCEPTS

A normal `submit` transaction with its existing exclusive lock and a record file written by this module.
Standalone `_store` callers retain a fresh count when no preceding line number is supplied.

## DOES NOT SURVIVE

External writers that append to the same file without taking the store lock are outside this reuse contract.

## PROMISES

- **one-submission-counts-the-record-store-once.** A submission appending several fresh refusal records counts the
  existing file at most once. Every pointer names the matching whole record; the next submission starts from the
  actual current length rather than retaining an earlier count.
- **recorded-rows-keep-bytes-and-pointers.** The four recorded Cold Storage rows retain their exact serialized bytes
  and sequential line pointers when appended with the preceding pointer's count.

Enforced by: `src/RimMandrake/rimflow/selftest_refusal_store_reads.py`.
