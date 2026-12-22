# art_eval run sphead_20261221_h2_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Taung__Female | r1h2 | head/head | WEAK | regen | **REGEN** | 84.9 | opus band WEAK (model said good); blocking ['CANON_MISS', 'F_SIZE_JUMP']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K2'], own blocking ['F_SIZE_JUMP']; same picture already REGEN in run sphead_20261221_r1_7 as round 1: round not advanced |
| RSW_Muun__Male | r1h2 | head/head | WEAK | regen | **REGEN** | 72.0 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'CANON_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K2'], own blocking ['CANON_MISS']; same picture already REGEN in run sphead_20261221_r1_7 as round 1: round not advanced |
| RSW_Muun__Female | r1h2 | head/head | GOOD | - | **ACCEPT** | 23.7 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Sith__Male | r1h2 | head/head | WEAK | strong_accept | **ACCEPT** | 50.3 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Sith__Female | r1h2 | head/head | WEAK | regen | **REGEN** | 52.1 | opus band WEAK (model said good); blocking ['CANON_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#1395e4+head@v2#7388d9`
