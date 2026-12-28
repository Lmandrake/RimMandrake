# RimMandrake Painted Clothes

What people wear, painted. Only pictures change: no def, no stat, nothing in a save.

| part | what it does | code |
|---|---|---|
| Painted clothes | each worn garment, headgear and pack of the base game and the five expansions shows our picture, dyed by its stuff and colour | `Source/RM_Wardrobe.cs`; pictures in `Textures/RM_PaintedClothes`, listed in `worn_looks.json` |
| Black lines off, an offer | the worn garments of a mod to which the player said yes lose their black outline; inner lines become folds and the flat colour gets a round shade. It ships off for every mod | `Source/RM_Unline.cs`; Python twin `../Utils/clothes/unline.py`; the question `Source/RM_OutlineOffer.cs`; the answers `Source/RM_OutlineAnswers.cs` |

- `Textures/RM_PaintedClothes/OnPaintedBodies` holds clothes once more for the painted people of the mod Faces: the garments of
  the woman and the thin for their slimmer torsos, those of the average man by the measure of the Hulk's body (he has a neck and low shoulders), and each hat, helmet and mask that would cover the painted eyes or
  leave the nose out, higher and further forward.
  `PaintedPeople` in `Source/RM_Wardrobe.cs` asks that mod by name who is one. Another mod of ours with painted clothes
  (RimStarWars: Garments) ships the same folder with its own paths; its garments then fit the painted people too.
- The first game that is played with clothing mods that nobody has answered for asks one question about all of them together: take the
  outline off, or leave them as drawn. The answer is kept for each mod in the mod settings, not in the save. The question never
  comes back for that mod, and names neither the game nor our own mods. The Mod Settings hold the list of mods with a tick for each.
- The program works on copies in memory. It never writes a file, so it never writes into another mod's folder.
- The program runs on a second thread. A garment shows its own picture for a moment and then the changed one.
- A garment of a mod that replaces a picture of the game keeps that mod's picture, never our painting.
- How the pictures are made: `../Utils/clothes/README.md`.

Tests: `selftest_painted_clothes.py` (the program), `selftest_painted_clothes.py --pictures` (every picture and mask).
`Source/RM_ClothesStage.cs` dresses people for a live test through the bridge.
