jawa/gravship_land with skipCutscene=false: the ship does come down, but jawa/gravship_status keeps landingConfirmationPending true for good, because only the game's own Confirm button clears the marker field. Wait for engineCount 1 with cutsceneInProgress false, never for the pending flag to clear (Steve2, 2026-12-24).

jawa/gravship_land skipCutscene=false calls marker.BeginLanding but leaves WorldComponent_GravshipController.landingMarker set, so after a good landing the prompt stays and jawa/gravship_status still reads landingConfirmationPending=true (Steve2, 2026-12-25). The game's button nulls that field after BeginLanding. Press the real button's path with GravshipLandingProof.PressConfirm, as prove_landing_crush.py --cutscene does, or null the field in JawaBenchGravshipTools.cs with the next companion change: a companion change alone makes all six games' companions read OLD.
item: NONE
home: skills/rimbridge/SKILL.md
