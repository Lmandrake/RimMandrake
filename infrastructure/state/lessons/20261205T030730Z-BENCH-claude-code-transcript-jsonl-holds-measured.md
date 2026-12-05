A Claude Code transcript (.jsonl) holds a measured token count of the whole context at each main-thread API call (usage: input + cache_read + cache_creation) and the call's thinking tokens (usage.output_tokens_details.thinking_tokens), though thinking blocks store no text. So measure where a window's context went in tokens with src/RimMandrake/Utils/context_ledger.py, not in characters, and never report thinking as UNMEASURED.
item: RIMMANDRAKE_MEASURE_WHY_CONDUCTOR_CONTEXT_GROWS_PAST_ITS_LINE
home: skills/efficient-subagents (context burn)
