# art_eval run wgear_20261222_0058_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_poncho | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 63.8 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_HeavyBattleArmor_matrix | r3 | apparel/partial | WEAK | regen | **ESCALATE** | 63.5 | opus band WEAK (model said really_bad); blocking ['F_INCONSISTENT', 'DESC_MISS', 'WEARER_UNCOVERED', 'DESC_MISS']; polish ['RES_LOW']; gpt regen: unsettled ['K1', 'K2', 'K4'], own blocking ['F_INCONSISTENT', 'DESC_MISS']; still failing after 3 regen rounds — one line to the owner |

## One line each for the owner
- wgear_HeavyBattleArmor_matrix: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+apparel@v1#ade4e1`
