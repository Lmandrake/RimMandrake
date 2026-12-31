# RimStarWars: Garments. The dress of the Rakatan

Thirteen garments and three hairstyles for one people. Everyone alive calls them the Forsaken; only a Rakata or a scholar says "Rakata" (`design/truestore/deep_history.md`, "One people, two names"). Mandrake, Dec 30 2026: "Looks like you didn't want to think about how a Rakatan would even wear a helmet?" He then sent pictures by other artists; they gave ideas, and every drawing, name, number and line of text here is ours. The list of his pictures is in `design/RimStarWars/canon_references/rakata/description.md`.

## The head decides

- The skull is a cone that leans back, and the eyes stand on stalks at both sides. No hat of a man sits there, so each piece is painted to the measure of that head and of the lean body under it (`src/RimMandrake/Utils/clothes/rakatan.py`).
- What is made for this head goes on nobody else: `MadeForTheRakatan` asks for the gene `RSW_RakatanHead` and the thin body. There is no switch for it, because there is no picture of these clothes on another body.
- The war helm is the closed helmet of this head. While it is in the game, a Rakatan puts on no closed or airtight helmet that was made for a man (`MadeForHeads` in the mod Painted Clothes). The war helm keeps the vacuum out as well as a marine helmet does.

## The garments

The numbers start from the garment of the game in the last column and wait for the balance pass.

| garment | def | layer; covers | its one effect | who wears it | can be made | number near |
|---|---|---|---|---|---|---|
| Circlet | `RSW_RakatanCirclet` | Head; top of the head | people listen: social impact +10 % | captains, some of the people | yes | coronet |
| Hood | `RSW_RakatanHood` | Head; top of the head | light armour, warm | soldiers, some of the people | yes | tuque and simple helmet, between |
| Crown of rank | `RSW_RakatanCrown` | Head; top of the head | social impact +20 % | rulers | no | crown |
| War helm | `RSW_RakatanWarHelm` | Head and eyes; the whole head | armour, vacuum | soldiers, seldom; special units | no | marine helmet |
| Breather | `RSW_RakatanBreather` | Head; top of the head, eyes, mouth | keeps tox gas out | soldiers | yes | gas mask |
| Tall collar | `RSW_RakatanTallCollar` | Over the shoulders; neck | social impact +5 % | some of the people | yes | none |
| Cowl | `RSW_RakatanCowl` | Over the shoulders; neck | cool in the sun, warm at night | some of the people, soldiers | yes | none |
| Throat rings | `RSW_RakatanThroatRings` | Throat; neck | armour for the neck | some of the people, soldiers | yes | flak vest, by weight |
| Warrior's dress | `RSW_RakatanTunic` | Middle and Shell; torso, neck, shoulders, arms, legs | light armour, warm | soldiers and the people | yes | duster |
| Gown of rank | `RSW_RakatanGown` | Middle and Shell; as the dress | social impact +10 % | rulers | yes | prestige robe |
| Battle plate | `RSW_RakatanBattlePlate` | Middle and Shell; as the dress | heavy armour; slower | soldiers, seldom; special units | no | marine armour |
| Warlord's harness | `RSW_RakatanWarlordHarness` | Middle and Shell; as the dress | armour | captains | no | recon armour |
| Field leathers | `RSW_RakatanFieldLeathers` | Middle and Shell; torso, neck, shoulders, legs | light and cheap | the poorest, soldiers | yes | tribalwear |

"Throat" is one new layer, `RSW_Throat`, over a coat and under what lies over the shoulders. From behind, coats of this dress are drawn over the head and under the hair (layer 54, and the throat rings 58), so that long hair (62) falls over the cape: one step apart the game drew a piece of the collar over the hair; the hair goes into the tall collar and the cowl and does not come out below them (`TucksHair`), and the warlord's harness and the field leathers show there a second cut, because their spikes, stiff shoulders and neck pieces stood out past them (`UnderCollars`, made by `rakatan.py under_collar`). The tall collar also stands over the head from the side, because we look at its near half. The hair falls over the band of the circlet (layer 57).

No coat of another people goes over a coat of theirs: their wide stiff shoulders stood out behind a parka. The cowl from behind has no far rim and no dark hole; the head comes up out of it.

No garment here paints an arm, a sleeve, a glove or a guard for the forearm: nobody in this game has arms, and they hung beside the body like things tied to it. From the side the capes fall over the flank instead.

The war helm, the battle plate, the harness and the crown cannot be made: those who knew how are dead. They come with the sleepers who wear them.

## Who comes dressed so

- The Rakatan of the mod StarWarsRaces: `Patches/RSW_ForsakenDress.xml`.
- The Forsaken sleepers of the campaign, soldier, captain, special unit, sentinel and executioner: `src/RimUtinni/UtinniPatches/Patches/AncientsWearForsakenDress.xml`.
- The Forsaken lord, one of the first Rakatan (`StarWarsRaces`: `RSW_ForsakenLord`), comes in the gown and the crown. One lies asleep in the War Lab, north of the reactor core, in a casket that wakes him as an enemy. What a crew may do with one that wakes, beside fighting, is open (`design/truestore/deep_history.md`). The crown cannot be made.
- The switch "Strangers arrive in these clothes" stops all of it.

## Hair

Some Rakatan have hair, about one in three; the share stands in the gene `RSW_RakatanHair` of the mod StarWarsRaces, with a switch. It is black, grows from behind the crown and leaves the front of the cone bare. Three hairstyles: long strands, a bound tail, a mane. No hairstyle of a man goes on that head, and these go on no other. The hood, the breather, the crown and the war helm take all hair in (`src/RimMandrake/PaintedClothes/README.md`).
