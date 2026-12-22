# art_eval run gicon_20261222_0810_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| gicon_Items_belt_capacity | r1 | item/single | GOOD | - | **ACCEPT** | 13.8 | opus band GOOD (model said good); blocking []; polish ['SCALE_WRONG'] |
| gicon_Items_belt_jalshey | r1 | item/single | GOOD | - | **ACCEPT** | 13.9 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |
| gicon_Items_belt_jalshey_adv | r1 | item/single | WEAK | regen | **REGEN** | 41.4 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['SCALE_WRONG']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| gicon_Items_belt_qeldroma | r1 | item/single | WEAK | regen | **REGEN** | 42.6 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+item@v1#2076c9`
