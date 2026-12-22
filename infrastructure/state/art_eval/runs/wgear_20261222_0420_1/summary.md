# art_eval run wgear_20261222_0420_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CharacterOutfits_Immortalus_SithLords_Malgus | r1 | apparel/garment | GOOD | - | **ACCEPT** | 26.7 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |
| wgear_CharacterOutfits_Immortalus_SithLords_Malgus_Mask | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 68.3 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'F_SIZE_JUMP']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Immortalus_SithLords_Nihilus | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 36.9 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Immortalus_SithLords_Nihilus_mask | r1 | apparel/headgear | WEAK | regen | **REGEN** | 91.7 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'DESC_MISS', 'FOOTPRINT', 'F_SIZE_JUMP']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
