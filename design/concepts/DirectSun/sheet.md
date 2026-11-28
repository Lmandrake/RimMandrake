# Direct Sun, Design Version 0.1.0: the sheet

This page is the short view of the design. The complete text of each bar, with its pictures and its test, is in
tree.json. The record of every question and answer is record.json. An agent wrote the bars from your words; each line
under "does" names the bar that carries it. You can change any word.

Two words used below. A lee is the shade that a solid thing throws on the side away from the sun. A band is the long
shadow that a mountain throws over the open ground.

## his words

- 2026-10-19, 4:42 AM PDT, typed (OWNER:1792410159136516913): "This is too ornate. Keep only Parasols and Tents, and Tents are just a quick structure (any roof structure will do the same). Then we just need to think about where "shade vs not shade" is for the various maps, and that's a pure function of geometry, NOT biome. So: no biome-specific heat, no biome-specific sun."
- 2026-10-19, 4:46 AM PDT, typed (OWNER:1792410410301592239): "In Utinni this isn't possible: time of day = location, permanently. If these biomes are used on a day/night world, then of course it follows solar angle/geometry that is now a function of time of day. If that creates too much work, then drop sun heat (should actually be called "direct sun") when the day/night isn't constant anymore. That's not our primary deliverable target."
- 2026-10-19, 5:11 AM PDT, typed (OWNER:1792411872974606312): "If we have an excellent tree shade model working, then YES direct sun works the same everywhere on the day side. If we do not go that route, we may choose to turn it off on tree-heavy maps (this would be an inferior option)."
- 2026-10-19, 5:17 AM PDT, by card (OWNER:1792412236936119410), on the tree shade model: "Projected crowns; Full shade; overlay+mouseover plus a single-tree-type ground-tint experiment; anything drawn >=1.5 cells", with his note "(2) + an experiment with (3) to see how painful it is for a single large tree type".
- 2026-10-19, 5:28 AM PDT, by card (OWNER:1792412899282843157), on the home of sun and shade: "Own piece inside Baroque Biomes, standalone later".
- 2026-10-19, 5:34 AM PDT, by card (OWNER:1792413247195290826): "Yes, every sunlit map"; on sand glare: "Any natural sand under the sun".
- 2026-10-20, 6:21 PM PDT, by card (OWNER:1792545682386028702), on lopsided tidal-lock daylight: "Light follows the sun".
- 2026-11-21, 12:45 PM PST, typed (OWNER:1795293953410606974), in part: "the Stillshade has nothing "special" about its long shadows and intense sun exposure effects: those should be planet-wide." And at 2:36 PM PST (OWNER:1795300573123415582): "I just meant shade vs. direct sun."
- 2026-11-21, 1:10 PM PST, by card (OWNER:1795295446582329979), on what universal means: "Conditions, never the place (Recommended)".
- 2026-11-26, 9:10 PM PST, typed (OWNER:1795756206289623411), in part: "I want to record in the mod that we are still evaluating whether to merge it into Baroque Biomes or take on the potential extra work of making it stand-alone (not yet clear)."
- 2026-11-26, 11:21 PM PST, typed (OWNER:1795764108962326792): "Rest dash comes from baroque biomes. One of the biomes has creatures that dash out to cross dangerously hot areas from shade to shade patch." And a minute later (OWNER:1795764178460456308): "This is an example of a biome mechanic present everywhere but critical to one biome due to its geometry, evolution, and contents. But the mechanic lives everywhere."
- 2026-11-27, 9:34 PM PST, by card (OWNER:1795844096864149267), on tree shade: "I'd like it to remain as part of Direct Sun, as an addition to the obvious shade induced by hard walls. We should also add shadows cast by mountain-covered squares that are much larger than short walls would, so you get a feel for said mountain on the map depending on the sun angle. Very cool! So Tree Shade + Direct sun + mountain shade should all receive this design attention now to bring it to a full modern design with tests, etc."
- 2026-11-28, 2:32 AM PST, by card (OWNER:1795861938602549019), on the root: "Soften every sunlit map but also add language that planning for unwanted mountain shade is a major concern too." On the mountain's shadow: "Draw a soft dark band on the ground".
- 2026-11-28, 8:52 AM PST, by card (OWNER:1795884722833072158), on what shade takes: "Warmth and light".

## what it is

On a world whose sun stands still, Direct Sun makes the sun a thing the player feels wherever it shines, and on many maps a thing the player plans around. The sun's heat a colonist feels follows the sun's height, dimmed only by cloud: a high sun burns hard and leaves shade only under cover and tree crowns; a low sun burns gently and throws long shadows. Everything solid casts shade by one geometry: a roof, a tent or a parasol covers its ground, a wall or a rock throws a short lee, a tree's crown shades the ground under it and down-sun of it, and a mountain throws a long shadow out over the open ground that shows its bulk and is longer where the sun stands lower. Colonists and animals live by it: a forest is mostly shade and its clearings sunlit, animals dash across hot ground from shade to shade, and the lee of a mountain is a refuge from the sun. Shade is not always wanted: the sun's warmth is felt too, so a mountain's long shadow can take the sun from a cold camp, a work site or a field that the player meant to keep in it, and where a mountain's shadow will fall is a major concern when the player picks where to build. The player sees where the shade lies and what casts it, the shade overlay shows the shade a colonist feels, and no biome changes the rule.

That paragraph is the root you approved, with your two changes (root.md). The one promise: the sun is felt by its height, and everything solid takes it away by one geometry, warmth and light together.

## does

- [leaf:sun_felt_by_height] A colonist standing in open sunlight feels the sun's heat hard under a high sun and gently under a low sun, cloud dims it, and the colonist feels it as heat on a hot map and as welcome warmth on a cold map.
- [leaf:sun_stands_still] On a world whose sun stands still, the sun over a map keeps its height and its bearing through the whole of play, and the sky's light and the world view show the sun where it stands.
- [leaf:cover_takes_sun] A colonist under a roof, inside a shade tent or carrying a parasol is out of the sun under a high sun and under a low sun alike, and the colonist feels the sun again on stepping out.
- [leaf:solid_things_cast_lee] A wall, a building, a natural rock, a standing mast, an awning or a giant skeleton throws a lee on its down-sun side, a large creature throws one that moves with it, and each lee is short under a high sun and longer under a low sun.
- [leaf:crowns_shade_ground] A tree's crown shades the ground under it under a high sun and the ground down-sun of it under a low sun, so a forest floor is mostly shade with sunlit clearings, and when the tree is felled its shade is gone.
- [leaf:mountain_long_shadow] A mountain throws a long shadow over the open ground on its down-sun side, longer behind a great massif than behind a lone ridge and longer where the sun stands lower, a small rock outcrop with no mountain roof throws only a wall's short lee, and a colonist in the mountain's band is out of the sun.
- [leaf:mountain_band_drawn] At play zoom with no overlay open, the player sees a mountain's long shadow as a soft dark band drawn on the ground down-sun of the mountain, the same kind of drawing as the greatbole's crown shadow, lying where colonists feel the band and nowhere else.
- [leaf:shade_takes_light] In any cast shade (a mountain's band, a wall's lee, a tent's footprint or a tree's crown) a crop grows slower than the same crop in the sun beside it and never stops from shade alone, a solar panel makes less power than one in the sun, a lamp's light still feeds a shaded crop in full, and the light colonists see and work by is not dimmed.
- [leaf:shade_readable] The player can tell where shade lies and what casts it: the shade overlay shows the shade a colonist feels, the cell readout names its cause (a roof, a tent, a tree's canopy, a lee, the mountain), a colonist's sun-load shows how much sun the colonist takes, and a shaded crop's or panel's text names the shade and its cause.
- [leaf:animals_dash_shade] Under a hot sun, wild animals rest in shade, pause at its edge and dash across the hot open ground to the next patch of shade, on any sunlit map where the sun is hot enough to drive them.
- [leaf:colonists_keep_to_shade] An undrafted colonist crossing a hot sunlit map takes a path through shade when shade lies near the straight way, and a drafted colonist goes straight where the player orders.
- [leaf:sand_glare] A colonist on sunlit natural sand is dazzled by its glare over time and slowly gets used to it, eye cover spares the colonist, sand in shade still throws a little of the sun up, and a paved floor in shade throws none.
- [leaf:one_rule_every_map] On every sunlit map of the fixed-sun world, whatever its biome, the same sun height and the same casters give the same shade and the same felt sun, a hot-air biome warms its air and shade never cools that air, and no weather, smoke or biome makes a shadow longer or shorter.
- [leaf:switches_off_cleanly] In Mod Settings the player can switch off each major part of Direct Sun on its own, each row says when it acts only on a new map, and with any row or every row off the game plays on with that part gone and nothing broken.
- [leaf:whole_camp_under_the_mountain] With every part of Direct Sun on, a colony founded beside a mountain under a low fixed sun lives several days in which its colonists feel the sun in the open and are spared in every kind of shade, its field and its panels in the band give less than those in the sun, its animals dash from shade to shade, and the player reads all of it; after a reload mid-way, and again in a second order of the main actions, every shade lies where it lay and nothing breaks.

## calls that an agent made, which you can undo

Each call is the Designer's and is logged for your daily digest. None is your words.

- Taken at stage 1 without asking: a bigger mountain mass throws a longer shadow than a lone ridge or a cliff edge at the same sun, and a small rock outcrop with no mountain roof is rock and casts a wall's lee (CONDUCTOR:1795847134968698829).
- Taken at stage 2 without asking: a mountain's band reaches as far as the one geometry casts it, with no extra length rule; a low-sun map that a mountain shades widely is your planning case, not a fault (CONDUCTOR:1795862831529445191).
- Taken at stage 2 with your card on light: shade lowers only the sun's share that crops and panels read, never the light that colonists see and work by; the sky's diffuse light stays, so a crop in shade grows slower and never stops from shade alone; a lamp still feeds it in full; a tree never shades itself; one plain on/off row, default on.
- New in this stage, the mountain's height: a cell under the mountain roof stands taller the deeper it lies from the mountain's edge, up to a peak (rule R_height_by_depth). So a massif's inner rock casts over its edge and its band is longer than a ridge's. The saved roof is the only input, so the band comes back the same after a reload. Mining into a mountain leaves its roof and so its band.
- New in this stage: the band carries no length cap. Today every caster's shadow is cut at 16 cells; the band is cast by a sweep whose cost does not grow with length, so it ends only where the geometry or the map edge ends it.
- New in this stage: the masts, the awning and the giant skeletons are written as casters like walls, not as shade gear. Shade gear stays your parasol and tent.
- New in this stage, the mod's face: the first showcase is a camp beside a mountain under a low sun, where the band is drawn on the ground, colonists rest in it, a wall's and an outcrop's short lee lie beside it, a field and panels half in the band give less than their halves in the sun, and animals dash from the band to tree shade (CONDUCTOR:1795885910202288514). Nothing was found against it: the band is the new part you asked for by name.
- New in this stage, the built parts you had not ruled on. Kept, as part of the one promise: a large creature's moving shade, the colonists' shade paths, the standing casters, and the shade lessons (the colony's only route to the parasol and the tent today). Not this mod's: the mirage, which starts only on a biome that names it and is Stillsand's (held). Next version, switched off: the decoy shade tarp. Recommended for retiring: the smoke haze's longer shadows, which break your rule that shade is a pure function of geometry; switched off until you or the Conductor rule.

## what it costs

- Two new map layers: the mountain's height and its band, built at load and when the roof changes, never each tick. One more read for each plant at each long tick and for each panel.
- Two new rows in Mod Settings ("Mountains cast long shadows", "Shade takes light from plants and solar panels") and three tuning rows (the diffuse share, the mountain's slope and its peak).
- On a map near the terminator a mountain's band can cover much of the open ground. That is your planning case: such a map is a harder place to farm in the open.
- Every crop in a lee or under a crown now grows slower: a wall beside a field costs the field a little, on every sunlit map, vanilla and ours.
- Direct Sun has no mod folder of its own: its code is in Creature Behaviors and its shade gear in Environmental Hazards. Its tests and its small list must span both.

## does not

- It does not cool the air. A hot-air biome's heat is the biome's own, and shade only takes the sun.
- It does not darken the light that colonists see and work by.
- It does not follow the clock on a turning world: there Direct Sun is off.
- It does not decide whether the greatbole keeps its drawn crown shadow. That trial waits for your look at CROWN_SHADOW_GREATBOLE_REVIEW.
- It does not decide whether Direct Sun merges into Baroque Biomes or stands alone, and it does no stand-alone work.

## later

- The decoy shade tarp (a lure that reads as shade to shade-seekers and cools no one): a clever touch, not the sun felt or the shade cast. Next version.
- A plain research route for the parasol and the shade tent, with the herd-watching study and the further shade ideas as an option of their own.
- The sun following the hour on a turning world, if a day/night world is ever a target.
