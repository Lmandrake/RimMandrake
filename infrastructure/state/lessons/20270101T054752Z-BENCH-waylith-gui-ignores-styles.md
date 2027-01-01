RimWorld 1.7 runs on its own engine (Waylith); its UnityEngine.GUI is in UnityStubs.dll in the game's root folder, and that copy never reads a GUIStyle's text colour or pictures. A label takes GUI.contentColor, which the engine sets back to white for each event and each window; scrollbars (GUI.HandleScrollbars) and text fields (GUI.DrawTextFieldChrome) are fixed grey rectangles. So a skin through GUIStyle loads clean, its fields hold the skin, and nothing shows: count what was drawn, and decompile with ilspycmd -t UnityEngine.GUI UnityStubs.dll.
item: NONE
home: skills/rimworld-modding
