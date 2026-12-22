# art_eval run wgear_20261221_p1

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Robes_jawa | r1 | apparel/garment | WEAK | regen | **REGEN** | 141.1 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'F_INCONSISTENT', 'ALPHA_HALO', 'WEARER_UNCOVERED']; polish []; gpt regen: unsettled ['K3'], own blocking ['ALPHA_HALO'] |
| wgear_Jedi_cloak_1 | r1 | apparel/partial | WEAK | regen | **REGEN** | 72.7 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'DESC_MISS']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['F_INCONSISTENT', 'F_INCONSISTENT'] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v9#efd193+apparel@v1#ee8d18`
