#!/usr/bin/env python3
"""selftest_blind_one_round.py: one blind round per mod version, new tests only.

Item RIMMANDRAKE_TRIM_BLIND_CHALLENGE_ONE_ROUND_NEW_TESTS_ONLY. Each test is named for a promise of
design/specs/2026-11-30-one-blind-round-new-tests/boundary.md. Every fixture is a temp tree; the previous version's
pass tag is a dict served in place of git (maturation._tag_show); the refusal store and the dispatch state point at
the temp tree. Offline, no game, no model.
"""

import copy
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maturation as M  # noqa: E402
import control_settings as CS  # noqa: E402

FAILS = []
MOD = "RoundMod"


def check(ok, msg):
    print("%s  %s" % ("PASS" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def table(extra_bar=True, b_cmd="python3 t_b.py", c_cmd="python3 t_c.py"):
    """A table with four offline bars (A same, B words changed, C check changed, D same) and one stage-6 bar F; E is
    new in this version."""
    bars = [{"id": b, "source": "tree.json", "proves_at": "4-5", "decides": ["T_" + b]} for b in "ABCD"]
    bars.append({"id": "F", "source": "tree.json", "proves_at": "6", "decides": ["sc_f"]})
    tests = {"T_%s" % b: {"id": "T_" + b, "kind": "offline", "stage": "4-5", "file": "t_%s.py" % b.lower(),
                          "command": "python3 t_%s.py" % b.lower(), "reads": ["k.cs"]} for b in "ABCD"}
    tests["T_B"]["command"], tests["T_C"]["command"] = b_cmd, c_cmd
    tests["sc_f"] = {"id": "sc_f", "kind": "live", "stage": "6", "command": "scene f"}
    if extra_bar:
        bars.append({"id": "E", "source": "tree.json", "proves_at": "4-5", "decides": ["T_E"]})
        tests["T_E"] = {"id": "T_E", "kind": "offline", "stage": "4-5", "file": "t_e.py", "command": "python3 t_e.py"}
    return {"mod": MOD, "bars": bars, "tests": tests}


def tree(words_b="B as it was"):
    return {"leaves": [{"id": b, "experience": "%s the player sees" % b} for b in "ACDEF"] +
            [{"id": "B", "experience": words_b}]}


PREV = {"version/test_table.json": table(extra_bar=False, c_cmd="python3 t_c_old.py"),
        "tree.json": tree("B as it was")}


def fake_show(prev):
    def show(rev, path):
        name = path.split("design/concepts/%s/" % MOD, 1)[-1]
        if prev is None or name not in prev:
            raise OSError("git show %s:%s: no such path (fixture)" % (rev, path))
        return json.dumps(prev[name])
    return show


def make(root, stage="blind_challenge", seeded=True, cycles=None, moves=None, cur_tree=None, tt=None):
    d = os.path.join(root, "design", "concepts", MOD)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "version"))
    rec = {"schema": 1, "mod": MOD, "version": "0.2.0" if seeded else "0.1.0", "stage": stage,
           "stage_label": M.label(stage), "since": "2026-11-30T08:00:00+00:00", "at_door": False,
           "cycles": cycles or {"visit": 1, "total": 1}, "pre_human_arrivals": 0, "spend": [], "moves": moves or []}
    if seeded:
        rec["seeded"] = {"at": "2026-11-30T07:00:00+00:00", "by": "maturation.py next-version", "from_version": "0.1.0"}
    files = {"version/stage_record.json": rec, "version/VERSION.json": {"mod": MOD, "version": rec["version"],
                                                                       "state": "locked"},
             "version/test_table.json": tt or table(), "tree.json": cur_tree or tree("B in new words")}
    for p, v in files.items():
        with open(os.path.join(d, p), "w") as f:
            json.dump(v, f)
    with open(os.path.join(d, "journal.md"), "w") as f:
        f.write("# %s journal\n\n- **Stage now:** x.\n- **Waiting on:** x.\n- **Next:** x.\n" % MOD)
    return d


def write_cycle(root, n, bars, fixed_mod_problem=False):
    """A cycle record whose every file check agrees, its block naming exactly `bars` green."""
    d = os.path.join(root, "design", "concepts", MOD, M.BLIND_DIR, "cycle_%d" % n)
    shutil.rmtree(d, ignore_errors=True)
    for s in ("lane1", "lane2"):
        os.makedirs(os.path.join(d, s))
    tt = json.load(open(os.path.join(root, "design", "concepts", MOD, "version", "test_table.json")))
    deciders = {b["id"]: b["decides"] for b in tt["bars"]}
    with open(os.path.join(d, "SUMMARY.md"), "w") as f:
        f.write("# cycle %d\n\n## Exit\noffline_bars: {%s}\nproblems_open: 0\nexit_met: true\n" % (
            n, ", ".join("%s: green" % b for b in bars)))
    with open(os.path.join(d, "lane2", "reruns.jsonl"), "w") as f:
        for b in bars:
            for t in deciders[b]:
                f.write(json.dumps({"test": t, "command": "python3 %s.py" % t, "rc": 0, "result": "PASS"}) + "\n")
    faults = [{"id": "RIMMANDRAKE_NOTE_ROUND_POLISH", "class": "Polish", "status": "NOTED_FOR_CONDUCTOR"}]
    if fixed_mod_problem:
        faults.append({"id": "RIMMANDRAKE_FIX_ROUND_MOD_FAULT", "class": "Problem", "status": "FIXED abc1234",
                       "against": "mod"})
        with open(os.path.join(d, "lane2", "fixes.jsonl"), "w") as f:
            f.write(json.dumps({"fault": "RIMMANDRAKE_FIX_ROUND_MOD_FAULT", "unit": "rm-judge-1",
                                "red": {"cmd": "python3 t.py", "rc": 1}, "green": {"cmd": "python3 t.py", "rc": 0}})
                    + "\n")
    with open(os.path.join(d, "lane2", "faults.json"), "w") as f:
        json.dump({"faults": faults}, f)
    with open(os.path.join(d, "lane1", "lane1_rows.jsonl"), "w") as f:
        f.write(json.dumps({"id": "L1_a", "verdict": "PASS"}) + "\n")
    with open(os.path.join(d, "tests_edited.json"), "w") as f:
        json.dump({"edited": []}, f)
    with open(os.path.join(d, "lane2", "planted_results.jsonl"), "w") as f:
        f.write(json.dumps({"id": "baseline", "baseline": True}) + "\n" +
                json.dumps({"id": "P1", "file": "k.cs", "caught": True}) + "\n" +
                json.dumps({"tree_clean_after": True}) + "\n")


def evaluate_one_round(root, to, conductor=None):
    res = M.evaluate(root, MOD, to, conductor=conductor, by="BENCH", why="test")
    passed = {p["clause"] for p in res["verdict"]["passed"]}
    refused = {r["clause"] for r in res["verdict"]["refusals"]}
    return ("one_round" in passed, "one_round" in refused)


def advance_past_other_clauses(root, to):
    """advance() with every clause but `order` and `one_round` read as passed: the test is of the round counter."""
    real = M.evaluate

    def ev(*a, **k):
        r = real(*a, **k)
        keep = [x for x in r["verdict"]["refusals"] if x["clause"] in ("order", "one_round")]
        r["verdict"]["passed"] += [{"clause": x["clause"], "evidence": x["evidence"]}
                                   for x in r["verdict"]["refusals"] if x not in keep]
        r["verdict"]["refusals"], r["ok"] = keep, not keep
        return r
    M.evaluate = ev
    try:
        return M.advance(root, MOD, to, by="BENCH", why="the round test")
    finally:
        M.evaluate = real


# ---- the promises ----------------------------------------------------------------------------------------------------

def t_a_first_version_challenges_every_bar(root):
    make(root, seeded=False)
    sc = M.round_scope(root, MOD)
    check(sc["first"] and sorted(sc["in"]) == ["A", "B", "C", "D", "E", "F"] and not sc["out"],
          "a first version puts every bar in scope (%s)" % sc["in"])
    write_cycle(root, 1, ["B", "C", "E"])
    ex = M.read_exit(root, MOD, 1)
    check(ex["state"] == "not_met" and any("offline bar A" in w for w in ex["why"])
          and any("offline bar D" in w for w in ex["why"]),
          "a first version's exit reads every offline bar: A and D left out hold it (%s)" % M.reasons_said(ex["why"]))


def t_a_next_version_challenges_only_new_or_changed_bars(root):
    make(root)
    sc = M.round_scope(root, MOD)
    check(sorted(sc["in"]) == ["B", "C", "E"] and sorted(sc["out"]) == ["A", "D", "F"],
          "a next version's scope holds the new bar E, B (words changed) and C (check changed), not A, D, F (%s / %s)"
          % (sc["in"], sc["out"]))
    check("words" in sc["why"]["B"] and "T_C" in sc["why"]["C"] and "new" in sc["why"]["E"],
          "each bar in scope says why (%s)" % sc["why"])
    write_cycle(root, 1, ["B", "C", "E"])
    ex = M.read_exit(root, MOD, 1)
    check(ex["state"] == "met", "the exit reads met with the bars in scope green and A and D not challenged (%s)"
          % M.reasons_said(ex["why"]))
    summary = os.path.join(root, "design", "concepts", MOD, M.BLIND_DIR, "cycle_1", "SUMMARY.md")
    with open(summary, "w") as f:
        f.write("# cycle 1\n\n## Exit\noffline_bars: {A: red, B: green, C: green, E: green}\n"
                "problems_open: 0\nexit_met: true\n")
    ex_red = M.read_exit(root, MOD, 1)
    check(ex_red["state"] == "met",
          "an out-of-scope offline bar reading red in the Exit block does not hold the exit (%s)"
          % M.reasons_said(ex_red["why"]))
    tt = table()
    tt["tests"]["T_A"]["reads"] = ["k.cs", "k2.cs"]
    make(root, tt=tt)
    check("A" in M.round_scope(root, MOD)["in"], "a decider whose reads changed puts its bar in scope")
    tt = table()
    next(bar for bar in tt["bars"] if bar["id"] == "F")["proves_at"] = "4-5"
    make(root, tt=tt)
    sc = M.round_scope(root, MOD)
    check("F" in sc["in"] and "stage" in sc["why"].get("F", ""),
          "a bar moved from stage 6 to stages 4-5 is in scope even with the same words and deciders")


def t_an_unreadable_previous_version_narrows_nothing(root):
    make(root)
    was = M._tag_show
    M._tag_show = fake_show(None)
    try:
        sc = M.round_scope(root, MOD)
    finally:
        M._tag_show = was
    check(sorted(sc["in"]) == ["A", "B", "C", "D", "E", "F"] and sc["could_not_look"],
          "an unreadable previous table puts every bar in scope and names why (%s)" % sc["could_not_look"])


def t_the_brief_names_the_scope(root):
    make(root, cycles={"visit": 1, "total": 1})
    text, _ = M.blind_brief_text(root, MOD)
    exit_line = next((ln for ln in text.splitlines() if ln.startswith("offline_bars: {")), "")
    check("## The scope of this round" in text and "- `B`:" in text and "- `C`:" in text and "- `E`:" in text,
          "the brief lists each bar in scope with its reason")
    check("Out of scope, not challenged (3): `A`, `D`, `F`" in text, "the brief names the bars out of scope")
    check("B:" in exit_line and "E:" in exit_line and "A:" not in exit_line and "D:" not in exit_line,
          "the brief's Exit block asks for the bars in scope only (%s)" % exit_line)
    check("After three cycles" not in text and "opens the next cycle" not in text,
          "the brief orders no second cycle")


def t_no_second_round_opens_on_its_own(root):
    make(root, cycles={"visit": 1, "total": 1})
    write_cycle(root, 1, ["B", "C", "E"])
    ok_, refused = evaluate_one_round(root, "blind_challenge")
    check(refused and not ok_, "a second round after the round's record is refused (clause one_round)")
    ok_, refused = evaluate_one_round(root, "blind_challenge", conductor="one more round: the fix touched a kernel")
    check(ok_ and not refused, "the Conductor's decision opens a second round")
    shutil.rmtree(os.path.join(root, "design", "concepts", MOD, M.BLIND_DIR))
    ok_, _ = evaluate_one_round(root, "blind_challenge")
    check(ok_, "a self-move before any judge recorded the round opens none and passes")
    cfg = json.load(open(os.path.join(HERE, "fixtures", "settings", "rimflow", "maturation_dispatch.json")))
    check(cfg.get("blind_auto_cycles_per_visit") == 1 and CS.setting("mod_pipeline.blind_auto_cycles_per_visit") == 1,
          "the Dispatch step launches one automatic round per visit and the limit is one round (%s, %s)" % (
              cfg.get("blind_auto_cycles_per_visit"), CS.setting("mod_pipeline.blind_auto_cycles_per_visit")))


def t_a_re_entry_after_the_round_opens_no_round(root):
    moves = [{"from": "offline_build", "to": "blind_challenge", "at": "2026-11-30T08:00:00+00:00"},
             {"from": "blind_challenge", "to": "in_game", "at": "2026-11-30T09:00:00+00:00"},
             {"from": "in_game", "to": "offline_build", "at": "2026-11-30T10:00:00+00:00"}]
    make(root, stage="offline_build", cycles={"visit": 1, "total": 1}, moves=moves)
    write_cycle(root, 1, ["B", "C", "E"])
    ok_, refused = evaluate_one_round(root, "blind_challenge")
    check(ok_ and not refused, "the re-entry passes clause one_round with no Conductor")
    res = advance_past_other_clauses(root, "blind_challenge")
    rec = M.load(root, MOD)
    check(res.get("ok") and rec["stage"] == "blind_challenge" and rec["cycles"] == {"visit": 1, "total": 1}
          and rec["moves"][-1].get("round_not_opened"),
          "the re-entry opens no round: counters stay and the move says why (%s, %s)" % (
              rec["cycles"], rec["moves"][-1].get("round_not_opened")))
    bf = M.blind_facts(root, MOD)
    check(bf.get("owed") == "exit met" and bf["exit"]["state"] == "met",
          "no judge is owed: blind_facts reads the exit met (%s)" % bf.get("owed"))


def t_a_version_with_nothing_new_opens_no_round(root):
    same = {"version/test_table.json": copy.deepcopy(PREV["version/test_table.json"]), "tree.json": tree("B as it was")}
    was = M._tag_show
    M._tag_show = fake_show(same)
    try:
        make(root, stage="offline_build", cycles={"visit": 0, "total": 0},
             tt=copy.deepcopy(PREV["version/test_table.json"]), cur_tree=tree("B as it was"))
        res = advance_past_other_clauses(root, "blind_challenge")
        rec = M.load(root, MOD)
        why = rec["moves"][-1].get("round_not_opened") or ""
        check(res.get("ok") and rec["cycles"]["total"] == 0 and "no bar is new or changed" in why,
              "a next version with nothing new opens no round (%s; %s)" % (rec["cycles"], why))
        bf = M.blind_facts(root, MOD)
        check(bf.get("owed") == "exit met", "its blind facts read the exit met (%s)" % bf.get("owed"))
    finally:
        M._tag_show = was


def t_the_exit_still_asks_each_repair_validated(root):
    make(root)
    write_cycle(root, 1, ["B", "C", "E"], fixed_mod_problem=True)
    ex = M.read_exit(root, MOD, 1)
    check(ex["state"] == "not_met" and ex["checks"].get("fix_reader_owed") == ["RIMMANDRAKE_FIX_ROUND_MOD_FAULT"],
          "a FIXED mod Problem still owes one fresh reader before the round's exit reads met (%s)" % (
              ex["checks"].get("fix_reader_owed"),))


def t_the_brief_of_a_homed_mod_names_its_code_in_its_homes(root):
    """A mod built inside other mods' folders (design/concepts/<Mod>/code_home.json) has no src/RimMandrake/<Mod>: its
    blind brief names its kernels, settings and defs in its homes, and no other file of those folders (item
    RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY). Red before: maturation._src_dir read one folder and found none."""
    import rerun_relation as RR
    home = "src/RimMandrake/HomeX"
    mine = [home + "/Source/RM_SunMath.cs", home + "/Source/RM_SunSettings.cs", home + "/Defs/Mine.xml"]
    tt = table()
    tt["tests"]["T_B"]["reads"] = [mine[0]]
    make(root, cycles={"visit": 1, "total": 1}, tt=tt)
    for rel in mine + [home + "/Source/RM_OtherMath.cs", home + "/Defs/Theirs.xml"]:
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        with open(os.path.join(root, rel), "w") as f:
            f.write("x\n")
    with open(os.path.join(root, "design", "concepts", MOD, "code_home.json"), "w") as f:
        json.dump({"homes": [{"folder": home, "only": mine}]}, f)
    RR._HOMES.pop((os.path.abspath(root), MOD), None)
    try:
        text, _ = M.blind_brief_text(root, MOD)
    finally:
        os.remove(os.path.join(root, "design", "concepts", MOD, "code_home.json"))
        RR._HOMES.pop((os.path.abspath(root), MOD), None)
    b_line = next((ln for ln in text.splitlines() if ln.startswith("- `B`: `")), "")
    check(b_line == "- `B`: `%s`" % mine[0] and "`%s`" % mine[1] in text and "`%s`" % mine[2] in text and "RM_OtherMath" not in text
          and "Theirs.xml" not in text,
          "the brief of a homed mod names its kernel (%s), settings and defs in its home and no other file there"
          % b_line)


REAL_TAG_SHOW = M._tag_show     # the git read; main() serves a fixture in its place
EK_LOOK_COMMIT = "9f7f74f3d131856c15f943f0f3d424dc8e80d379"     # the commit that look LOOK-ExplosiveKnockback-blind_round-1-f76b0a judged


def t_a_bar_reads_its_words_from_an_inventory_node(root):
    """ExplosiveKnockback 0.3.0, 2026-12-06: its record.json inventory keeps a bar's words under `what`. The word keys
    missed it, so 43 of the look's 72 bars reached the judge as their bare id, and the round missed two bars whose
    words changed (blast_show_scales_with_damage, blast_show_switches_off_clean: VERSION.json bars_changed)."""
    check(M._node_words({"inventory": [{"id": "G", "what": " G the player sees "}]}, "G") == "G the player sees",
          "an inventory node's `what` is the bar's words")
    tt = table()
    tt["bars"] += [{"id": b, "source": "record.json", "proves_at": "6", "decides": ["sc_f"]} for b in "GH"]
    prev_tt = copy.deepcopy(PREV["version/test_table.json"])
    prev_tt["bars"] += [{"id": b, "source": "record.json", "proves_at": "6", "decides": ["sc_f"]} for b in "GH"]
    prev = dict(PREV, **{"version/test_table.json": prev_tt,
                         "record.json": {"inventory": [{"id": "G", "what": "G as it was"}, {"id": "H", "what": "H"}]}})
    d = make(root, tt=tt)
    with open(os.path.join(d, "record.json"), "w") as f:
        json.dump({"inventory": [{"id": "G", "what": "G in new words"}, {"id": "H", "what": "H"}]}, f)
    was = M._tag_show
    M._tag_show = fake_show(prev)
    try:
        sc = M.round_scope(root, MOD)
    finally:
        M._tag_show = was
    check("G" in sc["in"] and "words" in sc["why"].get("G", "") and "H" in sc["out"],
          "a bar whose inventory words changed is in scope, one whose words stayed is not (%s / %s)" % (
              sc["in"], sc["out"]))
    try:
        ek_tt = json.loads(REAL_TAG_SHOW(EK_LOOK_COMMIT, "design/concepts/ExplosiveKnockback/version/test_table.json"))
        ek_rec = json.loads(REAL_TAG_SHOW(EK_LOOK_COMMIT, "design/concepts/ExplosiveKnockback/record.json"))
    except (OSError, ValueError) as e:
        check(False, "could not look: ExplosiveKnockback's table or record at %s: %s" % (EK_LOOK_COMMIT[:10], e))
        return
    bare = [b["id"] for b in ek_tt["bars"] if "record.json" in M._sources(b) and not M._node_words(ek_rec, b["id"])]
    check(not bare, "every record.json bar of ExplosiveKnockback 0.3.0 at the judged commit has words (%d bare: %s)"
          % (len(bare), bare[:5]))


def main():
    root = tempfile.mkdtemp(prefix="blind_one_round_")
    env = {"RM_REFUSAL_DIR": os.path.join(root, "_refusals"), "RM_OPS_WATCH_DIR": os.path.join(root, "_ops"),
           "RM_DISPATCHER_STATE": os.path.join(root, "_dispatcher"),
           "RM_JUDGE_CALIBRATION": os.path.join(root, "_no_calibration.json"),
           "RM_MATURATION_DISPATCH_DIR": os.path.join(root, "_mdispatch")}
    was_env = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    for k in ("RM_REFUSAL_DIR", "RM_OPS_WATCH_DIR", "RM_DISPATCHER_STATE", "RM_MATURATION_DISPATCH_DIR"):
        os.makedirs(env[k], exist_ok=True)
    was = (M._tag_show, M.certificate)
    M._tag_show = fake_show(PREV)
    M.certificate = lambda r, m, to="blind_challenge": {"ok": True, "rows": []}   # the door's own tests hold it
    try:
        for t in (t_a_first_version_challenges_every_bar, t_a_next_version_challenges_only_new_or_changed_bars,
                  t_an_unreadable_previous_version_narrows_nothing, t_the_brief_names_the_scope,
                  t_no_second_round_opens_on_its_own, t_a_re_entry_after_the_round_opens_no_round,
                  t_a_version_with_nothing_new_opens_no_round, t_the_exit_still_asks_each_repair_validated,
                  t_the_brief_of_a_homed_mod_names_its_code_in_its_homes, t_a_bar_reads_its_words_from_an_inventory_node):
            try:
                t(root)
            except Exception as e:  # noqa: BLE001  a test that raises is red, named
                check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    finally:
        M._tag_show, M.certificate = was
        for k, v in was_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(root, ignore_errors=True)
    print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
