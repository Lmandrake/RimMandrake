# Calibration starts and Work Desktop Gemini claims

Item: `RIMMANDRAKE_READ_WHY_THE_CALIBRATION_STARTS_OF_THE_JUDGE`.
Read on 2026-12-15 against origin/main `1f5c6ac405`.
No production code changed: the faults already have repairs on origin/main.

## The two calibration starts

The original records remain on **Archmagi**, in
`/mnt/d/ClaudeWork/rimmandrake/dispatcher/maturation/look_cal/watch/look_cal.log`.
The same path on SteveDesktop does not hold the log. Read the Archmagi file over SSH;
the log consists of successive pretty-printed JSON objects, not JSONL.

| Unit | Start, UTC | Result |
|---|---|---|
| `rm-judge-cal-1796694362` | 2026-12-08 01:46:03.239 | `operations_alarm_stop`: setup failed; no judge verdict and no publication |
| `rm-judge-cal-1796694363` | 2026-12-08 01:46:03.411 | `rm_judge_stop`: same setup failure |
| `rm-judge-cal-1796716041` | 2026-12-08 07:47:21.504 | Operations retry: same failure, with unpublished commit `c2392dd5a4e` |
| `rm-judge-cal-1796716151` | 2026-12-08 07:49:11.817 | Judge retry: CALIBRATED, published `e2b8e4cd020` |
| `rm-judge-cal-1796740429` | 2026-12-08 14:33:49.364 | Operations retry: CALIBRATED, published `b2837a7264e` |

Both original errors say:

```text
RuntimeError: reused /home/mandrake/rm/runs/clones/RIMMANDRAKE_CALIBRATE_LOOK_JUDGE_BRIEFS.det but its ./sync failed (exit 1): REFUSED: local commit e3da88ce4ea judge calibration: code_review calibrated after its words changed (code_review UNTESTED; dispatch unit rm-judge-cal-1796694291) is NOT on origin/main (1 path(s) differ, e.g. infrastructure/state/judge_calibration/code_review.json). Land it first (land.sh <sha> <paths>), then sync
```

The shared clone contained another calibration's unpublished commit. The two units
ended in setup within four seconds; neither reached the model check. Concurrent
use is directly visible in their overlapping timestamps. Serialization and the
rule that setup faults spend no calibration try landed in `5750e20dd68`.
The launcher's missing configuration argument was separately repaired in
`0e80d634f0c`. Current `judge_calibration_watch.tick` settles the active unit before
starting another family on the shared clone.

Incident `refusals-20261208062743` was a related operational alarm, not evidence that
these two judges refused their planted cases. Archmagi's
`/mnt/d/ClaudeWork/rimmandrake/dispatcher/journal.jsonl` records the incident opening
at line 33537 (06:27:43Z), becoming sane at line 33543 (06:31:12Z), and closing at
line 33991 (13:33:21Z). The incident investigation in
`conversations/2026-12-08-0631-690236f5.md` identifies four Work Desktop jobs with no
receipt after a stale index lock crash-looped the worker. Closed-ticket lane
retirement landed in `7e80fa7ce2`, with fresh-reader test repair `280a7b2255`.

## Reproducing 7 of 113

Use the committed snapshot visible when the item was filed, rather than today's
claims file, which includes later results and retries with older timestamps:

```text
git rev-list -1 --before=2026-12-08T06:32:20Z origin/main
9592eb1c663585b785accedac1da50fdc74fc0c0
```

At that commit, `infrastructure/state/gemini_worker/claims.jsonl` has **113 end
records**: 7 landed, 57 left, 42 handed_back, 7 publish_failed. These are end
records, including retries, rather than 113 distinct jobs. There are 84 take
records and 85 distinct claim IDs across the file.

| Cause of a non-landed end | Count |
|---|---:|
| Slot fetch timeout | 39 |
| Marked ticket has no outcome check | 27 |
| Work-specific outcome check did not hold | 8 |
| Request needs a live game | 7 |
| Invalid HEAD after an interrupted fetch | 5 |
| Publish settings probe exceeded its 30-second guard | 5 |
| Sync failures counted as stalled sessions | 4 |
| Dirty reviewer log overlaps upstream during sync | 3 |
| Stale index lock during restore or publish | 2 |
| Linux-only publish checks on macOS | 2 |
| Request names the control store | 2 |
| Request needs a systemd unit | 1 |
| Faction work refused | 1 |
| **Total non-landed ends** | **106** |

The slot fetch repeatedly started over on the GitHub link while the coordinator
already had the objects. `c8bc88f220e` makes slots clone and catch up from the local
coordinator. `b37f7ad94e` retries sync without counting an unstarted session as a
stall and replaces the publish probe's 30-second guard with `time_budget.CALL_S`.
`9275c5ab04` repairs orphaned locks and kept-journal starvation. `11cf9662de7`,
`510e9ddba08`, and `6070ec3d0def` repair the remaining lane, bookkeeping, and
platform faults. The full later 127-end census is in the ledger note on
`RIMMANDRAKE_REPAIR_GEMINI_PATHWAYS_LANE_AND_WORK_DESKTOP`, tsn
`1796746794831189462`; its different totals describe a later sample.

## Current checks and limits of the reading

Command:
`python3 /home/mandrake/rm/runs/conductor_jobs/647c231687e04a59879b9d24115c8631/verify.py`.
Output:
`/home/mandrake/rm/runs/conductor_jobs/647c231687e04a59879b9d24115c8631/acceptance.log`.
Extracted original records and frozen counts:
`/home/mandrake/rm/runs/conductor_jobs/647c231687e04a59879b9d24115c8631/evidence.json`.

The command passed the existing stop-rule planted-model tests, all 11 judge-authority
tests (0 failures), all 13 worker-slot tests, and the publish-probe guard regression.
Both recorded briefs read CALIBRATED with 5/5 correct planted cases. The judge's
brief is current. Operations has a newer brief hash (`a5e83ff6d3921e94`) than its
recorded calibration (`7745b3cbb3c009db`): it retains its earned status and reads
stale, which the existing watch renews. This read does not claim that the new words
have been calibrated. The former setup failures are not a failed model verdict.

No model was launched, no game or bridge was used, and the Work Desktop worker was
not restarted. Its last committed handoff,
`infrastructure/state/handoffs/MACBENCH_HANDOFF_202612090025.md` (culled; read it with `git show f6c68283ba:infrastructure/state/handoffs/MACBENCH_HANDOFF_202612090025.md`), records the owner's
stop and disable order, ten landed completions in the preceding 9.5 hours, and zero
open takes. This job does not claim a new live throughput measurement or a current
Mac launchd reading. No source needed for the incident diagnosis remained unread.
