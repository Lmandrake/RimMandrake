On SteveDesktop, a build or tool that defaults to Archmagi's C:\Program Files (x86)\Steam path finds no game: RimWorld moved on 2026-11-11 to D:\SteamLibrary\steamapps\common\RimWorld (the C: copy holds only Mods). Point every such tool at D: through its own override:
- winbuild needs /p:RimWorldManaged=<D: Managed> and /p:HarmonyDll=D:\SteamLibrary\steamapps\workshop\content\294100\2009463077\1.6\Assemblies\0Harmony.dll after --; the offline whittle gate refuses a command containing the literal game exe folder name, so build the path from a shell variable (2026-11-11).
- The companion csproj's default Steam path (C:\Program Files (x86)\Steam) has no Assembly-CSharp.dll: build with RM_STEAMAPPS=/mnt/d/SteamLibrary/steamapps (2026-11-26, HEALTH_METRICS_JUDGE_EARN_THEIR_KEEP).
- An offline harness that pins the Archmagi Managed path (csproj HintPath, or an AssemblyResolve probe) builds with MSB3245 and fails there. Take the Managed folder from an override (the pilot reads RIMWORLD_MANAGED) (2026-11-26, RIMMASTER_WEIGH_POCOCK_SKILLS_TRIAL_BEFORE_INSTALL).
- (2026-11-12, an era since retired: see design/RimMandrake/retired_eras_index_2026-11-18.md) A helper's shell may lack RM_STEAMAPPS, so game_paths falls back to C:\Program Files (x86)\Steam and effective_def_lint.py reports the workshop/Data 'absent' (a helper then wrote 'this machine has none' into evidence: false; the game and 64 workshop mods are on D:\SteamLibrary). Set RM_STEAMAPPS=/mnt/d/SteamLibrary/steamapps; lxml for python3 is in D:\ClaudeWork\rimmandrake\whittle_claude\CLAUDE_STEVEDESKTOP_OFFLINE6\pylib. The FULL list still cannot be built there (64 of ~316 mods); lint a minimal list (Harmony, Core+DLCs, the mod and its deps) with a packageId=<folder> override instead.
item: BIOME_SHIP_CONTRIBUTIONS_1
item: HEALTH_METRICS_JUDGE_EARN_THEIR_KEEP
item: RIMMASTER_WEIGH_POCOCK_SKILLS_TRIAL_BEFORE_INSTALL
item: CATHEDRAL_DESCENT_REVEAL_SITE_1
home: infrastructure/state/facts/instrument_traps.md
home: infrastructure/stevedesktop/RUNBOOK.md
