# art_eval run weap_20261222_0420_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_kotorcarbine | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 30.0 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_kotorsonpistol_dashade | r2 | weapon/ranged | WEAK | regen | **REGEN** | 50.1 | opus band WEAK (model said weak); blocking ['WEAPON_AIM', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking [] |
| weap_kotorholdout | r2 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 34.6 | opus band WEAK (model said good); blocking ['DESC_MISS', 'DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_kotorsonpistol_arkanian | r2 | weapon/ranged | WEAK | regen | **REGEN** | 42.2 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
