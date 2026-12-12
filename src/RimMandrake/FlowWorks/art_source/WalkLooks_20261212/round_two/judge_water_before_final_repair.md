# Independent water-image judgment — round two

Judged by opening the pictures, without reading renderer source or tests. Read `CLAUDE.md`, ran `control.py hook`, and read `GUIDING_PRINCIPLES.md`, `art_judge_brief.md`, and the owner's complete water note. These are generic fountains with no creature canon. Verdicts concern these offline pictures, not installation, engine behaviour, or acceptance on the owner's behalf.

| Subject / read | Verdict | Visible evidence |
|---|---|---|
| Tiered bowl (A) | **REDO** | The upper pool is continuous and the transparent ribbons are present at all three upper openings. However, the dry/running rim comparison shows the two outer ribbons occupying only part of their carved slot floors: bare stone remains at the outer end of each slot while the ribbon extends toward the neighbouring raised rim section. The central slot and lower outlet read substantially better. |
| Spout pillar (B) | **PASS** | In calm full flow, both side-nozzle streams and the top arcs land comfortably inside the lower pool, with visible water between their impact points and the rim. The lower outlet has a transparent curtain. The top water reads as narrow arcs rather than a mushroom cap. |
| Cairn spring (C): placement and foam | **PASS** | The cascade follows the front carved openings. The white marks sit where each falling segment meets the next exposed stone ledge, and the final impact sits in the pool. The pool and lower ribbon form a coherent water path. |
| Wind | **PASS** | The ordinary wind state gives the lower outlet a visible diagonal. Strong wind visibly carries liquid onto ground beyond the basin; A also has a strongly deflected top jet. This is visible water displacement, not merely a wind label. |
| Very high supply | **REDO for C; PASS for A and B** | A and B grow markedly taller top jets and stronger falls compared with full supply, without a mushroom silhouette. C's 100% and 400% columns retain essentially the same cascade silhouette; a somewhat wider lower curtain and extra white specks do not provide an unmistakable oversupply read, particularly in the 32 px/cell row. Trickle versus full is visible. |
| True scale / play readability | **PASS for fountain identity and silhouette** | At the supplied same-cell scale beside the colonist, the three stone designs remain distinct. Their pool/body shapes stay clear at 32 px/cell. A/B's very high jets and strong-wind displacement remain readable. C's normal/very-high distinction is the separate refusal above. |

The two refusals apply the owner's note under art brief E4, "A candidate that ignores the user's note is REDO."

- **Slot coverage:** owner requirement: "it needs to fill the entire outflow notch in the stone." Evidence: `fountain_R2_rim_geometry.png`, corroborated by `fountain_R2_designA_full.png` and original A dry art. This is a sound, attainable criterion: carved slot floors should carry the ribbon while raised stone sections remain stone. Smallest fix: register and shape the two outer ribbon mouths to the full visible carved floors, including their perspective-sloped outer ends. Passing evidence would show wet flow across those floors without moving it onto the adjacent raised rim. First independent finding in this review.
- **C oversupply read:** owner requirement: "VERY high supply" was to be "a graphical read of the colony water pressure." Evidence: `fountain_designC.png` and C's rows in `scale_fountain.png`. This is a sound, attainable criterion: an oversupplied state should be visually distinguishable from ordinary supply. Smallest fix: make C's excess water visibly exceed its normal cascade read while preserving the retained stone body; demonstrate the difference in the same-scale 100%/400% pair, including 32 px/cell. This does not require a particular new jet design. First independent finding in this review.

Passed constraints applied: see-through water, credible continuous pool placement, central/lower outlet alignment, calm B containment, C impact-foam placement, removal of mushroom-like top water, diagonal wind and ground landing, distinct A/B high pressure, and supplied true-scale/play-scale legibility. No new facing or wind-vector coverage requirement is imposed.

Opened pictures (all via `view_image`):

- `Transient/flowworks_round_two/img/fountain_designA.png`
- `Transient/flowworks_round_two/img/fountain_designB.png`
- `Transient/flowworks_round_two/img/fountain_designC.png`
- `Transient/flowworks_round_two/img/scale_fountain.png`
- `Transient/flowworks_round_two/fountain/fountain_R2_rim_geometry.png`
- `Transient/flowworks_round_two/fountain/fountain_R2_designA_full.png`
- `Transient/flowworks_round_two/fountain/fountain_R2_designB_full.png`
- `Transient/flowworks_round_two/fountain/fountain_R2_designC_full.png`
- `Transient/flowworks_round_two/fountain/fountain_R2_designA_strong_wind.png`
- `Transient/flowworks_round_two/fountain/fountain_R2_designC_strong_wind.png`
- `Transient/flowworks_round_two/fountain/fountain_R2_designA_very_high.png`
- `src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/Fountain/RM_Fountain_A_dry.png`
- `src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/Fountain/RM_Fountain_B_dry.png`
- `src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/Fountain/RM_Fountain_C_dry.png`

Limitations: still images only; no motion, actual engine scale, pressure mapping, alpha compositing, ground wetness consequence, or other facings verified. The frame bounds and physical mapping were supplied by the brief, not independently measured in game. Existing stone design was treated as retained reference. No renderer or art edits, installation, or outside output files were made. The opened Transient evidence is temporary and should be retained with any durable use of this report.
