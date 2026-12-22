# art_eval run wgear_20261222_0420_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Accessories_suspenders_simple | r2 | apparel/partial | WEAK | regen | **REGEN** | 72.7 | opus band WEAK (model said weak); blocking ['FOOTPRINT', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['FOOTPRINT'] |
| wgear_CharacterOutfits_Bastila | r2 | apparel/garment | WEAK | regen | **REGEN** | 78.2 | opus band WEAK (model said good); blocking ['DESC_MISS', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K2'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Accessories_bandolier_chewbacca | r3 | apparel/partial | WEAK | regen | **REGEN** | 99.3 | opus band WEAK (model said good); blocking ['ALPHA_HALO', 'F_MISSING', 'DESC_MISS', 'FOOTPRINT']; polish []; unreadable ['NORTH_REAR (n/a on an unconditional item)']; gpt regen: unsettled ['K1', 'K2', 'K4', 'K5'], own blocking ['ALPHA_HALO', 'F_MISSING', 'FOOTPRINT'] |
| wgear_Accessories_backpacks_Rebel_backpack | r3 | apparel/headgear | WEAK | regen | **REGEN** | 72.5 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
