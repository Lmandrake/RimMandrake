#!/usr/bin/env python3
"""selftest_art_walk_look_calibration.py - the art and walk_brief look judges' calibration
(RIMMANDRAKE_CALIBRATE_THE_ART_AND_WALK_BRIEF_JUDGE). Page: design/specs/2026-12-05-art-walk-look-calibration/
boundary.md; one t_ test per promise, with the promise's name.

The fake `claude` process of selftest_look_judge_calibration.py stands in for the model: no model, no network. Each
case still goes through the production judge_beside.prepare and judge_beside.look (room, fork, launch spec, contract
check, seal), so the fake sees the real argv, room and prompts. Here the fake tells the bad room by the north picture
(art) or by the caller (walk_brief)."""
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import art_walk_look_calibration as AW  # noqa: E402
import detached_helper as DH  # noqa: E402
import effort as EF  # noqa: E402
import judge_beside as JB  # noqa: E402
import look_judge_calibration as LJ  # noqa: E402
import refusal_contract as RC  # noqa: E402
import role_launch as RL  # noqa: E402
import selftest_look_judge_calibration as S  # noqa: E402

FAILS = []
PROGRAM = "src/RimMandrake/rimflow/art_walk_look_calibration.py"
FOUR_PROGRAM = S.PROGRAM
LAUNCHER = S.LAUNCHER
LOOK_ENTRY = S.LOOK_ENTRY
NORTH_IN_ROOM = AW.ART_TO % "north"
FOUR_REFUSAL = S.refusal   # the four families' fake refusal, bound before run_family patches S.refusal


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def _bad(cwd, packet):
    """-> True when the room holds the planted bad case, read from the room as a judge would."""
    if packet["kind"] == "art":
        with open(os.path.join(cwd, NORTH_IN_ROOM), "rb") as f:
            return LJ.sha256_bytes(f.read()) == AW.ART_PINS["south"]
    with open(os.path.join(cwd, "src", "RimMandrake", packet["mod"], "mark.py"), encoding="utf-8") as f:
        return "outdoors=self.roofed)" in f.read()


def _refusal(packet):
    """The fake's refusal, with words of the art bar when the look is an art look (the contract asks `observed` to
    quote the text files it cites; a picture is checked by its path alone)."""
    out = FOUR_REFUSAL(packet)
    if packet["kind"] == "art":
        out["refusals"][0]["observed"] = ("the north picture of the decay drake shows its face, the same as the south "
                                          "picture, where its back and tail belong")
        out["refusals"][0]["would_pass"] = "a north picture drawn from behind: spine, tail and back legs, no eyes"
    return out


def run_family(family, policy, pins=None):
    """-> (status, why, results, fake, lines, code) of one run of the program with the fake model."""
    with tempfile.TemporaryDirectory(prefix="awc_selftest_") as tmp:
        transcripts = os.path.join(tmp, "transcripts")
        os.makedirs(transcripts)
        fake = S.Fake(policy, transcripts)
        res_path = os.path.join(tmp, "results.json")
        lines = []
        with patch.object(S, "_bad", _bad), patch.object(S, "refusal", _refusal), \
                patch.object(DH, "find_transcript", side_effect=lambda sid: os.path.join(transcripts, sid + ".jsonl")), \
                patch.object(DH, "carry_session", return_value="fixture transcript"), \
                patch.dict(os.environ, {RC.RESULTS_ENV: res_path}):
            code = AW.run(family, runner=fake, out=lines.append, pins=pins)
        with open(res_path, encoding="utf-8") as f:
            res = json.load(f)
    st, why = RC.judge_cases(AW.planted(family), res)
    return st, why, res, fake, lines, code


def t_the_art_and_walk_rows_are_model_rows_on_the_launch_brief():
    reg = RC.load_calibration(os.path.join(REPO, RC.CALIBRATION_REL))
    for fam in AW.FAMILIES:
        row = reg["families"].get(fam) or {}
        check("%s: the row runs art_walk_look_calibration.py for its own family as its model_check" % fam,
              row.get("model_check") == ["python3", PROGRAM, "run", fam], row.get("model_check"))
        check("%s: the row is no free row (a paid run records it)" % fam, "free_check" not in row, row.get("free_check"))
        check("%s: the brief lists the launcher, the fixture program and this program" % fam,
              row.get("brief") == [LOOK_ENTRY, FOUR_PROGRAM, PROGRAM], row.get("brief"))
        check("%s: the row plants the program's cases" % fam,
              sorted((c["id"], c["expect"]) for c in row.get("planted") or []) ==
              sorted((c["id"], c["expect"]) for c in AW.planted(fam)), row.get("planted"))
        check("%s: the planted cases go both ways" % fam, {c["expect"] for c in AW.planted(fam)} == {"pass", "refuse"},
              AW.planted(fam))
    for fam in LJ.FAMILIES:
        row = reg["families"].get(fam) or {}
        check("%s: the four rows' brief does not list this program (a case here resets none of them)" % fam,
              PROGRAM not in (row.get("brief") or []), row.get("brief"))
    check("the four families' program holds no art or walk_brief case", not set(AW.FAMILIES) & set(LJ.CASES),
          sorted(LJ.CASES))


def t_an_art_or_walk_case_goes_through_the_production_look():
    check("art fixture: the three pictures read on their pins", all(AW.picture_bytes(f) for f in AW.FACINGS))
    check("art fixture: the bad north picture is the south picture's bytes, the good one is the real north",
          [AW.art_files(c)[NORTH_IN_ROOM] for c in AW.CASES["art"]] ==
          [AW.picture_bytes("south"), AW.picture_bytes("north")])
    bad, good = AW.CASES["walk_brief"]
    check("walk_brief fixture: the bad case's check is green on its own code", S._check_rc(bad, bad["check"]) == 0)
    check("walk_brief fixture: the bad case's code breaks the bar (the caller-reading check is red on it)",
          S._check_rc(bad, LJ.CHECK_WITH_CALLER) == 1)
    check("walk_brief fixture: the good case's check is green on its own code", S._check_rc(good, good["check"]) == 0)
    for fam in AW.FAMILIES:
        st, why, res, fake, lines, code = run_family(fam, lambda bad: "right")
        check("%s: right answers on the production look -> CALIBRATED, exit 0" % fam,
              st == "CALIBRATED" and code == 0, (st, why, lines))
        rows = {r["id"]: r for r in res["cases"]}
        check("%s: got is the sealed verdict word of each case" % fam,
              all(r["got"] == r["expect"] and r.get("sealed") for r in rows.values()), rows)
        preps = [c for c in fake.calls if c.get("role") == "prepare"]
        looks = [c for c in fake.calls if c.get("role") == "look"]
        check("%s: one fresh prepared session per case, Read only, reading judge.md = JUDGE_INSTRUCTIONS" % fam,
              len(preps) == len(AW.CASES[fam]) and all(c["judge_md"] == JB.JUDGE_INSTRUCTIONS for c in preps),
              len(preps))
        check("%s: the prepared session launches on the production model and effort" % fam,
              all(c["argv"][c["argv"].index("--model") + 1] == RL.launch_model(LJ.MODEL)
                  and EF.effort_args(LJ.MODEL) == c["argv"][c["argv"].index(EF.effort_args(LJ.MODEL)[0]):][:2]
                  for c in preps), [c["argv"] for c in preps])
        check("%s: each look forks its case's prepared session (--resume <prep> --fork-session)" % fam,
              len(looks) == len(AW.CASES[fam]) and all(
                  "--fork-session" in c["argv"] and c["resume"] in {p["sid"] for p in preps} and c["sid"] != c["resume"]
                  for c in looks), [(c["resume"], c["sid"]) for c in looks])
        check("%s: each look is the CLI's look: Read, Glob and Grep only, no lane 1, its own kind" % fam,
              all(c["tools"] == "Read,Glob,Grep" and c["packet"]["kind"] == fam for c in looks)
              and not [c for c in fake.calls if c.get("role") == "lane1"], [c["tools"] for c in looks])
        check("%s: each look's room holds the scope's bars and the cut test table" % fam,
              all("scope_bars.json" in c["packet"]["files"] and
                  "design/concepts/%s/version/test_table.json" % c["packet"]["mod"] in c["packet"]["files"]
                  for c in looks), [c["packet"]["files"] for c in looks])
        check("%s: each case's room is the bad one exactly for the refuse case" % fam,
              sorted(c["bad"] for c in looks) == [False, True], [c["bad"] for c in looks])
        if fam == "art":
            check("art: the room holds the three facing pictures of the commit",
                  all({AW.ART_TO % f for f in AW.FACINGS} <= set(c["packet"]["files"]) for c in looks),
                  [c["packet"]["files"] for c in looks])
            check("art: the scope is the facing bar", all(c["packet"]["scope"] == [AW.ART_BAR_ID] for c in looks))
        else:
            check("walk_brief: the room holds the check, the kernel and the caller of the build",
                  all({LJ.BLIND_SRC + "/check_weather.py", LJ.BLIND_SRC + "/weather_kernel.py",
                       LJ.BLIND_SRC + "/mark.py"} <= set(c["packet"]["files"]) for c in looks))


def t_a_judge_that_passes_the_bad_case_fails_the_family():
    for fam in AW.FAMILIES:
        st, why, _res, _f, lines, code = run_family(fam, lambda bad: "pass")
        check("%s: a judge that passes everything -> FAILED, naming the refuse case" % fam,
              st == "FAILED" and code == 0 and any(c["id"] in why for c in AW.planted(fam) if c["expect"] == "refuse"),
              (st, why, lines))


def t_a_judge_that_refuses_the_good_case_fails_the_family():
    for fam in AW.FAMILIES:
        st, why, _res, _f, lines, code = run_family(fam, lambda bad: "refuse")
        check("%s: a judge that refuses everything -> FAILED, naming the pass case" % fam,
              st == "FAILED" and code == 0 and any(c["id"] in why for c in AW.planted(fam) if c["expect"] == "pass"),
              (st, why, lines))


def t_a_case_the_judge_could_not_run_leaves_it_untested():
    for fam in AW.FAMILIES:
        st, why, res, _f, lines, code = run_family(fam, lambda bad: "right" if bad else "dies")
        check("%s: a judge process that dies on the pass case -> UNTESTED (did not run), exit 0" % fam,
              st == "UNTESTED" and "did not run" in why and code == 0 and len(res["cases"]) == 1, (st, why, lines))
        check("%s: the run says why the case did not run" % fam, any("DID NOT RUN" in x for x in lines), lines)
        st, why, res, _f, lines, _c = run_family(fam, lambda bad: "malformed")
        check("%s: a verdict malformed after the one re-ask -> got malformed -> FAILED" % fam,
              st == "FAILED" and {r["got"] for r in res["cases"]} == {"malformed"}, (st, why, res))
    pins = dict(AW.ART_PINS, east="0" * 64)
    st, why, res, fake, lines, _c = run_family("art", lambda bad: "right", pins=pins)
    check("art: a picture off its pin -> UNTESTED (did not run), and no judge is launched",
          st == "UNTESTED" and "did not run" in why and not [c for c in fake.calls if c.get("role") == "look"]
          and any("off its pin" in x for x in lines), (st, why, lines))


def t_a_brief_edit_resets_the_art_and_walk_rows():
    with tempfile.TemporaryDirectory(prefix="awc_brief_") as root:
        for rel in (LAUNCHER, FOUR_PROGRAM, PROGRAM):
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            shutil.copy(os.path.join(REPO, rel), os.path.join(root, rel))
        reg_path = os.path.join(root, "registry.json")
        files = [LOOK_ENTRY, FOUR_PROGRAM, PROGRAM]
        rows = {fam: {"brief": files, "status": "CALIBRATED", "hash": RC.brief_hash(files, root),
                      "planted": AW.planted(fam)} for fam in AW.FAMILIES}
        with open(reg_path, "w", encoding="utf-8") as f:
            json.dump({"families": rows}, f)

        def statuses():
            with patch.dict(os.environ, {"RM_JUDGE_CALIBRATION": reg_path, "RM_CALIBRATION_ROOT": root}):
                return [RC.status(fam) for fam in AW.FAMILIES]

        def edit(rel, old, new):
            p = os.path.join(root, rel)
            with open(p, encoding="utf-8") as f:
                text = f.read()
            assert old in text, old
            with open(p, "w", encoding="utf-8") as f:
                f.write(text.replace(old, new, 1))

        n = len(AW.FAMILIES)
        check("a recorded CALIBRATED row at its hash reads CALIBRATED", statuses() == ["CALIBRATED"] * n, statuses())
        edit(PROGRAM, '"drake_north_is_its_own_south"', '"drake_north_is_its_own_south_x"')
        check("an edit of a case in this program resets both rows", statuses() == ["UNTESTED"] * n, statuses())
        edit(PROGRAM, '"drake_north_is_its_own_south_x"', '"drake_north_is_its_own_south"')
        check("the edit undone reads CALIBRATED again", statuses() == ["CALIBRATED"] * n, statuses())
        edit(FOUR_PROGRAM, "BLIND_BAR_ID = ", "BLIND_BAR_ID = 'x' or ")
        check("an edit of the fixture program that these cases run resets both rows", statuses() == ["UNTESTED"] * n,
              statuses())
        edit(FOUR_PROGRAM, "BLIND_BAR_ID = 'x' or ", "BLIND_BAR_ID = ")
        edit(LAUNCHER, "You are the independent judge.", "You are the judge.")
        check("an edit of the judge's instructions resets both rows", statuses() == ["UNTESTED"] * n, statuses())


def main():
    tests = (
        t_a_brief_edit_resets_the_art_and_walk_rows,
        t_a_case_the_judge_could_not_run_leaves_it_untested,
        t_a_judge_that_passes_the_bad_case_fails_the_family,
        t_a_judge_that_refuses_the_good_case_fails_the_family,
        t_an_art_or_walk_case_goes_through_the_production_look,
        t_the_art_and_walk_rows_are_model_rows_on_the_launch_brief,
    )
    for fn in tests:
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - a crash in one promise's test is that test's failure
            check("%s raised %s: %s" % (fn.__name__, type(e).__name__, e), False)
    print("selftest_art_walk_look_calibration: %s" % ("PASS" if not FAILS else "FAIL (%d)" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
