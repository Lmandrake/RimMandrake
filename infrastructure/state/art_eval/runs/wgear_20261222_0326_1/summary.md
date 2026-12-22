# art_eval run wgear_20261222_0326_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_HeavyBattleArmor_repcom | r1 | apparel/partial | WEAK | regen | **REGEN** | 80.5 | opus band WEAK (model said weak); blocking ['LAYER_ORDER']; polish ['MATERIAL_PAINT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_Helmets_RepComHelmet_HeavyBattleHelmet | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 51.4 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Accessories_bandolier_chewbacca | r1 | apparel/partial | WEAK | regen | **REGEN** | 77.5 | opus band WEAK (model said weak); blocking ['FOOTPRINT', 'F_MISSING', 'DESC_MISS']; polish ['GARMENT_DRIFT']; unreadable ['NORTH_REAR (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2', 'K4'], own blocking ['FOOTPRINT', 'F_MISSING'] |
| wgear_Mandalorian_NeoCrusader | r1 | apparel/partial | WEAK | regen | **REGEN** | 65.8 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
