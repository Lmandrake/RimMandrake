Name: RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND
Idea: Only water-based liquids (water and the slimes) dampen the ground; oil, chemfuel and astrofuel leave it dry, and the inspect text says which a liquid does.
Bar: A player sees damp, darker ground round a pit of water or of slime and dry ground round a pit of oil or fuel, and each one's inspect text says whether that liquid dampens the ground.
Test: Offline cases, red on the present code: each liquid's def states water-based or not, the pit band and the sheet read that one field, and oil, chemfuel and astrofuel give no damp. One live scene: PASS on the build (damp round the water and slime pits, none round the chemfuel pit, the line in each inspect text) and FAIL on a planted fault (chemfuel marked water-based).
Said-at: 10:30 AM PST 2026-12-12

# Only water-based liquids dampen the ground

Mod: FlowWorks (0.2.0, a fast add)

## His words (the FlowWorks 0.2.0 walk, 2026-12-12, station 25)
"Ooh! I see damp ground around station 25 pit. Nice! We should indicate which of the fluids dampens ground. The
slimes should also do so, but oil, chemfuel, astrofuel should not. Only water-based things."

## The idea, one mechanic
Each liquid says whether it is water-based. A water-based liquid dampens the ground: the darker damp band round a pit
that holds it, and the damp look a spilled sheet of it leaves. A liquid that is not water-based leaves no damp
ground, in either place. The game tells the player which is which.

- Water-based (dampens): water and every water of the mod's waters (salt, acid and the like), and the slimes
  (mucus and each slime liquid).
- Not water-based (never dampens): oil, tar, chemfuel, astrofuel, and each other fuel or oil.
- One field on the liquid's def decides it (one decider for the pit band and the sheet). A liquid that a later mod
  adds states the field; a liquid with no statement stops the load check with its name, not a silent default.
- Tell the player: the inspect text of a liquid's pit, tank or wet square carries one short line, "Dampens the
  ground" or "Does not soak into the ground".

## The one bar (an experience)
A player who fills one pit with water, one with a slime and one with oil, chemfuel or astrofuel sees damp, darker
ground round the first two and dry ground round the third, and the inspect text of each says which it does.
PASS reading: a damp band round the water pit and the slime pit, none round the oil or fuel pit, and the line in
each inspect text. FAIL reading: a damp band round an oil or fuel pit, or none round a slime pit, or no line.

## The station
One new station at the end of the walk map: three pits side by side (water, a slime, chemfuel), each full, with a
colonist beside them. Test now: look at the ground round each pit; click each pit.

## Small
One mechanic, one new bar, no new art (the damp look exists), no change to another bar's check. The damp band he
passed at station 25 keeps its look.

## Offline simulation: yes
Which liquids dampen is a table read; the band's cells are the pit band math that exists. Both are decided offline;
the game is for the look at the station.
