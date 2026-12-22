# art_eval run swdroid_20261222_0154_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_kotor_AssaultMk1 | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 61.5 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_kotor_DevWD | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 38.9 | opus band WEAK (model said good); blocking []; polish ['DROID_DRIFT', 'DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_kotor_T3 | r1 | droid/droid | WEAK | regen | **REGEN** | 81.4 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'CANON_MISS']; polish ['DROID_DRIFT', 'DROID_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'CANON_MISS'] |
| swdroid_kotor_R8009 | r1 | droid/droid | WEAK | regen | **REGEN** | 71.5 | opus band WEAK (model said good); blocking ['CANON_MISS', 'F_INCONSISTENT']; polish ['DROID_DRIFT', 'DROID_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['CANON_MISS', 'F_INCONSISTENT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
