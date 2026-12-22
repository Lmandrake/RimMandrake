# art_eval run wgear_20261222_0021_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_scum | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 65.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'ALPHA_HALO']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Undersuits_gamorrean_hat | r1 | apparel/headgear | REALLY_BAD | - | **REGEN** | 50.6 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'FOOTPRINT']; polish ['GARMENT_DRIFT'] |
| wgear_Accessories_poncho | r1 | apparel/partial | WEAK | regen | **REGEN** | 72.0 | opus band WEAK (model said weak); blocking ['STYLE_OFF', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['STYLE_OFF', 'DESC_MISS'] |
| wgear_Accessories_vest_scout | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 38.5 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+apparel@v1#ade4e1`
