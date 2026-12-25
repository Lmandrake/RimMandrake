Toils_LayDown.LayDown reads CurJob.GetTarget(bedOrRestSpotIndex) in its tick even with hasBed false, and Job.GetTarget throws ArgumentException for TargetIndex.None. A job driver that lays a pawn on bare ground must pass TargetIndex.A (it may be empty), or the job dies with a red line at the first tick of the lying (HeatGear's robe scrape, first game on NomadH5, 2026-12-24; read in the 1.7 source).
item: NONE
home: skills/rimworld-modding
