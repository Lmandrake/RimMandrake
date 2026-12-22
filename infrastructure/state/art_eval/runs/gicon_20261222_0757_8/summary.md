# art_eval run gicon_20261222_0757_8

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_Bionics_ImplantSystem_L | r1 | item/single | GOOD | - | **ACCEPT** | 12.9 | opus band GOOD (model said good); blocking []; polish [] |
| gicon_Lightsaber_crystal_10 | r1 | item/single | GOOD | - | **ACCEPT** | 12.8 | opus band GOOD (model said good); blocking []; polish ['MATERIAL_PAINT'] |
| gicon_Lightsaber_crystal_11 | r1 | item/single | WEAK | strong_accept | **ACCEPT** | 28.1 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| gicon_Lightsaber_crystal_12 | r1 | item/single | WEAK | strong_accept | **ACCEPT** | 23.7 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
