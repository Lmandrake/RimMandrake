# RIMMANDRAKE_SHOW_IGNITION_PLUME_GREY_DOWNWIND_NOT_GLOW

Ignition: a big grass fire's smoke reads as an orange glow over the fire, with little grey plume downwind

Seen in Ignition in-game visit 2 (2026-12-04, ArchSmall, Ignition small list, build e8318eb7; mod source c3c3acdd). In the
capture `whole_fire_whole_fire_P2_turned.png` of both the counting run
(`D:\ClaudeWork\rimmandrake\scratch\scene_runs\20261204T162755_dn_turn_north_ArchSmall_29516`) and the walk run
(`...\20261204T164441_walk_turn_north_ArchSmall_28196`), the bank over the burning grass reads as a bright yellow-orange
glow, and no grey plume is seen drifting north of the fire after the turn. The program reads smoke there: north probes
0.026, 0.065 and 0.010 at P2 (row smoke_follows_P2 PASS). So the smoke exists in the state but is hard to see at the
capture zoom. In the walk run, the broad red-sky pall (sc_red_sun, from +900) also tints the whole map.

This repeats a point of his early look (5:42 AM PST 2026-12-04): "I don't see any smoke at all ... Everything is quite
red, brilliantly glowing ... I can see the smoke now! It's very pale and difficult to see." Visit 1 traced the red
to the map-wide sky (fixed at c98c4c4f). The glow under a local bank (cc57935b, RM_SkyKernel.GroundTint) is by design,
but the downwind plume still reads faint.

## spec

A fresh judge (or his walk at station W1 "Whole fire" of IGNITION_0.1.0_WALK_LABELLED) decides whether the downwind
plume of a big grass fire is readable as smoke at play zoom, against bar plumes ("visible drift and thinning") and the
walk bar whole_fire ("read a turning fire"). On a refusal: the plume's draw alpha or colour downwind of a large fire is
the change, test first.

## verify

Acceptance test: none, a look; the judge's sealed verdict, or his word at the walk, decides it. The live look route on
Archmagi is broken (RIMMANDRAKE_ROUTE_LIVE_LOOK_TO_BRIDGE_FROM_WSL).
