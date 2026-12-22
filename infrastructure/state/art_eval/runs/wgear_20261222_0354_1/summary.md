# art_eval run wgear_20261222_0354_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_backpacks_backpack_small | r1 | apparel/headgear | WEAK | regen | **REGEN** | 81.3 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Accessories_bandolier_knife | r1 | apparel/partial | REALLY_BAD | - | **REGEN** | 49.1 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_PAINTED', 'STYLE_OFF', 'X_WRONG']; polish ['LEGIB_32'] |
| wgear_Accessories_bandolier_traveler | r1 | apparel/partial | WEAK | regen | **REGEN** | 79.2 | opus band WEAK (model said weak); blocking ['FOOTPRINT', 'FOOTPRINT', 'F_MISSING', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; unreadable ['NORTH_REAR (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2', 'K3', 'K5'], own blocking ['FOOTPRINT', 'FOOTPRINT', 'F_MISSING'] |
| wgear_Accessories_jacket_smuggler | r1 | apparel/partial | WEAK | regen | **REGEN** | 77.0 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'STYLE_OFF'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
