# art_eval run wgear_heads_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CharacterOutfits_Immortalus_SithLords_Nihilus_mask | r2 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 48.6 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP', 'LUMP']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Immortalus_SithLords_Revan_hood | r2 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 35.5 | opus band WEAK (model said good); blocking ['LUMP']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Visas_hood | r2 | apparel/headgear | GOOD | - | **ACCEPT** | 23.9 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'RES_LOW'] |
| wgear_RebelEngineer_hat | r2 | apparel/headgear | GOOD | - | **ACCEPT** | 29.0 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT', 'GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_GenericMilitaryFatigues_hat | r2 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 37.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_ImperialWorker_helmet | r2 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 50.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Rebel_PaoHat | r2 | apparel/headgear | WEAK | regen | **REGEN** | 95.2 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'F_SIZE_JUMP']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
