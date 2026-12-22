# art_eval run swdroid_20261222_0246_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_or_BX | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 48.5 | opus band WEAK (model said good); blocking ['CANON_MISS', 'STYLE_CARTOON']; polish ['DROID_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_or_Droideka | r1 | droid/droid | GOOD | - | **ACCEPT** | 23.9 | opus band GOOD (model said good); blocking []; polish ['DROID_DRIFT', 'DROID_DRIFT'] |
| swdroid_or_FX7 | r1 | droid/droid | WEAK | regen | **REGEN** | 87.1 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'F_EAST_NOT_PROFILE']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'F_EAST_NOT_PROFILE'] |
| swdroid_or_Magnaguard | r1 | droid/droid | WEAK | regen | **REGEN** | 56.6 | opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
