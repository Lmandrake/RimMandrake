# art_eval run wgear_20261222_0058_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Jedi_cloak_1_hood | r1 | apparel/headgear | WEAK | regen | **REGEN** | 100.2 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED'] |
| wgear_Undersuits_gamorrean | r1 | apparel/garment | WEAK | regen | **REGEN** | 91.3 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS', 'WEARER_UNCOVERED'] |
| wgear_Helmets_MilitaryHelmet | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 42.3 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MilitarySuit_cinnagar | r1 | apparel/partial | WEAK | regen | **REGEN** | 82.0 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['MATERIAL_PAINT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+apparel@v1#ade4e1`
