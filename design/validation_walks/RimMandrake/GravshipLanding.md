# RimMandrake: Gravship Landing — validation walk
subject: src/RimMandrake/GravshipLanding  (packageId `mandrake.rm.gravshiplanding`)
deps: `brrainz.harmony`, `Ludeon.RimWorld.Odyssey` (modDependencies)
list: standalone Harmony mod; ships no defs
status-hint: run live 2026-12-25 on Steve2: modcheck 23 of 23 rows (landing_rule and arrival_map_reveal again on Steve3 on the build of c98cf4a16e9, 13 of 13), `prove_landing_crush.py --live --cutscene` 19 of 19 with and without Vanilla Gravship Expanded

Sources: `src/RimMandrake/GravshipLanding/About/About.xml` description, `Source/GravshipLandingMod.cs`, `Source/Patch_GenStep_GravshipMarker.cs`, `Source/Patches_LandingRule.cs`; design: `design/Jawa/worldbuilding/gravship_landing_relaxation.md`.

## must be true
- The ship crushes machines, walls, chunks, small trees and boulders under its hull; mountain rock, lava and a trunk over the size limit refuse; the switch off gives the base game's refusal back; the crush leaves nothing. → landing_rule (all components); the whole rule with a real flight: `src/RimMandrake/GravshipLanding/prove_landing_crush.py`
- A blocked thruster still gives range while "Thrusters are never blocked" is on. → landing_rule.thruster_gate_attached; prove_landing_crush.py row `thruster_open`
- The mod ships no defs and a bogus def name reads notFound (the probe can say absent). → defs_resolve.control_probe_can_say_absent
- Each Mod Setting round-trips get/set/get/restore. → settings_roundtrip
- The reveal postfix is attached to `GenStep_GravshipMarker.Generate` by `mandrake.rm.gravshiplanding`, after vanilla's marker step. → reveal_gate_armed.postfix_attached_to_gravship_marker_generate
- On a gravship-arrival map every OUTDOOR (unroofed) fogged cell is unfogged before the landing picker appears. → arrival_map_reveal.outdoor_cells_unfogged_on_arrival_map (ProofReveal: shipped RevealIfArrival on a staged fogged rect + walled roofed room; a real arrival-generated map stays unreached)
- Roofed interiors (mountains, sealed rooms, dungeons) stay fogged. → arrival_map_reveal.roofed_interiors_stay_fogged (ProofReveal: shipped RevealIfArrival on a staged fogged rect + walled roofed room; a real arrival-generated map stays unreached)
- With the setting off the map is vanilla: only the flood-fill from the reserved landing spot is unfogged. → arrival_map_reveal.toggle_off_leaves_vanilla_fog (ProofReveal: shipped RevealIfArrival on a staged fogged rect + walled roofed room; a real arrival-generated map stays unreached)
- No effect on a non-arrival map (`parms.gravship == null`) or without Odyssey. → arrival_map_reveal.non_arrival_map_is_a_no_op (ProofReveal arrival=false); Odyssey-absent is not a supported configuration (all DLC assumed)

## the walk
1. [D] `jawa/get_defs` on a control name reads notFound   # defs_resolve
2. [D] `jawa/mod_settings_field` get/set/get/restore on `GravshipLandingSettings`   # settings_roundtrip
3. [D] `jawa/harmony_patches GenStep_GravshipMarker.Generate`: postfix `Postfix`, owner `mandrake.rm.gravshiplanding`   # reveal_gate_armed
4. [B] gravship-arrival map fog counts   # arrival_map_reveal via GravshipLandingProof.ProofReveal (+ non_arrival_map_is_a_no_op)

5. [B] the landing rule on staged ground through the base game's own gate   # landing_rule via GravshipLandingProof.ProofLandingRule

## north star
state: DRAFT
validated-hash:

No owner north-star bars are drafted for this mod yet.

## anti-guessing notes
RULED OUT: "the Harmony id string proves the patch attached" — PatchAll can succeed on the assembly and the target still be missing; reveal_gate_armed reads the live patch list.
RULED OUT: "the dependency-free settings round trip proves the reveal" — it proves the field; the effect needs an arrival map (UNMEASURED).
