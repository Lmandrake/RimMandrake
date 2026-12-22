# art_eval run weap_20261221_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_jdsa_SE_14_Light_Blaster_Pistol | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 16.4 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |
| weap_kotorbowcaster | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 15.7 | opus band GOOD (model said good); blocking []; polish ['LEGIB_32'] |
| weap_kotorbowcaster_ceremonial | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 30.7 | opus band WEAK (model said good); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_kotorbowcaster_war | r1 | weapon/ranged | WEAK | regen | **REGEN** | 54.6 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish ['SCALE_WRONG']; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |
| weap_kotorioncarbine | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 32.4 | opus band WEAK (model said good); blocking ['STYLE_CARTOON']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_kotorionpistol | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 33.4 | opus band WEAK (model said good); blocking ['DESC_MISS', 'DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_vibroglaive | r1 | weapon/melee | WEAK | regen | **REGEN** | 71.1 | opus band WEAK (model said good); blocking ['WEAPON_AIM']; polish []; gpt regen: unsettled [], own blocking ['X_CROP'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#1395e4+weapon@v1#559601`
