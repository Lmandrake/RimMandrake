# art_eval run weap_20261222_0448_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_kotorrifle_dmr | r1 | weapon/ranged | WEAK | regen | **REGEN** | 43.6 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |
| weap_kotorhvyrepeater_baragwin | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 14.7 | opus band GOOD (model said good); blocking []; polish [] |
| weap_kotorsonpistol_dashade | r3 | weapon/ranged | REALLY_BAD | - | **REGEN** | 35.9 | opus band REALLY_BAD (model said really_bad); blocking ['WEAPON_AIM', 'DESC_MISS']; polish [] |
| weap_kotorsonpistol_arkanian | r3 | weapon/ranged | WEAK | regen | **REGEN** | 46.8 | opus band WEAK (model said weak); blocking ['WEAPON_AIM']; polish ['LEGIB_32']; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
