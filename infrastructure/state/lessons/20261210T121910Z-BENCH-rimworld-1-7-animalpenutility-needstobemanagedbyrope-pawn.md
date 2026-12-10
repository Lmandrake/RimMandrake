RimWorld 1.7: AnimalPenUtility.NeedsToBeManagedByRope and Pawn.FenceBlocked are tiny and can be inlined into callers, where a Harmony postfix never runs; patch the larger caller (GetPenAnimalShouldBeTakenTo) too, and remember gates (Building_Door.PawnCanOpen) read FenceBlocked, not ShouldAvoidFences (UtilityCreatures visit 1: commanded roamers stood at their gate, then were roped mid-command).
item: RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_ACCEPTANCE_VISIT_ONE
home: skills/rimworld-modding
