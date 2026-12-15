#!/usr/bin/env python3
"""selftest_judge_loop_preflight.py: the promises of design/specs/2026-12-14-judge-loop-preflight/boundary.md, one test
each, by name. A judge loop is not ended by a fault of the pipeline that a program could repair before the judge starts.

Danger: in the week to 2026-12-14, 18 judge loops (45.1 million weighted tokens) ended on a fault of the pipeline, never of
the mod: the loaded DLL was not the committed build (7 loops), the look prompt was over the size guard (4), a verdict stayed
malformed (1; design/RimMandrake/waste_scan_2026-12-14.md §4). Fixtures only: a temporary repository, stand-in deploy
operations and a stand-in judge runner. No model call and no game.

    python3 src/RimMandrake/rimflow/selftest_judge_loop_preflight.py [--only t_name,...]     exit 0 all pass, 1 a failure
"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "Utils")]
import selftest_report_cards as RCT  # noqa: E402  its fixtures (a repository, a valid refusal); sets a store of its own
import judge_beside as JB  # noqa: E402
import deploy_custom_mods as D  # noqa: E402

FAILS = []
MOD = RCT.MOD
CAP = 20_000


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)
    return cond


def put(folder, rel, text):
    path = os.path.join(folder, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


# ------------------------------------------------------------------------------------------------ the loaded build
def t_a_deployed_file_that_is_not_the_judged_build_is_a_wrong_build():
    """deployed_commit raises WrongBuild (a Refused that a deploy and a reload cure) for a differing deployed file, and a
    loaded_build reading of WRONG_BUILD, NOT_LOADED or FOREIGN_COPY is a WrongBuild, but a wrong game or a wrong mod list
    stays the plain Refused that no reload cures."""
    root = tempfile.mkdtemp(prefix="jlp-")
    run = lambda *a: subprocess.run(["git", "-C", root] + list(a), check=True, capture_output=True)  # noqa: E731
    run("init", "-q")
    run("config", "user.email", "t@example.invalid")
    run("config", "user.name", "t")
    put(os.path.join(root, "src", "RimMandrake", "PreMod"), "Defs/A.xml", "<Defs/>")
    run("add", "-A")
    run("commit", "-q", "-m", "x")
    commit = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"]).decode().strip()
    dep = os.path.join(tempfile.mkdtemp(prefix="jlp-dep-"), "PreMod")
    put(dep, "Defs/A.xml", "<Defs>another build</Defs>")
    real = D.load_holds
    D.load_holds = lambda: []
    try:
        try:
            JB.deployed_commit(root, "PreMod", commit, dep, time.time() + 600)
            raised = None
        except JB.Refused as exc:
            raised = exc
        # Keep directory times and ctime before the simulated start so only file mtime can trip the guard.
        put(dep, "Defs/A.xml", "<Defs/>")
        path = os.path.join(dep, "Defs", "A.xml")
        started = int(time.time()) + 600
        refused_offsets = []
        for offset in (-1, 0, 1):
            os.utime(path, (started + offset, started + offset))
            try:
                JB.deployed_commit(root, "PreMod", commit, dep, started)
            except JB.WrongBuild:
                refused_offsets.append(offset)
        ok(refused_offsets == [0, 1], "identical deployed file refused at offsets from game start: %s" % refused_offsets)
    finally:
        D.load_holds = real
    kinds = {v: type(JB.build_refusal({"verdict": v, "why": ["x"]})) for v in
             ("WRONG_BUILD", "NOT_LOADED", "FOREIGN_COPY", "WRONG_GAME", "WRONG_LIST")}
    return ok(isinstance(raised, JB.WrongBuild) and isinstance(raised, JB.Refused)
              and all(kinds[v] is JB.WrongBuild for v in ("WRONG_BUILD", "NOT_LOADED", "FOREIGN_COPY"))
              and all(kinds[v] is JB.Refused for v in ("WRONG_GAME", "WRONG_LIST")),
              "a-deployed-file-that-is-not-the-judged-build-is-a-wrong-build: %s; %s" % (raised, kinds))


def t_a_wrong_build_is_deployed_and_reloaded_once_before_the_loop_goes_on():
    calls, reloads = [], []

    def read():
        calls.append(1)
        if len(calls) == 1:
            raise JB.WrongBuild("the loaded code is not in the committed file")
        return ("deployed-sha", "list-hash")
    got = JB.read_build_or_reload(read, lambda why: reloads.append(why), spent := [])
    # the correct case stays green: a build that is already the judged one reloads nothing
    reloads2 = []
    same = JB.read_build_or_reload(lambda: ("deployed-sha", "list-hash"), lambda why: reloads2.append(why), [])
    # a second look of the same loop meets a wrong build again: the loop's one reload is spent, so it goes up
    def wrong():
        raise JB.WrongBuild("a deployed file differs")
    again = None
    try:
        JB.read_build_or_reload(wrong, lambda why: reloads.append(why), spent)
    except JB.WrongBuild as exc:
        again = exc
    # a reload that does not cure the build goes up as a WrongBuild that names the reload; no second reload
    reloads3 = []
    try:
        JB.read_build_or_reload(wrong, lambda why: reloads3.append(why), [])
        cured = True
    except JB.WrongBuild as exc:
        cured = str(exc)
    # no reload given (no restage command): the refusal stands as before
    try:
        JB.read_build_or_reload(wrong, None, [])
        bare = None
    except JB.WrongBuild as exc:
        bare = exc
    # a refusal that no reload cures is never reloaded
    reloads4 = []

    def other():
        raise JB.Refused("the game runs another mod list")
    try:
        JB.read_build_or_reload(other, lambda why: reloads4.append(why), [])
    except JB.Refused:
        pass
    return ok(got == ("deployed-sha", "list-hash") and len(reloads) == 1 and len(calls) == 2
              and same == ("deployed-sha", "list-hash") and reloads2 == []
              and isinstance(again, JB.WrongBuild) and len(reloads) == 1
              and cured is not True and "after one deploy and reload" in cured and len(reloads3) == 1
              and isinstance(bare, JB.WrongBuild) and reloads4 == [],
              "a-wrong-build-is-deployed-and-reloaded-once-before-the-loop-goes-on: reloads %d, calls %d; a build that is "
              "the judged one reloads %d; the loop's second wrong build reloads again: %s; a reload that does not cure: %s"
              % (len(reloads), len(calls), len(reloads2), len(reloads) > 1, cured))


class _Ops:
    """Stand-in for maturation.py's deploy operations."""
    def __init__(self, state="drift", repair="ok"):
        self.state, self.repair, self.repaired = state, repair, []

    def deploy_paths(self, root, mod):
        return ["src/RimMandrake/%s" % mod]

    def deploy_state(self, root, mod, game="a"):
        return {"state": self.state, "why": "planted", "args": ["--mod", mod], "fix": "deploy"}

    def _game_ops(self):
        return "game-ops"

    def deploy_repair(self, root, mod, game, reading, gi, purpose, seat="BENCH", **_):
        self.repaired.append((game, reading, purpose))
        return self.repair, "planted %s" % self.repair


def _payload_repo():
    root = tempfile.mkdtemp(prefix="jlp-pay-")
    run = lambda *a: subprocess.run(["git", "-C", root] + list(a), check=True, capture_output=True)  # noqa: E731
    run("init", "-q")
    run("config", "user.email", "t@example.invalid")
    run("config", "user.name", "t")
    put(root, "src/RimMandrake/%s/Defs/A.xml" % MOD, "<Defs/>")
    run("add", "-A")
    run("commit", "-q", "-m", "x")
    return root, subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"]).decode().strip()


def t_the_reload_deploys_the_judged_payload_and_stages_the_scene_again():
    root, commit = _payload_repo()
    staged = os.path.join(root, "staged.flag")
    cmd = "%s -c \"open(%r,'w').write('x')\"" % (sys.executable, staged)

    ops = _Ops("drift")
    JB.reload_deployed_build(root, MOD, commit, "b", cmd, "planted", ops=ops)
    drift_ok = len(ops.repaired) == 1 and ops.repaired[0][1] is not None and os.path.isfile(staged)
    ops = _Ops("current")           # the copy is current and only the game must reload: a restart, no deploy plan
    JB.reload_deployed_build(root, MOD, commit, "b", cmd, "planted", ops=ops)
    current_ok = len(ops.repaired) == 1 and ops.repaired[0][1] is None
    # the clone's payload is another build than the judged commit: nothing is deployed
    put(root, "src/RimMandrake/%s/Defs/A.xml" % MOD, "<Defs>edited</Defs>")
    ops = _Ops("drift")
    try:
        JB.reload_deployed_build(root, MOD, commit, "b", cmd, "planted", ops=ops)
        other = None
    except JB.Refused as exc:
        other = exc
    other_ok = isinstance(other, JB.Refused) and ops.repaired == []
    subprocess.run(["git", "-C", root, "checkout", "--", "."], check=True)

    def fails(**kw):
        try:
            JB.reload_deployed_build(root, MOD, commit, "b", kw.get("cmd", cmd), "planted", ops=kw["ops"])
        except (JB.CouldNotLook, JB.RouteWait) as exc:
            return type(exc)
        return None
    waits = fails(ops=_Ops("drift", "wait")) is JB.RouteWait
    failed = fails(ops=_Ops("drift", "fail")) is JB.CouldNotLook
    unread = fails(ops=_Ops("could_not_look")) is JB.CouldNotLook
    bad_stage = fails(ops=_Ops("drift"), cmd="%s -c 'raise SystemExit(3)'" % sys.executable) is JB.CouldNotLook
    return ok(drift_ok and current_ok and other_ok and waits and failed and unread and bad_stage,
              "the-reload-deploys-the-judged-payload-and-stages-the-scene-again: drift %s, current %s, other payload %s, "
              "hold %s, deploy fail %s, plan unread %s, staging fail %s" % (
                  drift_ok, current_ok, other_ok, waits, failed, unread, bad_stage))


# ------------------------------------------------------------------------------------------------ the prompt size
def _packet(state_chars=0, bars_chars=0, files=3):
    pk = {"look_id": "LOOK-1", "mod": MOD, "kind": "live_game", "commit": "a" * 40, "role_file": "judge.md",
          "scope": ["B1"], "bars": {"B1": "B1: works cleanly" + "x" * bars_chars},
          "criterion_hashes": {"B1": "h" * 64}, "room": "r", "files": ["f%d.txt" % i for i in range(files)],
          "evidence": {"loaded_build": "sha256:1", "tick_start": 5, "scene_fp_start": "fp",
                       "captures": [{"name": "c1", "path": "evidence/c1.png", "build": "sha256:1", "tick": 5}],
                       "state_reads": [{"name": "map", "data": {"things": ["t"] * 40}, "build": "sha256:1", "tick": 5},
                                       {"name": "things", "data": {"rows": "r" * state_chars}, "build": "sha256:1", "tick": 5}]},
          "eye_checks": {}}
    return pk


def t_a_prompt_over_the_size_guard_is_cut_by_reference_and_the_judge_starts():
    room = tempfile.mkdtemp(prefix="jlp-room-")
    big = _packet(state_chars=3 * CAP)
    kept = json.dumps(big["bars"]), json.dumps(big["scope"]), json.dumps(big["criterion_hashes"]), big["commit"]
    caller_evidence = big["evidence"]
    caller_rows = json.dumps(caller_evidence["state_reads"][1])
    try:
        JB.bound_packet(json.loads(json.dumps(big)), max_chars=CAP, mod=MOD)
        red = None
    except JB.CouldNotLook as exc:
        red = exc          # the planted fault: with no room to cut into, the packet is refused as it was before
    cut = JB.bound_packet(big, max_chars=CAP, mod=MOD, room=room)
    size = len(json.dumps(cut))
    moved = cut.get("cut_by_reference") or []
    stub = cut["evidence"]["state_reads"][1]["data"]
    whole = json.load(open(os.path.join(room, stub["by_reference"]), encoding="utf-8")) if stub.get("by_reference") else None
    claims_kept = (json.dumps(cut["bars"]), json.dumps(cut["scope"]), json.dumps(cut["criterion_hashes"]),
                   cut["commit"]) == kept
    # tier order: evidence first (repair_readings and state_reads, largest first), then checks' context (eye_checks, round_checks)
    room2 = tempfile.mkdtemp(prefix="jlp-room-")
    tiered = _packet(state_chars=3000)
    tiered["evidence"]["repair_readings"] = {"rows": "p" * 5000}
    tiered["eye_checks"] = {"c1": "e" * 7000}
    tiered["round_checks"] = {"c2": "d" * 4000}
    cut_tiered = JB.bound_packet(tiered, max_chars=2500, mod=MOD, room=room2)
    order = [m["field"] for m in (cut_tiered.get("cut_by_reference") or [])]
    order_ok = (len(json.dumps(cut_tiered)) <= 2500
                and order == ["evidence.repair_readings", "evidence.state_reads[1].things", "eye_checks", "round_checks"])
    return ok(red is not None and size <= CAP and len(moved) == 1 and moved[0]["field"].startswith("evidence.state_reads")
              and whole == {"rows": "r" * 3 * CAP} and claims_kept and CUT_NOTE_IN(cut)
              and json.dumps(caller_evidence["state_reads"][1]) == caller_rows
              and cut["evidence"]["state_reads"][0]["data"] == {"things": ["t"] * 40}
              and cut["evidence"]["captures"] == big["evidence"]["captures"] and order_ok,
              "a-prompt-over-the-size-guard-is-cut-by-reference-and-the-judge-starts: refused with no room (%s); with a room "
              "%d of %d characters, %d field moved whole to its file, tier order %s (%s), bars and scope kept, the caller's "
              "evidence unchanged" % (red, size, CAP, len(moved), order_ok, order))


def CUT_NOTE_IN(packet):
    return packet.get("cut_note") == JB.CUT_NOTE


def t_the_cut_never_takes_the_bar_or_the_claim():
    room = tempfile.mkdtemp(prefix="jlp-room-")
    packet = _packet(bars_chars=2 * CAP)
    try:
        JB.bound_packet(packet, max_chars=CAP, mod=MOD, room=room)
        got = None
    except JB.CouldNotLook as exc:
        got = exc
    bars_whole = len(json.dumps(packet["bars"])) > 2 * CAP and "by_reference" not in json.dumps(packet["bars"])
    small = _packet()
    before = json.dumps(small)
    out = JB.bound_packet(small, max_chars=CAP, mod=MOD, room=room)
    return ok(got is not None and bars_whole and json.dumps(out) == before and os.listdir(room) == [],
              "the-cut-never-takes-the-bar-or-the-claim: a bar longer than the guard still refuses (%s) with its words whole; "
              "a packet under the guard is unchanged and writes no file" % got)


def t_the_prompt_is_measured_with_its_instructions_before_a_judge_starts():
    room = tempfile.mkdtemp(prefix="jlp-room-")
    packet = _packet(state_chars=CAP // 2)
    padding = "i" * (CAP // 2)

    def render():
        return padding + "\nJudge packet\n" + json.dumps(packet)
    over = len(render()) > CAP
    prompt = JB.fit_prompt(packet, render, room, mod=MOD, cap=CAP)
    fits = len(prompt) <= CAP and "cut_by_reference" in packet
    packet2 = _packet(state_chars=100)
    packet2["files"] = ["f%d.txt" % i for i in range(200)]
    same = JB.fit_prompt(packet2, lambda: json.dumps(packet2), room, mod=MOD, cap=10 * CAP)
    unchanged = same == json.dumps(packet2) and "cut_by_reference" not in packet2 and len(packet2["files"]) == 200
    packet3 = _packet(state_chars=2000)
    packet3["files"] = ["src/RimMandrake/TestMod/f%04d.txt" % i for i in range(600)]
    over_files = len(json.dumps(packet3)) > CAP
    folded = JB.fit_prompt(packet3, lambda: json.dumps(packet3), room, mod=MOD, cap=CAP)
    folded_first = (over_files and len(folded) <= CAP and len(packet3["files"]) < 600
                    and "cut_by_reference" not in packet3)
    try:
        JB.fit_prompt(_packet(), lambda: "p" * (CAP + 1), room, mod=MOD, cap=CAP)
        last = None
    except JB.CouldNotLook as exc:
        last = exc
    return ok(over and fits and unchanged and folded_first and last is not None and "over the size guard" in str(last),
              "the-prompt-is-measured-with-its-instructions-before-a-judge-starts: over %s, now %d of %d; a prompt under the "
              "guard is untouched (%s); files folded before cut (%s); a prompt with nothing left to cut still refuses (%s)"
              % (over, len(prompt), CAP, unchanged, folded_first, last))


# ------------------------------------------------------------------------------------------------ the malformed verdict
def t_a_malformed_verdict_is_asked_for_again_once_from_the_same_judge_context():
    argv = ["claude", "-p", "--model", "m", "--resume", "prepared", "--fork-session", "--tools", "Read"]
    again = JB.reask_argv(argv, "judge-1")
    first = JB.reask_or_same(argv, "FULL PACKET", None, "judge-1")
    second = JB.reask_or_same(argv, "FULL PACKET", ["clause: missing would_pass"], "judge-1")
    routed = JB.reask_or_same(argv, "FULL PACKET", ["e"], "judge-1", provider="codex")
    far = JB.reask_or_same(argv, "FULL PACKET", ["e"], "judge-1", remote="Archmagi")
    unknown = JB.reask_or_same(argv, "FULL PACKET", ["e"], None)
    return ok(again[-2:] == ["--resume", "judge-1"] and "--fork-session" not in again and again.count("--resume") == 1
              and "prepared" not in again and first == (argv, "FULL PACKET")
              and second[0] == again and "FULL PACKET" not in second[1] and "would_pass" in second[1]
              and routed == (argv, "FULL PACKET") and far == (argv, "FULL PACKET") and unknown == (argv, "FULL PACKET"),
              "a-malformed-verdict-is-asked-for-again-once-from-the-same-judge-context: the re-ask resumes session judge-1 "
              "with the fault named and no second packet (%s); a first call, a routed provider, a judge on another machine "
              "and an unknown session go on as given" % (second[0][-3:],))


def _asked(answers):
    """-> (the result of a look run on a stand-in judge that gives `answers` in turn, the retry_errors it was asked with)."""
    root, sha, tt = RCT._make_mod_repo()
    crit = {"B1": "B1: works cleanly"}
    asks = []

    def runner(packet, launch, attempt, retry_errors):
        asks.append(retry_errors)
        verdict = answers[min(len(asks), len(answers)) - 1](sha)
        return {"verdict_obj": verdict, "usage": {"input_tokens": 100, "output_tokens": 10}}
    try:
        out = JB.run_look(root, {"mod": MOD, "kind": "code_fix", "sha": sha}, tempfile.mkdtemp(dir=RCT._TMP), ["B1"],
                          "roles/code_review.md", crit, runner, test_table=tt,
                          given_builder=lambda pkt: {"sha": sha, "criteria": crit,
                                                     "inputs": {"src/RimMandrake/TestMod/Kernel.cs": None}, "root": pkt["room"]})
    except JB.Refused as exc:
        out = exc
    return out, asks


def _malformed(sha):
    v = RCT._valid_refusal(sha)
    v["refusals"][0].pop("would_pass")
    return v


def t_a_second_malformed_verdict_is_a_harness_fault_that_spends_no_trial():
    out, asks = _asked([_malformed, _malformed])
    two = isinstance(out, JB.HarnessFault) and isinstance(out, JB.Refused) and len(asks) == 2 and asks[0] is None \
        and any("would_pass" in e for e in asks[1])
    # the correct case stays green: a first malformed verdict that the one re-ask repairs is a verdict
    fixed, asks2 = _asked([_malformed, RCT._valid_refusal])
    repaired = isinstance(fixed, dict) and fixed.get("verdict") == "REFUSE" and len(asks2) == 2
    # the loop's end: the fault is written as cause `wait` (spends no trial) with the harness fault named
    root = tempfile.mkdtemp(dir=RCT._TMP)
    saved = JB.prepare

    def faulty(*a, **k):
        raise JB.HarnessFault("malformed judge verdict after re-ask: planted")
    JB.prepare = faulty
    try:
        end = JB.run_card_remediation(root, MOD, "blind_round", "a" * 40, "opus", None, None)
    finally:
        JB.prepare = saved
    rec = [json.loads(line) for line in open(os.path.join(root, "design", "concepts", MOD, JB.SEALED_REL)) if line.strip()]
    recorded = [r.get("cause") for r in rec] == ["wait"] and rec[0].get("harness_fault") == "malformed_verdict" \
        and "harness fault" in rec[0].get("why", "") and end.get("verdict") == "STOPPED"
    import maturation_dispatch as MD
    retried = MD.look_retriable({}, {}, rec[0], MOD) is True        # a wait is tried again, and no try is spent
    return ok(two and repaired and recorded and retried,
              "a-second-malformed-verdict-is-a-harness-fault-that-spends-no-trial: two answers %s (%d asks), one repaired %s, "
              "the loop's end %s, tried again %s" % (two, len(asks), repaired, [r.get("cause") for r in rec], retried))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    import selftest_maturation as SM
    SM.stub_built()
    tests = [t_a_deployed_file_that_is_not_the_judged_build_is_a_wrong_build,
         t_a_wrong_build_is_deployed_and_reloaded_once_before_the_loop_goes_on,
         t_the_reload_deploys_the_judged_payload_and_stages_the_scene_again,
         t_a_prompt_over_the_size_guard_is_cut_by_reference_and_the_judge_starts,
         t_the_cut_never_takes_the_bar_or_the_claim,
         t_the_prompt_is_measured_with_its_instructions_before_a_judge_starts,
         t_a_malformed_verdict_is_asked_for_again_once_from_the_same_judge_context,
         t_a_second_malformed_verdict_is_a_harness_fault_that_spends_no_trial]
    for test in tests:
        if only is None or test.__name__ in only:
            test()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
