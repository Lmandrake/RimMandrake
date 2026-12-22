# art_eval run gicon_20261222_0737_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_Medpacs_medpac_life | r1 | item/pile | WEAK | strong_accept | **ACCEPT** | 32.2 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| gicon_Stimulants_hyperstim_blue | r1 | item/pile | WEAK | regen | **REGEN** | 58.0 | opus band WEAK (model said good); blocking ['DESC_MISS', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS', 'DESC_MISS'] |
| gicon_Stimulants_hyperstim_green | r1 | item/pile | GOOD | - | **ACCEPT** | 11.8 | opus band GOOD (model said good); blocking []; polish [] |
| gicon_Stimulants_hyperstim_red | r1 | item/pile | WEAK | regen | **REGEN** | 49.0 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
