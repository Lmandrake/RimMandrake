# art_eval run wgear_20261222_0535_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Robes_trenchcoat | r1 | apparel/partial | WEAK | regen | **REGEN** | 66.6 | opus band WEAK (model said good); blocking ['DESC_MISS', 'DESC_MISS', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_Sith_assassin | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 55.4 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_assassin_mask | r1 | apparel/headgear | WEAK | regen | **REGEN** | 68.0 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED'] |
| wgear_Sith_commando | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 39.9 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
