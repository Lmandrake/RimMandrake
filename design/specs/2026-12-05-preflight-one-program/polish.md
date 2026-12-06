# Polish: preflight.py (`2026-12-05-preflight-one-program`)

- `src/RimMandrake/rimflow/preflight.py:321-324`: under `--no-run` when `built` is empty (0 built offline tests), `offline_green` sets `verdict = "unmeasured"` with no refusal, producing `verdict: "refuse"` with `refusals: []` and `exit_passes: true` (while `maturation.read_preflight_exit` treats `verdict == "refuse"` with empty refusals as failing); gate `verdict = "unmeasured"` on `if built:` (all 9 current mods have >=7 built offline tests, so no current mod hits this).
