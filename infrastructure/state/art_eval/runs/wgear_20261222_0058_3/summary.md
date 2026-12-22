# art_eval run wgear_20261222_0058_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Helmets_RepPilotHelmet_MilitaryHelmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 95.2 | opus band WEAK (model said weak); blocking ['ALPHA_HALO', 'DESC_MISS', 'F_SIZE_JUMP']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['ALPHA_HALO', 'DESC_MISS'] |
| wgear_Helmets_TotJMilHelmet_MilitaryHelmet | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 45.2 | opus band WEAK (model said good); blocking ['ALPHA_HALO']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_LightBattleArmor | r1 | apparel/garment | WEAK | regen | **REGEN** | 104.1 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'ALPHA_HALO', 'STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'ALPHA_HALO'] |
| wgear_LightBattleArmor_TSL | r1 | apparel/garment | WEAK | regen | **REGEN** | 94.7 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'ALPHA_HALO', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'ALPHA_HALO'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+apparel@v1#ade4e1`
