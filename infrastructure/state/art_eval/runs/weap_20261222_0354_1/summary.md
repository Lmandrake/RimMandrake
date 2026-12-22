# art_eval run weap_20261222_0354_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_kotorpistol_micropulse | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 15.6 | opus band GOOD (model said good); blocking []; polish ['MATERIAL_PAINT'] |
| weap_kotorsonpistol_dashade | r1 | weapon/ranged | WEAK | regen | **REGEN** | 43.8 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |
| weap_kotorholdout | r1 | weapon/ranged | WEAK | regen | **REGEN** | 42.3 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish ['SCALE_WRONG']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS'] |
| weap_kotorsonpistol_arkanian | r1 | weapon/ranged | WEAK | regen | **REGEN** | 57.0 | opus band WEAK (model said good); blocking ['WEAPON_AIM', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
