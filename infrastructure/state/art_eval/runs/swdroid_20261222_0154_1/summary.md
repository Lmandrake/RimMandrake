# art_eval run swdroid_20261222_0154_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_kotor_KM1MD | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 51.5 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_kotor_GE3 | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 43.8 | opus band WEAK (model said good); blocking ['F_INCONSISTENT']; polish ['DROID_DRIFT', 'DROID_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_kotor_KX12 | r1 | droid/droid | WEAK | regen | **REGEN** | 89.7 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'DESC_MISS']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS'] |
| swdroid_or_Protocol | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 45.5 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_CARTOON']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
