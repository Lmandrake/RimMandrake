# WB-item-RIMMANDRAKE-FEED-DESIGNER-BARE-OLD-RULINGS-OF-ITS-SUBJECT-20261203-084718

State: done. 1 member, closed at 7725dc239a.

- `RIMMANDRAKE_FEED_DESIGNER_BARE_OLD_RULINGS_OF_ITS_SUBJECT`: class REAL (no role file or packet read
  rulings.csv). Test `src/RimMandrake/rimflow/selftest_designer_old_rulings.py`, red before the fix (AttributeError:
  no old_rulings_section; 12 FAIL), green after. Fix: `designer_stage.old_rulings_section` in every Designer packet;
  `design/specs/2026-11-30-old-rulings-census/readers.json` names the subject terms of FlowWorks, Pyrelands and
  Ignition; other mods match by their names. Page `design/specs/2026-12-03-designer-old-rulings-feed/boundary.md`.
  Census page counts corrected to the csv (BARE 336, CARRIED 113, REPLACED 23).
- Polish of designer_stage.py (design/specs/2026-11-19-designer-stage-reads/polish.md): four lines done test first
  (return `to: true`, unblock_closed writes nothing on a bad state, a non-object VERSION.json, a dry repin writes
  nothing in the concept); the scene_errors line was stale (the lint "a leaf id is text" catches it); the
  owner_uncited line stays with its `risk:`.
- Found without a ticket: `selftest_designer_chain.py` was red on origin/main since 5f684433df (the orphan sweep
  alarms on the second blind tick; the test expected the first). Test repaired: PASS on the real code, FAIL on a
  planted alarm-on-first-tick.
- Landed: 7725dc239a (feature), 2bb95fe3d5 (polish), 3ea83311cc (chain test repair). Fresh read of 3ea83311cc: one
  significant finding (the cited count searched raw text, so a reminder note counted as a citation), repaired by the
  reader at 0bda62829f (citations read from source fields; four test gaps closed; designer_stage.py flagged). New
  machinery review of the three commits: the boundary page PASS.
- Ticket homed pipeline:designer and shaped (check `selftest_designer_old_rulings.py --only t_first_readers_listed
  t_packet_carries_section`).

Next: nothing in this bundle.
