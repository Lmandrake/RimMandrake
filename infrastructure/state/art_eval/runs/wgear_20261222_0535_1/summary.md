# art_eval run wgear_20261222_0535_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Republic_ensign | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 40.2 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Republic_officer | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 42.6 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Republic_officer_hat | r1 | apparel/headgear | REALLY_BAD | - | **REGEN** | 45.5 | opus band REALLY_BAD (model said really_bad); blocking ['DESC_MISS', 'F_INCONSISTENT', 'WEARER_UNCOVERED', 'ALPHA_HALO', 'LAYER_ORDER']; polish ['GARMENT_DRIFT'] |
| wgear_Republic_trooper | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 56.2 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
