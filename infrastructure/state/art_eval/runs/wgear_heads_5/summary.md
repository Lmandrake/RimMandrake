# art_eval run wgear_heads_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Sith_commando_dulled_Helmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 55.6 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_Sith_trooper_Helmet | r2 | apparel/headgear | GOOD | - | **ACCEPT** | 19.7 | opus band GOOD (model said good); blocking []; polish [] |
| wgear_Sith_trooper_dulled_Helmet | r2 | apparel/headgear | GOOD | - | **ACCEPT** | 18.6 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |
| wgear_Sith_uniform_ensign_hat | r2 | apparel/headgear | WEAK | regen | **REGEN** | 69.8 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
