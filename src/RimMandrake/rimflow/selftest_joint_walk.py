#!/usr/bin/env python3
"""Selftest of the joint walk: one walk of the owner may cover several mods (owner, 2026-11-28, 9:05 AM PST: "You may use
more than one mod at a time to do a human walk."). Page: design/specs/2026-11-28-joint-walk/boundary.md; each promise
has a test of its name. Item RIMMANDRAKE_ENACT_WALK_MAY_HOLD_SEVERAL_MODS_AT_ONCE.

Offline: fake installs and fake tiers for the list; a temp tree with two mods at his_walk for the verdicts (the real
walk_result writes; a pass is a recorded call, because a real pass needs a whole version's evidence). The refusal store,
ops and dispatcher folders are isolated into the temp tree."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import maturation as M          # noqa: E402
import modset_builder as MB     # noqa: E402
import small_list as SL         # noqa: E402
import walk_stage as WS         # noqa: E402

FAILS = []
A, B = "JointModA", "JointModB"
PA, PB, DEPA, DEPB, FINDB = "x.jointmoda", "x.jointmodb", "x.jointdepa", "x.jointdepb", "x.jointfindb"
TA, TB = "jointmoda_walk", "jointmodb_walk"
ROUTE_A, ROUTE_B = "RIMMANDRAKE_ROUTE_JOINTMODA_WALK_SELFTEST", "RIMMANDRAKE_ROUTE_JOINTMODB_WALK_SELFTEST"
FIX_A, FIX_B = "RIMMANDRAKE_FIX_JOINTMODA_THING_SELFTEST", "RIMMANDRAKE_FIX_JOINTMODB_THING_SELFTEST"
RELEASE = 4243000000000000001       # budget: fixture (an OWNER event tsn, not a time)
SAVE = r"D:\ClaudeWork\rimmandrake\instances\b\data\Saves\JOINT_JointModA_JointModB.rws"


def check(ok, what, got=None):
    print("%s %s%s" % ("PASS" if ok else "FAIL", what, "" if got is None else "  [read: %s]" % (str(got)[:400],)))
    if not ok:
        FAILS.append(what)


# --- the list ------------------------------------------------------------------------------------------------------
def rec(pid, deps=(), name=None):
    return {"packageId": pid, "name": name or pid, "deps": list(deps), "after": [], "before": [], "dir": "/x/" + pid}


def installed():
    ids = [MB.CORE, MB.HARMONY, MB.BRIDGE, MB.ZOOM, MB.CHARACTER_EDITOR, MB.CHERRY, *MB.every_list_mods.EVERY, DEPA] + list(MB.DLC_IDS)
    out = {p: rec(p) for p in ids}
    out[PA] = rec(PA, [DEPA])
    out[DEPB] = rec(DEPB, name="Joint Dep B")
    out[PB] = rec(PB, [DEPB])
    out[FINDB] = rec(FINDB, name="Joint Find B")
    return out


TIERS = {
    TA: {"why": "selftest", "want": [MB.BRIDGE, MB.CHARACTER_EDITOR, PA], "dlc": True},
    TB: {"why": "selftest", "want": [MB.BRIDGE, MB.CHARACTER_EDITOR, PB, FINDB], "dlc": True},
}


def mod_tree(root, mod, pid, deps, findmod=None, tier=None):
    d = os.path.join(root, "src", "RimMandrake", mod)
    os.makedirs(os.path.join(d, "About"), exist_ok=True)
    li = "".join("<li><packageId>%s</packageId></li>" % x for x in deps)
    with open(os.path.join(d, "About", "About.xml"), "w") as f:
        f.write("<ModMetaData><packageId>%s</packageId><modDependencies>%s</modDependencies></ModMetaData>" % (pid, li))
    if findmod:
        os.makedirs(os.path.join(d, "Patches"), exist_ok=True)
        with open(os.path.join(d, "Patches", "p.xml"), "w") as f:
            f.write('<Patch><Operation Class="PatchOperationFindMod"><mods><li>%s</li></mods></Operation></Patch>' % findmod)
    v = os.path.join(root, "design", "concepts", mod, "version")
    os.makedirs(v, exist_ok=True)
    with open(os.path.join(v, "small_list.json"), "w") as f:
        json.dump({"mod": mod, "tier": tier, "why": "selftest", "requires": list(deps)}, f)


def list_root(tmp):
    root = os.path.join(tmp, "listrepo")
    shutil.rmtree(root, ignore_errors=True)
    mod_tree(root, A, PA, [DEPA], tier=TA)
    mod_tree(root, B, PB, [DEPB], findmod="Joint Find B", tier=TB)
    return root


def full():
    return set(installed())


class fake_tiers:
    def __enter__(self):
        self.saved = dict(MB.TIERS)
        MB.TIERS.update(TIERS)

    def __exit__(self, *a):
        MB.TIERS.clear()
        MB.TIERS.update(self.saved)


def t_joint_list_is_the_union(tmp):
    with fake_tiers():
        inst = installed()
        one = {t: MB.resolve_tier(t, inst) for t in (TA, TB)}
        name = MB.joint_tier_name([TA, TB])
        got, missing, refusals = MB.resolve_tier(name, inst)
        root = list_root(tmp)
        via_list, faults = SL.joint_list(root, [A, B], inst)
        dup_tl, dup_faults = SL.joint_list(root, [A, B, A], inst)
    union = set(one[TA][0]) | set(one[TB][0])
    check(set(got) == union and len(got) == len(set(got)) and not missing and not refusals
          and set(via_list) == union and not faults and name == "joint__%s__%s" % (TA, TB)
          and dup_tl == [] and len(dup_faults) == 1 and "each once" in dup_faults[0],
          "joint-list-is-the-union", {"name": name, "extra": sorted(set(got) - union),
                                      "short": sorted(union - set(got)), "missing": missing, "refusals": refusals,
                                      "list_faults": faults, "dup_faults": dup_faults})


def t_joint_list_passes_the_small_list_check(tmp):
    with fake_tiers():
        root = list_root(tmp)
        inst = installed()
        single = {m: SL.check(root, m, inst, full(), set())[0] for m in (A, B)}
        faults = SL.check_joint(root, [A, B], inst, full(), set())
    check(single == {A: [], B: []} and faults == [], "joint-list-passes-the-small-list-check",
          {"single": single, "joint": faults})


def t_a_list_without_cherry_picker_is_refused(tmp):
    # owner 2026-12-03: every list loads Cherry Picker (one def list). Through the entry points, not judge() alone.
    with fake_tiers():
        root = list_root(tmp)
        inst = installed()
        del inst[MB.CHERRY]                       # only Cherry Picker is missing: the list resolves without it
        single = {m: SL.check(root, m, inst, full(), set())[0] for m in (A, B)}
        joint = SL.check_joint(root, [A, B], inst, full(), set())
    said = lambda fs: any("no Cherry Picker" in f and SL.REPAIR in f for f in fs)  # noqa: E731
    check(said(single[A]) and said(single[B]) and said(joint), "a-list-without-cherry-picker-is-refused",
          {"single": single, "joint": joint})


def t_joint_list_names_a_dropped_need(tmp):
    with fake_tiers():
        root = list_root(tmp)
        inst = installed()
        MB.TIERS[TB] = dict(TIERS[TB], want=[MB.BRIDGE, MB.CHARACTER_EDITOR, PB])      # B's tier loses its FindMod target
        faults = SL.check_joint(root, [A, B], inst, full(), set())
    check(any(B in f and "Joint Find B" in f for f in faults), "joint-list-names-a-dropped-need", faults)


def t_joint_tier_refuses_an_unknown_part(tmp):
    with fake_tiers():
        bad = [MB.tier_def("joint__%s__no_such_tier_selftest" % TA), MB.tier_def("joint__%s" % TA),
               MB.tier_def("joint__")]
        good = MB.tier_def(MB.joint_tier_name([TA, TB]))
    check(bad == [None, None, None] and good is not None, "joint-tier-refuses-an-unknown-part",
          {"bad": bad, "good": bool(good)})


def t_joint_tier_takes_a_mods_tier_part(tmp):
    """A part may be a mods__ tier: Ignition's small list names `mods__mandrake_rm_ignition__...`, and
    `small_list.py check-joint Ignition GimmeSomeSlack` was refused 'modset_builder has no tier joint__mods__...'
    (2026-12-03, RIMMANDRAKE_READY_ARCHBIG_ONE_SEVEN_FOR_HIS_SITTING_TONIGHT)."""
    mods_b = MB.MODS_TIER_PREFIX + MB.mods_token(PB)
    with fake_tiers():
        inst = installed()
        inst.update({p: rec(p) for p in MB.MODS_TIER_ALWAYS if p not in inst})   # a mods__ tier always wants these
        one = {t: MB.resolve_tier(t, inst) for t in (TA, mods_b)}
        name = MB.joint_tier_name([TA, mods_b])
        got, missing, refusals = MB.resolve_tier(name, inst)
        rev = MB.tier_def(MB.joint_tier_name([mods_b, TA]), inst)
        bad = MB.tier_def(MB.joint_tier_name([TA, MB.MODS_TIER_PREFIX + "Bad.Token"]), inst)
    union = set(one[TA][0]) | set(one[mods_b][0])
    check(PB in set(got) and set(got) == union and not missing and not refusals and rev is not None and bad is None,
          "joint-tier-takes-a-mods-tier-part", {"name": name, "extra": sorted(set(got) - union),
                                                "short": sorted(union - set(got)), "missing": missing,
                                                "rev": bool(rev), "bad": bad})


# --- the verdicts --------------------------------------------------------------------------------------------------
def shard(root, seat):
    return os.path.join(root, "infrastructure", "state", "ledger", "events", "%s.jsonl" % seat)


def append(root, seat, ev):
    p = shard(root, seat)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write(json.dumps(ev) + "\n")


def walk_tree(tmp):
    root = os.path.join(tmp, "walkrepo")
    shutil.rmtree(root, ignore_errors=True)
    body = "".join("## %s\nselftest text under %s\n\n" % (h, h) for h in M.WALK_BRIEF_HEADINGS)
    for mod in (A, B):
        d = os.path.join(root, "design", "concepts", mod)
        os.makedirs(os.path.join(d, "version", "walk_brief"))
        with open(os.path.join(d, "version", "VERSION.json"), "w") as f:
            json.dump({"version": "0.1.0"}, f)
        with open(os.path.join(d, "version", "stage_record.json"), "w") as f:
            json.dump({"mod": mod, "version": "0.1.0", "stage": "his_walk", "pre_human_arrivals": 1, "moves": [],
                       "cycles": {"visit": 0, "total": 0}}, f, indent=1)
        with open(os.path.join(d, "journal.md"), "w") as f:
            f.write("# %s journal\n\n- **Stage now:** his walk.\n- **Waiting on:** his walk.\n" % mod)
        with open(os.path.join(d, "version", "walk_brief", "arrival_1.md"), "w") as f:
            f.write("written_by: fresh-reader-1\n\n%s" % body)
        with open(os.path.join(d, "version", "test_table.json"), "w") as f:
            json.dump({"version": "0.1.0", "tests": {}}, f)
    append(root, "OWNER", {"seat": "OWNER", "event": "file", "id": ROUTE_A, "tsn": RELEASE, "title": "route the walk",
                           "ownerSaid": "Ok, release my joint walk."})
    for i in (ROUTE_B, FIX_A, FIX_B):
        append(root, "OWNER", {"seat": "OWNER", "event": "file", "id": i, "title": "selftest %s" % i,
                               "tsn": 4243000000000001000})
    return root


def fail_of(item, fix, owner=True):
    v = {"verdict": "not_passed", "to": "in_game", "item": item, "fix": [fix]}
    if owner:
        v["owner"] = "OWNER:%d" % RELEASE
    else:
        v["conductor"] = "selftest: the Conductor routes it back"
    return v


def result_file(root, mod):
    return os.path.join(root, "design", "concepts", mod, M.WALK_BRIEF_DIR, "walk_1_result.json")


def t_joint_walk_records_each_verdict(tmp):
    root = walk_tree(tmp)
    calls = []

    def fake_advance(root_, mod, to, by, why, **kw):
        calls.append((mod, to, kw.get("owner"), (kw.get("confirmed_extra") or {}).get("joint_walk")))
        return {"ok": True}
    res = M.joint_walk(root, SAVE, {A: fail_of(ROUTE_A, FIX_A), B: {"verdict": "passed", "owner": "OWNER:%d" % RELEASE}},
                       by="BENCH", why="selftest joint walk", advance_fn=fake_advance,
                       build_why=lambda r, m, s: None)
    got = json.load(open(result_file(root, A))) if os.path.isfile(result_file(root, A)) else {}
    jw = got.get("joint_walk") or {}
    check(res.get(A, {}).get("ok") and M.load(root, A)["stage"] == "his_walk" and got.get("verdict") == "not_passed"
          and jw.get("mods") == [A, B] and jw.get("save") == SAVE and res.get(B, {}).get("ok")
          and calls and calls[0][:3] == (B, "passed", "OWNER:%d" % RELEASE) and (calls[0][3] or {}).get("mods") == [A, B],
          "joint-walk-records-each-verdict", {"res": res, "calls": calls, "joint": jw, "file": got})


def t_a_fail_of_one_mod_leaves_the_other(tmp):
    root = walk_tree(tmp)
    bad = dict(fail_of(ROUTE_A, "RIMMANDRAKE_NEVER_FILED_JOINTMODA_SELFTEST"))
    res = M.joint_walk(root, SAVE, {A: bad, B: fail_of(ROUTE_B, FIX_B, owner=False)}, by="BENCH", why="selftest")
    first = (M.load(root, A)["stage"], os.path.exists(result_file(root, A)), res.get(A, {}).get("ok"))
    second = (M.load(root, B)["stage"], os.path.exists(result_file(root, B)), res.get(B, {}).get("ok"))
    # an exception on the first mod: the second is still applied
    root2 = walk_tree(tmp)

    def boom(*a, **k):
        raise RuntimeError("selftest boom")
    res2 = M.joint_walk(root2, SAVE, {A: {"verdict": "passed", "owner": "OWNER:%d" % RELEASE},
                                      B: fail_of(ROUTE_B, FIX_B, owner=False)},
                        by="BENCH", why="selftest", advance_fn=boom, build_why=lambda r, m, s: None)
    check(first == ("his_walk", False, False) and second == ("his_walk", True, True)
          and res2.get(A, {}).get("ok") is False and "boom" in str(res2.get(A, {}).get("why"))
          and M.load(root2, B)["stage"] == "his_walk"
          and res2.get(B, {}).get("ok") is True and os.path.exists(result_file(root2, B)),
          "a-fail-of-one-mod-leaves-the-other", {"first": first, "second": second, "res2": res2})


def t_a_pending_verdict_moves_nothing(tmp):
    root = walk_tree(tmp)
    res = M.joint_walk(root, SAVE, {A: fail_of(ROUTE_A, FIX_A), B: {"verdict": "pending"}}, by="BENCH", why="selftest")
    check(M.load(root, A)["stage"] == "his_walk" and M.load(root, B)["stage"] == "his_walk"
          and res.get(B, {}).get("pending") and not os.path.exists(result_file(root, B)),
          "a-pending-verdict-moves-nothing", res)


def t_each_mod_keeps_its_build_check(tmp):
    root = walk_tree(tmp)
    calls = []

    def fake_advance(root_, mod, to, by, why, **kw):
        calls.append(mod)
        return {"ok": True}
    why = lambda r, m, s: "the build of %s in the joint save differs" % m if m == B else None    # noqa: E731
    res = M.joint_walk(root, SAVE, {A: {"verdict": "passed", "owner": "OWNER:%d" % RELEASE},
                                    B: {"verdict": "passed", "owner": "OWNER:%d" % RELEASE}},
                       by="BENCH", why="selftest", build_why=why)
    note = M.read_json(root, B, "%s/0.1.0.json" % M.PASS_RECORD_DIR)[0]
    # The build check still measures a mismatch, which belongs on this mod's pass note.
    ident = lambda root_, mod, rec_: {"mod_hash": "h-%s" % mod, "why": []}                     # noqa: E731
    same = M.joint_build_why(root, A, SAVE, identity=ident, walk_build=lambda r, m, s: {"mod_hash": "h-%s" % m, "why": []})
    other = M.joint_build_why(root, A, SAVE, identity=ident, walk_build=lambda r, m, s: {"mod_hash": "h-new", "why": []})
    check(res.get(A, {}).get("ok") and res.get(B, {}).get("ok") and M.load(root, B)["stage"] == "passed"
          and note and "differs" in str(note["unchecked"]["notes"]) and same is None and other and "h-new" in other,
          "each-mod-keeps-its-build-check", {"calls": calls, "res": res, "same": same, "other": other})


def t_joint_cli_reports_an_untagged_pass(tmp):
    root = walk_tree(tmp)
    p = os.path.join(root, "joint.json")
    with open(p, "w") as f:
        json.dump({"save": SAVE, "mods": {A: {"verdict": "passed", "owner": "OWNER:%d" % RELEASE},
                                         B: {"verdict": "pending"}}}, f)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = M.main(["--root", root, "joint-walk", p])
    check(rc == 5 and "PASSED BUT NOT TAGGED" in out.getvalue() and "pending" in out.getvalue(),
          "joint-cli-reports-an-untagged-pass", (rc, out.getvalue()))


# --- the grid key ---------------------------------------------------------------------------------------------------
CFG_A = {"save": "WALK_A", "stations": [{"name": "01_a_first", "rect": [10, 10, 5, 5]},
                                         {"name": "02_a_second", "rect": [20, 10, 5, 5]}],
         "rebuild": {"steps": [{"run": "src/a/review.py", "args": ["--build", "--fresh-map"], "loads": []}], "save_as": "A_REBUILT"}}
CFG_B = {"save": "WALK_B", "stations": [{"name": "01_b_first", "rect": [100, 100, 5, 5]},
                                         {"name": "02_b_second", "rect": [110, 100, 5, 5]},
                                         {"name": "03_b_third", "rect": [120, 100, 5, 5]}],
         "rebuild": {"steps": [{"run": "src/b/stand.py", "args": [], "loads": []}, {"ticks": 60}], "save_as": "B_REBUILT"}}


def t_grid_key_names_each_mod(tmp):
    rows = WS.grid_key([(A, CFG_A), (B, CFG_B)])
    md = WS.grid_key_md(rows, "JOINT_SAVE")
    mods = [r["mod"] for r in rows]
    check(mods == [A, A, B, B, B] and all(r["mod"] in md and r["name"] in md for r in rows),
          "grid-key-names-each-mod", {"rows": rows})


def t_station_numbers_do_not_change(tmp):
    joint = WS.grid_key([(A, CFG_A), (B, CFG_B)])
    alone = {m: WS.grid_key([(m, c)]) for m, c in ((A, CFG_A), (B, CFG_B))}
    cfg = WS.joint_config([(A, CFG_A), (B, CFG_B)])
    check(all([r for r in joint if r["mod"] == m] == alone[m] for m in (A, B))
          and [r["n"] for r in joint] == [1, 2, 1, 2, 3]
          and [(s["mod"], s["name"]) for s in cfg["stations"]] == [(r["mod"], r["name"]) for r in joint],
          "station-numbers-do-not-change", {"joint": joint, "alone": alone})


def t_joint_config_refuses_overlap(tmp):
    def refused(cfgs):
        try:
            WS.joint_config(cfgs)
        except WS.Stop as e:
            return e.why
        return None
    over = dict(CFG_B, stations=[{"name": "01_b_first", "rect": [12, 12, 5, 5]}])
    fresh_late = dict(CFG_B, rebuild={"steps": [{"run": "src/b/review.py", "args": ["--fresh-map"], "loads": []}], "save_as": "B"})
    whys = [refused([(A, CFG_A), (B, over)]), refused([(A, CFG_A), (B, fresh_late)]), refused([(A, CFG_A), (A, CFG_A)]),
            refused([(A, CFG_A)])]
    ok_cfg = WS.joint_config([(A, CFG_A), (B, CFG_B)])
    steps = [s.get("run") or s.get("ticks") for s in ok_cfg["rebuild"]["steps"]]
    check(all(whys) and "overlap" in whys[0] and "fresh" in whys[1] and A in whys[2]
          and steps == ["src/a/review.py", "src/b/stand.py", 60],
          "joint-config-refuses-overlap", {"whys": whys, "steps": steps})


def t_joint_walk_is_offered_only_at_two(tmp):
    two = WS.joint_offer({A: "his_walk", B: "his_walk", "C": "in_game"})
    one = WS.joint_offer({A: "his_walk", "C": "in_game"})
    check(two == [A, B] and one == [], "joint-walk-is-offered-only-at-two", {"two": two, "one": one})


# --- one mod, as before (passes on the code before this change) ------------------------------------------------------
def t_a_walk_of_one_mod_is_unchanged(tmp):
    with fake_tiers():
        root = list_root(tmp)
        faults = SL.check(root, A, installed(), full(), set())[0]
        tl = SL.resolve(TA, installed())[0]
    p = os.path.join(tmp, "walk_stage_a.json")
    with open(p, "w") as f:
        json.dump(CFG_A, f)
    cfg = WS.load_config(A, p)
    wroot = walk_tree(tmp)
    r = M.walk_result(wroot, A, to="in_game", by="BENCH", why="selftest one mod", owner="OWNER:%d" % RELEASE,
                      item=ROUTE_A, fix=[FIX_A])
    check(faults == [] and PA in tl and DEPA in tl and len(cfg["stations"]) == 2 and r.get("ok")
          and M.load(wroot, A)["stage"] == "his_walk" and M.load(wroot, B)["stage"] == "his_walk",
          "a-walk-of-one-mod-is-unchanged", {"faults": faults, "walk": r.get("why") or r.get("ok")})


def main():
    TESTS = [t_joint_list_is_the_union, t_joint_list_passes_the_small_list_check, t_a_list_without_cherry_picker_is_refused,
             t_joint_list_names_a_dropped_need,
             t_joint_tier_refuses_an_unknown_part, t_joint_tier_takes_a_mods_tier_part, t_joint_walk_records_each_verdict, t_a_fail_of_one_mod_leaves_the_other,
             t_a_pending_verdict_moves_nothing, t_each_mod_keeps_its_build_check, t_joint_cli_reports_an_untagged_pass,
             t_grid_key_names_each_mod,
             t_station_numbers_do_not_change, t_joint_config_refuses_overlap, t_joint_walk_is_offered_only_at_two,
             t_a_walk_of_one_mod_is_unchanged]
    tmp = tempfile.mkdtemp(prefix="joint_walk_")
    keys = ("RM_REFUSAL_DIR", "RM_OPS_WATCH_DIR", "RM_DISPATCHER_STATE", "RM_JUDGE_CALIBRATION")
    saved = {k: os.environ.get(k) for k in keys}
    os.environ.update(RM_REFUSAL_DIR=os.path.join(tmp, "_refusals"), RM_OPS_WATCH_DIR=os.path.join(tmp, "_ops"),
                      RM_DISPATCHER_STATE=os.path.join(tmp, "_disp"),
                      RM_JUDGE_CALIBRATION=os.path.join(tmp, "_cal.json"))
    for k in keys[:3]:
        os.makedirs(os.environ[k], exist_ok=True)
    try:
        for t in TESTS:
            try:
                t(tmp)
            except Exception:  # noqa: BLE001  a crash is that test's FAIL, the others still run
                check(False, t.__name__[2:].replace("_", "-"), traceback.format_exc().strip().splitlines()[-1])
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d of %d promises pass" % (len(TESTS) - len(FAILS), len(TESTS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
