# WB-cause-RIMMANDRAKE-AUTOBUILD-IGNITION-EIGHTEEN-BARS-LEFT-20261203-041522

State: done. 1 member, closing.

- `RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME`: REAL. Its outcome check
  (`selftest_stage_three_needs_runtime.py`) was red before the fix, 11 FAIL (run recorded at 720c09de8f): the card reread
  read "met" and build_facts read "ready to advance" on a mod with a C# project and no DLL. Fixed at 23db798b43:
  `maturation.game_build` and the Stage 3 exit clause `game_side_build` (build work: owed "build", in refused_ids); the
  Stage 3 brief and the Dispatch item title ask for code, defs and DLL, and keep the report-card rule;
  `report_cards.reread_met` reads the build. Promise `build-facts-owes-the-game-side-build` on
  design/specs/2026-11-19-maturation-record/boundary.md. Polish f4a4d80660. The fresh reader saw a test gap only and
  repaired it at 44cc8a11c3. 112 touched selftests green; ./publish ran 219 pipeline checks green.
- Live reading on main: LeaningScrub and WreckedMachines (offline_build) read built and nothing changed for them;
  Ignition reads built now that RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR has landed its DLL.

Next: nothing in this bundle.
