# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261215-115629 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM)

Unit: rm-detached-bench-rimmandrake-fix-tip-check-red-43a4fa2e-1797335805, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_43A4FA2E | REAL | closed at 56888a5109ae, --ring-class true-reading | 56888a5109 (fixture stub), 0159a1c404 (fresh-reader repair) | rm-tip-check.service on Archmagi 2026-12-15 04:10 PST at a15cd624d441: 99 green, 0 red on main, pointer moved, item cleared (RUNNER 9cc4b031f0) |

Group 1 (one cause): b0bb4e5434 made `scene_range.rehearse` call `driver.clear_hidden()` before the range save.
The transport fixture of `src/RimMandrake/Utils/selftest_range_source_preparation.py` stubs every driver step that reaches
the bridge, but not `clear_hidden`, so `RangeDriver.call` reached `SimpleNamespace._look` and raised AttributeError.
The fixture now stubs `clear_hidden` (return []). The fresh reader (Codex) found a TEST GAP (a visit could skip loading the
standing save) and landed its repair at 0159a1c404: a successful visit asserts `load(prior['save'])` before its first read.
The other range selftests (range_live, range_maps, scene_range, range_saves, range_fixture_visits, range_check_acceptance)
read rc=0 at the same tip.

Context after group 1: 104099 tokens (GO ON).
