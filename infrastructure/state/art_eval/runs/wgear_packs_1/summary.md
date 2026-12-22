# art_eval run wgear_packs_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_pack_backpack | r1 | apparel/partial | WEAK | regen | **REGEN** | 92.2 | opus band WEAK (model said weak); blocking ['LAYER_ORDER', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['LAYER_ORDER'] |
| wgear_pack_backpack_big | r1 | apparel/partial | WEAK | regen | **REGEN** | 70.3 | opus band WEAK (model said weak); blocking ['LAYER_ORDER', 'F_INCONSISTENT', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['LAYER_ORDER', 'F_INCONSISTENT'] |
| wgear_pack_backpack_scorch | r1 | apparel/partial | WEAK | regen | **REGEN** | 89.8 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'LAYER_ORDER', 'STYLE_OFF']; polish ['LEGIB_32']; gpt regen: unsettled ['K2'], own blocking ['LAYER_ORDER'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
