# art_eval run mixface_20261205_t3 (TEST — nothing installed, no rounds counted)

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Acklay__AcklayA | mf-r3 | creature/swimmer | WEAK | unsure | **REGEN** | 113.2 | opus band WEAK (model said good); blocking ['CANON_MISS', 'F_TOPDOWN', 'F_INCONSISTENT']; polish []; unreadable ['CANON']; gpt unsure: unsettled ['K1', 'K4'], own blocking [] |
| RSW_Acklay__Acklay_Swimming | mf-r3 | creature/swimmer | REALLY_BAD | - | **REGEN** | 78.5 | opus band REALLY_BAD (model said good); blocking ['F_INCONSISTENT', 'X_CROP']; polish ['SWIM_WATERLINE', 'RES_LOW'] |
| RSW_Dianoga__Dianoga_Swimming | mf-r3 | creature/swimmer | WEAK | regen | **REGEN** | 113.2 | opus band WEAK (model said good); blocking ['DEPARTURE_MISSING', 'F_INCONSISTENT', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['DEPARTURE_MISSING', 'F_INCONSISTENT', 'F_INCONSISTENT'] |
| JOE_Landopus__landopus | mf-r3 | creature/swimmer | WEAK | regen | **REGEN** | 96.6 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'F_INCONSISTENT']; polish ['DEPARTURE_MISSING']; gpt regen: unsettled [], own blocking ['ALPHA_HALO'] |

Models reported: UNMEASURED, claude-opus-5-5, claude-sonnet-5-5 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#d22c47+preamble@v4#5f95df+regen_prompt_edit@v2#209449+severity@v9#eb1879+creature@v6#55eff8`
