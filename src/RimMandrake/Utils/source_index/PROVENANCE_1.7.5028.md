# Provenance of the decompiled RimWorld 1.7.5028 source

This folder is derived. It holds Ludeon's code, decompiled for our own reading and indexing under the RimWorld
EULA. It never enters a repo, a page or a web request. Its repo record is
`src/RimMandrake/Utils/source_index/PROVENANCE_1.7.5028.md` (a copy of this file) and `decompile.sh` beside it.

- Game build: `1.7.5028 rev893` (the input's `Version.txt`).
- Input: `C:\Program Files (x86)\Steam\steamapps\common\RimWorld`, copied to `D:\ClaudeWork\build\rimworld-source\inputs\1.7.5028` before the decompile.
- Decompiled: 2026-12-03 15:37 PST (the log's write time), on Archmagi in WSL2 (Ubuntu).
- Tool: `ilspycmd` 11.2.0.10050 (ICSharpCode.Decompiler 11.2.0.10050), a .NET global tool on the .NET SDK
  10.0.404 (Linux x64), with `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`. ilspycmd 8.2.0.7535 throws on the 1.7
  assembly (`design/RimMandrake/rimworld_1_7_modder_research_2026-12-03.md` §Tools), so 11.2 decompiled both builds.
- Options: `ilspycmd -p --nested-directories -r <inputs folder> -o <this folder>/<assembly> <inputs folder>/<assembly>.dll`.
  `-p` writes a C# project; `--nested-directories` writes one folder per namespace part (`RimWorld/Planet/...`),
  the layout that the hosted RimSage shows. The language version is the tool's default (the newest).

| assembly | sha256 of the input DLL | .cs files | decompile log |
|---|---|---|---|
| `Assembly-CSharp.dll` | `2c7329071431f108378cc1d2c2b0d2a3dcebd5d3053d7bd4f60684fd00966919` | 9256 | 0 error or exception lines |
| `UnityStubs.dll` | `fa77b238be70aa3fabc6c7b8c67e121ffc1e774fb81ffc17eb650bf318ffa622` | 699 | 0 error or exception lines |
| `Waylith.dll` | `9b9f047f6597b072585a9c2d3198c4e6fec7e547ae829958bea6da9fe05dcbb6` | 478 | 0 error or exception lines |
| `Waylith.UnityCompat.dll` | `60fc0df782c791e7a5c983919b56cac8287e3d6268439cf2ca3d4f1aea29e0e5` | 7 | 0 error or exception lines |
| `RimWorld.dll` | `4432738c21a09a891802885336bc196e10ae23c8500984506a95731861fe1515` | 46 | 0 error or exception lines |

Game code in 1.7 beside `Assembly-CSharp.dll` (the game itself, "Almost no code has been modified in here" by Ludeon's
Primer): `UnityStubs.dll` (Unity's API surface, forwarded to the engine), `Waylith.dll` (the engine: rendering,
textures, meshes, math, profiling), `Waylith.UnityCompat.dll` (a small bridge), `RimWorld.dll` (the host that starts
the game, namespace `RimWorldWaylith`). The other Waylith DLLs (`AssetBake`, `Injection`, `VideoDecode`, `Windowing`)
and `RimWorldWaylith.PrepatcherCompat.dll` (the Prepatcher shim) are engine services; they were not decompiled.
1.7 has no `Assembly-CSharp-firstpass.dll`.
