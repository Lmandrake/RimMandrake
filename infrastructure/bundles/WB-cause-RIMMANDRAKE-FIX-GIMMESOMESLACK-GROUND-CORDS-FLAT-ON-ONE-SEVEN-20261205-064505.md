# WB-cause-RIMMANDRAKE-FIX-GIMMESOMESLACK-GROUND-CORDS-FLAT-ON-ONE-SEVEN-20261205-064505

Worker: detached BENCH run, clone RIMMANDRAKE_SEAL_FRESH_READ_WHEN_REPAIR_LANDS_IN_ANOTHER_FILE.det (SteveDesktop). Started 2026-12-04.

## Members and class (step 1)

- RIMMANDRAKE_SEAL_FRESH_READ_WHEN_REPAIR_LANDS_IN_ANOTHER_FILE: REAL. fresh_read_beside.verify_published_flags accepted an
  unchanged FIX path only when another FIX path of the read changed (350fc3cd5e); the 60660505ce07 reader repaired a census
  file that was no finding of the read, so every rerun ended COULD NOT LOOK.
- RIMMANDRAKE_SEAT_SLACK_SPAN_ENDS_ON_POLE_INSULATORS: REAL. wire_pole_art.measure_ins took the first opaque row of each
  third (the painted cable stub on Industrial/AerialMast) and centroided 20 rows under it, so both outer attach points sat on
  the stubs, 0.07 cell outside the insulators. The other seven looks were right.

## Groups done

- Fresh read seal: test test_a_finding_repaired_in_a_file_outside_the_findings_ends_the_read, red on base (COULD NOT LOOK
  lift.cs), green after; the repair stands when any file that the reader's repair changed or made carries its flag of the
  landed bytes; unflagged or stale-flag repairs still refuse. selftest_fresh_read_beside GREEN; code_review_status CLEAN 14/14.
- Span ends: new check T_SPAN_ENDS_ON_INSULATORS_OFFLINE (selftest_gss_span_ends_on_insulators.py, own rule), red on the old
  table (4 faults, Industrial/RM_AerialMast only), red_seen recorded; measure_ins now takes the standing body (columns whose
  longest run, starting within 40 rows of the third's first opaque row, is >= 80 % of the longest); only Industrial/AerialMast
  moves (others <= 0.005 cell). Table regenerated, DLL rebuilt, T_CORE 6087/6087, T_POLE_SOUTH_DRAWS_FRONT_OFFLINE,
  T_STATICS_CENSUS, T_MAIN_THREAD_TEXTURES_OFFLINE PASS, generator --check current. The generator's write mode no longer copies a
  render over an existing wired PNG (it would undo 714b1282b0's base redraw on Archmagi) unless --rewire.
  Sheets: /mnt/d/ClaudeWork/scratch/span_insulators/sheet_before.png, sheet_after.png.
- Painted stubs left in the Industrial art: a polish line with risk: on design/concepts/GimmeSomeSlack/version/polish.md.

## Outcome

Both members closed at e31e3374f4 (polish 4b2f64160e). Fresh read of 4b2f64160e sealed: PoleGeometryTable.cs PASS,
selftest_gss_span_ends_on_insulators.py TEST GAP (middle points) and wire_pole_art.py FIX (--rewire wrote art before measuring
it), both repaired by the reader at 2f604edd19; fresh_read_beside.py FLAGGED from an earlier read, so not read again.
Not done here: deploy of the rebuilt GSS DLL to a game, and his look at walk station 39.
