# art_eval run headv2_ctl_a (TEST — nothing installed, no rounds counted)

| subject | cand | template/module | Opus band | GPT | decision | s | reasons |
|---|---|---|---|---|---|---|---|
| RSW_Pantoran__Female1 | control | head/head | REALLY_BAD | - | **REGEN** | 56.2 | opus band REALLY_BAD (model said really_bad); blocking ['STYLE_CARTOON', 'CANON_MISS', 'DONOR', 'PLACEHOLDER', 'DESC_MISS', 'SKIN_NOT_GREY', 'STYLE_OFF']; polish ['LEGIB_32']; unreadable ['SCALE'] |
| RSW_Gand__Head | control | head/head | - | - | **REGEN** | 0.6 | head truth FLAG: HEAD_ENVELOPE north skull chin above vanilla chin: -0.108 (limit -0.060) |
| RSW_Sith__Male | r1t | head/head | WEAK | strong_accept | **ACCEPT** | 49.8 | opus band WEAK (model said good); blocking ['STYLE_OFF']; polish ['HEAD_DRIFT', 'HEAD_DRIFT']; gpt strong_accept: unsettled [], own blocking [] |

Models reported: UNMEASURED, claude-opus-5-6, claude-sonnet-5-6 · prompt versions: `departures_brief@v3#50b472+gpt_targeted_second_look@v2#4640d0+opus_first_pass@v3#64d09c+preamble@v4#00e870+regen_prompt_edit@v2#209449+severity@v10#1395e4+head@v2#7388d9`
