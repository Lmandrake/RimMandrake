# art_eval run swdroid_20261222_0154_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_kotor_SentWD | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 39.3 | opus band WEAK (model said good); blocking []; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_or_ImperialLabor | r1 | droid/droid | WEAK | regen | **REGEN** | 62.0 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'DESC_MISS']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2'], own blocking ['STYLE_OFF', 'DESC_MISS'] |
| swdroid_or_MSE | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 43.0 | opus band WEAK (model said good); blocking ['DUPLICATE']; polish ['DROID_DRIFT', 'DROID_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_or_SuperTactical | r1 | droid/droid | WEAK | regen | **REGEN** | 117.5 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'CANON_MISS', 'CANON_MISS', 'F_INCONSISTENT', 'STYLE_CARTOON']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['CANON_MISS', 'CANON_MISS', 'CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
