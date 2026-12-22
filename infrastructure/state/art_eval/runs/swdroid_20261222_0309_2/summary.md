# art_eval run swdroid_20261222_0309_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_or_FX7 | r2 | droid/droid | GOOD | - | **ACCEPT** | 30.2 | opus band GOOD (model said good); blocking []; polish ['DROID_DRIFT', 'DROID_DRIFT'] |
| swdroid_or_Muckraker | r2 | droid/droid | WEAK | unsure | **REGEN** | 51.7 | opus band WEAK (model said good); blocking []; polish ['DROID_DRIFT', 'DROID_DRIFT']; unreadable ['CANON (n/a on an unconditional item)']; gpt unsure: unsettled ['K1'], own blocking [] |
| swdroid_or_Tactical | r2 | droid/droid | WEAK | regen | **REGEN** | 82.9 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'CANON_MISS', 'STYLE_OFF']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'CANON_MISS'] |
| swdroid_kotor_KX12 | r3 | droid/droid | WEAK | unsure | **REGEN** | 84.8 | opus band WEAK (model said good); blocking ['CANON_MISS', 'DESC_MISS']; polish ['DROID_DRIFT', 'DROID_DRIFT']; gpt unsure: unsettled ['K2'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
