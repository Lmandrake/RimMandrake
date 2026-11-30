Vanilla RimWorld 1.6 Fire stops throwing smoke flecks once the map holds 15 or more Fire things (Fire.cs FireCountParticlesOff = 15), and vanilla BlindSmoke never diffuses (GasGrid.TryDiffuseGases moves only tox, rot stink and deadlife). So a big grass burn shows no smoke at all, and a BlindSmoke plume cannot stream on the wind: design any visible fire smoke with its own emitter, not by relying on vanilla fire.
item: RIMMANDRAKE_CENSUS_SMOKE_EVERY_PLACE_BEFORE_ENTITY_DESIGN
home: skills/rimworld-modding/references/project-engine-facts.md
