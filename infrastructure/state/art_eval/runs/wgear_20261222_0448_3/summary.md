# art_eval run wgear_20261222_0448_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CombatSuit_camo | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 40.7 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CombatSuit_cinnagar | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 44.7 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CombatSuit_echani | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 41.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CombatSuit_electromesh | r1 | apparel/partial | WEAK | regen | **REGEN** | 68.1 | opus band WEAK (model said good); blocking ['DESC_MISS', 'LAYER_ORDER', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
