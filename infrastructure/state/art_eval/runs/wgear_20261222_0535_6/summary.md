# art_eval run wgear_20261222_0535_6

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_pack_bedrollbackpack | r3 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 44.3 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_pack_backpack_small | r3 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 49.4 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Visas_hood | r3 | apparel/headgear | WEAK | regen | **REGEN** | 78.2 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking [] |
| wgear_pack_jetpack_heavy | r3 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 50.8 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
