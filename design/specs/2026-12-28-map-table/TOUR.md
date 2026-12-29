# The tour of the planet: 23 stops, worst first

What to look at with the user, what is wrong there, and the pick to offer. Offer it; the user decides. The commands are on
`HOW_TO_RUN_A_SITTING.md` beside this page. A picture before (and after, where a command does the pick) is in
`D:\ClaudeWork\art\map_table-2026-12-28\tour\<stop>_before.png` and `<stop>_after.png`; that folder is cleared after 30 days.
This page is written by `./maptable tour --page` from `tour.json`: change that file, never this one.

## 1. A creek runs into the Scald and out again

- See it: `./maptable go creek-through-the-scald` (tile 11943)
- What is wrong: A creek of five tiles comes down from the west, enters the water of the Scald on this tile and leaves it again; you ruled that water only flows OUT of the Scald.
- My pick: Take the creek away. Cut in two it would leave two stubs of two tiles, and the seven real streams that leave the Scald stay.
- Do it: `./maptable take creek-through-the-scald --said "<the user's words>"`; take it back: `./maptable undo creek-through-the-scald`

## 2. The dark Wastes become colder, icier land

- See it: `./maptable go night-repaint` (tile 10583)
- What is wrong: 1,265 tiles of Wastes lie in the dark, where nothing dries out; you ruled that colder and icier land stands there.
- My pick: Paint the whole plan: 931 tiles become the Abyss, 160 the Rot, 159 Sleeping Ice, and 15 take the biome round them. One word paints it and one word takes it back.
- Do it: `./maptable take night-repaint --said "<the user's words>"`; take it back: `./maptable undo night-repaint`
  - `./maptable go night-repaint 1` (tile 19919): a small patch of Sleeping Ice with crags all round it, two steps from any older ice
  - `./maptable go night-repaint 2` (tile 13562): the Rot in Sunreach, on the shore of the Grey Sea: its nearest older fungus land is small
  - `./maptable go night-repaint 3` (tile 12939): seven tiles of the Rot in The Verge, alone among crags
  - `./maptable go night-repaint 4` (tile 5742): the long tongue of Sleeping Ice in the Ashen Wastes: its inner border with the Abyss may look too smooth
  - `./maptable go night-repaint 5` (tile 5224): the Rot in the Knuckles and Glass Reach: a narrow straight strip along the edge of night, its border may look too smooth

## 3. The border of the new ground runs like a ruler

- See it: `./maptable go straight-edge-of-the-night` (tile 0)
- What is wrong: After the repaint the border of the day-side Wastes follows the edge of night in straight lines, 35 tiles of it.
- My pick: Paint 16 more tiles that lie just on the day side, so the line breaks.
- Do it: `./maptable take straight-edge-of-the-night --said "<the user's words>"`; take it back: `./maptable undo straight-edge-of-the-night`

## 4. Nine single tiles of the Long Shade are left in the cold

- See it: `./maptable go lone-shade-tiles` (tile 1417)
- What is wrong: Nine lone tiles of desert shade lie past the edge of night, and the repaint closes round each one.
- My pick: Paint them like the ground round them. Keep one only where you want an oasis of sand.
- Do it: `./maptable take lone-shade-tiles --said "<the user's words>"`; take it back: `./maptable undo lone-shade-tiles`
  - `./maptable go lone-shade-tiles 1` (tile 510): Sunreach, becomes TheRot
  - `./maptable go lone-shade-tiles 2` (tile 1417): Sinkground, becomes Abyss
  - `./maptable go lone-shade-tiles 3` (tile 1752): Knuckles, becomes TheRot
  - `./maptable go lone-shade-tiles 4` (tile 2126): Sinkground, becomes Abyss
  - `./maptable go lone-shade-tiles 5` (tile 5538): Sinkground, becomes Abyss
  - `./maptable go lone-shade-tiles 6` (tile 5763): Sinkground, becomes Abyss
  - `./maptable go lone-shade-tiles 7` (tile 8972): Sinkground, becomes TheRot
  - `./maptable go lone-shade-tiles 8` (tile 12241): Sinkground, becomes TheRot
  - `./maptable go lone-shade-tiles 9` (tile 15464): Glass Reach, becomes TheRot

## 5. Marks of sun, salt and dust on cold dark ground

- See it: `./maptable go sunny-marks-in-the-dark` (tile 8973)
- What is wrong: 90 tiles that the repaint turns cold still promise salt plains, dust bowls, dust storms or quicksand on their maps, and 31 tiles in the dark have the mark for more sun.
- My pick: Take those marks off. Dry lakes, dry rivers and one toxic lake stay as old wounds in the Abyss.
- Do it: `./maptable take sunny-marks-in-the-dark --said "<the user's words>"`; take it back: `./maptable undo sunny-marks-in-the-dark`

## 6. Five places with a dry or hot name on cold ground

- See it: `./maptable go dry-names-on-cold-ground` (tile 12936)
- What is wrong: Icyechidna Scorched Dustplain, Falconleg Dust Bowl, Penguin Fang Dust Bowl, Guagalgalcroi Salt Flat and Roxigotolgo Toxic Lake lie in the dark, and the marks behind most of them go.
- My pick: Take the four landmarks off and keep the toxic lake under a name of ours: The Black Tarn.
- Do it: `./maptable take dry-names-on-cold-ground --said "<the user's words>"`; take it back: `./maptable undo dry-names-on-cold-ground`
  - `./maptable go dry-names-on-cold-ground 1` (tile 1415): Guagalgalcroi Salt Flat
  - `./maptable go dry-names-on-cold-ground 2` (tile 8973): Falconleg Dust Bowl
  - `./maptable go dry-names-on-cold-ground 3` (tile 10468): Penguin Fang Dust Bowl
  - `./maptable go dry-names-on-cold-ground 4` (tile 12936): Icyechidna Scorched Dustplain
  - `./maptable go dry-names-on-cold-ground 5` (tile 20018): Roxigotolgo Toxic Lake

## 7. The region Ashen Wastes will hold no Wastes

- See it: `./maptable go ashen-wastes-name` (tile 10583)
- What is wrong: Every Wastes tile of this region becomes ice or crags, so its name is wrong after the repaint.
- My pick: Call it Ashen Rime. A better name is yours to say.
- Do it: `./maptable take ashen-wastes-name --said "<the user's words>"`; take it back: `./maptable undo ashen-wastes-name`

## 8. Brinefield loses its brine

- See it: `./maptable go brinefield` (tile 815)
- What is wrong: This farm settlement is named for a brine pan and lies 1.9 degrees into the dark, so the repaint puts it on crags. (Longfurrow, tile 19212, also changes ground, and its vapor farmers fit there.)
- My pick: Call it Rimefield and leave it where it is.
- Do it: `./maptable take brinefield --said "<the user's words>"`; take it back: `./maptable undo brinefield`
  - `./maptable go brinefield 1` (tile 19212): Longfurrow: vapor farmers, no change needed

## 9. The radiation lies on the Rust Cathedral

- See it: `./maptable go radiation-on-the-wrong-ground` (tile 69)
- What is wrong: All 104 tiles with the mark of radiation are Rust Cathedral, and none is Wastes; you ruled that radiation belongs to the Wastes.
- My pick: Move the mark to the 104 lowest tiles of the day-side Wastes, the pans where the water ends and dries.
- Do it: `./maptable take radiation-on-the-wrong-ground --said "<the user's words>"`; take it back: `./maptable undo radiation-on-the-wrong-ground`
  - `./maptable go radiation-on-the-wrong-ground 1` (tile 555): the low pans of the Blight, where the mark goes

## 10. 107 tiles where the globe and the ground disagree about a river

- See it: `./maptable go rivers-missing-from-the-maps` (tile 891)
- What is wrong: 78 river tiles have a river on the globe and none on the ground, because they lost the mark that draws it. 29 others have the mark and show no river: a click on one gives an empty panel, and a map made there fails.
- My pick: Mend them all: each river tile gets its mark, and the 29 stray marks go.
- Do it: `./maptable take rivers-missing-from-the-maps --said "<the user's words>"`; take it back: `./maptable undo rivers-missing-from-the-maps`
  - `./maptable go rivers-missing-from-the-maps 1` (tile 675): the Warscar: a huge river on the globe, a dry map
  - `./maptable go rivers-missing-from-the-maps 2` (tile 1677): the Greentide: a delta marked, and no river
  - `./maptable go rivers-missing-from-the-maps 3` (tile 11965): the Forge: a creek begins in a biome that hides rivers, so the panel is empty

## 11. A river of the Greentide is tied in a star

- See it: `./maptable go river-tied-in-a-star` (tile 14323)
- What is wrong: Two short loops cross each other here and draw a star on the globe, and three tiles in a row hold the same distance to the sea, so the water has no direction there.
- My pick: Take out the two tiles that close the loops, and number the river again from its mouth, tile 3154.
- Do it: `./maptable take river-tied-in-a-star --said "<the user's words>"`; take it back: `./maptable undo river-tied-in-a-star`

## 12. The creeks of the Greentide run side by side like a comb

- See it: `./maptable go creeks-like-a-comb` (tile 11095)
- What is wrong: More than ten creeks come down from the crater wall in straight parallel lines, a few tiles apart.
- My pick: Take away every second one. Click the ones that go: maptable river remove <its tiles>.
- Do it: no command does the whole pick

## 13. Pollution lies on 1,199 tiles of every land and sea

- See it: `./maptable go pollution-everywhere` (tile 1638)
- What is wrong: The planet maker sprinkled pollution over every biome, seas included; you gave the pollution of the old war to the Warscar, and only 13 of its 90 tiles have any.
- My pick: Clean every other tile, and give each tile of the Warscar a half share of pollution.
- Do it: `./maptable take pollution-everywhere --said "<the user's words>"`; take it back: `./maptable undo pollution-everywhere`
  - `./maptable go pollution-everywhere 1` (tile 675): the Warscar, where the pollution belongs

## 14. Rain falls on 1,237 tiles that have no excuse for it

- See it: `./maptable go rain-without-an-excuse` (tile 84)
- What is wrong: 460 tiles in the dark and 777 tiles of low ground by day carry rain; you ruled that it only rains where there is an excuse: great mountains, the jungles over rivers, the Pyrelands.
- My pick: Set the rain to nothing there. Mountains by day, the jungles and the Pyrelands keep theirs.
- Do it: `./maptable take rain-without-an-excuse --said "<the user's words>"`; take it back: `./maptable undo rain-without-an-excuse`

## 15. The start is called Colony again

- See it: `./maptable go start-name-lost` (tile 17011)
- What is wrong: You named the start Zeddo's Salvage Yard, and the move to this tile lost the name.
- My pick: Put the name back.
- Do it: `./maptable take start-name-lost --said "<the user's words>"`; take it back: `./maptable undo start-name-lost`

## 16. The Cauldron ends in a straight line near the south pole

- See it: `./maptable go straight-seam-of-the-cauldron` (tile 20043)
- What is wrong: The border of the Cauldron runs dead straight for eight tiles beside the 180 degree line; it is an old seam of the map.
- My pick: Break it: let the Abyss bite three tiles into the Cauldron and let the Cauldron keep the rest.
- Do it: `./maptable take straight-seam-of-the-cauldron --said "<the user's words>"`; take it back: `./maptable undo straight-seam-of-the-cauldron`

## 17. Seven streams of the Scald begin one tile out in the water

- See it: `./maptable go rivers-that-begin-in-the-water` (tile 1310)
- What is wrong: The rule says that a river of the Scald begins on the first land tile, and seven streams begin in the water tile beside it. Four of them join into one river to the Twilight Sea and three run into the Miasma. The globe looks right.
- My pick: Leave all seven: the water visibly leaves the Scald. Say so, and the checker will stop naming them.
- Do it: no command does the whole pick
  - `./maptable go rivers-that-begin-in-the-water 1` (tile 1310): a stream begins here
  - `./maptable go rivers-that-begin-in-the-water 2` (tile 2931): a stream begins here
  - `./maptable go rivers-that-begin-in-the-water 3` (tile 8493): a stream begins here
  - `./maptable go rivers-that-begin-in-the-water 4` (tile 15175): a stream begins here
  - `./maptable go rivers-that-begin-in-the-water 5` (tile 17342): a stream begins here
  - `./maptable go rivers-that-begin-in-the-water 6` (tile 19361): a stream begins here
  - `./maptable go rivers-that-begin-in-the-water 7` (tile 19369): a stream begins here

## 18. 14,636 marks and landmarks still belong to a mod that goes away

- See it: `./maptable go donor-marks` (tile 12936)
- What is wrong: Half of the marks on the planet carry the names of Vanilla Landmarks Expanded; you ruled to port all of them to our own mod. One kind on 1,533 tiles prints nonsense, such as "devoid of middenshell carcass".
- My pick: Nothing to look at. The port renames them in one stamp after this sitting (ticket VEE_WORLD_RENAME_ONE_STAMP_AT_END).
- Do it: no command does the whole pick

## 19. 96 settlements stand, and none was lost

- See it: `./maptable go settlements-count` (tile 17011)
- What is wrong: The count of 121 comes from a table of August; the planet of September 9 had 96, the start included, and today it has the same 96 with the same number for each people.
- My pick: Keep them. The places to look at are the settlements that no road reaches.
- Do it: no command does the whole pick
  - `./maptable go settlements-count 1` (tile 8497): Hollow Hive
  - `./maptable go settlements-count 2` (tile 6645): Bitterleaf
  - `./maptable go settlements-count 3` (tile 9451): Deepwater Hold
  - `./maptable go settlements-count 4` (tile 19350): No Master
  - `./maptable go settlements-count 5` (tile 21037): Quiet Lab

## 20. The roads are as you ruled them

- See it: `./maptable go roads` (tile 938)
- What is wrong: The living net is one piece of 1,124 tiles; the 46 loose pieces are the dead ancient highway, broken by age and mostly in the cold, as you ordered on September 7.
- My pick: No change. Name a road here if one still looks wrong.
- Do it: no command does the whole pick

## 21. Many of the 3,008 landmark names sound like Earth

- See it: `./maptable go earth-names` (tile 6390)
- What is wrong: The game made the names by itself, from Earth: Embaixada Town, Cheetah Caverns, Annabel's Caves, Embaixada Salt Flat. A click on a landmark shows its name.
- My pick: Name the few places that matter by hand here, and let one later pass give the rest names of our own world.
- Do it: no command does the whole pick
  - `./maptable go earth-names 1` (tile 584): Cheetah Caverns
  - `./maptable go earth-names 2` (tile 2503): Annabel's Caves
  - `./maptable go earth-names 3` (tile 15960): Embaixada Salt Flat
  - `./maptable go earth-names 4` (tile 132): Embaixada Exhaust Duct

## 22. 27,833 marks lie on 14,474 tiles

- See it: `./maptable go too-many-marks` (tile 9692)
- What is wrong: Two of every three tiles have a mark. 8,262 of them give more or less solar power and follow the sun; the other 19,571 are of 153 kinds, and nobody has judged them by kind.
- My pick: Take none off as a whole today. Where a tile that you click reads as noise, say so and that mark goes from every tile of its biome; the port to our own mod is the moment to drop whole kinds.
- Do it: no command does the whole pick

## 23. 3,008 landmarks: one tile in seven

- See it: `./maptable go too-many-landmarks` (tile 15095)
- What is wrong: Caverns (582), valleys (351), cenotes (339), oases (226), cliffs (159) and ruins (150) make up most of the icons, and a rare place does not stand out among them. The thickest place is here: 58 of these 61 tiles of the Weeping Stones have one.
- My pick: Decide this last, by kind: keep the ruins, wrecks, craters and named places, and thin out caverns, valleys and cenotes to one in three.
- Do it: no command does the whole pick
  - `./maptable go too-many-landmarks 1` (tile 6491): the Rust Cathedral: 51 of 61 tiles
