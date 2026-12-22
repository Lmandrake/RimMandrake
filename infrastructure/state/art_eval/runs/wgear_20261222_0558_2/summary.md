# art_eval run wgear_20261222_0558_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Sith_marauder_neck | r1 | apparel/headgear | WEAK | regen | **REGEN** | 323.3 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'F_EAST_NOT_PROFILE']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Sith_trooper | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 47.8 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_trooper_Helmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 104.7 | opus band WEAK (model said really_bad); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'ALPHA_HALO', 'F_NORTH_FACE']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS', 'WEARER_UNCOVERED'] |
| wgear_Sith_trooper_dulled | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 48.7 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
