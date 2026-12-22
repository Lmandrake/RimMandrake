# art_eval run wgear_20261222_0535_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Republic_trooper_Helmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 109.6 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'DESC_MISS', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'DESC_MISS'] |
| wgear_Republic_trooper_TSF | r1 | apparel/garment | GOOD | - | **ACCEPT** | 26.2 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT', 'MATERIAL_PAINT'] |
| wgear_Republic_trooper_TSF_Helmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 106.8 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'ALPHA_HALO']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'ALPHA_HALO'] |
| wgear_Robes_gand | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 59.0 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['GARMENT_DRIFT', 'MATERIAL_PAINT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
