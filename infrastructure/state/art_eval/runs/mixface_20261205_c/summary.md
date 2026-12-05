# art_eval run mixface_20261205_c

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Acklay__AcklayA | mf-r5 | creature/swimmer | WEAK | unsure | **REGEN** | 122.5 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'CANON_MISS']; polish ['LEGIB_32']; unreadable ['CANON']; gpt unsure: unsettled ['K2', 'K3'], own blocking [] |
| RSW_Acklay__Acklay_Swimming | mf-r5 | creature/swimmer | GOOD | - | **ACCEPT** | 55.0 | opus band GOOD (model said good); blocking []; polish ['SWIM_WATERLINE', 'LEGIB_32'] |
| RSW_Dianoga__Dianoga_Swimming | mf-r5 | creature/swimmer | WEAK | strong_accept | **ACCEPT** | 111.7 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'F_SIZE_JUMP']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| JOE_Landopus__landopus | mf-r5 | creature/swimmer | WEAK | strong_accept | **ACCEPT** | 51.0 | opus band WEAK (model said good); blocking ['F_INCONSISTENT']; polish ['DEPARTURE_MISSING', 'LEGIB_32']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-5, claude-sonnet-5-5 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#d22c47+preamble@v4#5f95df+regen_prompt_edit@v2#209449+severity@v9#eb1879+creature@v6#55eff8`
