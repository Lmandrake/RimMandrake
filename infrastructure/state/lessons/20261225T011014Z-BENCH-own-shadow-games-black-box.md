A mod that draws its own ground shadow for a building or plant must also stop the game's own: graphicData.shadowData prints a hard black box under the thing (Graphic_Shadow.Print for buildings, Plant.Print through Printer_Shadow.PrintShadow for plants), and both show at once. It is invisible in an offline mock and plain in the first live picture. RimMandrake's stop is in CreatureBehaviors RM_TreeCrownPatches.cs. To make the change show, dirty the thing's section with MapMeshDirty; MapDrawer.WholeMapChanged throws before the map was drawn once.
item: NONE
home: skills/rimworld-modding
