A RimWorld 1.6 pawn that is off camera has no render nodes after any SetAnimation, so a probe of its selected frame or graphic reads nothing for as long as it stays unseen: PawnRenderTree.SetDirty empties nodesByTag, and only a draw rebuilds it (DynamicDrawManager runs EnsureInitialized only for things inside the view rect + 1). Read a missing node as unavailable, never as a wrong frame, and record whether the pawn was in view (pawn.anim.in_view).
item: RIMMANDRAKE_CLASSIFY_FLIGHT_FRAME_GAPS_OFF_CAMERA
home: design/specs/2026-11-24-flight-frames/boundary.md
