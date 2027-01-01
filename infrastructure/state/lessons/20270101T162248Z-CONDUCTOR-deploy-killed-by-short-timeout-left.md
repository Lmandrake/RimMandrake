A deploy killed by a short timeout left a slim clone holding 6 GB of media that no later restore took away, and a 0-byte texture. Fixed 2027-01-01 (58fc41f12ff5): scratch_clone.shape mends both. A clone made before that fix still needs 'git update-index -q --refresh' and then 'scratch_clone.py shape . --slim'.
distinct: that one is about a restore that takes wanted media away; this is a killed widen whose media never leave
home: skills/rimworld-deploy
