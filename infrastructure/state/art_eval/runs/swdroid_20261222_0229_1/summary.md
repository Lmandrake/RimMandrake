# art_eval run swdroid_20261222_0229_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_jds_B2_Super_Battle_Droid | r1 | droid/droid | WEAK | regen | **REGEN** | 64.0 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |
| swdroid_jds_BX_Commando_Droids | r1 | droid/droid | WEAK | regen | **REGEN** | 74.5 | opus band WEAK (model said good); blocking ['CANON_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |
| swdroid_jds_DSD1_Dwarf_Spider_Droid | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 55.5 | opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['DROID_DRIFT', 'SCALE_WRONG']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_jds_Demolition_Droid | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 42.7 | opus band WEAK (model said good); blocking []; polish ['DROID_DRIFT', 'DROID_DRIFT', 'DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
