# RimMandrake Painted Clothes

What people wear, painted. Only pictures change: no def, no stat, nothing in a save.

| part | what it does | code |
|---|---|---|
| Painted clothes | each worn garment, headgear and pack of the base game and the five expansions shows our picture, dyed by its stuff and colour | `Source/RM_Wardrobe.cs`; pictures in `Textures/RM_PaintedClothes`, listed in `worn_looks.json` |
| Black lines off | a worn garment of any other mod loses its black outline; its inner lines become folds and its flat colour gets a round shade | `Source/RM_Unline.cs`; Python twin `../Utils/clothes/unline.py` |

- `Textures/RM_PaintedClothes/OnPaintedBodies` holds clothes once more for the painted people of the mod Faces: the garments of
  the woman, the thin and the Hulk for their slimmer torsos, and each hat, helmet and mask that would cover the painted eyes or
  leave the nose out, higher and further forward.
  `PaintedPeople` in `Source/RM_Wardrobe.cs` asks that mod by name who is one.
- Both parts have a switch in the Mod Settings. A player can leave one other mod's clothes as they are.
- The program works on copies in memory. It never writes a file, so it never writes into another mod's folder.
- The program runs on a second thread. A garment shows its own picture for a moment and then the changed one.
- A garment of a mod that replaces a picture of the game keeps that mod's picture: the program takes it, not our painting.
- How the pictures are made: `../Utils/clothes/README.md`.

Tests: `selftest_painted_clothes.py` (the program), `selftest_painted_clothes.py --pictures` (every picture and mask).
`Source/RM_ClothesStage.cs` dresses people for a live test through the bridge.
