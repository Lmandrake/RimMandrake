# Codex graphics review 2: the AFTER renders (2026-12-12)

Prompt: `codex_prompt_2.md` in this folder. Renders: `D:\ClaudeWork\rimmandrake\showings\flowworks_pit_edge_joins_20261212\`.
Model: `src/RimMandrake/FlowWorks/model/pitedges.py` (draw: `pitedges_render.py`). Codex's answer stands below unedited.

## What was done with each refusal

- `three_floors_meet` and `stair_unequal`, N/E (the foot step): repaired. Where a coplanar wall on one floor meets a
  deeper drop at the three-depth vertex, the model now draws a foot wedge (`wedge_w/e` under the north face,
  `wedge_nw/ne` beside a side strip) so the shallower band's foot runs into the deeper band's foot with no sudden step.
  The model's `foot_step` check is red on the old rules (24 cases) and green on the new.
- `ridge_1_wide`, the south corner returns: kept, with a reason. The square south of the 6 m strip is a higher floor
  (the ridge at 1 m), and the shoulder is the rear-facing join where a deeper strip runs into a shallower floor's piece;
  Codex accepted the same rear-facing shoulder at the shelf's north edge (`shelf_beside_rim`, `three_floors_meet` S/W).
  The two drops differ (10 vs 6 notches), and the drop law ("equal drops show equal walls") makes their widths differ.

## Codex's answer

I would **refuse two face joins in both sheets**:

- **`ridge_1_wide`, all four columns; picture 6:** the southern corner returns still mismatch their neighbours. In the vertical ridge, small shoulders appear where the long side strips enter the bottom returns. In the horizontal ridge, the returns finish above the adjoining front band’s foot. In sheet A, the strip uses \(W(10)\approx0.298\), but the return uses \(W(6)\approx0.244\); their corresponding heights also differ. **Fix:** plan a split transition for the unequal side and end depths, sharing vertices with both adjoining faces. One constant-drop corner quad cannot satisfy both.

- **`three_floors_meet` and `stair_unequal`, N/E columns:** at the central three-depth vertex, the shallower block’s visible corner return is missing. In N, the taller front band ends with an abrupt vertical cutoff beside the shorter band; in E, the side strip changes width abruptly below the junction. **Cause:** `step_plan_new` only emits a diagonal corner piece when both cardinal neighbours are at least as deep as this cell. **Fix:** explicitly construct and clip the mixed-depth return against the intermediate floor’s face; retain each wall’s own drop law.

The acceptable points are:

- **Picture 1; `plateau_3x3`, all columns:** continuous returns, aligned feet, clean outline and lip.
- **Picture 5; `plateau_1x1`, all columns:** pillar shoulders and premature corner feet are corrected.
- **Pictures 2 and 4; `l_shelf_at_rim`, all columns:** both rim terminations respect the shelf inset; the elbow is closed cleanly.
- **Picture 3; `notch_in_rim`, all columns:** clean shoulders, even outline, and no line across the open mouth.
- **`pit_in_floor`, all columns:** faces and outlines meet continuously.
- **`shelf_beside_rim`, all columns:** front and rear terminations read correctly.
- **`peninsula`, all columns:** attached end and exposed corners read correctly.
- **`diagonal_edge`, all columns:** the stepped boundary reads continuously.
- **`three_floors_meet` and `stair_unequal`, S/W:** the rear-facing junctions read correctly.
- **Lip coverage:** no visible doubled whitening or isolated empty corner notch in these renders.
- **Plain pit corner’s diagonal seam:** acceptable to keep; it is continuous and consistent with the shipped projection convention.