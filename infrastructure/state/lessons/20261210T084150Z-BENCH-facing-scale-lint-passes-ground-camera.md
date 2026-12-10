facing_scale_lint passes a ground-camera side view drawn 22% shorter than its front (swanimals/Vulptex/VulptexYoung east: e_south 1.28 read ok; ear to feet 175 px against 224), and lint() puts a feet-row offset in the verdict but not in the flags list, so a gate reader that counts flag keys misses it. A blind judge looking at the turned creature caught both; when a set is redrawn, have the judge compare all three facings, not only the one the flag names.
item: RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT
home: skills/generating-rimworld-sprites
