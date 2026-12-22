# art_eval run wgear_20261222_0354_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CharacterOutfits_Bastila | r1 | apparel/garment | WEAK | regen | **REGEN** | 82.0 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_HeavyBattleArmor_repcom | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 50.4 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE']; polish ['MATERIAL_PAINT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Accessories_bandolier_chewbacca | r2 | apparel/partial | WEAK | regen | **REGEN** | 74.1 | opus band WEAK (model said good); blocking ['FOOTPRINT', 'FOOTPRINT']; polish []; unreadable ['NORTH_REAR (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['FOOTPRINT', 'FOOTPRINT'] |
| wgear_Mandalorian_NeoCrusader | r2 | apparel/partial | GOOD | - | **ACCEPT** | 23.5 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'MATERIAL_PAINT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
