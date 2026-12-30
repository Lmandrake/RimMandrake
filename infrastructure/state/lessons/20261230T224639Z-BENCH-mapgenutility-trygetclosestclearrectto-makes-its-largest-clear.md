MapGenUtility.TryGetClosestClearRectTo makes its largest clear rects from the elevation grid alone, where water counts as clear, and the caller's validator then drops each rect with water in it. On a wide bay every rect goes, the game logs 'Failed to find location for harbor' and builds nothing, beside the vanilla Ocean too. Raise the elevation of the water cells while the step runs and put it back in a finalizer (RM_Patch_HarborFindsTheSea).
item: NONE
home: skills/rimworld-modding/SKILL.md
