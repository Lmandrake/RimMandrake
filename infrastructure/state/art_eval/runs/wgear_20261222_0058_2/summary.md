# art_eval run wgear_20261222_0058_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_MidBattleArmor_powersuit | r1 | apparel/garment | WEAK | regen | **REGEN** | 105.9 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'STYLE_OFF', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_LightBattleArmor_powered | r1 | apparel/garment | WEAK | regen | **REGEN** | 86.1 | opus band WEAK (model said good); blocking ['ALPHA_HALO', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['ALPHA_HALO', 'WEARER_UNCOVERED'] |
| wgear_Mandalorian_Supercommando_helmet | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 46.3 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Helmets_RebelHelmet_MilitaryHelmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 70.3 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+apparel@v1#ade4e1`
