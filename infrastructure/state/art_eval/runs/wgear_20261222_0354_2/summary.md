# art_eval run wgear_20261222_0354_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_suspenders_engi | r1 | apparel/partial | WEAK | regen | **REGEN** | 75.6 | opus band WEAK (model said weak); blocking ['F_NORTH_FACE', 'LAYER_ORDER', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K2'], own blocking ['LAYER_ORDER'] |
| wgear_Accessories_suspenders_heavy | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 43.9 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Accessories_suspenders_simple | r1 | apparel/partial | WEAK | regen | **REGEN** | 72.7 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'FOOTPRINT', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking [] |
| wgear_Accessories_vest_mission | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 38.2 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
