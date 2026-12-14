#!/bin/bash
# Pyrelands 0.3.0 visit 5 runner (Steve2) (tier pyrelands; copied from visit_3/scripts/runner.sh): for each item, reload the site
# fixture NS_Pyrelands_site_1_417df172fdb5_v030v1big (tile 4326, built and gate-B CLEAN this visit), then run the northstar driver chain or a script on it.
# usage: runner.sh <tag> [VAR=VAL:][~][+]<chain|script:path>[@label] ...   (+ skips the reload; ~ reloads the registered
# site NS_Pyrelands_site_1_417df172fdb5_v030, tile 4326 (rebuilt this visit), that the registered-site scenes load themselves; @label names the outputs)
cd "$(dirname "$0")/../../../../../../.."
eval "$(python3 src/RimMandrake/Utils/game_instance.py env ${PV1_GAME:-Steve2})"   # PV1_GAME=ArchSmall drives the other game
export RM_BRIDGE_LINEAGE=${RM_BRIDGE_LINEAGE:-pyre030v5}
export AGENT_SEAT=BENCH
PLANTS="PYRE_BURROW_DIAG:PYRE_FCR_TAKE_010:PYRE_PLANT_ASHFALL_STRIKE:PYRE_PLANT_BED_MASTER:PYRE_PLANT_BURNLINE_TOGGLE_IGNORED:PYRE_PLANT_EAT_FIRST_GATE_OFF:PYRE_PLANT_FARHAWK_NO_SEEK:PYRE_PLANT_FOIL_AT_SITE_DENSITY:PYRE_PLANT_FRONT_OUT:PYRE_PLANT_GATE_IGNORED:PYRE_PLANT_GSUA:PYRE_PLANT_MASTER:PYRE_PLANT_NO_RAIN_GATE_OFF:PYRE_PLANT_OFFBURN_TOGGLE_IGNORED:PYRE_PLANT_REGROW_NO_RING:PYRE_PLANT_REGROW_SOAK_DRY:PYRE_PLANT_REGROW_WET_ROOTS_OFF:PYRE_PLANT_RELOAD:PYRE_PLANT_RGD:PYRE_PLANT_RING_GAP:PYRE_PLANT_ROSTER_IGNORED:PYRE_PLANT_RUIN_FOOTPRINT_SOIL:PYRE_PLANT_SCORCHFRUIT_UNBURNED:PYRE_PLANT_SMOKE:PYRE_PLANT_SWC:PYRE_PLANT_VENOM_TEND_WRONG_PATIENT:PYRE_SWC_JUDGE:PYRE_REGROW_PART:HOLD_FURNACE:OFF_TICKS:PYRE_PLANT_FURNACE_COLD:PYRE_PLANT_ROSTER_GATES:PYRE_PLANT_FCR_SHIPPED_AT_MIN:PYRE_SF_SPAWN_DIAG:PYRE_PLANT_VENOM_WAITOUT_SHORT:PYRE_PLANT_SHARE_FLOOD:FLOOD_CASE:FLOOD_TICKS:PYRE_PLANT_FCR_VANILLA_FIRE:RM_FCR_DIR:PYRE_EXP_HAWK_EAST:PYRE_EXP_LETTER_ON:BURNRAIN_HOURS:BURNRAIN_TICKS:BURNRAIN_LABEL:DOUSE_CASE:DOUSE_TICKS:PYRE_EXP_BURN_NATURAL_WALK:PYRE_EXP_BURN_RAIN_HOURS"
export WSLENV="$WSLENV:RM_HOST_GUARD_GEN:RM_BRIDGE_LINEAGE:AGENT_SEAT:$PLANTS"
V=${PV1_VISIT:-design/concepts/Pyrelands/version/in_game/visit_5}   # PV1_VISIT: another visit's folder (visit 2 writes its own evidence)
E=$V/evidence
TAG=$1; shift
echo "START $TAG $(date '+%F %T')" >> $E/runner.log
F="safe.directory\|dubious\|non-local\|add an exception"
for item in "$@"; do
  t0=$(date +%s); envp=""
  if [[ $item =~ ^([A-Z_0-9]+=[^:]+):(.*)$ ]]; then envp=${BASH_REMATCH[1]}; item=${BASH_REMATCH[2]}; fi
  reg=""; if [[ $item == ~* ]]; then reg=1; item=${item#\~}; fi   # ~: the registered site (test_site_saves.json pyrelands)
  c=${item#+}; lab=${c#*@}; c=${c%@*}; [[ $lab == "$item" || $lab == "$c" ]] && lab=${c##*/}
  lab=${lab//,/+}
  rl=skipped
  if [[ -e $E/skip_${lab##*/} ]]; then echo "SKIPPED $item $(date '+%T')" >> $E/runner.log; continue; fi
  if [[ $item != +* ]]; then
    if [[ -n $reg ]]; then stag=v030; stile=4326; else stag=${PV1_TAG:-v030v1big}; stile=${PV1_TILE:-4326}; fi   # PV1_TAG/PV1_TILE: another fixture
    python.exe src/RimMandrake/Pyrelands/northstar_site.py --site 1 --fingerprint 417df172fdb5e402 --tag $stag \
      --reload-only --tile $stile --map-id 1 ${PV1_IGNORE_MODS:+--ignore-mods} --out Transient/pv1_030_site_reload.json 2>&1 | tr -d '\r' | grep -v "$F" > $E/reload_${lab##*/}.log
    rl=${PIPESTATUS[0]}
    if [[ $rl != 0 ]]; then echo "STOPPED at $item: reload_rc=$rl $(date '+%T')" >> $E/runner.log; exit 3; fi
  fi
  if [[ $c == script:* ]]; then
    p=${c#script:}; n=$(basename $lab .py)
    env $envp python.exe $p 2>&1 | tr -d '\r' | grep -v "$F" > $E/script_$n.log
    rc=${PIPESTATUS[0]}
  else
    env $envp python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py \
        --no-record --chains $c --out $E/pv1_$lab.json 2>&1 | tr -d '\r' | grep -v "$F" > $E/run_$lab.log
    rc=${PIPESTATUS[0]}
  fi
  echo "DONE ${envp:+$envp:}$item reload_rc=$rl rc=$rc $(( $(date +%s) - t0 ))s $(date '+%T')" >> $E/runner.log
done
echo "END $TAG $(date '+%F %T')" >> $E/runner.log
