# art_eval run wgear_20261221_p2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_HeavyBattleArmor_matrix | r1 | apparel/partial | WEAK | regen | **REGEN** | 98.2 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'F_INCONSISTENT', 'F_INCONSISTENT', 'DESC_MISS', 'ALPHA_HALO']; polish []; gpt regen: unsettled ['K1', 'K2', 'K4', 'K5'], own blocking ['F_INCONSISTENT', 'F_INCONSISTENT', 'DESC_MISS', 'ALPHA_HALO'] |
| wgear_Accessories_bandolier_double | r1 | apparel/partial | WEAK | regen | **REGEN** | 90.3 | opus band WEAK (model said weak); blocking ['FOOTPRINT', 'LAYER_ORDER', 'F_INCONSISTENT', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3', 'K4'], own blocking ['FOOTPRINT', 'LAYER_ORDER', 'F_INCONSISTENT', 'DESC_MISS'] |
| wgear_Undersuits_worker | r1 | apparel/garment | WEAK | regen | **REGEN** | 80.4 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'F_INCONSISTENT', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K2', 'K3'], own blocking ['F_INCONSISTENT', 'STYLE_OFF'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#efd193+apparel@v1#ee8d18`
