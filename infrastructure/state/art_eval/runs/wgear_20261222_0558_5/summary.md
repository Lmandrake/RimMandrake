# art_eval run wgear_20261222_0558_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Republic_trooper_Helmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 95.7 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'F_SIZE_JUMP', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_Republic_trooper_TSF_Helmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 108.2 | opus band WEAK (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'ALPHA_HALO']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'ALPHA_HALO'] |
| wgear_Robes_trenchcoat | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 60.1 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_commando_Helmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 65.5 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
