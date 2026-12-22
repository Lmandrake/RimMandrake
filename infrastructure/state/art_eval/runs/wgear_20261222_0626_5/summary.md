# art_eval run wgear_20261222_0626_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Sith_uniform_ensign_hat | r2 | apparel/headgear | WEAK | regen | **REGEN** | 249.5 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'DESC_MISS', 'F_SIZE_JUMP', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Sith_uniform_hat | r2 | apparel/headgear | WEAK | regen | **REGEN** | 98.0 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K2'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Republic_officer_hat | r3 | apparel/headgear | WEAK | regen | **ESCALATE** | 70.3 | opus band WEAK (model said really_bad); blocking ['DESC_MISS', 'F_INCONSISTENT', 'WEARER_UNCOVERED', 'ALPHA_HALO']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3', 'K4'], own blocking []; still failing after 3 regen rounds — one line to the owner |
| wgear_Republic_trooper_Helmet | r3 | apparel/headgear | WEAK | regen | **REGEN** | 172.3 | opus band WEAK (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'F_INCONSISTENT', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3', 'K4'], own blocking [] |

## One line each for the owner
- wgear_Republic_officer_hat: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
