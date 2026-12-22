# art_eval run wgear_refit_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_HeavyBattleArmor_matrix | r2 | apparel/partial | WEAK | regen | **ESCALATE** | 61.1 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'F_SIZE_JUMP', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'F_SIZE_JUMP']; still failing after 3 regen rounds — one line to the owner |
| wgear_Accessories_poncho | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 50.7 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_gamorrean | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 43.0 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'MATERIAL_PAINT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MilitarySuit_cinnagar | r2 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 54.0 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

## One line each for the owner
- wgear_HeavyBattleArmor_matrix: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
