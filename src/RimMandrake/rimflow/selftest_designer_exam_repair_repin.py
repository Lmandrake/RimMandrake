#!/usr/bin/env python3
"""selftest_designer_exam_repair_repin.py - a stage 4 run that repairs the tree for the exam re-pins the accepted stage 3
result in the same close (design/specs/2026-12-10-exam-repair-repins-stage-three/boundary.md; line
RIMMANDRAKE_REPIN_STAGE_THREE_WHEN_STAGE_FOUR_REPAIRS_THE_TREE).

Measured 2026-12-10 on Contagion: stage 4 run rm-role-designer-1796900107 repaired the core leaf `shelter_in_lead` in
tree.json by designer_exam.md step 7 and passed the exam; the accepted stage 3 result still pinned the old tree, so
51 s after the close `reopen_if_stale` sent the concept back to stage 3 and erased the done stage 4 result (one stage 3
run and one more stage 4 run spent). Each test below is named for the page's promise it proves. Temp dirs only."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS = []


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def put(d, name, text):
    with open(os.path.join(d, name), "w", encoding="utf-8") as f:
        f.write(text)


def leaf(i, experience="a pawn climbs out"):
    return {"id": "leaf_%d" % i, "experience": experience}


def concept(root, mod="Foo", running=True):
    """A concept at stage 4 with an open run, stage 3 accepted against the tree as it is now. Returns (dir, state)."""
    import concept_tree as CT
    import designer_stage as DS
    d = os.path.join(root, "design", "concepts", mod)
    os.makedirs(d, exist_ok=True)
    os.makedirs(os.path.join(root, os.path.dirname(CT.OWNER_SHARD)), exist_ok=True)
    open(os.path.join(root, CT.OWNER_SHARD), "a").close()
    put(d, "tree.json", json.dumps({"kind": "mod", "leaves": [leaf(1), leaf(2)]}))
    put(d, "sheet.md", "sheet\n")
    put(d, "scenes.json", json.dumps({"scenes": []}))
    put(d, "floor.json", json.dumps({"lines": []}))
    put(d, "record.json", json.dumps({"root": {"id": "r"}}))
    st = {"stage": 4, "status": "ready", "item": "FOO_ITEM", "mod": mod, "history": [],
          "budget": {"cap": 4000000, "reserve": 60000, "spent": 0, "charges": []}}
    cur = DS.inputs(d, st, root)
    st["results"] = [{"stage": 3, "outcome": "done", "run": "r3", "inputs": dict(cur), "owner_uncited": [],
                      "pinned_at": {k: "abc" for k in DS.INPUT_FILES}}]
    if running:
        st["running"] = {"run": "r4", "stage": 4, "manifest": {}, "reserved": 1000, "at": "2026-12-10T10:00:00Z",
                         "inputs": dict(cur), "owner_uncited": []}
    DS.write_json(DS.state_path(d), st)
    return d, st


def repair_tree(d):
    """The step 7 repair: one core leaf rewritten."""
    put(d, "tree.json", json.dumps({"kind": "mod", "leaves": [leaf(1, "a pawn shelters in lead"), leaf(2)]}))


def close(d, root, outcome="done", errs=(), freeze=True, extra=None):
    import designer_stage as DS
    if freeze:      # the exam that passed was run against the files as they are now (result_errors checks it)
        cur = DS.inputs(d, DS.load_state(d), root)
        put(d, "exam.json", json.dumps({"inputs": {"tree": cur["tree"], "sheet": cur["sheet"]}}))
    res = {"run": "r4", "stage": 4, "outcome": outcome}
    if extra:
        res.update(extra)
    put(d, "result.json", json.dumps(res))
    DS.result_errors = lambda res, dd, st, repo=root: list(errs)
    return DS.close_run(d, "r4", 1000, repo=root)


def t_exam_repair_repins_stage_three(base):
    import designer_stage as DS
    for changed in (["tree"], ["sheet"], ["sheet", "tree"]):
        name = "exam-repair-repins-stage-three (%s): " % ", ".join(changed)
        root = os.path.join(base, "a-" + "-".join(changed))
        d, st = concept(root)
        opened = st["running"]["inputs"]
        if "tree" in changed:
            repair_tree(d)
        if "sheet" in changed:
            put(d, "sheet.md", "sheet, shelter rule worded\n")
        current = DS.inputs(d, st, root)
        moved = sorted(k for k in ("sheet", "tree") if opened[k] != current[k])
        check(name + "the run changed the intended files", moved == changed, moved)

        ok, why = close(d, root)
        st = DS.load_state(d)
        s3 = [r for r in st["results"] if r["stage"] == 3 and r["outcome"] == "done"]
        check(name + "the stage 4 close is accepted and the concept moves to stage 5",
              ok and st["stage"] == 5, (ok, why, st["stage"]))
        stale = DS.stale_stage(d, st, root)
        check(name + "nothing is stale after the close", stale == (None, []), stale)
        check(name + "the stage 3 result pins the repaired hashes and records the repin",
              len(s3) == 1 and all(s3[0]["inputs"][k] == current[k] for k in changed)
              and s3[0].get("repinned") and s3[0]["repinned"][-1]["inputs"] == changed
              and "r4" in str(s3[0]["repinned"][-1]["sources"]), s3)
        check(name + "the history names the run and the inputs",
              any(h["what"] == "exam_repair_repin" and "r4" in h["why"]
                  and all(k in h["why"] for k in changed) for h in st["history"]), st["history"][-3:])
        why_open = DS.reopen_if_stale(d, st, root)
        check(name + "the next open reopens nothing and the done stage 4 result stays",
              why_open is None and any(r["stage"] == 4 and r["outcome"] == "done" for r in st["results"]),
              (why_open, [(r["stage"], r["outcome"]) for r in st["results"]]))


def t_a_tree_change_outside_an_exam_repair_still_reopens_stage_three(base):
    import designer_stage as DS
    # by hand, between runs: stage 3's pin is the old tree and no run holds it
    root = os.path.join(base, "b")
    d, st = concept(root, running=False)
    repair_tree(d)
    why = DS.reopen_if_stale(d, st, root)
    check("a-tree-change-outside-an-exam-repair-still-reopens-stage-three: a change by hand between runs reopens stage 3",
          why and st["stage"] == 3 and "tree" in why, (why, st["stage"]))
    # a stage 4 run opened over a tree that was already changed (the open's inputs are not stage 3's pin)
    root = os.path.join(base, "b2")
    d, st = concept(root)
    repair_tree(d)
    st["running"]["inputs"] = DS.inputs(d, st, root)        # the run was handed the changed tree
    DS.write_json(DS.state_path(d), st)
    ok, why = close(d, root)
    st = DS.load_state(d)
    check("a-tree-change-outside-an-exam-repair-still-reopens-stage-three: a change that was there before the run opened "
          "is no repair of this run: stage 3 is stale", ok and DS.stale_stage(d, st, root)[0] == 3
          and not any(h["what"] == "exam_repair_repin" for h in st["history"]), (ok, DS.stale_stage(d, st, root)))
    # the run also changed scenes.json: no exam repair names that
    root = os.path.join(base, "b3")
    d, _ = concept(root)
    repair_tree(d)
    put(d, "scenes.json", json.dumps({"scenes": [{"id": "x"}]}))
    ok, why = close(d, root)
    st = DS.load_state(d)
    s, changed = DS.stale_stage(d, st, root)
    check("a-tree-change-outside-an-exam-repair-still-reopens-stage-three: a scenes.json change is no exam repair "
          "(nothing is re-pinned, stage 3 stale on tree and scenes)",
          s == 3 and set(changed) == {"tree", "scenes"} and not any(h["what"] == "exam_repair_repin" for h in st["history"]),
          (s, changed))
    # an exam frozen against the old tree read no repaired file: nothing is re-pinned
    root = os.path.join(base, "b6")
    d, _ = concept(root)
    old_inputs = DS.inputs(d, DS.load_state(d), root)
    repair_tree(d)
    put(d, "exam.json", json.dumps({"inputs": {"tree": old_inputs["tree"], "sheet": old_inputs["sheet"]}}))
    ok, why = close(d, root, freeze=False)
    st = DS.load_state(d)
    check("a-tree-change-outside-an-exam-repair-still-reopens-stage-three: an exam frozen against another tree "
          "re-pins nothing", DS.stale_stage(d, st, root)[0] == 3 and not any(
              h["what"] == "exam_repair_repin" for h in st["history"]), DS.stale_stage(d, st, root))
    # a run that ends rejected re-pins nothing
    root = os.path.join(base, "b4")
    d, _ = concept(root)
    repair_tree(d)
    ok, why = close(d, root, errs=["exam: 7/10 is under 90%"])
    st = DS.load_state(d)
    check("a-tree-change-outside-an-exam-repair-still-reopens-stage-three: a rejected stage 4 close re-pins nothing",
          not ok and DS.stale_stage(d, st, root)[0] == 3, (ok, DS.stale_stage(d, st, root)))
    # a non-done stage 4 close (e.g. blocked, where result_errors runs no exam check) re-pins nothing
    root = os.path.join(base, "b7")
    d, _ = concept(root)
    repair_tree(d)
    ok, why = close(d, root, outcome="blocked", extra={"on": "DEP_ITEM"})
    st = DS.load_state(d)
    check("a-tree-change-outside-an-exam-repair-still-reopens-stage-three: a non-done stage 4 close re-pins nothing",
          ok and st["status"] == "blocked" and DS.stale_stage(d, st, root)[0] == 3
          and not any(h["what"] == "exam_repair_repin" for h in st["history"]),
          (ok, why, st["status"], DS.stale_stage(d, st, root)))
    # The repair would qualify at stage 4. Only the stage differs here.
    root = os.path.join(base, "b5")
    d, st = concept(root)
    repair_tree(d)
    cur = DS.inputs(d, st, root)
    put(d, "exam.json", json.dumps({"inputs": {"tree": cur["tree"], "sheet": cur["sheet"]}}))
    st["stage"] = 3
    st["running"]["stage"] = 3
    st["status"] = "locked"  # Keep the stage 3 result visible to accepted().
    before = json.dumps(st)
    repinned = DS.repin_exam_repair(st, d, st["running"], root, "abc")
    check("a-tree-change-outside-an-exam-repair-still-reopens-stage-three: the re-pin helper acts for stage 4 only",
          repinned == [] and json.dumps(st) == before, repinned)


def main():
    with tempfile.TemporaryDirectory(dir=os.environ.get("RM_SCRATCH") or None) as base:
        import designer_stage as DS
        keep = DS.result_errors
        try:
            for t in (t_exam_repair_repins_stage_three, t_a_tree_change_outside_an_exam_repair_still_reopens_stage_three):
                try:
                    t(base)
                except Exception as e:  # noqa: BLE001 - a crash is a failure of its promise
                    import traceback
                    traceback.print_exc()
                    check("%s crashed: %s: %s" % (t.__name__, type(e).__name__, e), False)
        finally:
            DS.result_errors = keep
    print("selftest_designer_exam_repair_repin: %s" % ("FAIL (%d)" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
