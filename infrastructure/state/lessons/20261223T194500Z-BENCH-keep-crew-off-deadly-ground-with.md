To keep a crew out of ground that is deadly for a time (a running flood), put a Harmony postfix on Verse.Region.DangerFor(Pawn) that returns Danger.Deadly for those regions: work and wandering then refuse the ground (NormalMaxDanger is Some) while forced orders still go. TerrainDef.dangerous only adds path cost, so a job target behind it is still taken. Cache the answer per region: DangerFor is called very often.
item: NONE
home: skills/rimworld-modding
