PlantProperties.pollution defaults to CleanOnly (enum value 0) and no vanilla plant base sets it, so a plant def without <pollution> dies on polluted ground and cannot be sown there. A plant meant for poisoned ground needs PollutedOnly or Any. The Wastes' nine plants lack it, radmoss included (read in the 1.7 decompile, 2026-12-22, not run live); RM_CauldronFlora.xml, RM_CauldronFloraExpansion.xml and RM_WarscarFlora.xml have no <pollution> line either.
item: NONE
home: skills/rimworld-modding/references/project-engine-facts.md
