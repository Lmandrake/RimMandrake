# art_eval run headv2_ctl_b (TEST — nothing installed, no rounds counted)

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Pantoran__Female1 | r1 | head/head | GOOD | - | **ACCEPT** | 27.8 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'LEGIB_32'] |
| RSW_Mirialan__Female2 | r1 | head/head | GOOD | - | **ACCEPT** | 22.2 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'LEGIB_32'] |
| RSW_Kaminoan__MaleNormal | r1 | head/head | WEAK | regen | **REGEN** | 67.4 | opus band WEAK (model said weak); blocking ['CANON_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#1395e4+head@v2#7388d9`
