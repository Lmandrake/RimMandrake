# art_eval run wgear_20261222_0512_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_GenericMilitaryFatigues | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 43.6 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_GenericMilitaryFatigues_hat | r1 | apparel/headgear | WEAK | regen | **REGEN** | 64.5 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'STYLE_OFF'] |
| wgear_ImperialWorker_helmet | r1 | apparel/headgear | REALLY_BAD | - | **REGEN** | 48.4 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'LAYER_ORDER', 'DESC_MISS', 'F_EAST_NOT_PROFILE']; polish [] |
| wgear_Jedi_tunic_1 | r1 | apparel/garment | GOOD | - | **ACCEPT** | 26.5 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
