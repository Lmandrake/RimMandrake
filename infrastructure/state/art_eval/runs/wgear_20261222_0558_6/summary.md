# art_eval run wgear_20261222_0558_6

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Rebel_PaoHat | r3 | apparel/headgear | GOOD | - | **ACCEPT** | 25.8 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_RebelPilot | r3 | apparel/partial | WEAK | regen | **REGEN** | 107.9 | opus band WEAK (model said good); blocking ['FOOTPRINT', 'FOOTPRINT']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['FOOTPRINT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
