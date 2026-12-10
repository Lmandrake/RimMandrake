# Ford stones redraw review inputs

Subject: RM_FordStones, FlowWorks TerrainDef, `Terrain/Surfaces/RM_FordStones`.

User request: "Fix: a tileable redraw of separate whole stones (art pipeline), judged by a fresh judge on a 2x2 tile and a 1:1 crop at the join, installed through art.py install (the install now refuses a framed ground)."

Read `GUIDING_PRINCIPLES.md` and `design/RimMandrake/art_judge_brief.md`. Apply the terrain-specific request above and the applicable style and provenance requirements. This is fully opaque repeating ground, with no facings, pawn silhouette, anatomy or species canon. The creature-specific panels and alpha-cutout requirements do not apply. There is no Star Wars canon entry for flat ford stones. The TerrainDef is `src/RimMandrake/FlowWorks/Defs/Rivers/RM_FordStones.xml`; stones are layered over shallow moving water, untinted white, with FadeRough outside borders. The previous PNG at HEAD is the palette and material reference, not an owner-kept picture.

Open the candidate and all panels in this folder: tile_2x2.png shows the exact repeated pixels; join_vertical_1to1.png and join_horizontal_1to1.png show the centre of each edge at native resolution; join_corner_1to1.png shows the four-way corner. Also look at play_zoom_2x2.png, the repeated field at 32 pixels per game cell. Inspect stone silhouettes, uniform brightness, the repeat join and the interior: separate solid whole stones, continuous at wrapped edges, with natural wet gaps; no dark frame, grid, cut-off stone, fused stones, cross-fade ghosts or new interior bands. Numeric seam readings do not decide the visual verdict.

The fresh judge gets only these files and the written constraints, not the maker's verdict. Return one KEEP, REDO or UNSURE with concrete image evidence. A REDO quotes the violated requirement and supplies the refusal contract from the art judge brief, including an attainable repair and an assessment of the criterion. State which image panels were actually opened. The maker records the candidate byte hash, all panel hashes and the verdict in the delegated record. Keep the review to the supplied art. Do not edit the PNG, publish, or close the ticket.
