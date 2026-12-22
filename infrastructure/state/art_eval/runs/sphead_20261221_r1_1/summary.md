# art_eval run sphead_20261221_r1_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Rakatan__Normal | r1 | head/head | WEAK | regen | **REGEN** | 124.3 | opus band WEAK (model said weak); blocking ['CANON_MISS', 'CANON_MISS', 'STYLE_CARTOON', 'CANON_MISS', 'STYLE_OFF', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |
| RSW_Geonosian__Normal | r1 | head/head | WEAK | regen | **REGEN** | 93.6 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'DESC_MISS', 'F_SIZE_JUMP', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K2'], own blocking ['DESC_MISS'] |
| RSW_Wookiee__Head | r1 | head/head | WEAK | strong_accept | **ACCEPT** | 49.6 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'CANON_MISS', 'F_INCONSISTENT']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| RSW_MonCalamari__Normal | r1 | head/head | WEAK | regen | **REGEN** | 83.0 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'F_EAST_NOT_PROFILE']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'F_EAST_NOT_PROFILE'] |
| RSW_Quarren__Normal | r1 | head/head | WEAK | regen | **REGEN** | 75.0 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'F_SIZE_JUMP']; polish []; gpt regen: unsettled ['K1'], own blocking ['STYLE_OFF'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#b49e7a+head@v1#2fd31b`
