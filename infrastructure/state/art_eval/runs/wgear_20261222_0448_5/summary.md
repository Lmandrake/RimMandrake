# art_eval run wgear_20261222_0448_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CharacterOutfits_Immortalus_SithLords_Nihilus_mask | r2 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 50.6 | opus band WEAK (model said good); blocking ['LUMP', 'F_SIZE_JUMP']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Immortalus_SithLords_Revan_hood | r2 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 49.6 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Immortalus_SithLords_Sion | r2 | apparel/partial | WEAK | regen | **REGEN** | 85.8 | opus band WEAK (model said really_bad); blocking ['F_INCONSISTENT', 'DESC_MISS', 'F_INCONSISTENT']; polish ['LEGIB_32', 'GARMENT_DRIFT']; gpt regen: unsettled ['K3'], own blocking [] |
| wgear_Accessories_bandolier_knife | r3 | apparel/partial | REALLY_BAD | - | **REGEN** | 45.4 | opus band REALLY_BAD (model said really_bad); blocking ['DESC_MISS', 'LAYER_ORDER', 'X_WRONG']; polish [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
