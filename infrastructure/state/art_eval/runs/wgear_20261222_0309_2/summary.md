# art_eval run wgear_20261222_0309_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_MidBattleArmor_verpine | r1 | apparel/garment | WEAK | regen | **REGEN** | 84.6 | opus band WEAK (model said good); blocking ['LAYER_ORDER', 'DESC_MISS', 'STYLE_OFF', 'F_EAST_NOT_PROFILE', 'WEARER_UNCOVERED']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['LAYER_ORDER', 'DESC_MISS'] |
| wgear_Undersuits_smuggler | r1 | apparel/partial | GOOD | - | **ACCEPT** | 25.3 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_Sith_apprentice | r2 | apparel/garment | WEAK | regen | **ESCALATE** | 69.5 | opus band WEAK (model said good); blocking ['DESC_MISS', 'DESC_MISS', 'LAYER_ORDER']; polish []; gpt regen: unsettled ['K3'], own blocking ['LAYER_ORDER']; still failing after 3 regen rounds — one line to the owner |
| wgear_Jedi_cloak_1_hood | r3 | apparel/headgear | WEAK | regen | **REGEN** | 92.9 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking [] |

## One line each for the owner
- wgear_Sith_apprentice: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
