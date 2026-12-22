# art_eval run wgear_20261222_0448_6

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_bandolier_traveler | r3 | apparel/partial | WEAK | regen | **REGEN** | 82.3 | opus band WEAK (model said good); blocking ['FOOTPRINT', 'F_MISSING', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; unreadable ['NORTH_REAR (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2', 'K4'], own blocking ['F_MISSING'] |
| wgear_Accessories_suspenders_simple | r3 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 59.5 | opus band WEAK (model said good); blocking ['FOOTPRINT', 'FOOTPRINT', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Bastila | r3 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 54.0 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'LAYER_ORDER', 'WEARER_UNCOVERED']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Immortalus_SithLords_Capes_JediRevan | r3 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 57.3 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
