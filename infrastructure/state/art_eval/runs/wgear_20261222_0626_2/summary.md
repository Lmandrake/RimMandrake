# art_eval run wgear_20261222_0626_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_light | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 64.1 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF', 'WEARER_UNCOVERED']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_onderonhat_hat | r1 | apparel/headgear | WEAK | regen | **REGEN** | 151.1 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'F_NORTH_FACE', 'FOOTPRINT']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K3'], own blocking [] |
| wgear_Undersuits_rebel | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 49.0 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_rebel_camo | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 42.7 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
