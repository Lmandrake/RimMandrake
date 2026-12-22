# art_eval run wgear_20261221_q1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Robes_jawa | r1 | apparel/garment | GOOD | - | **ACCEPT** | 30.0 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_Robes_jawa_hood | r1 | apparel/headgear | WEAK | regen | **REGEN** | 63.0 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_EAST_NOT_PROFILE'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#2e1549+apparel@v1#ade4e1`
