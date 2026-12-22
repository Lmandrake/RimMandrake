# art_eval run wgear_20261222_0326_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_backpacks_backpack_scorch | r1 | apparel/headgear | WEAK | regen | **REGEN** | 95.4 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'F_INCONSISTENT', 'STYLE_OFF']; polish []; unreadable ['FACE_OPEN']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'F_INCONSISTENT'] |
| wgear_Undersuits_vac | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 36.4 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MidBattleArmor_cinnagar | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 47.8 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MidBattleArmor_verpine | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 36.9 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
