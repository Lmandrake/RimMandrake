# World look 4b: the fresh judges' verdicts (2026-12-10)

Item `WORLD_GLYPHS_SKETCH_EVERY_BIOME_FIRST_STAB`. Each round was a fresh `rm-judge` (Opus) that saw only the offline renders
(`src/RimMandrake/Utils/art/world_glyphs_review.py`), the rows' cited colour words and forms, and the bar; nothing of the
maker's reasoning, and no earlier verdict. Rows, palettes and the near-white line changed between rounds as each refusal's
path to pass said. Kept verbatim below.

## Round 1: all 25 land biomes

# Judge verdict: world glyphs, first stab across every land biome (2026-12-10)

Fresh blind judge. Bar: owner 2026-10-24, "a clean background with icons drawn from the dominant land and life forms of the region. Colors drawn from actual biome colors". Only flaws 1-6 from the brief refuse; everything else is polish.
I viewed every biome's close, mid and far panel at 1:1 and its atlas on the face and on 50% grey.
Measurements and composites are in /mnt/d/ClaudeWork/rimmandrake/judge_glyphs/ (white.txt, white2.txt, blotch.txt, comp_<KEY>.png, white_cmp.png).
Near-white test used for flaw 1: a glyph cell is near-white when its median CIELAB L* is at least 70 and at least 30% of its opaque pixels have L* > 78 with chroma < 15.
Face flatness (flaw 4): after an 8 px blur, the 95th-percentile colour deviation in the mid panel is below 2.5 dE for every judged face. Only the exempt faces exceed it (TheRot 7.2, RustCathedral 3.2).

Stillsand: PASS
LongShade: PASS
LeaningScrub: PASS
Wasteland: PASS
SleepingIce: PASS
Umbra: PASS
Abyss: PASS (glyphs only; face exempt)
BlueDesert: REFUSED — flaw 1: the glassfern and lattice-globe glyphs (atlas cells top-left and top-right; BlueDesert_close.png, the silver fern and ring icons) are silver-white. Median L* is 72, and 33% of their pixels are near-white. They read as white marks at close zoom. The scarlet bead cushion and the ice dune are fine. — path to pass: tint the fern and globe a mid ice-blue a little darker than the face, as SleepingIce does (median L* at most 62, no pixel above L* 78 except a thin rim highlight). Keep the shapes.
CrackedLands: PASS
Cauldron: PASS
RustCathedral: PASS (glyphs only; face exempt)
Greentide: PASS
WeepingStones: PASS
Pyrelands: PASS
Contagion: PASS
Webwork: REFUSED — flaw 1: the silk-web glyph (atlas cells top-left and bottom-left; Webwork_close.png, the webs) is off-white. Median L* is 76, 41% of its pixels are near-white, and it sits on a dark-green face at L* 30. In Webwork_mid.png the half-alpha webs are the only visible marks, and they form exactly the pale speckle the owner complained of. — path to pass: draw the web strands in a mid grey-green (median L* at most 55, no near-white pixels). The web should read by its radial shape, not by brightness. The tree glyph stays as it is.
Slime: PASS
Miasma: PASS
Warscar: PASS
Forge: PASS
FeverWood: PASS
Sump: PASS
TheRot: REFUSED — flaw 1: the milk-pond glyph (atlas cell bottom-left; TheRot_close.png, the oval left of centre) is near-white. Median L* is 82, and 60% of its pixels are near-white. In TheRot_mid.png it shows as a scatter of pale ovals, the brightest marks on the panel. The mushroom glyphs pass. — path to pass: fill the pond with a milky lilac-grey (median L* at most 62), close to the cap colour, and keep its rim.
LanternDeeps: PASS
ChillCrater: PASS

Count: 22 PASS, 3 REFUSED (BlueDesert, Webwork, TheRot).

## polish (blocks nothing)
- Stillsand: the "crystal" (light-pipe nub) glyph is sand-tinted and reads as a stone chip, not glass.
- LongShade, CrackedLands: the blue-grey shadow blotches in the face are visible at mid zoom (intended shade; low dE).
- Wasteland: dark stain shapes in the face show at mid zoom (low contrast).
- SleepingIce: a thin near-white rim highlight runs on the ice-slab glyph's top edge. The "dune" crescent is only a loose fit for the hessarund ridge.
- LeaningScrub: the dead-cane glyph has yellow tips and reads as matchsticks.
- Sump: the broom glyph reads as burnt matches. The skelver "shrub" is a shapeless blob.
- Miasma: the dead-white ilbareen glyph (median L* 67) is the lightest mark on the panel and shows as pale specks at mid. It is below the near-white line; consider darkening it a step.
- ChillCrater: the pale blue-grey glyphs on the near-black face make the busiest speckle at mid zoom of the passing biomes. A value one step closer to the face would calm it.
- Greentide: the glyphs are nearly the same green as the face, so they have low contrast at close.
- WeepingStones: the weeping-stone glyph reads as a tombstone, and two of the four atlas cells are the same stone.
- RustCathedral: the gear glyphs repeat the face's own gears and add little.
- Face pairs that are close but never shown as neighbours: Pyrelands and LongShade (both amber), LeaningScrub and Slime (olive), and Umbra, ChillCrater, LanternDeeps and Abyss (dark blue-grey). Worth checking on the real globe.

## Round 2: the three repairs (BlueDesert, Webwork, TheRot)

# World glyphs r2: blind art judge verdict (2026-12-10)

BlueDesert: REFUSED — flaw 6: in BlueDesert_mid.png (alpha 0.50) the blue glyphs fade into the face as they should, but the scarlet-cushion glyph (atlas cell 3, bottom-left) stays a saturated red blob of 2-3 px. It shows about once per hex as an evenly spaced field of red pinpricks: about 41 red marks in the right two-thirds. Their mean colour is (158,106,125) on a face of (130,155,185). The cushion's shape cannot be made out at that size, so this is the speckle the owner has complained of, in red instead of white. At close zoom (BlueDesert_close.png) all 4 glyphs read well: glassfern, lattice globe, red bead cushion and ice-sand drift crescent. The face is blue, near-flat (far std 4.1) and clearly apart from Umbra. — path to pass: make the cushion glyph stop dominating at mid zoom. Either place it rarely (at most about 1 hex in 8, so ≤ ~8 red marks in the mid frame), or fade its red toward the face blue at mid alpha (for example, a blue cushion with only a small red heart). Then re-render BlueDesert_mid.png and check that no glyph shows as a regular coloured dot field.

Webwork: PASS — the web glyphs are sage grey-green, not white (rendered max luminance 149 on a face of 67). The webs and the canopy trees read clearly at close zoom (Webwork_close.png). At mid zoom they are faint and low-contrast, not clutter. The face is dark teal-green, matching "dim green gloom" and "sealed floor of dark green", and clearly apart from Greentide's yellow-green.

TheRot: PASS (glyphs only; the face was not judged, by instruction) — the glyphs are lilac-capped fungal towers with bone stems, plus a milky pond. The atlas mean is (166,132,186), not white. They read clearly at close zoom (TheRot_close.png). At mid zoom (TheRot_mid.png) they render faint, with the brightest at about (142,126,137), and do not add noise beyond the face's own swirl.

## Polish (blocks nothing, no ticket)
- polish: Webwork's atlas has only 2 distinct forms (web x2, tree x2). A nest or ollathrix glyph would cover more of the listed forms.
- polish: TheRot's atlas is 3 near-identical mushroom clusters plus the pond. The pond, a grey oval with a rim, could be read as a stone at close zoom. A whiter "milk" fill or a mushroom bridge across it would make it read as a pond.
- polish: TheRot's stems carry a 1-2 px near-white highlight (atlas pixel (216,208,200)). It is harmless now, but watch it if the stems are thickened.
- polish: BlueDesert's and Webwork's faces show a faint regular hex-weave repeat at far zoom (std about 3.5-4.1). It reads as grain, not as blotches. The left neighbours share it.

## Round 3: the BlueDesert repair

BlueDesert: PASS

Evidence (all pictures viewed at 1:1, with crops enlarged only to inspect):
- 1, white glyphs: none. In the atlas the brightest opaque glyph pixel has luminance 164 and no pixel is above 200. In the close render the brightest pixel (a bevel highlight) is 191; in the mid render it is 165.
- 2, legible shapes (BlueDesert_close.png, BlueDesert_atlas.png): frond = glassy fern, ring-on-stalk puff = lattice globe, crescent = ice-sand drift, blue beads with one scarlet bead = the scarlet cushion of beads. Each shape can be made out at close zoom and fits one of the listed forms.
- 3, face colour: mean RGB is (129,155,184), a mid blue. The sheet's words are "the bluest thing on the planet" and "a blue plain". They agree.
- 4, flatness: luminance spread after a 12 px blur is 1.0 at far zoom and 1.95 at mid zoom. There are no blotches; the face is near-flat.
- 5, neighbour: Umbra on the left has mean RGB (63,70,83), dark slate. It is clearly distinct in all three panels.
- 6, mid zoom (BlueDesert_mid.png): the glyphs show at half alpha as faint marks darker than the face. They do not read as clutter or as white speckle.

Polish (blocks nothing):
- polish: BlueDesert_far.png shows a faint regular grain repeating every hex, about 20 px apart and about 4 luminance levels deep. The Umbra neighbour has the same grain, so it comes from the face mapping, not from this face. It is not a blotch.
- polish: BlueDesert_mid.png has about 5 small muted mauve dots per screen, where the scarlet-cushion cell appears (30 px in a 380x380 area). They read as an accent, not as speckle; muting the bead a little more would hide them.
- polish: BlueDesert_mid.png shows a soft cloudy mottle in the face. It is visible but low-contrast.
- polish: at close zoom the frond reads more as a stacked fir or pagoda than a fern, because its midrib disappears at about 20 px.
- polish: the atlas uses 4 shapes. The violet rosette, the ossivel, the vhaulk and the ablation line are not drawn. The bar does not require every form.
