# Annotated facing elevation

Code: `src/RimMandrake/Utils/art/facing_scale_lint.py` and `src/RimMandrake/Utils/art_eval/runner.py` (the facing truth path).
Tests: `src/RimMandrake/Utils/art_eval/selftest_annotated_facing_elevation.py`.
Item: `RIMMANDRAKE_REVIEW_ANNOTATED_FACING_ELEVATION`.

## Accepts

Readable east and north or south PNGs, a camera convention, and a body plan. A ground row is the inclusive claw or body contact row in a particular PNG. The table names the texture file by path suffix and records its SHA-256. Art review also knows the intended texture path and facing when it stages a PNG under another name. A reviewed camera annotation can state elevation without a ground row when a swimmer has no separate feet and its rigid underside is occluded.

## Promises

- **reviewed-rear-uses-claw-row.** The Karrask rear from `12da8c4882e` matches the retained rear review and the ground-row table. Its tail masks the separate-feet signal. Its grounded height and foot position still pass the elevation check. The explicit overhead convention still uses the depth model.
- **staged-rear-uses-claw-row.** Facing truth gives the same result for the reviewed rear under its installed filename or under a staging filename with the same bytes and the correct target texture and facing.
- **stale-or-unrelated-row-is-ignored.** A staging file with changed bytes or a different target keeps the silhouette fallback. A still-visible tail may then produce a height or feet flag.

- **verified-swimmer-camera-uses-elevation.** A picture with a reviewed elevation camera uses the elevation height model even when its flippers produce no separate-feet signal. The annotation is bound to the exact picture hash and target facing; a stale hash, another target, or an explicit topdown call retains the depth-model guard. A camera-only annotation supplies no invented ground row. Test: `t_verified_swimmer_camera_uses_elevation` in `selftest_annotated_facing_elevation.py`.

## Does not survive

An incorrect reviewed ground row or camera annotation can give an incorrect measurement. The hash confirms which PNG the annotation applies to. Reviewers identify the ground contact from the image.

## Evidence

Run `python3 src/RimMandrake/Utils/art_eval/selftest_annotated_facing_elevation.py`. The check reads the Karrask rear review, remeasures the checked-in Karrask files, and calls the art-review facing gate with the resolved camera and plan from that review. It needs no game or model call.
