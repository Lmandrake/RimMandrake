# art_eval run gicon_20261222_0824_12

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_Items_belt_jalshey_adv | r2 | item/single | GOOD | - | **ACCEPT** | 16.5 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |
| gicon_Items_belt_qeldroma | r2 | item/single | WEAK | strong_accept | **ACCEPT** | 27.9 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['SCALE_WRONG']; gpt strong_accept: unsettled [], own blocking [] |
| gicon_Items_glove_programmer | r2 | item/single | WEAK | strong_accept | **ACCEPT** | 38.8 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| gicon_Lightsaber_crystal_2 | r3 | item/single | WEAK | regen | **REGEN** | 47.5 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
