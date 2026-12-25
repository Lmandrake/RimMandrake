Pawn.ExitMap tells the lord first and despawns the pawn afterwards: whatever closes when the lord ends still sees the last raider as spawned, and a carried colonist as not yet kidnapped. Note the leaving in a prefix on Pawn.ExitMap (Aftermath closed each rout by its last raider as Stalemate until a live scene asked; HanSolo 1e3afc950). In a staged test, carryTracker.TryStartCarry(pawn) does not lift a spawned pawn and says nothing, so the scene fails for its own reason: use TryStartCarry(pawn, 1, false) and print CarriedThing.
item: NONE
home: skills/rimworld-modding
