#!/usr/bin/env python3
"""code_review_calibration.py - the `code_review` family's calibration (RIMMANDRAKE_WRITE_REVIEW_BRIEF_CALIBRATE_ON_THIRTY_FIVE_CLAIMS).

The `model_check` of the `code_review` row in infrastructure/state/judge_calibration/code_review.json. A provider
(Codex, Gemini or Claude) is handed the review brief (roles/code_review.md) and the control store's page
(design/specs/2026-11-18-pipeline-control-surface/boundary.md) and sorts the 35 claims of
code_review_calibration_set.json (id and claim text only; the labels stay here) as problem, polish or next_version.
It reads no code: Codex runs `gpt_consult.py --lockdown`, Gemini runs `agy --print` in an empty directory, and Claude
runs `claude -p --tools ""` in an empty directory.
A problem is a refusal (`got: refuse`), anything else a pass; one row per claim goes to $RM_CALIBRATION_RESULTS, and
refusal_contract.judge_cases compares them with the labels. The labels are `page_rule` (owner card 2026-11-19
13:27:48Z: a rare failure is "not handled", not a Problem), not the analyst's `expect`. The run also prints the pass
mark on the 10 `agreed` claims (every agreed real one called a Problem, no agreed polish one called a Problem) and the
agreement on all 35. The row reads CALIBRATED when the pass mark passes (the row's `pass_mark`, refusal_contract.
judge_cases; owner, 2026-11-25 8:43 PM PST); the count of exact labels is a reading.

Default `--provider auto` tries providers in order (codex, gemini, claude) so a leave-line refusal (exit 4) on one
provider falls through to the next open provider instead of exiting 4 with no verdict (CLAUDE.md §Any provider can do
any pipeline job). Explicit `--provider codex|gemini|claude` runs only that provider. On any unrun exit, the `UNRUN:`
cause is printed last so `refusal_contract.run_check` records it in `last_run["out"]`.

    python3 src/RimMandrake/rimflow/code_review_calibration.py run [--provider auto|codex|gemini|claude] [--model M] [--out PATH]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import effort as EF  # noqa: E402
import job_title as JT  # noqa: E402
import refusal_contract as RC  # noqa: E402

SET = os.path.join(HERE, "code_review_calibration_set.json")
BRIEF = "src/RimMandrake/rimflow/roles/code_review.md"
CONSULT = os.path.join(REPO, "src", "RimMandrake", "Utils", "gpt_consult.py")
ANSWER_DIR = "/mnt/d/ClaudeWork/rimmandrake/conductor"
CLASSES = ("problem", "polish", "next_version")
PROVIDERS = ("codex", "gemini", "claude")
DEFAULT_MODELS = {"codex": None, "gemini": "gemini-4-neon-high", "claude": "opus"}
EXIT_LINE = 4
CONSULT_S = 500   # the first call took 211 s [measured, gpt_call_log round code_review_calibration]; under the 540 s cap


def load_set():
    with open(SET, encoding="utf-8") as f:
        return json.load(f)


def prompt(cal):
    lines = ["You are the reviewer the attached brief describes (roles/code_review.md). The attached boundary.md is the",
             "control store's page. You are not reviewing code: you are sorting claims another reviewer already made",
             "about the store. Take each claim's described behaviour as true and decide only its class against the",
             "page, by the brief's rules. Use only the brief, the page and the claim text.",
             "",
             "Return ONLY a JSON array with one object per claim, in the brief's return format",
             '({"id", "class", "reason", "page_entry", "why"}), %d objects, ids exactly as given.' % len(cal["claims"]),
             "", "## The claims", ""]
    lines += ["- %s: %s" % (c["id"], c["claim"]) for c in cal["claims"]]
    return "\n".join(lines) + "\n"


def inlined_prompt(cal, root=REPO):
    """Build the self-contained prompt with brief and boundary page inlined (for Gemini and Claude, matching Codex)."""
    parts = [prompt(cal).rstrip(), ""]
    for rel in (BRIEF, cal["page"]):
        with open(os.path.join(root, rel), encoding="utf-8") as f:
            body = f.read()
        parts += ["## File: %s" % rel, "", body.rstrip(), ""]
    return "\n".join(parts) + "\n"


def parse(answer):
    """-> {id: row} from the answer's JSON array; {} when there is none."""
    m = re.search(r"\[\s*\{.*\}\s*\]", answer or "", re.S)
    try:
        rows = json.loads(m.group(0)) if m else []
    except ValueError:
        return {}
    return {str(r["id"]): r for r in rows if isinstance(r, dict) and r.get("id") and r.get("class") in CLASSES}


def label(c):
    """-> refuse | pass: the page rule's label (real = a Problem), else the analyst's."""
    return {"real": "refuse", "not": "pass"}.get(c.get("page_rule"), c["expect"])


def results(cal, parsed):
    """-> the case rows: a claim the model did not sort gets no row (judge_cases reads it as did not run)."""
    return [{"id": c["id"], "expect": label(c), "agreed": bool(c.get("agreed")),
             "got": "refuse" if parsed[c["id"]]["class"] == "problem" else "pass",
             "class": parsed[c["id"]]["class"], "page_entry": parsed[c["id"]].get("page_entry"),
             "why": parsed[c["id"]].get("why")} for c in cal["claims"] if c["id"] in parsed]


def pass_mark(cal, rows):
    """-> (passed, caught, real, false_alarms, polish, agree, sorted) on the `agreed` claims; an agreed claim not
    sorted counts against the mark."""
    got = {r["id"]: r["got"] for r in rows}
    agreed = [c for c in cal["claims"] if c.get("agreed")]
    real = [c["id"] for c in agreed if label(c) == "refuse"]
    polish = [c["id"] for c in agreed if label(c) == "pass"]
    caught = sum(got.get(i) == "refuse" for i in real)
    false_alarms = sum(got.get(i) != "pass" for i in polish)
    agree = sum(r["got"] == r["expect"] for r in rows)
    return caught == len(real) and false_alarms == 0, caught, len(real), false_alarms, len(polish), agree, len(rows)


def default_out_path(provider):
    return os.path.join(ANSWER_DIR, "code_review_calibration_answer_%s_page_rule.md" % provider)


def default_can_use(provider):
    """-> (0 | EXIT_LINE, reason) from the account plan. Codex checks itself inside gpt_consult.py."""
    if provider == "codex":
        return 0, "checked by gpt_consult"
    if os.environ.get("RM_UNDER_SELFTEST") and not os.environ.get("RM_ACCOUNT_PLAN_DIR"):
        return 0, "selftest child: live account plan not read"
    import account_plan as AP
    if provider == "gemini":
        try:
            rc, line = AP.meter_answer("agy")
        except Exception as exc:  # noqa: BLE001 - unreadable plan never blocks with a silent crash
            return 0, "COULD NOT LOOK: %s: %s" % (type(exc).__name__, exc)
        return (EXIT_LINE, line) if rc == AP.NO else (0, line)
    if provider == "claude":
        try:
            acct_py = os.path.join(UTILS, "account_plan.py")
            p = subprocess.run([sys.executable, acct_py, "can-use"], cwd=REPO, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=60)
            line = (p.stdout.strip().splitlines() or p.stderr.strip().splitlines() or [""])[-1]
            return (EXIT_LINE, line) if p.returncode == AP.NO else (0, line)
        except (OSError, subprocess.SubprocessError) as exc:
            return 0, "COULD NOT LOOK: %s: %s" % (type(exc).__name__, exc)
    return 2, "unknown provider %r" % provider


def _last_line(p):
    err = (p.stderr or "").strip().splitlines()
    out = (p.stdout or "").strip().splitlines()
    return (err or out or ["exit %d" % p.returncode])[-1]


def _call_provider(provider, cal, out_path, model=None, runner=subprocess.run, can_use=default_can_use):
    """Call one provider once. -> (rc, answer_text, detail, cmd_text, used_model)."""
    gate_rc, gate_why = can_use(provider)
    if gate_rc != 0:
        return gate_rc, "", gate_why, "", model or DEFAULT_MODELS.get(provider)
    with tempfile.TemporaryDirectory() as tmp:
        if provider == "codex":
            ask = os.path.join(tmp, "ask.md")
            with open(ask, "w", encoding="utf-8") as f:
                f.write(prompt(cal))
            cmd = [sys.executable, CONSULT, "--prompt-file", ask, "-f", BRIEF, "-f", cal["page"], "--out", out_path,
                   "--lockdown", "--round", "code_review_calibration", "--timeout", str(CONSULT_S),
                   "--required", "owner card 2026-11-19 13:27:48Z: one more Codex calibration of the code_review brief, "
                                 "after the page rule"]
            if model:
                cmd += ["-m", model]
            cwd = REPO
            use_model = model or "gpt_consult-default"
        elif provider == "gemini":
            use_model = model or DEFAULT_MODELS["gemini"]
            exe = shutil.which("agy") or os.path.expanduser("~/.local/bin/agy")
            import agy_transport
            said = JT.titled(inlined_prompt(cal), "Code review calibration", "sort code review claims against boundary page")
            cmd = [exe, "--print", agy_transport.prompt_argument(said, tmp), "--model", use_model,
                   "--disable-slash-commands",
                   "--output-format", "text", "--dangerously-skip-permissions"]
            cwd = tmp
        elif provider == "claude":
            use_model = model or DEFAULT_MODELS["claude"]
            exe = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "Utils", "claude_routed.sh")
            cmd = [exe, "-p", inlined_prompt(cal), "--model", use_model, "--tools", "", "--setting-sources", "",
                   "--no-session-persistence", "--output-format", "text",
                   *JT.title_args("Code review calibration", "sort code review claims against boundary page"),
                   *EF.effort_args(use_model)]
            cwd = tmp
        else:
            return 2, "", "unknown provider %r" % provider, "", model
        cmd_text = " ".join(cmd if provider == "codex" else [cmd[0], "<prompt>", *cmd[3:]])
        env = agy_transport.command_env() if provider == "gemini" else None
        try:
            p = runner(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=CONSULT_S + 30)
        except (OSError, subprocess.SubprocessError) as exc:
            return 22, "", "%s: %s" % (type(exc).__name__, exc), cmd_text, use_model
    if p.returncode != 0:
        return p.returncode, "", _last_line(p), cmd_text, use_model
    answer = p.stdout or ""
    if provider != "codex" and out_path and answer.strip():
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(answer)
    return 0, answer, "", cmd_text, use_model


def run(provider="auto", model=None, out=None, runner=subprocess.run, can_use=default_can_use):
    cal = load_set()
    if provider == "auto":
        candidates = list(PROVIDERS)
    elif provider in PROVIDERS:
        candidates = [provider]
    else:
        print("UNRUN: unknown provider %r (use auto, %s)" % (provider, ", ".join(PROVIDERS)))
        return 2
    failures = []
    used_provider, used_model, used_out = None, None, None
    for cand in candidates:
        cand_out = out or default_out_path(cand)
        cand_model = model if provider != "auto" else None
        rc, ans, detail, cmd_text, mod = _call_provider(cand, cal, cand_out, model=cand_model,
                                                        runner=runner, can_use=can_use)
        if rc == 0:
            rows = results(cal, parse(ans))
            if rows:
                used_provider, used_model, used_out = cand, mod, cand_out
                break
            rc, detail = 1, "answer held no valid sorting for any requested claim"
        failures.append((cand, rc, detail, cmd_text))
        if provider != "auto":
            break
    if used_provider is None:
        for cand, rc, detail, cmd_text in failures:
            if cmd_text:
                print("command (%s): %s" % (cand, cmd_text))
        if len(failures) == 1:
            cand, rc, detail, _ = failures[0]
            print("UNRUN: %s exit %d: %s" % (cand, rc, detail))
            return rc
        summary = "; ".join("%s exit %d (%s)" % (c, r, d) for c, r, d, _ in failures)
        final_rc = EXIT_LINE if all(r == EXIT_LINE for _, r, _, _ in failures) else failures[-1][1]
        print("UNRUN: no open provider answered: %s" % summary)
        return final_rc
    path = os.environ.get(RC.RESULTS_ENV)
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"provider": used_provider, "model": used_model, "cases": rows}, f, indent=1)
    for r in rows:
        print("%-6s expect %-6s got %-6s %-12s %s" % (r["id"], r["expect"], r["got"], r["class"], r["page_entry"]))
    ok, caught, real, fa, polish, agree, n = pass_mark(cal, rows)
    print("provider %s (%s); sorted %d of %d; %d as labelled; answer: %s" % (
        used_provider, used_model, len(rows), len(cal["claims"]), agree, used_out))
    print("pass mark %s: agreed real caught %d of %d (limit all); agreed polish called problem %d of %d (limit 0); "
          "exact labels (a reading): %d of %d" % ("PASS" if ok else "FAIL", caught, real, fa, polish, agree, n))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run", help="run the 35-claim code-review brief calibration once")
    r.add_argument("--provider", default="auto", choices=("auto",) + PROVIDERS,
                   help="provider to calibrate (default auto: codex, then gemini, then claude when leave-lined)")
    r.add_argument("--model", default=None, help="override the provider's model (with an explicit --provider)")
    r.add_argument("--out", default=None, help="write the raw model answer to this path")
    a = ap.parse_args(argv)
    if a.cmd != "run":
        print(__doc__)
        return 2
    return run(provider=a.provider, model=a.model, out=a.out)


if __name__ == "__main__":
    sys.exit(main())
