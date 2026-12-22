# art_eval run wgear_refit_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_MilitarySuit_echani | r1 | apparel/partial | WEAK | regen | **REGEN** | 76.0 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_SIZE_JUMP'] |
| wgear_MilitarySuit | r1 | apparel/partial | WEAK | regen | **REGEN** | 69.7 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_SIZE_JUMP'] |
| wgear_MilitarySuit_davik | r1 | apparel/partial | WEAK | regen | **REGEN** | 68.3 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_SIZE_JUMP'] |
| wgear_Jedi_cloak_1 | r1 | apparel/partial | GOOD | - | **ACCEPT** | 22.2 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
