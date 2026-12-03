# Work bundle WB-cause-RIMMANDRAKE-REPAIR-FLIGHT-SCENE-COULD-NOT-LOOK-TWICE-BEFORE-NEXT-SITTING-20261203-204855

State after the only group (2026-12-03).

| ticket | class | outcome | commits |
|---|---|---|---|
| RIMMANDRAKE_CLASSIFY_FLIGHT_FRAME_GAPS_OFF_CAMERA | REAL | fixed; closing | 31267aa7b09 (probe + judge + scene tracks), b723423852e (polish), 67f74bd8a41 (fresh reader's repair), 475efc99a6f + 0cbc1a3b4f9 (build.py compiles a named game against its own install) |

- Cause (RimWorld 1.6 source): SetAnimation -> PawnRenderTree.SetDirty empties nodesByTag; only a draw rebuilds it, and
  DynamicDrawManager draws only things in the view rect + 1. An off-camera flyer has no body node; the old probe read "".
- Probe now reads `unbound` for a missing body node; new `pawn.anim.in_view`; the judge skips unavailable ticks and needs
  one whole loop seen to pass; `scene_cond.flight` records in_view and pawn.pos x/z.
- Companion deployed to ArchSmall (FRESH against origin/main). ArchBig is held (Steam 1.7).
- Live: UNRUN. The deciding reading is the owner-present sitting (FLYERFRAMES_PROVE_JOINT_SESSION) on ArchSmall.
