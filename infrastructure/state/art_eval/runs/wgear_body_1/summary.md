# art_eval run wgear_body_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_MilitarySuit_echani | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 42.2 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'LEGIB_32']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MilitarySuit | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 53.1 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MilitarySuit_davik | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 53.8 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_HeavyBattleArmor | r1 | apparel/partial | WEAK | regen | **REGEN** | 88.7 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'F_EAST_NOT_PROFILE', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
