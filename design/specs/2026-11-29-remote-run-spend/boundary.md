# Remote run spend: a run on another host keeps the host's measurement, boundary page

Code: `src/RimMandrake/rimflow/detached_helper.py` (`remote_live_status`, `backfill_cost`, `remote_end_pending`, `unit_reading`, `live_status`, `status`) and
`src/RimMandrake/Utils/maturation_now.py` (`live_facts`). Tests:
`src/RimMandrake/rimflow/selftest_remote_run_spend.py` (offline). Item:
`RIMMANDRAKE_HUNT_STUCK_WORK_AND_WRONG_WAITS_HE_ASKED_FOR_ALL`.

Why: on 2026-11-29 at 12:30 AM PST, all 84 SteveDesktop runs that finished in the 3 days before read `cost_usd`
UNMEASURED in Archmagi's run record (`no result file (backfilled ...)`). Each host record held its weighted_v2 `tokens`
and a measured `cost_usd`. `remote_live_status` copied only `cost_usd` into `host_end`, and the 30-minute backfill found
no result file on Archmagi, so it wrote UNMEASURED. The stage ceiling (`maturation_dispatch.view_tokens`) charges a run
with no tokens and no measured cost at its launch cap (USD 120 for these runs). SteveDesktop takes mod work from
2026-11-29 12:10 AM PST, so each of its mod runs would have spent a stage ceiling at its cap.

## ACCEPTS

- `remote_live_status(rec)`: a run record with `host` set; the host record that `run_host.remote_status` returns.
- `backfill_cost(apply, root, now)`: the run records under `<root>/detached/`.

## DOES NOT SURVIVE (not handled)

- **a-host-record-written-before-tokens.** A host record with no `tokens` and no numeric `cost_usd` gives no spend; the
  run stays UNMEASURED and the ceiling still reads its cap.

## PROMISES (each one is owed a test of the same name)

- **a-finished-remote-run-keeps-the-hosts-spend.** When the host reads a run finished, this machine's record takes the
  host's `tokens` and `token_unit` (when weighted) and its numeric `cost_usd`, with a `cost_how` that names the host. A
  later backfill leaves them. A host record with no spend adds none.
- **the-backfill-reads-a-remote-runs-host-end.** A finished record that reads `cost_usd` UNMEASURED and holds a numeric
  `host_end.cost_usd` takes that cost, and `cost_how` names `host_end`. A local UNMEASURED record is left as it was.

- **a-remote-dead-record-with-a-live-host-end-is-read-again.** A remote record with `status: dead` and
  `host_end.status: launching` or `running` is read on each status-page and Dispatch pass until the host reports
  an end. The pass that sees the end copies the end and weighted tokens into both the stored record and its facts.
  An unread host is reported as could not look and changes no stored record. A settled host end and a local dead
  record are terminal and cause no host polling. Test: `t_a_remote_dead_record_with_a_live_host_end_is_read_again`.
  Code also covered: `src/RimMandrake/Utils/maturation_now.py` (`live_facts`).

## LIMITS

None.
