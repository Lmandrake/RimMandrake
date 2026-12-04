# Provenance of the decompiled RimWorld 1.6.4871 source

This folder is derived. It holds Ludeon's code, decompiled for our own reading and indexing under the RimWorld
EULA. It never enters a repo, a page or a web request. Its repo record is
`src/RimMandrake/Utils/source_index/PROVENANCE_1.6.4871.md` (a copy of this file) and `decompile.sh` beside it.

- Game build: `1.6.4871 rev590` (the input's `Version.txt`).
- Input: `D:\ClaudeWork\backups\rimworld-1.6.4871-rev590-archsmall-2026-12-03\RimWorld\RimWorldWin64_Data\Managed`, copied to `D:\ClaudeWork\build\rimworld-source\inputs\1.6.4871` before the decompile.
- Decompiled: 2026-12-03 15:37 PST (the log's write time), on Archmagi in WSL2 (Ubuntu).
- Tool: `ilspycmd` 11.2.0.10050 (ICSharpCode.Decompiler 11.2.0.10050), a .NET global tool on the .NET SDK
  10.0.404 (Linux x64), with `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`. ilspycmd 8.2.0.7535 throws on the 1.7
  assembly (`design/RimMandrake/rimworld_1_7_modder_research_2026-12-03.md` §Tools), so 11.2 decompiled both builds.
- Options: `ilspycmd -p --nested-directories -r <inputs folder> -o <this folder>/<assembly> <inputs folder>/<assembly>.dll`.
  `-p` writes a C# project; `--nested-directories` writes one folder per namespace part (`RimWorld/Planet/...`),
  the layout that the hosted RimSage shows. The language version is the tool's default (the newest).

| assembly | sha256 of the input DLL | .cs files | decompile log |
|---|---|---|---|
| `Assembly-CSharp.dll` | `5cf1b5be399d5b1c9c56ca72c9d35b4ecf307feacf5859d04ac5a1aa5926356a` | 9217 | 0 error or exception lines |
| `Assembly-CSharp-firstpass.dll` | `57edfa421efa3de8c7df4d4dbb5085e9a53e4a240e6584e22af549d2246a2002` | 45 | 0 error or exception lines |

`Assembly-CSharp-firstpass.dll` of 1.6 holds only Unity's `UnityStandardAssets.ImageEffects` (45 files, no game code).
1.7 has no such file.
