# art_eval run sphead_20261221_r1_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Nikto__Head | r1 | head/head | WEAK | regen | **REGEN** | 83.6 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'STYLE_OFF']; polish ['LEGIB_32']; gpt regen: unsettled ['K1'], own blocking ['F_INCONSISTENT'] |
| RSW_Hutt__Male | r1 | head/head | WEAK | regen | **REGEN** | 62.7 | opus band WEAK (model said good); blocking ['CANON_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking [] |
| RSW_Hutt__Female | r1 | head/head | WEAK | regen | **REGEN** | 69.8 | opus band WEAK (model said good); blocking ['CANON_MISS', 'LUMP']; polish []; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS'] |
| RSW_Gand__Head | r1 | head/head | WEAK | regen | **REGEN** | 89.8 | opus band WEAK (model said really_bad); blocking ['CANON_MISS', 'F_INCONSISTENT', 'CANON_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K3'], own blocking ['CANON_MISS', 'CANON_MISS'] |
| RSW_Aqualish__Duo | r1 | head/head | WEAK | strong_accept | **ACCEPT** | 43.1 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#b49e7a+head@v1#2fd31b`
