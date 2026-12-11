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

Next: nothing in this bundle.
