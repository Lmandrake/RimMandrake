# art_eval run wgear_20261222_0700_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_rebel_camo2 | r2 | apparel/partial | WEAK | regen | **REGEN** | 77.6 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K2'], own blocking [] |
| wgear_Undersuits_trendy | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 45.6 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_headwrap_maskedheadwrap | r2 | apparel/headgear | GOOD | - | **ACCEPT** | 21.1 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_Sith_commando_dulled_Helmet | r3 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 36.3 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
