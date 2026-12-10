# Recorded replay and switch-on evidence

Baseline code: `1792093b289b5b89c229126cc3fdc355b3061435`. Window: 2026-12-09 16:20 PST through 2026-12-10 10:00 PST.
Inputs: `dec9-dec10.json`. Outputs: `replay-results.json`. Boundary: `boundary.md`.

The original account-independent planner failed the acceptance case. Nine later review starts overtook the judge.
The judge did not start before the replay window ended.
The enabled planner passes the case. The judge starts at 2026-12-10 06:58:18 PST,
1193.1 seconds after the recorded 06:38:25 refusal. No later review overtakes the judge.
All eleven reviews requested after the refusal are postponed relative to their recorded starts.

Reproduce the production router replay with:
`python3 src/RimMandrake/rimflow/work_router.py replay design/specs/2026-12-10-who-starts-next/dec9-dec10.json`.
Run the deciding check with `python3 src/RimMandrake/rimflow/selftest_waiting_starts.py`.
The test calls the same production planner with the recorded fixture and the proposed policy.
The off comparison in `waiting_replay.replay(fixture, {"enabled": False})` retains the old independent-offer race.

## Proposed controls, unset live

| Setting | Proposed value | Evidence |
|---|---:|---|
| router.start_share_c | 0.88 | Rounded-down upper quartile of observed machine-open load divided by the machine line. |
| router.start_share_d | 0.79 | Rounded-down median of the same readings. |
| router.start_share_e | 0.58 | Rounded-down lower quartile of the same readings. |
| router.review_freeze_wait_s | 300 | About two recorded judge retry intervals; median retry interval 146 seconds. |

The sample has 66 machine-open Archmagi disk readings. The observed ratio quartiles are
0.58249, 0.79057 and 0.88929. At the recorded machine line of 17.5, the proposed start lines are
15.40, 13.825 and 10.15. The machine line remains unchanged. The replay contains every available start receipt
in the window: 91 route-journal starts, 57 reviewer starts, and the waiting judge. There are 186 disk load readings
across the two machines and additional exact load refusals from the judge record.

The freeze diagnostic reads the 57 real review end receipts and the exact judge refusals. The diagnostic calls
`waiting_starts.maintain` with fake cgroup effects. No historical session has a complete dependency reading,
so the historical sessions are C and cannot be frozen. The freeze-count comparison is unmeasured for proved E jobs. The diagnostic keeps the observed running schedule separate
from the ordering replay's changed start times. The diagnostic predicts neither provider survival nor load relief.
The freeze-wait comparison is in `replay-results.json`:

| Wait seconds | Historical review freezes | First hypothetical freeze |
|---:|---:|---|
| 60 | 0 (no proved E job) | UNMEASURED |
| 146 | 0 (no proved E job) | UNMEASURED |
| 300 | 0 (no proved E job) | UNMEASURED |
| 600 | 0 (no proved E job) | UNMEASURED |
| 900 | 0 (no proved E job) | UNMEASURED |

The five-minute proposal avoids freezing on the first refusal or a single retry. The five-minute wait expires
during the recorded multi-hour refusal. The missing dependency readings prevent a measured choice among freeze waits. The Conductor sets all four numbers after reading this evidence.
The proposed values are calibration choices, not a measured throughput optimum.

## Recorded sources and limits

The fixture names the exact source for each request and load. Archmagi's source homes are the router plan log,
`/mnt/d/ClaudeWork/rimmandrake/dispatcher/route_journal.jsonl`, the outside-reviewer keeper run logs, the
`ops_watch/series/disk.jsonl` series, and GimmeSomeSlack's `version/judge_looks/verdicts.jsonl` in the builder clone.
The reviewer end times come from systemd's ENDED receipts. The replay preserves those source references.

Earlier refused requests are absent from the route journal. A start receipt is the latest known request time.
The reviewer loop mixes independent scans and close-gating reads. Each historical review session has class C
because the per-session dependency reading is missing. No historical session is guessed to be E. The new runtime checks the open fix-read queue before classing a reviewer independent. The runtime also protects
a review cgroup when the review calls a higher-class judge or fresh reader. Unread dependency facts are C. No provider call is inferred to have survived a freeze.
The replay holds account room and slots open to isolate ordering. Separate stays-green tests exercise each
account line, the lane caps, the disk floor, holds, stops and the unchanged machine line for every class.
One measured load event gives one admission opportunity per machine. The replay cannot predict throughput,
changed CPU loads, account spending, or completion times under the changed start schedule.

## Live cgroup experiment

UNRUN: no suitable Gemini review or Codex review was running on Archmagi or SteveDesktop when checked.
The live Gemini whole job was a live-promise repair. The other Codex job was an art judge. Those jobs are protected.
No worker was started for the experiment, no run was stopped and no game was driven.
On a suitable live job's host, run `systemctl --user freeze <review-unit>` followed by
`systemctl --user thaw <review-unit>`. Record the provider call and unit outcome before enabling the rule.
The cgroup operation, failure recovery and no-trial requeue have offline behaviour tests. Real provider survival
across a frozen cgroup remains untested.

## Differences from earlier pages

The run order overrides design.md's switch-on paragraph: `router.waiting_starts` ships false.
The shares and freeze wait ship null. The settings writer refuses enablement until the values form strictly
ordered shares below one and a positive wait. Snapshot, plan and page remain read-only; only the applying lane
plan (`plan --admit`) and start door update waiting state or perform owned cgroup effects.
The earlier work-router boundary promises independent shadow offers. The enabled rule replaces that order
with one cross-lane priority; the off planner keeps the earlier behaviour.
Contrary to the design's starting assumption, the outside-review keeper, role launcher and coverage judge
had not all asked the router. Their starts now ask while the new switch is on.

## Landed check and independent repair

The deciding check passes 19 offline cases after the fresh reader's repair. The fresh read of
`2dbc99f4a6c8500c589bb040dd4f762627d9a6a3` is sealed. The reader repaired freeze-loss attribution and
success aliases, and made the historical diagnostic use observed starts, in
`e59322951b0c481e01f5a3ba47fc68bcdb5867ad`. The repair passed the deciding replay again.
The settings migration was applied with the published declaration: `router.waiting_starts=false` and all
three shares and the freeze wait are null. No proposal was installed. The Conductor sets the controls after
reading the replay. The real Gemini and Codex cgroup experiments remain UNRUN for lack of eligible live reviews.
