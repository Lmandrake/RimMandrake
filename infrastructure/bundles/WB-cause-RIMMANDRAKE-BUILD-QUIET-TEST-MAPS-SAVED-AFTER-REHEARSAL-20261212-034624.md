# WB-cause-RIMMANDRAKE-BUILD-QUIET-TEST-MAPS-SAVED-AFTER-REHEARSAL-20261212-034624

State: working. 2 members, 0 closed. Segment 1 (2026-12-11, SteveDesktop clone `RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE.det`).

## Classes

- `RIMMANDRAKE_UPGRADE_LIVE_TEST_SKILLS_FOR_QUIET_RANGE`: REAL. The proof-harness skill already taught the range
  (predecessor's work); `roles/builder.md`, `roles/designer_scene_contract.md`, `skills/rimbridge`,
  `skills/rimworld-live-review` did not (grep counts 0 for "null run", "spoiled_by", "range_live.py rehearse").
- `RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE`: REAL, large. Nine mods carry a live plan; two
  (Ignition, UtilityCreatures) have a range, both stale now. 22 mods have no live plan.

## Group 1 (done): the skills text and the gate's path to pass

- Shaped both items (ledger 5bec79e243, 78cf0ada1b). Skills: 4 path-has parts (all hold now) and one judge route
  (`cold_reader_stages_a_scene_from_the_skills_alone`: resumes when a ported mod's range is current on a free game).
  Port: 5 parts, each `range_live.py check <Mod>` (WreckedMachines, GimmeSomeSlack, Graffiti, the four held mods,
  Ignition+UtilityCreatures).
- Landed a035c85548 (roles, skills, `range_live.port_path`), a3d1aa55f4 (named test entry), add27a95bc (prose
  repairs), bb76c5b674 (polish: stale builder.md line dropped). `selftest_scene_range.py` 45 of 45 green.
- Fault with no ticket, fixed: live-gate told a mod with no `range.json` to run `rehearse`, which cannot pass;
  it now names the port (`test_absent_range_names_the_port`, seen red first).
- Fresh read of a3d1aa55f4 (Codex): no finding on `range_live.py`; a pre-existing TEST GAP in the selftest, repaired by
  the reader at ec1618424a. Read ended.

## Group 2 (in hand): the port, mod by mod

- Held by live runs on 2026-12-11 20:00 PST (files-held): DirectSun (`rm-detached-bench-rimmandrake-drive-directsun-in-game-acce-1797037217`),
  ExplosiveKnockback (`...repair-explosiveknockback-fo-1797046878`), FlowWorks (`...repair-flowworks-site-readba-1797047059`, Archmagi),
  Pyrelands (`...run-pyre-fire-catches-third-1797042189`, Archmagi), Ignition walk (`...ignition-0-2-0-walk-make-the-1797046565`, holds ArchSmall).
- Free: WreckedMachines (first in the ticket's order), GimmeSomeSlack, Graffiti.
- WreckedMachines: 3 scenarios, 27 checks, all modcheck chains in `src/RimMandrake/WreckedMachines/validation.py`
  (2928 lines). `sc_ruin_holds_wrecks`, `sc_rare_wreck_ordinary_map`, `sc_caravan_wreck_home` generate maps;
  a bay cannot hold them. Needed: a library scene kind that brings its own generated map.
- Group 2a (fixed, no ticket; the port's checks depend on both):
  - Machine-local records: range records live under each machine's storage root, so live-gate on one machine
    never saw a rehearsal made on the other. Each main-record write now also writes a gate summary
    (`design/concepts/<Mod>/version/range_rehearsal.json`, under 20 KB); the gate reads the newer one
    (`test_gate_reads_a_rehearsal_made_on_the_other_machine`, red on a planted local-only reader).
  - Repo-wide fingerprint: `input_hash` hashed all 3129 `src/**/*.xml` and 121 `.srchash`, so Leaning Scrub and
    Terminal Biomes XML edits after 18:15 made UtilityCreatures' range stale. Now only the loaded local mods'
    folders (`local_mod_dirs`: UtilityCreatures reads FlowWorks+UtilityCreatures; Ignition reads
    GimmeSomeSlack+Ignition) (`test_unrelated_mod_xml_keeps_the_range_current`, seen red first).
  - 47 of 47 range tests green; Ignition and UtilityCreatures range selftests green.

Games: ArchBig free (stopped) at 20:25 PST; ArchSmall held by the Ignition walk; Steve1 testq; Steve2 DirectSun visit.
