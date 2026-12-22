# art_eval run wgear_20261222_0512_1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CombatSuit_Heavy_baragwin | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 36.8 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CombatSuit_Heavy_eriadu | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 38.9 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_FlightArmor | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 39.6 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_FlightVest | r1 | apparel/partial | WEAK | strong_accept | **ACCEPT** | 43.5 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'F_EAST_NOT_PROFILE']; polish []; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
