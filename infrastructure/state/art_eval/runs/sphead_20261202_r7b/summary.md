# art_eval run sphead_20261202_r7b

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Togruta__Female2 | r7 | head/head | WEAK | regen | **ESCALATE** | 57.4 | opus band WEAK (model said good); blocking ['STYLE_OFF', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K1'], own blocking ['STYLE_OFF']; still failing after 3 regen rounds — one line to the owner |
| RSW_Togruta__Montrals | r7 | head/attachment | WEAK | regen | **ESCALATE** | 90.3 | opus band WEAK (model said good); blocking ['CANON_MISS', 'F_INCONSISTENT']; polish []; gpt regen: unsettled ['K1'], own blocking ['CANON_MISS']; still failing after 3 regen rounds — one line to the owner |

## One line each for the owner
- RSW_Togruta__Female2: ESCALATE — still failing after 3 regen rounds — one line to the owner
- RSW_Togruta__Montrals: ESCALATE — still failing after 3 regen rounds — one line to the owner

Models reported: UNMEASURED, claude-opus-5-5 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#d22c47+preamble@v4#815246+regen_prompt_edit@v2#209449+severity@v7#53bf64+head@v1#9e019b`
