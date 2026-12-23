RM_ShadeHop.Eligible in CreatureBehaviors calls OpenSunIsHot (added in fd4d5a2ef2), which lets an animal dash from shade to shade only when open sun is hotter than the animal's safe maximum. Desert natives have comfort maxima of 40 to 100, so the test is false for all of them on usual tiles and no native ever dashes: before you judge a biome's dashing live, compute felt heat in the sun against comfort maximum plus 10 for each native. Repair proposed in HanSolo concepts/LongShade/DIGEST_Dash.md.
item: NONE
home: skills/rimworld-modding/references/project-engine-facts.md
