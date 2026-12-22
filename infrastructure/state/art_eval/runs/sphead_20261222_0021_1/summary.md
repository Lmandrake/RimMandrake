# art_eval run sphead_20261222_0021_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Zygerrian__FemaleHead | r1 | head/head | WEAK | regen | **REGEN** | 85.6 | opus band WEAK (model said weak); blocking ['CANON_MISS', 'DESC_MISS', 'CANON_MISS']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['CANON_MISS', 'DESC_MISS', 'CANON_MISS'] |
| RSW_Zygerrian__MaleHead | r1 | head/head | WEAK | regen | **REGEN** | 61.5 | opus band WEAK (model said weak); blocking ['CANON_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |
| RSW_Trandoshan__Head | r2 | head/head | GOOD | - | **ACCEPT** | 24.3 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Muun__Male | r3 | head/head | WEAK | strong_accept | **ACCEPT** | 47.8 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'F_INCONSISTENT']; polish ['HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+head@v2#7388d9`
