# BOUNDARY: runner code lag tests use fixed rule inputs

Code: `src/RimMandrake/Utils/selftest_runner_code_lag.py` and the runner-lag sample in `src/RimMandrake/rimflow/fixtures/settings/Utils/ops_watch_rules.json`.

The runner code-lag regression reads a fixed test rule, never fleet settings. It still calls shipped verified-pointer and ops-watch decisions on temporary repositories, checks old code independently of data-only commits, verifies missing pointers stay unmeasured, and proves equality stays quiet while one unit above the fixture threshold alarms under the old-code tag. The sample's threshold is a test input and changes no fleet steering. An independent live-settings source guard checks this regression's path wiring.

Offline simulation: yes. Temporary Git histories and a fixed JSON rule decide these contracts without a runner, game, account or control-store read.

## ACCEPTS

Fixed settings-fixture input and temporary repository history, including exact and exceeded alarm boundaries.

## DOES NOT SURVIVE

A missing fixture rule, live-settings path, missing old-code identity or wrong alarm tag/boundary. These fail explicitly.

## PROMISES

- **runner-fixture.** The old-code reading and alarm remain tested with fixed input and no live-settings dependency.
