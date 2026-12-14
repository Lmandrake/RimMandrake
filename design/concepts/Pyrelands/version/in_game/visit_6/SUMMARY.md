# Pyrelands 0.3.0 in-game visit 6

Driver: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR (detached, seat BENCH), game Steve3 (SteveDesktop, instance c).

## Progress

- 09:15 PST: claimed; Steve3 bridge taken (gen 37).
- 09:20 PST: game-repair Steve3 state ok (nothing to deploy); swapped Steve3 to tier pyrelands (20 mods) with modset_builder.py and relaunched; tier_load exact true; identity evidence/identity_pyrelands.json (mod_sha 486c3d0feb). Running pass_v6a: all 11 chains, each on a fresh reload of the registered site NS_Pyrelands_site_1_417df172fdb5_v030 (tile 4326).
- 10:22 PST: the run was stopped by an account switch (fleet stop) before writing rows; 10:41 resumed by stop_resume.py, the stopped run's unpublished evidence restored from its orphan bundle (pass_v6a: 11 chains, every program component PASS).
- 10:50 PST: Steve3 game-repair state ok (deployed Ignition's four commits since 486c3d0feb); tier pyrelands relaunched. `rerun_relation.py --mod Pyrelands --old 486c3d0feb` names only sc_smoke_weather_chokes (Ignition Air.cs); pass_v6c ran it again (swc_v6r2): 7 PASS, blind judge CHOKING SMOKE. Site reloaded, gate B CLEAN (evidence/gateB_v030.json).
- 11:15 PST: 12 rows written (scripts/rows.py, rows_spec.json). sc_grass_regreens FAIL, class MOD: the blind judge read the day-7 regrowth as grey and bare (VERDICT NO), though the census counts 0.781 of the patch regrown. Cause: walk-look fix 42e58bda32 draws grass on Ignition ash >= 0.35 deep ash-dusted, and a broad burn leaves burial-depth ash on its own scar. Fix in the sitting (after the pass): only ash that falls on a standing plant dusts it; grass that took root in deep ash stands clean (RM_RoofWitherKernel.IsDeepAshDusted with the plant's root ash depth).
- Pipeline defect found and fixed test first: a unit resumed by stop_resume.py had only Windows Store stub python.exe on PATH (another user's stub first: "Invalid argument"); detached_helper.unit_path now puts an installed Windows Python ahead of the stubs.
