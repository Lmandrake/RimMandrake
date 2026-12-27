#!/usr/bin/env bash
# Make ~/hansolo_tools/biomes-main the newest origin/main, as a read-only export of the biome mods, their shared
# engines and their designs. The biome concepts in HanSolo (~/hansolo/concepts/<Mod>/START_FROM) name paths inside it,
# and harness/new_run.sh copies those paths before the builder reads anything, so run this just before new_run.sh:
#   cd ~/rm/bench && git fetch -q origin && git show origin/main:src/RimMandrake/Utils/export_biome_source.sh | bash
# FlowWorks, WreckedMachines and GimmeSomeSlack are left out: they are large and other runs own them.
# RM_CLONE names another RimMandrake clone when ~/rm/bench is not the one to fetch in.
set -euo pipefail
clone=${RM_CLONE:-$HOME/rm/bench}
root=$HOME/hansolo_tools
mkdir -p "$root"
root=$(readlink -f "$root")
git -C "$clone" fetch -q origin
sha=$(git -C "$clone" rev-parse --short=10 origin/main)
# The export's shape is part of its name, so a wider path list never reuses a narrower export.
dir=$root/biomes-$sha-v3
if [ ! -d "$dir" ]; then
  part=$(mktemp -d "$root/.part-XXXXXX")
  (cd "$clone" && git archive "$sha" \
    src/RimMandrake src/Directory.Build.props src/Directory.Build.targets \
    src/RimUtinni/EmpirePursuit src/RimUtinni/ShipShields src/RimUtinni/PropaneLakeMechanics \
    src/RimUtinni/UtinniPatches/Defs/ThingDefs_Races/RUT_PropaneLakeFauna.xml \
    GUIDING_PRINCIPLES.md 'design/concepts/*/*.md' 'design/RimMandrake/*.md' \
    ':(exclude)src/RimMandrake/FlowWorks' ':(exclude)src/RimMandrake/WreckedMachines' \
    ':(exclude)src/RimMandrake/GimmeSomeSlack') | tar -x -C "$part"
  mv "$part" "$dir"
  chmod -R a-w "$dir"
fi
before=$(readlink -f "$root/biomes-main" || true)
ln -sfn "$dir" "$root/biomes-main"
# Each export is about 1 GB. Every reader names biomes-main, so only two exports stay: the newest, and the one before it,
# which a run may still be copying from. A folder with a KEEP file stays too.
if [ "$before" != "$dir" ]; then
  for old in "$root"/biomes-*; do
    if [ -L "$old" ] || [ "$old" = "$dir" ] || [ "$old" = "$before" ] || [ -e "$old/KEEP" ]; then continue; fi
    chmod -R u+w "$old"
    rm -rf "$old"
    echo "removed the replaced export $old"
  done
fi
echo "biomes-main -> $dir ($(git -C "$clone" log -1 --format='%cI %s' "$sha"))"
