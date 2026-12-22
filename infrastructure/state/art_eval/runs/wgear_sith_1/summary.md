# art_eval run wgear_sith_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CharacterOutfits_Immortalus_SithLords_Capes_JediRevan | r1 | apparel/partial | WEAK | regen | **REGEN** | 104.0 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'WEARER_UNCOVERED']; polish []; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Capes_Malak | r1 | apparel/partial | REALLY_BAD | - | **REGEN** | 50.0 | opus band REALLY_BAD (model said really_bad); blocking ['DESC_MISS', 'F_INCONSISTENT', 'X_WRONG']; polish ['GARMENT_DRIFT'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Capes_Nihilus | r1 | apparel/partial | GOOD | - | **ACCEPT** | 21.7 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
