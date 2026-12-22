# art_eval run sphead_20261221_h2_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Cerean__MaleNormal | r1h2 | head/head | GOOD | - | **ACCEPT** | 26.9 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Cerean__FemaleNormal | r1h2 | head/head | WEAK | regen | **REGEN** | 60.7 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['STYLE_OFF'] |
| RSW_Quarren__Normal | r1h2 | head/head | GOOD | - | **ACCEPT** | 23.1 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT'] |
| RSW_Nikto__Head | r1h2 | head/head | GOOD | - | **ACCEPT** | 26.7 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'LEGIB_32'] |
| RSW_Hutt__Male | r1h2 | head/head | WEAK | regen | **REGEN** | 62.4 | opus band WEAK (model said weak); blocking ['CANON_MISS']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |
| RSW_Hutt__Female | r1h2 | head/head | WEAK | regen | **REGEN** | 61.5 | opus band WEAK (model said weak); blocking ['CANON_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#1395e4+head@v2#7388d9`
