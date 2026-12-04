A push retry loop that greps 'main -> main' in git push output reads a rejection as success: the line ' ! [rejected] main -> main (fetch first)' contains it. Decide a push by its exit status and confirm with git merge-base --is-ancestor <sha> origin/main after a fetch.
item: RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX
home: skills/clone-landing-commits/SKILL.md
