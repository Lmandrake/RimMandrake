# art_eval run wgear_body_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_poncho | r2 | apparel/partial | WEAK | regen | **REGEN** | 92.6 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['STYLE_OFF', 'DESC_MISS'] |
| wgear_Undersuits_gamorrean | r2 | apparel/garment | WEAK | regen | **REGEN** | 73.4 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'WEARER_UNCOVERED']; polish ['MATERIAL_PAINT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'WEARER_UNCOVERED'] |
| wgear_MilitarySuit_cinnagar | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 37.9 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MidBattleArmor_powersuit | r2 | apparel/garment | WEAK | regen | **REGEN** | 69.9 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_LightBattleArmor | r2 | apparel/garment | GOOD | - | **ACCEPT** | 23.1 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'MATERIAL_PAINT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
