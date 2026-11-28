# BOUNDARY: scale panel sizes of style defs

Code: `src/RimMandrake/Utils/art/scale_panel.py` (`Resolver.size` and the ThingStyleDef path it takes).
Item: `RIMMANDRAKE_SIZE_STYLE_DEF_ROWS_TANKS_SHRANK_TO_ONE_CELL`. Tests: `src/RimMandrake/Utils/art/selftest_scale_style_defs.py`.

This page covers the ThingStyleDef path of the size resolver. The rest of `scale_panel.py` (animals, plants, the
rendering) has no page yet.

## WHY

`art_sheet --subjects <ThingStyleDef>` drew a look at a 1-cell FALLBACK size. On 2026-11-22 the industrial look of
the 2x2 liquid tank (`RM_LiquidTank_Industrial`) stood 1 cell wide beside the human. The resolver looked only for a
ThingDef of the row's name, and a ThingStyleDef is not a ThingDef. The workaround was a `--textures` manifest with
the sizes typed by hand.

## ACCEPTS

A sheet row `{key, defNames, kind}` whose name is a ThingStyleDef in the live def dump (`defs.sqlite`). The engine
draws a styled thing with the style's `graphicData`, or with the thing's own when the style has none, on the thing's
`size` footprint. The resolver finds the thing in this order:

- a StyleCategoryDef whose `thingDefStyles` pairs the style with a ThingDef (the engine's own link);
- else the longest `_`-prefix of the style's name that is a ThingDef (FlowWorks pairs `<thing>_<look>` in C#,
  `PipeStyles.StyleDefName`; no def links them).

## PROMISES

- **a-style-def-is-sized-on-the-footprint-of-its-thing.** A ThingStyleDef row is measured: the style's drawSize and
  drawOffset, on the footprint of the ThingDef it styles. The source names the style, the thing and how the thing was
  found, and cross-checks the drawSize against the style's own XML.
- **a-style-category-link-beats-the-name.** When a StyleCategoryDef links the style to a ThingDef, that ThingDef is the
  thing, whatever the style's name starts with.
- **a-style-with-no-graphic-draws-its-things-graphic.** A style with no texPath of its own is sized from the thing's
  graphicData, and the source says so.
- **a-style-of-no-thing-keeps-a-fallback-footprint.** A style that no StyleCategoryDef links and whose name has no
  ThingDef prefix keeps its own drawSize on a 1x1 footprint, with status `fallback` and FALLBACK in its source.
- **a-thing-def-row-is-sized-as-before.** A row whose name is a ThingDef is sized from that ThingDef, never as a style.
- **a-def-in-no-table-keeps-the-one-cell-fallback.** A name that is no ThingDef, no ThingStyleDef and no UI-only def
  keeps the 1-cell FALLBACK.

## DOES NOT SURVIVE

- **a-style-named-after-another-thing.** A style that no def links, whose name starts with the defName of a ThingDef it
  does not style, is drawn on that ThingDef's footprint. No such style is known in our mods.
- **a-style-newer-than-the-dump.** A ThingStyleDef absent from the live dump is not read from source XML; it keeps the
  1-cell FALLBACK until the dump is rebuilt.

## Offline simulation

Yes: the tests build a small `defs.sqlite` and the deployed XML in a temp dir and run the real `Resolver` on it.
