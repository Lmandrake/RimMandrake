A patch that removes costStuffCount or costList from a def can bring back the value of the def's parent: a 0 in the child holds off the parent's count (RM_PatternHull is a child of the wall). Remove such a node only where the patch writes a new one, and read costList and costStuffCount back in a game.
home: skills/rimworld-modding
