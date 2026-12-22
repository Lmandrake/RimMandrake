# art_eval run wgear_20261222_0420_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CharacterOutfits_Immortalus_SithLords_Revan | r1 | apparel/garment | GOOD | - | **ACCEPT** | 26.8 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Revan_hood | r1 | apparel/headgear | WEAK | regen | **REGEN** | 70.2 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'F_EAST_NOT_PROFILE']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_EAST_NOT_PROFILE'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Sion | r1 | apparel/partial | WEAK | regen | **REGEN** | 64.8 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Accessories_backpacks_backpack_small | r2 | apparel/headgear | WEAK | regen | **REGEN** | 80.1 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED']; polish ['LEGIB_32', 'GARMENT_DRIFT']; unreadable ['FACE_OPEN']; gpt regen: unsettled ['K1'], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
