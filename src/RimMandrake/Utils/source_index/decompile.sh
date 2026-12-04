#!/bin/bash
# Decompile one RimWorld build's game assemblies into C# project folders, for our own RimSage index and for
# GameVersionDiff. The output is Ludeon's code: it stays under the agent storage root and never enters a repo.
#
# Usage: decompile.sh <version> <folder that holds Assembly-CSharp.dll and its references> <assembly name>...
#   e.g. decompile.sh 1.6.4871 /path/RimWorldWin64_Data/Managed Assembly-CSharp Assembly-CSharp-firstpass
#        decompile.sh 1.7.5028 "/path/steamapps/common/RimWorld" Assembly-CSharp UnityStubs Waylith Waylith.UnityCompat RimWorld
# Writes: <root>/build/rimworld-source/inputs/<version>/ (a copy of every *.dll of the input folder, so a running
#         game holds no lock on what we read) and <root>/build/rimworld-source/<version>/<assembly>/ (one project each),
#         with <assembly>.decompile.log beside it. Prints one line per assembly: rc and the count of .cs files.
# Needs: a .NET SDK and the dotnet tool ilspycmd (dotnet tool install -g ilspycmd). On WSL without libicu, set
#        DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1. PROVENANCE.md in the version folder records tool, options and hashes.
set -u
ver=$1; src=$2; shift 2
root=$(python3 ~/dev/Lodestar/bin/lib/agent_storage.py) || { echo "agent storage root unknown" >&2; exit 2; }
R="$root/build/rimworld-source"; IN="$R/inputs/$ver"
mkdir -p "$IN" "$R/$ver"
cp "$src"/*.dll "$IN/" || { echo "could not copy the input DLLs from $src" >&2; exit 2; }
[ -f "$src/Version.txt" ] && cp "$src/Version.txt" "$IN/"
[ -f "$src/../../Version.txt" ] && cp "$src/../../Version.txt" "$IN/"
for asm in "$@"; do
  out="$R/$ver/$asm"; rm -rf "$out"; mkdir -p "$out"
  ilspycmd -p --nested-directories -r "$IN" -o "$out" "$IN/$asm.dll" > "$R/$ver/$asm.decompile.log" 2>&1
  echo "$ver $asm rc=$? files=$(find "$out" -name '*.cs' | wc -l)"
done
