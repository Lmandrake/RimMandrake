# art_eval run weap_20261222_0626_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_jdsa_Amban_Blaster_Rilfe | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 32.7 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_jdsa_DC_15A_Blaster_Rifle | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 33.8 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_jdsa_DC_15S_Blaster_Rifle | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 14.0 | opus band GOOD (model said good); blocking []; polish [] |
| weap_jdsa_DC_15x_Sniper_Rifle | r1 | weapon/ranged | WEAK | regen | **REGEN** | 46.0 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
