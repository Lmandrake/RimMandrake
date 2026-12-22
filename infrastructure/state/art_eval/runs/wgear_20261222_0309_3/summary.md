# art_eval run wgear_20261222_0309_3

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| wgear_Undersuits_gamorrean | r3 | apparel/garment | WEAK | regen | **ESCALATE** | 82.0 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'LAYER_ORDER', 'DESC_MISS']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['F_INCONSISTENT']; still failing after 3 regen rounds — one line to the owner |
| wgear_Helmets_RebelHelmet_MilitaryHelmet | r3 | apparel/headgear | WEAK | regen | **REGEN** | 75.7 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED', 'STYLE_OFF']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['WEARER_UNCOVERED', 'WEARER_UNCOVERED'] |
| wgear_Helmets_RepPilotHelmet_MilitaryHelmet | r3 | apparel/headgear | WEAK | regen | **REGEN** | 74.7 | opus band WEAK (model said weak); blocking ['WEARER_UNCOVERED', 'F_SIZE_JUMP', 'STYLE_OFF']; polish ['GARMENT_DRIFT']; gpt regen: unsettled ['K1'], own blocking ['WEARER_UNCOVERED'] |
| wgear_Headbands_bandana | r3 | apparel/headgear | WEAK | strong_accept | **ACCEPT** | 32.9 | opus band WEAK (model said good); blocking ['FOOTPRINT']; polish []; gpt strong_accept: unsettled [], own blocking [] |

## One line each for the owner
- wgear_Undersuits_gamorrean: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v11#0786d1+apparel@v1#ade4e1`
