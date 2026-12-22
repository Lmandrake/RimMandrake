# art_eval run wgear_20261222_0626_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_civilian | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 47.3 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'WEARER_UNCOVERED']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_cosmopolitan | r1 | apparel/garment | WEAK | regen | **REGEN** | 96.1 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Undersuits_czerka | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 87.5 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_czerkaofficer | r1 | apparel/garment | WEAK | regen | **REGEN** | 99.7 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_INCONSISTENT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
