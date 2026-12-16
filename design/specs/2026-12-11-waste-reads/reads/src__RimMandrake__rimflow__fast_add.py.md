# Waste and rot: `src/RimMandrake/rimflow/fast_add.py`

Queue position 27, read whole: all 1,002 lines in 1–334 / 335–668 / 669–1002.
Source commit `5fe1f7e8555b7692c17d665988cafaa145184593`, SHA-256
`8166470a7f2673fa43f5c9e2bd2ce3135e08a02857a307da4524683870a2c241`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:49:19 PST: hook silent, origin fetched at `3186d751197d942e44bc6ef291284e2a4648db9a`, source matched.
Exact-path review/read evidence had no newer whole/clean completion; Dec 2 clean predates BENCH flag 200, retained.
Only this ticket service and door-refresh timer ran. Parent owned earlier fix/report publication and fresh readers;
dirty paths were this job's prior reports, red-dispatch repair and watchdog repair, not this source. No other ticket
worker owned this file. Queue, ledger and review-status records remain untouched.

## Waste and rot review

Read the fast-add boundary and relevant tests/callers plus the work-router provider promise. Manual open scans other
workers once while constructing a launch brief; titles replays the ledger once for all discovered workers. Live
status remains an intentional current observation. No new persistent cache is justified for that hand launch.

`maturation_now.fast_add_lines` calls `page_lines`; each mod scans fast-add records and its current-version parts.
The current repository contains three fast-add records (two FlowWorks, one GimmeSomeSlack). The page's repeated
small-list scan and per-add mod-record parsing do not establish significant current waste. Unlike the page read,
`status --run` explicitly requests offline commands and must run every selected row; these are not needless per-row
subprocesses. Judge-certificate build parsing costs and actual repeated page cost are COULD NOT LOOK here.

Early live rows and UNRUN rows are required history for each selected check's latest outcome. They are read whole
only when that fast add has live rows. Current per-fast-add row counts, bytes, daily growth and actual page/tick
frequency were not measured, so no growth Problem is asserted. Existing shared rows, build/hash semantics and
sealed-reader authority should not be replaced with a new local index. Legacy fresh-reader tickets remain explicitly
accepted by the page; no retirement evidence justified deleting that fallback.

## Concrete launch interface finding

The normal bound route may choose Codex/Gemini: the work-router boundary explicitly states that fast_add keeps the
full provider choice. `open_fast_add` then selects WJ.send and passes effort=, including when the value is None.
The actual current whole_jobs.send signature, read in ordered position 24, has no effort argument. Read-only
`inspect.signature(WJ.send).bind(...)` with the same positional shape and effort=None raises
`TypeError: got an unexpected keyword argument 'effort'` for both provider strings. This happens after the lane
record/brief and ticket filing in a real open, before a routed worker starts. It is a deterministic predicted ordinary
route failure, not an observed live launch and not a waste finding. Dropping effort would lose the router's decision;
the shared send/remote packet interface needed a coordinated repair outside this file. Parent authorized repairing
whole_jobs.send, and the repair now preserves explicit effort locally and remotely while omitted effort keeps defaults.

The initial signature probe invokes no sender body. The subsequent isolated test runs real open and sender over a
temporary mod with fake filing/publish/transport acts; no live sender, provider, game, bridge or ledger write ran.
No outside output was written. Daily CPU, allocations and current bound route share are unknown. This whole read
clears no flag and makes no clean-code claim.

## Authorized repair and tests

`whole_jobs.send` now accepts optional effort and forwards explicit values to CL.send or the remote coordinator
packet. It leaves the keyword absent for None/omitted values. fast_add.py itself is unchanged. A new reachable
selftest_fast_add promise exercises the actual default whole sender, with only external acts/transport stubbed, for
Codex/Gemini, local/remote host, None/high effort, one filing/send and zero detached launch. Existing callers without
effort are checked separately. The test failed on the original sender with TypeError before any transport, then
passed after repair. Full selftest_fast_add.py PASS; fast-add boundary_check --tests 19/19. `PYTHONPATH=src/RimMandrake/rimflow:src/RimMandrake/Utils python3
src/RimMandrake/rimflow/selftest_whole_jobs.py`: exit 0, all 37 cases PASS including isolated long lease renewal.
Whole-job-routing boundary coverage: 35/35.
The repair is published as `c88ae44231304ea9e583714e7bafe37d306bd077`. The required fresh reader could not start: the account-line all-scope stop ct_001203 blocks it. No sealed read is claimed for this last fix.

```json
{
  "id": "fast-add-whole-route-effort-interface",
  "class": "problem",
  "reason": "promise-not-kept",
  "page_entry": "open-asks-the-launcher-for-one-worker: The same open asks detached_helper.py launch once, for that ticket and that brief, after the ticket is filed; work-router hand_launch_is_offered_only_claude: Program starts that can send a whole job (fast_add.py, the maturation tick) keep the full choice of provider.",
  "why": "When an accepted bound fast-add route chooses Codex or Gemini, open_fast_add passes effort= to whole_jobs.send, whose actual current signature rejects that keyword with TypeError before sending the already-filed ticket.",
  "fix": "c88ae44231304ea9e583714e7bafe37d306bd077; selftest_fast_add.py::t_open_carries_routed_effort_to_whole_worker RED then GREEN"
}
```

```json
{
  "family": "code_review",
  "evidence": "src/RimMandrake/rimflow/fast_add.py:594-595 whole-send call; src/RimMandrake/rimflow/whole_jobs.py:72 send signature; fast-add open-asks-the-launcher-for-one-worker and work-router hand_launch_is_offered_only_claude provider widening",
  "observed": "Both codex and gemini actual send signatures reject the effort=None keyword passed by this reachable route.",
  "would_pass": "An accepted bound fast-add route sends the filed ticket once with its routed model and effort preserved, locally and remotely, without invoking a detached Claude route.",
  "smallest_fix": "Refuse no accepted provider route; align whole_jobs.send with routed effort and carry that value to CL.send or the remote packet, with an isolated route test. This shared interface repair was authorized within this job and published with the route regression test."
}
```

Publication: `c88ae44231304ea9e583714e7bafe37d306bd077`; required fresh reader invoked. Historical source flags remain debt.

The Gemini-only required fresh-reader attempt returned COULD NOT LOOK under all-scope stop ct_001203.
The source fix is tested and published; that independent read remains owed until the stop is lifted.
