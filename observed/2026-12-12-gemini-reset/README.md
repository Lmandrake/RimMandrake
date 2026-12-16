# Gemini launches around the December 12 reset

The lane used Gemini again after the reset. In equal six-hour windows, recorded
Gemini starts rose from 0 to 10; Codex starts went from 4 to 0. This supports the
expected response to restored Gemini quota. The records do not establish an
immediate response or isolate the reset as the only cause of the change.

Ticket: `RIMMANDRAKE_SEE_WHETHER_THE_WORK_ROUTER_REACTS_TO_GEMINI_S`.
Observation made December 15, 2026. All times below are Pacific Standard Time.
No production code, account plan, setting or stop was changed.

| Reading | Before reset | After reset |
|---|---|---|
| Gemini weekly quota | 4.0% at 5:15:21 PM December 12 | 100.0% at 5:25:08 PM December 12 |
| Weekly reset | December 12, 5:23:04 PM | December 19, 5:23:04 PM |
| Six-hour launch counts | Gemini 0, Codex 4, Claude 13 | Gemini 10, Codex 0, Claude 5 |
| Twelve-hour launch counts | Gemini 0, Codex 22, Claude 28 | Gemini 23, Codex 0, Claude 20 |

Windows are half-open intervals around the recorded reset: 11:23:04 AM to
5:23:04 PM and 5:23:04 PM to 11:23:04 PM for the six-hour comparison.
Counts use start times in Archmagi's route journal, including records of work
placed on another machine. Repeated starts count separately; outcomes do not
change the count. The Codex lane job files independently confirm all ten Gemini
starts in the later six-hour window. These files share the Codex lane directory
but explicitly say `provider=gemini`, `account=agy`.

The first Gemini lane start after reset was at **7:32:01 PM**, 2 hours 8 minutes
57 seconds after reset:
`RIMMANDRAKE_ROUTE_GIMMESOMESLACK_VISIT_TWO_FAILURES_RUN_THREE`, model
`gemini-4-neon-high`. The job's recorded route reason was
`Archmagi has room (1.25 per CPU (load 17.48, 14 CPUs))`.

The gap has a recorded confounder: the ticket lane was switched off at 12:44 PM
(`ct_000971`) during the machine incident, kept off at 2:41 PM (`ct_000972`)
while SteveDesktop launches were prohibited, and switched back on at
**8:42:47 PM** (`ct_000979`) once the machine switch closed SteveDesktop.
Every retained tick between reset and the first Gemini start reports tickets
`off`. The first start predates general reopening, so it is not evidence that
the whole ticket lane was then open. The first Gemini batch after general
reopening started at **8:58:11 PM**, about 15 minutes later.

The snapshot first shows the fresh reset reading at 5:26:05 PM. The first
post-reset snapshot, at 5:23:05 PM, still carries the 5:15:21 PM sample. Current
`origin/main`, read at `5e96b7234ced758219cf478cecee45b2d4ca0e0d`, agrees with
this distinction: `work_router.antigravity_reading` marks a passed reset as
unmeasured until a fresh reading; `_agy_pool_closed` checks usable quota before
placement. Launch evidence shows resumed use; it does not prove the exact first
eligible routing decision.

Only two router plan-log entries survive in the collected three-day UTC interval,
and neither contains a Gemini recommendation. A plan-to-start agreement or
first-tick latency cannot be reconstructed from that log. This gap does not
prevent answering whether recorded Gemini launches resumed.

## Evidence and reproduction

`evidence.json` beside this report keeps the selected original fields, absolute
source paths, source line numbers where applicable, control act IDs, and job
paths. Sources were read on **Archmagi** over `archmagi-wsl`; the same paths on
SteveDesktop are different files. In particular, SteveDesktop's local Augur
history reports Gemini quota unavailable and cannot answer this question.

The evidence comes from:

- `/mnt/d/ClaudeWork/augur/samples/snap-2026-12-12.jsonl`, lines 1039, 1040 and 1043;
- `/mnt/d/ClaudeWork/rimmandrake/dispatcher/route_journal.jsonl`;
- `/mnt/d/ClaudeWork/rimmandrake/dispatcher/list_dispatch/codex_lane/jobs/*/job.json`;
- `/mnt/d/ClaudeWork/rimmandrake/dispatcher/list_dispatch/ticks.jsonl`;
- `/home/mandrake/.local/state/rimmandrake/control/control.db`, acts `ct_000971`, `ct_000972`, `ct_000979`;
- `/mnt/d/ClaudeWork/rimmandrake/router/plan_log.jsonl`, lines 8 and 9.

Recount the six-hour result from the repository root:

```sh
python3 - <<'PY'
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
s = json.loads(Path('observed/2026-12-12-gemini-reset/evidence.json').read_text())
reset = 1797124984
for name, lo, hi, expected in [
    ('before', reset-21600, reset, {'claude': 13, 'codex': 4}),
    ('after', reset, reset+21600, {'claude': 5, 'gemini': 10}),
]:
    counts = Counter(r['provider'] for r in s['journal']
                     if lo <= datetime.fromisoformat(r['started_at'].replace('Z', '+00:00')).timestamp() < hi)
    assert dict(counts) == expected, counts
    print(name, dict(counts))
print('PASS: Gemini starts 0 before, 10 after')
PY
```

The full one-off check also joins all ten starts to their job files, checks the
fresh and stale samples, and checks the historical lane switch against ticks.
No fault was asserted and no red-to-green production change was needed.
