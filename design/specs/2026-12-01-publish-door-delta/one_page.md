# Publish checks after a change

`./publish` uses the changed paths to select the whole-tree checks. A check runs for a changed input, its own file
or a changed import. An unreadable relation keeps that check in scope. A wide publish holds a wide slot. A publish
with no pipeline test uses the independent check tree and still shares the machine's per-check load limit.

A selected whole-tree check that is already red on origin gets a fresh reading on the candidate and its base. An
unchanged red on an input outside the change warns and reaches the publish incident. A new red or a change to the
reported cause still refuses.

## Recorded jobs

The [door examination](../2026-12-01-tweak-process/publish_door.md#e1-door-selection-and-real-cost-on-three-past-tweak-sized-commits)
counted 78 jobs with 32 whole-tree checks each, or 2,496 checks. The old wall time was 23.3 to 467.4 seconds, with a
38.4 second median. Sixteen jobs waited for a wide slot. Their median wait was 424 seconds and their longest was
1,268 seconds.

I recovered 76 job records with 32 whole-tree checks and zero pipeline tests in the examination window. The original
report lists aggregates without job IDs. The recovered logs include retries that reached checks and then reported the
commit already on origin. I used the candidate diff in each record, with both names of moves. The 76 recoverable
jobs selected 2,432 checks before and 493 on replay, with a median of 6 per job and a range of 0 to 26. Their original
check time was 23.3 to 467.4 seconds, with a 37.4 second median. The selection replay took 13.5 seconds in total and
ran no check processes. Two original job records are unaccounted for.

An offline replay of the art publish `d09d26dbe801` ran the stand-in check, the drawn-art
check and the reference check that reads the tracked tree. They passed in 12.7 seconds. Reusing the checkout
took 0.4 seconds. The independent lane took no wide slot. The old route for this shape ran 32 checks.

## Refusal replay

All eight true catches select their original check. The refusal transcripts preserve the changed inputs that decided
each case. Some refused commit objects were discarded, so the replay uses those recorded paths in
[refusal_paths.json](refusal_paths.json). The two Alpha Biomes entries were out-of-memory failures. The 11-28 02:04
multi-check refusal followed a code-review landing and printed no result for either mod check in the report.

## Pipeline read records

On a snapshot of the current read store, replaying the two old edits against the examination revision
`acd4f956fc` gave 302 initial candidates each. There were 35 stale Python record fallbacks and 54 opaque-child
fallbacks for each edit. On the edits' own parents there were 239 stale and 5 opaque-child records for
`fda267117206` and 238 stale and 5 opaque-child records for `3452e84d4def`. Read record retention accounts for
some of the difference between old parents and the examination revision.

The Python hook now separates a directory open, directory listing and a Git subtree read. Older records that cannot
tell a directory open from a Git subtree read keep their check in scope until it runs again. Of the 33 directory-only
matches on each sample edit, the new rule could leave out three on the publish edit and two on the incident edit
using the old records. The rest were ambiguous and need a fresh record.

The stale-record sample had 280 readable differing Python blobs across the fallback records and 71 missing
comparisons. None of the readable pairs had the same syntax tree with source positions. A record of a green run on
the exact base, or a trace proving that the changed code could not change the reads, would decide these cases.

The opaque-child sample includes 11 Git clones and 11 systemd commands on the examination revision. The stored
reason names the command class and omits the recorded argv. An observed child read set, tied to its argv, working
directory and the candidate tree, would decide whether each can be narrowed. Unproved fallbacks keep running.
