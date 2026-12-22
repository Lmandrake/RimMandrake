# art_eval run wgear_20261222_0354_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_backpacks_Rebel_backpack | r2 | apparel/headgear | WEAK | regen | **REGEN** | 127.6 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; unreadable ['FACE_OPEN']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_Accessories_backpacks_Rebel_bedrollbackpack | r2 | apparel/headgear | WEAK | regen | **REGEN** | 111.3 | opus band WEAK (model said weak); blocking ['LAYER_ORDER', 'F_INCONSISTENT', 'FOOTPRINT', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; unreadable ['FACE_OPEN']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['LAYER_ORDER', 'F_INCONSISTENT', 'FOOTPRINT'] |
| wgear_Accessories_backpacks_backpack_big | r2 | apparel/headgear | WEAK | regen | **REGEN** | 71.7 | opus band WEAK (model said weak); blocking ['LAYER_ORDER']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_Accessories_backpacks_backpack_scorch | r2 | apparel/headgear | WEAK | regen | **REGEN** | 72.5 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
