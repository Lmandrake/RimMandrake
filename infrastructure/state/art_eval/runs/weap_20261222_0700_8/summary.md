# art_eval run weap_20261222_0700_8

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| weap_vibrosword_bacca | r1 | weapon/melee | GOOD | - | **ACCEPT** | 16.1 | opus band GOOD (model said good); blocking []; polish ['SCALE_WRONG'] |
| weap_vibrosword_krath | r1 | weapon/melee | GOOD | - | **ACCEPT** | 11.6 | opus band GOOD (model said good); blocking []; polish [] |
| weap_vibrosword_sith | r1 | weapon/melee | GOOD | - | **ACCEPT** | 12.3 | opus band GOOD (model said good); blocking []; polish [] |
| weap_droidweapon_darttox | r2 | weapon/ranged | WEAK | regen | **REGEN** | 44.9 | opus band WEAK (model said really_bad); blocking ['WEAPON_AIM']; polish ['LEGIB_32']; gpt regen: unsettled ['K1'], own blocking ['WEAPON_AIM'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+weapon@v1#da37e7`
