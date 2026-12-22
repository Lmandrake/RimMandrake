# art_eval run wgear_20261222_0420_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_bandolier_knife | r2 | apparel/partial | WEAK | regen | **REGEN** | 81.9 | opus band WEAK (model said good); blocking ['FOOTPRINT', 'FOOTPRINT']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['FOOTPRINT', 'FOOTPRINT'] |
| wgear_Accessories_bandolier_traveler | r2 | apparel/partial | WEAK | regen | **REGEN** | 76.0 | opus band WEAK (model said weak); blocking ['F_MISSING', 'FOOTPRINT']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; unreadable ['NORTH_REAR (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['F_MISSING', 'DESC_MISS'] |
| wgear_Accessories_jacket_smuggler | r2 | apparel/partial | GOOD | - | **ACCEPT** | 25.5 | opus band GOOD (model said good); blocking []; polish ['MATERIAL_PAINT', 'GARMENT_DRIFT'] |
| wgear_Accessories_suspenders_engi | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 38.0 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
