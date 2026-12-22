# art_eval run wgear_20261222_0626_6

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Republic_trooper_TSF_Helmet | r3 | apparel/headgear | WEAK | regen | **ESCALATE** | 163.9 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'ALPHA_HALO']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking []; still failing after 3 regen rounds — one line to the owner |
| wgear_Sith_commando_Helmet | r3 | apparel/headgear | WEAK | regen | **ESCALATE** | 93.8 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'ALPHA_HALO', 'F_EAST_NOT_PROFILE']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['WEARER_UNCOVERED', 'F_EAST_NOT_PROFILE']; still failing after 3 regen rounds — one line to the owner |

## One line each for the owner
- wgear_Republic_trooper_TSF_Helmet: ESCALATE — still failing after 3 regen rounds — one line to the owner
- wgear_Sith_commando_Helmet: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
