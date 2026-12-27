A shader that unpacks integers from one float (for example a*65536 + b*256 + c) must not add 0.5 before int(): near 2^24 a float has no room for the half, so the fullest squares roll over to the next number and read as wrong. A packed whole number under 2^24 is already exact.
item: RIMMANDRAKE_THIN_WATER_ON_THE_GROUND_LOOKS_LIKE_WATER_NOT
home: skills/rimworld-modding/references/project-engine-facts.md
