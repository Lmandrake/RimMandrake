A program that publishes from the dispatch clone (/home/mandrake/rm/dispatch) can lose the race to the maturation tick's sync_clone, which pushes the clone's local commits: ./publish then prints 'REFUSED: nothing to publish: HEAD is already on origin/main' for a commit that landed. Decide landed by reading origin/main for the written text, never by publish's words (outside_review_lander.on_origin, 2026-11-30 20:45 PST, commit 59d7b2a43d).
item: RIMMANDRAKE_LAND_OUTSIDE_REVIEW_BRANCHES_HAND_LANDED_EIGHT
home: skills/clone-landing-commits/SKILL.md
