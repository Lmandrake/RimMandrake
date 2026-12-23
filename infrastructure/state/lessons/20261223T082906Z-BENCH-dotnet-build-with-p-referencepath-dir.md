dotnet build with -p:ReferencePath=<dir> finds nothing in an SDK-style csproj: the .NET SDK sets AssemblySearchPaths without ReferencePath. Pass -p:AssemblySearchPaths with the whole list in escaped quotes (a %3B list is read as one path). A stand-in dotnet in a selftest had accepted ReferencePath; only the real compiler showed it.
distinct: that one is about finding dotnet on PATH; this one is about how MSBuild finds a reference
item: RIMMANDRAKE_RIMMANDRAKE_JOIN_SMALL_MODS_INTO_SIXTEEN_BIG_ONES
home: skills/rimworld-modding/references/project-engine-facts.md
