# Bottles, buckets and barrels drawn in their own material

The user, 2026-12-27, of a "steel dirty bottle": "It says it's a steel bottle, but it clearly is not. It shows a brown liquid inside, but I don't
see that in its description. Not good." These pictures replace the twelve of `Textures/Things/Item/Resource/FlowWorks/<Look>/`.

Not seen in a game: any of these pictures. The sheet for the user is `D:\ClaudeWork\rimmandrake\art\liquid-containers-2026-12-27\look.png`.

## The pictures

`pictures/<Look>/RM_<Size>_<Material>_<State>.png` with its mask `..._m.png`: 256 px, `CutoutComplex`, the draw sizes of today (0.75, 1.0, 1.4).

| part of the name | values |
|---|---|
| Look | Scrapper, Industrial, Modern, Futuristic |
| Size and Material | Bottle: Metal, Leather, Glass. Bucket: Metal, Wood, Leather. Barrel: Metal, Wood |
| State | Full, Empty, Dirty |

`RM_ContainerMaterialMath.Classify` gives the material: Metal, Plasteel and Vexxith all draw `Metal`. A container of unknown material draws
`Metal` for a bucket or barrel and `Glass` for a bottle.

## The mask, the same in every picture

- **Red: the liquid, or the dirt.** `DrawColor`: the liquid's colour when Full, the grime colour when Dirty. Empty has no red.
- **Green: the material.** `DrawColorTwo`: the stuff's colour. Metal, wood and leather take the whole colour. Glass takes 35 % of the stone's.
- **Black: painted, never tinted**: iron hoops, handles and frames, painted bands, the glass of a barrel's gauge.
- A mask value between 0 and 255 is meant: white reflections on metal, glass and liquid keep part of their white.

## What each state shows

| container | Full | Empty | Dirty |
|---|---|---|---|
| metal bottle | closed, no window, no red | open, the cap on its chain | open, a crust on the lip and drips at the neck |
| leather bottle | plump and closed, no red | slack and open | slack and open, dirt at the neck |
| glass bottle | liquid up to the shoulder | bare glass | a crust on the bottom and dry streaks |
| bucket | a liquid surface near the brim | the bare floor and walls | dried dirt on the floor and streaks |
| barrel | the gauge is full, the bung is in | the gauge is bare glass, the bung is out | a film and sludge in the gauge, dirt round the bung hole |

- A closed metal or leather bottle does not show what it holds. The text must say it: the liquid and its litres.
- Dirty and Empty bottles look nearly alike at playing size. The text must say the state first.
- `overlay/<Look>/RM_<Size>_<Material>_Dirt.png` is the dirt alone: grey with alpha, tinted by the grime colour. The Dirty picture is the Empty picture with this
  overlay on it, so the game needs the overlay only if it wants to draw the dirt by itself. Do not install it otherwise.
- The grime colour of today (0.46, 0.38, 0.27) is right for these pictures. If the item knows its last liquid, mix that colour in.

## What the code must change

1. `RM_LiquidContainer` picks the picture. Override `Thing.Graphic` (virtual): path from look, size, material and state, then
   `GraphicDatabase.Get<Graphic_Single>(path, ShaderDatabase.CutoutComplex, drawSize, DrawColor, DrawColorTwo)`. State: `ext.liquid != null` is Full, `ext.dirty`
   is Dirty, else Empty. The look stays the `ThingStyleDef`, which holds one `texPath` and so cannot hold the material.
2. **The icon trap.** `Widgets.GetIconFor(Thing, ...)` (RimWorld 1.7, read in the source) draws `StyleDef.UIIcon` before the thing's own graphic, with one flat
   colour and no mask. In a stockpile list, the inspect pane or trade, a styled steel bottle would show the style's one picture. For our containers take the
   thing's own `Graphic.MatSingle` with its UI shader (the last branch of that method does this). `UIIconOverride` alone loses the mask.
3. `RM_ContainerStyleMath.EmptyWindow` is no longer used: an Empty picture has no red.
4. Style defs and ItemBases: point `texPath` at `<Look>/RM_<Size>_<Material>_Empty` of the default material. `RM_ColoredWaterBottles_Patch.xml` points at
   `Industrial/RM_Bottle`: use `Industrial/RM_Bottle_Glass_Full`. Then delete the twelve old pictures and their masks.
5. Texts that are now false: "The material still colours the cap, handle or hoops" (the Style button) and the comments on the trim.

## The pairs, and what was kept

Of today's twelve pictures none stayed as a file. The Scrapper, Industrial and Futuristic metal buckets and barrels already read as metal; their designs were kept,
and they were painted again because only their trim took the metal's colour, their "empty" was a white liquid, and the Futuristic ones had lit lamps. Every other
picture was false for its material: plastic bottles, an orange plastic pail and a blue plastic drum for steel, wood, leather and glass alike.
The orange of the Modern bucket (the user, 2026-10-24) is now a painted band and grip on the true material.

## Fresh judges, 2026-12-27

Each picture lay in a shuffled, numbered sheet with no names. The question was: what is it, what is it made of, is it full, empty or dirty?

- All 96: the object and the material were named right, with these doubts: "glass or clear plastic", "leather or canvas" for pale leather, and "stone" for a pale
  scrap flask.
- The state was right for every container with an open top, a window or glass. For closed metal and leather bottles: "cannot tell, the closed cap hints at full".
  For open flasks: "probably empty".
- Potion: "None strongly." The first Scrapper glass bottle did read as one ("glowing-looking blue liquid, bubbles, a crooked glass body and a wired neck"), and
  so did the Futuristic one ("like a health potion"); both were designed again.
- On the sheet for the user: "SHOW. The new steel bottles look like steel, and no new dirty picture looks full of brown liquid."
- Weak spots they named: the Scrapper glass bottle looks "more like a small tank with a tap than a bottle"; the Scrapper metal flask is "hard to read" in outline.

## Make them again

- `paint.py` paints one sheet for one container in one material (such as `bottle_metal`) through Codex into `paint/` (key colours: grey material, magenta liquid, green iron). `repaint.py` replaces single columns.
  Both are paid and never give the same picture twice, so the sheets in `paint/` are the source.
- `cut.py` turns `paint/` into `pictures/` and `overlay/`, the same every time. `selftest_containers.py` checks them.
- `FW_MOD=<FlowWorks 0.4.2> HUMAN=ref/person_for_scale.png python3 look.py <out.png>` makes the user's sheet.
