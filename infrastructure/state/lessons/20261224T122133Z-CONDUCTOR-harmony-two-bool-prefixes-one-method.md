Harmony: two bool prefixes on one method (two of our mods on Graphic_Flicker.DrawWorker): once one returns false every later bool prefix is skipped, so a refusing gate needs [HarmonyPriority(Priority.First)] when another mod's prefix draws the thing itself.
home: skills/rimworld-modding/references/csharp-and-loading.md
