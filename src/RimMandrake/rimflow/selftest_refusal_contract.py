#!/usr/bin/env python3
"""selftest_refusal_contract.py - the refusal record, its check, the repeat cache and the counters
(RIMMANDRAKE_BUILD_REFUSAL_CONTRACT_CHECK_AND_CACHE, spec design/specs/2026-11-12-refusal-contract-for-judges-and-gates.md).

Good: a well-formed verdict is stored whole and counted. Malformed: each defect class is refused with its reason and does
not count against the item; a second one from the same brief alarms the family. Repeat: the same refusal on unchanged
evidence at the same sha is answered from the cache and never counted; changed evidence is judged again. Counters: the
3rd refusal of one clause is due for repair, the 4th refused verdict alarms the item and stops judging; a family rate
trips at >70% of 20 and at all of 8 across 3 items, and a healthy family does not. Those counters bind a CALIBRATED brief
only: an advisory (uncalibrated) refusal is stored but raises no repair and no alarm (RIMMANDRAKE_EARN_CALIBRATION_BOTH_WAYS).
Every write goes to a temp dir."""
import copy
import json
import os
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import incident  # noqa: E402
import refusal_contract as RC  # noqa: E402

FAILS = []
CRIT = {"C1": "the knockback scene pushes a pawn at least 3 cells", "C2": "the log holds no red error"}


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def given(root):
    return {"root": root, "criteria": dict(CRIT), "inputs": ["scene.log", "player.log"]}


def good(item="ITEM_A", family="scene_look", sha="abc123", ev="scene.log:2"):
    return {"item": item, "family": family, "sha": sha,
            "passed": [{"clause": "C2", "evidence": ["player.log"]}],
            "refusals": [{"clause": "C1", "criterion_hash": RC.criterion_hash(CRIT["C1"]), "evidence": [ev],
                          "observed": "pawn displaced 1 cell after the blast",
                          "would_pass": "scene.log shows displaced >= 3 cells for pawn Kira after BlastAt",
                          "smallest_fix": {"what": "raise KnockbackForce in RM_ExplosiveKnockback def to 6",
                                           "attainable": "yes", "cost": "edit"},
                          "criterion_verdict": "sound",
                          "criterion_why": "Three cells is what the owner's line asks and the scene can show it."}]}


def write(root, name, text):
    with open(os.path.join(root, name), "w") as f:
        f.write(text)


def malformed(root):
    g = given(root)
    cases = {
        ("a required field missing", "would_pass is missing"): lambda v: v["refusals"][0].pop("would_pass"),
        ("an empty phrase as would_pass", "says nothing checkable"): lambda v: v["refusals"][0].update(would_pass="does not pass, needs more work"),
        ("would_pass restating the clause", "restates the clause"): lambda v: v["refusals"][0].update(would_pass=CRIT["C1"]),
        ("evidence not among the given inputs", "not one of the inputs"): lambda v: v["refusals"][0].update(evidence=["other.log:1"]),
        ("evidence lines outside the file", "lines outside"): lambda v: v["refusals"][0].update(evidence=["scene.log:40"]),
        ("observed quoting nothing of the evidence", "quotes no token"): lambda v: v["refusals"][0].update(observed="seems wrong to me"),
        ("a stale criterion hash", "criterion_hash"): lambda v: v["refusals"][0].update(criterion_hash="0" * 16),
        ("a clause outside the criterion set", "not in the criterion set"): lambda v: v["refusals"][0].update(clause="C9"),
        ("a bad criterion_verdict enum", "criterion_verdict is not one of"): lambda v: v["refusals"][0].update(criterion_verdict="meh"),
        ("smallest_fix with no cost class", "cost is not one of"): lambda v: v["refusals"][0]["smallest_fix"].pop("cost"),
        ("a clause left unjudged (coverage)", "neither passed nor refused"): lambda v: v.update(passed=[]),
        ("a given input in no evidence (coverage)", "in no passed or refused"): lambda v: v["passed"][0].update(evidence=[]),
        ("a clause both passed and refused", "both passed and refused"): lambda v: v["passed"].append({"clause": "C1", "evidence": []}),
        # RIMMANDRAKE_CHECK_PASSED_CONTRACT_EVIDENCE
        ("a passed row citing lines outside its file", "lines outside"): lambda v: v["passed"][0].update(evidence=["player.log:400"]),
        ("observed sharing one word with its evidence", "too little"): lambda v: v["refusals"][0].update(observed="the pawn is wrong somehow"),
    }
    for (name, why), mut in cases.items():
        v = good()
        mut(v)
        errs = RC.check(v, g)
        check("malformed: %s is refused for that reason" % name, any(why in e for e in errs), errs)
    check("good: the well-formed verdict has no errors", RC.check(good(), g) == [], RC.check(good(), g))
    # RIMMANDRAKE_FIX_LIVE_GAME_LOOK_REFUSAL_MALFORMED_ON_PICTURE_EVIDENCE: a refusal that cites a picture AND a text
    # file describes the picture; its observed need not share words with the text file (live_game look, 2026-12-07)
    with open(os.path.join(root, "shot.png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")
    gp = {"root": root, "criteria": dict(CRIT), "inputs": ["scene.log", "shot.png"]}
    vp = good()
    vp["passed"] = [{"clause": "C2", "evidence": ["scene.log"]}]
    vp["refusals"][0].update(evidence=["shot.png", "scene.log"],
                             observed="only two hook tops show above the rim, no rails cross the tan wall strip")
    errors = RC.check(vp, gp)
    check("picture+text evidence: observed that describes the picture is well formed", errors == [], errors)
    vt = good()
    vt["refusals"][0].update(evidence=["scene.log:2", "scene.log"], observed="seems wrong to me")
    check("text-only evidence: observed quoting nothing is still refused",
          any("quotes no token" in e for e in RC.check(vt, g)), RC.check(vt, g))
    v = good()
    v["refusals"][0].pop("new_since", None)
    check("new_since: optional on the first refusal, required after", RC.check(v, g, prior=0) == []
          and any("new_since" in e for e in RC.check(v, g, prior=1)), RC.check(v, g, prior=1))
    v["refusals"][0]["new_since"] = "unfixed:C1"
    check("new_since: unfixed:<clause> accepted", RC.check(v, g, prior=1) == [], RC.check(v, g, prior=1))
    v["refusals"][0]["new_since"] = "maybe"
    check("new_since: an unknown tag refused", bool(RC.check(v, g, prior=1)))
    v["refusals"][0]["new_since"] = "first"
    check("new_since: 'first' refused after the first refusal", any("'first'" in e for e in RC.check(v, g, prior=1)),
          RC.check(v, g, prior=1))
    v = good()
    v["passed"][0].update(evidence=[])
    uncited = sorted(set(RC._inputs(g)) - {RC._split(e)[0] for r in v["refusals"] for e in r["evidence"]})
    g3 = dict(g, optional=uncited)
    check("optional: an input named in given.optional need not be cited (judge_beside's scope_bars.json)",
          bool(uncited) and RC.check(v, g3) == [], (uncited, RC.check(v, g3)))
    check("optional: an optional input may still be cited", RC.check(good(), dict(g, optional=uncited)) == [],
          RC.check(good(), dict(g, optional=uncited)))
    g2 = dict(g, sha="abc123")
    check("sha: the given sha accepted", RC.check(good(), g2) == [], RC.check(good(), g2))
    check("sha: a verdict on another sha than the given one refused",
          any("not the given sha" in e for e in RC.check(good(sha="def456"), g2)), RC.check(good(sha="def456"), g2))


def store_and_counts(root, ops):
    g = given(root)
    allpass = good(item="ITEM_ALLPASS")
    allpass["refusals"] = []
    allpass["passed"].append({"clause": "C1", "evidence": ["scene.log:2"]})
    rp = RC.submit(allpass, g, now=1793999000)
    row = RC._row_at(rp.get("pointer")) if rp.get("pointer") else None
    check("an all-pass verdict is stored whole (RIMMANDRAKE_CHECK_PASSED_CONTRACT_EVIDENCE)",
          rp["ok"] and isinstance(row, dict) and row.get("kind") == "pass" and row.get("verdict") == allpass,
          (rp, row))
    bad = good(item="ITEM_M")
    bad["refusals"][0]["would_pass"] = "insufficient"
    r1 = RC.submit(bad, g, now=1794000000)
    it = RC.counters()["items"]["ITEM_M"]
    check("a malformed verdict is stored but not counted against the item",
          not r1["ok"] and not r1["counted"] and it["refused"] == 0 and it["verdicts"] == 0 and not r1["alarms"],
          (r1, it))
    r2 = RC.submit(bad, g, now=1794000060)
    check("a second malformed verdict from one brief alarms the family (brief FAILED)",
          not r2["ok"] and [a["subject"] for a in r2["alarms"]] == ["family:scene_look"]
          and RC.counters()["items"]["ITEM_M"]["refused"] == 0, r2["alarms"])
    RC.clear("family:scene_look", "test reset")

    r = RC.submit(good(), g, now=1794001000)
    check("good: stored and counted, nothing cached, judging may go on",
          r["ok"] and r["counted"] and not r["cached"] and r["may_judge"] and not r["alarms"], r)
    with open(RC.records_path()) as f:
        rows = [json.loads(x) for x in f]
    whole = [x for x in rows if x.get("kind") == "refusal"]
    check("the record is stored whole (no cut), under a pointer", whole and whole[-1]["record"] == good()["refusals"][0]
          and RC.counters()["cache"][whole[-1]["key"]]["pointer"].startswith("refusals.jsonl:"))

    v2 = good()
    v2["refusals"][0]["new_since"] = "unfixed:C1"
    r = RC.submit(v2, g, now=1794002000)
    check("repeat: same clause, criterion, evidence and sha -> answered from the cache, not counted",
          r["ok"] and r["cached"] == ["C1"] and not r["counted"]
          and RC.counters()["items"]["ITEM_A"]["refused"] == 1, (r, RC.counters()["items"]["ITEM_A"]))
    pj = RC.prejudge("ITEM_A", "abc123", g)
    check("prejudge: the cached clause is not judged again", list(pj) == ["C1"], pj)
    check("prejudge: another sha has nothing cached", RC.prejudge("ITEM_A", "def456", g) == {})
    write(root, "scene.log", "BlastAt 10,10\npawn Kira displaced 2 cells\nend\n")
    check("prejudge: changed evidence content is judged again", RC.prejudge("ITEM_A", "abc123", g) == {})
    r = RC.submit(v2, g, now=1794003000)
    check("changed evidence: a new refusal, counted", r["counted"] and not r["cached"]
          and RC.counters()["items"]["ITEM_A"]["clauses"]["C1"] == 2, r)
    write(root, "scene.log", "BlastAt 10,10\npawn Kira displaced 2.5 cells\nend\n")
    r = RC.submit(v2, g, now=1794004000)
    check("the 3rd refusal of one clause: repair due and the item's alarm row",
          r["repair_due"] == ["C1"] and [a["subject"] for a in r["alarms"]] == ["item:ITEM_A"] and r["may_judge"] is False,
          r)
    RC.clear("item:ITEM_A", "criteria repaired")
    write(root, "scene.log", "BlastAt 10,10\npawn Kira displaced 2.7 cells\nend\n")
    v3 = copy.deepcopy(v2)
    v3["sha"] = "fff000"
    r = RC.submit(v3, g, now=1794005000)
    check("the 4th refused verdict on one item alarms it and stops judging",
          RC.counters()["items"]["ITEM_A"]["refused"] == 4 and "4 refused verdicts" in r["alarms"][0]["why"]
          and not RC.may_judge("ITEM_A"), r)
    told = [json.loads(x) for x in open(os.path.join(ops, "told.jsonl")) if RC.ALARM_ID in x]
    check("one told row per fresh trip (family, item, item after release)", len(told) == 3, len(told))
    ok = good(item="ITEM_P")
    ok["refusals"] = []
    ok["passed"] = [{"clause": "C1", "evidence": ["scene.log:2"]}, {"clause": "C2", "evidence": ["player.log"]}]
    r = RC.submit(ok, g, now=1794006000)
    check("a passing verdict counts as a verdict, not a refusal",
          r["ok"] and r["counted"] and RC.counters()["items"]["ITEM_P"] == {
              "refused": 0, "verdicts": 1, "clauses": {}, "malformed": {}}, RC.counters()["items"]["ITEM_P"])


def first_look_under_a_shared_item(root):
    """2026-12-24: five droids' verdicts went in under one ledger item; four correct first looks read as repeats and
    rang family:art_judge_brief (brief FAILED). The item id is the launcher's fact, so it is never the brief's fault."""
    g = given(root)
    RC.submit(good(item="ITEM_CAST"), g, now=1794006100)
    v = good(item="ITEM_CAST", sha="droid2")
    v["refusals"][0]["new_since"] = "first"
    rs = [RC.submit(v, g, now=1794006200 + i) for i in range(4)]
    check("shared item: 'first' after another subject's refusal is refused with its REPAIR",
          all(not r["ok"] and any("REPAIR:" in e and "ITEM_CAST:<subject>" in e for e in r["errors"]) for r in rs),
          rs[0]["errors"])
    check("shared item: it counts nothing against the brief and rings no alarm",
          not any(r["alarms"] for r in rs) and not RC.counters()["items"]["ITEM_CAST"]["malformed"], rs[-1]["alarms"])
    own = dict(v, item="ITEM_CAST:droid2")
    r = RC.submit(own, g, now=1794006300)
    check("shared item: the REPAIR works, the same verdict under its own id is counted", r["ok"] and r["counted"], r)
    # must still ring: a verdict with a fault of the judge's own beside 'first', and a judge that leaves new_since out
    for name, item, edit in (("another fault beside 'first'", "ITEM_CAST2", {"would_pass": "insufficient"}),
                             ("new_since left out", "ITEM_CAST3", {"new_since": ""})):
        RC.submit(good(item=item), g, now=1794006400)
        b = copy.deepcopy(dict(v, item=item))
        b["refusals"][0].update(edit)
        rs = [RC.submit(b, g, now=1794006500 + i) for i in range(2)]
        check("shared item: %s still alarms the family" % name,
              [a["subject"] for a in rs[1]["alarms"]] == ["family:scene_look"], rs[1])
        RC.clear("family:scene_look", "test reset")


def families(root):
    g = given(root)
    os.environ["RM_REFUSAL_DIR"] = os.path.join(root, "fam")
    for i in range(8):
        r = RC.submit(good(item="F_%d" % (i % 3), family="gate_x", sha="s%d" % i), g, now=1794100000 + i)
    check("a family refusing all of its last 8 across 3 items alarms", any(
        a["subject"] == "family:gate_x" for a in r["alarms"]), r["alarms"])
    trips = []
    for i in range(20):
        v = good(item="H_%d" % i, family="healthy", sha="h%d" % i)
        if i % 2:
            v["refusals"] = []
            v["passed"] = [{"clause": "C1", "evidence": ["scene.log:2"]}, {"clause": "C2", "evidence": ["player.log"]}]
        trips += [a for a in RC.submit(v, g, now=1794200000 + i)["alarms"] if a["subject"] == "family:healthy"]
    check("a family refusing 50% of its last 20 does not alarm", not trips, trips)
    hist = [{"item": "x%d" % (i % 2), "refused": i % 5 != 0} for i in range(20)]
    check("80% of the last 20 trips the rate even across 2 items", RC._family_trip(hist) is not None)
    hist = [{"item": "x", "refused": i % 10 >= 3} for i in range(20)]
    check("70% exactly does not trip (more than 70% does)", RC._family_trip(hist) is None, RC._family_trip(hist))
    rt = incident.route_of(incident.load_table(), RC.ALARM_ID)
    check("the alarm routes to the Conductor", rt and rt["reader"] == "Conductor" and rt.get("cause") == "refusals", rt)


def advisory(root):
    """RIMMANDRAKE_EARN_CALIBRATION_BOTH_WAYS: an UNTESTED family's refusals are stored, never repair or alarm."""
    g = given(root)
    os.environ["RM_REFUSAL_DIR"] = os.path.join(root, "adv")
    out = []
    for i in range(5):
        write(root, "scene.log", "BlastAt 10,10\npawn Kira displaced 1.%d cells\nend\n" % i)
        v = good(item="ITEM_ADV", family="untested_fam")
        if i:
            v["refusals"][0]["new_since"] = "unfixed:C1"
        out.append(RC.submit(v, g, now=1794300000 + i))
    check("advisory: an UNTESTED family's refusals are stored and marked advisory",
          all(r["ok"] and r["advisory"] and r["calibration"] == "UNTESTED" for r in out), out)
    check("advisory: five refusals of one clause raise no repair and no alarm",
          not any(r["repair_due"] or r["alarms"] for r in out) and not RC.open_alarms() and RC.may_judge("ITEM_ADV"),
          [(r["repair_due"], r["alarms"]) for r in out])
    with open(RC.records_path()) as f:
        n = sum(1 for x in f if '"ITEM_ADV"' in x)
    check("advisory: each refusal is still kept whole in the store", n == 5, n)
    write(root, "scene.log", "BlastAt 10,10\npawn Kira displaced 1 cell\nend\n")


def cli(root):
    p = os.path.join(root, "v.json")
    v = good()
    v["given"] = given(root)
    with open(p, "w") as f:
        json.dump(v, f)
    v["refusals"][0]["would_pass"] = "weak"
    q = os.path.join(root, "bad.json")
    with open(q, "w") as f:
        json.dump(v, f)
    check("cli: check exits 0 on a good verdict and 1 on a malformed one",
          RC.main(["check", p]) == 0 and RC.main(["check", q]) == 1)
    # `calibrate --help` once ran a full calibrate and reset six rows (2026-11-25): a help ask or an unknown flag
    # must write nothing
    ran, real = [], RC.calibrate
    RC.calibrate = lambda **k: ran.append(k) or {"families": {}}
    try:
        rc_help = [RC.main(["calibrate", "--help"]), RC.main(["calibrate", "-h"]), RC.main(["--help"])]
        rc_bogus = RC.main(["calibrate", "--bogus"])
        check("cli: calibrate --help and -h print the usage, exit 0 and run no calibrate",
              rc_help == [0, 0, 0] and not ran, (rc_help, ran))
        check("cli: calibrate with an unknown flag exits 2 and runs no calibrate", rc_bogus == 2 and not ran,
              (rc_bogus, ran))
        RC.main(["calibrate", "--no-run"])
        check("cli: calibrate --no-run still runs the calibrate", ran == [{"run_free": False, "model": ()}], ran)
    finally:
        RC.calibrate = real


def release_cli(root):
    path = RC.alarms_path()
    if os.path.exists(path):
        os.remove(path)
    RC.alarm("family:rel_x", "tripped", now=1000)
    RC.alarm("family:rel_x", "again", now=1001)
    check("release: no --why is refused (usage)", RC.main(["release", "family:rel_x"]) == RC.USAGE
          and RC.main(["release", "family:rel_x", "--why", "  "]) == RC.USAGE)
    check("release: a still-open row after a refused release", len(RC.open_alarms()) == 1)
    check("release: closes the row", RC.main(["release", "family:rel_x", "--why", "fixed", "--by", "CONDUCTOR"]) == RC.RELEASED)
    row = json.load(open(path))["family:rel_x"]
    check("release: row closed, kept, trips intact, who and why on it", row["open"] is False and row["trips"] == 2
          and row["releases"][0]["why"] == "fixed" and row["releases"][0]["by"] == "CONDUCTOR", row)
    check("release: a second release says nothing is open", RC.main(["release", "family:rel_x", "--why", "x"]) == RC.NOTHING_OPEN)
    check("release: an unknown subject is its own answer", RC.main(["release", "family:nope", "--why", "x"]) == RC.NO_SUCH_SUBJECT)
    again = RC.alarm("family:rel_x", "back", now=2000)
    check("release: the next trip tells again, keeps trips and history",
          again["open"] and again["trips"] == 3 and len(again["releases"]) == 1 and again["first_at"] == RC.iso(2000), again)
    with open(path, "w") as f:
        f.write("{not json")
    check("release: an unreadable store is not 'nothing to release'",
          RC.main(["release", "family:rel_x", "--why", "x"]) == RC.STORE_UNREADABLE)
    os.remove(path)


def advance_tuning(root):
    """RIMMANDRAKE_TUNE_ADVANCE_REFUSAL_ALARM_BLOCKS_NOTHING_AS_CODED: the maturation_advance alarm counts within a
    rolling 24 hours, never counts a hand step waiting on a person, and only tells (nothing reads may_judge to block)."""
    os.environ["RM_REFUSAL_DIR"] = os.path.join(root, "adv_tune")
    crit = dict(CRIT, owner_said="the owner's words are on the ledger for this move")
    g = {"root": root, "criteria": crit, "inputs": ["scene.log", "player.log"]}

    def adv(item, n, clause="C1"):
        v = good(item=item, family="maturation_advance", sha="sha%d" % n)
        v["refusals"][0]["clause"] = clause
        v["refusals"][0]["criterion_hash"] = RC.criterion_hash(crit[clause])
        v["passed"] += [{"clause": c, "evidence": ["player.log"]} for c in crit if c not in ("C2", clause)]
        v["refusals"][0]["new_since"] = "unfixed:%s" % clause if n else "first"
        return v
    t0 = 1794100000
    rs = [RC.submit(adv("Spread@0.1.0", n), g, now=t0 + n * 25 * 3600) for n in range(4)]
    check("(a) four refused advances 25 hours apart do not trip the item alarm",
          all(r["counted"] for r in rs) and not any(a["subject"].startswith("item:") for r in rs for a in r["alarms"]),
          [r["alarms"] for r in rs])
    rs = [RC.submit(adv("Hand@0.1.0", n, "owner_said"), g, now=t0 + n * 60) for n in range(4)]
    check("(b) refusals of a hand step waiting on a person (owner_said) trip nothing and owe no criteria repair",
          not any(r["alarms"] or r["repair_due"] for r in rs), [(r["alarms"], r["repair_due"]) for r in rs])
    fam = [h for h in RC.counters()["families"].get("maturation_advance") or [] if h.get("item") == "Hand@0.1.0"]
    check("(b) the family limits are unchanged: a hand-step refusal still counts as refused in the family history",
          len(fam) == 4 and all(h["refused"] for h in fam), fam)
    rs = [RC.submit(adv("Loop@0.1.0", n), g, now=t0 + n * 600) for n in range(4)]
    trip = [a for a in rs[-1]["alarms"] if a["subject"] == "item:Loop@0.1.0"]
    check("(c) four refused advances within an hour trip the item alarm, and it tells (told_at set)",
          trip and trip[0].get("told_at"), rs[-1]["alarms"])
    ok_v = good(item="Loop@0.1.0", family="maturation_advance", sha="sha9")
    ok_v["refusals"] = []
    ok_v["passed"] += [{"clause": "C1", "evidence": ["scene.log:2"]}, {"clause": "owner_said", "evidence": ["player.log"]}]
    r = RC.submit(ok_v, g, now=t0 + 3000)
    check("(c) a passing advance after the trip is accepted: the alarm only tells", r["ok"] and r["counted"], r)
    with open(RC.counters_path(), "w") as f:
        f.write("{torn")
    try:
        RC.submit(adv("Torn@0.1.0", 0), g, now=t0)
        got = "no raise"
    except (OSError, ValueError) as e:
        got = "raised %s" % type(e).__name__
    check("(d) an unreadable counter store raises (its own answer), never reads as no history",
          got.startswith("raised"), got)
    os.remove(RC.counters_path())
    r = RC.submit(adv("Fresh@0.1.0", 0), g, now=t0)
    check("(d) empty history: counted, no trip", r["counted"] and not r["alarms"], r)
    # A privileged runner can still write to a directory with mode 0500.
    denied = PermissionError("counter write denied")
    got = None
    with patch.object(RC, "_write", side_effect=denied) as write_state:
        try:
            RC.submit(adv("Fresh@0.1.0", 1), g, now=t0 + 60)
        except OSError as e:
            got = e
    check("(d) a failed write raises (its own answer), never 'no trip'",
          got is denied and write_state.call_args.args[0] == RC.counters_path(), got)


def told_stays_in_test_dir(root):
    """RIMMANDRAKE_SCOPE_ALARM_TOLD_ROW_SELFTEST_PAGED_CONDUCTOR: selftest_control pointed RM_REFUSAL_DIR at a temp dir
    and nothing else; its alarm's told row still went to the live told ledger and paged the Conductor
    (refusals-20261119145232, eight rows in five minutes). A process that moved the rows moves their told row with them."""
    saved = {k: os.environ.pop(k, None) for k in ("RM_OPS_WATCH_DIR", "RM_DISPATCHER_STATE")}
    real_ops, live = incident.REAL_OPS, os.path.join(root, "live_ops")
    os.makedirs(live)
    incident.REAL_OPS = live                       # stands in for the live ledger's folder
    os.environ["RM_REFUSAL_DIR"] = iso = os.path.join(root, "iso")
    try:
        row = RC.alarm("control:test_mirror", "a test alarm", now=1794300000)
    finally:
        incident.REAL_OPS = real_ops
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    check("an alarm under a moved RM_REFUSAL_DIR writes no told row to the live ledger",
          not os.path.exists(os.path.join(live, "told.jsonl")), os.listdir(live))
    check("its told row lands beside its own rows", os.path.exists(os.path.join(iso, "told.jsonl")) and not
          row.get("told_error"), (os.listdir(iso) if os.path.isdir(iso) else "no dir", row.get("told_error")))


def clear_of_closed_row_writes_nothing(root):
    """A release of a row that is already closed adds nothing and does not rewrite the file. Measured 2026-12-15: the
    calibration watch cleared every CALIBRATED family each minute, so closed rows held thousands of identical releases
    (set_down_judge 6336) and alarms.json reached 3.0 MB, rewritten on the D: drive at every tick."""
    RC.alarm("calibration:test_closed", "FAILED", now=1794400000)
    RC.clear("calibration:test_closed", "reads CALIBRATED", now=1794400060, by="watch")
    path = RC.alarms_path()
    before, mtime = open(path).read(), os.stat(path).st_mtime_ns
    row = RC.clear("calibration:test_closed", "reads CALIBRATED", now=1794400120, by="watch")
    check("a second release of a closed row appends no release and leaves the file as it was",
          open(path).read() == before and os.stat(path).st_mtime_ns == mtime and len(row["releases"]) == 1
          and row["open"] is False, row)
    RC.alarm("calibration:test_closed", "FAILED again", now=1794400180)
    row = RC.clear("calibration:test_closed", "reads CALIBRATED", now=1794400240, by="watch")
    check("a release after a fresh trip is still recorded", len(row["releases"]) == 2 and row["open"] is False, row)
    check("a release of a subject with no row returns None", RC.clear("calibration:no_such", "x") is None)


def test_process_refused_live_store(root):
    """A test process must be refused any write to the live refusal store (REAL_DIR), whether RM_REFUSAL_DIR is unset
    or pointed at REAL_DIR (directly or via symlink). Non-test processes and temp RM_REFUSAL_DIR stay green."""
    import builtins
    import test_process as TP
    saved_dir = os.environ.get("RM_REFUSAL_DIR")
    saved_mark = os.environ.get(TP.MARK)
    os.environ[TP.MARK] = "1"
    opened = []
    real_open = builtins.open

    def guarded_open(path, mode="r", *a, **k):
        if any(m in mode for m in ("w", "a", "x", "+")) and os.path.realpath(str(path)).startswith(
                os.path.realpath(RC.REAL_DIR) + os.sep):
            opened.append(str(path))
            raise AssertionError("attempted real store open: %s" % path)
        return real_open(path, mode, *a, **k)

    try:
        sym = os.path.join(root, "sym_real_refusal")
        os.symlink(RC.REAL_DIR, sym)
        for label, val in (("unset", None), ("REAL_DIR", RC.REAL_DIR), ("symlink", sym)):
            if val is None:
                os.environ.pop("RM_REFUSAL_DIR", None)
            else:
                os.environ["RM_REFUSAL_DIR"] = val
            with patch("builtins.open", guarded_open):
                try:
                    RC._store({"kind": "pass"})
                    store_refused = False
                except TP.TestLiveEffect:
                    store_refused = True
                except AssertionError:
                    store_refused = False
                try:
                    RC._write(RC.counters_path(), {})
                    write_refused = False
                except TP.TestLiveEffect:
                    write_refused = True
                except AssertionError:
                    write_refused = False
                try:
                    RC.submit(good(), given(root))
                    submit_refused = False
                except TP.TestLiveEffect:
                    submit_refused = True
                except AssertionError:
                    submit_refused = False
            check("a test process is refused live refusal store writes (%s)" % label,
                  store_refused and write_refused and submit_refused and not opened,
                  (store_refused, write_refused, submit_refused, opened))
        # STAYS GREEN: non-test process is not refused by _guard_live_write
        guard = getattr(RC, "_guard_live_write", None)
        if guard is None:
            check("refusal_contract._guard_live_write exists", False, "missing _guard_live_write")
        else:
            with patch.object(TP, "under_test", return_value=False):
                guard(os.path.join(RC.REAL_DIR, "refusals.jsonl"))
            check("non-test process stays green on _guard_live_write", True)
    finally:
        if saved_dir is None:
            os.environ.pop("RM_REFUSAL_DIR", None)
        else:
            os.environ["RM_REFUSAL_DIR"] = saved_dir
        if saved_mark is None:
            os.environ.pop(TP.MARK, None)
        else:
            os.environ[TP.MARK] = saved_mark


def main():
    env = {k: os.environ.get(k) for k in ("RM_REFUSAL_DIR", "RM_OPS_WATCH_DIR", "RM_DISPATCHER_STATE",
                                          "RM_JUDGE_CALIBRATION", "RM_CALIBRATION_ROOT")}
    try:
        with tempfile.TemporaryDirectory() as root:
            ops = os.path.join(root, "ops")
            os.makedirs(ops)
            os.environ.update(RM_REFUSAL_DIR=os.path.join(root, "refusals"), RM_OPS_WATCH_DIR=ops,
                              RM_DISPATCHER_STATE=os.path.join(root, "dispatcher"))
            write(root, "scene.log", "BlastAt 10,10\npawn Kira displaced 1 cell\nend\n")
            write(root, "player.log", "Loaded 13 mods\n")
            # the counters bind a CALIBRATED brief only: these families are calibrated at their brief's hash
            write(root, "brief.md", "a calibrated brief\n")
            h = RC.brief_hash(["brief.md"], root)
            with open(os.path.join(root, "cal.json"), "w") as f:
                json.dump({"families": {fam: {"brief": ["brief.md"], "hash": h, "status": "CALIBRATED", "cases": {}}
                                        for fam in ("scene_look", "gate_x", "healthy", "maturation_advance")}}, f)
            os.environ.update(RM_JUDGE_CALIBRATION=os.path.join(root, "cal.json"), RM_CALIBRATION_ROOT=root)
            malformed(root)
            store_and_counts(root, ops)
            first_look_under_a_shared_item(root)
            families(root)
            advisory(root)
            cli(root)
            release_cli(root)
            advance_tuning(root)
            told_stays_in_test_dir(root)
            clear_of_closed_row_writes_nothing(root)
            test_process_refused_live_store(root)
    finally:
        for k, v in env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("selftest_refusal_contract: %s" % ("FAIL (%d)" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
