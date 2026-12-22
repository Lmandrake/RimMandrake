# art_eval run wgear_heads_4

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_gamorrean_hat | r3 | apparel/headgear | REALLY_BAD | - | **ESCALATE** | 28.5 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish ['GARMENT_DRIFT']; still failing after 3 regen rounds — one line to the owner |
| wgear_Helmets_RepPilotHelmet_MilitaryHelmet | r3 | apparel/headgear | WEAK | regen | **ESCALATE** | 51.3 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'FOOTPRINT']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED']; still failing after 3 regen rounds — one line to the owner |
| wgear_Helmets_CombatHelmet | r3 | apparel/headgear | WEAK | regen | **ESCALATE** | 110.7 | opus band WEAK (model said weak); blocking ['DESC_MISS', 'ALPHA_HALO', 'F_SIZE_JUMP', 'FOOTPRINT']; polish ['GARMENT_DRIFT', 'GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['DESC_MISS']; still failing after 3 regen rounds — one line to the owner |
| wgear_CharacterOutfits_Immortalus_SithLords_Malgus_Hood | r3 | apparel/headgear | REALLY_BAD | - | **REGEN** | 38.6 | opus band REALLY_BAD (model said really_bad); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED']; polish [] |

## One line each for the owner
- wgear_Undersuits_gamorrean_hat: ESCALATE — still failing after 3 regen rounds — one line to the owner
- wgear_Helmets_RepPilotHelmet_MilitaryHelmet: ESCALATE — still failing after 3 regen rounds — one line to the owner
- wgear_Helmets_CombatHelmet: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
