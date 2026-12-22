# art_eval run wgear_20261222_0326_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Mandalorian_NeoCrusader_hood | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 39.9 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Accessories_backpacks_Rebel_backpack | r1 | apparel/headgear | WEAK | regen | **REGEN** | 69.9 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Accessories_backpacks_Rebel_bedrollbackpack | r1 | apparel/headgear | WEAK | regen | **REGEN** | 91.1 | opus band WEAK (model said really_bad); blocking ['WEARER_UNCOVERED', 'F_SOUTH_NOT_FRONT', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['WEARER_UNCOVERED', 'F_SOUTH_NOT_FRONT', 'STYLE_OFF'] |
| wgear_Accessories_backpacks_backpack_big | r1 | apparel/headgear | WEAK | regen | **REGEN** | 76.0 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'F_INCONSISTENT']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'F_INCONSISTENT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
