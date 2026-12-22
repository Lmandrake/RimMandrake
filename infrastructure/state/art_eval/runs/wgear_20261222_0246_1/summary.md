# art_eval run wgear_20261222_0246_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Headbands_bandana | r2 | apparel/headgear | WEAK | regen | **REGEN** | 54.7 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_SIZE_JUMP'] |
| wgear_Helmets_CombatHelmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 70.7 | opus band WEAK (model said weak); blocking ['DESC_MISS']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_Sith_apprentice_hood | r2 | apparel/headgear | WEAK | regen | **REGEN** | 103.2 | opus band WEAK (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3', 'K4'], own blocking [] |
| wgear_HeavyBattleArmor | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 47.6 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
