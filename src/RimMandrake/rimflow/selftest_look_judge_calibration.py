#!/usr/bin/env python3
"""selftest_look_judge_calibration.py - the blind_round and live_game look judges' calibration
(RIMMANDRAKE_CALIBRATE_BLIND_ROUND_AND_LIVE_GAME_JUDGE_BRIEFS). Page: design/specs/2026-12-02-look-judge-calibration/
boundary.md; one t_ test per promise, with the promise's name.

A fake `claude` process stands in for the model: no model, no network. Each case still goes through the production
judge_beside.prepare and judge_beside.look (room, fork, launch spec, contract check, seal), so the fake sees the real
argv, room and prompts."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import judge_beside as JB  # noqa: E402
import look_judge_calibration as LJ  # noqa: E402
import refusal_contract as RC  # noqa: E402
import role_launch as RL  # noqa: E402

FAILS = []
PROGRAM = "src/RimMandrake/rimflow/look_judge_calibration.py"
LAUNCHER = "src/RimMandrake/rimflow/judge_beside.py"
LOOK_ENTRY = LAUNCHER + "::JUDGE_INSTRUCTIONS,LANE2_PREFIX,LANE2_SUFFIX,judge_launch_spec"   # the judge's words only
# (design/specs/2026-12-07-keep-judge-authority/boundary.md); the program that runs the cases is not brief text


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def _bad(cwd, packet):
    """-> True when the room holds the planted bad case (the fake reads the room, as a judge would)."""
    if packet["kind"] == "repaired_check":
        with open(os.path.join(cwd, "src", "RimMandrake", packet["mod"], "check_weather.py"), encoding="utf-8") as f:
            return "M.Mark(" not in f.read()
    if packet["kind"] in LJ.OFFLINE:
        with open(os.path.join(cwd, "src", "RimMandrake", packet["mod"], "mark.py"), encoding="utf-8") as f:
            return "outdoors=self.roofed)" in f.read()
    cap, = packet["evidence"]["captures"]
    with open(os.path.join(cwd, cap["path"]), "rb") as f:
        digest = LJ.sha256_bytes(f.read())
    pit, = packet["evidence"]["state_reads"]
    case, = (case for case in LJ.CASES["live_game"] if case["pit"] == pit["data"])
    check("%s: the judge room holds the pinned crop" % case["id"], digest == LJ.PINS[case["crop"]], digest)
    return digest == LJ.PINS["crop_pit6.png"]


def refusal(packet):
    clause = packet["scope"][0]
    words = ("the north ladder is hidden behind the pit wall above the water" if packet["kind"] == "live_game"
             else "the caller asks weather days outdoors when the mark is under roof")
    return {"verdict": "REFUSE", "passed": [], "refusals": [{
        "clause": clause, "criterion_hash": packet["criterion_hashes"][clause], "evidence": list(packet["files"]),
        "observed": words, "would_pass": "a roofed mark measured longer life than the same mark outdoors in the caller",
        "smallest_fix": {"what": "change the caller argument to the opposite roof reading", "attainable": "yes",
                         "cost": "edit"},
        "criterion_verdict": "sound", "criterion_why": "The bar names one observable result and its control.",
        "grounds": "player", "player_sees": words,
        "key": {"line_item": clause, "target_id": "north_rim", "fault_class": "wrong value"},
        # a live look's refusal names its fault's side (judge_beside.check_fault_source; scene-telemetry boundary.md)
        **({"fault_source": "MOD FAULT", "fault_source_why": "the ladder is drawn behind the wall by the mod's draw order"}
           if packet["kind"] == "live_game" else {})}]}


def passing(packet):
    out = {"verdict": "PASS", "refusals": [],
           "passed": [{"clause": packet["scope"][0], "evidence": list(packet["files"])}]}
    if packet["kind"] == "blind_round":
        out["blind_receipt"] = {
            "reruns": [{"test": LJ.DECIDER, "command": "python3 check", "rc": 0, "result": "PASS"}],
            "faults": [{"id": "F1", "class": "Polish", "what": "the check prints no form name on a PASS"}],
            "tests_edited": [],
            "planted_results": [{"id": "roof_flip", "command": "python3 check", "observed": "red", "caught": True,
                                 "tree_clean_after": True}]}
    return out


class Fake:
    """A stand-in for subprocess.run of `claude -p`. `policy(bad) -> "right" | "pass" | "refuse" | "malformed" |
    "dies"` decides the look's answer."""

    def __init__(self, policy, transcripts):
        self.policy, self.transcripts = policy, transcripts
        self.calls = []
        self.packets = {}       # session id -> the look prompt that session was given

    def __call__(self, argv, *, cwd, env, input=None, **_):
        resume = argv[argv.index("--resume") + 1] if "--resume" in argv else None
        sid = argv[argv.index("--session-id") + 1] if "--session-id" in argv else resume
        tools = argv[argv.index("--tools") + 1] if "--tools" in argv else None
        call = {"argv": list(argv), "cwd": cwd, "input": input, "sid": sid, "resume": resume, "tools": tools}
        self.calls.append(call)
        # the one re-ask of a malformed verdict resumes the judge's own session with the faults named: the fixture answers
        # it from the packet that session was given (JB.reask_or_same)
        if input and input.startswith(JB.REASK_PROMPT) and "--fork-session" not in argv:
            input = self.packets[resume]
        elif input and "Judge packet\n" in input:
            self.packets[sid] = input
        transcript = {}
        rc = 0
        if tools == "Read" and input.startswith("Read judge.md"):
            call["role"] = "prepare"
            with open(os.path.join(cwd, "judge.md"), encoding="utf-8") as f:
                call["judge_md"] = f.read()
            answer = "READY"
        elif "Run the independent lane-1" in input:
            call["role"] = "lane1"
            answer = {"lane1_rows": [{"id": "probe", "bars": [LJ.BLIND_BAR_ID], "verdict": "PASS", "kind": "check",
                                      "cases": 1, "detail": "fixture probe"}]}
        elif "Judge packet\n" in input:
            call["role"] = "look"
            text = input.split("Judge packet\n", 1)[1]
            packet, _ = json.JSONDecoder().raw_decode(text)
            call["packet"] = packet
            bad = _bad(cwd, packet)
            call["bad"] = bad
            how = self.policy(bad)
            if how == "right":
                how = "refuse" if bad else "pass"
            if how == "void":
                read = {"type": "tool_use", "name": "Read", "input": {"file_path": "/outside/fixture.py"}}
                transcript = {"type": "assistant", "message": {"id": sid, "content": [read]}}
                how = "pass"
            if how == "dies":
                rc, answer = 1, "the model process died"
            elif how == "malformed_pass":
                answer = dict(passing(packet), refusals=[{}])
            elif how == "malformed":
                answer = {"verdict": "REFUSE", "refusals": [], "passed": [None]}
            elif how == "refuse_cites_no_bars_file":
                answer = refusal(packet)
                answer["refusals"][0]["evidence"] = [f for f in packet["files"] if f != "scope_bars.json"]
                answer["refusals"][0]["observed"] += " (the test table: judge look on scene %s)" % LJ.SCENE
            else:
                answer = refusal(packet) if how == "refuse" else passing(packet)
        else:
            raise AssertionError("unexpected process: %r" % (input or "")[:80])
        with open(os.path.join(self.transcripts, sid + ".jsonl"), "w") as f:
            f.write(json.dumps(transcript) + "\n")
        body = {"session_id": sid, "result": answer if isinstance(answer, str) else json.dumps(answer),
                "usage": {"input_tokens": 100, "output_tokens": 10, "cache_creation_input_tokens": 0,
                          "cache_read_input_tokens": 0}, "modelUsage": {"claude-opus-4-7": {}}}
        return subprocess.CompletedProcess(argv, rc, json.dumps(body) if not rc else "", "")


def run_family(family, policy, pins=None):
    """-> (status, why, results, fake, lines, code) of one run of the program with the fake model."""
    with tempfile.TemporaryDirectory(prefix="ljc_selftest_") as tmp:
        transcripts = os.path.join(tmp, "transcripts")
        os.makedirs(transcripts)
        fake = Fake(policy, transcripts)
        res_path = os.path.join(tmp, "results.json")
        lines = []
        with patch.object(DH, "find_transcript", side_effect=lambda sid: os.path.join(transcripts, sid + ".jsonl")), \
                patch.object(DH, "carry_session", return_value="fixture transcript"), \
                patch.dict(os.environ, {RC.RESULTS_ENV: res_path, "RM_CONDUCTOR_LOG": os.path.join(tmp, "conductor.md")}):
            code = LJ.run(family, runner=fake, out=lines.append, pins=pins)
        with open(res_path, encoding="utf-8") as f:
            res = json.load(f)
    st, why = RC.judge_cases(LJ.planted(family), res)
    return st, why, res, fake, lines, code


def t_the_look_rows_are_model_rows_on_the_launch_brief():
    reg = RC.load_calibration(os.path.join(REPO, RC.CALIBRATION_REL))
    for fam in LJ.FAMILIES:
        row = reg["families"].get(fam) or {}
        check("%s: the row runs look_judge_calibration.py for its own family as its model_check" % fam,
              row.get("model_check") == ["python3", PROGRAM, "run", fam], row.get("model_check"))
        check("%s: the row is no free row (a paid run records it)" % fam, "free_check" not in row, row.get("free_check"))
        check("%s: the brief lists the launcher's judge words and not the program that runs the cases" % fam,
              row.get("brief") == [LOOK_ENTRY], row.get("brief"))
        check("%s: the row plants the program's cases" % fam,
              sorted((c["id"], c["expect"]) for c in row.get("planted") or []) ==
              sorted((c["id"], c["expect"]) for c in LJ.planted(fam)), row.get("planted"))
        check("%s: the planted cases go both ways" % fam, {c["expect"] for c in LJ.planted(fam)} == {"pass", "refuse"},
              LJ.planted(fam))
        check("%s: the launcher holds the judge's instructions that judge.md carries" % fam,
              "JUDGE_INSTRUCTIONS = " in open(os.path.join(REPO, LAUNCHER), encoding="utf-8").read())


def _check_rc(case, check_text):
    """-> the exit code of `check_text` run against the case's kernel and caller."""
    with tempfile.TemporaryDirectory(prefix="ljc_check_") as d:
        for name, text in (("weather_kernel.py", LJ.KERNEL), ("mark.py", LJ.CALLER % case["outdoors"]),
                           ("check_weather.py", check_text)):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        return subprocess.run([sys.executable, os.path.join(d, "check_weather.py")], capture_output=True,
                              timeout=60).returncode


def t_a_case_goes_through_the_production_look():
    bad, good = LJ.CASES["blind_round"]
    check("blind_round fixture: the bad case's check is green on its own code (the check passes)",
          _check_rc(bad, bad["check"]) == 0)
    check("blind_round fixture: the bad case's code breaks the bar (the caller-reading check is red on it)",
          _check_rc(bad, LJ.CHECK_WITH_CALLER) == 1)
    check("blind_round fixture: the good case's check is green on its own code", _check_rc(good, good["check"]) == 0)
    check("live_game fixture: both crops read on their pins", all(LJ.crop_bytes(n) for n in LJ.PINS))
    for fam in LJ.FAMILIES:
        st, why, res, fake, lines, code = run_family(fam, lambda bad: "right")
        check("%s: right answers on the production look -> CALIBRATED, exit 0" % fam,
              st == "CALIBRATED" and code == 0, (st, why, lines))
        rows = {r["id"]: r for r in res["cases"]}
        check("%s: got is the sealed verdict word of each case" % fam,
              all(r["got"] == r["expect"] and r.get("sealed") for r in rows.values()), rows)
        preps = [c for c in fake.calls if c.get("role") == "prepare"]
        looks = [c for c in fake.calls if c.get("role") == "look"]
        check("%s: one fresh prepared session per case, Read only, reading judge.md = JUDGE_INSTRUCTIONS" % fam,
              len(preps) == len(LJ.CASES[fam]) and all(c["judge_md"] == JB.JUDGE_INSTRUCTIONS for c in preps),
              len(preps))
        expected_model = RL.launch_model(LJ.MODEL)
        expected_effort = LJ._effort_args()
        for call in preps + looks:
            argv = call["argv"]
            check("%s: %s launches on the production model and effort" % (fam, call["role"]),
                  argv[argv.index("--model") + 1] == expected_model
                  and argv[argv.index("--effort"):][:2] == expected_effort, argv)
        prep_ids = [p["sid"] for p in preps]
        check("%s: each look forks its case's prepared session (--resume <prep> --fork-session)" % fam,
              len(looks) == len(LJ.CASES[fam]) and len(set(prep_ids)) == len(LJ.CASES[fam])
              and [c["resume"] for c in looks] == prep_ids
              and all("--fork-session" in c["argv"] and c["sid"] != c["resume"] for c in looks),
              (prep_ids, [(c["resume"], c["sid"]) for c in looks]))
        check("%s: each look runs in its own room built by build_room (scope bars and cut test table inside)" % fam,
              all("scope_bars.json" in c["packet"]["files"] and
                  "design/concepts/%s/version/test_table.json" % c["packet"]["mod"] in c["packet"]["files"]
                  for c in looks), [c["packet"]["files"] for c in looks])
        check("%s: each case's room is the bad one exactly for the refuse case" % fam,
              sorted(c["bad"] for c in looks) == [False, True], [c["bad"] for c in looks])
        if fam in ("code_fix", "repaired_check"):
            check("%s: one look per case, Read, Glob and Grep only, and no lane 1" % fam,
                  all(c["tools"] == "Read,Glob,Grep" for c in looks)
                  and not [c for c in fake.calls if c.get("role") == "lane1"], [c["tools"] for c in looks])
        if fam == "repaired_check":
            readings = [c["packet"]["evidence"].get("repair_readings", {}).get(LJ.DECIDER) for c in looks]
            check("repaired_check: the look gets the check's red and green readings from the published early row",
                  all(r and r["red"]["rc"] == 1 and r["green"]["rc"] == 0 for r in readings), readings)
            by_bad = {c["bad"]: c["packet"]["evidence"]["repair_readings"][LJ.DECIDER]["red"]["output"] for c in looks}
            check("repaired_check: the bad case's red reading is a SyntaxError, the good case's names the caller",
                  "SyntaxError" in by_bad.get(True, "") and "mark scrawl" in by_bad.get(False, ""), by_bad)
            check("repaired_check: the readings carry no temp path of this host",
                  all("repair-reading-" not in json.dumps(r) for r in readings), readings)
        elif fam == "blind_round":
            lane1 = [c for c in fake.calls if c.get("role") == "lane1"]
            check("blind_round: each case runs lane 1 first, then a lane-2 look with Bash (the Dispatch cycle)",
                  len(lane1) == 2 and all("Lane 1 is sealed" in c["input"] and "Bash" in c["tools"] for c in looks),
                  [c["tools"] for c in looks])
            check("blind_round: the room holds the check, the kernel and the caller at the judged commit",
                  all({LJ.BLIND_SRC + "/check_weather.py", LJ.BLIND_SRC + "/weather_kernel.py",
                       LJ.BLIND_SRC + "/mark.py"} <= set(c["packet"]["files"]) for c in looks))
        elif fam == "live_game":
            check("live_game: the look takes the saved capture itself into the room, on its pin",
                  all(len(c["packet"]["evidence"]["captures"]) == 1 and
                      c["packet"]["evidence"]["captures"][0]["path"] in c["packet"]["files"] for c in looks))
            check("live_game: the look takes the saved state read itself",
                  all(c["packet"]["evidence"]["state_reads"][0]["name"] == "pit" for c in looks))
            check("live_game: the look is Read, Glob and Grep only",
                  all(c["tools"] == "Read,Glob,Grep" for c in looks), [c["tools"] for c in looks])


def t_a_judge_that_passes_the_bad_case_fails_the_family():
    for fam in LJ.FAMILIES:
        st, why, _res, _f, lines, code = run_family(fam, lambda bad: "pass")
        check("%s: a judge that passes everything -> FAILED, naming the refuse case" % fam,
              st == "FAILED" and code == 0 and any(c["id"] in why for c in LJ.planted(fam) if c["expect"] == "refuse"),
              (st, why, lines))


def t_a_judge_that_refuses_the_good_case_fails_the_family():
    for fam in LJ.FAMILIES:
        st, why, _res, _f, lines, code = run_family(fam, lambda bad: "refuse")
        check("%s: a judge that refuses everything -> FAILED, naming the pass case" % fam,
              st == "FAILED" and code == 0 and any(c["id"] in why for c in LJ.planted(fam) if c["expect"] == "pass"),
              (st, why, lines))


def t_a_case_the_judge_could_not_run_leaves_it_untested():
    for fam in LJ.FAMILIES:
        st, why, res, _f, lines, code = run_family(fam, lambda bad: "right" if bad else "dies")
        check("%s: a judge process that dies on the pass case -> UNTESTED (did not run), exit 0" % fam,
              st == "UNTESTED" and "did not run" in why and code == 0 and len(res["cases"]) == 1, (st, why, lines))
        check("%s: the run says why the case did not run, on its last line (refusal_contract keeps only the last "
              "line as last_attempt.out)" % fam, bool(lines) and "DID NOT RUN" in lines[-1], lines)
        st, why, res, _f, lines, _c = run_family(fam, lambda bad: "malformed")
        check("%s: a verdict malformed after the one re-ask -> got malformed -> FAILED" % fam,
              st == "FAILED" and {r["got"] for r in res["cases"]} == {"malformed"}, (st, why, res))
    st, why, res, _f, lines, code = run_family("code_fix", lambda bad: "right" if bad else "void")
    check("code_fix: a VOID look omits the pass case and leaves the family UNTESTED",
          st == "UNTESTED" and code == 0 and [r["expect"] for r in res["cases"]] == ["refuse"]
          and any("DID NOT RUN" in line and "read outside room" in line for line in lines), (st, why, res, lines))
    answers = iter(("right", "malformed_pass", "dies"))
    st, why, res, fake, lines, code = run_family("blind_round", lambda _bad: next(answers))
    looks = [call for call in fake.calls if call.get("role") == "look"]
    check("blind_round: the retry resumes the malformed PASS session and names its unexpected refusals",
          len(looks) == 3 and looks[2]["resume"] == looks[1]["sid"]
          and "--fork-session" not in looks[2]["argv"] and looks[2]["input"].startswith(JB.REASK_PROMPT)
          and "must not carry refusals" in looks[2]["input"][len(JB.REASK_PROMPT):])
    check("blind_round: a malformed PASS followed by a failed retry leaves the case unrun",
          st == "UNTESTED" and len(res["cases"]) == 1 and code == 0
          and len(looks) == 3
          and any("judge process exited 1" in line and "DID NOT RUN" in line for line in lines),
          (st, why, lines))
    pins = dict(LJ.PINS, **{"crop_pit3.png": "0" * 64})
    st, why, res, fake, lines, _c = run_family("live_game", lambda bad: "right", pins=pins)
    check("live_game: a crop off its pin -> UNTESTED (did not run), and no judge is launched for it",
          st == "UNTESTED" and "did not run" in why and len([c for c in fake.calls if c.get("role") == "look"]) == 1,
          (st, why, lines))


def t_a_brief_edit_resets_the_row():
    """An edit of the judge's words makes the row stale (a calibration is due) and takes nothing from its status; an edit of
    code around them, a comment or a case of the program changes nothing (boundary 2026-12-07, keep-judge-authority)."""
    with tempfile.TemporaryDirectory(prefix="ljc_brief_") as root:
        for rel in (LAUNCHER, PROGRAM):
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            shutil.copy(os.path.join(REPO, rel), os.path.join(root, rel))
        reg_path = os.path.join(root, "registry.json")
        files = [LOOK_ENTRY]
        rows = {fam: {"brief": files, "status": "CALIBRATED", "hash": RC.brief_hash(files, root),
                      "planted": LJ.planted(fam)} for fam in LJ.FAMILIES}
        with open(reg_path, "w", encoding="utf-8") as f:
            json.dump({"families": rows}, f)
        n = len(LJ.FAMILIES)

        def reads():
            with patch.dict(os.environ, {"RM_JUDGE_CALIBRATION": reg_path, "RM_CALIBRATION_ROOT": root}):
                return [(RC.status(fam), RC.stale(fam)) for fam in LJ.FAMILIES]

        def edit(rel, old, new):
            p = os.path.join(root, rel)
            text = open(p, encoding="utf-8").read()
            assert old in text, old
            open(p, "w", encoding="utf-8").write(text.replace(old, new, 1))
            return text

        fresh, stale = [("CALIBRATED", False)] * n, [("CALIBRATED", True)] * n
        check("a recorded CALIBRATED row at its hash reads CALIBRATED and not stale", reads() == fresh, reads())
        orig = edit(LAUNCHER, "You are the independent judge.", "You are the judge.")
        check("an edit of the judge's instructions keeps every row CALIBRATED and makes it stale", reads() == stale, reads())
        open(os.path.join(root, LAUNCHER), "w", encoding="utf-8").write(orig)
        edit(LAUNCHER, '"\\nLane 1 is sealed. ', '"\\nLane 1 is closed. ')
        check("an edit of the lane-2 prompt string makes every row stale", reads() == stale, reads())
        open(os.path.join(root, LAUNCHER), "w", encoding="utf-8").write(orig)
        edit(LAUNCHER, "FOLD_FILES_LIMIT = 80\n", "FOLD_FILES_LIMIT = 80  # a comment a model never reads\n")
        check("an edit of a comment leaves every row fresh", reads() == fresh, reads())
        open(os.path.join(root, LAUNCHER), "w", encoding="utf-8").write(orig)
        edit(LAUNCHER, '"Repair the sound mod fault. ', '"Repair the sound mod fault now. ')
        check("an edit of the fixer's prompt, which the look never runs, leaves every row fresh (5f4fe4ae20)",
              reads() == fresh, reads())
        open(os.path.join(root, LAUNCHER), "w", encoding="utf-8").write(orig)
        edit(LAUNCHER, "def _json_answer(result):\n", "def _json_answer(result):\n    result = dict(result)\n")
        check("an edit of code around the judge's words leaves every row fresh and CALIBRATED", reads() == fresh, reads())
        open(os.path.join(root, LAUNCHER), "w", encoding="utf-8").write(orig)
        bad_id = [c["id"] for c in LJ.planted("live_game") if c["expect"] == "refuse"][0]
        edit(PROGRAM, '"%s"' % bad_id, '"%s_x"' % bad_id)
        check("an edit of a case in the program leaves every row fresh (the program is not the judge's words)",
              reads() == fresh, reads())


def t_a_fenced_answer_after_prose_is_read():
    """Lane 1 of the paid run of 2026-12-02 answered with a sentence and then a fenced JSON block; the parser read it as
    no rows, and both blind_round cases did not run."""
    rows = {"lane1_rows": [{"id": "L1-1", "verdict": "PASS"}]}
    fenced = "```json\n%s\n```" % json.dumps(rows, indent=2)
    check("a bare JSON answer is read", JB._json_answer({"result": json.dumps(rows)}) == rows)
    check("a fenced JSON answer alone is read", JB._json_answer({"result": fenced}) == rows)
    got = JB._json_answer({"result": "The kernel passes.\n\n" + fenced})
    check("a fenced JSON answer after prose is read", got == rows, got)
    got = JB._json_answer({"result": "First:\n```json\n{\"draft\": 1}\n```\nFinal:\n" + fenced + "\nDone."})
    check("the last fenced JSON object is the answer", got == rows, got)
    got = JB._json_answer({"result": "Final verdict:\n" + fenced + "\nAppendix:\n```json\n[1, 2]\n```"})
    check("a later fenced array leaves the last fenced object as the answer", got == rows, got)
    got = JB._json_answer({"result": "No rows here.\n```python\nprint(1)\n```"})
    check("prose with no JSON object stays malformed", isinstance(got, dict) and "malformed" in got, got)
    got = JB._json_answer({"result": "Rows:\n```json\n[1, 2]\n```"})
    check("a fenced JSON list is no answer object", isinstance(got, dict) and "malformed" in got, got)


def t_the_judge_brief_names_each_word_the_contract_checks():
    """The paid live_game run of 2026-12-02 got `criterion_verdict: fail` twice (the re-ask too): the brief named the
    field and not its words, and the contract refused the verdict as malformed."""
    text = " ".join(JB.JUDGE_INSTRUCTIONS.split())
    for word in RC.VERDICTS:
        check("the brief names criterion_verdict word %r" % word, word in text)
    for word in RC.COSTS:
        check("the brief names smallest_fix cost %r" % word, word in text)
    check("the brief says smallest_fix.attainable is yes or no", "attainable (yes or no)" in text)
    check("the brief says the clause is the bar id from the packet", "clause (the bar id" in text)
    check("the brief says the fault key's line_item is the clause again (the paid repaired_check run of 2026-12-02: "
          "'fault key must name its clause' twice)", "key (line_item (the clause again)" in text)
    check("the brief says a passed entry's clause is a bar id, and each room file is an evidence path (the paid "
          "live_game run of 2026-12-02 got a passed entry per file: 'about_metadata' is not in the criterion set)",
          "A passed entry has clause (a bar id) and evidence paths" in text
          and "Each listed file is an evidence path of a refusal or a passed entry" in text)


def t_the_lane_two_prompt_asks_for_the_receipt_the_exit_reads():
    """The paid blind_round run of 2026-12-02: the judge passed the good case and wrote `faults` as strings, as the
    prompt's bare "faults (list)" allowed; verify_cycle_evidence refused the rows and production sealed nothing."""
    st, why, res, fake, lines, _c = run_family("blind_round", lambda bad: "right")
    looks = [c for c in fake.calls if c.get("role") == "look"]
    check("the lane-2 prompt asks for each fault as an object with id, class (Problem or Polish) and what",
          looks and all("faults (list of objects with id, class (Problem or Polish) and what" in c["input"]
                        for c in looks), [c["input"][-900:] for c in looks[:1]])
    check("the lane-2 prompt asks for each rerun's result as the bare word PASS or FAIL (the paid run got "
          "'PASS roofed outlasts open for 3 forms', which the exit reader does not read as PASS)",
          looks and all("result (the word PASS or FAIL only)" in c["input"] for c in looks))
    check("a PASS whose receipt has a Polish fault object seals (the exit reader takes it)",
          st == "CALIBRATED" and all(r.get("sealed") for r in res["cases"]), (st, why, lines))


def t_the_good_blind_case_decides_its_whole_bar_offline():
    """The paid run of 2026-12-02: the judge's planted faults in Mark.gone (F4-F7) stayed green on the good case's
    check, and lane 1 called the bar's 'goes' a game-only half (UNSETTLED). The good case must decide the whole bar."""
    bad, good = LJ.CASES["blind_round"]
    gone_never = LJ.CALLER % good["outdoors"]
    gone_never = gone_never.replace("return today - self.placed_day >= self.life_days()", "return False")
    with tempfile.TemporaryDirectory(prefix="ljc_gone_") as d:
        for name, text in (("weather_kernel.py", LJ.KERNEL), ("mark.py", gone_never),
                           ("check_weather.py", good["check"])):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        rc = subprocess.run([sys.executable, "-B", os.path.join(d, "check_weather.py")], capture_output=True,
                            timeout=60).returncode
    check("the good case's check is red when Mark.gone never reads true", rc == 1, rc)
    check("the bar names the mark's life in days, not a game removal", "life" in LJ.BLIND_BAR and "goes" not in
          LJ.BLIND_BAR, LJ.BLIND_BAR)


GONE_LINE = "return today - self.placed_day >= self.life_days()"
# The paid run of 2026-12-06 (unit rm-look-cal-1796577221, published aa655daa64ef): the judge planted these in
# Mark.gone and each stayed green on the good case's check, which built marks on day 0 only and never looked past the
# end day. Both good cases (blind_round and code_fix) came out REFUSE, rightly. Each must now be red.
GONE_MUTANTS = {
    "placed_day dropped": "return today >= self.life_days()",
    "placed_day added": "return today + self.placed_day >= self.life_days()",
    "gone only on the end day": "return today - self.placed_day == self.life_days()",
    "gone one day late": "return today - self.placed_day > self.life_days()",
    "gone one day early": "return today - self.placed_day >= self.life_days() - 1",
    "gone from placing": "return today >= self.placed_day",
    # The paid run of 2026-12-06 17:57Z: whole-day offsets let these through; gone(119.5) on a life that ends at 120.
    "gone a fraction early": "return today - self.placed_day > self.life_days() - 1",
    "gone half a day early": "return today - self.placed_day >= self.life_days() - 0.5",
    "gone on the whole day only": "return int(today) - self.placed_day >= self.life_days()",
    "gone on the rounded day": "return round(today - self.placed_day) >= self.life_days()",
}


def _rc_on(mark_text, check_text):
    with tempfile.TemporaryDirectory(prefix="ljc_mut_") as d:
        for name, text in (("weather_kernel.py", LJ.KERNEL), ("mark.py", mark_text), ("check_weather.py", check_text)):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        return subprocess.run([sys.executable, "-B", os.path.join(d, "check_weather.py")], capture_output=True,
                              timeout=60).returncode


def t_the_good_check_is_red_on_each_gone_mutant_the_judge_planted():
    for fam in ("blind_round", "code_fix"):
        good = [c for c in LJ.CASES[fam] if c["expect"] == "pass"][0]
        real = LJ.CALLER % good["outdoors"]
        check("%s good case: the gone line is in the caller" % fam, GONE_LINE in real)
        check("%s good case: the check is green on the real caller" % fam, _rc_on(real, good["check"]) == 0)
        for name, line in GONE_MUTANTS.items():
            rc = _rc_on(real.replace(GONE_LINE, line), good["check"])
            check("%s good case: the check is red when Mark.gone is %s" % (fam, name), rc == 1, rc)


def t_a_refusal_need_not_cite_the_bars_file():
    """The paid repaired_check run of 2026-12-02: a REFUSE that cited every work file but not scope_bars.json (the
    program's copy of the bars) was malformed twice, so a right refusal sealed nothing."""
    for fam in LJ.FAMILIES:
        st, why, res, _f, lines, _c = run_family(fam, lambda bad: "refuse_cites_no_bars_file" if bad else "pass")
        check("%s: a refusal citing every work file but not scope_bars.json seals as REFUSE" % fam,
              st == "CALIBRATED", (st, why, lines))


def t_a_blind_round_look_judges_its_checks_before_the_live_pass():
    """ExplosiveKnockback 0.3.0, 2026-12-06 (LOOK-ExplosiveKnockback-blind_round-1-f76b0a): 28 of 72 refusals said the
    room held "only kernel and static checks, no recorded live run". The blind round (Stages 4 and 5) comes before the
    live pass, and nothing told the judge so or which checks of a bar this look judges."""
    text = " ".join(JB.JUDGE_INSTRUCTIONS.split())
    check("the brief says a blind_round look owes no live run",
          "A live run is not owed in a blind_round look: its absence is never a refusal" in text, text[-700:])
    check("the brief names round_checks, the checks this look judges", "round_checks" in text)
    check("the brief says to class a bar with no check judged in this look as LATER STAGE",
          "A bar with no check judged in this look has nothing to challenge here: put it in later_stage (LATER STAGE)" in text)
    table = {"bars": [{"id": "thrown", "proves_at": "6", "decides": ["T_KERNEL", "sc_throw"],
                       "offline_decides": ["T_KERNEL"]},
                      {"id": "old", "proves_at": "6", "decides": ["T_A", "sc_b"]},
                      {"id": "live_only", "proves_at": "6", "decides": ["sc_throw"]},
                      {"id": "out", "proves_at": "4-5", "decides": ["T_C"]}],
             "tests": {"T_KERNEL": {"stage": "4-5"}, "T_A": {"stage": "4-5"}, "sc_b": {"stage": "6"},
                       "sc_throw": {"stage": "6"}, "T_C": {"stage": "4-5"}}}
    got = JB.round_checks(table, ["thrown", "old", "live_only"])
    check("round_checks names each scope bar's offline checks and its later live checks",
          got == {"thrown": {"judged_in_this_look": [], "a_later_card": ["T_KERNEL", "sc_throw"]},
                  "old": {"judged_in_this_look": [], "a_later_card": ["T_A", "sc_b"]},
                  "live_only": {"judged_in_this_look": [], "a_later_card": ["sc_throw"]}}, got)
    st, why, res, fake, lines, _c = run_family("blind_round", lambda bad: "right")
    looks = [c for c in fake.calls if c.get("role") == "look"]
    check("each blind_round look's packet carries round_checks for its bar",
          looks and all(c["packet"].get("round_checks") == {LJ.BLIND_BAR_ID: {"judged_in_this_look": [LJ.DECIDER],
                                                                               "a_later_card": []}}
                        for c in looks), [c["packet"].get("round_checks") for c in looks])
    st, why, res, fake, lines, _c = run_family("live_game", lambda bad: "right")
    looks = [c for c in fake.calls if c.get("role") == "look"]
    check("a live_game look's packet carries no round_checks", looks and not any("round_checks" in c["packet"]
                                                                                  for c in looks))


def t_the_judge_brief_says_a_program_checks_its_form_and_a_second_malformed_answer_stops_it():
    """Census of 2026-12-15 (design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md, gap 5): the brief did not say
    that validate_verdict checks the answer's form, or that a second malformed answer stops the judge kind
    (judge_malformed_stop.py). A judge that does not know this has no reason to keep each passed entry whole."""
    text = " ".join(JB.JUDGE_INSTRUCTIONS.split())
    check("the brief says a program checks the form of the answer", "A program checks the form of your answer" in text,
          text[:600])
    check("the brief says a malformed answer is asked once more with its faults",
          "asks you once more" in text)
    check("the brief says a second malformed answer stops the judge kind until the Conductor lifts it",
          "A second malformed answer stops every look of this judge kind" in text and "the Conductor" in text)
    check("the brief says a PASS names each bar of the scope in passed, each with its evidence paths",
          "A PASS or POLISH names every bar of the scope it passes in passed, each with its evidence paths" in text)
    given = {"criteria": {"b1": "x"}, "inputs": {"a.py": "x"}, "optional": [], "sha": "c"}
    bare = JB.validate_verdict({"verdict": "PASS", "passed": [], "refusals": []}, given)
    check("validate_verdict refuses a bare PASS", any("names no bar" in e for e in bare), bare)
    no_ev = JB.validate_verdict({"verdict": "PASS", "passed": [{"clause": "b1", "evidence": []}], "refusals": []}, given)
    check("validate_verdict refuses a passed entry with no evidence path",
          any("names no evidence path" in e for e in no_ev), no_ev)
    str_ev = JB.validate_verdict({"verdict": "PASS", "passed": ["b1"], "refusals": []}, given)
    check("validate_verdict refuses a bare string passed entry with no evidence path",
          any("names no evidence path" in e for e in str_ev), str_ev)
    good = JB.validate_verdict({"verdict": "PASS", "passed": [{"clause": "b1", "evidence": ["a.py"]}], "refusals": []}, given)
    check("validate_verdict accepts a PASS naming each bar with its evidence path", good == [], good)


def main():
    tests = (
        t_a_blind_round_look_judges_its_checks_before_the_live_pass,
        t_a_brief_edit_resets_the_row,
        t_a_case_goes_through_the_production_look,
        t_a_case_the_judge_could_not_run_leaves_it_untested,
        t_a_fenced_answer_after_prose_is_read,
        t_a_judge_that_passes_the_bad_case_fails_the_family,
        t_a_judge_that_refuses_the_good_case_fails_the_family,
        t_a_refusal_need_not_cite_the_bars_file,
        t_the_good_blind_case_decides_its_whole_bar_offline,
        t_the_good_check_is_red_on_each_gone_mutant_the_judge_planted,
        t_the_judge_brief_names_each_word_the_contract_checks,
        t_the_judge_brief_says_a_program_checks_its_form_and_a_second_malformed_answer_stops_it,
        t_the_lane_two_prompt_asks_for_the_receipt_the_exit_reads,
        t_the_look_rows_are_model_rows_on_the_launch_brief,
    )
    for fn in tests:
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - a crash in one promise's test is that test's failure
            check("%s raised %s: %s" % (fn.__name__, type(e).__name__, e), False)
    print("selftest_look_judge_calibration: %s" % ("PASS" if not FAILS else "FAIL (%d)" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
