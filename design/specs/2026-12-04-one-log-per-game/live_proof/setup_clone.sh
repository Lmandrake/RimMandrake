#!/bin/bash
# setup_clone.sh <sha>: a sparse clone of RimMandrake at <sha> in /mnt/d/ClaudeWork/scratch/logs17/clone (objects borrowed from ~/rm/runner)
set -o pipefail
D=/mnt/d/ClaudeWork/scratch/logs17/clone; SHA=$1
[ -d "$D/.git" ] || git clone -q --no-checkout --shared ~/rm/runner "$D" || exit 2
cd "$D" && git remote set-url origin git@github.com:Lmandrake/RimMandrake.git && git fetch -q origin main || exit 2
git sparse-checkout set --no-cone /src/RimMandrake/Utils/ /src/RimMandrake/rimflow/ /src/RimMandrake/bridgetools/ /infrastructure/stevedesktop/ /src/Directory.Build.props /infrastructure/state/modlists/ /src/RimMandrake/__init__.py || exit 2
git checkout -q --detach "$SHA" && git log --oneline -1 && ls src/RimMandrake/Utils/log_route.py
