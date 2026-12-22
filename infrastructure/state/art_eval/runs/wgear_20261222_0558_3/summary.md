# art_eval run wgear_20261222_0558_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Sith_trooper_dulled_Helmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 91.3 | opus band WEAK (model said really_bad); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'F_INCONSISTENT', 'F_NORTH_FACE']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'F_INCONSISTENT'] |
| wgear_Sith_uniform | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 97.5 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_uniform_ensign | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 72.1 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_uniform_ensign_hat | r1 | apparel/headgear | WEAK | regen | **REGEN** | 65.6 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
