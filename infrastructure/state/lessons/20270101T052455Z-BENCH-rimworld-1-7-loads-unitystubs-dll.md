RimWorld 1.7 loads UnityStubs.dll, whose Unity types have fewer members than the Unity DLLs that a mod compiles against (AudioSource has setters but no getters for rolloffMode, minDistance, maxDistance). The mod builds clean and then throws MissingMethodException at the first use in play. winbuild.py now refuses such a DLL (lint_engine_members.py); a probe that catches the miss on purpose goes into its ASKED_ON_PURPOSE list.
item: NONE
home: skills/rimworld-modding
