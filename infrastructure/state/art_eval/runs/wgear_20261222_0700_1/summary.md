# art_eval run wgear_20261222_0700_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_headwrap_openheadwrap | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 48.4 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_cosmopolitan | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 40.8 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_czerkaofficer | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 56.5 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_onderonhat_hat | r2 | apparel/headgear | WEAK | regen | **REGEN** | 72.5 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'FOOTPRINT']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
