# art_eval run swdroid_20261222_0229_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| swdroid_jds_ST_Super_Tactical_Droid | r1 | droid/droid | WEAK | regen | **REGEN** | 103.2 | opus band WEAK (model said weak); blocking ['CANON_MISS', 'CANON_MISS', 'CANON_MISS', 'CANON_MISS', 'CANON_MISS']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3', 'K4'], own blocking ['CANON_MISS', 'CANON_MISS', 'CANON_MISS', 'CANON_MISS'] |
| swdroid_jds_T1_Tactical_Droid | r1 | droid/droid | WEAK | regen | **REGEN** | 78.2 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'CANON_MISS', 'CANON_MISS']; polish ['DROID_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['DESC_MISS', 'CANON_MISS', 'CANON_MISS'] |
| swdroid_kotor_GOTO | r1 | droid/droid | WEAK | regen | **REGEN** | 81.0 | opus band WEAK (model said good); blocking ['FOOTPRINT']; polish ['SCALE_WRONG', 'DROID_DRIFT']; gpt regen: unsettled ['K1'], own blocking [] |
| swdroid_or_B1A | r1 | droid/droid | WEAK | regen | **REGEN** | 85.9 | opus band WEAK (model said really_bad); blocking ['DESC_MISS', 'CANON_MISS', 'CANON_MISS']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['DESC_MISS', 'CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+droid@v1#653a4c`
