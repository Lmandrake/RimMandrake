# art_eval run wgear_20261221_q3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_bandolier_double | r1 | apparel/partial | WEAK | regen | **REGEN** | 60.7 | opus band WEAK (model said weak); blocking ['FOOTPRINT']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['FOOTPRINT'] |
| wgear_Undersuits_worker | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 44.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'MATERIAL_PAINT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#2e1549+apparel@v1#ade4e1`
