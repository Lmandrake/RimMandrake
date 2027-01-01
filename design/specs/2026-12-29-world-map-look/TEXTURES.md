# The textures of the four looks: what each file is

The files stand under `src/RimMandrake/BiomesShell/Textures/World/Looks/<Look>/`. `<Look>` is `Orbit`, `LowSun`, `Relief` or `Chart`.

| File | What it is |
|---|---|
| `Ground/<biome defName>.dds` | 2048 px, seamless, no alpha. The land of one biome |
| `Ground/RM_Rockland.dds` | The fallback for a biome with no texture of its own, tinted to the colour of the biome |
| `Hills.dds`, `Mountains.dds` | 2048 px, seamless, light from the LEFT edge of the picture. Alpha is a height share: 0 = valley floor, 255 = crest. Draw the texture where `tile share x (1 + 0.75 x 2 x (alpha - 0.5))` passes a soft step, so that a range ends in ragged spurs |
| `Landforms/RM_Landforms_A.dds` to `_E.dds` | 2048 px, 4 x 4 cells of 512 px, real alpha. `landform_sheets.json` names the cells of each landmark; a landmark with several cells takes one by its tile number |
| `Orbit/City.dds`, `Orbit/CityMount.dds` | The plan of the Rust Cathedral from orbit, and its great mount with real alpha (below) |
| `Chart/Paper.dds` | The paper grain of the explorer's chart |

- The composer ships these files to `WorldLooks/<Look>/` of the mod, outside `Textures/`, so that the game loads only the chosen look (`boundary.md`).
- The size of one repeat, in tile widths, is in `src/RimMandrake/BiomesShell/WorldLooks/looks.xml`; `method/looks.py` holds the numbers of the offline pictures only.
- A form fills 320 of the 512 px of its cell, centred.
- The ranges of Low sun are those of the first trial: the live judge took them over two new versions. They are mirrored mosaics, so a pattern shows when many repeats are in view.
- In `landform_sheets.json`, `keeps_own_colour` marks open water and lava: draw the form with no tint. `made_of_land` marks a form of bare stone or sand: it takes the colour of its tile. `coast` marks a form whose bottom edge looks to the sea.
- The layout of the sheets never changes, and no cell stands empty for long: a form that is not drawn yet borrows the nearest drawn form or is clear. `python3 method/atlas.py` prints which.

## Why DDS

- The game loads a `.dds` file without decoding and without a second compression, and its size on disk is its size in video memory.
- Ground and paper are BC1 (2.8 MB each), ranges and sheets are BC3 (5.6 MB each). The game makes the same two formats from a PNG, so a PNG would look the same and be 3 times as large on disk.
- The rows stand bottom-up in the file. The proof is `AnimalEar.dds` beside `AnimalEar.png` in Workshop mod 1677616980: the two match only when the DDS is turned upside down.
- The game gives a DDS no anisotropic filter (`ModDdsLoader`), and gives a PNG level 2. For a globe seen at a flat angle, set `anisoLevel` on the texture in code.
- A full look is 24 ground files, 2 ranges and 5 sheets: 106 MB on disk and in video memory. Only the chosen look is in video memory; the four looks together are about 425 MB on disk.

## How to make them again

`WLOOK` names the work folder with the drawings (`D:\ClaudeWork\art\world-map-look-2026-12-29\work` on Archmagi; a `KEEP` file stands beside it). `TEXCONV` names `texconv.exe` of Microsoft DirectXTex.

One look, from nothing, with `PYTHONPATH` on `method/` and the work folder as the current folder:

1. `draw.py <Look> <name>` for each name: one drawing through the one Codex door. The texts are in `drawtexts.py`; the colour and the land of a biome come from its Truestore page. A range of the other looks is painted over a range of Orbit: a new drawing shows its peaks in profile, and the game turns the picture, so the slopes read as fur.
2. `finish_tex.py <Look>`: a drawing becomes a seamless master, and its mean colour moves to the colour of its biome (`rgb()` in `looks_colour.py`). A master is a quilt of 16 pieces, never mirrored: a mirrored mosaic shows diamonds from far away. Dunes and the ranges of the chart are one whole drawing, because pieces break long ridges.
3. `atlas.py <old style> <Look>`: the five landform sheets.
4. `tiled.py <Look> <out.jpg>`: each master 3 by 3. Look here for visible repeats.
5. `many.sh <Look> <view>...`: composed views (`JOBS=2` at most: one view takes 2.75 GB of memory). Then `judge_look.sh`: a judge that made none of it compares them with the painting; its words go to `judge_<Look>.md`.
6. `pack.py <Look>`, then `check.py <Look>`: size, mips, likeness to the master, seam, uneven brightness.

`method/forms.py` holds the layout, `method/atlas.py` lays the sheets, `method/pack.py` writes the DDS files, `method/check.py` reads them back.
`method/world.pkl` (the planet of the pictures) is not in the repository; `method/world.py` makes it from the save `dec29b.rws` in the Saves folder of RimWorld on Archmagi.

## The tallest mountain (`Orbit/Summit.dds`, 2026-12-30)

- One BC3 picture of 1024 pixels, 1.4 MB. `method/summit.py` holds the text of the drawing and all steps after it: the drawing (one, through the one
  Codex door), the foot that thins out into the ground, the long shadow to the right, and the DDS.
- It is seen from about 60 degrees down and not from straight above: three drawings were tried, and in the plan view the height did not show.
- The foot ends in rock spurs on a round line, and the ground comes in between them. A foot that ended level read as pasted on (a judge that did not know
  the picture, 2026-12-30).
- The colours are its own: neither the ground nor its biome recolours it.

## The city of rust (`Orbit/City.dds`, `Orbit/CityMount.dds`, 2026-12-31)

- Two pictures of 2048 pixels, 2.8 MB (BC1) and 5.6 MB (BC3). The drawings stand in `assets/city/`. `method/city.py` holds their words and all steps after them: the lighter and
  flatter tones of the plan, the cut of the mount, its long shadow to the right, and the DDS.
- The plan of the user's favourite design is the source: a wheel, a ring of black sealed halls, an eight-sided stepped mount of pale gold with a dark opening.
- The first drawing of the mount carried knobs, studs and stairs and looked like a temple of Earth; the words of `mount` therefore forbid each of them.
- A judge that had not made it called the first version a sticker: hard streets cut off against clean sand, no shadow under the mount. So the shader lets the plan
  sink into the land at its border, blows dust of the land over it, and the mount throws a long shadow.
