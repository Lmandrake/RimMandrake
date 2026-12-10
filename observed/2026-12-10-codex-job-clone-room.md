# SteveDesktop Codex clone room, 2026-12-10

Ticket: `RIMMANDRAKE_TRIM_CODEX_JOB_CLONES_FILL_STEVEDESKTOP_DISK`.
Code landed: `1c2d2d10513a1c4d150c6e1bc21c85578a447d37`.
The independent reader also landed `eb172e245e34370a9159042ff4266481b629bdb4`: literal prompt-path
substitution and a test of a live user arriving during preservation.

## Clone ownership and shape

`cx-rimmandrake-build-quiet-test-m-154f8ff4-1796931795` belongs to active unit
`rm-codex-job-9565ed28f4e84452a7dfacf408c99746.service`. The clone was not removed or reshaped.
The creation record in `/home/mandrake/.local/state/rm-objstore/uses.jsonl` records `mode=slim`,
1,878,896,640 worktree bytes and 213,643,264 private Git bytes. The job later ran
`python3 src/RimMandrake/Utils/deploy_custom_mods.py --instance Steve2 --mod Ignition`.
The output states that the deploy planner made the clone full. The planner needs media on disk;
a sparse absence must not suggest pruning deployed textures. `codex_lane.make_clone` already
uses `--slim`, including for whole jobs. The ordinary helper and Codex clones are both about
2 GB on the current revision. No new full-checkout default or disk-floor change was needed.

`cx-visit-read-replay-q7FDZk8F` had no live process or active job assignment. The replay clone
borrowed objects from the already-returned `cx-rimmandrake-lay-walk-stations-313525a9-1796931939`.
The replay clone's HEAD tree was in `store.git`, but remote/tag objects were missing. Recovery
copied remote/tag objects from the canonical bench clone into protected recovery refs in
`store.git`, then changed the idle replay clone's alternate to that store. No live tree changed.
The guarded job return saved the replay's remaining work in
`/home/mandrake/rm/runs/store/orphans/bundles/20261210T220711Z-cx-visit-read-replay-q7FDZk8F`
before removing the 5.8 GiB replay clone. `git bundle verify` passed.

## Tests and changes

Both runners now reach `finish_job` even if temporary hook cleanup raises an error. The return
saves remaining hook files before removal and the cleanup error still propagates. Normal
job-end return already existed: five recent Codex job receipts recorded `status=freed`.
The new exception-path test failed before the change because the fully pushed clone remained.

A second test reproduced loss of a Git borrower's objects when the lender returned. Return now
uses the scratch reaper's borrower map before removal and retains a lender on any borrower
or unreadable map. The live replay's broken object link supplied the concrete harm for this check.
The independent reader repaired a pre-existing substitution fault: a literal `{job}` in a clone path
was expanded again when inserting the job path. The added regression is green.
The normal fully pushed return, unlanded commit/patch recovery, live-use retention, borrowed-directory
retention and both new regression cases pass in `selftest_conductor_jobs.py`. The stop-hold and
stray-return selftests also pass.

## Live observation

At 14:10:56 PST, `df -B1 /home/mandrake/rm` reported 20,486,701,056 bytes available.
The live Codex admission reading returned `why=null`. Five job units were running; the control
store's `ticket_lane.steve_slots` was six. The full-slot acceptance observation remained open
at that reading. The external job folder holds a repeatable `check-live.py` and timestamped readings.

Evidence folder: `/home/mandrake/rm/runs/conductor_jobs/d660f586f18740a68b9985e3b6ddfb88`.

The sealed read completed and `fresh_reader.py holds` passed for all four requested paths.
At 14:17:09 PST the disk reading was 20,028,190,720 available bytes, with four of six lane
units running. The full-slot observation remained open. The ticket has a note with the
repeatable observation command and remains open.
