# art_eval run sphead_20261222_0006_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Pyke__Normal | r2 | head/head | GOOD | - | **ACCEPT** | 28.5 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Sullustan__Normal | r2 | head/head | WEAK | strong_accept | **ACCEPT** | 67.3 | opus band WEAK (model said good); blocking ['CANON_MISS', 'STYLE_OFF']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Kaminoan__MaleNormal | r3 | head/head | WEAK | regen | **REGEN** | 83.7 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS', 'CANON_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+head@v2#7388d9`
