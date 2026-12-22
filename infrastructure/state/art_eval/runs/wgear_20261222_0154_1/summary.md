# art_eval run wgear_20261222_0154_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Helmets_HeavyBattleHelmet | r1 | apparel/headgear | GOOD | - | **ACCEPT** | 21.0 | opus band GOOD (model said good); blocking []; polish [] |
| wgear_Sith_apprentice | r1 | apparel/garment | WEAK | regen | **REGEN** | 60.6 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
