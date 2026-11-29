# Work bundle WB-pipeline-read-other-20261128-214105 (pipeline:read-other): state

## Done: all 14 members closed
- Closed at 155dbade1965: 7B87855FE7, B049A7C95A, 0C3D226DF2, 7B15478344, F39986BF8D_12169D, 998517B9B0_19CAB8,
  1DE2B5A88E_C35856, 24E7960ED4_A9C893, 87D6F776BA. At bd4a2a116c / 8ce24cdb886e: 92C08D4A35, 2C979BDF9F_952CC2,
  C7EC122737. By the list_effect tick after the records landed: 2BF9C06BE9, 2BF9C06BE9_9DA355 (outcome note on the first).
- Fixes landed: d5031c1adac9 live_sluice_panel_seal.py checks water kept (FLAGGED); bd4a2a116c site_spec.SETTINGS + four
  ladder-weight fields (FLAGGED); dabe3e0b12 + b64cc742a1 live rows sc_sluice (+LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE),
  sc_covered_pit, sc_slime, sc_dig_finds measure their bars, each live PASS and FAIL on ArchSmall; sc_one_surface judges a
  pond and canal at 1 dL (live FAIL on the build: a MOD fault); extensions.py FLAGGED; 13d96efe98 selftest_bridge_args
  walk-digest line repaired.
- Kernel: 464e69c624 removed the pond exchange dead band (offline green), live it cycled a small pond every 9 pulses;
  reverted at 14eab9c37a. RM_FlowKernel.cs and level_water.py FLAGGED on the reverted bytes.
- Items filed: RIMMANDRAKE_SETTLE_FLOWWORKS_SMALL_POND_ON_LONG_CANAL_LIVE, RIMMANDRAKE_MEASURE_FLOWWORKS_ONE_NETWORK_LITRES_LIVE,
  RIMMANDRAKE_CLAIM_FLOWWORKS_FOUR_BARS_SELFTESTS_RED_ON_MAIN, RIMMANDRAKE_FIX_FLOWWORKS_LIVE_SCRIPTS_UNDECLARED_BRIDGE_ARGS.
- Polish lines: 628facd1575a, c6e4d75cb437, 5b495357c650.

## Notes for a restart
- Nothing is left in this bundle. ArchSmall runs a FlowWorks DLL built from 464e69c624 (reverted); the next deploy there
  replaces it.

## Context after the groups
- about 300k after the closes; about 520k at the end (work_bundle.py context: GO ON).
