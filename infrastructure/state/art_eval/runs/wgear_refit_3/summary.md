# art_eval run wgear_refit_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Mandalorian_Supercommando | r1 | apparel/partial | WEAK | regen | **REGEN** | 65.7 | opus band WEAK (model said weak); blocking ['F_SIZE_JUMP', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_SIZE_JUMP'] |
| wgear_Accessories_vest_scout | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 39.3 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_apprentice | r1 | apparel/garment | WEAK | regen | **REGEN** | 64.7 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_MidBattleArmor_powersuit | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 53.2 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
