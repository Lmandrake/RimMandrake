A mod texture at Things/Special/Fire replaces ordinary fires, burning pawns and FlowWorks liquid flames, but campfires, torches and braziers can stay vanilla: the static CompFireOverlay.FireGraphic can be made before mod textures load and then holds vanilla's three 128 px frames for the session (measured on Steve2, 2026-12-22, 23 mods). At startup copy Graphic_Collection.subGraphics from ThingDefOf.Fire.graphic into CompFireOverlay.FireGraphic; seen to work live.
item: RIMMANDRAKE_REDRAW_FIRE_LESS_CARTOONISH_IN_IGNITION
home: skills/rimworld-modding/references/project-engine-facts.md
