# art_eval run swdroid_grey_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_kotor_KM1MD | r1 | droid/droid | WEAK | unsure | **REGEN** | 64.5 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt unsure: unsettled ['K2'], own blocking [] |
| swdroid_or_Protocol | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 45.8 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['SCALE_WRONG', 'DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_or_SalvageAssist | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 48.9 | opus band WEAK (model said good); blocking []; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_kotor_HK | r2 | droid/droid | WEAK | strong_accept | **ACCEPT** | 50.6 | opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['DROID_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
