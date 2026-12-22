# art_eval run weap_20261222_0558_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_kotorsoncarbine_nagai | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 47.4 | opus band WEAK (model said good); blocking ['STYLE_CARTOON']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_droidweapon_dartstun | r1 | weapon/ranged | WEAK | regen | **REGEN** | 87.5 | opus band WEAK (model said weak); blocking ['WEAPON_AIM', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEAPON_AIM', 'DESC_MISS'] |
| weap_kotorbowcaster_zaalbar | r2 | weapon/ranged | GOOD | - | **ACCEPT** | 15.3 | opus band GOOD (model said good); blocking []; polish ['MATERIAL_PAINT'] |
| weap_kotorrifle_arkanian | r3 | weapon/ranged | WEAK | regen | **REGEN** | 50.2 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
