A handoff that deletes a MapComponent (or any class a save stores by Class=) from one mod breaks every older save: loading logs 'Can't load abstract class Verse.MapComponent'. Map the retired class name in a BackCompatibility.GetBackCompatibleType postfix to an inert component that removes itself after load (Ignition RM_IgnitionSave.cs RM_RetiredClasses), in the same change as the removal (Ignition visit 1, 2026-12-11: three such classes).
item: RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_VISIT_ONE_RUN_TWO
home: skills/rimworld-modding
