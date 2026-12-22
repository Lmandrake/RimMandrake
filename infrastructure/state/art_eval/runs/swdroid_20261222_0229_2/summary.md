# art_eval run swdroid_20261222_0229_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_jds_Droideka_Sharpshooter_Droid | r1 | droid/droid | WEAK | regen | **REGEN** | 92.4 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'CANON_MISS', 'CANON_MISS', 'CANON_MISS']; polish []; gpt regen: unsettled ['K1', 'K3'], own blocking ['F_INCONSISTENT', 'CANON_MISS'] |
| swdroid_jds_IG_100_MagnaGuards | r1 | droid/droid | WEAK | regen | **REGEN** | 64.8 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |
| swdroid_jds_LR_57_Combat_Droid | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 66.8 | opus band WEAK (model said good); blocking ['CANON_MISS', 'STYLE_CARTOON']; polish ['DROID_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_jds_Pistoeka_Sotage_Droid | r1 | droid/droid | WEAK | regen | **REGEN** | 120.4 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'CANON_MISS', 'CANON_MISS', 'CANON_MISS']; polish ['MATERIAL_PAINT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
