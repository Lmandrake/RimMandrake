#!/usr/bin/env python3
"""selftest_rule_repairs.py - the promises of design/specs/2026-12-14-rule-repairs/boundary.md, one t_ each.

Three small lints repaired three unenforced rules (census design/RimMandrake/rule_enforcement_census_2026-12-14.md):
llm_transport_lint.py, alarm_route_lint.py and offline_sim_lint.py. Each test builds a throwaway tree (a git repo when
the lint reads a diff), plants the violation, and runs the real lint with --root.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(ok, what, got=None):
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as fh:
        fh.write(text)


def lint(name, root, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, name), "--root", root, *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def git(root, *args):
    subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=True)


CLEAN_CS = "using System.Diagnostics;\nnamespace M {\n  // no API key, no local Ollama\n  class C { }\n}\n"


def t_an_llm_endpoint_or_http_client_in_mod_code_is_refused():
    root = tempfile.mkdtemp(prefix="llm_lint_")
    try:
        write(root, "src/RimMandrake/Oracle/Source/OracleClient.cs", CLEAN_CS)
        rc, out = lint("llm_transport_lint.py", root)
        check(rc == 0 and "PASS" in out, "a mod that names an endpoint only in a comment passes", (rc, out))
        for plant in ('var c = new System.Net.Http.HttpClient();', 'var c = new HttpClient();',
                      'string u = "https://api.anthropic.com/v1/messages";',
                      'string k = settings.apiKey;',
                      'var o = "http://localhost:11434";'):
            write(root, "src/RimMandrake/Raid/Source/Planted.cs", "class P { void F() { %s } }\n" % plant)
            rc, out = lint("llm_transport_lint.py", root)
            check(rc == 1 and "Planted.cs" in out, "planted `%s`: exit 1, the file named" % plant, (rc, out))
        write(root, "src/RimMandrake/Raid/Source/Planted.cs",
              "class P { void F() { var c = new HttpClient(); } } // llm-transport: ok a map tile server, no LLM\n")
        rc, out = lint("llm_transport_lint.py", root)
        check(rc == 0, "a line that carries `llm-transport: ok <why>` passes", (rc, out))
        planted = "src/RimMandrake/Raid/Source/Planted.cs"
        write(root, planted, "/* old: new HttpClient(); */\nclass P { }\n/* a\n   HttpClient b\n*/\nclass Q { }\n")
        rc, out = lint("llm_transport_lint.py", root)
        check(rc == 0, "a block comment that names an HTTP client passes", (rc, out))
        for opener in ("// copies Textures/*", "string g = \"Defs/*.xml\";", "char c = '\"'; // \"/*"):
            write(root, planted, "class P {\n  %s\n  void F() { var c = new HttpClient(); }\n}\n" % opener)
            rc, out = lint("llm_transport_lint.py", root)
            check(rc == 1 and "Planted.cs:3" in out, "a real HttpClient line after `%s` still fails" % opener, (rc, out))
        write(root, planted, 'class P { string u = "https://x.test/a"; string k = "api.anthropic.com"; }\n')
        rc, out = lint("llm_transport_lint.py", root)
        check(rc == 1 and "api.anthropic.com" in out, "an endpoint named inside a string literal fails", (rc, out))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_an_alarm_route_outside_pager_is_refused():
    root = tempfile.mkdtemp(prefix="alarm_lint_")
    try:
        write(root, "src/RimMandrake/Utils/pager.py", 'HOST = "https://api.pushover.net/1/messages.json"\n')
        write(root, "src/RimMandrake/Utils/ops_core/phone_push.py",
              'URL = "https://api.todoist.com/rest/v2/tasks"\nON = os.environ.get("RM_TODOIST_ALARM_POSTS") == "1"\n')
        write(root, "src/RimMandrake/Utils/selftest_x.py", 'U = "https://api.todoist.com/x"\n')
        rc, out = lint("alarm_route_lint.py", root)
        check(rc == 0 and "PASS" in out, "pager.py, the guarded legacy hook and a selftest pass", (rc, out))
        write(root, "src/RimMandrake/Utils/ops_watch_new.py", 'requests.post("https://api.todoist.com/rest/v2/tasks")\n')
        rc, out = lint("alarm_route_lint.py", root)
        check(rc == 1 and "ops_watch_new.py" in out, "a new Todoist post outside the legacy hook: exit 1", (rc, out))
        os.remove(os.path.join(root, "src/RimMandrake/Utils/ops_watch_new.py"))
        write(root, "src/RimMandrake/rimflow/alarm2.py", 'H = "api.pushover.net"\n')
        rc, out = lint("alarm_route_lint.py", root)
        check(rc == 1 and "alarm2.py" in out, "a Pushover call outside pager.py: exit 1", (rc, out))
        os.remove(os.path.join(root, "src/RimMandrake/rimflow/alarm2.py"))
        write(root, "src/RimMandrake/Utils/ops_core/phone_push.py", 'URL = "https://api.todoist.com/rest/v2/tasks"\n')
        rc, out = lint("alarm_route_lint.py", root)
        check(rc == 1 and "RM_TODOIST_ALARM_POSTS" in out, "the legacy hook without its off switch: exit 1", (rc, out))
        write(root, "src/RimMandrake/Utils/ops_core/phone_push.py",
              'URL = "https://api.todoist.com/rest/v2/tasks"\nON = os.environ.get("RM_TODOIST_ALARM_POSTS") == "1"\n')
        for rel in ("src/RimMandrake/Utils/windows/x_alarm.sh", ".claude/hooks/x_alarm.ps1",
                    "src/RimMandrake/Utils/units/x_alarm.service", "src/RimMandrake/Utils/units/x_alarm.timer"):
            name = os.path.basename(rel)
            write(root, rel, "curl https://api.todoist.com/rest/v2/tasks\n")
            rc, out = lint("alarm_route_lint.py", root)
            check(rc == 1 and name in out, "a Todoist host in %s: exit 1, the file named" % name, (rc, out))
            os.remove(os.path.join(root, rel))
    finally:
        shutil.rmtree(root, ignore_errors=True)


PLAN_OK = "# plan\n\n## offline simulation\n\n**No.** The mod is art and logic-free defs; one live look decides it.\n"
PLAN_BAD = "# plan\n\n## structure\n\nThree parts.\n"


def t_a_changed_design_without_its_offline_answer_is_refused():
    root = tempfile.mkdtemp(prefix="offsim_lint_")
    try:
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "user.email", "t@t")
        git(root, "config", "user.name", "t")
        write(root, "design/concepts/Old/plan.md", PLAN_BAD)      # a standing fault: not read until it changes
        write(root, "design/concepts/Good/plan.md", PLAN_OK)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "base")
        git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
        rc, out = lint("offline_sim_lint.py", root)
        check(rc == 0, "no changed design: exit 0 (an untouched plan is not read)", (rc, out))
        write(root, "design/concepts/New/plan.md", PLAN_BAD)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "new plan")
        rc, out = lint("offline_sim_lint.py", root)
        check(rc == 1 and "New/plan.md" in out, "a new plan.md with no answer: exit 1, named", (rc, out))
        write(root, "design/concepts/New/plan.md", PLAN_OK)
        write(root, "design/concepts/Good/version/next_version/scope_proposal_0.2.0.md",
              "# scope\n\nOne bar more.\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "scope")
        rc, out = lint("offline_sim_lint.py", root)
        check(rc == 1 and "scope_proposal_0.2.0.md" in out and "New/plan.md" not in out,
              "a scope proposal with no answer: exit 1; the repaired plan passes", (rc, out))
        write(root, "design/concepts/Good/version/next_version/scope_proposal_0.2.0.md",
              "# scope\n\nOffline simulation: yes, the kernel against a fake clock.\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "answer")
        rc, out = lint("offline_sim_lint.py", root)
        check(rc == 0, "every changed design answers: exit 0", (rc, out))
        write(root, "design/concepts/New/plan.md", "# plan\n\n## offline simulation\n\nTBD.\n\n## structure\n\nYes, three parts.\n")
        write(root, "design/concepts/Good/version/next_version/scope_proposal_0.2.0.md",
              "# scope\n\nOffline simulation is still under discussion.\n\nOne bar more: yes.\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "heading with no answer")
        rc, out = lint("offline_sim_lint.py", root)
        check(rc == 1 and "New/plan.md" in out and "scope_proposal_0.2.0.md" in out,
              "an offline heading with no yes or no, and a scope paragraph naming it with none: exit 1, both named", (rc, out))
        scope = "design/concepts/Good/version/next_version/scope_proposal_0.2.0.md"
        for what, plan, sc in (
                ("a template placeholder under the heading", "# plan\n\n## offline simulation\n\n_yes or no, and why_\n",
                 "# scope\n\nOffline simulation: yes or no, and why.\n"),
                ("TBD with a no later in the sentence", "# plan\n\n## offline simulation\n\nTBD, there is no decision yet.\n",
                 "# scope\n\nWithout an offline simulation we have no plan yet.\n")):
            write(root, "design/concepts/New/plan.md", plan)
            write(root, scope, sc)
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", what)
            rc, out = lint("offline_sim_lint.py", root)
            check(rc == 1 and "New/plan.md" in out and "scope_proposal_0.2.0.md" in out,
                  "%s answers nothing: exit 1, both named" % what, (rc, out))
        write(root, "design/concepts/New/plan.md", "# plan\n\n## offline simulation\n\n0.3.0 (2026-12-06): **yes, on the kernels.** Fake clock.\n")
        write(root, scope, "# scope\n\n## Offline simulation: yes or no, and why\n\n**No.** Art only.\n\n## Other\n\nyes\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "answers in the forms real designs use")
        rc, out = lint("offline_sim_lint.py", root)
        check(rc == 0, "a dated-version-prefixed bold answer, and a heading whose section body answers: exit 0", (rc, out))
        git(root, "update-ref", "-d", "refs/remotes/origin/main")
        rc, out = lint("offline_sim_lint.py", root)
        check(rc == 3 and "COULD NOT LOOK" in out, "no base to diff against: exit 3, never a pass", (rc, out))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    for t in (t_an_llm_endpoint_or_http_client_in_mod_code_is_refused, t_an_alarm_route_outside_pager_is_refused,
              t_a_changed_design_without_its_offline_answer_is_refused):
        try:
            t()
        except Exception as e:  # a crash in one test is its FAIL; the rest still run
            check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
    print("FAILED %d" % len(FAILS) if FAILS else "PASS selftest_rule_repairs")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
