# RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_THIN_BODY_SOIL

## Problem
In Ignition's walk look arrival 1 Run 13 (`design/concepts/Ignition/version/walk_brief/walk_look_arrival_1.json`, capture folder `/mnt/d/ClaudeWork/rimmandrake/showings/walk_look_Ignition_20261216_171444_rm_walk_look_ignition_1797470076`, save `IGNITION_0.2.0_WALK_REBUILT_20261216_171800.rws`, map 1 `200x200`, frozen tick `1357`), pass 3 (1 of 3 passes; passes 1 and 2 read both stations CLEAN) flagged two unmodified vanilla RimWorld rendering facts as mod defects:

1. **Station 8 Foam path [1 of 3: pass 3]** — tile `look/08_Foam_path/t02_x177_z52.png` (cells `181,52,4,3`):
   - Judge claim: "Greg's pale-green body at the left of the picture is drawn tilted about 15-20 degrees under his head, foot swung east, so the standing colonist leans instead of standing upright."
   - Evidence from save XML (`IGNITION_0.2.0_WALK_REBUILT_20261216_171800.rws`) and vanilla Core textures:
     - Greg (`Human44874`, `pos=(181, 52)`, `rot=3` West) is completely stationary: `pather.moving=False`, `lastMovedTick=1146` (stationary for 211 ticks before frozen tick `1357`), `curJob=Wait`, `story/bodyType=Thin`, wearing vanilla `Apparel_BasicShirt` (Synthread) and `Apparel_Pants`.
     - Ignition has zero Harmony patches on `PawnRenderer`, `BodyAngle`, or `PawnWiggler`.
     - Unmodified vanilla RimWorld 1.7 texture `/mnt/d/ClaudeWork/rimmandrake/vanilla17/bundle_textures/ludeon.rimworld.core/textures/Things/Pawn/Humanlike/Apparel/ShirtBasic/ShirtBasic_Thin_east.png` (horizontally flipped for West `rot=3`) is drawn with a built-in ~15-20 degree slanted torso silhouette whose bottom swings backward (east when facing west) under the head.

2. **Station 1 Whole fire [1 of 3: pass 3]** — tile `look/01_Whole_fire/t07_x149_z10.png` (cells `149,13,4,3`):
   - Judge claim: "The pale ash streak along z15 is bright over x149..151, then drops to a much fainter wash beyond a straight upright line at about x151.8, so the ash deposit visibly turns faint on a hard line instead of thinning out smoothly as it drifts east."
   - Evidence from save XML `ashDepthDeflate` and pixel measurements on `t07_x149_z10.png`:
     - Saved `ashDepth` along `z=15`: `x=149: 0.1953, x=150: 0.0961, x=151: 0.0617, x=152: 0.0366, x=153: 0.0223` (`RM_AshCoverLook.ShapeBoundary` stays linear across `x=152.0` between covered cells: `CoverOpacity` `0.420` at `x=151`, `0.372` at `x=152.0`, `0.323` at `x=152`).
     - Luminance delta (`z15 ash - bare soil`) in `t07_x149_z10.png` is smooth across `x=151.6..152.6` (`+10.4, +7.8, +9.9, +9.5, +9.4, +9.6`).
     - Meanwhile, on bare soil above and below the ash (`z=14` and `z=16`, where `ashDepth <= 0.024 < 0.03` so Ignition draws zero pixels), per-column pixel standard deviation (soil grain coarseness) jumps nearly 2x right across `x=151.8` (`4.76` at `x=151.4`, `5.00` at `x=151.6`, `6.84` at `x=151.8`, `8.84` at `x=152.0`) — the exact vanilla `Terrain/Surfaces/Soil.png` vertical grain seam at `soil_x = 499.3/1024` documented in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_EMBERS_AND_SOIL_SEAM`. Alpha-blending a faint translucent ash wash over a 2x coarser/darker-speckled soil band optically makes the wash look slightly fainter right across the vanilla soil grain seam without any cutoff in the ash mesh.

## Proposed fix
Extend `BRIEF` in `src/RimMandrake/rimflow/walk_look.py` (and `design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md` + `src/RimMandrake/rimflow/selftest_walk_look.py`) to note:
1. Vanilla RimWorld's `Thin` body type side-view art (`ShirtBasic_Thin_east.png` / flipped West) naturally leans ~15-20 degrees backward under the head when a colonist stands facing east or west; a stationary `Thin`-body colonist with that slanted side silhouette is ordinary vanilla RimWorld art, never a leaning-body defect.
2. When a faint translucent ash or haze wash crosses vanilla `Soil.png`'s vertical grain seam (where the underlying bare soil switches from smoother to coarser speckled texture along the same vertical line above and below the patch), the optical contrast drop over the coarser soil is vanilla terrain grain, not a hard ash cutoff unless the patch stops cleanly to bare ground on the line.

## Acceptance test
`python3 src/RimMandrake/rimflow/selftest_walk_look.py` (with a new case verifying `BRIEF` mentions `ShirtBasic_Thin_east` / Thin-body side lean and translucent wash over `Soil.png` coarseness transitions, red before and green after) and outcome check `path-has:src/RimMandrake/rimflow/walk_look.py::ShirtBasic_Thin_east`.
