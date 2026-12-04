# source_index: our own index of the game's source, and the code diff between two game builds

Item `RIMMANDRAKE_BUILD_OWN_SOURCE_INDEX_ONE_SIX_AND_ONE_SEVEN`. Three parts:

1. **Decompiled source** of each game build, made with `decompile.sh`. The output is Ludeon's code. It stays under
   the agent storage root (`D:\ClaudeWork\build\rimworld-source\<version>\`) and never enters a repo, a page or a
   web request. A page may quote a signature and a few lines that show a change. `PROVENANCE_<version>.md` records
   the tool, its options and the hash of each input DLL.
2. **GameVersionDiff** (`gameversiondiff/`), a .NET 10 console tool (Mono.Cecil and ICSharpCode.Decompiler). It reads
   our committed mod DLLs and resolves on an OLD and a NEW build: every Harmony target, every `AccessTools` or
   reflection target, every reference into game and Unity code, and every override of a game method. It compares
   bodies (normalised IL, then raw IL, then decompiled C#) and checks Harmony 3's injected arguments. `diff_tables.py`
   turns its `report.json` into the tables of `design/RimMandrake/rimworld_1_6_vs_1_7_source_diff_2026-12-03.md`.
   `body_readings.json` holds an agent's reading of each body that the tool could not class as the same.
3. **Two RimSage servers**, `rimsage16` and `rimsage17`, in the repo's `.mcp.json`. Each one is a clone of RimSage
   (MIT, https://github.com/realloon/RimSage) with one build's defs and decompiled `Assembly-CSharp` imported
   (`build_servers.sh`). `src/RimMandrake/Utils/selftest_own_source_index.py` checks that both answer.

## Reproduce

```bash
# Tools, once: a .NET SDK (dotnet-install.sh --channel 10.0 --install-dir ~/.dotnet) and ilspycmd
export DOTNET_ROOT=~/.dotnet PATH=~/.dotnet:~/.dotnet/tools:$PATH DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1
dotnet tool install -g ilspycmd                       # 11.2.0.10050 made the 2026-12-03 folders; 8.2 fails on 1.7

# 1. Decompile (about 4 minutes each)
src/RimMandrake/Utils/source_index/decompile.sh 1.6.4871 "<1.6 install>/RimWorldWin64_Data/Managed" Assembly-CSharp Assembly-CSharp-firstpass
src/RimMandrake/Utils/source_index/decompile.sh 1.7.5028 "<1.7 install root>" Assembly-CSharp UnityStubs Waylith Waylith.UnityCompat RimWorld

# 2. The diff (about 10 seconds). Build the tool outside the repo; bin/ and obj/ never enter it.
R=/mnt/d/ClaudeWork/build/rimworld-source
cp src/RimMandrake/Utils/source_index/gameversiondiff/{Program.cs,GameVersionDiff.csproj} /mnt/d/ClaudeWork/build/gameversiondiff/
(cd /mnt/d/ClaudeWork/build/gameversiondiff && dotnet build -c Release -o out)
find "$PWD/src/RimMandrake" -name '*.dll' -path '*Assemblies*' | grep -v 0Harmony | sort > $R/mods.txt
dotnet /mnt/d/ClaudeWork/build/gameversiondiff/out/GameVersionDiff.dll --old $R/inputs/1.6.4871 --new $R/inputs/1.7.5028 \
  --ref <folder of the 1.6 0Harmony.dll> --mods $R/mods.txt \
  --extra src/RimMandrake/Utils/source_index/gameversiondiff/extra_targets.txt --out $R/diff
python3 src/RimMandrake/Utils/source_index/diff_tables.py $R/diff/report.json   # summary, harmony, access, drawing, unity

# 3. The servers
src/RimMandrake/Utils/source_index/build_servers.sh
python3 src/RimMandrake/Utils/selftest_own_source_index.py
```

`D:\ClaudeWork` is the agent storage root on Archmagi (`python3 ~/dev/Lodestar/bin/lib/agent_storage.py`).

## What the tool reads, and what it cannot read

- It reads compiled DLLs, so a target written as `nameof(...)` or as a string is read as the compiler stored it.
- A target whose type or name comes from a variable reads `unreadable`. Name the game types of such targets in
  `gameversiondiff/extra_targets.txt` (`Type|Method`, or `Type|*` for every method of the type and its nested types).
- It does not follow a Unity stub's call into Waylith, and it does not model Harmony 3's install step or .NET inlining.
- The Harmony argument check was seen red on a planted DLL (wrong `__instance`, wrong `__result`, unknown argument,
  unknown `___field`) and green on a correct patch of the same target, 2026-12-03.
