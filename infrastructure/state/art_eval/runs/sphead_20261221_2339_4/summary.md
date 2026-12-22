# art_eval run sphead_20261221_2339_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Pantoran__Male8 | r1 | head/head | REALLY_BAD | - | **REGEN** | 41.4 | opus band REALLY_BAD (model said really_bad); blocking ['CANON_MISS', 'STYLE_OFF']; polish ['HEAD_DRIFT'] |
| RSW_Sith__Female | r2 | head/head | WEAK | strong_accept | **ACCEPT** | 45.9 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Cathar__FemaleHead | r2 | head/head | WEAK | strong_accept | **ACCEPT** | 41.9 | opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Cathar__MaleHead | r2 | head/head | GOOD | - | **ACCEPT** | 27.2 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT', 'HEAD_DRIFT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#1395e4+head@v2#7388d9`
