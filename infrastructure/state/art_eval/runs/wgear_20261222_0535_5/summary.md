# art_eval run wgear_20261222_0535_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Jedi_tunic_2 | r2 | apparel/garment | GOOD | - | **ACCEPT** | 22.4 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT'] |
| wgear_Rebel_PaoHat | r2 | apparel/headgear | WEAK | regen | **REGEN** | 80.3 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'F_SIZE_JUMP']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_RebelEngineer_hat | r2 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 57.9 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'ALPHA_HALO']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_RebelPilot | r2 | apparel/partial | WEAK | regen | **REGEN** | 58.6 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_SIZE_JUMP'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
