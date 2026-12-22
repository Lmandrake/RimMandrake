# art_eval run wgear_refit_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_HeavyBattleArmor | r1 | apparel/partial | WEAK | regen | **REGEN** | 81.0 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'F_SIZE_JUMP']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K2'], own blocking ['F_SIZE_JUMP'] |
| wgear_HeavyBattleArmor_durasteel | r1 | apparel/partial | WEAK | regen | **REGEN** | 70.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'F_SIZE_JUMP']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K2'], own blocking ['F_SIZE_JUMP'] |
| wgear_CombatSuit_Heavy | r1 | apparel/partial | WEAK | regen | **REGEN** | 62.1 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'F_SIZE_JUMP']; polish ['GARMENT_DRIFT', 'LEGIB_32']; gpt regen: unsettled ['K2'], own blocking ['F_SIZE_JUMP'] |
| wgear_MilitarySuit_militia | r1 | apparel/partial | WEAK | regen | **REGEN** | 75.8 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_SIZE_JUMP'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
