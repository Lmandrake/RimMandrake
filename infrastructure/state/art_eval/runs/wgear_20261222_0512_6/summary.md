# art_eval run wgear_20261222_0512_6

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CombatSuit_electromesh | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 48.8 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['MATERIAL_PAINT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CombatSuit_light | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 41.4 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_pack_jetpack_heavy | r2 | apparel/partial | WEAK | regen | **REGEN** | 91.0 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'DESC_MISS', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['LAYER_ORDER', 'DESC_MISS'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Malgus_Hood | r3 | apparel/headgear | REALLY_BAD | - | **REGEN** | 40.1 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'FOOTPRINT']; polish [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
