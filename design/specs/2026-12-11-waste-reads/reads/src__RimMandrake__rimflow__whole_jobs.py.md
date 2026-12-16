# Waste and rot: `src/RimMandrake/rimflow/whole_jobs.py`

Queue position 24, read whole: all 1,240 lines in four untruncated chunks.
Source commit `ceeae76420444a5300911a5053df31cca8930c6d`, SHA-256
`b22088ed8d3c59f725dd3defc4075f4614aa3bee6e6dac120c1e692c88966651`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight and ownership

2026-12-16 01:43:54 PST: hook silent, origin/main fetched at
`2220f7855a46cffb18bf6c1ab9dae6c95c1301e0`; source matched origin. Only this ticket service and the door-refresh
timer ran, shared clone was clean, and parent owned publications and same-job readers on earlier files. No other
ticket worker owned this file. The initial evidence script searched the wrong review directory; the corrected
exact-path lookup during the read found BENCH flag 173 and no newer whole/clean completion. That flag remains.
No queue, ledger or review status was changed.

## Callers, measurements and contracts

Read the whole-job-routing boundary and relevant dispatch, page and result-reader call sites. `maturation_dispatch`
`_whole_job_state` asks `fleet_runs()` for all runs; `maturation_now` asks for a recent window. `local_runs` enumerates
both job roots and loads job metadata before filtering by end time. One read-only production-function probe on the
current local roots, with `units={}` supplied to avoid systemd and SSH, observed 159 conductor directories plus 5
legacy entries, 308 file opens (148 run.json, 160 item.txt), 83 records, zero errors and 0.1237 seconds for a 25-hour
window. This is a local warm observation, not fleet or total tick timing. The all-history dispatch reader requires
older run spans; skipping old folders from their names or directory mtime would change answers. No significant
cost or need for a new index was established from this small observation. The remote host's cost is COULD NOT LOOK.

`unit_reading` batches job-unit discovery in one systemctl call. `fleet_runs` makes one local or SSH reading per
host, not one per job. `route_holds` reads one saved lane state for all requested members and delegates bundle
ownership to the standing ledger dispatcher. Room, permission and outcome checks repeated at send and pickup
are fresh admission decisions across transport or a possibly slow outcome command, not invariant duplication.
No provider, SSH, room/login probe, claim, renewal, release or run action was executed during this read.

`local_result_reading` currently selects and reads the result once for fields and once again through `end_reading`
for form checking. The duplicate small result-file read is an end-path observation; significant impact was not
established. End form checking intentionally skips LANDED fetch. `record_end` guards delivery under the conductor
log lock and uses handoff once-per-run history. The conductor log scan and ticket-kind replay occur only for an
end being reconciled, not per live job on every timer; their measured per-end cost remains COULD NOT LOOK.

Owned-file parsing is reached from both ticket prose and brief. Legacy discovery is still an explicit accepted
input and a configured root; no retirement evidence justified deleting it. Temporary directories and transport
copies have scoped cleanup. Journal growth belongs to shared stores already read in earlier ordered reports,
not a new local-store mechanism to add here. No conflicting duplicate authority or dead branch was established.

## Outcome

No significant measured waste/rot Problem established in the ordered read. Later position 27 caller review found
the reachable fast-add effort interface mismatch. The authorized local sender repair is described below. The isolated metadata probe only read existing files and printed counters; it created no outside output.
Fleet-wide timings, cold-drive cost, allocations, tick frequency and total daily CPU are unknown. This whole-read
record clears no flag and makes no clean-code claim.

## Authorized caller repair found at position 27

The later ordered fast_add read found that its normal bound Codex/Gemini route passes effort= to this sender, whose
original signature rejected that keyword. An actual-default-sender test failed before any transport body with
TypeError. Parent authorized this already-read source's repair without changing whole-read order. `send` now accepts
optional effort and forwards it only when specified, either to CL.send on Archmagi or the existing coordinator
request packet on SteveDesktop. Old callers omitting effort keep the identical downstream argument shape.

`selftest_fast_add.t_open_carries_routed_effort_to_whole_worker` executes real open and real whole_jobs.send on temp
mod records, stubbing only external acts/transport and initial routing facts: Codex/Gemini, both hosts, None/high
effort, exactly one ticket/send, zero detached launch. Focused original exit 1 becomes exit 0. Full fast-add suite
PASS; fast-add boundary 19/19. Whole-jobs suite exit 0, all 37 cases PASS; whole-job-routing boundary 35/35.
The corresponding six-field Problem/refusal evidence is in that report, to avoid duplicate findings. No flag cleared;
publication and required fresh reader belong to parent. No outside output was written.
