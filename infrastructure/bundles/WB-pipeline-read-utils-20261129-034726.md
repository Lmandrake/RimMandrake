# WB-pipeline-read-utils-20261129-034726: state

Five fresh-reader tickets, 13 files. Each file was read once on origin/main bytes, by this worker (two small selftests)
or by a fresh Opus reader (rm-builder, read-only). One mark-clean or flag covers every ticket that names the file.

## Done

| ticket | outcome | commit |
|---|---|---|
| RIMMANDRAKE_READ_FIX_5FFA7DC502_WITH_FRESH_EYES | closed: selftest_ingame_visit_owed.py nothing significant, mark-clean | 3946eb3747 |
| RIMMANDRAKE_READ_FIX_EF1B3319B9_WITH_FRESH_EYES | closed: modset_builder.py + mods-tier selftest nothing significant; scan(keep=True) shares list fields, polish line beside design/specs/2026-11-28-scan-shares-folders | 0a9c9a6c5e |
| RIMMANDRAKE_READ_FIX_AD621563CF_WITH_FRESH_EYES | closed: Pyrelands validation.py Problem fixed (plain-bite control latched on any hediff), flagged; chain-rows selftest mark-clean | aa2c8a6c08 |
| RIMMANDRAKE_READ_FIX_12BAEA4AFA_WITH_FRESH_EYES | closed: mapgen_v0.py Problem fixed (premise named two noun groups), flagged; Cauldron cite-check test gap fixed, mark-clean | 9092bbfe65 |
| RIMMANDRAKE_READ_FIX_3D27AE3A0D_WITH_FRESH_EYES | test gap: flyer_gate WHOLE_BODY path untested; tests added, planted RED x2, real GREEN; all four files mark-clean | 019a5e1f4f |

## Not tested

- Live `sc_flamefang_venom` (the change touches `_bite_until`): UNRUN. Pyrelands is OFF by pipe (act ct_000271).
  Command: `python.exe src\RimMandrake\Pyrelands\validation.py --live flamefang_venom` (minimal list +
  mandrake.rm.biomes). Stage 6 runs it again because validation.py changed.
- `selftest_flyer_gate.py` whole run: its existing `sheet_cases` timed out at its own 500 s limit in the art_sheet build
  in this run (UNMEASURED; the new whole-body cases ran before it and passed).

## Polish, no ticket (files this run did not change)

- `selftest_chain_rows_left_table.py` walks only the top level of `src/RimMandrake/<Mod>/`; FlowWorks has 60 chains in
  `northstar/`, measured 0 reached scene rows there today.
- `selftest_skinflap_flutter.py`: no planted fault for its square and edge-clear checks.
- `flyer_gate.py`: `whole_body_rc` does not catch TimeoutExpired; the failing whole-body cell says "fails the body lock".
