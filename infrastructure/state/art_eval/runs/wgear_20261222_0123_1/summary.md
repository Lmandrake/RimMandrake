# art_eval run wgear_20261222_0123_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_MilitarySuit | r1 | apparel/partial | WEAK | regen | **REGEN** | 70.7 | opus band WEAK (model said really_bad); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_MilitarySuit_davik | r1 | apparel/partial | WEAK | regen | **REGEN** | 74.2 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| wgear_MilitarySuit_echani | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 53.7 | opus band WEAK (model said really_bad); blocking ['WEARER_UNCOVERED', 'STYLE_OFF', 'DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_MilitarySuit_militia | r1 | apparel/partial | WEAK | regen | **REGEN** | 68.9 | opus band WEAK (model said really_bad); blocking ['WEARER_UNCOVERED', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K2'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
