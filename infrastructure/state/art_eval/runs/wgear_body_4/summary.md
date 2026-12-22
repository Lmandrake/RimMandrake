# art_eval run wgear_body_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Robes_onderon | r1 | apparel/garment | GOOD | - | **ACCEPT** | 25.6 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_Jedi_cloak_1 | r1 | apparel/partial | GOOD | - | **ACCEPT** | 20.8 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |
| wgear_Accessories_vest_scout | r1 | apparel/partial | GOOD | - | **ACCEPT** | 19.3 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |
| wgear_HeavyBattleArmor_matrix | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 50.5 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
