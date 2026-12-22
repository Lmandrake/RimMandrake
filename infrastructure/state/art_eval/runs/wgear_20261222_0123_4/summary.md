# art_eval run wgear_20261222_0123_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Jedi_cloak_1_hood | r2 | apparel/headgear | WEAK | regen | **REGEN** | 110.1 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED'] |
| wgear_Undersuits_gamorrean | r2 | apparel/garment | WEAK | regen | **REGEN** | 81.2 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_MilitarySuit_cinnagar | r2 | apparel/partial | REALLY_BAD | - | **REGEN** | 50.0 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'DESC_MISS', 'STYLE_OFF', 'X_WRONG']; polish [] |
| wgear_MidBattleArmor_powersuit | r2 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 55.3 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
