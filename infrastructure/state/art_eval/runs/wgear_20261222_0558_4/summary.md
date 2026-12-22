# art_eval run wgear_20261222_0558_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Sith_uniform_hat | r1 | apparel/headgear | WEAK | regen | **REGEN** | 81.5 | opus band WEAK (model said good); blocking ['DESC_MISS', 'F_SIZE_JUMP', 'WEARER_UNCOVERED']; polish []; gpt regen: unsettled ['K3'], own blocking [] |
| wgear_Sith_warrior | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 72.0 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_warrior_mask | r1 | apparel/headgear | GOOD | - | **ACCEPT** | 31.1 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |
| wgear_Republic_officer_hat | r2 | apparel/headgear | REALLY_BAD | - | **REGEN** | 61.4 | opus band REALLY_BAD (model said really_bad); blocking ['DESC_MISS', 'F_INCONSISTENT', 'WEARER_UNCOVERED', 'DESC_MISS', 'FOOTPRINT']; polish [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
