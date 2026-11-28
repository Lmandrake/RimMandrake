# WB-pipeline-test-lane-20261128-214105 (home pipeline:test-lane)

State: finished, 2026-11-28. One member, sorted in step A; steps B and C had nothing kept.

| member | outcome | why |
|---|---|---|
| RIMMANDRAKE_PORT_SUITES_TO_SCENE_RUNNER_PIT_EXPOSURE_FIRST | dropped, not worth the touch (d96e05427c) | pit_exposure_live.py is a 64 s run since 0867cb8921 put long steps on jawa/safe_advance (the 465-529 s premise is gone); EK's ported pair saved 16 s with the same verdicts; no failure, red test or player effect |

Next: nothing. A restart of this bundle has no member left to work.
