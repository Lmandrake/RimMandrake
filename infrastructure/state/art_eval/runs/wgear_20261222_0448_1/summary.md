# art_eval run wgear_20261222_0448_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_pack_bedrollbackpack | r1 | apparel/partial | WEAK | regen | **REGEN** | 66.4 | opus band WEAK (model said weak); blocking ['LAYER_ORDER']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_pack_backpack_small | r1 | apparel/partial | WEAK | regen | **REGEN** | 68.9 | opus band WEAK (model said weak); blocking ['LAYER_ORDER', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Traya | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 42.3 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE']; polish ['GARMENT_DRIFT', 'LEGIB_32']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Jolee | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 51.3 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
