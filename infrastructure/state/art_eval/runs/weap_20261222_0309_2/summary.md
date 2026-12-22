# art_eval run weap_20261222_0309_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_kotorsonpistol | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 17.1 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |
| weap_kotorsonpistol_bothan | r1 | weapon/ranged | WEAK | regen | **REGEN** | 50.7 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |
| weap_kotorsoncarbine | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 24.6 | opus band WEAK (model said good); blocking ['STYLE_CARTOON']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
