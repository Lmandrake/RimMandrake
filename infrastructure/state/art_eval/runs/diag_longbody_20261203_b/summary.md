# art_eval run diag_longbody_20261203_b (TEST — nothing installed, no rounds counted)

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RM_Iliss__diag | diag-r2 | creature/swimmer | GOOD | - | **ACCEPT** | 76.8 | facing truth UNMEASURED (FileNotFoundError: [Errno 2] No such file or directory: 'C:\\Users\\sjlewis\\AppData\\LocalLow\\Ludeon Studios\\RimWorld by Ludeon Studios/DefDump/defs/BodyDef.json') — judged by the models alone; opus band GOOD (model said good); blocking []; polish ['DEPARTURE_MISSING', 'LEGIB_32'] |
| RSW_Blarth__swimming_diag | diag-r2 | creature/swimmer | WEAK | regen | **REGEN** | 76.2 | facing truth UNMEASURED (FileNotFoundError: [Errno 2] No such file or directory: 'C:\\Users\\sjlewis\\AppData\\LocalLow\\Ludeon Studios\\RimWorld by Ludeon Studios/DefDump/defs/BodyDef.json') — judged by the models alone; opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['SWIM_WATERLINE', 'SCALE_WRONG']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-5, claude-sonnet-5-5 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#d22c47+preamble@v4#815246+regen_prompt_edit@v2#209449+severity@v9#eb1879+creature@v6#55eff8`
