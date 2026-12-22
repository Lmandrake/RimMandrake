# art_eval run weap_20261222_0721_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_jdsa_DC_17S_Blaster_Pistol | r3 | weapon/ranged | WEAK | regen | **REGEN** | 56.4 | opus band WEAK (model said weak); blocking ['WEAPON_AIM', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |
| weap_jdsa_EE_3_Carbine_Rifle | r3 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 23.3 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
