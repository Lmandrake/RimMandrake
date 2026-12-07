# SOORRAK_REPAIR_EAST_TIP_SHEARS_NEAR_LEGS

## state on 2026-12-05 (the Conductor's update of old tickets, item RIMMANDRAKE_UPDATE_HELD_GAME_TICKETS_BEFORE_THE_PAUSE_LIFTS)

This is art work, and a hold on a mod does not hold its art (CLAUDE.md §Art: "A hold on a mod does not hold its art";
on a held mod, use `art install` for pictures). Its wait on the Stillsand hold was wrong and is lifted. The run of
2026-11-27 read the re-bake as "a build of Stillsand art, held by the owner"; that reading predates the rule and is
void. A re-bake changes the art tool's input `src/RimMandrake/Utils/art/flyer_cutout_sets/Soorrak.json` and makes new
pictures. It changes no Stillsand def, no DLL and no test, and it needs no game.

The fault stands. The delegated judge of 2026-11-27 (`infrastructure/state/delegated/2026-11-27/RM_Soorrak_Flying_east.json`)
gave the live east frame 3 (`1275c4d9661f`) KEEP only because an owner keep protected it, and named the flaw: the
lowest wing tip is a thin stretched sliver that ends in a detached-looking stub, plain at full size and under the
owner's zoom. That keep (`f47e6f1f71f7`) was a recording mistake and was released at 6ea49557f3, so the frame is not
his kept art and its replacement is not one of his five acts.

## spec

1. A builder re-bakes the east frames with the legs protected (out of the distance map, or the 0.20 silhouette floor),
   in a candidate set under `src/RimMandrake/Utils/art/flyer_cutout_sets/candidates/`.
2. `python3 src/RimMandrake/Utils/art/flyer_gate.py flipbook Soorrak` exits 0 on the candidate before anyone sees it.
3. A fresh judge that did not make the bake compares the candidate's frame 3 with the live frame 3 against
   `design/RimMandrake/art_judge_brief.md`. A judge never judges its own bake.
4. On the judge's KEEP for the candidate, install it with `art install` only.

Never capture images of flight in the live game and never live-test flight: the flip-book frames are offline pictures.

## criteria

Acceptance test: `python3 src/RimMandrake/Utils/art/flyer_gate.py flipbook Soorrak` exits 0 on the installed set, and a
delegated judge verdict under `infrastructure/state/delegated/<date>/` gives KEEP to the new east frame 3.

## refs
file: src/RimMandrake/Utils/art/flyer_cutout_sets/Soorrak.json
file: src/RimMandrake/Utils/art/flyer_gate.py
file: infrastructure/state/delegated/2026-11-27/RM_Soorrak_Flying_east.json
