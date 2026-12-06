A timer's last firing is no liveness reading while its run is in flight: a oneshot under OnUnitInactiveSec cannot fire again until the run ends, so a long run of a working unit reads as an outage. live_line now holds a run in flight inside its finite TimeoutStartUSec (2026-12-06, a 12m40s metronome beat rang as 812 s dead and launched two fixers).
item: BENCH_WIRE_BACKSTOP_STILL_ON_GOODBYE
home: design/specs/2026-12-06-live-line-run-in-flight/boundary.md
