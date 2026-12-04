#!/usr/bin/env bash
# Rebuild the owner's kept narrow-view sheet (item RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT) on any clone.
# Run from the repo root. The sheet's img/ files are not in git, so a machine other than the one that built it rebuilds.
# On a machine without Archmagi's paths, set RM_GAME_USERDATA, RM_VANILLA_TEX and ARTPIPE_STATE_DIR first.
# Then: prereview.py init + check (the record keeps each verdict whose row fingerprint did not change), and serve with
#   python3 src/RimMandrake/Utils/art/serve_gated.py --sheet Transient/biome_ffar/narrow_back_views_kept_sheet_<date>.html \
#     --decisions Transient/biome_ffar/narrow_back_views_kept_sheet_<date>.decisions.json
set -euo pipefail
R=Transient/nsw_kept_candidates/_record
LEAD='<p>Each creature here has one facing drawn narrower than the other: the front (south) and back (north) of one body should be about the same width, so the creature shrinks when it turns. These are pictures you KEPT, so replacing them is your call. Where a uniform enlargement fixes it, the widened view is shown beside the row at true scale (a blind judge checked each one). Where it cannot (the narrow view is a different drawing), the choice is a redraw from canon and your kept pictures, or keeping them as they are. An untouched row means the agent prefill stands.</p>'
python3 src/RimMandrake/Utils/art/art_sheet.py --subjects $(cat $R/sheet_defs.txt) --reopen $(cat $R/sheet_defs.txt) \
  --references $R/sheet_refs.json --question $R/sheet_question.json --hide-sets _Meat_ --name narrow_back_views_kept \
  --label "Kept creatures whose back or front view is drawn narrower" --lead "$LEAD"
