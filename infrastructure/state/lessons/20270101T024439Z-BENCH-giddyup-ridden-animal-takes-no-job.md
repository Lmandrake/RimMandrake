Giddy-Up (MemeGoddess.GiddyUp, Core/Harmony/Pawn_JobTracker.cs Patch_StartJob) makes Pawn_JobTracker.StartJob return false for every animal that has a rider: a job of ours given to a ridden animal never starts and logs nothing. Before you give an animal a job, skip one that carries a rider, or the job is lost in silence.
home: skills/rimworld-modding/references/project-engine-facts.md
