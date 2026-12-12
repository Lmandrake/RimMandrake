# art_eval run iliss_redraw_20261212_r1 (TEST — nothing installed, no rounds counted)

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RM_Iliss__diag | diag-a55-r1 | creature/swimmer | REALLY_BAD | - | **REGEN** | 94.5 | facing truth UNMEASURED (FileNotFoundError: [Errno 2] No such file or directory: 'C:\\Users\\sjlewis\\AppData\\LocalLow\\Ludeon Studios\\RimWorld by Ludeon Studios/DefDump/defs/BodyDef.json') — judged by the models alone; opus band REALLY_BAD (model said good); blocking ['F_SOUTH_NOT_FRONT', 'X_CROP']; polish ['DEPARTURE_MISSING'] |
| RM_Iliss__diag | diag-a70-r1 | creature/swimmer | WEAK | strong_accept | **ACCEPT** | 107.4 | facing truth UNMEASURED (FileNotFoundError: [Errno 2] No such file or directory: 'C:\\Users\\sjlewis\\AppData\\LocalLow\\Ludeon Studios\\RimWorld by Ludeon Studios/DefDump/defs/BodyDef.json') — judged by the models alone; opus band WEAK (model said good); blocking ['F_INCONSISTENT']; polish ['SCALE_WRONG']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-5, claude-sonnet-5-5 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#b49e7a+creature@v6#ad07ca`
