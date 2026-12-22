# art_eval run swdroid_20261222_0246_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_or_Muckraker | r1 | droid/droid | WEAK | regen | **REGEN** | 97.4 | opus band WEAK (model said weak); blocking ['F_INCONSISTENT', 'DESC_MISS']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'DESC_MISS', 'F_EAST_NOT_PROFILE'] |
| swdroid_or_SalvageAssist | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 49.1 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_or_Tactical | r1 | droid/droid | WEAK | regen | **REGEN** | 62.1 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |
| swdroid_kotor_KX12 | r2 | droid/droid | WEAK | regen | **REGEN** | 89.3 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS', 'CANON_MISS']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
