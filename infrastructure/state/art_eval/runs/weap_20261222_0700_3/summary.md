# art_eval run weap_20261222_0700_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_kotorbowcaster_chuundar | r1 | weapon/ranged | WEAK | regen | **REGEN** | 73.5 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| weap_kotordispistol_luxa | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 14.5 | opus band GOOD (model said good); blocking []; polish ['MATERIAL_PAINT'] |
| weap_kotordispistol_ripper | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 29.3 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_kotordispistol_sith | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 12.6 | opus band GOOD (model said good); blocking []; polish ['MATERIAL_PAINT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
