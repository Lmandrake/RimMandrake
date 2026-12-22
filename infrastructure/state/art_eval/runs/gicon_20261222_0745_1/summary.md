# art_eval run gicon_20261222_0745_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_Items_Medkits | r1 | item/pile | GOOD | - | **ACCEPT** | 14.4 | opus band GOOD (model said good); blocking []; polish [] |
| gicon_Rockets_rocket_buster | r1 | item/pile | WEAK | regen | **REGEN** | 49.8 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| gicon_Rockets_rocket_ex | r1 | item/pile | WEAK | strong_accept | **ACCEPT** | 29.1 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['SCALE_WRONG']; gpt strong_accept: unsettled [], own blocking [] |
| gicon_Rockets_rocket_plasma | r1 | item/pile | WEAK | unsure | **REGEN** | 54.3 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt unsure: unsettled ['K1'], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
