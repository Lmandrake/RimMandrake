# art_eval run swdroid_grey_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_kotor_AssaultMk1 | r1 | droid/droid | WEAK | regen | **REGEN** | 62.6 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_EAST_NOT_PROFILE'] |
| swdroid_kotor_AssaultMk4 | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 45.9 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_kotor_DevWD | r1 | droid/droid | WEAK | unsure | **REGEN** | 47.7 | opus band WEAK (model said good); blocking []; polish ['DROID_DRIFT', 'SCALE_WRONG', 'MATERIAL_PAINT']; unreadable ['CANON (n/a on an unconditional item)']; gpt unsure: unsettled ['K1'], own blocking [] |
| swdroid_kotor_GE3 | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 58.6 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['DROID_DRIFT', 'DROID_DRIFT', 'SCALE_WRONG']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
