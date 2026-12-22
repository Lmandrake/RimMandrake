# art_eval run wgear_heads_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Republic_officer_hat | r1 | apparel/headgear | REALLY_BAD | - | **REGEN** | 51.7 | opus band REALLY_BAD (model said really_bad); blocking ['DESC_MISS', 'F_INCONSISTENT', 'WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'ALPHA_HALO', 'DESC_MISS']; polish [] |
| wgear_Republic_trooper_Helmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 69.8 | opus band WEAK (model said good); blocking ['DESC_MISS', 'F_INCONSISTENT']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2'], own blocking ['DESC_MISS', 'F_INCONSISTENT']; same picture already REGEN in run wgear_20261222_0535_2 as round 1: round not advanced |
| wgear_Republic_trooper_TSF_Helmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 73.7 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Sith_assassin_mask | r1 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 40.8 | opus band WEAK (model said good); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| wgear_Sith_commando_Helmet | r1 | apparel/headgear | WEAK | regen | **REGEN** | 108.8 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'ALPHA_HALO', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'ALPHA_HALO'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
