# art_eval run weap_20261222_0721_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_jdsa_Westar_34_Blaster_Pistol | r2 | weapon/ranged | GOOD | - | **ACCEPT** | 14.3 | opus band GOOD (model said good); blocking []; polish [] |
| weap_kotorbowcaster_chuundar | r2 | weapon/ranged | GOOD | - | **ACCEPT** | 12.6 | opus band GOOD (model said good); blocking []; polish [] |
| weap_shockstaff_gand | r2 | weapon/melee | WEAK | strong_accept | **ACCEPT** | 31.1 | opus band WEAK (model said weak); blocking ['DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_droidweapon_darttox | r3 | weapon/ranged | WEAK | regen | **REGEN** | 58.6 | opus band WEAK (model said weak); blocking ['WEAPON_AIM', 'DESC_MISS']; polish ['LEGIB_32']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEAPON_AIM', 'DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
