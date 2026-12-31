# RimMandrake Painted Clothes

What people wear, painted. Only pictures change: no def, no stat, nothing in a save.

| part | what it does | code |
|---|---|---|
| Painted clothes | each worn garment, headgear and pack of the base game and the five expansions shows our picture, dyed by its stuff and colour | `Source/RM_Wardrobe.cs`; pictures in `Textures/RM_PaintedClothes`, listed in `worn_looks.json` |
| Black lines off, an offer | the worn garments of a mod to which the player said yes lose their black outline; inner lines become folds and the flat colour gets a round shade. It ships off for every mod | `Source/RM_Unline.cs`; Python twin `../Utils/clothes/unline.py`; the question `Source/RM_OutlineOffer.cs`; the answers `Source/RM_OutlineAnswers.cs` |
| The figure under the clothes | rules for every garment of every mod: the painted woman and the painted thin person of the mod Faces are drawn wider with all that they wear; a closed helmet hides the head under it | `Source/RM_Figure.cs` |
| Heads and hats | which picture of a hat a head gets, who may move it, and which head refuses it | `Source/RM_Heads.cs`; the rules in plain values `Source/RM_HeadRules.cs` |
| Hair under a hat | hair is drawn below every hat and helmet, pressed under its shell | `Source/RM_HairUnderHat.cs`; the arithmetic `Source/RM_HairPress.cs` |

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
  `OnSnouts/` holds the closed helmets of the game with dark glass in their opening (`GLASS` in `hats.py`): a head with `noMasks` wears that picture and is not drawn under it. It also holds a garment of the body where such a head needs its own cut (the plain shirt on the fat body): that picture wins over the one for the painted people.
- A hat that was painted for the head is moved by nobody: `Heads` also stops the mod Faces, whose own shift of hats came on top of ours and let them float over a Gamorrean.
- A head on which no hat can sit well refuses it (switch `A hat needs a head that it can sit on`): `noHats` takes only helmets that shut the whole head in, collars, and what keeps
  a person alive in a vacuum; `noMasks` refuses a garment with the extension `OverTheMouth`. The menu of a right click gives the reason.
- **There is one way for hair under headgear**, for every hairstyle and every hat of any mod, on every person: `HairPress` measures the pictures of the hats on the head and moves the hair of the
  whole hairstyle, row by row, inside the shell above the rim and close to the neck below it. No picture is made for a hairstyle or a hat, and none is needed: a new hat is right when its picture lies right
  on the head. A closed helmet lets only long hair out, at the nape; where its shell ends above the nape, the skull keeps its hair. Headgear made for one head only (`MadeForHeads`)
  takes all hair in: on a long neck, what came out below its hem looked like a fringe sewn to it. Headgear that leaves the crown bare (a band, a coronet, a mask) leaves the hair as it is. The mod Faces had a node of its own
  for this; it stays silent while the switch `Hair shows below a hat` is on. At most 600 pictures are kept in memory. To look at it without the game: `../Utils/clothes/hair_under_hats.py`.
- Hair goes into a stiff collar or a cowl and does not come out below it (`HairPress.Tucked`): the garment says so with `<li Class="RimMandrake.PaintedClothes.TucksHair" MayRequire="mandrake.rm.paintedclothes" />`.
  The front view stays as it is. The program finds the edge of the cloth in its picture, by the head offset of the body and the width of the head type (`HeadShape`).
- A robe that has the whole head in it (`FullHead`, the burka) must fit the head like a hat.
- The width of the woman and of the thin person is a factor at the time of drawing (`Figure`: about a third), not a change of a picture; a garment cut for the game's own woman gets a part of it.
  A head type can ask the same for a lean body under a great head (`bodyFront`, `bodySide` of `HeadShape`): the Rakatan does, because his neck was a stalk under his cone.
  Each of these rules has a switch in the Mod Settings.
- How the pictures are made: `../Utils/clothes/README.md`.

Tests: `selftest_painted_clothes.py` (the program), `selftest_clothes_regressions.py` (the rules of heads and hats among them), `../Utils/clothes/selftest_every_garment_picture.py` (no garment of any mod of ours lacks a picture), `selftest_painted_clothes.py --pictures` (every picture and mask), `../Utils/clothes/selftest_hair_under_hats.py` (big, long and short hair under every hat).
`Source/RM_ClothesStage.cs` dresses people for a live test through the bridge.

## Seen and not mended

Judged on the film of Dec 31 2026; each needs the picture painted again, not a repair by program.

- From the side the plain shirt on a fat man ends in front in a flat shelf with a square corner. Letting it fall bares his chest under the chin (it was tried); a head with a snout has the falling cut.
- From the side a sliver of skin shows at the front of the neck of the plain shirt on a woman under an open helmet with a chin bar.
