# Waste and rot: `src/RimMandrake/rimflow/tweak.py`

Queue position 13, read whole: all 1,605 lines; origin/main `bb011becf9a9f38ec9a731b3d4d2c582776ee8bc`, source commit
`c31c42905c2c1ef8399b98e42f584fde48b103dd`, SHA-256
`c5d47aff929907938fa86700bedda64d9614cb77c431b49cc67812a442669342`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:20:17 PST: hook silent, origin fetched, source matches origin/main. Current records show two Dec2clean
reads followed by BENCH flag204; no newer whole/clean evidence in review or standard-scan records. Flag retained.
Only this ticket service, a same-job boundary-check scope and refresh timer ran. Parent owned scene.py and
maturation_nonmod.py; same-job fresh reader owned earlier walk-stage tests. No other ticket worker held tweak.py.
No ledger, queue, review status or flags changed.

## Conditional repetition, significance not established

`judge_certificate.certify` loops through bars and their deciders. For each stale/missing table stamp,
`effective_stamp` calls `tweak.certificate_stamp`, which reparses all mod receipt files through `receipts` before
finding the newest matching proof. The same unchanged receipt store is parsed once per eligible decider (and a
repeated decider can appear under several bars). This is reachable from recurring certificates, not just manual
Tweak publication. Local reuse in tweak.py alone needs a freshness/invalidation contract: it cannot retain old
receipts across independent calls after a Tweak lands. A future measured repair would use a scoped shared-reader snapshot; no shared-reader change is built here.

Read-only counter probe uses the four real Pyrelands receipts (3,663bytes) and its24real offline-deciderIDs/specs,
with an explicitly synthetic changed-build marker to exercise the ordinary stale-stamp branch. Calling the real
`certificate_stamp` for each made96receipt JSON reads,87,912bytes, and returned24None values. One call-scoped receipt
snapshot needs4reads/3,663bytes for those same queries. This is a fixed input count, not a real current certificate
run: current stale-decider count, live tick rate, elapsed time and daily bytes are COULD NOT LOOK without a safe
production certificate observation. A real certificate was not run because it can recover planted faults.

```json
{"id":"tweak-receipts-per-stale-decider","class":"polish","reason":null,"page_entry":"judge_certificate.certify bar/decider loop via effective_stamp when the table stamp needs Tweak renewal","why":"tweak.py:716 certificate_stamp reparses the unchanged receipt store for each query; real Pyrelands4receipts/24IDs with a synthetic changed-build marker produced96reads/87912bytes and24None answers, while a scoped4read snapshot serves the same queries; preserve next-call freshness and measure actual stale-count before a daily-cost claim","fix":null}
```

## Other paths and retained contracts

The Tweak landing does not launch an inline blind read, as current `tweak_starts_no_blind_read` and the standing
ruling require. Nine old reader/repair helpers total153function lines, but current boundary entries explicitly
promise their API behavior and route selftests call them. Their retirement is not proved by the CLI's lack of
calls; no dead-code deletion is made. Historical receipt readers remain used by certificates, page/walk projections
and fresh_reader/maturation's reviewed-commit test. Those accepted old receipts cannot simply be deleted.

Candidate replanning before proof and after proof observes different remote tips; those repeats preserve drift
and measured-input contracts. Compatible compiled groups already batch their commands. Offline proof inputs are
materialized once per proof phase; cleanup removes private input trees and frees failed proof clones with a saved
diff, so no abandoned-clone growth finding follows from this source alone. The whole Tweak boundary, current
standing no-inline ruling, external caller search and relevant certificate caller were read.

Source unchanged; no broad test run for this historical read. The counter probe wrote nothing. It declares no
clean-code verdict and clears no flag. Existing `judge_certificate._scoped` memoization was checked: it reuses builds, blobs and red-proof inputs, but
does not cache `effective_stamp` or Tweak receipt loads. The conditional87KB corpus does not by itself establish
material impact. No significant Problem is established; the repetition is retained as polish with fix:null.
