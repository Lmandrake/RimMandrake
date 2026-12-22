# art_eval run wgear_body_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_HeavyBattleArmor_durasteel | r1 | apparel/partial | WEAK | regen | **REGEN** | 76.9 | opus band WEAK (model said good); blocking ['LAYER_ORDER']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_CombatSuit_Heavy | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 45.7 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MilitarySuit_militia | r1 | apparel/partial | GOOD | - | **ACCEPT** | 20.4 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |
| wgear_Mandalorian_Supercommando | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 37.2 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
