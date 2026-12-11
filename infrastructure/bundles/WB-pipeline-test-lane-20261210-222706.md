# WB-pipeline-test-lane-20261210-222706

State: done. 1 member, 1 closed.

- `HARNESS_REPAIR_CAUSE_DE655A6A`: class HARNESS (note 01807588f7). Fixed at bccf7bb9f785: rimbridge_client
  `SERVER_WAITS` stretches a call's socket timeout over the tool's own wall wait (jawa/order_pawn timeoutSeconds=50 was
  cut at 30 s), clamped with the kill deadline; `jawa/pawn_need` list reads. Test
  src/RimMandrake/Utils/selftest_rimbridge_server_wait.py (8 FAIL on base, green after); page
  design/specs/2026-12-10-bridge-server-wait/boundary.md. Fresh read sealed: boundary PASS, test TEST GAP repaired by
  the reader at c61dfe3ba8; rimbridge_client.py is FLAGGED, so no read by rule. Negative control
  `retest.py passed J20261210T214537Z-095b45` exits 1. Re-run testq J20261210T224036Z-3854ac (at bccf7bb9f7) queued
  behind J20261210T223812Z-ad4329.

- Verified live: testq J20261210T224036Z-3854ac (Pyrelands burn_line at bccf7bb9f7, stevedesktop.b) DONE, rows PASS 1 /
  FAIL 2 / UNMEASURED 1 (site not fresh: the lane reused the prior job's burned map); `retest.py passed` exit 0. Negative
  control J20261210T214537Z-095b45 still exit 1.

- The item itself was closed at 23:49Z by a parallel Gemini whole job (`76455cc0e0`, the Pyrelands side); this run's
  client fix is recorded on it as a verify (L2, J20261210T224036Z-3854ac).
- Found without a ticket: the double launch. Archmagi's routed whole-job claims were invisible to SteveDesktop's tick.
  Gate `c910f474fa` + polish `8f7796b726`: `work_bundle.launch_bundle` asks `whole_jobs.route_holds` and fails closed
  (page design/specs/2026-12-10-bundle-route-holds/boundary.md; test selftest_bundle_route_holds.py 5 red on base).
  Fresh read sealed: page PASS, test gap repaired by the reader (`5bd461a6a0`); code files FLAGGED, no read by rule.
  Live: route_holds on Archmagi's 475 lane records read 24 holding. UNRUN: the ssh `held` leg, live once the
  tip-check pointer (b8c434fe053d) passes c910f474fa.

Next: nothing in this bundle.
