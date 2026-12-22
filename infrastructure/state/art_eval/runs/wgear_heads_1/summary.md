# art_eval run wgear_heads_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Helmets_LightBattleHelmet | r1 | apparel/headgear | GOOD | - | **ACCEPT** | 27.0 | opus band GOOD (model said good); blocking []; polish ['RES_LOW', 'GARMENT_DRIFT'] |
| wgear_Mandalorian_Supercommando_helmet | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 41.4 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Mandalorian_NeoCrusader_hood | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 38.6 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Helmets_RepComHelmet_HeavyBattleHelmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 64.2 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1'], own blocking ['F_EAST_NOT_PROFILE'] |
| wgear_CharacterOutfits_Immortalus_SithLords_JediRevan_hood | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 39.2 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Helmets_TotJMilHelmet_MilitaryHelmet | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 60.0 | opus band WEAK (model said good); blocking ['ALPHA_HALO']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
