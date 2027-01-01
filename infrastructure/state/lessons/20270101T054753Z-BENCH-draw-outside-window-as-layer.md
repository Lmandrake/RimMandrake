To draw outside a RimWorld window on 1.7 (a housing, a shadow, a tab), call GUI.Window with a larger rectangle and an own id in a prefix of Window.WindowOnGUI: the engine runs its windows in the order of the calls, so the layer lies just under its window and above the windows below it. Take that id out of GUI._lastWindows before GUI.DispatchInputToWindows, or the layer swallows the clicks meant for what lies under it. Example: src/RimUtinni/MenuShell/Source/SkinHousing.cs.
item: NONE
home: skills/rimworld-modding
