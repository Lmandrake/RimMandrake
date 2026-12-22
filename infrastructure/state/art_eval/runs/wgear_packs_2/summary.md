# art_eval run wgear_packs_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_pack_backpack | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 47.9 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_pack_backpack_big | r1 | apparel/partial | GOOD | - | **ACCEPT** | 27.0 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT', 'GARMENT_DRIFT'] |
| wgear_pack_backpack_scorch | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 54.1 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_pack_backpack_small | r1 | apparel/partial | WEAK | regen | **REGEN** | 61.1 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS']; same picture already REGEN in run wgear_20261222_0448_1 as round 1: round not advanced |
| wgear_pack_bedrollbackpack | r1 | apparel/partial | GOOD | - | **ACCEPT** | 24.4 | opus band GOOD (model said good); blocking []; polish ['GARMENT_DRIFT', 'MATERIAL_PAINT'] |
| wgear_pack_jetpack_heavy | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 42.0 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
