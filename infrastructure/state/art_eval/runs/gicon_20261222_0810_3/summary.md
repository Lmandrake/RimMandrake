# art_eval run gicon_20261222_0810_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_Items_armband_cortosis | r1 | item/single | GOOD | - | **ACCEPT** | 14.9 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |
| gicon_Items_armband_exile | r1 | item/single | GOOD | - | **ACCEPT** | 12.4 | opus band GOOD (model said good); blocking []; polish ['SCALE_WRONG'] |
| gicon_Items_armband_moncal | r1 | item/single | WEAK | strong_accept | **ACCEPT** | 26.9 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['SCALE_WRONG']; gpt strong_accept: unsettled [], own blocking [] |
| gicon_Items_belt_attribute | r1 | item/single | GOOD | - | **ACCEPT** | 14.5 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32', 'SCALE_WRONG'] |

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
