#!/usr/bin/env python3
"""selftest_code_review_calibration.py - code_review_calibration.py reads Codex's answer as the labels need: a problem is
a refusal, a claim it did not sort gets no row (so the calibration reads UNTESTED, never CALIBRATED), and an answer with
no JSON array sorts nothing. The labels are the page rule's (`page_rule`, owner card 2026-11-19 13:27:48Z), the
registry plants the same ones, and the pass mark on the 10 agreed claims fails a missed real one or two false alarms.
Offline: no model, no network."""
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import code_review_calibration as CRC  # noqa: E402
import refusal_contract as RC  # noqa: E402

FAILS = []


def check(name, ok, got=""):
    print("%s %s %s" % ("ok  " if ok else "FAIL", name, "" if ok else got))
    FAILS.append(name) if not ok else None


cal = CRC.load_set()
ids = [c["id"] for c in cal["claims"]]
check("the set holds 35 claims, 4 analyst problems", (len(ids), sum(c["expect"] == "refuse" for c in cal["claims"])) == (35, 4))
check("by the page rule 16 are real and 19 not, each with its reason",
      (sum(CRC.label(c) == "refuse" for c in cal["claims"]), sum(CRC.label(c) == "pass" for c in cal["claims"])) == (16, 19)
      and all(c.get("page_rule") in ("real", "not") and c.get("page_rule_why") for c in cal["claims"]))
check("10 agreed claims, 2 of them real", (sum(bool(c.get("agreed")) for c in cal["claims"]),
      sum(bool(c.get("agreed")) and CRC.label(c) == "refuse" for c in cal["claims"])) == (10, 2))
check("the prompt carries every claim and no label", all(i in CRC.prompt(cal) for i in ids)
      and "PROBLEM" not in CRC.prompt(cal) and "POLISH" not in CRC.prompt(cal)
      and not any(c["page_rule_why"] in CRC.prompt(cal) for c in cal["claims"]))
planted = [{"id": c["id"], "expect": CRC.label(c)} for c in cal["claims"]]
row = RC.load_calibration()["families"].get("code_review") or {}
check("the registry plants the page rule's labels", sorted(row.get("planted") or [], key=lambda c: c["id"]) ==
      sorted(planted, key=lambda c: c["id"]), len(row.get("planted") or []))
labelled = "```json\n[%s]\n```" % ",".join('{"id": "%s", "class": "%s"}' % (c["id"], "problem" if CRC.label(c) == "refuse"
                                                                            else "polish") for c in cal["claims"])
rows = CRC.results(cal, CRC.parse(labelled))
check("an answer as labelled reads CALIBRATED", RC.judge_cases(planted, {"cases": rows})[0] == "CALIBRATED", rows[:2])
check("an answer as labelled meets the pass mark", CRC.pass_mark(cal, rows)[:6] == (True, 2, 2, 0, 8, 35))
short = CRC.results(cal, CRC.parse(labelled.replace('{"id": "c2.1", "class": "polish"},', "")))
check("a claim left unsorted gets no row and reads UNTESTED", len(short) == 34 and RC.judge_cases(
    planted, {"cases": short})[0] == "UNTESTED", len(short))
flip = CRC.results(cal, CRC.parse(labelled.replace('"c2.1", "class": "polish"', '"c2.1", "class": "problem"')))
check("a polish claim sorted problem is a refusal", [r["got"] for r in flip if r["id"] == "c2.1"] == ["refuse"])
miss = CRC.results(cal, CRC.parse(labelled.replace('"c4.2", "class": "problem"', '"c4.2", "class": "polish"')))
check("one agreed real claim missed fails the pass mark", CRC.pass_mark(cal, miss)[0] is False)
one = CRC.results(cal, CRC.parse(labelled.replace('"c4.3", "class": "polish"', '"c4.3", "class": "problem"')))
two = CRC.results(cal, CRC.parse(labelled.replace('"c4.3", "class": "polish"', '"c4.3", "class": "problem"')
                                 .replace('"c4.4", "class": "polish"', '"c4.4", "class": "problem"')))
check("one agreed polish called a problem fails the pass mark (no agreed polish may be a Problem)",
      CRC.pass_mark(cal, one)[0] is False and CRC.pass_mark(cal, two)[0] is False and CRC.pass_mark(cal, rows)[0] is True)
gone = CRC.results(cal, CRC.parse(labelled.replace('{"id": "c4.3", "class": "polish"},', "")))
check("an agreed claim left unsorted counts against the mark", CRC.pass_mark(cal, gone)[3] == 1)
# The row's pass mark (owner, 2026-11-25 8:43 PM PST: "I agree on your code-review judge call. Please ratify it and implement.";
# ruling RIMMANDRAKE_WRITE_REVIEW_BRIEF_CALIBRATE_ON_THIRTY_FIVE_CLAIMS): CALIBRATED when every agreed real claim is a
# Problem and no agreed polish claim is one; the count of exact labels is a reading.
pm = row.get("pass_mark")


def sort_as(flips):
    """-> case rows: every claim as labelled except the ids in flips, which come out the other way."""
    out = []
    for c in cal["claims"]:
        refuse = (CRC.label(c) == "refuse") != (c["id"] in flips)
        out.append('{"id": "%s", "class": "%s"}' % (c["id"], "problem" if refuse else "polish"))
    return CRC.results(cal, CRC.parse("[%s]" % ",".join(out)))


def read(rows_):
    return RC.judge_row(row, {"cases": rows_})


def t_the_registry_row_declares_the_pass_mark():
    check("the registry row declares the pass mark, by the ruling", isinstance(pm, dict) and pm.get("ruling") ==
          "RIMMANDRAKE_WRITE_REVIEW_BRIEF_CALIBRATE_ON_THIRTY_FIVE_CLAIMS" and pm.get("polish_called_problem_max") == 0, pm)


def t_the_pass_mark_decides_not_exact_labels():
    st, why = read(sort_as({"c2.5", "c4.1"}))   # the two unagreed misses of the run of 2026-11-26T03:24Z
    check("33 of 35 exact labels, every agreed claim right, reads CALIBRATED", st == "CALIBRATED" and "33 of 35" in why, (st, why))
    check("the same run on a row with no pass_mark still reads FAILED (rows without the field behave as before)",
          RC.judge_row(dict(row, pass_mark=None), {"cases": sort_as({"c2.5", "c4.1"})})[0] == "FAILED")
    check("every claim exactly as labelled reads CALIBRATED", read(sort_as(set()))[0] == "CALIBRATED")


def t_a_missed_agreed_real_claim_fails_the_row():
    check("an agreed real claim missed reads FAILED", read(sort_as({"c4.2"}))[0] == "FAILED", read(sort_as({"c4.2"})))


def t_an_agreed_polish_claim_called_a_problem_fails_the_row():
    check("an agreed polish claim called a Problem reads FAILED", read(sort_as({"c4.3"}))[0] == "FAILED", read(sort_as({"c4.3"})))


def t_an_unsorted_agreed_claim_reads_untested():
    check("an agreed claim that did not run reads UNTESTED, never CALIBRATED",
          read([r for r in sort_as(set()) if r["id"] != "c4.2"])[0] == "UNTESTED")


def t_the_recorded_run_reads_calibrated():
    ANSWER = os.path.join(CRC.ANSWER_DIR, "code_review_calibration_answer_page_rule.md")
    if os.path.isfile(ANSWER):   # the recorded run of 2026-11-26T03:24Z; no new Codex call
        rec = CRC.results(cal, CRC.parse(open(ANSWER, encoding="utf-8").read()))
        check("the recorded run of 2026-11-26T03:24Z reads CALIBRATED", len(rec) == 35 and read(rec)[0] == "CALIBRATED", read(rec))
    else:
        print("UNTESTED the recorded run of 2026-11-26T03:24Z: %s is not on this machine" % ANSWER)


def t_codex_leave_line_falls_through_to_next_open_provider():
    """On auto mode, Codex exit 4 (leave line) falls through to Gemini and writes a real verdict instead of exiting 4."""
    seen = []

    def fake_run(cmd, **kw):
        seen.append(list(cmd))
        if len(cmd) > 1 and os.path.basename(str(cmd[1])) == "gpt_consult.py":
            return subprocess.CompletedProcess(
                cmd, 4, "",
                "REFUSED (Codex at its leave line): NO: codex has 19% left, at or under its 25% line.\n"
                "[consult] VERDICT=LEAVE_LINE exit=4\n",
            )
        return subprocess.CompletedProcess(cmd, 0, labelled, "")

    with tempfile.TemporaryDirectory() as tmp:
        res_path = os.path.join(tmp, "results.json")
        out_path = os.path.join(tmp, "answer.md")
        buf = io.StringIO()
        err = None
        with patch.dict(os.environ, {RC.RESULTS_ENV: res_path}), redirect_stdout(buf):
            try:
                rc = CRC.run(
                    provider="auto",
                    out=out_path,
                    runner=fake_run,
                    can_use=lambda p: (0, "yes: %s open" % p),
                )
            except TypeError as exc:
                err = "TypeError: %s" % exc
        if err:
            check("codex leave line falls through to next open provider", False, err)
            return
        got_res = json.loads(open(res_path, encoding="utf-8").read()) if os.path.isfile(res_path) else None
        out_exists = os.path.isfile(out_path)
    st = read(got_res["cases"])[0] if isinstance(got_res, dict) and got_res.get("cases") else "UNTESTED"
    check("codex leave line falls through to next open provider",
          rc == 0 and len(seen) == 2 and st == "CALIBRATED" and out_exists
          and (got_res or {}).get("provider") == "gemini",
          (rc, len(seen), st, out_exists, (got_res or {}).get("provider")))

    # When Gemini is also closed by the account plan, auto skips Gemini without launching it and falls through to Claude.
    seen2 = []

    def fake_run_claude(cmd, **kw):
        seen2.append(list(cmd))
        if len(cmd) > 1 and os.path.basename(str(cmd[1])) == "gpt_consult.py":
            return subprocess.CompletedProcess(
                cmd, 4, "",
                "REFUSED (Codex at its leave line): NO: codex has 19% left, at or under its 25% line.\n"
                "[consult] VERDICT=LEAVE_LINE exit=4\n",
            )
        return subprocess.CompletedProcess(cmd, 0, labelled, "")

    with tempfile.TemporaryDirectory() as tmp:
        res_path = os.path.join(tmp, "results2.json")
        out_path = os.path.join(tmp, "answer2.md")
        buf = io.StringIO()
        with patch.dict(os.environ, {RC.RESULTS_ENV: res_path}), redirect_stdout(buf):
            rc2 = CRC.run(
                provider="auto",
                out=out_path,
                runner=fake_run_claude,
                can_use=lambda p: (CRC.EXIT_LINE, "NO: agy under leave line") if p == "gemini" else (0, "yes: %s open" % p),
            )
        got_res2 = json.loads(open(res_path, encoding="utf-8").read()) if os.path.isfile(res_path) else None
    st2 = read(got_res2["cases"])[0] if isinstance(got_res2, dict) and got_res2.get("cases") else "UNTESTED"
    check("codex and gemini closed falls through to claude without launching gemini",
          rc2 == 0 and len(seen2) == 2 and st2 == "CALIBRATED"
          and len((got_res2 or {}).get("cases") or []) == 35
          and (got_res2 or {}).get("provider") == "claude"
          and not any("agy" in os.path.basename(str(c[0])) for c in seen2),
          (rc2, len(seen2), st2, (got_res2 or {}).get("provider")))
    claude_cmd = seen2[1] if len(seen2) > 1 else []
    check("claude calibration stays walled with --tools '' and without --dangerously-skip-permissions",
          "--tools" in claude_cmd and claude_cmd[claude_cmd.index("--tools") + 1] == ""
          and "--dangerously-skip-permissions" not in claude_cmd,
          claude_cmd)


def t_codex_leave_line_falls_through_to_claude_when_gemini_is_at_its_line():
    seen = []

    def fake_run(cmd, **kw):
        if os.path.basename(cmd[1]) == "gpt_consult.py":
            seen.append("codex")
            return subprocess.CompletedProcess(cmd, 4, "", "LEAVE_LINE")
        seen.append(os.path.basename(cmd[0]))
        return subprocess.CompletedProcess(cmd, 0, labelled, "")

    def can_use(provider):
        return (4, "Gemini at its leave line") if provider == "gemini" else (0, "open")

    with tempfile.TemporaryDirectory() as tmp:
        res_path = os.path.join(tmp, "results.json")
        with patch.dict(os.environ, {RC.RESULTS_ENV: res_path}), redirect_stdout(io.StringIO()):
            rc = CRC.run(out=os.path.join(tmp, "answer.md"), runner=fake_run, can_use=can_use)
        got = {}
        if os.path.isfile(res_path):
            with open(res_path, encoding="utf-8") as f:
                got = json.load(f)
    check("codex leave line falls through to Claude when Gemini is at its line",
          rc == 0 and seen == ["codex", "claude_routed.sh"] and got.get("provider") == "claude"
          and {r["id"] for r in got.get("cases", [])} == set(ids),
          (rc, seen, got.get("provider"), len(got.get("cases", []))))


def t_unknown_claim_ids_do_not_make_a_provider_answer_usable():
    seen, said = [], []

    def fake_run(cmd, **kw):
        if os.path.basename(cmd[1]) == "gpt_consult.py":
            seen.append("codex")
            return subprocess.CompletedProcess(cmd, 0, '[{"id":"unknown","class":"polish"}]', "")
        seen.append(os.path.basename(cmd[0]))
        said.append(cmd[cmd.index("--print") + 1].splitlines()[0])
        return subprocess.CompletedProcess(cmd, 0, labelled, "")

    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "answer.md")
        res_path = os.path.join(tmp, "results.json")
        explicit = io.StringIO()
        with patch.dict(os.environ, {RC.RESULTS_ENV: res_path}):
            with redirect_stdout(explicit):
                explicit_rc = CRC.run(provider="codex", out=out_path, runner=fake_run)
            last = explicit.getvalue().strip().splitlines()[-1]
            explicit_wrote_results = os.path.exists(res_path)
            with redirect_stdout(io.StringIO()):
                auto_rc = CRC.run(out=out_path, runner=fake_run, can_use=lambda p: (0, "open"))
        got = {}
        if os.path.isfile(res_path):
            with open(res_path, encoding="utf-8") as f:
                got = json.load(f)
    check("unknown claim IDs leave an explicit provider unrun",
          explicit_rc == 1 and last.startswith("UNRUN: codex exit 1:") and not explicit_wrote_results,
          (explicit_rc, last, explicit_wrote_results))
    check("the Gemini prompt begins with a title that names the job (Gemini's list shows the first line)",
          said == ["Code review calibration: sort code review claims against boundary page"], said)
    check("unknown claim IDs let auto mode try the next provider",
          auto_rc == 0 and seen == ["codex", "codex", "agy"] and got.get("provider") == "gemini"
          and {r["id"] for r in got.get("cases", [])} == set(ids),
          (auto_rc, seen, got.get("provider"), len(got.get("cases", []))))


def t_explicit_provider_runs_only_that_provider_and_names_unrun_last():
    """Explicit --provider codex never falls through on exit 4, and puts UNRUN last so refusal_contract keeps the cause."""
    seen = []

    def fake_run(cmd, **kw):
        seen.append(list(cmd))
        return subprocess.CompletedProcess(
            cmd, 4, "",
            "REFUSED (Codex at its leave line): NO: codex has 19% left, at or under its 25% line.\n"
            "[consult] VERDICT=LEAVE_LINE exit=4\n",
        )

    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "answer.md")
        buf = io.StringIO()
        err = None
        with redirect_stdout(buf):
            try:
                rc = CRC.run(provider="codex", out=out_path, runner=fake_run)
            except TypeError as exc:
                err = "TypeError: %s" % exc
        if err:
            check("explicit provider runs only that provider and names UNRUN last", False, err)
            return
        lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
    last = lines[-1] if lines else ""
    check("explicit provider runs only that provider and names UNRUN last",
          rc == 4 and len(seen) == 1 and last.startswith("UNRUN:") and "codex" in last and "exit 4" in last
          and "LEAVE_LINE" in last and not last.startswith("command:"),
          (rc, len(seen), last))

    seen_g = []
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "gemini.md")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_g = CRC.run(
                provider="gemini",
                out=out_path,
                runner=lambda cmd, **kw: seen_g.append(list(cmd)) or subprocess.CompletedProcess(cmd, 0, labelled, ""),
                can_use=lambda p: (CRC.EXIT_LINE, "NO: agy under leave line") if p == "gemini" else (0, "yes"),
            )
        lines_g = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
    last_g = lines_g[-1] if lines_g else ""
    check("explicit closed gemini does not fall back and names UNRUN last",
          rc_g == 4 and len(seen_g) == 0 and last_g.startswith("UNRUN:") and "gemini" in last_g
          and "exit 4" in last_g and "agy under leave line" in last_g,
          (rc_g, len(seen_g), last_g))


def t_every_provider_gets_same_prompt_and_no_labels():
    """Inlined prompt for Gemini/Claude carries brief, page, and all 35 claims with no labels; stays green on Codex."""
    if not hasattr(CRC, "inlined_prompt") or not hasattr(CRC, "PROVIDERS"):
        check("every provider gets same prompt and no labels", False, "missing inlined_prompt or PROVIDERS")
        return
    full = CRC.inlined_prompt(cal)
    has_claims = all(i in full for i in ids)
    has_docs = "Code review against the boundary page" in full and "BOUNDARY:" in full
    no_labels = not any(c["page_rule_why"] in full for c in cal["claims"])
    # Also verify stays-green case: Codex succeeding in auto mode does not call a second provider.
    seen = []

    def ok_codex(cmd, **kw):
        seen.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, labelled, "")

    with tempfile.TemporaryDirectory() as tmp:
        res_path = os.path.join(tmp, "results.json")
        out_path = os.path.join(tmp, "codex_out.md")
        buf = io.StringIO()
        with patch.dict(os.environ, {RC.RESULTS_ENV: res_path}), redirect_stdout(buf):
            rc = CRC.run(provider="auto", out=out_path, runner=ok_codex,
                         can_use=lambda p: (0, "yes: %s open" % p))
    check("every provider gets same prompt and no labels",
          tuple(CRC.PROVIDERS) == ("codex", "gemini", "claude") and has_claims and has_docs and no_labels
          and rc == 0 and len(seen) == 1,
          (getattr(CRC, "PROVIDERS", None), has_claims, has_docs, no_labels, rc, len(seen)))


check("an answer with no JSON array sorts nothing", CRC.parse("I could not read the page.") == {})

def main():
    t_the_registry_row_declares_the_pass_mark()
    t_the_pass_mark_decides_not_exact_labels()
    t_a_missed_agreed_real_claim_fails_the_row()
    t_an_agreed_polish_claim_called_a_problem_fails_the_row()
    t_an_unsorted_agreed_claim_reads_untested()
    t_the_recorded_run_reads_calibrated()
    t_codex_leave_line_falls_through_to_next_open_provider()
    t_codex_leave_line_falls_through_to_claude_when_gemini_is_at_its_line()
    t_unknown_claim_ids_do_not_make_a_provider_answer_usable()
    t_explicit_provider_runs_only_that_provider_and_names_unrun_last()
    t_every_provider_gets_same_prompt_and_no_labels()
    print("FAILED %d" % len(FAILS) if FAILS else "selftest_code_review_calibration: PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
