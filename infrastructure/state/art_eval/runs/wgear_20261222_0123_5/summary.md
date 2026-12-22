# art_eval run wgear_20261222_0123_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_LightBattleArmor_powered | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 49.7 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'STYLE_OFF', 'WEARER_UNCOVERED']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Helmets_RebelHelmet_MilitaryHelmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 67.2 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Helmets_RepPilotHelmet_MilitaryHelmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 74.3 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_LightBattleArmor | r2 | apparel/garment | GOOD | - | **ACCEPT** | 24.0 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'MATERIAL_PAINT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
