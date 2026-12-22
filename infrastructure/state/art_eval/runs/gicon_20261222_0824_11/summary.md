# art_eval run gicon_20261222_0824_11

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_droidtech_droidhardware_E | r1 | item/single | GOOD | - | **ACCEPT** | 12.3 | opus band GOOD (model said good); blocking []; polish [] |
| gicon_droidtech_droidhardware_F | r1 | item/single | GOOD | - | **ACCEPT** | 13.8 | opus band GOOD (model said good); blocking []; polish ['SCALE_WRONG', 'MATERIAL_PAINT'] |
| gicon_droidtech_droidhardware_I | r1 | item/single | GOOD | - | **ACCEPT** | 10.4 | opus band GOOD (model said good); blocking []; polish [] |
| gicon_droidtech_droidhardware_T3 | r1 | item/single | WEAK | strong_accept | **ACCEPT** | 35.5 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['SCALE_WRONG']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
