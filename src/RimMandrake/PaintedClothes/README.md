# RimMandrake Painted Clothes

What people wear, painted. Only pictures change: no def, no stat, nothing in a save.

| part | what it does | code |
|---|---|---|
| Painted clothes | each worn garment, headgear and pack of the base game and the five expansions shows our picture, dyed by its stuff and colour | `Source/RM_Wardrobe.cs`; pictures in `Textures/RM_PaintedClothes`, listed in `worn_looks.json` |
| Black lines off, an offer | the worn garments of a mod to which the player said yes lose their black outline; inner lines become folds and the flat colour gets a round shade. It ships off for every mod | `Source/RM_Unline.cs`; Python twin `../Utils/clothes/unline.py`; the question `Source/RM_OutlineOffer.cs`; the answers `Source/RM_OutlineAnswers.cs` |
| The figure under the clothes | rules for every garment of every mod: the painted woman and the painted thin person of the mod Faces are drawn wider with all that they wear; a closed helmet hides the head under it | `Source/RM_Figure.cs` |
| Heads and hats | which picture of a hat a head gets, who may move it, and which head refuses it | `Source/RM_Heads.cs`; the rules in plain values `Source/RM_HeadRules.cs` |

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
- A helmet that shuts the whole head in says so in its def: `<li Class="RimMandrake.PaintedClothes.ClosedHelmet" MayRequire="mandrake.rm.paintedclothes" />`
  under `modExtensions`. The head, the ears, the snout and the long skull under it are then not drawn. A helmet that leaves the face open must not have it.
- **A hat fits a head by the marks of the head** (chin, brow, crown), never by a lift. A head type says what a hat must know of it with the extension `HeadShape`:
  `highEyes`, `highBrows`, `manlikeChin`, `noMasks`, `noHats`, and `up` and `madeForIt` for hats that nobody painted for it. A head of the game without the extension has the
  chin of a man. RimStarWars: Races marks all its heads in one patch (`RSW_HeadShapes.xml`).
- A hat comes in up to six pictures, one for each kind of head; `../Utils/clothes/hats.py` makes them. Only a head with the chin of a man gets a strap or a chin bar (`OnManChins/`).
  `OnHighBrows/` and `OnPaintedBodies/` stand clear of high eyes. The plain path has no chin piece.
- A hat that was painted for the head is moved by nobody: `Heads` also stops the mod Faces, whose own shift of hats came on top of ours and let them float over a Gamorrean.
- A head on which no hat can sit well refuses it (switch `A hat needs a head that it can sit on`): `noHats` takes only helmets that shut the whole head in, collars, and what keeps
  a person alive in a vacuum; `noMasks` refuses a garment with the extension `OverTheMouth`. The menu of a right click gives the reason.
- The width of the woman and of the thin person is a factor at the time of drawing (`Figure`: about a third), not a change of a picture; a garment cut for the game's own woman gets a part of it.
  A head type can ask the same for a lean body under a great head (`bodyFront`, `bodySide` of `HeadShape`): the Rakatan does, because his neck was a stalk under his cone.
  Each of these rules has a switch in the Mod Settings.
- How the pictures are made: `../Utils/clothes/README.md`.

Tests: `selftest_painted_clothes.py` (the program), `selftest_clothes_regressions.py` (the rules of heads and hats among them), `../Utils/clothes/selftest_every_garment_picture.py` (no garment of any mod of ours lacks a picture), `selftest_painted_clothes.py --pictures` (every picture and mask).
`Source/RM_ClothesStage.cs` dresses people for a live test through the bridge.
