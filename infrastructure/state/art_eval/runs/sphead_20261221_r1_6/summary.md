# art_eval run sphead_20261221_r1_6

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Iktotchi__FemaleNormal | r1t | head/head | WEAK | regen | **REGEN** | 91.9 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'CANON_MISS', 'CANON_MISS']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['STYLE_OFF', 'CANON_MISS'] |
| RSW_Kubaz__Male | r1t | head/head | WEAK | strong_accept | **ACCEPT** | 57.5 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'F_INCONSISTENT', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Kubaz__Female | r1t | head/head | WEAK | regen | **REGEN** | 63.6 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS', 'STYLE_OFF'] |
| RSW_Selkath__Male | r1t | head/head | WEAK | regen | **REGEN** | 84.2 | opus band WEAK (model said weak); blocking ['CANON_MISS', 'CANON_MISS', 'F_EAST_NOT_PROFILE', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['CANON_MISS', 'CANON_MISS', 'F_EAST_NOT_PROFILE'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#2e1549+head@v1#2fd31b`
