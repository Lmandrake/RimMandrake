# art_eval run wgear_20261222_0721_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_onderonhat_hat | r3 | apparel/headgear | REALLY_BAD | - | **REGEN** | 44.3 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'F_NORTH_FACE']; polish ['GARMENT_DRIFT'] |
| wgear_Undersuits_rebel_camo2 | r3 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 38.6 | opus band WEAK (model said good); blocking ['DESC_MISS', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
