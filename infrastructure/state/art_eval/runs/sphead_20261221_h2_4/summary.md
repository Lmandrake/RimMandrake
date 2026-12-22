# art_eval run sphead_20261221_h2_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Pantoran__Female0 | r1h2 | head/head | GOOD | - | **ACCEPT** | 27.3 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Pantoran__Female1 | r1h2 | head/head | WEAK | strong_accept | **ACCEPT** | 43.4 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'HEAD_BAKED_EXTRAS']; polish ['HEAD_DRIFT', 'LEGIB_32']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Pantoran__Female2 | r1h2 | head/head | WEAK | strong_accept | **ACCEPT** | 50.3 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['HEAD_DRIFT', 'LEGIB_32']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Pantoran__Female3 | r1h2 | head/head | GOOD | - | **ACCEPT** | 22.3 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Pantoran__Female4 | r1h2 | head/head | WEAK | strong_accept | **ACCEPT** | 41.6 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Sullustan__Normal | r1h2 | head/head | WEAK | regen | **REGEN** | 78.6 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS', 'CANON_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['CANON_MISS', 'CANON_MISS', 'CANON_MISS']; same picture already REGEN in run sphead_20261221_r1_12 as round 1: round not advanced |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#1395e4+head@v2#7388d9`
