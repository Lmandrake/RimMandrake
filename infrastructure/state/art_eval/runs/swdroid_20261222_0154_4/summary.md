# art_eval run swdroid_20261222_0154_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_kotor_AssaultMk4 | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 64.8 | opus band WEAK (model said good); blocking ['ALPHA_HALO']; polish ['DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_jds_Droideka_Droid | r1 | droid/droid | WEAK | strong_accept | **ACCEPT** | 47.6 | opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['DROID_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| swdroid_or_DUM | r1 | droid/droid | GOOD | - | **ACCEPT** | 25.1 | opus band GOOD (model said good); blocking []; polish ['DROID_DRIFT', 'DROID_DRIFT', 'DROID_DRIFT', 'DROID_DRIFT'] |
| swdroid_or_GNK | r1 | droid/droid | WEAK | regen | **REGEN** | 68.3 | opus band WEAK (model said good); blocking ['F_EAST_NOT_PROFILE']; polish ['DROID_DRIFT', 'SCALE_WRONG']; gpt regen: unsettled ['K1'], own blocking ['F_EAST_NOT_PROFILE'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
