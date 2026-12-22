# art_eval run wgear_20261222_0021_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Helmets_LightBattleHelmet | r1 | apparel/headgear | GOOD | - | **ACCEPT** | 29.1 | opus band GOOD (model said good); blocking []; polish ['RES_LOW'] |
| wgear_Robes_jawa_hood | r2 | apparel/headgear | WEAK | regen | **REGEN** | 67.4 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'MATERIAL_PAINT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_HeavyBattleArmor_matrix | r2 | apparel/partial | WEAK | regen | **REGEN** | 82.4 | opus band WEAK (model said really_bad); blocking ['ALPHA_HALO', 'F_INCONSISTENT', 'DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['ALPHA_HALO', 'F_INCONSISTENT', 'DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+apparel@v1#ade4e1`
