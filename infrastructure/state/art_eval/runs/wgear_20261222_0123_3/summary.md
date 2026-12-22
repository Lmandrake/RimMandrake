# art_eval run wgear_20261222_0123_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Robes_onderon | r1 | apparel/garment | GOOD | - | **ACCEPT** | 25.2 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_Mandalorian_Supercommando | r1 | apparel/partial | REALLY_BAD | - | **REGEN** | 44.4 | opus band REALLY_BAD (model said really_bad); blocking ['F_INCONSISTENT', 'WEARER_UNCOVERED', 'F_INCONSISTENT', 'F_SIZE_JUMP']; polish [] |
| wgear_HeavyBattleArmor | r1 | apparel/partial | WEAK | regen | **REGEN** | 81.5 | opus band WEAK (model said really_bad); blocking ['F_INCONSISTENT', 'F_INCONSISTENT', 'F_SIZE_JUMP', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['F_INCONSISTENT', 'F_INCONSISTENT', 'F_SIZE_JUMP'] |
| wgear_HeavyBattleArmor_durasteel | r1 | apparel/partial | WEAK | regen | **REGEN** | 83.2 | opus band WEAK (model said really_bad); blocking ['F_INCONSISTENT', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
