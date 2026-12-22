# art_eval run swdroid_20261222_0246_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_kotor_T3 | r2 | droid/droid | WEAK | regen | **REGEN** | 76.2 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS', 'STYLE_CARTOON']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['CANON_MISS', 'CANON_MISS'] |
| swdroid_kotor_R8009 | r2 | droid/droid | WEAK | regen | **REGEN** | 88.4 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'CANON_MISS', 'CANON_MISS', 'CANON_MISS']; polish ['DROID_DRIFT', 'DROID_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['CANON_MISS', 'CANON_MISS', 'CANON_MISS'] |
| swdroid_or_ImperialLabor | r2 | droid/droid | WEAK | strong_accept | **ACCEPT** | 39.0 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_or_SuperTactical | r2 | droid/droid | WEAK | regen | **REGEN** | 69.4 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS']; polish ['MATERIAL_PAINT', 'DROID_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
