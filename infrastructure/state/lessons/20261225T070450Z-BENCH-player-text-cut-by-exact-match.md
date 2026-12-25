Before a mod's player text is rewritten, search its C# for code that cuts or replaces sentences of a def's description or letter by exact match when a setting is off (Contagion RM_ContagionAvailability.cs, Cauldron RM_CauldronMod.cs, CrackedLands RM_CrackedLandsMod.cs, Abyss RM_AbyssLight.cs). A rewrite of the XML text alone makes the cut miss without an error, and the game then promises a mechanic that is switched off. Change the XML text and the string in the code together, or keep the sentence word for word.
item: NONE
home: rimworld-modding
