# RIMMANDRAKE_RANK_WAITING_STARTS_BY_WHAT_EACH_HOLDS_UP

## What the card said

<!-- answered 2026-12-10T17:52:28Z; recorded by `file` (OWNER); written by rimflow, never by hand -->

**Question:** Today each lane (mod runs, ticket runs, Codex jobs, Gemini jobs) has its own cap, and nothing ranks one lane's waiting run against another's. When Archmagi's load drops under its line (17.5), the first lane whose timer ticks takes the room. You proposed ranking by kind of work: judge at least as high as repair, then build, then design, then review. My pushback: kind stands in for what sits idle while a run waits. A judge beside a live game holds a run and a game; a repair of a blocking fault holds every mod behind it; a build holds one mod; design and review hold nothing running. But a judge of a Designer stage holds only a design, and a polish repair holds nothing. (Hard to read? Type STE, Binding or Both for a rewrite.) Which fact decides who starts next?
**Picked:** What waits on it (Recommended)
**Its description:** Why: the run that frees the most idle things goes first. You get: a program counts what each waiting run holds up (a live run and game, a mod's stage, nothing); your kind list breaks ties. You pay: one more rule to build and test. Recommended: it would have put this morning's game judge first and the design judge last.
**Other options:** Kind of work only · Nearest your walk first

**Question:** A rank only acts when room frees. This morning the game judge was first in no queue: Archmagi was full of runs that had already started (two game drivers, Gemini review jobs, many short pipeline checks), so the load brake refused the judge for hours. The load brake is the rule that no run starts while load is over 17.5. When a judge or repair waits and lower-ranked runs fill the machine, what happens to those lower-ranked runs?
**Picked:** Freeze reviews
**Its description:** Why: free the room at once. You get: when a judge or repair has waited some minutes, running review jobs are frozen in place and go on later. You pay: a frozen job still holds memory, and a freeze of a Gemini job mid-call is untested and may end that job.
**His words:** Lower start lines and freeze reviews.
**Other options:** Nothing; order only · Lower start lines (Recommended) · Stop reviews

**Question:** If judges, repairs and builds always go first, and Archmagi stays as full as it was today, design runs and review runs on that machine may not start for days. Reviews are the outside reads of pipeline code that nobody has read; design runs are the Designer's stages on mods not yet built. How long may design and review wait?
**Picked:** No limit, but shown (Recommended)
**Its description:** Why: you decide when a wait has become too long, not a formula. You get: the same strict order, plus one line on the status page with the oldest waiting design and review and their age. You pay: you or I must act on that line. Recommended: strict order, with the cost visible.
**Other options:** No limit, silently · Waiting raises rank · A small fixed share
