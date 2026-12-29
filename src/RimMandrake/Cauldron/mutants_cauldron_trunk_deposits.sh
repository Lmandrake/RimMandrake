#!/bin/bash
# Mutant sweep for selftest_cauldron_trunk_deposits.py (item CAULDRON_TRUNK_DEPOSITS_DESIGN_CRYSTAL_FANS).
# Usage: bash src/RimMandrake/Cauldron/mutants_cauldron_trunk_deposits.sh "$PWD"   (repo root). Every mutant must print RED; baseline rc=0.
R=$1; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT   # a timeout or kill leaves no copy behind
mk(){ rm -rf $T/w; mkdir -p $T/w/src/RimMandrake $T/w/design/Jawa/worldbuilding $T/w/skills $T/w/infrastructure/state/items/closed
 rsync -a --include="*/" --include="*.cs" --exclude="*" $R/src/ $T/w/src/; cp -r $R/src/RimMandrake/Cauldron $T/w/src/RimMandrake/; cp -r $R/design/Jawa/worldbuilding/biomes $T/w/design/Jawa/worldbuilding/
 cp -r $R/skills/rimworld-art-evaluation $T/w/skills/; mkdir -p $T/w/design/truestore; cp $R/design/truestore/biome_cauldron.md $T/w/design/truestore/
 for i in CAULDRON_TRUNK_DEPOSITS_DESIGN_CRYSTAL_FANS CAULDRON_TRUNK_DEPOSITS_BUILD_SWEAT_SHOWS CAULDRON_FLECKS_FIX_NUGGETS_IN_MIDAIR; do cp $R/infrastructure/state/items/$i.md $T/w/infrastructure/state/items/ 2>/dev/null || cp $R/infrastructure/state/items/closed/$i.md $T/w/infrastructure/state/items/closed/ 2>/dev/null || true; done; }   # an item closes into closed/
run(){ python3 $T/w/src/RimMandrake/Cauldron/selftest_cauldron_trunk_deposits.py > $T/out 2>&1; echo $?; }
C=$T/w/src/RimMandrake/Cauldron; B=$T/w/design/Jawa/worldbuilding/biomes; D=$B/cauldron_trunk_deposits_design_2026-11-02.md
mk
rc=$(run)
echo "baseline rc=$rc (want 0)"
if [ "$rc" != 0 ]; then
    cat "$T/out" >&2
    exit 1
fi
declare -A M=(
 [fexxil_renamed]="sed -i 's/<defName>RM_Fexxil</<defName>RM_FexxilX</' \$C/Defs/ThingDefs_Plants/RM_CauldronFloraExpansion.xml"
 [crystalflower_renamed]="sed -i 's/<defName>RM_CrystalFlower</<defName>RM_CrystalFlowerX</' \$C/Defs/ThingDefs_Plants/RM_CauldronFlora.xml"
 [compmetalyield_class_renamed]="sed -i 's/class RM_CompMetalYield\b/class RM_CompMetalYieldX/' \$C/Source/RM_CompMetalYield.cs"
 [gradefraction_removed]="sed -i 's/ GradeFraction(/ GradeFractionX(/' \$C/Source/RM_CompMetalYield.cs"
 [overlayyoffset_renamed]="sed -i 's/OverlayYOffset/OverlayYOffsetX/g' \$C/Source/RM_CauldronDewfallVisuals.cs"
 [fleckband_renamed]="sed -i 's/ FleckBand(/ FleckBandX(/' \$C/Source/Kernel/RM_YieldKernel.cs"
 [truestore_page_deleted]="rm \$T/w/design/truestore/biome_cauldron.md"
 [roster_deleted]="rm \$B/rosters/cauldron.json"
 [roster_keep_dropped]="sed -i 's/owner favourite, keep; no leaf-crown/no leaf-crown/' \$B/rosters/cauldron.json"
 [treemartyr_uncut]="sed -i 's#</Defs>#<ThingDef><defName>RM_TreeMartyr</defName></ThingDef></Defs>#' \$C/Defs/ThingDefs_Plants/RM_CauldronFlora.xml"
 [skill_missing]="rm -r \$T/w/skills/rimworld-art-evaluation"
 [followon_item_missing]="rm -f \$T/w/infrastructure/state/items/CAULDRON_FLECKS_FIX_NUGGETS_IN_MIDAIR.md \$T/w/infrastructure/state/items/closed/CAULDRON_FLECKS_FIX_NUGGETS_IN_MIDAIR.md"
 [engine_api_unused]="sed -i s/Rand.Seed/Rand.SeedX/ \$(grep -rlF Rand.Seed \$T/w/src --include=*.cs)"
 [new_unclassified_cite]="echo 'See \`RM_SomethingInvented\`.' >> \$D"
 [path_cite_under_a_def_head]="echo 'See \`RM_TwistingThornwood/TwistingThornwood_b.png\`.' >> \$D"
 [flecks_texture_transparent]="python3 -c 'from PIL import Image; import sys; p=sys.argv[1]; Image.new(\"RGBA\", Image.open(p).size).save(p)' \$C/Textures/Things/Plant/RM_AssayFlecks/Flecks_Heavy.png"
 [flecks_texture_deleted]="rm \$C/Textures/Things/Plant/RM_AssayFlecks/Flecks_Heavy.png"
)
failed=0
for k in $(printf '%s\n' "${!M[@]}" | sort); do
    mk
    if ! eval "${M[$k]}"; then
        echo "$k ERROR: could not apply mutation" >&2
        failed=1
        continue
    fi
    rc=$(run)
    case "$rc" in
        1) v=RED ;;
        0) v="GREEN(BAD)"; failed=1 ;;
        *) v="ERROR"; failed=1 ;;
    esac
    echo "$k rc=$rc $v :: $(grep -m1 ^FAIL "$T/out" | cut -c1-110)"
done
exit "$failed"
