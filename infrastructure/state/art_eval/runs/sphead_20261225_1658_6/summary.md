# art_eval run sphead_20261225_1658_6

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Ewok__Head | r1 | head/head | WEAK | regen | **REGEN** | 163.9 | opus band WEAK (model said good); blocking ['DESC_MISS', 'DESC_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['CANON_MISS', 'DESC_MISS'] |
| RSW_KelDor__Head | r1 | head/head | WEAK | strong_accept | **ACCEPT** | 151.7 | opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Yoda__Male | r1 | head/head | WEAK | strong_accept | **ACCEPT** | 118.6 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish ['HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: claude-opus-5-6, claude-sonnet-5-6, gemini-4-neon-high · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+head@v2#7388d9`
