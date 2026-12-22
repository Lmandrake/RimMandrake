# art_eval run sphead_20261221_r1_7

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Taung__Male | r1t | head/head | WEAK | strong_accept | **ACCEPT** | 65.1 | opus band WEAK (model said good); blocking ['CANON_MISS', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Taung__Female | r1t | head/head | WEAK | regen | **REGEN** | 94.4 | opus band WEAK (model said good); blocking ['CANON_MISS', 'F_SIZE_JUMP']; polish []; gpt regen: unsettled ['K2'], own blocking ['F_SIZE_JUMP'] |
| RSW_Kaminoan__FemaleNormal | r1t | head/head | WEAK | regen | **REGEN** | 79.3 | opus band WEAK (model said really_bad); blocking ['CANON_MISS', 'STYLE_OFF', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking [] |
| RSW_Muun__Male | r1t | head/head | WEAK | regen | **REGEN** | 66.3 | opus band WEAK (model said good); blocking ['CANON_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['CANON_MISS', 'STYLE_OFF'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#2e1549+head@v1#2fd31b`
