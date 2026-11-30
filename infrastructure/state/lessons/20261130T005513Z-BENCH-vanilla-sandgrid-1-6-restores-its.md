Vanilla SandGrid (1.6) restores its depth grid on load but never its running totalDepth (ExposeData writes depthGrid only), so map.sandGrid.TotalDepth reads about 0 after every save load. Never gate or cap on SandGrid.TotalDepth; read cells or recompute the sum. Seen: Pyrelands ash cover invisible on the loaded walk save (fixed 235a595465); MovingDunes mass cap.
item: RIMMANDRAKE_STAGE_PYRELANDS_WALK_ON_ARCHSMALL_PENS_SMOKE_UNREAD
home: skills/rimworld-modding/references/project-engine-facts.md
