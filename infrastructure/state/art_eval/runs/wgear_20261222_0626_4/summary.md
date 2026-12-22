# art_eval run wgear_20261222_0626_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Sith_commando_dulled_Helmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 181.0 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'ALPHA_HALO', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['WEARER_UNCOVERED', 'ALPHA_HALO', 'DESC_MISS'] |
| wgear_Sith_marauder_neck | r2 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 49.5 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_trooper_Helmet | r2 | apparel/headgear | REALLY_BAD | - | **REGEN** | 41.1 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'DESC_MISS']; polish [] |
| wgear_Sith_trooper_dulled_Helmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 75.8 | opus band WEAK (model said really_bad); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS', 'WEARER_UNCOVERED'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
