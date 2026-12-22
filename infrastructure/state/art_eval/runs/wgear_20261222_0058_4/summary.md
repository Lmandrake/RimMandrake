# art_eval run wgear_20261222_0058_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_LightBattleArmor_electromesh | r1 | apparel/garment | WEAK | regen | **REGEN** | 96.1 | opus band WEAK (model said weak); blocking ['ALPHA_HALO', 'STYLE_OFF', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K3'], own blocking ['ALPHA_HALO', 'WEARER_UNCOVERED'] |
| wgear_LightBattleArmor_krath | r1 | apparel/garment | WEAK | regen | **REGEN** | 73.3 | opus band WEAK (model said good); blocking ['ALPHA_HALO', 'DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['ALPHA_HALO', 'DESC_MISS'] |
| wgear_Undersuits_gamorrean_hat | r2 | apparel/headgear | REALLY_BAD | - | **REGEN** | 48.4 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT'] |
| wgear_Robes_zuckuss | r2 | apparel/garment | WEAK | regen | **REGEN** | 86.6 | opus band WEAK (model said weak); blocking ['ALPHA_HALO', 'DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#8c87c3+apparel@v1#ade4e1`
