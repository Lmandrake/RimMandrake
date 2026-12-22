# art_eval run gicon_20261222_0730_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_GrenadeBelts_grenadebelt_frag | r1 | item/single | WEAK | strong_accept | **ACCEPT** | 27.2 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| gicon_droidarmor_droidarmor_heavy_composite | r1 | item/single | GOOD | - | **ACCEPT** | 12.5 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |
| gicon_UI_Icon_T3 | r1 | item/single | WEAK | regen | **REGEN** | 44.4 | opus band WEAK (model said really_bad); blocking ['DESC_MISS', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking [] |
| gicon_Items_DroidBrain | r1 | item/single | GOOD | - | **ACCEPT** | 12.1 | opus band GOOD (model said good); blocking []; polish ['SCALE_WRONG'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
