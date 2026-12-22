# art_eval run wgear_20261222_0512_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Jedi_tunic_1_new | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 62.9 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Jedi_tunic_1_new_alt | r1 | apparel/garment | WEAK | regen | **REGEN** | 62.0 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Jedi_tunic_2 | r1 | apparel/garment | WEAK | regen | **REGEN** | 61.1 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['MATERIAL_PAINT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_Jedi_tunic_3 | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 40.1 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
