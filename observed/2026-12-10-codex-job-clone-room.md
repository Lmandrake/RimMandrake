# SteveDesktop Codex clone room, 2026-12-10

Ticket: `RIMMANDRAKE_TRIM_CODEX_JOB_CLONES_FILL_STEVEDESKTOP_DISK`.
Final acceptance: six real jobs with more than 20 GB free, observed on December 10 at 16:54:12 PST.
Code landed: `1c2d2d10513a1c4d150c6e1bc21c85578a447d37`.
The independent reader also landed `eb172e245e34370a9159042ff4266481b629bdb4`: literal prompt-path
substitution and a test of a live user arriving during preservation.

## Clone ownership and shape

`cx-rimmandrake-build-quiet-test-m-154f8ff4-1796931795` belongs to active unit
`rm-codex-job-9565ed28f4e84452a7dfacf408c99746.service`. The clone stayed in place. The continuation below records its later safe return to slim shape.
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

## Continuation on Archmagi, 2026-12-10T15:14:34.776752-08:00

Deployment only needs full media during its command. Commit `4c67736eade8fbf5aaf77f479f6d6fec4edbb2f0` restores a clone that began slim after plan, apply, pull, refusal or exception. Its test failed in ten checks before the change and passes after it; full inputs stay full, pruning sees the source media, and edited/imported/untracked media survive. Eight affected selftests passed. The sealed independent reader also landed `c1be069f140f269aa04d381165ee1ad8a6c34798`, repairing composed gate inventories and full-read hashes; the resulting three-file regression run passes.

The still-running quiet-map clone was bundled through `run_store.Effects.bundle_clone` into `/mnt/d/ClaudeWork/backups/leftovers/2026-12-10/codex-live-clone-ff17dcfcef7243e8b3ea39086ab437cb/store/orphans/bundles/20261210T231118Z-cx-rimmandrake-build-quiet-test-m-154f8ff4-1796931795`. Git's existing sparse shape operation then removed only clean tracked media. SHA-256 checks before and after shaping matched for every pending path; the clone remains in place with the same pending text and captures. This operation changes checkout shape and does not delete the live clone.

The returned-job recovery store had grown to 6,112,283,867 file bytes in 1442 files. Every regular file was copied and checked with SHA-256 before and after archival, including a second reading of the source. The old bundle path remains usable through a directory symlink. The archive is `/mnt/d/ClaudeWork/backups/leftovers/2026-12-10/codex-job-recovery-ff17dcfcef7243e8b3ea39086ab437cb/bundles`; the manifest is beside that folder. Clones and the Git object store remain on the NVMe.

The existing bundle writer emits an empty `carry` marker beside `commits.bundle`, but `orphan_bundles.py` called it an unknown member. Commit `5ab579402cbe75569b8b39476334734393ab12d0` recognizes only an empty regular nonsymlink marker with a bundle; all landed-content checks still run. The new test failed first. Unlanded work, missing bundles, nonempty markers and unknown members stay preserved.

At 2026-12-10T15:13:28.743429-08:00, `df -B1 /home/mandrake/rm` returned 26,943,188,992 available bytes on SteveDesktop. The control store still names 6 lane slots; 3 actual lane units were running. The Codex admission reading returned `why=null`. The full-slot observation remains outstanding; no dummy runs were started to fill the slots.

The continuation evidence and repeatable SSH observation command are in the external job folder `/home/mandrake/rm/runs/conductor_jobs/ff17dcfcef7243e8b3ea39086ab437cb`.

## Continuation at 2026-12-10T15:41:52.743388-08:00

The current source still passes all fourteen cases in `selftest_conductor_jobs.py` and the real sparse-checkout deployment cases in `selftest_deploy_slim_clone.py`. The original red job-end test is preserved in `/home/mandrake/rm/runs/conductor_jobs/ff17dcfcef7243e8b3ea39086ab437cb/prior-evidence/red-tests.log`; this continuation's green readings are `/home/mandrake/rm/runs/conductor_jobs/2db186ab6d6d4309a15a951bfa7f7b37/conductor-jobs-green.log` and `/home/mandrake/rm/runs/conductor_jobs/2db186ab6d6d4309a15a951bfa7f7b37/deploy-slim-green.log`. `git merge-base --is-ancestor` confirms the cleanup, slimming and independent-reader repair commits on `origin/main`; `/home/mandrake/rm/runs/conductor_jobs/2db186ab6d6d4309a15a951bfa7f7b37/publication-ancestry.json` records that check. No code was changed during this continuation.

A fresh SSH ownership read at 2026-12-10T15:42:29.087863-08:00 confirms that the replay clone is absent and the quiet-map clone still belongs to running unit `rm-codex-job-9565ed28f4e84452a7dfacf408c99746.service` (main PID 3678677). The quiet-map clone has sparse checkout enabled and occupies 1,962,905,600 bytes. The ownership record is `/home/mandrake/rm/runs/conductor_jobs/2db186ab6d6d4309a15a951bfa7f7b37/clone-ownership.json`. This continuation removed no clone and changed no live working tree.

At 2026-12-10T15:41:52.743388-08:00, `df -B1 /home/mandrake/rm` returned 27,221,614,592 available bytes on `/dev/sde`. The control store still names six lane slots; four actual lane units were running. The exact acceptance check therefore returned exit 1 for occupancy, while the disk-space condition passed. The raw reading and repeat command are `/home/mandrake/rm/runs/conductor_jobs/2db186ab6d6d4309a15a951bfa7f7b37/live-pool-reading.json` and `python3 /home/mandrake/rm/runs/conductor_jobs/2db186ab6d6d4309a15a951bfa7f7b37/check-live.py`; all samples append to `/home/mandrake/rm/runs/conductor_jobs/2db186ab6d6d4309a15a951bfa7f7b37/live-readings.jsonl`. The ticket remains open for six occupied slots with more than 20 GB free.

## Continuation at 2026-12-10T16:28:18.792564-08:00

The current job reran `selftest_conductor_jobs.py` and `selftest_deploy_slim_clone.py`; both pass. An ancestry check confirms the job-end cleanup fix, literal-path repair, deploy slimming fix, and independent-reader repairs on `origin/main`. The original red readings, current green output, sealed reader result and ancestry checks are collected in `/home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/evidence.json`. No code changed in this continuation.

The finished FlowWorks reader job had retained `cx-rimmandrake-read-flowworks-cha-2779ab11-1796943507` because an obsolete `rm-treecheck-text` tree borrowed its objects. The existing publisher cleanup removed that obsolete tree while holding its lock. The first guarded return retained the clone because the pool maintenance service was repacking it. After that process finished, the second guarded return saved another recovery bundle and removed the ended clone. The return receipts are in `/home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/evidence.json`; no live clone was removed.

The existing `family_clean.py --family transient --apply` removed 3,566 expired files, totaling 621,962,966 file bytes, from the runner trees. The cleaner retained pinned and cited files. A read of all shared-store pack indexes found no wholly redundant pack; no shared-store object or pack was removed.

At 2026-12-10T16:28:18.792564-08:00, the live check counted 7 real running job units against the control store's 6 lane slots and read 15,459,864,576 bytes available. Two active mod-repair clones had full media checkouts. The full-slot condition passed, but the disk-space condition remained red. The repeat command is `python3 /home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/check-live.py`; samples are written to `/home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/live-readings.jsonl`.

The finished-job artifact archive subsequently completed. Three targets from two ended jobs contain 690,136,332 regular-file bytes: a saved evidence directory, its packaged tar, and a test virtual environment. Each archive copy matched SHA-256 hashes of the source; the source was read again before replacement. Original paths now resolve through symlinks. The archive is `/mnt/d/ClaudeWork/backups/leftovers/2026-12-10/codex-finished-artifacts-9d5ad35574d0449ab035cf7ff4fc29a8`; every copied file and hash is recorded in `/home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/archive-manifest.json`. Live clones remain in place.

## Completed live acceptance at 2026-12-10T16:54:12.747392-08:00

Three parked warm spares from finished helper jobs held additional disk room. Before each return, the job checked processes, job assignments, Git operations and the reaper's borrower map. The job atomically renamed each spare out of the reusable pool, then checked the original name for borrowers again. `job_clone_return.return_clone` bundled remaining work and removed each claimed clone. All three commit bundles passed `git bundle verify`. The source, claimed paths, receipts and verification output are in `/home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/evidence.json`. Active clones stayed in place.

The normal router's dry run admitted the already-ready `RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM` ticket. The job sent that existing ticket through `work_router.py send --provider codex --host SteveDesktop`; pickup checked machine and account room. Its independent job folder is `/home/mandrake/rm/runs/conductor_jobs/cf7323f4101a4d54bd9bb6c8cb7ee4c7`. The live check waited for the new clone's Git index and recorded its allocated size in the evidence before accepting occupancy. The observer excludes return and finish services from work-slot counts.

At 2026-12-10T16:54:12.747392-08:00, `df -B1 /home/mandrake/rm` read **24,202,911,744 bytes available** (24.203 GB), with **6 actual work units against 6 configured slots**, and every whole-job clone present. Both conditions passed together. The deciding snapshot is `/home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/live-pool-reading.json`; earlier red readings remain in `/home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/live-readings.jsonl`. The repeat command is `python3 /home/mandrake/rm/runs/conductor_jobs/9d5ad35574d0449ab035cf7ff4fc29a8/check-live.py`.

The code promises and requested live outcome are complete. The current job changed only this observation page in the repository. The job-end, borrower-protection and deploy-slimming code retains the earlier red-first tests and independent reads. Concurrent media work can change free space later; the recorded acceptance names its time and workload.
