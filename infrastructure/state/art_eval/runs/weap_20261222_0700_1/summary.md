# art_eval run weap_20261222_0700_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_jdsa_Westar_34_Blaster_Pistol | r1 | weapon/ranged | WEAK | regen | **REGEN** | 56.2 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |
| weap_jdsa_Westar_35_Pistol | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 38.9 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_jdsa_Westar_44_Heavy_Blaster_Pistol | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 16.0 | opus band GOOD (model said good); blocking []; polish [] |
| weap_jdsa_Westar_M5_Blaster | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 31.8 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
