# art_eval run wgear_borrowed_r1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_RimUtinni_UtinniPatches_Apparel_RUT_DryHood | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 74.0 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_RimUtinni_UtinniPatches_Apparel_RUT_WickingWrap | r1 | apparel/partial | WEAK | regen | **REGEN** | 158.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED'] |
| wgear_RimUtinni_UtinniPatches_Apparel_RUT_SealedSuit | r1 | apparel/garment | WEAK | regen | **REGEN** | 163.8 | opus band WEAK (model said good); blocking ['DESC_MISS', 'LAYER_ORDER']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS', 'DESC_MISS'] |
| wgear_Things_Pawn_Humanlike_Apparel_RM_Warcasket | r1 | apparel/garment | WEAK | regen | **REGEN** | 216.8 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'ALPHA_HALO']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_INCONSISTENT'] |

Models reported: claude-opus-5-6, claude-sonnet-5-6, gemini-4-neon-high · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
