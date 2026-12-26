A MapComponent's per-frame draw hook (MapComponentDraw) works, but every map component is written into the savegame (Map.ExposeData scribes the components list), so a mod whose promise is 'nothing in the save' must draw from a Unity MonoBehaviour watcher kept with DontDestroyOnLoad, as Faces does with RM_FaceWatch; a map component leaves a class name in the save and a red line when the mod is removed.
item: NONE
home: skills/rimworld-modding/references/project-engine-facts.md
