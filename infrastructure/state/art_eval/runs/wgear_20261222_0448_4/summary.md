# art_eval run wgear_20261222_0448_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CombatSuit_light | r1 | apparel/partial | WEAK | regen | **REGEN** | 73.8 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking [] |
| wgear_pack_jetpack_heavy | r1 | apparel/partial | WEAK | regen | **REGEN** | 70.6 | opus band WEAK (model said weak); blocking ['LAYER_ORDER', 'DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Malak | r2 | apparel/garment | GOOD | - | **ACCEPT** | 27.8 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Malgus_Hood | r2 | apparel/headgear | REALLY_BAD | - | **REGEN** | 37.9 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
