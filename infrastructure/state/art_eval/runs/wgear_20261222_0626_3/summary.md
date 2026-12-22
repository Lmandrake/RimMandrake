# art_eval run wgear_20261222_0626_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_rebel_camo2 | r1 | apparel/partial | WEAK | regen | **REGEN** | 69.2 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_Undersuits_trendy | r1 | apparel/garment | WEAK | regen | **REGEN** | 144.6 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_INCONSISTENT'] |
| wgear_Undersuits_worker_czerka | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 52.2 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_headwrap_maskedheadwrap | r1 | apparel/headgear | WEAK | regen | **REGEN** | 81.0 | opus band WEAK (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['RES_LOW', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
