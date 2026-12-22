# art_eval run swdroid_20261222_0246_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_jds_AQ_Battle_Droid | r2 | droid/droid | WEAK | regen | **REGEN** | 88.2 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'CANON_MISS']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_INCONSISTENT'] |
| swdroid_jds_B2_Super_Battle_Droid | r2 | droid/droid | WEAK | strong_accept | **ACCEPT** | 46.4 | opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['DROID_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_jds_BX_Commando_Droids | r2 | droid/droid | GOOD | - | **ACCEPT** | 24.3 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |
| swdroid_jds_Droideka_Sharpshooter_Droid | r2 | droid/droid | WEAK | regen | **REGEN** | 61.5 | opus band WEAK (model said good); blocking ['ALPHA_HALO']; polish ['MATERIAL_PAINT', 'DROID_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['ALPHA_HALO'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
