# art_eval run weap_20261222_0626_5

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_jdsa_Vibrosword | r1 | weapon/melee | GOOD | - | **ACCEPT** | 14.8 | opus band GOOD (model said good); blocking []; polish [] |
| weap_jdsa_Westar_33_Blaster_Pistol | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 29.8 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_shockstaff | r2 | weapon/melee | WEAK | strong_accept | **ACCEPT** | 27.3 | opus band WEAK (model said good); blocking ['DESC_MISS', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_droidweapon_dartstun | r2 | weapon/ranged | WEAK | regen | **REGEN** | 54.2 | opus band WEAK (model said really_bad); blocking ['WEAPON_AIM', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1'], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
