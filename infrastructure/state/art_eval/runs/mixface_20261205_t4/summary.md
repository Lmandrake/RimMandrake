# art_eval run mixface_20261205_t4 (TEST — nothing installed, no rounds counted)

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Acklay__AcklayA | mf-r4 | creature/swimmer | WEAK | strong_accept | **ACCEPT** | 115.3 | opus band WEAK (model said good); blocking ['CANON_MISS', 'F_INCONSISTENT', 'F_SIZE_JUMP']; polish ['LEGIB_32']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Acklay__Acklay_Swimming | mf-r4 | creature/swimmer | WEAK | unsure | **REGEN** | 83.6 | opus band WEAK (model said good); blocking ['CANON_MISS', 'F_SIZE_JUMP']; polish ['SWIM_WATERLINE']; unreadable ['CANON']; gpt unsure: unsettled ['K1', 'K3'], own blocking [] |
| RSW_Dianoga__Dianoga_Swimming | mf-r4 | creature/swimmer | WEAK | regen | **REGEN** | 132.3 | opus band WEAK (model said good); blocking ['F_NORTH_FACE', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_NORTH_FACE'] |
| JOE_Landopus__landopus | mf-r4 | creature/swimmer | WEAK | strong_accept | **ACCEPT** | 56.6 | opus band WEAK (model said good); blocking ['F_INCONSISTENT']; polish ['DEPARTURE_MISSING', 'LEGIB_32']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-5, claude-sonnet-5-5 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#d22c47+preamble@v4#5f95df+regen_prompt_edit@v2#209449+severity@v9#eb1879+creature@v6#55eff8`
