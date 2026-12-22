# art_eval run weap_20261222_0420_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_jdsa_Electorstaff | r1 | weapon/melee | GOOD | - | **ACCEPT** | 13.6 | opus band GOOD (model said good); blocking []; polish [] |
| weap_jdsa_LR_57_Combat_Blaster | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 15.6 | opus band GOOD (model said good); blocking []; polish ['SCALE_WRONG'] |
| weap_kotorhvypistol | r1 | weapon/ranged | WEAK | strong_accept | **ACCEPT** | 36.9 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| weap_kotorhvypistol_arkanian | r1 | weapon/ranged | GOOD | - | **ACCEPT** | 13.3 | opus band GOOD (model said good); blocking []; polish ['MATERIAL_PAINT'] |

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
