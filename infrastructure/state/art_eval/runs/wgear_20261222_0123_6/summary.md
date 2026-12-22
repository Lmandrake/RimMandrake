# art_eval run wgear_20261222_0123_6

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_LightBattleArmor_TSL | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 40.5 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_LightBattleArmor_electromesh | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 56.0 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'DESC_MISS', 'WEARER_UNCOVERED']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_LightBattleArmor_krath | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 48.0 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF', 'WEARER_UNCOVERED']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_gamorrean_hat | r3 | apparel/headgear | REALLY_BAD | - | **REGEN** | 46.5 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'FOOTPRINT']; polish ['GARMENT_DRIFT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
