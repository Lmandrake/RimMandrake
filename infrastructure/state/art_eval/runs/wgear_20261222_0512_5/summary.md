# art_eval run wgear_20261222_0512_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_pack_bedrollbackpack | r2 | apparel/partial | WEAK | regen | **REGEN** | 72.3 | opus band WEAK (model said weak); blocking ['LAYER_ORDER']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_pack_backpack_small | r2 | apparel/partial | WEAK | regen | **REGEN** | 74.2 | opus band WEAK (model said weak); blocking ['LAYER_ORDER', 'STYLE_OFF', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_CharacterOutfits_Visas_hood | r2 | apparel/headgear | WEAK | regen | **REGEN** | 67.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'RES_LOW']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_CombatSuit | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 38.5 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
