# art_eval run wgear_20261222_0420_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_backpacks_Rebel_bedrollbackpack | r3 | apparel/headgear | WEAK | regen | **REGEN** | 84.5 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'LAYER_ORDER']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking [] |
| wgear_Accessories_backpacks_backpack_big | r3 | apparel/headgear | WEAK | regen | **REGEN** | 82.1 | opus band WEAK (model said weak); blocking ['FOOTPRINT', 'STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['FOOTPRINT'] |
| wgear_Accessories_backpacks_backpack_scorch | r3 | apparel/headgear | WEAK | regen | **REGEN** | 97.0 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'F_INCONSISTENT', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; unreadable ['FACE_OPEN']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['WEARER_UNCOVERED', 'F_INCONSISTENT', 'STYLE_OFF'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
