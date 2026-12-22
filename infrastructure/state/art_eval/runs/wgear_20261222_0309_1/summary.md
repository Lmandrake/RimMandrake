# art_eval run wgear_20261222_0309_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_vac | r1 | apparel/garment | WEAK | regen | **REGEN** | 76.8 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['LEGIB_32']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED'] |
| wgear_MidBattleArmor | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 38.3 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MidBattleArmor_cinnagar | r1 | apparel/garment | WEAK | regen | **REGEN** | 100.7 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'LAYER_ORDER', 'WEARER_UNCOVERED']; polish []; gpt regen: unsettled ['K2', 'K3'], own blocking ['LAYER_ORDER', 'WEARER_UNCOVERED'] |
| wgear_MidBattleArmor_mando | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 54.0 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
