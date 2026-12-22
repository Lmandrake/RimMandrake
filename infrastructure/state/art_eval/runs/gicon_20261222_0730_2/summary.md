# art_eval run gicon_20261222_0730_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_Bionics_ImplantDPackage_A | r1 | item/single | GOOD | - | **ACCEPT** | 12.1 | opus band GOOD (model said good); blocking []; polish [] |
| gicon_Lightsaber_crystal_1 | r1 | item/single | WEAK | regen | **REGEN** | 41.3 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| gicon_Items_belt_medic | r1 | item/single | GOOD | - | **ACCEPT** | 14.2 | opus band GOOD (model said good); blocking []; polish ['SCALE_WRONG'] |
| gicon_Items_shield_echani1 | r1 | item/single | GOOD | - | **ACCEPT** | 11.6 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
