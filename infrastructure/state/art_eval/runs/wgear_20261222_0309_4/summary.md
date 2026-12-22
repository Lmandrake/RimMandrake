# art_eval run wgear_20261222_0309_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Helmets_CombatHelmet | r3 | apparel/headgear | WEAK | regen | **REGEN** | 88.9 | opus band WEAK (model said weak); blocking ['ALPHA_HALO', 'ALPHA_HALO', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K3'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Sith_apprentice_hood | r3 | apparel/headgear | WEAK | regen | **REGEN** | 71.7 | opus band WEAK (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'WEARER_UNCOVERED'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
