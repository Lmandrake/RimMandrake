# art_eval run weap_20261222_0512_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_kotorcarbine_kalta | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 13.8 | opus band GOOD (model said good); blocking []; polish [] |
| weap_kotorrifle_kalta | r1 | weapon/ranged | WEAK | regen | **REGEN** | 57.4 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |
| weap_kotorrifle_arkanian | r1 | weapon/ranged | WEAK | regen | **REGEN** | 51.8 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |
| weap_kotorrifle | r2 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 39.5 | opus band WEAK (model said good); blocking ['WEAPON_AIM', 'DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
