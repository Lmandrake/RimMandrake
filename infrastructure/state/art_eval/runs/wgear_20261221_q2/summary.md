# art_eval run wgear_20261221_q2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Jedi_cloak_1 | r1 | apparel/partial | GOOD | - | **ACCEPT** | 27.9 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_HeavyBattleArmor_matrix | r1 | apparel/partial | WEAK | regen | **REGEN** | 84.5 | opus band WEAK (model said really_bad); blocking ['F_INCONSISTENT', 'F_INCONSISTENT', 'WEARER_UNCOVERED', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1', 'K2', 'K4'], own blocking ['F_INCONSISTENT', 'F_INCONSISTENT', 'DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#2e1549+apparel@v1#ade4e1`
