"""Step 2/3 evidence for RIMMANDRAKE_NARROW_SLACK_STAGE_SIX_TO_CHECKS_THE_CHANGE_ALTERS.

Synthetic in-game checks declare GSS's engine-called entry types by part (the cord map component and its layer; the aerial
map component, its comp and layer) and `F.cs::~` for every other shipped C# file, so the relation follows names from what
the engine runs. Related from the carried rows' commit to HEAD, and to planted commits (made with a temporary index and
commit-tree: no ref, no work-tree change)."""
import os, sys, subprocess, tempfile, json
root = sys.argv[1]
sys.path.insert(0, os.path.join(root, "src/RimMandrake/rimflow"))
import rerun_relation as RR
MOD = "GimmeSomeSlack"
S = "src/RimMandrake/GimmeSomeSlack/Source/"
OLD = sys.argv[2] if len(sys.argv) > 2 else "1e22ca37eb"


def git(*a, env=None, inp=None):
    return subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, check=True, env=env, input=inp).stdout.strip()


head = git("rev-parse", "HEAD")
shipped = sorted(f for f in git("ls-tree", "-r", "--name-only", head, S).splitlines()
                 if f.endswith(".cs") and "/SelfTest/" not in f and "/judge_the_judge/" not in f)
ENTRIES = {
    "S_core": {S + "RM_MapComponent_CordGraph.cs": "RM_MapComponent_CordGraph", S + "SectionLayer_RM_MessyCords.cs": "SectionLayer_RM_MessyCords"},
    "S_aerial": {S + "Aerial/RM_MapComponent_Aerial.cs": "RM_MapComponent_Aerial", S + "Aerial/CompAerialAnchor.cs": "CompAerialAnchor",
                 S + "Aerial/SectionLayer_RM_AerialGround.cs": "SectionLayer_RM_AerialGround"},
}


def spec(name):
    ent = ENTRIES[name]
    ex = ["%s::%s" % (f, t) for f, t in ent.items()] + ["%s::~" % f for f in shipped if f not in ent]
    return {"id": name, "kind": "live_minimal", "stage": "6", "tier": "gimmesomeslack", "exercises": ex}


def plant(path, old, new):
    """A commit whose tree is HEAD's with one replacement in `path`; HEAD as parent; no ref moves."""
    text = git("show", "%s:%s" % (head, path))
    assert old in text, "plant anchor missing in %s: %r" % (path, old)
    blob = git("hash-object", "-w", "--stdin", inp=text.replace(old, new, 1))
    idx = tempfile.mktemp(prefix="plant_idx_")
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    try:
        git("read-tree", head, env=env)
        git("update-index", "--cacheinfo", "100644,%s,%s" % (blob, path), env=env)
        tree = git("write-tree", env=env)
    finally:
        os.path.exists(idx) and os.remove(idx)
    return git("commit-tree", tree, "-p", head, "-m", "planted: %s" % path)


def relate(tests, old, new):
    RR._SHARED.clear(); RR.forget()
    res = RR.relate(root, MOD, tests, {t: {"mod_sha": old} for t in tests}, new=new)
    return {t: (res["rows"][t]["state"], res["rows"][t]["why"][:700]) for t in tests}


def real_checks(ids):
    sys.path.insert(0, os.path.join(root, "src/RimMandrake/rimflow"))
    import maturation as M
    tt, _ = M.read_json(root, MOD, "version/test_table.json")
    t = dict(M.ingame_tests(tt))
    return {i: t[i] for i in ids}


if __name__ == "__main__":
    out = {}
    syn = {n: spec(n) for n in ENTRIES}
    out["0.3.0 change (%s..HEAD %s)" % (OLD, head[:10])] = relate(syn, OLD, head)
    plants = {
        # reached from the cord component's tick by name: a member that every ground lay runs
        "plant_unbend": (S + "Core/CordSlacken.cs", "if (ties != null) for (int i = 0; i < ties.Count; i++) ties[i] = tiesAsLaid[i];",
                         "if (ties != null) for (int i = 0; i < ties.Count; i++) ties[i] = tiesAsLaid[ties.Count - 1 - i];"),
        # reached from the aerial component: the fallen lay
        "plant_unkink_fallen": (S + "Aerial/AerialMath.cs", "if (lay.Pts.Count < 6 || lay.GroundFrom < 1) return;",
                                "if (lay.Pts.Count < 7 || lay.GroundFrom < 1) return;"),
        # a probe verb no engine entry names: the fallenpts reader
        "plant_probe_fallenpts": (S + "Aerial/AerialProbe.cs", "return Ok(\"fallenpts\", \"\\\"wires\\\":[\" + string.Join(\",\", o) + \"]\");",
                                  "return Ok(\"fallenpts\", \"\\\"wires\\\":[\" + string.Join(\";\", o) + \"]\");"),
        # the settings window's text, drawn by the game's Mod Settings dialog only
        "plant_settings_tooltip": (S + "GimmeSomeSlackMod.cs", "keeps its corner entry either way.", "keeps its corner entry in either case."),
    }
    real = real_checks(["sc_switch_light", "sc_stub_joins", "sc_spans", "sc_pole_icons_loaded"])
    for name, (p, a, b) in plants.items():
        sha = plant(p, a, b)
        out[name] = {"synthetic": relate(syn, head, sha), "real (today's declarations)": relate(real, head, sha)}
    print(json.dumps(out, indent=1))
