# art_eval run sphead_20261222_0006_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Pantoran__Male2 | r2 | head/head | GOOD | - | **ACCEPT** | 22.5 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT'] |
| RSW_Pantoran__Male8 | r2 | head/head | GOOD | - | **ACCEPT** | 21.7 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Mirialan__Female1 | r2 | head/head | WEAK | strong_accept | **ACCEPT** | 51.8 | opus band WEAK (model said good); blocking ['F_SIZE_JUMP']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Mirialan__Male0 | r2 | head/head | GOOD | - | **ACCEPT** | 23.4 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'LEGIB_32'] |

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+head@v2#7388d9`
