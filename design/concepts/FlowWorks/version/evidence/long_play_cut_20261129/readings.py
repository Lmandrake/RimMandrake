"""Readings of the recipe page (locked_mods_recipe.md) for one mod. Run from the clone root: python3 <this> <Mod>"""
import sys, os, json, re, subprocess, io, contextlib
mod = sys.argv[1]
d = "design/concepts/%s" % mod
sys.path.insert(0, "src/RimMandrake/rimflow"); sys.path.insert(0, "src/RimMandrake/Utils")
out = {}
def sh(cmd):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return "rc=%d %s" % (p.returncode, (p.stdout + p.stderr).strip())
out["maturation_show"] = sh("python3 src/RimMandrake/rimflow/maturation.py show %s" % mod)
out["maturation_next"] = sh("python3 src/RimMandrake/rimflow/maturation.py next %s" % mod)
out["designer_status"] = sh("python3 src/RimMandrake/rimflow/designer_stage.py status %s" % d)
out["ct_gate"] = sh("python3 src/RimMandrake/rimflow/concept_tree.py gate %s" % d)
out["ct_hash"] = sh("python3 src/RimMandrake/rimflow/concept_tree.py hash %s" % d)
import designer_stage as DS, coverage_judge as CJ
try:
    st = DS.load_state(d)
    ex = json.load(open(os.path.join(d, "exam.json")))
    out["exam_errors"] = DS.exam_errors(ex, d, st)
    out["stale_stage"] = repr(DS.stale_stage(d, st))
    out["designer_state_status"] = st.get("status")
except Exception as e:
    out["exam_errors"] = "COULD NOT LOOK %r" % e
out["coverage_plan"] = list(CJ.plan(d))
pins = {}
for line in open(os.path.join(d, "version/bars.md")):
    m = re.match(r"\| `(design/concepts/[^`]+)` \| `([0-9a-f]{40})`", line)
    if m:
        h = subprocess.run(["git", "hash-object", m.group(1)], capture_output=True, text=True).stdout.strip()
        pins[m.group(1)] = "level" if h == m.group(2) else "DRIFT (pinned %s, now %s)" % (m.group(2)[:10], h[:10])
out["bars_md_pins"] = pins
out["nightly_scope"] = sh("python3 src/RimMandrake/Utils/nightly_scope.py show")
out["tag"] = sh("git rev-parse 'mod/%s/v0.1.0^{commit}'" % mod)
out["locked_bars_ids"] = sorted(json.load(open(os.path.join(d, "version/locked_bars.json"))).get("ids") or json.load(open(os.path.join(d, "version/locked_bars.json"))).keys()) if os.path.exists(os.path.join(d, "version/locked_bars.json")) else None
out["long_play_check"] = sh("python3 design/specs/2026-11-24-oversized-scenes/check_long_play_bars.py")
json.dump(out, sys.stdout, indent=1, sort_keys=True, default=str)
