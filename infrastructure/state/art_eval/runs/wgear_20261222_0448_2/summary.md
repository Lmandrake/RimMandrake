# art_eval run wgear_20261222_0448_2

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_CharacterOutfits_Juhani | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 62.3 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Visas | r1 | apparel/garment | WEAK | strong_accept | **ACCEPT** | 67.6 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'DESC_MISS', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |
| wgear_CharacterOutfits_Visas_hood | r1 | apparel/headgear | WEAK | regen | **REGEN** | 77.5 | opus band WEAK (model said really_bad); blocking ['DESC_MISS', 'WEARER_UNCOVERED', 'FOOTPRINT', 'ALPHA_HALO']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1', 'K2', 'K3', 'K4'], own blocking [] |
| wgear_CombatSuit | r1 | apparel/partial | WEAK | regen | **REGEN** | 65.4 | opus band WEAK (model said really_bad); blocking ['F_INCONSISTENT', 'DESC_MISS', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'DESC_MISS'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
