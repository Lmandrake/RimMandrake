# art_eval run wgear_20261222_0512_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Rebel_PaoHat | r1 | apparel/headgear | WEAK | regen | **REGEN** | 67.1 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Rebel_PaoHat_PaoHat_Goggles | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 57.5 | opus band WEAK (model said weak); blocking ['F_NORTH_FACE']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_RebelEngineer_hat | r1 | apparel/headgear | WEAK | regen | **REGEN** | 79.7 | opus band WEAK (model said good); blocking ['FOOTPRINT', 'F_EAST_NOT_PROFILE']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking [] |
| wgear_RebelPilot | r1 | apparel/partial | WEAK | regen | **REGEN** | 51.2 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_SIZE_JUMP'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
