# art_eval run sphead_20261202_r5b

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Togruta__Female1 | r5 | head/head | WEAK | regen | **REGEN** | 87.2 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'F_INCONSISTENT']; polish ['RES_LOW']; gpt regen: unsettled ['K1'], own blocking ['STYLE_OFF'] |
| RSW_Togruta__Female2 | r5 | head/head | WEAK | regen | **REGEN** | 84.9 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K1', 'K2'], own blocking ['STYLE_OFF'] |
| RSW_Togruta__Female3 | r5 | head/head | WEAK | strong_accept | **ACCEPT** | 62.7 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'STYLE_OFF']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Togruta__Male0 | r5 | head/head | WEAK | strong_accept | **ACCEPT** | 68.4 | opus band WEAK (model said good); blocking ['DESC_MISS', 'DESC_MISS']; polish []; gpt strong_accept: unsettled [], own blocking [] |
| RSW_Togruta__Male2 | r5 | head/head | WEAK | regen | **ESCALATE** | 64.5 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'DESC_MISS']; polish []; gpt regen: unsettled ['K2'], own blocking ['DESC_MISS']; still failing after 3 regen rounds — one line to the owner |
| RSW_Togruta__Montrals | r5 | head/attachment | WEAK | regen | **REGEN** | 140.9 | opus band WEAK (model said good); blocking ['CANON_MISS', 'CANON_MISS', 'F_INCONSISTENT', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K1', 'K2', 'K3'], own blocking ['CANON_MISS', 'F_INCONSISTENT'] |
| RSW_Bothan__Female | r6 | head/head | WEAK | strong_accept | **ACCEPT** | 51.8 | opus band WEAK (model said good); blocking ['F_INCONSISTENT', 'CANON_MISS']; polish ['SCALE_WRONG']; gpt strong_accept: unsettled [], own blocking [] |

## One line each for the owner
- RSW_Togruta__Male2: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-5, claude-sonnet-5-5 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#d22c47+preamble@v4#815246+regen_prompt_edit@v2#209449+severity@v7#53bf64+head@v1#9e019b`
