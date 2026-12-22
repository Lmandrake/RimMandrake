# art_eval run wgear_20261222_0535_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Sith_commando_Helmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 71.2 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_GenericMilitaryFatigues_hat | r2 | apparel/headgear | WEAK | regen | **REGEN** | 65.8 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_ImperialWorker_helmet | r2 | apparel/headgear | WEAK | regen | **REGEN** | 57.7 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED'] |
| wgear_Jedi_tunic_1_new_alt | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 41.7 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
