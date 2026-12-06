# Gimme Some Slack: plan (stage 3)

Tree `design/concepts/GimmeSomeSlack/tree.json`, sheet `sheet.md`, scenes `scenes.json`, floor `floor.json`. The mod is
built and he walked it (d_owner_walk_verified, 2026-10-16); this plan is one owed change, one instrument and the proof
work, nothing new.

## Owed change (Relentless builds it from the tree)

1. **Modern junctions draw the long power strip** (d_modern_junction_strip, OWNER:1793909100631838579; item
   `GSS_MODERN_STRIP_BUILD_PLUGS_AT_LAST`). In `src/RimMandrake/GimmeSomeSlack/Source/Core/CordBuilder.cs` (PoseJunction)
   the Modern family poses the PowerStrip art at every 3- and 4-way `NodeType.Junction`, each arm ending in a socket; a
   3-way takes two cords plus the strip's own lead. Industrial keeps Junction_T/X; Scrapper and Futuristic unchanged.
   `CordAudit.cs` arm alignment must cover blob junctions too. Leaf `strip_at_every_junction`.
2. **Every sparking end shocks, floor-cord ends included, behind one three-way setting** (d_shock_reach_setting,
   OWNER:1793996551266756043; agent detail d_shock_reach_agent_detail). Today `RM_FallenWireShock.cs` builds its contact set
   from downed spans only, and `RebuildContacts` returns early when `AerialSettings.enabled` is off. Add the live
   `Terminal` end cells CordBuilder draws as contacts (the end cell only), exempt the pawn whose construction job targets the
   blueprint or frame joining that end, and replace the on/off `fallenWireShock` with None / Only downed lines / All, default
   All, so floor ends bite with the aerial master off. The re-string exemption keys on the span the job targets, never on the
   job type. Leaves `floor_end_shocks_crossers`, `shock_reach_setting`, `fallen_wire_shocks_crossers`.

## Order

1. `cord_shape_variation_probe` (instrument, first; item `GSS_SHAPE_PROBE_MEASURE_NO_TWO_ALIKE`): a bridge read of the
   sampled curve per cord edge and an offline pairwise distance table per length class. `cords_never_repeat` waits on it.
2. The owed Modern strip change.
3. Scene entry points (item `GSS_SCENES_BUILD_EVERY_CORD_A_FOIL`): every acceptance, interaction and exploration scene in
   `scenes.json` as a named `scene_<id>` in `src/RimMandrake/GimmeSomeSlack/validation.py` (the walk in
   `northstar/gss_playtest_runner.py`), each with its asserted start, its control and a scene-begin snapshot restore. The
   stage 0 audit found row-based checks with controls only for M14, M19n, theft no-witness, the dive ring and setting
   restores. New controls: never-powered cut (`sc_cut_ends`), planted cross-net cord and adjacent-feed pump
   (`sc_true_to_grid`, his 2026-10-16 phantom case), 2-way bend (`sc_junction_strips`), skipped rebuild
   (`sc_rewire_cost`), unregistered patch (`sc_settings`). The two showcase stagings (`workshop_floor`, `yard_of_masts`)
   hold for his review (`owner_review`).
4. The walk `walk_scavenger_base` on his full list, through Relentless's game_prove lane.

## Proof debt carried from stage 2

- `cost_partial`: the lone-rebuild case (`GSS_SLICE_FIX_LONE_REBUILD_HITS_140MS`, verify partial) is `sc_rewire_cost`,
  lone and burst actions read separately, bar 20 ms (the floor's tick ceiling).
- `switches_partial`: keepWiresOnGravship, cutWiresOnOwnerChange, dripLoops and slideUnder flip in `sc_settings`;
  keepWiresOnGravship also in `sc_gravship` (`GSS_SWITCHES_PROVE_LAST_FOUR_STANDING`).
- `no_repeat_unmeasured`: the instrument above plus a judge agent predicting his eye.

- Coverage-judge pass (rm-coverage-judge-1793952643, 2026-11-06): new acceptance scenes `sc_owner_change`, `sc_fuel_ignition`; `sc_statics_new_game` is now acceptance with a filled-state control; controls rebuilt for `sc_no_repeat` (planted identical curves on distinct seeds), `sc_four_looks` (grayscale judge plus a hue-shifted copy), `sc_spans` (redrawn at Pawn altitude), `sc_fallen_span` (draw suppressed), `sc_gravship` (pre-flight cords fed to the landed read, throwaway save restore); `sc_walk` reads memory, save size, frame time and master off/on. All entry points ride `GSS_SCENES_BUILD_EVERY_CORD_A_FOIL`.

## Reuse

`validation.py` SITE prep and OFF_SITE_RECTS, `validation_aerial.py` four_switches_block, theft_catch and flips_block,
`validation_style.py` s9_runs and s12 style reads, `CordAudit.cs` arm checks, SliceWindow's timer. Captures through
`human_review.py`.

## Risks

- The fixer exemption passes vacuously if the re-stringer's path never crosses the sparking cell: `sc_shock` asserts the
  crossing.
- An exemption keyed on the job type (any re-stringer, any constructor) passes a scene that only uses the assigned fixer:
  `sc_shock`, `sc_shock_restring` and `sc_floor_end_shock` each route a pawn on the same job type for a different target
  across the live end and expect a shock.
- The load path initialises statics differently from a new game: `sc_statics_new_game` reaches a game both ways.
- A connectivity read on the conduit graph would pass a lying drawing: `sc_true_to_grid` reads the drawn cords.
- Gravship flight on a quicktest is unreliable: `sc_gravship` is live_minimal.

## Showcases

`workshop_floor` (7 new, floor-end shock added) and `yard_of_masts` (5 new), overlap 0; the rest by their own scenes (`coverage_rest`). Showcase 1
is the workshop floor, his pick by card 2026-11-05 (`d_flagship`, OWNER:1793950666234031543).

## Exam notes

- Stage 4 return (run rm-role-designer-1793953900): both Readers accepted a cut with an unpowered end sparking, because the
  old red rejected "both ends sparking", which his root allows when each side has its own source.
  `cut_live_and_dead_ends` now rejects an end cut off from all power that sparks, or a powered end drawn dead, and
  `sc_cut_ends` adds a far-side battery run. The next exam's control removes a leaf nothing else backs up
  (`statics_clear_between_games` or `cut_live_and_dead_ends`), not `drawing_true_to_grid`, which his 2026-10-23 words and
  the walk's red also cover.

## Entry points added 2026-11-13 (coverage gaps)

`scene_floor_end_shock` and `scene_shock_reach` in `src/RimMandrake/GimmeSomeSlack/validation.py`, plus the widened
`scene_shock`, `scene_shock_restring` control, `scene_statics_new_game` load path, `scene_settings` lamp/patch-map/power-pole
reads, `scene_restring` grounded and jump-to reads and `scene_spans` lamp mast, all under `GSS_SCENES_BUILD_EVERY_CORD_A_FOIL`.

## offline simulation

0.3.0 (2026-11-30): **yes.** The launch rule and the fallen-wire shape have more cases than a live flight or a still
picture can show, and a flight is slow.
- Form: the shipped C# (the one `AerialMath.PlanRemoval` that the take-off and the new launch warning share, and the shipped
  fallen-wire shape) against a fake map and game, in the mod's C# SelfTest (`selftest_gimmesomeslack.py`), and the shipped
  settings against saved values (`selftest_gss_settings_sweep.py`).
- Varied: where each anchor stands (aboard, on the ground), each span up or cut, both keep-wires values, the warning and shock
  switches on and off, saved settings with each old shock reach; for the shape, open and blocked ground, wire lengths,
  directions, strand counts and shape seeds; the shock cells against the drawn cells, live and dead ends, and the colonist
  re-stringing that wire.
- Left out: the real launch dialog, the drawn cable at play zoom and the map transfer at launch. One dialog scene (cancelled,
  no flight), one look at a fallen wire, and one flight (keep wires on) read those.

0.4.0 (2026-12-06): **yes.** Retract eligibility, wire-job states, zap outcomes across body classes, shock-floor power draw,
liquid reach fill, conductivity contract defaults and Ignition wind lean are state machines and tables of cases that a live
scene can sample but cannot sweep.
- Form: the shipped C# in the mod's SelfTest (`selftest_gimmesomeslack.py`) against a fake map, fake clock, fake nets, fake
  bodies and fixture defs, plus the settings sweep (`selftest_gss_settings_sweep.py`).
- Varied: retract partner states (standing, out of reach, gone, another map); wire-order states (planned, working, done,
  cancelled) and power flow; zap outcomes across body class (human, person-sized animal, very large animal, mechanoid),
  weak/healthy heart, already-downed and every faction; shock-floor live/dead/drained states; liquid reach fill over terrain
  grids of `None`/`Weak`/`Water`/`Strong` conductivity, mixed pools, source kinds and power cut; contract fixtures (declared,
  water default, burnable non-water default, malformed diagnostic); Ignition wind vectors and calm; all new switches on/off.
- Left out: real pawns running jobs, real stun/EMP states, drawn shock floor and liquid crackle at play zoom, real pathing
  round live floor/water, and live Ignition wind. Five dense live scenes read those (no scene stages a raid).

Early look: 0.4.0 (a shock floor patch in each look live and dead, a planned wire beside a strung one, a pole with broken wires waiting to be retracted, and a pond with a live wire crackling)
