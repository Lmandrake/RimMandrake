# RimStarWars: Garments. The design

Twenty-two garments of our own, from the 21 ideas that Mandrake chose on 2026-12-27 (`Transient/biome_ffar/apparello_pick_sheet_2026-12-27.decisions.json`). The ideas are his picks; every drawing, name, number and line of text is ours. Design Version 1.0.0. The thirteen garments of the Rakatan have a page of their own: `DESIGN_RAKATAN.md`.

## Where it lives, and why

- A folder of its own, `src/RimStarWars/Garments`, prefix `RSW_`, package `mandrake.rsw.garments`. It ships as a part of the big mod Star Wars Technology, beside Arms, which holds the clothes that we already have.
- The tier is RimStarWars: a swoop, a slicer and a droid are Star Wars things, and the people who wear these garments are Star Wars peoples. No garment names a place or a person of the campaign, so the tier is not RimUtinni.
- It is not in Painted Clothes, because that mod holds pictures and no def.
- No garment here is a twin of one that we have. The nearest are the engineer's cap (cap, goggles and neck cloth in one), the exchange jacket and two rebreather headbands that show nothing when worn, all in `src/RimStarWars/Armoury`. They stay as they are.

## The rule of the head

His words: "I want people to be able to use head gear AND eye/face gear independently as much as possible."

- A hat or a hood takes the head layer and the top of the head only. Lenses and masks take the layer of the eyes. So any hat goes with any mask, and both show: the mask is drawn under the brim of the hat and over the hair.
- Only two things close the whole head: the brain-link helmet and the swoop rider's cowl.
- The cloth hood over a breathing mask is two garments. Worn together they are the look that he approved.

## The garments

The numbers start from the garment of the game that is named in the last column. All of them wait for the balance pass.

| garment | def | layer; covers | made of | its one effect | who wears it | number near |
|---|---|---|---|---|---|---|
| Coat of bags | `RSW_CoatOfBags` | Shell; torso, neck, shoulders, arms, legs | cloth or leather | carries 20 kg more | travelling traders, Jawa of the Trade Moot | duster |
| Tinker's lenses | `RSW_TinkersLenses` | Eyes; eyes | steel, a component | general labour 8 % faster | mechanics of every people, Homestead repairers | sun goggles |
| Welding mask | `RSW_WeldingMask` | Eyes; eyes and mouth | steel | builds 8 % faster | droid builders, Junker welders | gas mask |
| Work apron | `RSW_WorkApron` | Middle; torso | leather | the clothes under it do not wear out | smiths, cooks, butchers, mechanics | flak vest layer, tribal numbers |
| Sun cap with neck cloth | `RSW_SunCap` | Head; top of the head | cloth or leather | keeps the heat off | moisture farmers and their hands | cowboy hat |
| Armoured long coat | `RSW_ArmouredLongCoat` | Shell; as the duster | cloth or leather, steel | armour | bounty hunters, caravan guards | duster and flak jacket |
| Gun belt with holsters | `RSW_GunBelt` | Belt; waist | leather | guns are ready again 5 % sooner | smugglers, gunmen | a belt of the game |
| Swoop rider's cowl | `RSW_SwoopCowl` | Head and eyes; the whole head | plasteel, cloth | takes blunt blows | swoop gangs, raiders | flak helmet |
| Patterned hood | `RSW_PatternedHood` | Head; top of the head | cloth or leather | warm and shady; the face stays open | Helix field agents, desert travellers | cowboy hat |
| Sealed mask | `RSW_SealedMask` | Eyes; eyes and mouth | steel, a component | keeps poison air out | Helix field agents, prospectors | gas mask |
| Many-eyed headgear | `RSW_ManyEyes` | Eyes; eyes | steel, components | shoots a little straighter | hired killers and spies | sun goggles |
| Scrap mask | `RSW_ScrapMask` | Eyes; eyes and mouth | steel | armour for the face | Junkers | war mask |
| Spiked jacket | `RSW_SpikedJacket` | Shell; torso, neck, shoulders, arms | leather, steel | hits 6 % harder by hand | Junkers, raiders | jacket |
| Scrap shoulder plates | `RSW_ScrapShoulders` | Over the shoulders; shoulders | steel | armour, over anything | Junkers | flak vest, by weight |
| Claw mantle | `RSW_ClawMantle` | Over the shoulders; shoulders | leather | prey notices the wearer 10 % less | hunters, raiders of the wild | cape |
| Robe with a high collar | `RSW_HighCollarRobe` | Shell; as the robe, without the head | cloth or leather | bargains 5 % better | a Hutt's majordomo, a priest | robe |
| Net shirt | `RSW_NetShirt` | Skin; torso | cloth | people take to the wearer 5 % more | musicians, dancers and gamblers of a Hutt's palace | shirt |
| Hand shield | `RSW_HandShield` | Over the shoulders; torso and arms | steel | armour in front; the wearer is a little slower | Gamorrean guards | flak vest |
| Brain-link helmet | `RSW_BrainLinkHelmet` | Head and eyes; the whole head | plasteel, advanced components | aims 10 % faster | Helix soldiers, Blackstar mercenaries (below) | marine helmet |
| Work frame of droid limbs | `RSW_WorkFrame` | Shell; torso and shoulders | steel, components | carries 35 kg more | droid builders, haulers of the clan | flak jacket |
| Slicer's vest | `RSW_SlicersVest` | Shell; torso | cloth, components | slices 20 % faster | slicers, spies | jacket |
| Boiler armour | `RSW_BoilerArmour` | Middle and Shell; torso, neck, shoulders, arms, legs | steel, components | heavy armour that burns no fuel in play; slow | Junkers | between flak and the warcasket |

"Over the shoulders" is one new layer, `RSW_OverShoulders`, over a coat and under a belt, so that scrap plates go on over anything. The mantle, the plates and the shield share it: the mantle and the plates are one choice, and the shield goes with either.

## The words in the game

Each garment has one or two plain sentences that say what it is. The boiler armour says that it is old: "The Junkers bolted people into plate long before they welded anybody in. This one still has buckles, and whoever wears it can take it off again. A boiler on the back drives the joints, and the smoke gives the wearer away." A warcasket is the suit into which the Junkers weld their own people (`design/truestore/factions.md`, "The Junkers").

## The brain-link helmet: who can wear it

His words: "I like this for the Helix soldiers or the Blackstar mercenaries, but we need to be careful which species would be using this tech." It is not Imperial.

It is a closed shell for a head of a human's shape. The head pictures in our own races mod decide. The rule is in the helmet itself: whoever cannot wear it never puts it on, whether the game dresses that person, the player orders it, or an outfit asks for it. The swoop rider's cowl has the same rule and the same list, because it closes the head too.

| fits | why |
|---|---|
| human, Arkanian, Umbaran, Nagai, Anzati | a human's skull and face. The pointed ears of a Nagai lie flat, and the feelers of an Anzati fold into the cheeks |
| Duros, Neimoidian | a smooth bald skull, slim and without a crest; no part stands out |
| Weequay, Klatoonian and other plain heads outside these two factions | nothing stands out from the skull |

| does not fit | why |
|---|---|
| Bith, Cerean, Kaminoan, Rakata, Muun | a skull too long or too high |
| Iktotchi, Zabrak, Devaronian, Gamorrean and every other horned head | horns |
| Twi'lek, Togruta, Nautolan | head tails |
| Zygerrian, Defel, Togorian, Cathar | tall ears, a mane or a muzzle |
| Kel Dor | its own mask is its breath; it can never come off |
| Kubaz, Rodian, Pyke, Trandoshan | a snout, eyes or tusks that stand out of the face |
| Taung, the Sith peoples | crests and spurs of bone |
| a droid | nothing to link to |

Who wears it: in the Helix, Arkanian officers first, because the Helix is theirs and the link is their kind of answer; then Umbarans, who already live by reading minds, and humans. In the Blackstar Company, Nagai and human specialists who are paid for quick shots. An Anzati can wear it and does not: that people lives by its own mind. Duros and Neimoidians can, and few do.

## Settings

Plain switches, on as shipped: people of the world come wearing these garments; the apron spares the clothes under it; a closed helmet needs a head that fits it.

## The pictures

Painted by the clothes line (`src/RimMandrake/Utils/clothes/README.md`): three facings, five bodies, no black line, a mask where the stuff dyes the cloth, and the second set for the painted people of the mod Faces. The outlines are our own (`src/RimMandrake/Utils/clothes/own_cuts.py`).
