# art_eval run sphead_20261221_h2_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Wookiee__Head | r1h2 | head/head | GOOD | - | **ACCEPT** | 31.1 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Aqualish__Duo | r1h2 | head/head | GOOD | - | **ACCEPT** | 23.7 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Aqualish__Quad | r1h2 | head/head | WEAK | regen | **REGEN** | 66.2 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled [], own blocking ['CANON_MISS']; same picture already REGEN in run sphead_20261221_r1_5 as round 1: round not advanced |
| RSW_Iktotchi__FemaleNormal | r1h2 | head/head | GOOD | - | **ACCEPT** | 25.0 | opus band GOOD (model said good); blocking []; polish ['HEAD_DRIFT', 'HEAD_DRIFT'] |
| RSW_Kubaz__Female | r1h2 | head/head | WEAK | regen | **REGEN** | 59.2 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS']; same picture already REGEN in run sphead_20261221_r1_6 as round 1: round not advanced |
| RSW_Selkath__Male | r1h2 | head/head | WEAK | regen | **REGEN** | 95.2 | opus band WEAK (model said weak); blocking ['CANON_MISS', 'CANON_MISS', 'F_EAST_NOT_PROFILE']; polish ['HEAD_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['CANON_MISS', 'CANON_MISS', 'F_EAST_NOT_PROFILE']; same picture already REGEN in run sphead_20261221_r1_6 as round 1: round not advanced |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#1395e4+head@v2#7388d9`
